# MUSE5 Conformance Experiment

Date: 2026-12-27. Programme: Thor experiment programme / constraint-native papers.

## What this is

The seed file `muse5.md` (a dialogue transcript, 82,492 bytes, held privately as
`~/workspace/user/muse-seeds-2026-12-27/muse5.md`) asserts a formal specification
plus a `#![no_std]` Rust reference implementation for an exact-arithmetic kernel:
Eisenstein integers with a 60-degree rotation (`rot60`), a 16-lane residue number
system (`Rns128`, `RNS_MODULI`), and a permutohedral simplex decomposition
(`permutohedral_simplex`). This experiment extracts that Rust code as-is into a
real crate (`crate/`, package `muse5-conformance`) and runs the seed's own three
conformance invariants against it, resolves a spec-versus-code inconsistency in
the RNS moduli by computation, and runs the seed's floating-point drift claim for
real on the Thor's GPU.

## Pre-stated kill criteria (written BEFORE any test was run)

These were fixed before the crate was compiled or any test executed. The verdicts
below follow them, not preference.

1. **Invariant kill criterion.** If any of the seed's three conformance invariants
   (Eisenstein isometry, RNS homomorphism, permutohedral partition of unity plus
   exact reconstruction) fails on the seed's own code, that claim is reported
   FAIL with the smallest failing counterexample found. No patching the seed code
   to make it pass: fixes needed merely to *compile* are permitted and noted;
   semantic fixes are not.
