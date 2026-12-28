# Follow-up: guarded-mixture e-process — crash cured, guard pays for itself on this stream

**Lane:** ProArt (RTX 4050 Laptop, 6 GB, WSL) · **Date:** 2026-12-27
**Parent experiment:** `decision_microtrain.py` / `result_cpu.json` / `result_cuda.json` (same folder)
**This follow-up:** `decision_microtrain_guarded.py`, `result_guarded_cuda.json`, `result_guarded_cpu.json`, `VERDICT_RULE.txt`

## The deficit being fixed

In the original run, the plug-in e-process over the covariate-shifted stream
climbed to log10 E ≈ 113 and then crashed to **exactly zero** on one
confidently-wrong sample (final `log10 E = -inf` on both CPU and CUDA runs).
Two distinct failures are stacked in that one event, and this follow-up
separates them:

1. **Numerical artifact.** The naive construction materialises the float32
   softmax probability of the true label and takes its log. On the fatal
   sample that probability underflows to exactly `0.0`, so the factor is
   exactly 0 and the product process is dead forever — even though the true
   model probability is positive.
2. **Statistical fragility.** Even in exact arithmetic, a plug-in betting
   process can lose an unbounded number of dex to a single sample. For
   fleet alerting that is the real defect: one bad sample can erase any
   amount of accumulated evidence, with no bound stated in advance.

## The guard

Per-step factor, with ε = 0.01 fixed a priori:

```
e~_i = (1 − ε) · e_i + ε · 1,    e_i = P_model(y_i) / 0.5
```

Every step, (1−ε) of the stake follows the plug-in strategy and ε follows
the no-bet strategy (factor identically 1). Computed in log space from
`log_softmax` via `logaddexp`, so float underflow cannot reintroduce a
spurious zero.

**Validity (why this is still an e-process).** A convex mixture of
e-processes is an e-process. Both components are valid conditional
e-values under the base-rate null (labels = fair coin flips, head frozen
before the stream): E[e_i | past] = Σ_y 0.5 · P_model(y)/0.5 = 1, and
E[1 | past] = 1. Hence E[e~_i | past] ≤ 1, the product is a nonnegative
supermartingale, and Ville's inequality applies unchanged. Direct
consequence of the construction: e~_i ≥ ε always, so **no single sample
can multiply E by less than ε** — the worst one-step loss is
|log10 ε| = 2 dex, stated before any data is seen.

Three variants are computed on the *same* trained head and *same* streams
in a single run (naive = original construction; stable = plug-in with
log-space numerics only, no mixture; guarded = the mixture), so all
comparisons are internal. Protocol otherwise identical to the original:
same seed (20261227), data order, init, 1500 steps, band selection,
shift 0.9 on dims 0–3.

## Verdict rule (pre-stated, before the run — see `VERDICT_RULE.txt`)

CURED requires **all** of: (a) shifted guarded min log10 E > −300;
(b) shifted guarded worst single-step drop ≤ 2.05 dex; (c) in-distribution
final log10 E cost ≤ 2% relative to naive (same run); (d) in-distribution
steps-to-(log10 E ≥ 2) inflation ≤ 25%.

## Results — CUDA (RTX 4050, primary)

Selective risk / coverage are **unchanged** from the original run, exactly
as they should be (the guard touches only the e-process): in-distribution
0.0035 at 0.9322 coverage; shifted 0.0131 at 0.8724 coverage. The naive variant reproduces the original CUDA numbers to the
reported precision (in-dist final log10 E 5405.7; shifted max 113.2, final
−inf), confirming the protocol was replicated.

