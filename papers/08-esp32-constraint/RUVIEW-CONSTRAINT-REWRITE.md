# Design seed — RuView, rewritten constraint-native

Status: **DESIGN SEED**, written 2026-12-27, addendum to paper 08.
Casey's direction, same day: *"RuView could be completely rewritten
for constraint theory properties too and become a whole lot better
at learning because of the throughput to its training model."*
This document is the design and the pre-registered test. No code in
this package yet; the first artefact is the E1 harness of the
on-device ladder (see synergy NOTES 2026-12-27-esp32-experiments).

## What RuView is today (the baseline we rewrite against)

RuView (github.com/ruvnet/RuView, author ruvnet, **MIT**, created
2025-06, active through 2026-12-22 at time of writing) does WiFi CSI
sensing on ESP32-S3: presence, motion, and vital-sign-class
inference (breathing rate) from channel-state perturbations — no
camera, no wearable. Architecturally it is the natural fixed-rate
design: CSI frames are produced at a high fixed rate on the node and
processed downstream (host-side pipelines, model inference over the
stream). It establishes that an ESP32-S3 CSI node is a real sensor.
It does **not** establish any accounting for what leaves the node:
no byte budget, no power budget, no notion that most frames in a
dwell-and-event world carry no new information. The sensing exists;
the constraint-native linking does not. That asymmetry is the
rewrite's opening — the same negative space paper 08's proposal
names.

**Licence:** MIT — code-level reuse is licence-clean with
attribution. **NoModem (AGPL-3.0) stays out entirely**: nothing in
this design depends on it; the thin-link envelope it defines is a
test condition, not a component. **No outreach to ruvnet** — the
standing rule holds; this is reading, citing, and building our own.

## Reuse vs rewrite

| Layer | Verdict | Why |
|---|---|---|
| CSI capture on ESP32-S3 (esp-wifi CSI plumbing, subcarrier handling) | **Reuse** (MIT, attributed) | Proven on hardware; re-deriving it buys nothing and risks subtle radio differences contaminating every comparison |
| Presence / breathing reference inference (RuView's own pipeline) | **Reuse as the baseline arm** | It is the control the rewrite must beat or match; also the fidelity reference for what "the stream knew" |
| Frame transport node→host | **Rewrite** | Fixed-rate streaming is the thing being replaced |
| Sample selection (which frames matter) | **New — csi-snap** | Snap + deadband gating with a certificate (max suppressed error), from this programme's crates |
| Transport accounting | **New — deadband-link discipline** | Declared budget γ + H = C over bytes *and* frames; every suppressed frame a ledger entry, not a silent drop |
| Training-data path (host side) | **Rewrite** | The consumer changes from "whatever arrived" to a snapped, ledger-accounted stream with known provenance per sample |
| Detector/tell (what counts as a crossing) | **Adapt** | RuView's signal features inform the tell; agent-perception's lesson governs: tell reliability, not snap, is load-bearing — the tell gets a measured miss rate, on hardware |

## Architecture

```
 room ──WiFi──► ESP32-S3 node                    Thor (training host)
                ┌─────────────────────┐          ┌──────────────────────────┐
 raw CSI ──────►│ csi-snap gate       │  snapped │ training model           │
 (fixed rate    │  · deadband width δ │  frames  │  · trains on the gated   │
  on the radio) │  · snap on crossing │ ───────► │    stream only           │
                │  · certificate: max │  +       │  · per-sample provenance │
 suppressed ───►│    suppressed error │  ledger  │    (kept / suppressed /  │
 (counted,      │ deadband-link       │ ───────► │    why) from the ledger  │
  not sent)     │  · budget γ+H=C     │          │  · can *buy back* frames │
                │  · heartbeat in-    │ ◄─────── │    (deadline / doubt     │
                │    budget           │  buyback │    requests)             │
                └─────────────────────┘          └──────────────────────────┘
```

Three properties make this constraint-native rather than merely
compressed:

1. **The gate is a construction, not a filter.** The node declares
   its budget (frames and bytes per window, γ + H = C) before the
   run; frames pass on boundary crossings (snap) or deadband
   violations, and every suppression is bounded by a certificate —
   the receiver knows the largest error the gate could have hidden,
   per window. A compressed stream cannot say that; a snapped one
   must.
2. **The ledger is the training set's provenance.** The trainer
   receives not just kept frames but the accounting of suppressed
   ones (counts, certificates, tell state). Learning from a snapped
   stream without the ledger would be learning from a biased sample
   while believing it complete — the exact failure the
   constraint-native programme exists to prevent.
3. **The loop closes: buyback.** When the training model's
   uncertainty on the current window exceeds a declared threshold,
   it may spend from the same budget to request full-rate frames
   for a bounded interval (the deadline mechanism, priced). The
   gate is a governor with an appeal process, not a wall.

## The claim (Casey's, made falsifiable)

> **Central claim.** At equal sensing/learning quality, the
> snap-gated pipeline spends a small fraction of the frames and
> bytes of fixed-rate streaming — *and the learning itself improves
> per unit of training throughput*, because the trainer's budget is
> spent on informative samples (crossings, violations, bought-back
> hard windows) instead of on re-confirming stillness. Throughput
> to the training model is the scarce resource; snap allocates it
> to where the world changed.

This is two claims, and they can die separately:

- **C-A (efficiency):** snap-gated training reaches a stated quality
  bar on presence + breathing estimation using ≤⅓ of the frames and
  ≤⅕ of the bytes of the full-rate arm.
- **C-B (learning advantage — the strong, novel claim):** at *equal
  frames delivered to the trainer*, snap-gated training beats
  uniform-subsampled training (same frame count, no gate) on the
  same quality metrics — i.e. the gate's *selection*, not merely
  its reduction, is worth something. If C-A holds and C-B dies, the
  rewrite is a compression story. If C-B holds, it is a learning
  story, and Casey's instinct was right.

## Experiment design (pre-registered)

- **Task:** presence detection + breathing-rate estimation from
  CSI, dwell-and-event room scenes (stillness, entries/exits,
  seated breathing subject), recorded once at full rate on the S3
  (the Rank-1/E1 harness), then replayed identically to all arms —
  paired, seeded, ≥30 windows per regime. A simultaneously recorded
  full-rate reference is the fidelity ground truth. Uniform-activity
  scenes included as the honest null regime (paper 08 H6).
- **Arms:** (1) full-rate (RuView baseline); (2) uniform subsample
  at the snap arm's realised frame count; (3) snap-gated (csi-snap +
  deadband, certificate logged); (4) snap-gated + buyback.