2. **Drift kill criterion.** The drift claim ("FP16 accumulates drift versus
   Eisenstein exactness over 10,000 rotations") dies if the measured FP16 final
   deviation after 10,000 rotations is below 1e-6 relative — i.e. negligible.
   It survives only with a measured number at or above that threshold.
3. **Moduli verdict criterion.** The spec-versus-code verdict follows the
   enumeration (maximum pairwise-coprime subset of the spec interval, product
   and coprimality of the code set), whichever way it falls.

## Process log

- Extracted the two Rust blocks from the seed by locating the `core/src/lattice.rs`
  and `core/src/permutohedral.rs` sections and slicing to the closing
  "Use code with caution." marker. Byte counts and checksums are in
  `results/extraction.txt`.
- The only change made to the seed code: each file begins with `#![no_std]`,
  which is an inner attribute and is only legal at crate root. It was removed
  from the two module files and placed once in `src/lib.rs`. No other line of
  the seed code was altered. (The crate's `lib.rs` also re-exports nothing and
  adds no logic.)
- Tests live in `crate/tests/invariants.rs`. They use a deterministic
  xorshift64* generator (no external crates, so the run is reproducible
  offline) and include a Garner CRT reconstruction written *in the test file*
  — the seed code ships no reconstruction function at all, which is itself a
  finding (see Results, invariant (b)).
- Integer conformance tests are bit-exact and architecture-independent; they
  were run on this x86 VM and on the Thor (aarch64, its own cargo). The GPU
  drift script (`gpu/drift_gpu.py`) ran on the Thor GPU only, as a small
  batched kernel alongside resident jobs; no resident service, download or
  portal was disturbed.

## Results

Runs: `results/cargo-test-local.txt` and `results/report-local.txt` (this x86 VM),
`results/cargo-test-thor.txt` and `results/report-thor.txt` (Thor, aarch64) —
the integer results are identical on both machines, as expected for bit-exact
integer code. GPU numbers: `results/drift.json` (Thor, NVIDIA Thor GPU,
torch 2.11.0).

### (a) Eisenstein isometry — PASS

200,000 random Eisenstein integers (coefficients in ±10^9), plus edge cases
(0, unit elements, coefficients near i64::MAX/4):

- rot60^6 = identity: **0 failures**.
- Norm invariance N(rot60^n(z)) = N(z) for n = 1..12: **0 failures**.
- rot_neg60 is the exact inverse of rot60 on all samples.

This claim is exactly as strong as asserted. The rotation is one subtraction
and a swap, and it is exactly norm-preserving.

### (b) RNS homomorphism and CRT range — PASS, with one gap in the seed code

- Homomorphism Φ(a)⊙Φ(b) = Φ(ab): **0 failures** over 100,000 random pairs
  with a, b < 2^62, plus edge pairs (0, 1, 2^62−1, 2^62−2). Addition likewise.
- The seed code ships **no CRT reconstruction function** — only `from_u128`,
  `add`, `mul`. The round-trip half of the claim is therefore not testable
  against seed code alone; the test file supplies a standard Garner
  reconstruction. With it:
  - Every value in [0, M) reconstructs exactly (10,000 random values plus
    boundary probes at 2^124−1, 2^124, M−2, M−1).
  - Every product a·b with a, b < 2^62 reconstructs exactly (10,000 random
    pairs, 0 failures). The largest such product, (2^62−1)^2 ≈ 2.127×10^37,
    is below M by a factor of about 2.6.
  - At and above M the representation wraps modulo M, as it must:
    M reconstructs to 0, M+12,345 to 12,345, and (M−1)·2 to M−2.
- **True dynamic range:** values and products in [0, M) with
  M = 55,185,783,079,729,031,945,152,039,969,591,845,120 ≈ 5.519×10^37,
  i.e. log2(M) = 125.376 bits. The claimed "M > 2^124" is true and slightly
  understated: the range is 2^125.38, with 1.376 bits of headroom over the
  stated bound.

### (c) Permutohedral partition of unity and reconstruction — FAIL

The seed's own code fails this invariant decisively, in two distinct ways.
Measured with the report programme (panics caught and counted; the asserting
tests in `crate/tests/invariants.rs` fail on all four dimensions):

| D | samples | panics in the seed function | reconstruction failures among returned calls | weight-sum failures | negative weights |
|---|----------|------|------|------|------|
| 2 | 20,000 | 17,958 (89.8%) | 1,869 / 2,042 (91.5%) | 0 | 0 |
| 3 | 20,000 | 17,610 (88.1%) | 2,332 / 2,390 (97.6%) | 0 | 0 |
| 11 | 5,000 | 4,061 (81.2%) | 932 / 939 (99.3%) | 0 | 0 |
| 64 | 500 | 317 (63.4%) | 183 / 183 (100%) | 0 | 0 |

Smallest counterexamples:

- Reconstruction, D = 2, first sample: x = [1, 22] gives weights [1, 2, 0]
  (which do sum to 3 = D+1, all non-negative) but Σ w_k v_k ≠ 3·y —
  coordinate 0 gives −2 where 0 is required.
- Panic, D = 3, first sample: x = [32, 27, −30] panics with an index
  out-of-bounds in the greedy balancing loop (`order[D − k]`,
  `permutohedral.rs` line 71 in the extracted file).

Root cause, by the maths: the seed's embedding does not land in the zero-sum
hyperplane it claims. Summing Definition 1.4's formula gives
Σ_i y_i = Σ_j (D − 2j)·x_j, which is not zero in general (for the D = 2
counterexample, y = [0, −21, 23] sums to 2, not 0). Consequently the rounded
multipliers' sum q_sum is routinely far from zero — not the small rounding
residual the greedy loop was written for — and the loop indexes past the end
of the order array whenever |q_sum| exceeds the array bounds. On the minority
of inputs where it returns at all, the vertices are built around that
unbalanced rounding, and the reconstruction identity fails. The two halves of
the invariant that do hold — weights summing to D+1 and non-negativity — hold
structurally (the weight formula telescopes) on every call that returns.

This also kills the seed's D = 64 verification story as far as this Rust code
is concerned: the transcript's D = 64 claim (weights summing to 66,560 =
1024·65, exact reconstruction) describes a *scaled Python* formulation, not
this code; here D = 64 panics on the very first random sample. Per the
pre-stated kill criteria the seed code was not patched.

### Moduli verdict — the code is right; the spec's interval is impossible

Full working: `analysis/moduli.py`, output `results/moduli.txt`.

- **Code set:** RNS_MODULI **is** pairwise coprime — every pair checked, no
  shared prime factor (256 = 2^8; 255 = 3·5·17; 253 = 11·23; 247 = 13·19;
  217 = 7·31; the rest are prime). The suspicion that 217 or 255 breaks
  coprimality does not survive factorisation: their prime factors occur in
  no other modulus.