| stream / variant | final log10 E | max | min | worst 1-step drop | hit zero | steps to log10 E ≥ 2 |
|---|---|---|---|---|---|---|
| in-dist naive | 5405.7 | 5405.7 | 0.301 | 6.35 dex (step 10909) | no | 7 |
| in-dist stable | 5405.7 | 5405.7 | 0.301 | 6.35 dex (step 10909) | no | 7 |
| in-dist guarded | **5428.8** | 5428.8 | 0.299 | **2.00 dex** (step 10909) | no | 7 |
| shifted naive | **−inf** | 113.2 | −inf | −inf at step 481 | **yes, step 481** | 7 |
| shifted stable | 4522.9 | 4523.0 | 0.301 | 7.36 dex (step 481) | no | 7 |
| shifted guarded | **4717.9** | 4717.9 | 0.299 | **2.00 dex** (step 481) | **no** | 7 |

Reading of the three-way split:

- **Stable numerics alone resurrect the process** (shifted final 4522.9
  instead of −inf): the literal zero was a float32 artifact. But the
  stable process still takes a 7.36-dex hit from the single fatal sample,
  and nothing bounds that hit in general — a more extreme logit gap makes
  it arbitrarily large.
- **The mixture caps the damage at exactly the construction bound.** The
  very step that killed the naive process (shifted step 481) costs the
  guarded process exactly 2.00 dex — |log10 ε| — and the guarded minimum
  over the whole shifted trajectory is log10 E = 0.299, i.e. the process
  never even falls back to E ≈ 1 after its first step.
- **The guard paid for itself on this stream.** In-distribution, guarded
  final evidence (5428.8) is *higher* than naive (5405.7): the 1%-stake
  tax on ordinary steps is outweighed by floored losses on the
  confidently-wrong kept samples that occur even in-distribution (naive
  worst in-dist drop 6.35 dex). Under shift the same effect is larger
  (guarded 4717.9 vs stable 4522.9). This sign is a property of this
  stream's loss profile, not a theorem — the pre-stated bound was
  one-sided (cost ≤ 2%) and is met with margin either way.
- **Detection speed is untouched:** all variants cross log10 E ≥ 2
  (E ≥ 100, Ville α = 0.01) at step 7 on both streams.

CPU run (`result_guarded_cpu.json`) shows the identical pattern: naive
reproduces the original CPU numbers (5401.4 in-dist; shifted max 112.5,
final −inf, first zero at step 487); guarded shifted min log10 E = 0.299,
worst drop 2.00 dex, final 4693.8; in-dist guarded 5429.3 vs naive 5401.4;
detection at step 7 throughout.

## Verdict

**CURED** — all four pre-stated conditions hold, on both devices:

- (a) shifted guarded min log10 E = 0.299 > −300; E never hits zero; ✔
- (b) shifted guarded worst single-step drop = 2.00 dex ≤ 2.05; ✔
- (c) in-dist evidence cost = −0.43% (a gain of 23.1 dex) ≤ 2% bound; ✔
- (d) detection delay inflation = 0% (7 steps, all variants) ≤ 25%. ✔

The guarded mixture (ε = 0.01) is the recommended default for any
fleet-alerting use of this head: the alerting process now has a
pre-stated worst-case one-sample loss of 2 dex and cannot be zeroed by
construction, at no measured evidence or detection cost on this protocol.

## Process notes / disclosures

- Run environment: `~/ml/.venv`, torch 2.14.1+cu126, vs the original
  lane environment (torch 2.6.0+cu124) used for the first micro-train run
  and the paper-09 probe. The
  naive variant reproduced the original run's headline numbers to
  reported precision on both devices, so the comparison is not sensitive
  to the version change at this scale; disclosed rather than hidden.
- The verdict rule was written to `VERDICT_RULE.txt` and timestamped on
  the ProArt (`verdict_rule_timestamp.txt`, kept on-box) before the
  guarded script was executed.
- Guard design space not explored here: per-step ε schedules, mixtures
  over several betting fractions (growth-optimal hedging), and guarding
  at the abstention band instead of the factor. ε = 0.01 was the single
  pre-committed design; tuning ε on the shifted stream would invalidate
  the "pre-stated" reading of the result.
