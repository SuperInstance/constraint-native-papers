# Relam programme — papers-programme entry point

The standing relam programme (opened 2026-12-27 at Casey's direction)
lives in **SuperInstance/relam**: `RELAM-PROGRAMME.md` is the research
tree (Branch 1 training technology, Branch 2 channel characterisation,
Branch 3 return-direction instrumentation / the relam audit), and
`docs/PHASE-B-2026-12-27.md` is the first results record. This folder is
the papers programme's index card for it; the science itself is in the
relam repo and in `experiments/relam-real-state/` here.

## Phase B headline results (2026-12-27)

- **Governor hysteresis is substrate-independent so far.** Thor
  (Qwen3-Coder-30B): peak gap 85pp. ProArt (gemma2:2b, identical
  protocol): peak gap **50.0pp** vs a 19.76pp kill threshold,
  determinism control identical. "Reset restores state, not behaviour"
  held on both — the programme's first candidate theory fact.
- **Training hysteresis (exp11, tiny transformer, LR sweep): split
  verdict.** ProArt 4050: SUPPORTED — down-sweep loss at LR 3e-4 is
  0.594 nats below the up-sweep (sd 0.027); the reset arm is a third,
  distinct operating point. Thor: KILLED by the pre-stated criterion —
  not because the gap was small but because the ladder's top rung is
  chaotically stability-edge on that torch build, inflating the
  across-seed sd to ~0.9. Design fix pre-registered (cap the ladder,
  denser low end) before any scale-up. Open questions R7–R9 in the
  master OPEN-QUESTIONS index.

Status: programme in its infancy, by design. Nothing here is a finished
paper; it is a research tree with kill criteria and its first two
substrate-checked results.
