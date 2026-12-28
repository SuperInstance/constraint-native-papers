#!/usr/bin/env python3
"""Q1 small config: q2_lattice's exact arithmetic at reduced dims, for the
STM32U5 leg (the full config's module exceeds the Uno Q LLEXT heap —
measured finding, see RESULTS). Dims: V=32, D=16, H=4, HD=4, T=8, HID=32.
SCQ = round(2^16/sqrt(HD)) = 32768 for HD=4. Everything else — LCG data,
RandomState init order, carry-Adam constants, refusal definition — is the
Q2 harness's, unchanged."""
import hashlib, json, sys
import numpy as np

V, D, H, HD, T, HID = 32, 16, 4, 4, 8, 32
BATCH, NSEQ = 8, 512
SEED = 20261227
QW, QG = 16, 24
B1Q, OM1Q = 15099494, 1677722
B2Q, OM2Q = 16760439, 16777
FINE = 1 << (30 - QW)
MASKV = -30 << QW
SCQ = 32768  # round(2^16 / sqrt(4))

def lcg(seed):
    s = seed
    while True:
        s = (1103515245 * s + 12345) % (2**31)
        yield s

def make_data():
    g = lcg(SEED)
    seqs = np.zeros((NSEQ, T + 1), dtype=np.int64)
    for i in range(NSEQ):
        a = next(g) % V; b = next(g) % V
        seqs[i, 0], seqs[i, 1] = a, b
        for t in range(2, T + 1):
            seqs[i, t] = (3 * seqs[i, t-1] + 5 * seqs[i, t-2] + 7) % V
    return seqs

def make_init():
    rs = np.random.RandomState(SEED)
    def m(shape, scale): return rs.normal(0.0, scale, size=shape)
    return {
        'E':  m((V, D), 0.5),
        'P':  m((T, D), 0.1),
        'Wq': m((D, D), D ** -0.5), 'Wk': m((D, D), D ** -0.5),
        'Wv': m((D, D), D ** -0.5), 'Wo': m((D, D), D ** -0.5),
        'W1': m((D, HID), D ** -0.5), 'W2': m((HID, D), HID ** -0.5),
        'Wh': m((D, V), D ** -0.5),
        'g1': np.ones(D), 'g2': np.ones(D),
    }

def batch(seqs, step):
    idx = [((step * BATCH) + j) % NSEQ for j in range(BATCH)]
    s = seqs[idx]
    return s[:, :T], s[:, 1:T + 1]

def tdiv(a, b):
    q = np.abs(a) // np.abs(b)
    return np.where((a < 0) ^ (b < 0), -q, q)

def mm(a, b, shift=16):
    return (a @ b) >> shift

def exp_int(x):
    u = (x * 94548) >> 16
    n = u >> 16
    f = u - (n << 16)
    z = (f * 45426) >> 16
    ez = np.full_like(z, 13)
    for c in (91, 546, 2731, 10923, 32768, 65536, 65536):
        ez = ((ez * z) >> 16) + c
    return np.where(n < 0, ez >> np.clip(-n, 0, 62), ez << np.clip(n, 0, 62))

def softmax_int(s):
    m = s.max(-1, keepdims=True)
    sh = np.clip(s - m, -40 << QW, 0)
    e = exp_int(sh)
    den = e.sum(-1, keepdims=True)
    return (e << QW) // den

def ln_fwd(x, g):
    d = x.shape[-1]
    mu = x.sum(-1, keepdims=True) // d
    diff = x - mu
    var = ((diff * diff).sum(-1, keepdims=True)) // d
    rstd = np.rint((1 << QW) / np.sqrt(var.astype(np.float64) / 2**32 + 1e-5))
    rstd = rstd.astype(np.int64)
    xh = (diff * rstd) >> 16
    return (xh * g) >> 16, (xh, rstd, g)

def ln_bwd(dy, cache):
    xh, rstd, g = cache
    d = dy.shape[-1]
    dg = ((dy * xh) >> 16).sum(axis=(0, 1))
    dxh = (dy * g) >> 16
    s1 = dxh.sum(-1, keepdims=True)
    s2 = ((dxh * xh) >> 16).sum(-1, keepdims=True)
    inner = d * dxh - s1 - ((xh * s2) >> 16)
    dx = ((inner * rstd) >> 16) // d
    return dx, dg

def forward(P, x):
    B = x.shape[0]
    a = P['E'][x] + P['P']
    h1, c1 = ln_fwd(a, P['g1'])
    q = mm(h1, P['Wq']).reshape(B, T, H, HD).transpose(0, 2, 1, 3)
    k = mm(h1, P['Wk']).reshape(B, T, H, HD).transpose(0, 2, 1, 3)
    v = mm(h1, P['Wv']).reshape(B, T, H, HD).transpose(0, 2, 1, 3)
    sc = mm(q, k.transpose(0, 1, 3, 2))
    sc = (sc * SCQ) >> 16
    mask = np.triu(np.ones((T, T), dtype=bool), 1)
    sc = np.where(mask, MASKV, sc)
    pr = softmax_int(sc)
    o = mm(pr, v).transpose(0, 2, 1, 3).reshape(B, T, D)
    a = a + mm(o, P['Wo'])
    h2, c2 = ln_fwd(a, P['g2'])
    hid = np.maximum(mm(h2, P['W1']), 0)
    a = a + mm(hid, P['W2'])
    logits = mm(a, P['Wh'])
    return logits, (c1, c2, h1, q, k, v, pr, o, h2, hid, a, x)

