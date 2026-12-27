# Open questions — master index

Casey, 2026-12-27: "build lists of open questions for future development
as you go."

Every paper carries its own `OPEN-QUESTIONS.md`: ranked, falsifiable,
sized for a minimal agent to pick up (one bounded experiment, one missing
baseline, one stronger test). This index aggregates across topics and is
updated each iteration.

**Negative-space rule:** questions found in the gaps *between* topics
count double — combining elements reveals dimensions; the unasked question
is approximated by the shadows of others' wiggle room. Each paper must
contribute at least two cross-topic questions naming the other paper(s)
it touches.

## Format per question

- **Q** — the question, one sentence.
- **Why it matters** — what changes if answered either way.
- **Falsifiable test** — the smallest experiment that could settle or
  narrow it, with budget (time/compute) sized for a minimal agent.
- **Touches** — papers/crates it connects.
- **Status** — open / claimed / answered (link to result + checksum).

## Index

| Paper | Questions | Top question | Cross-topic |
|-------|-----------|--------------|-------------|
| 01 constraint-native | 10 | Does the refusal stream predict tuned λ out of sample? | wrong-budget 01×05; refusal timing 01×02 |
| 02 snap-on-time | 13 | Does burstiness predict the winner on a real stream? | watcher budget; irreversible-decision timing |
| 03 splat weave | 10 | Does mass + corrected t-minus survive a real scene? | budget-in-renderer-units law 02/03/04; token-bank monitoring 05/06 |
| 04 constraint-native models | 8 | Does the ledger survive a real LFM delta stream? | Q3/Q4 cross-topic negative space |
| 05 anytime-valid fleets | 11 | Calibrated-budget comparison still open | proof-carrying alerts 04×05; joint budget frontier 01×02×05 |
| 06 greenhorn | 12 | Does selector ranking survive external authorship? | recipe-of-recipes; e-process pricing disclosure failure |
| 07 freecps GPU | 11 | Does I4′ hold in the Rust simulate path? | wrong-exponent audit 01–06; removable Haar rotations |

**Iteration 1 total: 75 ranked falsifiable questions**, each with a
smallest settling test sized for a minimal agent. Cross-topic questions
count double in re-ranking. Settled/refuted entries stay listed with
their result — a falsified claim is a result, not a deletion.
