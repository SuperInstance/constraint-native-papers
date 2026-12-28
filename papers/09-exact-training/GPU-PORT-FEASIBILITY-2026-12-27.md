# Feasibility note: GPU port of the exact int64 lattice (paper 09)

**Date:** 2026-12-27 · **Lane:** ProArt (RTX 4050 Laptop, 6 GB) ·
**Status:** documentation only — no kernel was built for this note.
**Probe evidence:** `gpu_int64_probe_result.json`, run on this box
(RTX 4050) earlier today, kept on-box at
`~/proart-lab-20261227/q2/gpu_int64_probe_result.json`;
standard-config numbers from `RESULTS-Q2.md` in this folder.

## Measured facts this note rests on

Probe (torch 2.6.0+cu124, RTX 4050, this lane):

- **int64 matmul on CUDA does not exist in torch:**
  `addmm_cuda not implemented for 'Long'`. The lattice's core op has no
  torch CUDA path at all.
- **int64 elementwise chains are bit-exact CPU↔CUDA** (probe: true).
  Adds, multiplies, shifts, requantisation — the non-matmul bulk of the
  lattice — would port exactly.
- **float64 sqrt is NOT bit-exact between torch CPU and CUDA builds**
  (probe: false). This matters because the lattice's declared LayerNorm
  surrogate uses a correctly-rounded float64 sqrt (rounded to Q16):
  whatever the root cause in the two builds' code paths, empirically
  they disagree, so a port cannot call device float64 sqrt and expect
  the reference trajectory.

Reference (CPU lattice, standard config — one transformer block,
V=32, d=32, 4 heads × 8, T=16, MLP 64, 10,756 params, 10,000 steps,
batch 8; pure int64 fixed point: Q16 weights/activations, Q24
gradients/m, Q40 Adam v, Q30 update carry):

| device | wall (10k steps) | final-weight checksum |
|---|---|---|
| ProArt (x86-64 WSL) | 38.0 s | `c5f49c25a695a2e6` |
| Thor (aarch64) | 41.6 s | `c5f49c25a695a2e6` |
| Oracle (aarch64) | 83.2 s | `c5f49c25a695a2e6` |
| Orin Nano (aarch64) | 92.0 s | `c5f49c25a695a2e6` |
| VM (x86-64) | 143.3 s | `c5f49c25a695a2e6` |

Refusal counts identical everywhere: 63,376,892 refused /
44,182,397 applied. Lattice wall is 1.7–3.4× the fp32 wall on the same
box. Per-step cost on the fastest CPU: ≈ 3.8 ms/step.

## What a custom CUDA kernel for exact int64 lattice matmul would need

1. **Multi-limb arithmetic.** A Q24×Q24 product needs a 48-bit-plus
   intermediate; Adam v lives in Q40, so products and accumulations
   exceed int64 headroom exactly where the CPU code relies on int64
   wraparound-free headroom. The portable construction is a two-limb
   decomposition (hi/lo 32-bit limbs per int64 value) with explicit
   carry propagation — or `__int128` device arithmetic where the
   compiler emits it — with every accumulation widened so that **no
   intermediate can overflow**, making the result independent of
   summation order. (Integer addition is associative under two's
   complement, so a fixed reduction order is *not* required for
   exactness of the sums themselves — what must be replicated exactly
   is the CPU op graph: every requantisation point, shift, and rounding
   decision, in the same places. Diverge at one requantisation and the
   trajectories separate silently.)
2. **Negative-value discipline.** Two-limb decomposition of signed
   two's-complement values is the classic bug farm (sign extension of
   the lo limb, carry into hi on negative products). The unit gate
   below exists because of this.
3. **Its own sqrt.** The LayerNorm surrogate must be re-implemented as
   a deterministic integer sqrt (Newton iteration on the widened
   integer representation, correctly rounded by construction) — *not*
   the device float64 sqrt, which the probe shows disagrees with the
   CPU build. Consequence: an integer-sqrt port **changes the
   surrogate, hence changes the checksum**. It cannot reproduce
   `c5f49c25a695a2e6`; it defines a new standard config whose checksum
   must be produced by an updated CPU reference first and then matched
   by the GPU (see protocol). A port that instead tries to replicate
   the CPU float64 sqrt bit-for-bit inside the kernel is betting the
   whole project on undocumented libm internals — not recommended.
