# E4 — Pre-registration (written BEFORE any experiment run)

## Source design
`synergy-brainstorming` NOTES/2026-12-27-dory-jepa-stage-experiments.md,
closing generalisation: diffusion is the general case because its
refinement is explicit, step-wise and interruptible — "you can read the
array mid-refinement and watch assumptions form". E4 tests that on the
fleet's own seeded stochastic refinement process,
`SuperInstance/constraint-diffusion` (rev
087bf959b4877c22dba5e0708ff582396e123c37).

## Setting (the crate's own example regime)
- Frame: d=8, budget C=1.0, floor f_i=0.02 for all i, deadband 1e-9.
- Mode: Tangent (x0 projected each step + tangent noise; law holds en route).
- Predictor: exact-score (Tweedie) predictor for the crate example's
  2-component Gaussian mixture: mus = [0.25,0.19,0.15,0.12,0.10,0.08,0.06,0.05]
  and [0.05,0.06,0.08,0.10,0.13,0.16,0.19,0.23], weights [0.55,0.45],
  sigma=0.03. No learned network — isolates refinement from model error.
- Schedule: 50 DDIM steps, cosine alphas exactly as the crate example
  (alpha_i = cos(t*pi/2), t=1-i/50, clamped to [0.02,1.0]).
- Seeds: 16 seeds, 1000..1015. Per seed, x_init is 8 standard normals
  from SplitMix64 + Box–Muller seeded by that seed (harness-local RNG;
  the sampler itself contains no RNG).

## Mid-refinement read (instrumentation)
The crate API exposes no step callback. It does expose one hook that
fires every step: the `FnMut` predictor closure. The harness predictor
wraps the exact-score predictor, counts calls, and at call counts
13 / 25 / 38 (≈25% / 50% / 75% of 50 steps) records
`project(x0_hat)` — the projected clean estimate at that step. That is
the semantically correct mid-refinement state: it is exactly the
object the crate's DeadbandStopper would emit if sampling stopped
there. The final state is `Sample.x` from the full run.
Fallback (not needed if the closure works): truncated re-runs from the
same seed; determinism of the sampler (no internal RNG) makes both
legitimate. Determinism is verified by a two-run bitwise identity
check on seed 1000 before the sweep is trusted.

## INVARIANT CORE — defined here, before running
For any feasible state x (projected clean estimate or final sample),
the core is the set of labelled structural features:
- ("floor", i)  for every i with x_i <= floor + 0.01  (= 0.03)
- ("support", i) for every i with x_i >= 0.10
- ("top", i)    for the 3 largest coordinates i (ties broken by index)
Core overlap between a snapshot and the final state =
Jaccard similarity |A ∩ B| / |A ∪ B| over these feature sets.
Also reported: exact-membership % = |A ∩ B| / |B| (fraction of the
final core already present at the snapshot).

## Pre-stated claim and kill criterion
- CLAIM: core membership at 50% of refinement predicts the final core
  with >= 80% overlap (mean Jaccard across 16 seeds >= 0.80).
- KILL: mean Jaccard at 50% < 0.50.
- Between 0.50 and 0.80: claim not supported as stated, not killed —
  report the formation curve (25/50/75%) as the finding.

## Estimation header
- SIZE: S — one harness binary (~250 lines), 16 seeds × 1 run, pure Rust.
- Predicted: ~30 min wall including write-up and push. Actual: see RESULTS.md.
