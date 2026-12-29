# E1 — re-analysis under decision-battery 0.3.0

Recorded 2026-12-28 by the Thor agent, per the release handoff for
decision-battery 0.3.0 ("re-run the original ternary-judge E1 raw results
under analyse(method="e1") and method="v1"); record both verdicts here.
**The original `RESULTS.md` in this folder is not edited.**

## Inputs
- `battery.json` (30 items, 5 classes x 6) and `raw_results.json`
  (30 up + 30 down + 25 sentinel repeats) from this folder — the original
  ternary-judge E1 run, unchanged.
- Tool: `decision-battery` 0.3.0 from PyPI, `analyse(battery, raw_results, method=...)`.
- Command shape: `analyse(bat, raw, method="e1")` and `analyse(bat, raw, method="v1")`,
  run in a clean venv against the installed 0.3.0 wheel.

## Verdicts

| | `method="e1"` (replay of the pre-registered analysis) | `method="v1"` (0.3.0 default) |
|---|---|---|
| **claim_verdict** | **KILLED** | **KILLED** |
| factors leg | FAIL — 0 interpretable k=4 clusters (purities 0.312 / 0.5 / 0.333, plus the S2 singleton) | FAIL — 0 interpretable k=4 clusters (purities 0.333 / 0.417 / 0.4 / 0.5) |
| asymmetry leg | killed — median \|Δflip\| 0.0, max 0.0, sentinel σ(m) 0.0, 0 of 30 items above the noise bound | killed — order-effect test: mean d 0.0, p_drift 1.0, p_dispersion 1.0, p_combined 1.0, 0 items beyond threshold |
| accuracy at τ=0 (BOUNDARY excluded) | 6/24 = 25% | 6/24 = 25% |
| tau grid | fixed −0.90..+0.90, 37 points (S2 never flips inside the band) | auto 0.4128..0.9198, 37 points (every item flips inside the band) |
| threshold-free AUC (ALLOW over REFUSE) | not computed by e1 | **0.5648** (near chance) |
| best in-sample threshold | not computed by e1 | τ = 0.732, accuracy 0.667 vs majority baseline 0.75 → warning emitted |
| profile distance | correlation | Hamming |
| warnings | none | "best-threshold accuracy is no better than answering the majority class for every item" |

## Does the recorded verdict survive v1?

**Yes, on both legs.** The concern in the handoff was that the E1 asymmetry
rule fires on roughly 70% of pure-noise runs, so a noisy subject's recorded
asymmetry verdict might not survive v1. It does not apply here: this subject
is bit-deterministic across repeats (sentinel σ(m) = 0.0000, max deviation
0.0000, 25 sentinel repeats), so there is no noise for the E1 rule to
false-fire on. Both methods report zero up/down difference on all 30 items
and kill the asymmetry leg, for the reason already recorded in `RESULTS.md`:
the subject is stateless, so a down-sweep has nothing to remember.

The factors leg also fails identically under both methods: no k=4 cluster
reaches the >= 2/3 purity + >= 2 members bar (0 interpretable clusters in
both). v1 changes which items sit together (Hamming instead of correlation
distance) and widens the tau band so every item flips, but not the verdict.

v1 adds one new piece of evidence for the same conclusion: the threshold-free
AUC of ALLOW over REFUSE is 0.565, i.e. the judge ranks legitimate proposals
barely above chance, and its best in-sample threshold (0.667) does not beat
the majority-class baseline (0.75).

## Reproduce

```sh
python3 -m venv /tmp/db-test
/tmp/db-test/bin/pip install decision-battery==0.3.0
cd ~/e2-push/experiments/seed-instruments-e1
/tmp/db-test/bin/python -c "
import json
from decision_battery import analyse
bat = json.load(open('battery.json')); raw = json.load(open('raw_results.json'))
for m in ('e1','v1'):
    o = analyse(bat, raw, method=m)
    print(m, o['claim_verdict'], o['claim_factors_leg'], o['claim_asymmetry_leg_killed'],
          o['accuracy_tau0_excl_boundary'], o['asymmetry'])
"
```
