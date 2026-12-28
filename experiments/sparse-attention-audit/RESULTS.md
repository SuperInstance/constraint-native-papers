# Sparse-attention audit (programme 3d): declared snap rule vs learned-style top-k selector at 32k context

**Verdict up front: both pre-stated kill criteria FIRE. This is a negative result for the
declared snap rule as specified, and a negative result for the 0.13% headline as a
workload-independent claim. The numbers are published as measured.**

## What was claimed, and what we pre-stated

A claim circulates (SubQ) that a learned content selector for sparse attention (SSA)
attends to ~0.13% of token pairs. Programme 3d audits that on a real open model at long
context, and pits it against our declared snap rule — deadband + snap: attend on a
snapped/coarse position grid plus a local window, positions declared in advance, no
content learning.

Kill criteria, fixed before running (two-sided):

- **K1** — if the declared snap rule needs >2× the pairs of a mass-matched top-k
  selector to capture the same attention mass, the declared-rule claim weakens and
  gets narrowed in print.
- **K2** — if 99% of attention mass needs ≫0.13% of pairs on real workloads, the
  0.13% headline is workload-dependent, and that gets said in print.

## Declared snap rule (fixed in advance, in `audit.py`'s header, before any results)

Query *i* attends to position *j* (j ≤ i) iff (a) j > i − W (local causal window), or
(b) j mod S == 0 (snapped grid: block-start positions). Primary config **W=128, S=64**
(382 pairs/query on average at 32k, 2.33% of causal pairs). A sweep
(W ∈ {64,128,256} × S ∈ {16,32,64,128,256}) was also recorded for context, but the
verdict on K1 is read at the primary config and at equal captured mass per row.

## Setup — model and context actually used, stated plainly

- **Model: Qwen3-0.6B-BF16, already on the Thor's disk** (`~/models/Qwen3-0.6B-BF16`,
  1.5 GB, 28 layers, 16 Q heads / 8 KV heads, head_dim 128, max_position_embeddings
  40960). No download was needed or made. A small model was a hard constraint: the
  Thor's GPU was at ~98% utilisation from resident llama-server services (~70 GB
  unified memory) throughout, and Casey's live use outranks this lane. The run used
  `nice -n 10`, batch 1, one sequence, and never touched the resident services, the
  hung Coder-Next pull, or Dory.
- **Context: exactly 32,768 tokens, one causal sequence** — so the ≥32k requirement
  was met, not approximated. Text is real text: concatenated on-disk `.md`/`.py`/`.txt`
  files from the Thor's own `~/foundry`, `~/jev-rack` and papers trees (10 files,
  105,233 chars → 32,768 tokens). It is a code+prose mix, not natural prose alone;
  that is a workload caveat, recorded here rather than smoothed over.
- **Layers/heads:** 5 of 28 layers analysed (0, 7, 14, 21, 27), all 16 Q heads each
  (GQA KV heads repeated ×2). All causal pairs per analysed head: 536,887,296 in total
  across the sequence.

## Process (in the body, as it happened)

1. **Booking.** Thor GPU seat booked on the fleet board
   (`schedule/thor.md`, lane `constraint-native-3d-sparse-audit`, 2026-12-28 00:55 UTC,
   planned 1 h, check-by 01:55 UTC, shared/nice/small-model scope noted). Actual
   wall time of the analysis run: 1,032 s (~17 min) plus setup.
2. **Method.** One forward pass captured each selected layer's input hidden states
   (forward pre-hooks). Attention probabilities were then recomputed per layer
   manually — q/k projections, Qwen3 q/k RMS norms, RoPE applied by hand
   (rotate-half), GQA repeat, causal mask, fp32 softmax — in 64-query chunks, so the
   full 32k×32k matrix was never materialised. Two independent measurements:
   (i) a global log-histogram of probabilities per head (2048 bins, 1e-12…1) giving
   the pairs fraction carrying 95%/99% of total mass; (ii) exact per-row sorts on 254
   sampled query rows (i ≥ 4096, every 113th row) giving exact top-k counts per row,
   the snap rule's captured mass per row, and the top-k count needed to match that
   same mass per row.
3. **First run failed** on a device bug (snap-mask built from a GPU index tensor
   against CPU row indices) after capture succeeded. Fixed, re-ran.
4. **Validation.** At 512 tokens, manual probabilities vs the model's own eager
   `output_attentions` for layer 0: mean abs diff 2.0e-5, max abs diff 0.040.
   The max diff was investigated (`diag.py`, shipped alongside): transformers' own
   `apply_rotary_pos_emb` path reproduces the *identical* max diff against the eager
   reference, and per-row argmax agreement is 98.3% — the residual is bf16 numerics
   in the eager reference, not a replication error. We report both numbers rather
   than only the flattering one.

