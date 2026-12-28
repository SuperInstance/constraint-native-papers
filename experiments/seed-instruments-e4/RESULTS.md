# E4 — Constraint-Diffusion Array, Mid-Refinement Reads: RESULTS

**Estimation header.** SIZE: S (one ~200-line harness binary, 16 seeds ×
1 run, pure Rust on this VM; no Thor). Predicted ~30 min wall including
write-up and push. Actual: harness built and ran in ~3 s of compute;
the full lane (design read, crate inspection, pre-registration, run,
analysis, push) fit inside one session.

**Pre-registration:** `PREREGISTRATION.md` in this folder was written
before any experiment run: setting, core definition, claim and kill
criterion are stated there and were not changed after seeing results.

## Crate / API reality

- `constraint-diffusion` 0.1.1 @ `087bf95`, cloned fresh; `cargo test`
  11/11 pass on this VM. Pure Rust, zero dependencies.
- The API exposes **no intermediate-step callback and no snapshot
  field** on `Sample` (only `x`, `steps_used`, `stopped_early`,
  `law_err_trace`). The one hook that fires every step is the
  `FnMut` predictor closure passed to `Sampler::run`. The harness
  instruments there: it wraps the crate example's exact-score mixture
  predictor, counts calls, and at calls 13/25/38 of 50 records
  `project(x0_hat)` — the projected clean estimate, i.e. exactly the
  object the crate's `DeadbandStopper` would emit if stopped there.
  Truncated re-runs were therefore not needed.
- **Determinism check: PASS.** The sampler contains no RNG (verified
  by reading `src/lib.rs`); two full runs from seed 1000 produced
  **bitwise-identical** final vectors (`determinism_bitwise_identical:
  true` in results.json). All randomness lives in the harness's
  seeded SplitMix64/Box–Muller initial noise.

## Setting

Crate's own example regime: d=8, C=1.0, floor 0.02, Mode::Tangent,
exact-score 2-component Gaussian-mixture predictor (σ=0.03), cosine
schedule, 50 steps, seeds 1000–1015 (16 seeds).

## Formation curve (mean over 16 seeds)

| snapshot | mean Jaccard vs final core | mean final-core recall |
|---|---|---|
| 25% (call 13) | 0.498 | 0.810 |
| 50% (call 25) | 0.541 | 0.854 |
| 75% (call 38) | 0.656 | 0.902 |
| 100% | 1.000 | 1.000 |

Per-seed Jaccard at 50% ranged 0.42–0.70 — no seed reached 0.80.

Breakdown by feature kind (Jaccard, from `analysis.py` on results.json):

| snapshot | floor features | support features | top-3 features |
|---|---|---|---|
| 25% | 0.812 | 0.562 | 0.431 |
| 50% | 0.812 | 0.567 | 0.550 |
| 75% | 0.812 | 0.651 | 0.731 |

At 50% the snapshot core carries on average **4.44 features that will
not be in the final core**, vs only 1.19 final features still missing.

## Verdict

**CLAIM NOT SUPPORTED AS STATED — and not killed.** Pre-stated claim:
≥80% overlap (Jaccard) at 50%. Measured: **0.541**. Kill line was
<0.50; 0.541 sits just above it. So assumptions do **not** crystallise
first under the symmetric (Jaccard) reading: the mid-refinement core
is an over-inclusive draft — most of the final core is already present
(recall 0.854 at 50%, which would have passed an 80% bar had the
claim been stated as recall), but it is diluted by transient features
that later leave, and Jaccard keeps rising through 75% (0.656) without
reaching 0.80 even there. Crystallisation here is **late and
subtractive**: the process prunes more than it adds after the midpoint.

The one genuinely early-crystallising component is the **floor
structure**: floor features are at Jaccard 0.812 already at 25% and
do not move thereafter — the constraint-facing structure (which
coordinates sit on their reserve floor) forms first, while the
ranking/support structure (top-3, support) forms late. That split is
plausibly the constraint-native signature: the law's footprint is
visible early; the sample's own preferences are not.

## Honest negatives

- The headline claim failed on its pre-stated metric. Reporting the
  recall number as a pass would have been metric-shopping; it is
  reported as context only.
- Exact-score predictor only — no learned model; a learned score's
  errors could move the curve either way (the crate's own RESULTS.md
  makes the same caveat for its findings).
- One regime (mild mixture, d=8, 50 steps, Tangent mode). The hard
  regime and other modes were not swept; n=16 seeds is a lane-sized
  sample, not a census.
- Snapshot definition is the projected clean estimate, not the noisy
  iterate x_t (which is off-simplex by design and has no meaningful
  floor/support core). This choice was pre-registered.

## Reproduce

```sh
cargo run --release -- results.json   # one command, seeded
python3 analysis.py results.json
```
