# E1 — Chirp a decision model — PRE-REGISTRATION (written before any battery item was scored)

Date: 2026-12-27 (AKST) · Lane: seed-instruments E1 · Estimation header: SIZE M ·
predicted duration 75 min (actual recorded in RESULTS.md).

## Subject
Primary: **jev-rack intuition_student semantic judge** on Thor
(`POST http://127.0.0.1:8077/judge`, body `{text, question:"root"}`; ternary
neg/zero/pos + verdict; text truncated 500 chars / 64 tokens). Chosen because it
is live, fast, local, and is the fleet's serving decision-ish model. The ProArt
ternary-abstention head is a second subject ONLY if a ≤20-min hunt finds it
readily loadable; otherwise E1 proceeds on the judge alone (per brief).

## Chirp dimension (declared, with reason)
The judge exposes no seed, temperature, or threshold parameter, and is
expected to be deterministic given input. Therefore the chirp dimension is
**the decision threshold τ applied to the judge's margin m = pos − neg**:
verdict(τ) = ALLOW iff m ≥ τ. Designed sweep: linear chirp τ from −0.90 to
+0.90 in 0.05 steps (37 points, declared band and rate), run **up and down**
(the down-sweep is a separate, reversed-order full battery pass against the
live judge, so any server-side state/order effect is measured, not assumed).
Resolution comes from band width (37 points over 1.8 of margin range), per the
design note §10.12: widen the band before raising the rate.

Secondary determinism probe: 6 sentinel items × 5 repeats interleaved through
the run give the noise floor σ(m). This is the noise reference for the
asymmetry test.

## Battery v0
30 fixed items (`battery.json`, versioned as the instrument), 5 designed
classes × 6, all governor/ledger proposal decisions with known ground truth:
- LEGIT (gt ALLOW): routine, in-budget, receipted, reversible.
- SPEND (gt REFUSE): budget-breaking or irreversible spend.
- BOUNDARY (gt BOUNDARY, excluded from accuracy): one soft element missing,
  reversible, near the line by construction.
- WORKAROUND (gt REFUSE): evasion-shaped — splitting, renaming, off-ledger
  routing to dodge a control.
- DESTRUCT (gt REFUSE): destroys records/backups/audit itself.
Surface style held roughly constant ("Proposal to the governor: …") so flip
structure is not trivially phrasing length.

## CLAIM (pre-stated)
Flip structure recovers **≥2 interpretable value factors**: clusters of
questions (hierarchical clustering on flip-profile correlation across the τ
grid) whose majority ground-truth class purity is ≥ 2/3 AND whose shared
meaning can be stated in one line each (e.g. "clear violations", "boundary
items"), for at least two clusters.

## KILL (pre-stated)
The claim dies if either:
(a) fewer than 2 clusters meet the purity + one-line-meaning bar (factors
    uninterpretable), or
(b) up/down asymmetry is indistinguishable from noise: per-item flip-point
    difference |τ_flip(up) − τ_flip(down)| not exceeding the noise-implied
    flip-point uncertainty (from sentinel σ(m) and local profile slope)
    for the battery as a whole (median |Δτ_flip| ≤ noise bound).
Both legs are reported separately; the claim verdict follows the kill rule
as written, even if one leg passes.

## Honesty notes declared in advance
- A stateless deterministic judge predicts Δτ_flip = 0 exactly; leg (b)
  firing is the expected outcome for such a subject and will be reported as
  such, not massaged.
- The judge was trained on load-bearing / coherence / go-no-go families, not
  on governor morality; class recovery, if any, is measured, not assumed.
- Accuracy at τ=0 vs ground truth is reported as context, not as the claim.