## Results

### Concentration: what fraction of causal pairs carries the mass? (K2)

Per-head histogram means across the 16 heads of each layer:

| Layer | Pairs for 95% mass | Pairs for 99% mass | 99% range across heads |
|---|---|---|---|
| 0  | 2.45% | 5.78% | 0.004% – 18.8% |
| 7  | 1.58% | 4.83% | 0.19% – 20.5% |
| 14 | 1.12% | 5.08% | 1.37% – 9.2% |
| 21 | 1.18% | 4.95% | 0.20% – 16.8% |
| 27 | 0.39% | 2.26% | 0.005% – 16.4% |

Mean across analysed layers: **99% of mass needs ≈4.6% of causal pairs — about 35×
the 0.13% headline.** Even 95% needs ≈1.35% on average, 10× the headline. A few
individual heads *are* as concentrated as the headline claims (min 0.004%), which is
presumably where such numbers come from — but as a statement about a model's
attention overall, on this real 32k workload, it does not hold.

**K2 FIRES.** The 0.13% figure is workload- and head-dependent, not a property of
attention at 32k in general. Said in print, as pre-stated.

### Snap rule vs top-k at equal captured mass (K1)

Primary declared config (W=128, S=64; 382 pairs/query, 2.33% of causal pairs):

| Layer | Snap captured mass | Snap pairs ÷ top-k pairs at the *same* captured mass (mean over heads) |
|---|---|---|
| 0  | 0.71 | 22.4× (range 5.4× – 97×) |
| 7  | 0.84 | 15.4× |
| 14 | 0.75 | 51.2× |
| 21 | 0.77 | 55.7× |
| 27 | 0.95 | 11.2× |

The snap rule spends 2.33% of pairs and still misses 5–29% of the mass; a content
selector capturing exactly that same mass needs **11–56× fewer pairs**. The sweep
does not rescue it: the densest swept config (W=256, S=16; 7.71% of pairs) captures
only 0.79–0.96 of mass depending on layer — **no swept snap config reaches 99% mass
in any analysed layer**, while top-k reaches 99% at ≈4.6% of pairs on average.
For scale, exact sampled-row top-k means: ~2,311 pairs/row for 99% at layer 0,
~985 at layer 27 (rows ≥4096, where a row has up to 32,768 causal positions).

**K1 FIRES, decisively.** The threshold was 2×; the measurement is 11–56×. The
declared snap rule — local window + block-start grid, positions declared in advance,
no content learning — is **not** competitive with a content-based selector at equal
captured mass on this model and workload. The declared-rule claim is narrowed
accordingly: a purely positional snap grid of this form does not approximate
attention mass at 32k. Any future declared-rule claim in this programme must either
use a materially different rule (e.g. block-mean representatives rather than
block-start singletons, or a declared rule over content summaries — which begins to
concede the point) or be scoped to the few highly-concentrated heads where
positional structure happens to suffice.

## Caveats, honestly

- One small model (0.6B), one 32k sequence, code+prose mix, 5 of 28 layers. The
  direction and size of both effects (35×, 11–56×) leave little room for these
  caveats to reverse either verdict, but they bound the generality: this is an
  audit of these claims on this workload, not a theorem about all models.
- Histogram fractions are bin-resolution estimates (2048 log bins); the exact
  sampled-row top-k counts corroborate them (e.g. layer 0 sampled top-k99 mean
  2,311 pairs/row on long rows vs histogram 99% at 5.78% of all causal pairs —
  consistent, since the histogram also counts short early rows).
- "Learned-style selector" here is the oracle top-k per row (the best any content
  selector could do at that pair count), which is the generous-to-SSA reading of
  the comparison: a real learned selector would do worse than oracle top-k, and
  the snap rule still loses by an order of magnitude.

## Files

- `audit.py` — experiment code (declared rule and kill criteria in its header).
- `diag.py` — the validation-diagnostic that pinned the 0.040 max diff on bf16
  reference numerics.
- `results.json` — raw results: per layer/head histogram fractions, exact sampled
  top-k statistics, snap captured mass and pair counts for all 15 swept configs.
- Run on the Thor, 2026-12-28 ~01:0x–01:2x UTC, `~/ml/.venv` (torch 2.11.0,
  transformers 5.20.2), `nice -n 10`.
