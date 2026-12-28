# Dory seed-picker pilot — results (2026-12-27)

Experiment package: **SuperInstance/dory-seedpicker** (this is paper
10's open question 2 with the picker replaced by a looped model:
can a picker whose carry-over is its trace beat 1.5× random within
two seasons, and does picking quality scale with loop count?).
Full record — results JSON, arm log, probe, and the long-form
results note with all deviations — lives in that repo:
`results-20261227-225811.json`, `PILOT-2026-12-27.md`.

## What ran

Dory2.0-4B (BF16 GGUF, sha256 `9cbc59e3…ccd17`, hash-verified)
served by the llama.cpp PR #32766 build on the Thor; loop count set
per arm at server launch (`dory2.num_loops` override, reasoning
off, raw completion, temperature 0). Arms k1, k4, k1-distilled,
random; 2 seasons × 6 tasks; B = 12; τ = −0.85; both worlds.
Wall ≈ 4 h 9 min on a GPU shared with resident services.

## Numbers (certified-success-per-budget)

| world | arm | S1 | S2 | wasted / 144 |
|---|---|---|---|---|
| geometry | k1 | 0.0000 | 0.0000 | 144 |
| geometry | k4 | 0.0000 | 0.0139 (1 cert) | 140 |
| geometry | k1-distilled | 0.0000 | 0.0000 | 143 |
| geometry | random | 0.0139 | 0.0000 | — |
| scrambled | k1 | 0.0000 | 0.0000 | 144 |
| scrambled | k4 | 0.0000 | 0.0000 | 140 |
| scrambled | k1-distilled | 0.0000 | 0.0000 | 144 |
| scrambled | random | 0.0139 | 0.0417 (3 cert) | — |

## Verdicts (pre-registered K1–K5, as printed by the harness)

- K1 SURVIVES (k4 S2 0.0139 vs k1 0.0) — formal only; zero baseline.
- **K2 FIRES — the geometry-learning claim is dead at this scale:**
  geometry slope 0.0139/season vs scrambled 0.0000 (needed > +0.02).
- K3 SURVIVES (best LLM S2 0.0139 vs random geometry-S2 0.0) —
  formal only; zero baseline. Random's scrambled-S2 cell (0.0417)
  beat every LLM cell in the pilot.
- K4 NOT EVALUABLE (needs 4 seasons). K5 NOT EVALUABLE (needs
  k1-long, 3 seasons).
- The package's survival direction is **not met** (K2 fired; slope
  margin 0.0139 < the required 0.05; K5 unevaluable). The
  looped-picker substrate claim does not advance to a real-family
  test on this evidence.

## What the pilot actually measured

Format compliance, not picking. 855 of 864 LLM proposals were
wasted (malformed or repeated): at k=1 the model echoes the
instruction text in raw-completion mode and never emits a parseable
seed (0 valid proposals in either world — its two worlds are
byte-identical runs, token count 22,942 in both, because no valid
(seed, score) pair ever enters the history). k4 produced 8 valid
proposals and the pilot's only LLM certified success. Until a
picker can answer in format, season-over-season learning has
nothing to accumulate.

Implication for paper 10's open question 2: **unanswered as posed,
negative as served.** A chat-template serving variant (the package's
`hf` backend applies the template) is a different experiment
requiring its own pre-registration; this pilot's numbers do not
transfer to it. The seed-geometry findings of the original harness
(kernel picker, continuity r = 0.706) and the H2 real-family result
stand untouched — this pilot's failure is in the serving layer,
not in the world.
