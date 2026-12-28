# Q3 — E-process fleet under correlated noise

**Queue item Q3. Verdict: SURVIVES its kill test — correlated noise does
not degrade the fleet false-alarm rate (Δ = 0.005 against a kill line of
0.10). One qualification, reported plainly: the fleet rate itself is
aggregation-dependent, and with any-alarm aggregation it is ≈0.11, not
the simulation’s 0.035.**

## Protocol

Four monitors were specified (Thor, Orin, ProArt, Uno Q #1); three ran —
the ProArt was unreachable all evening (its Thor-hub tunnel port refused
connections and the direct route closed; the box appears asleep). Each
running node executed the identical monitor code on its own hardware:
an e-process for a Gaussian mean shift (μ = 0.5, alarm at E ≥ 1/α = 20,
α = 0.05) over 10⁴ null steps, 200 replicates. Observations were built as
x = √ρ·z_shared + √(1−ρ)·z_node: the shared component is the correlated
noise field (same seeded stream on every node — one house, one power/RF
environment), the node component is private. ρ = 0 is the staggered
(independent) arm, ρ = 0.5 the simultaneous arm, ρ = 1 the identical-stream
bound. Fleet false-alarm = fraction of replicates in which **any** monitor
alarmed. Kill criterion (pre-stated): FAR(simultaneous) − FAR(staggered)
> 0.10.

Consistency check built into the design: at ρ = 1 every monitor sees the
identical stream, so all nodes must report identical alarm counts. They
did — 12/200 on Thor, Orin, and Uno Q #1 independently.

## Numbers

Per-node false-alarm counts (of 200 replicates):

| node | ρ=0 | ρ=0.5 | ρ=1 |
|------|-----|-------|-----|
| Thor | 9 | 9 | 12 |
| Orin | 9 | 10 | 12 |
| Uno Q #1 (QRB2210) | 3 | 5 | 12 |

Fleet (any-alarm over the 3 nodes):

| arm | fleet FAR |
|-----|-----------|
| staggered, ρ=0 | 0.105 |
| simultaneous, ρ=0.5 | **0.110** |
| identical, ρ=1 | 0.060 |

**Kill test: 0.110 − 0.105 = 0.005 — far under the 0.10 line. Not killed.**

## Reading

- Correlation does not blow up the fleet rate. If anything it helps: at
  ρ=1 the fleet degenerates to a single monitor (0.060), because alarms
  coincide instead of unioning. Independence is what inflates an
  any-alarm fleet (three α≈0.03–0.05 monitors union to ≈0.105, close to
  the 1−(1−α)³ bound).
- The paper-05 simulation figure of 0.035 is **not reproduced** under
  any-alarm aggregation — it belongs to that study’s fleet-level
  aggregation, not to a union of independent alarms. Anyone quoting a
  fleet false-alarm rate must name the aggregation rule; the number
  moves by 3× between two reasonable choices. The robustness claim
  (correlation-invariance) survives; the specific 0.035 does not
  transfer.

## Artefacts

`code/q3_monitor.py` (the monitor each node ran), `data/q3_results.json`
(per-node counts, fleet rates, kill difference), plus the per-node alarm
vectors (`data/q3_node{0,1,2}.json`) from which every figure above is
recomputed.