- **Product:** M = ∏ RNS_MODULI, log2(M) = 125.376, so **M > 2^124 holds**
  for the code set.
- **Spec interval:** a pairwise-coprime subset of [227, 256] has **maximum
  size 11** (exhaustive branch-and-bound; one maximiser is
  [227, 229, 232, 233, 235, 237, 239, 241, 247, 251, 253]). Sixteen is
  impossible there. An analytic bound already gives ≤ 12: the interval
  contains only six primes (227, 229, 233, 239, 241, 251), and every
  composite in it consumes a distinct prime factor from {2, 3, 5, 7, 11, 13},
  so at most six composites can join them. Definition 1.2's "16 moduli in
  [227, 256]" describes a set that cannot exist.
- **What the spec should have said:** the code's moduli run from 193 to 256.
  In [193, 256] the maximum pairwise-coprime subset has size 17, so 16 is
  feasible there. Corrected spec: *16 pairwise-coprime moduli, each ≤ 256,
  drawn from [193, 256]* (or simply "16 pairwise-coprime moduli ≤ 256").

One line: **spec wrong, code right — the interval [227, 256] admits at most
11 pairwise-coprime moduli, while the code's 193–256 set is coprime with
M = 2^125.38 > 2^124.**

### GPU drift (Thor) — claim SURVIVES for Cartesian FP16; Eisenstein exact

10,000 successive 60° rotations; exact end state is rot60^4 of the start
(10,000 mod 6 = 4). Batched run: 8,192 vectors of magnitude 100.
`gpu/drift_gpu.py`, raw output `results/drift.json`.

| arm | max relative error | mean relative error | max norm deviation from 100 | max angle error |
|---|---|---|---|---|
| Cartesian FP16 | 4.06×10^−2 | 5.33×10^−3 | 3.63 | 1.023° |
| Cartesian FP32 | 2.47×10^−6 | 2.48×10^−7 | 2.11×10^−4 | 8.6×10^−5 ° |
| Eisenstein coords in FP16 | 0 (exact) | 0 | — | — |
| Eisenstein coords in FP32 | 0 (exact) | 0 | — | — |
| Eisenstein exact int64 | 0 (exact) | 0 | — | — |

FP16 Cartesian drift (max 4.06×10^−2 relative) is four orders of magnitude
above the pre-stated 1e-6 kill threshold, so **the drift claim survives**.
The seed's specific single-vector trajectory reproduces almost digit for
digit — norms at steps 1 / 10 / 5,000 / 10,000:

- Seed asserted: 100.0195 / 100.0580 / 100.0664 / 100.0580.
- Measured on Thor: 100.01945 / 100.05798 / 100.06635 / 100.05798,
  final absolute error 0.0905 (relative 9.05×10^−4), including the asserted
  freeze into a limit cycle.

The sharpest result is the middle arm: carrying the state in Eisenstein
coordinates (a, b) and applying rot60 as (a−b, a) is exact **even in FP16**,
because every intermediate is a small integer, exactly representable, and
subtraction of such integers is exact. The drift is a property of the
Cartesian rotation matrix (irrational cos/sin entries), not of floating
point as such — which is precisely the seed's underlying point, and on this
evidence the point stands.

### Score against the pre-stated kill criteria

1. Invariant (a) Eisenstein: **PASS**. Invariant (b) RNS: **PASS** (with the
   noted gap: no reconstruction function in the seed code). Invariant (c)
   permutohedral: **FAIL** — claim dead, counterexamples above.
2. Drift: FP16 relative drift 4.06×10^−2 ≫ 1e-6 — claim **survives**.
3. Moduli: verdict follows the enumeration — **code right, spec interval
   wrong**, corrected interval [193, 256].

## Files

- `crate/` — the extracted crate and its conformance tests.
- `analysis/moduli.py` — the moduli enumeration (interval maximum, product,
  coprimality, CRT range).
- `gpu/drift_gpu.py` — the Thor GPU drift measurement (FP16 / FP32 / exact).
- `results/` — raw outputs of every run cited above.
