#!/usr/bin/env python3
"""GPU int64 probe for the Q2 lattice arm (ProArt lane item 2).

The lattice arm's core op is (a @ b) >> 16 on int64 tensors. Question:
can the 4050 reproduce that bit-exactly? Checks, on identical seeded
inputs: (1) does torch int64 matmul run on CUDA at all; (2) do int64
add/shift/multiply chains agree CPU vs CUDA bit-for-bit; (3) float64
sqrt (the LN surrogate's one float op) agreement. Prints JSON.
"""
import json
import torch

torch.manual_seed(20261227)
res = {}
a = torch.randint(-2**31, 2**31, (128, 96), dtype=torch.int64)
b = torch.randint(-2**15, 2**15, (96, 80), dtype=torch.int64)
cpu_mm = (a @ b) >> 16
try:
    gpu_mm = ((a.cuda() @ b.cuda()) >> 16).cpu()
    res['int64_matmul_cuda'] = 'runs'
    res['int64_matmul_bitexact'] = bool((gpu_mm == cpu_mm).all())
except Exception as e:
    res['int64_matmul_cuda'] = f'fails: {type(e).__name__}: {str(e)[:120]}'
    res['int64_matmul_bitexact'] = None
x = torch.randint(-2**40, 2**40, (100000,), dtype=torch.int64)
chain_cpu = ((x * 94548) >> 16) + ((x ^ (x >> 13)) * 45426 >> 16)
try:
    chain_gpu = (((x.cuda() * 94548) >> 16) + ((x.cuda() ^ (x.cuda() >> 13)) * 45426 >> 16)).cpu()
    res['int64_chain_bitexact'] = bool((chain_gpu == chain_cpu).all())
except Exception as e:
    res['int64_chain_bitexact'] = f'fails: {str(e)[:120]}'
v = torch.rand(100000, dtype=torch.float64) * 2**32
res['float64_sqrt_bitexact'] = bool((torch.sqrt(v.cuda()).cpu() == torch.sqrt(v)).all())
res['device'] = torch.cuda.get_device_name(0)
print(json.dumps(res, indent=1))
