# Paper 12 — Auditable Self-Improvement on Constrained Hardware

**Status: PROPOSAL. No results are claimed in this document.** Every numbered
claim below carries a pre-stated kill criterion, fixed before any experiment
in this paper's ladder is run. Filed 2026-12-27.

Seed: Casey direction, 2026-12-27 15:19 AKST — "think about an evolving
system on the Uno Q that uses its AI side to improve its own weights through
trial and error and experience and experimenting… what can we do that has
never been tried."

## The objection this paper answers

Regulators, certifiers and working engineers reject self-modifying systems
for one structural reason: **on-device learning is unauditable.** When a
device's weights change in the field, nobody — not the manufacturer, not the
certifier, not the device itself a week later — can replay *why* a weight
changed, enumerate what was refused along the way, or bound what the learner
was capable of doing to itself. A log file does not fix this: a log is
written by the learner, and a learner that can rewrite its own weights can
rewrite its own log.

The constraint-native stack built across papers 01–11 removes that objection
piece by piece. This paper assembles the pieces into a single system and
states what would kill it.

## What the stack already provides (measured, 2026-12-26/27)

These are results from earlier papers, cited here as load-bearing
premises — each with its own falsification record in its own folder.

1. **Bit-identical learning trajectories.** Exact-lattice training (paper
   09) reproduces the same lattice checksum `c5f49c25a695a2e6` and the same
   refusal counts (63,376,892 refused / 44,182,397 applied) on five devices
   across two instruction-set families. A learning trajectory on a lattice
   is therefore *replayable by a third party* — the property ordinary float
   training does not have (the fp32 arm of paper 09 was not bit-identical
   across devices).
2. **A declared ledger, not a log.** Every update in the umbrella pattern
   (paper 01) is charged against a declared budget, γ + H = C, per class,
   with no cross-class compensation. Updates that would violate the budget
   or the feasible set are *refused*, and refusals are counted. The learning
   history is a ledger with a conservation law, not a narrative.
3. **Anytime-valid self-evaluation.** E-process gating (paper 05) held
   type-I error at 0.026–0.037 under continuous peeking where a naive
   peeked z-test false-alarmed at 0.531. A device can therefore evaluate
   its own candidate modifications *continuously* — adopting only when an
   e-process certifies improvement on a held stream — without the
   false-adoption blowup that makes naive self-evaluation meaningless.
4. **Energy-proportional learning.** Deadband-with-carry (papers 01/04)
   writes on roughly 12% of turns: learning cost scales with *surprise*,
   not with elapsed time. On constrained hardware this is the difference
   between an always-on learner and a heater.
5. **Trajectory is identity.** The relam programme (three substrates, three
   models, three workloads, 2026-12-27) established that reset restores
   state, not behaviour: a system's operating point is a property of its
   trajectory, and the up/down/wiped audit characterises it. Two systems
   with identical weights and different histories are *different systems*,
   measurably — and the ledger is what records the difference.

## The system

Target hardware: **Arduino Uno Q** — a board with two brains on separate
silicon, which this design treats as the central safety fact.

- **Linux side (QRB2210)** runs the learner: a tiny looped/ternary policy
  whose weights live on an exact lattice (paper 09 arithmetic, paper 10
  seed geometry). The learner proposes weight moves from its own trial
  outcomes. Following seeded logic (paper 10), the learner's *seed choice
  is its curriculum choice* — which task, which environment configuration,
  which experiment to run next — and the **refusal stream is the
  curriculum signal**: what the referee keeps refusing is the map of where
  the learner's model of its own constraints is wrong.
- **MCU side (STM32U5)** is the referee, and it is **not writable by the
  learner**: it holds the declared constraint set, the per-class ledgers,
  the refusal counters, and the e-process adoption gate. A proposed weight
  move crosses to the MCU as a claim; the MCU charges it against the
  ledger, runs it against the held evaluation stream, and adopts or
  refuses it by certificate. The learner cannot edit its referee, cannot
  edit the ledger, and cannot edit the record of its own refusals —
  because all three live on the other chip.

Learner and referee on separate silicon is not an implementation detail.
It is the audit boundary. Every other self-improving system we know of
keeps the learner and its record-keeper in the same address space, which
is exactly why its history cannot be trusted.

## Claims, with kill criteria fixed in advance

- **C1 — Replay-certifiability.** A third party, given only the MCU ledger
  (declared constraints, charged updates, refusal record, e-process
  evidence), replays the board's full learning history and reproduces the
  final weights **bit-for-bit**. *Dies if any step of the trajectory
  requires state not present in the ledger* — one unlogged dependency
  kills the paper's central claim, not merely this experiment.
