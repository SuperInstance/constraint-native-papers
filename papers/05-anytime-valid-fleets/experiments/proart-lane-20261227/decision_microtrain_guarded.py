#!/usr/bin/env python3
"""Guarded-mixture follow-up to decision_microtrain.py, ProArt lane 2026-12-27.

DEFICIT (found in the original run): the plug-in e-process over the shifted
stream climbed to log10 E ~ 113, then crashed to exactly zero on ONE
confidently-wrong sample: the float32 softmax probability of the true label
underflowed to exactly 0.0, so the per-step factor e_i = P_model(y_i)/0.5 was
exactly 0 and the product process died permanently (final_log10_e = -inf).
Unusable for fleet alerting as-is.

FIX UNDER TEST — guarded mixture e-process. Per-step factor:
    e~_i = (1 - eps) * e_i + eps * 1,      eps = 0.01 (fixed a priori)
i.e. every step, (1-eps) of the stake follows the plug-in betting strategy
and eps follows the no-bet strategy (factor identically 1).

VALIDITY: a convex mixture of e-processes is an e-process. Both components
are valid conditional e-values under the null (labels = fair coin flips):
E[e_i | past] = sum_y 0.5 * P_model(y)/0.5 = 1 for the frozen head, and
E[1 | past] = 1. Hence E[e~_i | past] <= 1, the product is a nonnegative
supermartingale, and Ville's inequality applies unchanged. Bonus from the
construction: e~_i >= eps always, so no single sample can multiply E by
less than eps — the worst one-step loss is |log10 eps| = 2 dex, and E can
never reach 0 in exact arithmetic. Computed in log space via log_softmax
+ logaddexp, so float underflow cannot reintroduce a spurious zero either.

Three variants are computed on the SAME trained head and SAME streams in
one run, so the comparison is internal:
  naive   — original construction (materialised softmax probs, log of them)
  stable  — same plug-in process, log_softmax numerics only (no mixture):
            separates the float artifact from the statistical fragility
  guarded — the mixture above

Protocol is IDENTICAL to decision_microtrain.py: same seed, data order,
init, step count, abstention-band selection, shift = 0.9 on dims 0..3.

VERDICT RULE (pre-stated in VERDICT_RULE.txt before this run):
CURED iff (a) shifted guarded min log10 E > -300; (b) shifted guarded worst
single-step drop <= 2.05 dex; (c) in-dist final log10 E cost <= 2% relative
to naive (same run); (d) in-dist steps-to-(log10 E >= 2) inflation <= 25%.
"""
import argparse, json, math, time
import torch
import torch.nn as nn

SEED = 20261227
D = 16
N_TRAIN, N_VAL, N_TEST = 20000, 5000, 20000
EPS = 0.01

def make_data(n, rng, shift=0.0):
    y = torch.randint(0, 2, (n,), generator=rng)
    mu = torch.full((D,), 0.55)
    x = torch.randn(n, D, generator=rng) + torch.where(y.bool().unsqueeze(1), mu, -mu)
    x[:, :4] += shift  # covariate shift on a subspace for the hard stream
    return x.float(), y

def s(x):
    """JSON-safe float: non-finite -> string."""
    x = float(x)
    return x if math.isfinite(x) else str(x)

def traj_stats(log10e):
    """log10e: 1-D tensor of cumulative log10 E over the kept stream."""
    v = log10e.double().cpu()
    n = v.numel()
    hit_zero = bool((v == float('-inf')).any().item())
    first_zero = None
    if hit_zero:
        first_zero = int((v == float('-inf')).nonzero()[0].item()) + 1
    finite = v[torch.isfinite(v)]
    steps_ge2 = None
    ge = (v >= 2.0).nonzero()
    if ge.numel():
        steps_ge2 = int(ge[0].item()) + 1
    # worst single-step drop, over steps where both endpoints are finite
    prev = torch.cat([torch.zeros(1, dtype=torch.float64), v[:-1]])
    drops = prev - v
    both_fin = torch.isfinite(prev) & torch.isfinite(v)
    worst_drop = float(drops[both_fin].max().item()) if both_fin.any() else None
    worst_idx = None
    if both_fin.any():
        d2 = torch.where(both_fin, drops, torch.full_like(drops, float('-inf')))
        worst_idx = int(d2.argmax().item()) + 1
    return {
        'n_kept': n,
        'final_log10_e': s(v[-1].item()),
        'max_log10_e': s(finite.max().item()) if finite.numel() else '-inf',
        'min_log10_e': s(v.min().item()),
        'hit_zero': hit_zero,
        'first_zero_step': first_zero,
        'worst_step_drop_log10': (round(worst_drop, 3) if worst_drop is not None else None),
        'worst_step_idx': worst_idx,
        'steps_to_log10e_ge_2': steps_ge2,
    }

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

    log_half = math.log(0.5)
    log1me = math.log(1.0 - EPS)
    log_eps = math.log(EPS)
    net.eval()
    with torch.no_grad():
        pv = torch.softmax(net(xva), -1)[:, 1]
        # abstention band on validation: identical selection to the original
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
            logits = net(xs)
            p = torch.softmax(logits, -1)[:, 1]
            logp = torch.log_softmax(logits, -1)
            keep = (p - 0.5).abs() >= half
            pred = (p[keep] > 0.5).long()
            risk = (pred != ys[keep]).float().mean().item()
            cov = keep.float().mean().item()
            # naive: materialised probs, exactly the original construction
            py = torch.where(ys.bool(), p, 1 - p)[keep]
            loge_naive = (torch.log(py) - log_half).cumsum(0)
            # stable + guarded: log-prob of the true label from log_softmax
            logpy = torch.where(ys.bool(), logp[:, 1], logp[:, 0])[keep]
            loge_stable = (logpy - log_half).cumsum(0)
            log_factor_g = torch.logaddexp(log1me + (logpy - log_half),
                                           torch.full_like(logpy, log_eps))
            loge_guarded = log_factor_g.cumsum(0)
            ln10 = math.log(10)
            out[name] = {
                'selective_risk': round(risk, 4), 'coverage': round(cov, 4),
                'naive': traj_stats(loge_naive / ln10),
                'stable': traj_stats(loge_stable / ln10),
                'guarded': traj_stats(loge_guarded / ln10),
            }
    res = {'device': dev, 'steps': a.steps, 'wall_s': round(wall, 2),
           'steps_per_s': round(a.steps / wall, 1),
           'band_half_width': half, 'val_risk': round(val_risk, 4),
           'val_coverage': round(val_cov, 4), 'streams': out,
           'params': sum(p.numel() for p in net.parameters()),
           'guard_eps': EPS, 'torch_version': torch.__version__}
    if dev == 'cuda':
        res['peak_vram_mb'] = round(torch.cuda.max_memory_allocated() / 2**20, 1)
    print(json.dumps(res))

if __name__ == '__main__':
    main()