def grads(P, x, y):
    B = x.shape[0]
    logits, (c1, c2, h1, q, k, v, pr, o, h2, hid, a3, xin) = forward(P, x)
    p = softmax_int(logits)
    oh = np.zeros_like(p)
    oh[np.arange(B)[:, None], np.arange(T)[None, :], y] = 1 << QW
    dl = tdiv((p - oh) * 256, B * T)
    G = {}
    G['Wh'] = mm(a3.reshape(-1, D).T, dl.reshape(-1, V))
    da = mm(dl, P['Wh'].T)
    G['W2'] = mm(hid.reshape(-1, HID).T, da.reshape(-1, D))
    dhid = mm(da, P['W2'].T) * (hid > 0)
    G['W1'] = mm(h2.reshape(-1, D).T, dhid.reshape(-1, HID))
    dh2 = mm(dhid, P['W1'].T)
    da2, G['g2'] = ln_bwd(dh2, c2)
    da = da + da2
    G['Wo'] = mm(o.reshape(-1, D).T, da.reshape(-1, D))
    do = mm(da, P['Wo'].T).reshape(B, T, H, HD).transpose(0, 2, 1, 3)
    dpr = mm(do, v.transpose(0, 1, 3, 2))
    dv = mm(pr.transpose(0, 1, 3, 2), do)
    rowsum = ((dpr * pr) >> 16).sum(-1, keepdims=True)
    dsc = (pr * (dpr - rowsum)) >> 16
    dsc = tdiv(dsc * SCQ, 65536)
    mask = np.triu(np.ones((T, T), dtype=bool), 1)
    dsc = np.where(mask, 0, dsc)
    dq = mm(dsc, k)
    dk = mm(dsc.transpose(0, 1, 3, 2), q)
    dq = dq.transpose(0, 2, 1, 3).reshape(B, T, D)
    dk = dk.transpose(0, 2, 1, 3).reshape(B, T, D)
    dv = dv.transpose(0, 2, 1, 3).reshape(B, T, D)
    G['Wq'] = mm(h1.reshape(-1, D).T, dq.reshape(-1, D))
    G['Wk'] = mm(h1.reshape(-1, D).T, dk.reshape(-1, D))
    G['Wv'] = mm(h1.reshape(-1, D).T, dv.reshape(-1, D))
    dh1 = mm(dq, P['Wq'].T) + mm(dk, P['Wk'].T) + mm(dv, P['Wv'].T)
    da1, G['g1'] = ln_bwd(dh1, c1)
    da = da + da1
    G['P'] = da.sum(0)
    G['E'] = np.zeros_like(P['E'])
    np.add.at(G['E'], xin.reshape(-1), da.reshape(-1, D))
    return G

def isqrt_vec(x):
    r = np.sqrt(x.astype(np.float64)).astype(np.int64)
    for _ in range(4):
        hi = np.where((r + 1) * (r + 1) <= x, r + 1, r)
        lo = np.where(hi * hi > x, hi - 1, hi)
        if (lo == r).all():
            r = lo
            break
        r = lo
    return r

def main():
    steps = int(sys.argv[1]) if len(sys.argv) > 1 else 1000
    seqs = make_data()
    init = make_init()
    P = {k: np.rint(v * (1 << QW)).astype(np.int64) for k, v in init.items()}
    if '--dump-init' in sys.argv:
        with open('init_small.bin', 'wb') as f:
            for k in sorted(P): f.write(P[k].tobytes())
        seqs.tofile('data_small.bin')
        print('dumped init_small.bin, total params', sum(P[k].size for k in P))
    M = {k: np.zeros_like(v) for k, v in P.items()}
    Vv = {k: np.zeros_like(v) for k, v in P.items()}
    R = {k: np.zeros_like(v) for k, v in P.items()}
    pow1 = np.int64(1 << QG); pow2 = np.int64(1 << QG)
    refused = applied = 0
    out = []
    for step in range(1, steps + 1):
        x, y = batch(seqs, step - 1)
        G = grads(P, x, y)
        pow1 = (pow1 * B1Q) >> QG; pow2 = (pow2 * B2Q) >> QG
        bc1 = (1 << QG) - pow1; bc2 = (1 << QG) - pow2
        for k in P:
            g = G[k]
            M[k] = (B1Q * M[k] + OM1Q * g) >> QG
            gs = g * g
            v_old = (Vv[k] * (B2Q >> 12)) >> 12
            v_new = ((gs >> 8) * (OM2Q >> 12)) >> 12
            Vv[k] = v_old + v_new
            a30 = tdiv(M[k] * (1 << 30), np.int64(bc1))
            w = tdiv(Vv[k] << 16, np.int64(bc2))
            s = isqrt_vec(w)
            upd = tdiv(a30 * 3 * 65536, (s + 1) * 1000)
            tot = R[k] + upd
            step_q = tdiv(tot, np.int64(FINE))
            R[k] = tot - step_q * FINE
            refused += int(((step_q == 0) & (upd != 0)).sum())
            applied += int((step_q != 0).sum())
            P[k] = P[k] - step_q
        if step % 100 == 0:
            h = hashlib.sha256(b''.join(P[k].tobytes() for k in sorted(P))).hexdigest()[:16]
            out.append({'step': step, 'checksum': h, 'refused': refused, 'applied': applied})
            print(out[-1], flush=True)
    json.dump(out, open('ref_small_ckpts.json', 'w'), indent=1)

if __name__ == '__main__':
    main()
