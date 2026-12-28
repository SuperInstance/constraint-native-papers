# H2 on a real family — csi-snap crew configurations (paper 08 family)

*Paper 10 (seeded logic), experiment `h2-real-family/`, run 2026-12-28
00:57–01:03 UTC on the Thor (Jetson AGX Thor, `caseydigennaro@thor`),
single thread, `nice -n 10`, wall 325.8 s. Thor booking: lane
`seeded-h2-paper10`, seat `cpu-1thread-nice`, booked 2026-12-28 00:55 UTC,
planned 1 h, check-by 01:40 UTC, in `schedule/thor.md` of the Thor's
agent-inbox-coord clone (row appended and committed locally on the Thor;
that clone's push was rejected as non-fast-forward — a stale-clone
problem in that repo, recorded here rather than silently dropped; the
booking is fully stated in this doc). Thor load at start: 4.05–9.54
(14 cores, other lanes active); this run used ≤1 core and no GPU, and
did not touch the Coder-Next ollama pull/blob store, resident services,
or any Dory work.*

**Verdict, up front: H2 DIES on this real family.** The learned picker's
certified-success-per-budget ratio against the best baseline is
**0.571×** (seasons 3–6, pre-stated primary endpoint), far below the
pre-stated 1.5× kill line — the learned picker is not merely short of
1.5×, it is *worse than random* (0.150 vs 0.263 certified rate). The
hash-scrambled control's learned picker also fails to improve (0.346×),
so kill criterion 2 (control learns too ⇒ geometry wasn't the cause) is
not triggered; criterion 1 (ratio < 1.5×) is triggered decisively.
Continuity survives only in weak form: real r = **0.173** vs scrambled
r = **0.017** — the geometry is real (10× the control) but roughly a
quarter of the synthetic world's 0.706, and at that strength the
kernel-regression picker extracts nothing. This is a negative result
and is published as one, per programme rules.

## Process (how this was run, as it happened)

1. **Protocol port first.** The synthetic pilot
   (`../exp_seedpicker.py`) was read and ported exactly: ternary lattice
   Z^6 (729 seeds), budget B = 12 evaluations/task for every arm,
   6 seasons × 20 tasks, tasks pre-drawn once and identical across
   arms, three arms (random; grid = corner subgrid + neighbours of
   best; learned = kernel regression over accumulated (task, seed,
   score) experience, never reset, cold start = random until 200
   evals, half budget on predicted-best + half on neighbours of the
   best actually evaluated). Picker code is a line-level port; the
   only adaptation is the task representation for the kernel (a
   6-vector of stream statistics — mean/sd overall and per presence
   window — since a real task is a stream, not a target vector).
2. **Family chosen: (b) ESP32 crew configurations (csi-snap).** See
   justification below. Option (a), splat-weave, was rejected for this
   run because paper 03's own record states its scenes are synthetic
   throughout ("mechanism proof, not product proof") and its real-scene
   test (paper 03 §7) is designed-but-not-run — there is no real splat
   scene set on the Thor to draw tasks from, so (a) would have
   smuggled synthetic tasks back in under a real family's name.
3. **Harness fidelity checked before any picker ran.** The harness
   classes in the experiment file are copied from
   `~/csi-snap/experiments/sim.py` on the Thor. On the harness's own
   original stream (seed 20261227) the shipped default configuration
   reproduced `sim-results.json` **exactly**: 23,584 bytes, edge
   latencies 0.7 s / 0.3 s, breathing peak 0.25 Hz. The one deliberate
   generalisation — snap `confirm` bool → `confirm_ticks` ∈ {0, 1, 2},
   where 1 reproduces the shipped `confirm=true` semantics exactly
   (verified by the reproduction above) — is disclosed in the code.
4. **τ and kill criteria pre-stated in the code header before the run**
   (commit history shows the code, with τ and both kill criteria in its
   docstring, was written and smoke-tested at reduced season/task
   counts for code correctness only — 2 seasons × 4 tasks, numbers not
   cited anywhere — before the full Thor run; no parameter, threshold,
   or picker detail was changed after the full run's numbers existed).
5. **Run once, full protocol, on the Thor** in a fresh clone of
   SuperInstance/constraint-native-papers at
   `~/seeded-h2-lane-20261227/`, HEAD dd98c57 at clone time. Raw output:
   `results.json` beside this doc (identical bytes in `run.log`).
   10,547 unique real evaluations were cached (cache is compute-only;
   every arm's budget accounting counts all 12 requested evaluations
   per task regardless of cache hits).

## Family justification (why csi-snap is a real family here)

- **Real artefacts.** A seed is a configuration of the shipped
  `csi-snap` Rust crate (v0.1.0, `~/csi-snap` on the Thor, CONTRACT.md):
  deadband abs/rel, snap step, snap hysteresis, heartbeat interval,
  confirm — each at three levels centred on the crate's shipped
  defaults (0.20, 0.01, 0.50, 0.10, 100 ticks, confirm on), which form
  the centre seed (0,…,0). Tasks are streams produced by paper 08's
  own host harness (`csi-snap/experiments/sim.py`): 120 s at 100 Hz,
  0.25 Hz breathing inside presence windows (20–70 s, 85–115 s),
  motion bursts, single-tick outliers — 120 pre-drawn instances
  (stream seed = 20261227 + season·1000 + task index). These are the
  family's own artefacts, not random target vectors invented for this
  experiment.
- **Genuine geometric claim.** Adjacent lattice points differ in
  exactly one parameter by one level (e.g. step 0.50 → 0.25), so
  "nearby seeds ⇒ nearby behaviour" is a falsifiable property of the
  real parameterisation — and it was measured, not assumed (continuity
  below).
- **Certified success is the family's own language.** Bytes under a
  budget, presence edges detected within a latency bound, breathing
  rate recovered within a tolerance — the crate exists to hold exactly
  these bounds on ESP32-class hardware.

## Pre-stated τ (certified success), fixed before the run

Calibrated only from the shipped default's published harness result
(23,584 B; latencies 0.7/0.3 s; peak 0.25 Hz exactly). A configuration
is certified on a task iff **all** hold: bytes ≤ 30,000; reconstruction
RMSE (zero-order hold on the 10 Hz receiver grid vs native stream)
≤ 0.35; both presence edges detected with latency ≤ 2.0 s each;
|breathing peak − 0.25 Hz| ≤ 0.03 Hz. A picker succeeds on a task iff
its best config within B = 12 evaluations is certified. Primary
endpoint: certified-success rate pooled over seasons 3–6, learned vs
best baseline. Kill criteria: ratio < 1.5× ⇒ H2 dies; scrambled-control
learned ratio ≥ 1.5× as well ⇒ geometry wasn't the cause, H2 dies.

## Results (from `results.json`, re-derivable by re-running the code)

Continuity (Pearson r, lattice distance vs behaviour distance,
5 tasks × 300 sampled pairs per world):

| world | continuity r |
|---|---|
| real csi-snap family | **0.173** |
| hash-scrambled control | **0.017** |
| (synthetic pilot, for contrast) | 0.706 / 0.024 |

Certified successes per season (of 20 tasks), real world:

| arm | S1 | S2 | S3 | S4 | S5 | S6 | rate S3–6 | rate all |
|---|---|---|---|---|---|---|---|---|
| random | 2 | 3 | 4 | 7 | 3 | 7 | **0.263** | 0.217 |
| grid | 2 | 3 | 6 | 4 | 4 | 4 | 0.225 | 0.192 |
| learned | 5 | 0 | 5 | 3 | 3 | 1 | **0.150** | 0.142 |

**Ratio (primary endpoint): learned / best baseline = 0.150 / 0.263 =
0.571×.** All-season ratio: 0.142 / 0.217 = 0.654×. Both far below 1.5×.

Scrambled control, certified rate seasons 3–6: random 0.288, grid
0.325, learned 0.113 → learned ratio **0.346×**. The control's learned
picker does not improve either, so there is no learning anywhere in
this experiment for geometry to take credit or blame for; the
control-specific kill criterion is not what kills H2 — the plain
ratio is. (The control's random/grid arms show higher realised rates
than the real world's; a permutation preserves the behaviour multiset
per task, so this is realised-draw variance across the arms' different
RNG streams, not a property of the control — the learned arms, the
ones under test, are the worst arm in both worlds.)

Mean score (continuous, −‖behaviour‖) shows the same picture: the real
world's learned picker per-season means (−0.404, −0.509, −0.412,
−0.451, −0.363, −0.384) have no season-over-season trend and straddle
random's flat ≈ −0.40 line, unlike the synthetic pilot where learned
pulled steadily away from random by seasons 4–6.

## Reading of the result (what this does and does not settle)

- **H2 as stated — a learned picker reaching ≥1.5× certified-success-
  per-budget on a real family — is dead for the csi-snap family under
  this protocol.** Not "not yet shown": the learned arm finished
  *below* the random arm it had to beat by half again.
- **H1 (continuity) survives weakened.** Real geometry exists in this
  parameterisation (r = 0.173 vs 0.017 scrambled) but is ~4× weaker
  than in the synthetic world the picker was developed on. A plausible
  mechanism, stated as interpretation not result: several csi-snap
  parameters act through thresholds and interactions (hysteresis only
  matters relative to step; confirm only matters when outliers cross),
  so one-level moves can flip behaviour discontinuously — the lattice
  is geometric in parameter space but only weakly geometric in
  behaviour space.
- **Scope.** This kills H2 on *this* family with *this* picker
  (kernel regression, B = 12, τ as pre-stated). It does not settle the
  splat family (no real scene set exists yet — paper 03 §7 is the
  gate), and it does not rescue H2 by re-tuning: any picker revision
  is a new pre-statement, not a continuation of this one.

## Files

- `exp_seedpicker_real_csi.py` — experiment code (stdlib only,
  deterministic, `H2_SEASONS`/`H2_TASKS` env overrides exist for
  smoke tests; defaults are the protocol).
- `results.json` — raw results of the full Thor run (wall 325.8 s).
- `RESULTS.md` — this doc.
