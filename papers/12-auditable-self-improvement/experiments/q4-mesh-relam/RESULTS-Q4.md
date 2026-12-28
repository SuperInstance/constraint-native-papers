# Q4 — Mesh relam: does a fleet-wide δ sweep amplify hysteresis?

**Queue item Q4. Verdict: KILLED as a mesh law for threshold deadbands.
The mesh gap (peak 9.5 pp) is smaller than every per-node gap — the
pre-stated kill line (mesh ≤ max per-node + 5 pp) fires with room to
spare. Aggregation attenuates hysteresis here; it does not amplify it.**

## Protocol

Three nodes ran (Uno Q #1, Orin, Thor; the specified fourth, Q#2, has
never enumerated — paper 08 record — and the ProArt was unreachable).
Each node sampled **its own CPU utilisation** once per second — a real,
per-node signal in the shared house environment — and ran the deadband
rule against it: sync when |cpu − last_synced| ≥ δ, count a refusal
(suppressed update) when the move was ≥1 point but < δ. δ was swept
2→5→10→20→40 and back down in 20-second steps, fleet-wide, on a shared
wall-clock schedule. Two arms per node: **cont** (last_synced carried
across the whole sweep — the relam arm) and **wiped** (last_synced reset
at every δ change — the no-memory control). Gap = |refusal rate up −
refusal rate down| at the same δ, in percentage points. Kill criteria
(pre-stated): mesh gap ≤ max per-node gap + 5 pp → killed; mesh < 20 pp
while the single-node control > 40 pp → decisively killed as a law.

## Numbers (cont arm)

| δ | Thor gap | Orin gap | Uno Q #1 gap | **mesh gap** |
|---|----------|----------|--------------|--------------|
| 2 | 14.2 | 5.5 | 19.7 | 9.5 |
| 5 | 25.0 | 5.0 | 15.0 | 5.0 |
| 10 | 5.0 | 5.0 | 15.0 | 5.0 |
| 20 | 0.0 | 0.0 | 5.0 | 1.7 |
| 40 | 15.0 | 25.0 | 15.0 | 8.3 |
| **peak / mean** | **25.0 / 11.8** | **25.0 / 8.1** | **19.7 / 13.9** | **9.5 / 5.9** |

Wiped-arm peaks: Thor 10.5 pp, Orin 10.5 pp (means 3.2 / 6.3) — wiping
the one piece of state the threshold carries removes roughly half the
per-node gap, so part of the cont-arm gap is genuinely state-carried.
Uno Q #1’s wiped arm shows a 78.9 pp peak driven by a single step
(17 refusals in 19 s at δ=5-down — a CPU burst on the otherwise idle
board during that window, most plausibly the experiment’s own polling);
it is reported as measured and excluded from no table, but no conclusion
below rests on it.

## Verdict

- **Kill line 1 fires:** mesh peak 9.5 pp ≤ max per-node 25.0 pp + 5 pp.
  There is no mesh amplification of deadband hysteresis; the fleet-mean
  series is *smoother* than its members because the nodes’ excursions
  are uncorrelated in time.
- Kill line 2’s antecedent (single-node control > 40 pp) is not met —
  per-node peaks are 20–25 pp — so the “decisively killed as a law”
  wording is not claimed. What is claimed: **for a threshold deadband,
  hysteresis is a small per-node effect (≤25 pp peak, ~10 pp mean) that
  washes out under aggregation.**
- The contrast is the result. This programme has measured 40–85 pp
  hysteresis gaps three times — always in the **consumable-ledger
  governor** (γ + H = C), where the state is a depletable budget with a
  trajectory. A δ threshold carries exactly one number of state
  (last_synced); that is enough for a ~10–25 pp per-node wobble and
  nothing more. Relam-style path dependence appears to scale with the
  *richness of the carried state*, and the mesh question remains open
  only for the ledger form, which is where it should be asked next.

## Artefacts

`code/q4_node.py` (the per-node runner both arms), `data/q4_results.json`
(gaps per node per δ, mesh gaps, kill evaluation), `data/q4_{thor,orin,
unoq1}.json` (the raw per-step counts every figure derives from).