- **C2 — Safe continual adoption.** Over a 100,000-update soak of
  self-proposed moves, the false-adoption rate (adoptions the e-process
  certified that a post-hoc full evaluation shows were regressions) stays
  at or below the pre-stated α. *Dies if the rate exceeds α at any
  checkpoint* — the soak does not get to average away an early blowup.
- **C3 — Path-dependence as identity.** Two boards brought to *identical
  final weights* by *different trajectories* behave measurably differently
  under the relam audit (up/down/wiped), and the behavioural difference is
  predicted, in sign and rough magnitude, by the difference in their
  ledgers alone. *Dies if behaviour is a function of weights only* — if
  the audit cannot distinguish them, or the ledger cannot predict the
  distinction, trajectory-as-identity is a slogan, not a fact.
- **C4 — Energy.** Learning energy per adopted improvement beats a
  periodic-retrain baseline (same policy class, retrained on a schedule
  from collected data) at equal final performance on the held stream.
  *Dies if the baseline matches or beats it* — deadband learning that
  costs more than retraining is a curiosity, not a method.

## Experiment ladder (on the actual board)

Physical setup, recorded because it is load-bearing: the Uno Q sits on
the Orin; roughly 20 ft away, the ESP32-S3 sits on the ProArt. **The
board's first environment is the room itself** — the Uno Q can schedule
traffic and experiments that the S3 observes over Wi-Fi CSI, and the S3's
snapped stream (paper 08) is an environment observation the learner did
not generate and cannot edit. A second observer outside the learner's
control is part of the apparatus, not a convenience.

- **E1 — Learner and ledger, referee stubbed.** Lattice micro-learner on
  the Linux side; ledger and refusal counting on the MCU as a passive
  recorder (no gating). Success: a short learning run whose trajectory a
  third party replays bit-for-bit from the ledger (C1 at small scale).
- **E2 — The gate goes live.** E-process adoption gate on the MCU;
  learner proposes, referee disposes. Success: refusal stream is
  non-trivial (the gate actually refuses), adopted moves improve the held
  stream, no adoption occurs without a certificate.
- **E3 — The soak.** 100,000 self-proposed updates under E2 rules, with
  periodic third-party replay verification from the ledger alone. This is
  where C1 and C2 live or die.
- **E4 — Two-board audit.** A second unit (or the same board re-run under
  a different curriculum) is driven to identical weights by a different
  trajectory; both are relam-audited; ledger-predicted behavioural
  differences are scored against measured ones (C3). Energy is metered
  throughout E2–E4 against the retrain baseline (C4).

## Applications beyond our own frame

The point of auditability is that it travels to domains where
self-improvement is currently *forbidden*, not merely unused:

- **Certification-bound self-learning.** Medical, aviation and industrial
  controllers cannot field self-modifying software today because there is
  no certification artefact for a learned change. A replayable ledger
  *is* a certification artefact: the certifier replays the history, checks
  every adoption certificate, and counts every refusal — the same evidence
  package whether the device ran for a day or a decade.
- **Self-calibrating sensors.** A sensor that learns its own drift and
  hysteresis curves per-unit, in situ, with a ledger showing exactly which
  corrections it adopted and which it refused — calibration as an audited
  trajectory rather than a factory constant plus hope.
- **Marine controllers.** A controller that learns one specific boat's
  thermal and mechanical behaviour — this hull, this engine, this
  propeller's fouling curve — where the fleet operator can replay and
  audit every change before trusting the next vessel to the same
  procedure. (The author's own trade; stated because per-unit learning is
  worth most exactly where units differ and conditions are unrepeatable.)
- **Long-horizon unattended learning.** Lattice-snapped weights do not
  rot: the muse5 conformance measurements (experiments/muse5-conformance)
  found lattice coordinates exact after 10,000 rotations where FP16
  Cartesian coordinates carried 4.06×10⁻² relative error. A learner meant
  to run unattended for years cannot be built on arithmetic that drifts
  when nothing is happening; exact arithmetic is what makes "leave it
  learning" a sane instruction.

## Honest deficits, stated in advance

- Nothing in this paper has been run. E1–E4 are a ladder, not a result.
- The Uno Q's MCU↔Linux channel bandwidth and latency bound how fine the
  gating can be; if the referee cannot keep up with the learner's
  proposal rate, the design degrades to batch gating, and C2's soak
  numbers must be re-stated for the batch regime before E3 runs.
- The e-process gate certifies improvement *on a held stream the device
  carries*. Whoever provisions that stream shapes what "improvement"
  means. The ledger makes that influence visible; it does not remove it.
- C3's "predicted by the ledgers" needs a stated prediction rule before
  E4 runs, or the claim is unfalsifiable in practice. Writing that rule
  is part of E4's pre-registration, not an afterthought.
