# Q5 — Deadband-sync on real WiFi: is δ=2 still the sweet spot, δ≥4 still a cliff?

**Queue item Q5. Verdict: the δ=2 sweet spot SURVIVES on real links; the
"δ≥4 cliff" is KILLED by its own pre-stated test — it is a saturation
artefact of the staleness metric. The real δ≥3 phenomenon is sync-count
collapse, not a staleness cliff.**

Method, in one paragraph: the CRDT revisit’s sim_c2 policy and workload were
replicated exactly (N=512 nodes, K=256-dim state, 8 writes/round from
`default_rng(11)`, 2,000 rounds; a node syncs when its max-coordinate
divergence from its last synced state reaches δ; modelled cost 64 B + 16 B
per changed coordinate). The modelled bytes were then made real: each sync
became one UDP datagram of exactly the modelled size carrying the changed
coordinates, sent over a real link to a receiver that applies them to its
own copy of the synced state. Staleness is scored at the receiver (mean over
nodes of max-coordinate |synced_receiver − truth|), so link loss damages the
score exactly as it would in deployment. Three links: **loopback on Uno Q
#1**, **house WiFi Orin→Thor**, **house WiFi Thor→Orin**. The board-to-board
arm (Q#1↔Q#2) is staged but board #2 has never enumerated on its host
(physical-layer stop, paper 08) and Q#1 has no house-WiFi association, so
the WiFi arms use the two WiFi-attached fleet hosts; the loopback arm runs
on the board itself. The δ=0 baseline (1,024,000 syncs) is the modelled
denominator, as in the original claim; δ≥1 arms are fully transported.
The pure-Python sender reproduces the original numpy sim’s byte and sync
counts exactly at every δ (one deviation, documented below).

## Numbers

Baseline δ=0: 194,764,800 B, 1,024,000 syncs (modelled).

| δ | bytes | reduction | syncs | delivery LB / Orin→Thor / Thor→Orin | staleness (receiver, mean per-node max) LB / O→T / T→O |
|---|-------|-----------|-------|------|------|
| 1 | 17,978,272 | 10.8× | 5,068 | 1.000 / 1.000 / **0.966** | 6.58 / 6.95 / 6.66 |
| 2 | 3,006,912 | **64.8×** | 750 | 1.000 / 1.000 / 1.000 | 11.48 / 12.05 / 11.48 |
| 3 | 296,656 | 656× | 72 | 1.000 / 1.000 / 1.000 | 13.93 / 14.66 / 13.93 |
| 4 | 12,480 | 15,606× | 3 | 1.000 / 1.000 / 1.000 | 14.18 / 14.96 / 14.18 |
| 8 | 0 | ∞ | 0 | — / — / — | 14.19 / 14.97 / 14.19 (no-sync ceiling) |

Sender-ideal staleness (perfect delivery, est-based) tracks receiver
staleness within ~0.1 everywhere except Thor→Orin δ=1, where 170 lost
datagrams (3.4%, all in the highest-rate arm — large fragmented payloads)
cost +0.08 staleness (+1.2%).

## Verdicts against the pre-stated kill criteria

- **(a) "WiFi δ=2 byte reduction <10× while loopback ≥40× → killed."**
  NOT triggered. The δ=2 reduction is 64.8× on every link (byte counts are
  the policy’s, and the transported payloads are byte-identical by
  construction), with 100% delivery at δ=2 on both WiFi directions. The
  δ=2 knee is real on hardware: it buys a 64.8× byte cut for a staleness of
  11.5–12.1 against a no-sync ceiling of 14.2–15.0 — i.e. most of the
  achievable freshness at ~1.5% of the always-sync cost.
- **(b) "Any link’s staleness at δ=4 < 3× its δ=3 → cliff was artefact."**
  TRIGGERED on all three links: ratios are 1.018 (loopback), 1.020
  (Orin→Thor), 1.018 (Thor→Orin). **The δ≥4 cliff, as a staleness claim, is
  an artefact.** The mechanism is visible in the table: staleness is bounded
  by the no-sync ceiling, and by δ=3 the system already sits at ~98% of that
  ceiling, so no 3× jump at δ=4 is arithmetically possible. What actually
  happens at δ≥3 is a **sync-count collapse** (750 → 72 → 3 → 0): the
  policy quietly turns itself off. Any future statement of the K4 result
  should claim the δ=2 knee and the δ≥3 shutdown, not a staleness cliff.

## Deviation note (the original sim’s numpy quirk)

The reference sim applies each round’s writes with numpy fancy indexing
(`est[w, k] += dv`), which silently drops duplicate (node, coordinate)
increments within a round. This replication applies every write (the write
stream is precomputed and consumed identically on all arms). Byte and sync
counts agree exactly; the sender-side staleness means differ slightly
(δ=2: 11.48 here vs 11.96 in the numpy-quirk run). The published K4 numbers
were produced with the quirk; the difference does not change any verdict.

## Artefacts

`code/q5b_deadband.py` (sender/receiver/analyse, HELLO/ACK handshake —
two arms were lost to receiver-start races before it was added),
`code/stream.json` (the seed-11 write stream), `data/q5_results.json`
(all arms, all δ). Raw snapshot binaries (10 MB per receiver arm) are
retained on the hosts that produced them (Orin ~/q5pull, Thor ~/q5) and
are regenerable from the code + stream in minutes.