4. **Fusion, or don't bother.** At the standard config the matrices are
   ≤ 64×64 and per-step arithmetic is microseconds; the CPU's 3.8 ms
   per step is dispatch and Python overhead, not FLOPs. An op-by-op
   torch-extension port pays ~3–5 µs of launch latency per kernel
   across hundreds of ops per step and would very plausibly be
   **slower than the CPU it replaces**. The only port worth building is
   a fused one (whole block step, ideally the whole Adam update, in a
   handful of kernels), where the ceiling is set by launch latency and
   memory traffic on tiny tensors — a realistic class of **parity to
   ~10× vs the ProArt CPU at standard config**, with the real payoff
   only at scaled configs (larger d / T / step counts) where CPU cost
   grows superlinearly and the GPU's parallelism finally has something
   to bite on.
5. **Tensor cores do not directly apply.** Ada tensor cores offer
   fp16/bf16/tf32/fp32 and int8/int4 MMA — there is no int64 MMA path,
   and every float path is disqualified by construction: bit-exactness
   is the paper's claim, and the fp32 arm already fails cross-device
   bit-identity (the H1 contrast in RESULTS-Q2). An int8-limb MMA
   decomposition (splitting 32-bit limbs into 8-bit slices and
   recombining ~16 partial products per multiply) is possible in
   principle and is a research project in itself; at d=32 it buys
   nothing and multiplies the audit surface. Noted and rejected for
   this scale.

## Verification protocol — the gate any port must pass

A port is defined by the checksum, not by intentions:

1. **Standard-config gate.** Reproduce `c5f49c25a695a2e6` **and** the
   refusal counts (63,376,892 / 44,182,397) over the full 10,000-step
   standard config — or, if the integer-sqrt re-baseline route is
   taken, reproduce the *new* checksum that an updated CPU reference
   implementation publishes first, by the same rule. A GPU-only
   checksum proves nothing; the checksum must exist on CPU before the
   GPU is asked to match it. Anything else is not a port, it is a
   second implementation with a similar name.
2. **Staged checkpoints.** Match intermediate checksums at steps 100
   and 1000 before running 10,000. A limb bug typically diverges in
   the first steps; discovering it at step 10,000 wastes the whole run
   and, worse, a near-miss checksum gives no gradient for debugging.
3. **Adversarial unit gates per op.** int64 matmul vs the CPU reference
   on limb-boundary values: products that carry across the 32-bit
   boundary, Q40 extremes, all-negative and mixed-sign tiles, values
   at the requantisation rounding boundary (exactly-half quanta).
4. **Occupancy determinism.** Two runs at different block/grid
   configurations must produce identical checksums, proving no hidden
   order-dependence (atomics, split-k choices) crept in.
5. **Surrogate disclosure.** If integer sqrt replaces the float64
   surrogate, the paper's surrogate list changes and RESULTS must be
   re-run for the new baseline on all five devices — the five-device
   identity table is the claim, and it is only as good as its weakest
   re-run.

## Recommendation

**NO-GO for building the kernel now; GO for keeping the port designed
(this note) and the gate defined.**

Reasons, in order of weight:

1. **There is no performance problem to solve yet.** The standard
   config completes in 38 s on the proving-ground CPU. The port's
   honest perf class at this scale is parity-to-10× with a fully fused
   kernel and *negative* for a naive one — engineering weeks to speed
   up a 38-second run.
2. **The two hard sub-problems are both silent-failure shaped.**
   Multi-limb signed accumulation and the sqrt surrogate can each
   break bit-identity in ways that only the final checksum detects;
   the staged protocol mitigates this but the debugging loop (find the
   first divergent requantisation among ~10⁸ ops) is the real cost.
3. **The sqrt issue forces a re-baseline, not a port.** Because device
   float64 sqrt disagrees with the CPU build, the first GPU version
   necessarily changes a declared surrogate and re-opens the
   five-device identity table. That is a paper-level event, not an
   optimisation, and should be scheduled as one if it is ever done.

**Trigger to revisit:** a scaled config (indicatively d ≥ 256, or
≥ 10⁶ steps, or batch sizes where CPU wall per experiment exceeds
~an hour) makes CPU wall the binding constraint on the paper's
questions. At that point, build the fused kernel + integer-sqrt
re-baseline as standard config v2, gated by the protocol above.
A cheaper intermediate exists and is also not recommended: hybrid
execution (matmul on CPU, elementwise/Adam on GPU — the elementwise
chains are already bit-exact on CUDA) pays two device round-trips per
step to accelerate the part of the step that is not the bottleneck.

*Documentation only, per brief: no kernel was built, no code in the
lattice was modified, and the standard config and its checksum are
untouched by this note.*
