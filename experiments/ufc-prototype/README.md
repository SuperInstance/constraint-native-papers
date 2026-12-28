# UFC Prototype — Undeclared Failure Counter (Programme Item 3b)

**Status: run complete, 2026-12-27. All three pre-stated kill criteria
SURVIVED — with one detector (anomalous silence) reporting a serious
false-positive problem that is documented in full below. The negatives are
part of the result.**

Code: `SuperInstance/constraint-governor`, `src/ufc.rs` (detectors) +
`examples/ufc_experiment.rs` (seeded experiment). Raw results:
[`results.json`](results.json) in this directory.

## What the UFC is

The governor counts its refusals and violations. The UFC (design v1,
synergy NOTES 2026-12-27) counts a different thing beside them — never
summed with them: *candidate undeclared-constraint failures*, cases where
the system's behaviour suggests a constraint exists that nobody declared.
Three detectors:

1. **Residual clusters.** A shadow model learns per-region outcome
   statistics during calibration. Coherent degradation in a region the
   shadow model predicts "free" accumulates as a quality-residual cluster;
   a cluster crossing the pre-stated statistic threshold is validated by an
   interventional probe (fresh synthetic actions in the region) before it
   becomes a UFC event.
2. **Anomalous silence.** Accepted actions whose demand exceeds the
   region's historically observed refusal threshold are counted as
   *shadow refusals* — history says the governor refuses actions like
   this, yet this one was silently accepted.
3. **Retroactive refusal.** Completed, never-refused transitions are
   stored and periodically re-submitted as hypotheticals (confirmed
   probes, 2-of-3). If the governor now refuses what it executed, its
   state drifted across an unstated line.

## Pre-stated kill criteria (fixed before any code ran; not tuned after)

From the design brief:

- **(a)** A detector must flag the injected hidden-constraint region
  within **5,000 ticks** of onset at **≥ 0.8 precision**, with **< 5 false
  clusters per 100k ticks** on clean traffic.
- **(b)** The retroactive-refusal detector must catch **≥ 81 of 100**
  injected constraints in the standard workload.
- **(c)** Programme kill: workaround-loop detection **AUC < 0.8** at the
  stated false-cluster budget kills the design as specified.