- **Metrics:** presence event recall/precision; breathing peak
  error (Hz, tolerance 0.05 per paper 08 H2); frames and bytes
  delivered to the trainer; trainer throughput actually consumed
  (frames/sec the model ingests, wall-clock to quality bar);
  quality-per-frame and quality-per-byte as the headline ratios.
- **Substrates:** node = ESP32-S3 on the Thor bench (Rank 1 first:
  E1's on-device numbers are this design's baseline). Trainer =
  Thor. A 4050/ProArt replay of the host-side arms is the
  second-substrate check for the learning claim.

## Kill criteria (both directions, stated in advance)

1. **C-A dies** if snap-gated needs >⅓ of full-rate frames or >⅕
   of bytes to reach the quality bar, or misses any presence event
   the full-rate arm catches at equal settings.
2. **C-B dies** if uniform subsampling at equal frame count matches
   snap-gated quality within noise (paired-seed CI overlaps) in
   dwell-and-event scenes. The gate then earns nothing by
   *choosing*, and the paper says so.
3. **The rewrite dies as a learning claim** if snap wins in
   dwell-and-event but *also* wins ≥1.5× in uniform-activity
   scenes — the stillness-harvesting mechanism story would be
   wrong (paper 08 falsifier 6, inherited deliberately).
4. **Buyback dies** if arm (4) never beats arm (3) by more than its
   frame cost — the appeal process is then ceremony, removed from
   the design and recorded as removed.
5. **Provenance requirement (not a kill, a gate):** no learning
   result from the gated stream is reportable without the ledger
   accounting attached. A number without its suppression ledger is
   treated as unmeasured.

## What success would mean

If C-B survives: a sensing node that *learns better because it
sends less* — the constraint is the curriculum. That generalises
past CSI: any fixed-rate sensor feeding a trainer (the perception
cascade's tiers, tells nodes, the Uno Q queue) inherits the same
question, and this design is the template for asking it. If C-B
dies and C-A survives, the artefact is still worth shipping — a
5×-cheaper RuView-class node with certificates — and the paper
reports exactly that, no larger.

## Open questions seeded here

- Q-R1: What is the right certificate for a *training* consumer —
  max suppressed error per window, or a distributional bound the
  trainer can weight by?
- Q-R2: Does buyback need the trainer's uncertainty, or does the
  node's own tell-doubt (detector near threshold) predict the same
  windows cheaper?
- Q-R3: Breathing is periodic — does snap's event-shaped stream
  bias spectral estimation, and does the ledger suffice to correct
  it? (The preliminary sim recovered 0.24–0.25 Hz against 0.25 Hz
  truth on synthetic modulation; real human CSI is owed.)
