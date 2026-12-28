# E2 — Image Seed Array — PRE-REGISTRATION (written before any generation)

Estimation header: SIZE = 48 images (3 prompts x 16 seeds), 1 generation script,
1 embedding pass, 3 contact sheets. Predicted duration: ~35 min wall total
(generation ~10-15 min at 768x768, embedding ~3 min, analysis/writeup ~15 min).

## Prompts (verbatim, fixed before generation)
- (a) TIGHT: "A red wooden fishing boat with white trim moored at a weathered wooden dock in Sitka harbor at dawn, calm water with mirror reflections, a bald eagle perched on the dock piling in the foreground, soft golden morning light, snow-capped mountains in the background, photorealistic, shot on a 35mm lens, centered composition"
- (b) LOOSE: "harbor at dawn"
- (c) ADVERSARIALLY UNDERSPECIFIED: "The captain receiving the award on the deck after the big catch"
  (sounds specific — a named profession, a named event, a setting — but leaves
  load-bearing dimensions open: who the captain is, what award, what vessel,
  what era, what "the big catch" was.)

## Fixed settings
- Model: SDXL base 1.0 (sd_xl_base_1.0.safetensors, hash-verified in Thor ComfyUI tree)
- Sampler: euler, 20 steps, CFG 7.0, negative prompt: "" (empty)
- Size: 768x768 (Thor GPU showed 98% util from resident services at start;
  shrunk from 1024x1024 per task rule, stated here before running)
- Seeds: 1000..1015, the SAME 16 seeds for every prompt
- Embedder: jev-rack I-JEPA (POST /embed/image, 1280-dim) — SUBSTITUTION stated
  plainly: no CLIP image encoder is available locally on the Thor (open_clip not
  installed, no HF CLIP weights cached; SDXL's clip_l.safetensors is a text
  encoder only). I-JEPA measures visual-representational spread, not
  language-semantic spread; the claim is tested in that space.

## CLAIM (pre-stated)
1. Loose prompt's mean pairwise cosine distance (I-JEPA space) >= 2x the tight prompt's.
2. Invariant core non-empty for all three prompts: at least one concrete
   element present in >=14/16 images of a prompt that the prompt did NOT state.

## KILL criteria
- Spreads indistinguishable (loose/tight ratio < 1.25, i.e. within noise), OR
- Any prompt's invariant core is empty.