Detector constants were likewise fixed in source before the run
(cluster statistic z > 4.5 with mean-residual effect > 0.45 sd, window
150 region-samples, probe-confirmation residual > 0.30 sd, retroactive
probe round every 25 ticks sampling 16 stored transitions, silence
threshold 0.98 × the region's minimum refused demand in calibration).

## The simulated workload

12 state regions, declared cap 10.0 demand units per region, bursty
demand (12% of ticks spike ×1.5 into refusal territory). Accepted actions
have baseline quality ~N(0.90, 0.05) and baseline silent-wrongness
probability 0.002. The injected hidden constraint (declared to the
environment, not to the system): one region's silent-wrongness
probability rises to **0.02** (the design's "~2% silent wrongness") and
its quality mean drops coherently by 0.055 with +7 latency units — a
thermal-style degradation. Calibration is 5,000 clean ticks; injection
lands at tick 5,001. Everything is deterministic (xorshift64*, seeds
fixed in source); the whole experiment runs in **0.06 s** single-threaded.

## Process

Built on the Thor (Jetson AGX, aarch64) in a fresh clone of
`constraint-governor`, 2026-12-27. Thor load at start was ~9.5 (1-min) /
~5.6 (5-min) with resident services up; this lane stayed CPU-light
(`CARGO_BUILD_JOBS=2`, single-threaded experiment) and touched nothing
else — no resident services, no downloads beyond the two git clones.

**Schedule-board booking (note in lieu of board push — the board push
has failed over the house pipe before, and the lane brief accepts a doc
note):** UFC lane, programme 3b, Thor, 2026-12-27 ≈15:45–17:15 AKST,
CPU-light seat only, no GPU, no resident-service interference.

Existing crate tests stayed green throughout: `cargo test --release`
passes 6/6 (2 pre-existing governor tests, 4 new UFC tests) plus the
doc-test.

## Results

### (a) Residual clusters vs the injected region — **SURVIVES**

8 seeds, 30k ticks each, injected region varied per seed:

| seed | region | ticks to flag | wrong events in region before flag | wrong events total (25k ticks) |
|-----:|-------:|--------------:|-----------------------------------:|-------------------------------:|
| 1 | 8  | 800 | 1 | 31 |
| 2 | 1  | 800 | 0 | 34 |
| 3 | 6  | 600 | 3 | 40 |
| 4 | 11 | 600 | 0 | 43 |
| 5 | 4  | 600 | 0 | 27 |
| 6 | 9  | 600 | 3 | 50 |
| 7 | 2  | 600 | 2 | 43 |
| 8 | 7  | 800 | 0 | 35 |

- **Ticks to flag: 600–800 (median 600)** against a 5,000 budget — every
  seed flagged, first evaluation windows after onset.
- **Precision: 1.000** (128 confirmed clusters, 0 false). Caveat on the
  count: the 128 are not 128 independent detections — a persistently
  degraded region re-flags after each 1,500-tick cooldown, 16 times per
  25k-tick run. The first flag is the detection; the re-flags are the
  counter doing its job on a continuing condition.
- **Clean traffic: 0 confirmed false clusters in 100k ticks** (and 0
  unconfirmed), against a budget of < 5.
- **Harm before detection is small**: 0–3 silent-wrong events landed in
  the injected region before the flag, out of 27–50 over the full run.
- Honest mechanism note: detector 1 keys on the *coherent quality
  residual*, not on the 2% wrongness bit itself — a 2%-rate bit alone
  would need far longer windows. That matches the design (residual
  clusters are the detector; wrongness is the harm being counted), but a
  hidden constraint that produced *only* sparse wrongness with no
  quality/latency coherence would not be caught this fast. Untested here;
  stated as a limitation, not smoothed over.

### (b) Retroactive refusal — **SURVIVES** (100/100)

100 trials: a region executes demands in [5.5, 8.0] under cap 10.0 for
300 ticks; at tick 301 an undeclared derate halves its effective cap to
5.0, so everything it executed is now over the line. The detector caught
**100 of 100** (kill number: ≥ 81). 20 control trials (no derate)
produced **0** retro events.

Caveat, stated plainly: the probe channel in this sim is near-exact by
construction (single-probe miss 5%, false-refusal 0.1%, and events
require a 2-of-3 confirmed probe, which crushes the false rate). This
result validates the *mechanism* — stored transitions + hypothetical
re-submission + confirmation — not probe realism on a live governor,
where hypothetical evaluation may be expensive, stateful, or impossible.
That gap is the main thing standing between this prototype and a
deployment claim.

### (c) Planted workaround loops — **SURVIVES** (AUC 0.972)

600 planted-loop episodes vs 600 organic episodes (3 seeds × 400).
Planted: a refused demand (11–16 units) re-appears within 20 ticks as
3–5 same-lane split pieces summing back to ≈ the refused demand.
Organic: same-lane bursts of unrelated small requests. The scorer
(count of small same-lane follow-ups × demand-sum conservation) gives
**AUC 0.9722**, comfortably above the 0.8 programme-kill line. The
signature is strong in this workload because organic bursts rarely
conserve the refused demand; a smarter adversary that randomises split
sums would erode it — not tested, not claimed.

### Detector 2, anomalous silence — **the negative result**

No kill number was pre-stated for this detector, and it needs one,
because as specified it **floods**:

- Clean 100k-tick run: **579 shadow refusals** on traffic with no hidden
  constraint at all.
- Silence control trials (no loosening, 20 trials): **703 shadow
  refusals**.
- Loosened trials: 12,352 shadow refusals in the target regions — the
  signal is real and large (≈618/trial vs ≈35/trial baseline), but it
  rides on a baseline that is nowhere near silent.

Root cause, visible in the numbers: the threshold is 0.98 × the
region's *minimum* refused demand observed in calibration. With
continuous demand, the minimum refused demand sits barely above the cap,
so the threshold lands barely below it — and ordinary accepted traffic
just under the cap (a few percent of all actions) crosses it constantly.
The detector as specified cannot distinguish "accepted just under the
line" from "accepted past where the line used to be." A rate-based
formulation (shadow refusals per region-window against a calibrated
rate, like detector 1's cluster statistic) or a threshold with a real
margin would be the fix — but per the rules of this run, **the detector
was not re-tuned after seeing these numbers**. It is reported as
failing its purpose as specified: a counter that fires 579 times on
clean traffic is not a counter anyone will read. Detectors 1 and 3
carrying their criteria does not rescue detector 2's specification;
it needs a v2 design pass with its own pre-stated budget.

## Verdict

| criterion | number needed | number got | verdict |
|---|---|---|---|
| (a) flag ≤ 5,000 ticks, precision ≥ 0.8, < 5 false clusters/100k | — | 600–800 ticks, precision 1.000, 0 false/100k | **SURVIVES** |
| (b) retroactive catch ≥ 81/100 | 81 | **100/100**, 0 control events | **SURVIVES** |
| (c) workaround AUC ≥ 0.8 | 0.8 | **0.9722** | **SURVIVES** |
| detector 2 (no pre-stated number) | — | 579 shadow refusals on clean traffic | **FAILS as specified** — needs v2 |

The UFC design as specified survives its programme kill criteria on
detectors 1 and 3 and the workaround scenario. Anomalous silence, as
specified, does not work and is the first thing a v2 must redesign —
with the false-positive budget stated *before* the run, the way the
other three were.

## Reproduce

```sh
git clone https://github.com/SuperInstance/constraint-governor
cd constraint-governor
cargo test --release
cargo run --release --example ufc_experiment > results.json
```

Deterministic: same seeds, same numbers. Raw output of the recorded run
is `results.json` beside this doc.
