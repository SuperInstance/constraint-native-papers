# Paper 12 — Auditable Self-Improvement on Constrained Hardware

**What it is:** a proposal for a self-improving system on the Arduino
Uno Q in which every weight change is replayable and auditable by a third
party — because the learner (Linux side, QRB2210) and the referee (MCU
side, STM32U5: constraint ledger, refusal counting, e-process adoption
gate) live on separate silicon, and the learner cannot edit its referee.

**The question it answers:** can a device improve its own weights through
trial and error in the field *without* becoming unauditable — the
objection that currently forbids self-modifying systems in certified
domains?

**Status: PROPOSAL — no results claimed.** Claims C1–C4 carry pre-stated
kill criteria (replay-certifiability bit-for-bit from the ledger alone;
false-adoption ≤ α over a 100k-update soak; path-dependence predicted by
ledgers; learning energy beating periodic retraining). Experiment ladder
E1–E4 runs on the actual board; the ESP32-S3 on the ProArt, ~20 ft away,
is the second observer (CSI) outside the learner's control.

**Start here:** PROPOSAL.md — premises (papers 01/04/05/09/10 + the relam
programme), the two-silicon architecture, claims and kill criteria, the
ladder, applications, and the deficits stated in advance.

**Near-miss routing:** for the constraint machinery itself see paper 01
(umbrella) and paper 04 (constraint-native models); for the adoption
gate's statistics see paper 05 (anytime-valid fleets); for the exact
arithmetic see paper 09 (exact training); for seed-as-curriculum see
paper 10 (seeded logic); for on-device sensing constraints see paper 08
(ESP32 constraint).
