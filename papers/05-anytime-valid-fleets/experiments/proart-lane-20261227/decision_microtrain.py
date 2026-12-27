#!/usr/bin/env python3
"""Decision-model micro-train, ProArt lane 2026-12-27 (item 3).

Question: what can the 6GB RTX 4050 iterate on that the Thor does
differently? Hypothesis: at toy scale the win is iteration latency
(steps/sec on tiny models, launch-bound), not throughput.

Setup: binary discrimination on a 16-D Gaussian mixture (Bayes boundary
known by construction), a small MLP trained with Adam, then a ternary
decision rule on top: decide + / decide - / ABSTAIN, with the abstention
band chosen on validation to minimise selective risk at >=50% coverage.
An e-process (product of per-sample likelihood ratios vs the base-rate
null, i.e. a betting martingale) is run over a held-out stream to check
anytime-valid evidence accumulation for "the head beats the null".

Same script runs --device cuda and --device cpu; identical seed, data,
init and step count, so walls are comparable. Prints one JSON line.
"""
import argparse, json, math, time
import torch
import torch.nn as nn

SEED = 20261227
D = 16
N_TRAIN, N_VAL, N_TEST = 20000, 5000, 20000

def make_data(n, rng, shift=0.0):
    y = torch.randint(0, 2, (n,), generator=rng)
    mu = torch.full((D,), 0.55)
    x = torch.randn(n, D, generator=rng) + torch.where(y.bool().unsqueeze(1), mu, -mu)
    x[:, :4] += shift  # covariate shift on a subspace for the hard stream
    return x.float(), y

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--device', default='cuda')
    ap.add_argument('--steps', type=int, default=1500)
    a = ap.parse_args()
    dev = a.device
    torch.manual_seed(SEED)
    rng = torch.Generator().manual_seed(SEED)
    xtr, ytr = make_data(N_TRAIN, rng)
    xva, yva = make_data(N_VAL, rng)
    xte, yte = make_data(N_TEST, rng)                 # in-distribution stream
    xsh, ysh = make_data(N_TEST, rng, shift=0.9)      # shifted stream
    xtr, ytr, xva, yva = [t.to(dev) for t in (xtr, ytr, xva, yva)]
    xte, yte, xsh, ysh = [t.to(dev) for t in (xte, yte, xsh, ysh)]

    torch.manual_seed(SEED)
    net = nn.Sequential(nn.Linear(D, 64), nn.ReLU(), nn.Linear(64, 64),
                        nn.ReLU(), nn.Linear(64, 2)).to(dev)
    opt = torch.optim.Adam(net.parameters(), lr=2e-3)
    lossf = nn.CrossEntropyLoss()
    B = 1024
    n = xtr.shape[0]
    if dev == 'cuda':
        torch.cuda.synchronize(); torch.cuda.reset_peak_memory_stats()
    t0 = time.time()
    for step in range(a.steps):
        idx = torch.randint(0, n, (B,), device=dev)
        opt.zero_grad()
        loss = lossf(net(xtr[idx]), ytr[idx])
        loss.backward(); opt.step()
    if dev == 'cuda':
        torch.cuda.synchronize()
    wall = time.time() - t0

    net.eval()
    with torch.no_grad():
        pv = torch.softmax(net(xva), -1)[:, 1]
        # abstention band on validation: symmetric around 0.5, widest band
        # whose selective risk stays <= 0.05, coverage reported
        best = None
        for half in [i / 100 for i in range(0, 50)]:
            keep = (pv - 0.5).abs() >= half
            if keep.float().mean() < 0.30:
                continue
            pred = (pv[keep] > 0.5).long()
            risk = (pred != yva[keep]).float().mean().item()
            if risk <= 0.05:
                best = (half, risk, keep.float().mean().item())
        half, val_risk, val_cov = best
        out = {}
        for name, xs, ys in (('in_dist', xte, yte), ('shifted', xsh, ysh)):
            p = torch.softmax(net(xs), -1)[:, 1]
            keep = (p - 0.5).abs() >= half
            pred = (p[keep] > 0.5).long()
            risk = (pred != ys[keep]).float().mean().item()
            cov = keep.float().mean().item()
            # e-process vs base-rate null over the kept stream, in order:
            # e_i = P_model(y_i) / P_null(y_i), null = 0.5/0.5
            py = torch.where(ys.bool(), p, 1 - p)[keep]
            loge = (torch.log(py) - math.log(0.5)).cumsum(0)
            out[name] = {'selective_risk': round(risk, 4), 'coverage': round(cov, 4),
                         'final_log10_e': round((loge[-1] / math.log(10)).item(), 1),
                         'max_log10_e': round((loge.max() / math.log(10)).item(), 1)}
    res = {'device': dev, 'steps': a.steps, 'wall_s': round(wall, 2),
           'steps_per_s': round(a.steps / wall, 1),
           'band_half_width': half, 'val_risk': round(val_risk, 4),
           'val_coverage': round(val_cov, 4), 'streams': out,
           'params': sum(p.numel() for p in net.parameters())}
    if dev == 'cuda':
        res['peak_vram_mb'] = round(torch.cuda.max_memory_allocated() / 2**20, 1)
    print(json.dumps(res))

if __name__ == '__main__':
    main()
