#!/usr/bin/env python3
"""GPU drift measurement for the muse5 seed's 10,000-rotation claim.

Runs on the Thor GPU (torch, ~/ml/.venv). Three arms, all applying a 60-degree
rotation 10,000 times to a batch of vectors:

A. Cartesian FP16 / FP32: standard 2x2 rotation matrix [[c,-s],[s,c]] with
   c = cos(60 deg), s = sin(60 deg), iterated on (x, y) vectors.
B. Eisenstein-coordinate FP16 / FP32: the state is (a, b) for z = a + b*omega,
   and rot60 is the integer map (a, b) -> (a - b, a) carried out in float.
C. Exact: the same map in int64 (Eisenstein arithmetic; drift identically 0).

Ground truth: 10,000 mod 6 = 4, so the exact end state is rot60^4 of the start.
For Cartesian arms the exact end state is the rotation of the start vector by
240 degrees, computed in float64. Deviations are measured against that.
Also reports the seed's specific case: a single vector of magnitude 100.
"""
import json
import math

import torch

STEPS = 10_000
NET = STEPS % 6  # 4
dev = "cuda"
assert torch.cuda.is_available()
print("device:", torch.cuda.get_device_name(0), "torch:", torch.__version__)

results = {}

# ---------- Arm A: Cartesian rotation, batched ----------
def cartesian(dtype, n=8192, seed=1234):
    g = torch.Generator(device=dev).manual_seed(seed)
    v0 = torch.randn(n, 2, device=dev, generator=g, dtype=torch.float64)
    v0 = v0 / v0.norm(dim=1, keepdim=True) * 100.0  # magnitude 100, like the seed
    c, s = math.cos(math.pi / 3), math.sin(math.pi / 3)
    rot = torch.tensor([[c, -s], [s, c]], device=dev, dtype=dtype)
    v = v0.to(dtype)
    for _ in range(STEPS):
        v = v @ rot.T
    # exact end state in float64
    ang = math.radians(60 * NET)
    ce, se = math.cos(ang), math.sin(ang)
    exact = torch.stack([
        ce * v0[:, 0] - se * v0[:, 1],
        se * v0[:, 0] + ce * v0[:, 1],
    ], dim=1)
    got = v.to(torch.float64)
    err = (got - exact).norm(dim=1)
    rel = err / 100.0
    norms = got.norm(dim=1)
    ang_err = torch.atan2(got[:, 1], got[:, 0]) - torch.atan2(exact[:, 1], exact[:, 0])
    ang_err = torch.atan2(torch.sin(ang_err), torch.cos(ang_err))
    return {
        "max_abs_err": err.max().item(),
        "mean_abs_err": err.mean().item(),
        "max_rel_err": rel.max().item(),
        "mean_rel_err": rel.mean().item(),
        "max_norm_dev_from_100": (norms - 100.0).abs().max().item(),
        "mean_norm": norms.mean().item(),
        "max_angle_err_deg": math.degrees(ang_err.abs().max().item()),
        "mean_angle_err_deg": math.degrees(ang_err.abs().mean().item()),
    }

# ---------- Arm B: Eisenstein coordinates in float ----------
def eisenstein_float(dtype, n=8192, seed=99):
    g = torch.Generator(device="cpu").manual_seed(seed)
    ab0 = torch.randint(-1000, 1001, (n, 2), generator=g).to(torch.float64)
    ab = ab0.to(dtype).to(dev)
    for _ in range(STEPS):
        a, b = ab[:, 0], ab[:, 1]
        ab = torch.stack([a - b, a], dim=1)
    # exact: rot60^NET in integers
    def rot_int(a, b):
        for _ in range(NET):
            a, b = a - b, a
        return a, b
    ea, eb = rot_int(ab0[:, 0].clone(), ab0[:, 1].clone())
    exact = torch.stack([ea, eb], dim=1).to(dev)
    err = (ab.to(torch.float64) - exact).abs()
    return {"max_abs_err_ab": err.max().item(), "mean_abs_err_ab": err.mean().item()}

# ---------- Arm C: exact Eisenstein int64 on GPU ----------
def eisenstein_exact(n=8192, seed=99):
    g = torch.Generator(device="cpu").manual_seed(seed)
    ab = torch.randint(-1000, 1001, (n, 2), generator=g).to(dev, torch.int64)
    ab0 = ab.clone()
    for _ in range(STEPS):
        a, b = ab[:, 0], ab[:, 1]
        ab = torch.stack([a - b, a], dim=1)
    def rot_int(t):
        for _ in range(NET):
            a, b = t[:, 0], t[:, 1]
            t = torch.stack([a - b, a], dim=1)
        return t
    exact = rot_int(ab0)
    return {"max_abs_err_ab": (ab - exact).abs().max().item()}

# ---------- Seed's single-vector case, Cartesian ----------
def single_vector(dtype):
    c, s = math.cos(math.pi / 3), math.sin(math.pi / 3)
    rot = torch.tensor([[c, -s], [s, c]], device=dev, dtype=dtype)
    v = torch.tensor([100.0, 0.0], device=dev, dtype=dtype)
    norms = {}
    for step in range(1, STEPS + 1):
        v = rot @ v
        if step in (1, 10, 5000, 10000):
            norms[step] = v.to(torch.float64).norm().item()
    ang = math.radians(60 * NET)
    exact = torch.tensor([100 * math.cos(ang), 100 * math.sin(ang)], device=dev)
    err = (v.to(torch.float64) - exact).norm().item()
    return {"norms_at_steps": norms, "final_abs_err": err, "final_rel_err": err / 100.0}

for name, dtype in [("fp16", torch.float16), ("fp32", torch.float32)]:
    results[f"cartesian_{name}"] = cartesian(dtype)
    results[f"eisenstein_coord_{name}"] = eisenstein_float(dtype)
    results[f"single_vector_cartesian_{name}"] = single_vector(dtype)
results["eisenstein_exact_int64"] = eisenstein_exact()

print(json.dumps(results, indent=2))
with open("results/drift.json", "w") as f:
    json.dump(results, f, indent=2)
