# Q2 — Cross-board referee: BLOCKED on hardware, staged to run

**Queue item Q2. Status: NOT RUN — its precondition is unmet, and the
reason is physical, documented, and outside the software stack.**

## The block

Q2 specifies: learner on one Uno Q’s Linux side, referee (e-process gate +
ledger) on the *other* board’s STM32U5, WiFi-only coupling, third-party
replay from the ledger alone. Uno Q #2 — plugged into the ProArt on
2026-12-27 at Casey’s direction — **has never enumerated on its host**:
no 2341:0078 device, no EDL fallback, no unknown device, only board #1’s
ghost entries (full check record in paper 08’s ON-DEVICE-UNOQ.md,
2026-12-27 ~15:53–16:05 AKST entry). Nothing has reached the host
electrically, so no remote step can bring the board up. The unblock is a
seconds-long desk step: reseat the cable at both ends, or swap in the
known-good Uno Q cord that enumerated board #1, or move the board to a
different USB port on the laptop, and confirm its power LED is lit. Once
it enumerates, bring-up follows board #1’s proven recipe unchanged
(adb online → inventory under its own serial → PoC password posture →
heartbeat flash), and this experiment runs as specified.

## What is already proven (the staging is real, not aspirational)

- **The learner side exists and is bit-exact.** Q1’s lattice trainer runs
  identically on the QRB2210 Linux side of board #1 (and four other
  substrates) — the learner that would propose updates is verified.
- **The referee side fits and executes.** Q1 measured the base firmware’s
  loadable-module ceiling (128–144 KB of globals, against a 512 KB linker
  limit) and proved an S5-scale training module (69 KB) executes on the
  STM32U5 with SWD readback of its results. An e-process gate + ledger
  referee is far smaller than that module; the substrate assumption the
  design rests on is now measured, not hoped.
- **Replay-from-ledger is a solved shape in this programme.** Q1’s MCU
  records were extracted from raw SRAM and matched a reference computed
  independently on three other machines — the audit pattern Q2 needs
  (third party, ledger only, bit-for-bit) is the one Q1 already used.

## Run protocol (executes unchanged once board #2 enumerates)

1. Learner on Q#2 Linux (S5 lattice config, seed 20261227); referee on
   Q#1’s STM32U5 (or vice versa — assignment fixed at run time and
   recorded). Learner proposes 200 updates per run; each proposal ships
   over house WiFi to the referee with its probe-batch evidence; the
   referee’s e-process gate (α = 0.05) adopts or refuses, appending every
   decision to the ledger (γ + H = C accounting on bytes and decisions).
2. 100 runs. Auditors: the Orin replays every adoption history from the
   ledger alone (kill: replay < 100/100 bit-identical); the Thor acts as
   checksum oracle; a co-located-referee control arm (referee process on
   the learner’s own Linux side) tests the queue’s second kill line —
   Q2 dies if the remote referee never refuses anything the co-located
   one adopts.
3. Phase 2 (referee-outage policy: freeze vs bounded adoption) runs only
   if phase 1 survives.

## Why this is filed as blocked rather than substituted

Running the “referee” on the same board, or in simulation, would test a
different claim than the queue’s. The queue’s Q2 is specifically about a
referee the learner cannot edit, on another machine’s MCU, across a real
link. With one board dark at the physical layer, the honest checkpoint
is this document plus the desk step above.
