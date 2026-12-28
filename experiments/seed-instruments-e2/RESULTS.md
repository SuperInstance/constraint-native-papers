# E2 — Image Seed Array — RESULTS

Estimation header: SIZE = 48 images (3 prompts × 16 seeds), 2 scripts, 3 contact
sheets. Predicted duration ~35 min. Actual: generation 679 s (~14 s/image at
768×768); total wall ~1 h 50 min including a degraded SSH tunnel period
(~25 min of retries) — generation itself beat prediction, plumbing did not.

## Pre-registration
See PREREG.md in this folder (prompts verbatim, settings, claim, kill criteria —
all written before generation).

## Setup as run
- Thor ComfyUI :8188, SDXL base 1.0 (hash-verified checkpoint), euler, 20 steps,
  CFG 7.0, empty negative, 768×768 (shrunk from 1024×1024: GPU showed 98% util
  from resident services at start; stated in PREREG before running).
- Seeds 1000–1015, identical set for all three prompts. 48/48 images generated.
- Embedder SUBSTITUTION (stated in PREREG): no CLIP image encoder exists locally
  on the Thor (open_clip not installed, no cached CLIP weights; SDXL's clip_l is
  text-only), so embeddings are jev-rack I-JEPA ViT-H/14 (1280-dim,
  POST /embed/image). Spread is therefore visual-representational, not
  language-semantic. Images remain on the Thor at
  ~/image-studio/ComfyUI/output/e2/ (48 PNGs, manifest in e2_gen run log).

## Spread results (mean pairwise cosine distance, I-JEPA space)
| prompt | mean | median | min | max | centroid norm |
|---|---|---|---|---|---|
| tight | 0.1609 | 0.1523 | 0.0558 | 0.3730 | 0.9215 |
| loose | 0.1203 | 0.1112 | 0.0471 | 0.2986 | 0.9419 |
| adversarial | 0.3460 | 0.3527 | 0.1271 | 0.5470 | 0.8220 |

Ratios: loose/tight = 0.75; adversarial/tight = 2.15; adversarial/loose = 2.88.

## Claim verdict: KILLED (as stated)
- Part 1 (loose spread ≥ 2× tight): **FAILED, direction reversed.** The loose
  prompt "harbor at dawn" produced the *tightest* cluster of the three. It is a
  stereotyped stock-photo attractor: every seed lands on the same sailboat-marina
  postcard. Specifying more elements (tight) gave the sampler more axes to vary,
  not fewer. The kill criterion (ratio < 1.25 = indistinguishable/reversed) is met.
- Part 2 (invariant core non-empty for all three): **SUPPORTED** for all three
  (below). But the claim was a conjunction, so the claim as pre-stated is killed.
- Unregistered observation: the adversarially underspecified prompt — not the
  loose one — is where seed variance explodes (2.15× tight). Ambiguity about a
  load-bearing dimension (who/when/what form) forks the output space; mere
  brevity does not.

## Invariant cores (present in ≥14/16 images, NOT stated in the prompt;
## visual inspection of the contact sheets)
- TIGHT: people-free scene (16/16, no humans anywhere); the "wooden" boat is
  always a modern steel commercial fishing vessel with cabin and mast rigging
  (16/16 — the stated material was silently replaced); a single lone boat as
  sole subject; vertical dock-piling silhouettes in frame (~14/16).
  Also, a stated element was dropped: the bald eagle appears in at most 1/16.
- LOOSE ("harbor at dawn"): sailboats with tall masts (16/16 — never the
  fishing boats the word equally allows); mirror-calm water with mast
  reflections (~15/16); photorealistic stock-photo style (16/16, one image is
  literally a framed print of the scene); low horizon with a pink-orange
  gradient sky band.
- ADVERSARIAL ("The captain receiving the award on the deck after the big
  catch"): the captain is always a man, mostly middle-aged or older (16/16);
  the "award" is a framed plaque/certificate (~13–14/16); a second man performs
  the handover, usually with a handshake (~14/16); open ocean fills the
  background (16/16). Era was the genuinely free dimension and it split:
  ~6/16 are black-and-white vintage photographs, the rest modern colour.

## Honest negatives
- Headline claim failed in the opposite direction; reported as-is.
- I-JEPA is not CLIP: cross-prompt spread comparisons are in a self-supervised
  visual space. The loose cluster's tightness is corroborated by eye (the 16
  loose images are near-identical compositions), so the direction is unlikely
  to be an embedder artifact, but a CLIP replication is the obvious follow-up.
- Invariant-core counts are one inspector's (the author's) visual read of
  256-px contact-sheet tiles, not per-image annotations.
