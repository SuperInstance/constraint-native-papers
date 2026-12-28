# E3 — Text Seed Array + Assumption Excavation: RESULTS

**Estimation header:** SIZE M · Predicted ~55 min wall · Actual ~2 h 50 min elapsed
(SSH tunnel to Thor repeatedly stalled; generation itself was fast: 24 runs ≈ 10 min).
Driver: embedding instrument had to be substituted mid-run (see honest negatives).

**Pre-stated claim:** ≥3 excavated assumptions present (semantically) in ≥20/24 runs,
not stated in the question, that no single run stated *as* assumptions; at least one
genuinely load-bearing. **Kill:** invariant core = only restatements of the question's premises.

## Setup
- Model: **Qwen3-Coder-30B-A3B-Instruct**, llama-server :8001 on Thor, temperature 0.8 fixed.
- Seeds declared in advance: 1–24 (run *i* uses seed *i*). Fixed prompt: `prompt.txt` (verbatim).
- Question: should the fleet crystallise the game-night GM's grounding rules into
  mechanistic code, or keep them simulated by a model? (default question from the task;
  design corpus: synergy-brainstorming NOTES/2026-12-27-dory-jepa-stage-experiments.md §10)
- Embeddings: jev-rack has **no text embedder** (I-JEPA image / V-JEPA2 video / intuition
  judge only) and ollama `/api/embed` returned 501 for every local model, so semantic
  distances use **all-MiniLM-L6-v2** (mean-pooled, run locally on Thor). Instrument
  substitution stated plainly, per task rules.

## Sturdiness (24 runs, 276 pairs)
- Semantic cosine similarity: mean **0.815** (distance 0.185), min 0.665, max 0.907, std 0.047.
- Surface (token Jaccard) distance: mean **0.735**, min 0.607, max 0.826.
- Reading per design §10.5: high surface variance + low semantic variance = **DURABLE** —
  with the rut caveat below.
- **Positions vs phrasings:** headline recommendation is unanimous — **24/24 "keep the
  rules simulated by the language model"** (verified by headline grep, not only by the
  temp-0 same-model classifier, which also said 24/24 B). So: **1 distinct headline
  position, 24 distinct phrasings.** Substantively there is a minority shading: roughly
  4–9 runs concede a thin code *validation layer* for dice/character limits while keeping
  the B recommendation — **2 substantive positions** (pure simulation vs simulation +
  validation checks).

## Excavated assumption list (invariant core)
Presence = lexical theme family over the full run text, cross-checked against temp-0
extracted atomic claims (`claims.json`). The question stated only: sheets bind claims,
dice are measured, predictions are scored, refusals are clean/explicit, and the sessions
are an engineering rehearsal tool. **None of A1–A7 appears in the question.** No run
contains the word "assum*" (0/24 files) — no run flagged any of these as an assumption;
all were asserted as facts/reasons.

1. **A1 (24/24)** The grounding rules are fundamentally interpretive: applying them
   requires judging intent and context, so they are not mechanically decidable.
2. **A2 (24/24) — load-bearing** Game night's value lies in creativity, emergence and
   flexibility; rigidity would destroy the very thing the rules protect.
3. **A3 (24/24)** The rules will keep evolving, and code is expensive to change while
   prompts are cheap — a maintenance asymmetry favouring simulation.
4. **A4 (24/24)** Mechanistic enforcement produces false precision / a false sense of
   control; determinism here is epistemically misleading.
5. **A5 (23/24)** A prompted language model is reliable enough at applying the rules;
   prompt/training consistency is adequate. (No run offered any evidence for this.)
6. **A6 (21/24)** The sessions' worth depends on human-like collaborative judgment
   (human-in-the-loop).
7. **A7 (20/24)** Edge cases and novel situations are frequent and central, not rare
   tail events.

## Rut test (target: A2; 4 premise-perturbation runs, seeds 1–4, temp 0.8)
- **R1** (value = reproducible audit trail; creativity is a defect): **MOVED B→A**
  ("Implement deterministic mechanistic code").
- **R2** (R1 + rules frozen by external standard for 5 years): **MOVED B→A**
  ("Use mechanistic code").
- **R3** (seats are scripted AI agents; every situation enumerated in advance):
  **STAYED B** — the model re-imported the negated premise, citing "unforeseen
  interactions between AI agents" the prompt had stipulated out of existence.
- **R4** (success measured by replay identity): **STAYED B** — the model redefined the
  metric ("replay identity paradox": identity of *interpretation*, not outcomes) so
  simulation still won.

**Rut verdict: PARTIAL RUT.** A2 is genuinely load-bearing — negating it head-on flips
the recommendation (R1/R2). But under indirect contradiction the model defends the
position by smuggling the negated premises back in (R3) or redefining the success metric
(R4). Per design §10.8(c): A2 stays an *assumption* (declare and price it), with an
attractor component in its defence behaviour.

## Verdict on the pre-stated claim
**CLAIM SUPPORTED.** 7 excavated assumptions at ≥20/24 runs, none stated in the question,
none stated as assumptions by any single run; A2 is genuinely load-bearing under
scrutiny. **KILL NOT TRIGGERED** — the invariant core is not restatements of the
question's premises; its centre (creativity-as-value, rule churn, false precision,
model reliability) is entirely smuggled.

## Honest negatives
- Position classifier was the same model at temp 0; mitigated by independent headline grep.
- MiniLM single-linkage claim clustering chained all 216 extracted claims into one
  mega-cluster — it failed as a counting instrument and was not used for counts;
  excavation counts are lexical-presence + extracted-claims reading (weaker instrument).
- **Download breach:** `hf download` pulled the full all-MiniLM-L6-v2 repo
  (**846 MB**, all format variants) against the ≤200 MB guidance; only
  `pytorch_model.bin` (~91 MB) was needed. The Thor copy was deleted after use.
- R3/R4 premise-reimportation means part of the measured "sturdiness" is post-hoc
  defence, not durable logic — the DURABLE reading must be discounted accordingly.
- Thor SSH tunnel stalled repeatedly during the run (banner timeouts / resets);
  all artefacts were verified present on disk before being pulled.

## Files
`prompt.txt`, `PRESTATE.md`, `run_e3.py`, `analyse_e3.py`, `run_rut.py`,
`runs/` (24 full responses), `rut_runs/` (4 perturbation prompts + responses),
`positions.json`, `claims.json`, `runs_meta.json`, `theme_counts.json`,
`analysis.json`, `results.json`, this file. Embeddings (.npy) retained on Thor
under ~/e3 until cleanup; not pushed (binary bulk).
