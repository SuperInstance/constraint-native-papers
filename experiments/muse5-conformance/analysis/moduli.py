#!/usr/bin/env python3
"""Moduli analysis for the muse5 seed: spec Definition 1.2 versus the code.

Spec: 16 pairwise-coprime moduli in [227, 256], M > 2^124.
Code: RNS_MODULI = [256, 255, 253, 251, 247, 241, 239, 233,
                    229, 227, 223, 217, 211, 199, 197, 193]  (range 193..256)

Questions answered computationally:
(i)   maximum size of a pairwise-coprime subset of [227, 256] (is 16 possible?);
(ii)  M = product of the code moduli, log2(M), and whether M > 2^124;
(iii) whether the code set is pairwise coprime.
"""
import math
from fractions import Fraction

CODE = [256, 255, 253, 251, 247, 241, 239, 233, 229, 227, 223, 217, 211, 199, 197, 193]

# (ii) and (iii)
M = 1
for m in CODE:
    M *= m
print(f"code moduli: {CODE}")
print(f"M = {M}")
print(f"log2(M) = {math.log2(M):.6f}")
print(f"M > 2^124: {M > 2**124}")
bad = [(a, b, math.gcd(a, b)) for i, a in enumerate(CODE) for b in CODE[i + 1:] if math.gcd(a, b) != 1]
print(f"code set pairwise coprime: {not bad} (violating pairs: {bad})")
for m in CODE:
    n, f, d = m, {}, 2
    while d * d <= n:
        while n % d == 0:
            f[d] = f.get(d, 0) + 1
            n //= d
        d += 1 if d == 2 else 2
    if n > 1:
        f[n] = f.get(n, 0) + 1
    print(f"  {m} = {f}")

# (i) branch-and-bound maximum pairwise-coprime subset of [lo, hi]
def max_coprime_subset(lo, hi):
    interval = list(range(lo, hi + 1))
    conf = {i: set() for i in range(len(interval))}
    for i in range(len(interval)):
        for j in range(i + 1, len(interval)):
            if math.gcd(interval[i], interval[j]) != 1:
                conf[i].add(j)
                conf[j].add(i)
    best = []
    def expand(cands, cur):
        nonlocal best
        if len(cur) + len(cands) <= len(best):
            return
        if not cands:
            if len(cur) > len(best):
                best = cur[:]
            return
        v = cands[0]
        expand([u for u in cands[1:] if u not in conf[v]], cur + [v])
        expand(cands[1:], cur)
    expand(list(range(len(interval))), [])
    return [interval[i] for i in best]

for lo, hi in [(227, 256), (193, 256)]:
    best = max_coprime_subset(lo, hi)
    print(f"max pairwise-coprime subset of [{lo},{hi}]: size {len(best)} -> {best}")

# Analytic bound for [227,256]: only 6 primes live in the interval
# (227, 229, 233, 239, 241, 251); every composite n <= 256 has a prime
# factor <= 16, i.e. in {2,3,5,7,11,13} (6 primes). Pairwise coprimality
# forces distinct prime divisors across chosen elements, so at most
# 6 primes + 6 composites = 12 can be chosen; exhaustive search above
# tightens this to 11.
def isprime(n):
    return n > 1 and all(n % d for d in range(2, int(n ** 0.5) + 1))
print("primes in [227,256]:", [n for n in range(227, 257) if isprime(n)])
print("analytic upper bound for [227,256]: 6 primes + 6 small-prime composites = 12 (< 16)")

# CRT dynamic range of the code set
print(f"exact dynamic range: values in [0, M) with M-1 = {M - 1}")
print(f"max a*b with a,b < 2^62 is (2^62-1)^2 = {(2**62 - 1) ** 2} < M: {(2**62 - 1) ** 2 < M}")
print(f"headroom: log2(M) - 124 = {math.log2(M) - 124:.4f} bits; M / 2^124 = {Fraction(M, 2**124)} ~= {M / 2**124:.3f}")
