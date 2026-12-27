# ProArt lane — the RTX 4050 as its own laboratory (2026-12-27)

*Casey's direction, 2026-12-27 12:01 AKST: looped models, liquid models
and decision models are to be experimented with on the ProArt as well as
the Thor — different strengths for different aspects; the 4050 can do
training on tiny prototypes in unique ways from the Thor. This lane ran
on the ProArt WSL box (host eileen, RTX 4050 Laptop 6 GB, x86-64, WSL
15 GiB). The publish sequencer kept CPU priority throughout; everything
below used the GPU, which had been idle. Working directory on the box:
`~/proart-lab-20261227/`.*

## Item 2 — Q2 lattice arm on a fourth device, and the GPU-port question

The Q2 exact-training harness (`papers/09-exact-training/experiments/
q2_lattice.py`, pure int64 fixed-point carry-Adam, 10,000 steps, pinned
config) ran unmodified on the ProArt host (gpu-venv python 3.12.15,
numpy 1.26.4):

| device | arch | checksum | wall |
|---|---|---|---|
| **ProArt (this run)** | **x86-64** | **`c5f49c25a695a2e6`** | **38.0 s** |
| Thor | ARM aarch64 | `c5f49c25a695a2e6` | 41.6 s |
| Oracle | ARM Ampere | `c5f49c25a695a2e6` | 83.2 s |
| VM | x86-64 | `c5f49c25a695a2e6` | 143.3 s |

Refusal counts identical (63,376,892 refused / 44,182,397 applied,
58.9%), final loss identical (2.6110261692709568e-05), max state 42
bits. **H1 (bit-identity) now holds across four devices and two ISAs —
and the laptop was the fastest of the four.** Raw output:
`papers/09-exact-training/experiments/q2_lattice_proart.json`.

### Can the lattice arm move onto the 4050 GPU itself? Measured: not via torch

Probe (`papers/09-exact-training/experiments/gpu_int64_probe.py`,
torch 2.6.0+cu124, this card; result JSON alongside):

- **int64 matmul on CUDA: not implemented** — `addmm_cuda not
  implemented for 'Long'`. The arm's core op `(a @ b) >> 16` has no
  torch path onto this GPU; a port means custom kernels, not a device
  flag.
- int64 elementwise chains (multiply/shift/xor, the exp_int shape):
  **bit-exact** CPU vs CUDA on 100k samples.
- float64 sqrt (the LN surrogate's one declared float op): **not
  bit-exact** between torch's CPU and CUDA builds in this probe — one
  more reason the harness's numpy float64 sqrt stays on CPU until a
  GPU path is proven, not assumed.

So the 4050's contribution to exact training is its host CPU (fastest
yet measured) plus a clear map of what a GPU port must prove.

## Item 3 — decision-model micro-train: what the 6 GB card iterates on

`papers/05-anytime-valid-fleets/experiments/proart-lane-20261227/
decision_microtrain.py`: 5,378-parameter MLP on a 16-D Gaussian
mixture, 1,500 Adam steps (batch 1024), then a ternary decision rule
(decide + / decide − / abstain; band chosen on validation for selective
risk ≤ 0.05) and a plug-in e-process (product of per-sample likelihood
ratios vs the base-rate null) over in-distribution and
covariate-shifted streams. Identical seed/config, GPU vs CPU
(archived runs; a cold first pair measured 341 vs 323 steps/s):

| | RTX 4050 | ProArt CPU |
|---|---|---|
| steps/s (1,500 steps, warm) | **691** | 618 |
| wall | 2.17 s | 2.43 s |
| peak VRAM | 32.2 MB | — |

At toy scale the GPU is launch-bound: ~12% faster than its own host
CPU, no more. **The 4050's edge is not throughput — it is that a full
train→calibrate→evaluate cycle takes ~2 seconds and 32 MB, so the
iteration loop for decision-head design is effectively free**, while
the Thor's advantage remains large-model throughput. (The fp32 GPU and
CPU runs also diverged slightly — val risk 0.006 vs 0.0045 — the usual
float non-identity, in contrast to item 2's integer arm.)

Decision quality (GPU run): abstention band half-width 0.49 (the task
is well separated; the head is confident), validation selective risk
0.006 at 92.7% coverage; test in-distribution risk **0.0035 at 93.2%
coverage**; under shift, risk 0.0131 at 87.2% coverage.

**E-process finding (a deficit, reported plainly):** in-distribution,
evidence accumulates monotonically to log₁₀E ≈ 5406. Under covariate
shift the e-process first climbs to log₁₀E ≈ 113 and then **crashes to
zero** — a single sample with model probability 0 (softmax underflow
on a confidently-wrong point) bankrupts the product. The naive plug-in
likelihood-ratio e-process is not shift-robust; it needs a guarded
mixture (ratios mixed with the null, or capped bets) before it belongs
anywhere near a fleet. That is now a measured failure mode with a
reproduction script, not a suspicion.

## Item 1 — Dory2.0-4B on the 4050 (in flight at time of writing)

Target: `ai-laboratories/Dory2.0-4B-GGUF` Q4_K_M (2.69 GB; publisher
SHA-256 `33983d7e…` — the file fetched via Oracle matched it exactly),
run with the Dory-enabled llama.cpp fork (shan18/llama.cpp,
`nemotron-academia` branch, PR #32766) built with CUDA; loop counts
k=1 vs k=4 via `--override-kv dory2.num_loops`, last-loop KV cache,
on 6 seed-picking prompts generated from this paper's own harness
(`exp_seedpicker.py` world, harness ground truth). Runner:
`~/proart-lab-20261227/dory/run_dory_smoke.py` on the box.

Status: the GGUF is downloading direct from Hugging Face to the ProArt
(resumable curl, hash gate on completion); the fork source is relaying
in. A self-driving finisher on the box
(`~/proart-lab-20261227/finisher.sh`) waits for the hash to verify and
the source to land, then extracts, builds and runs the smoke test,
writing `dory/smoke_results.json`. Results will be appended here when
they land.

### Download log (process, because it was the real fight)

The house pipe was saturated by a fleet-mate's Coder-Next pull on the
Thor. Measured per-stream rates into the house this afternoon:
Hugging Face → ProArt direct fluctuated 15–440 KB/s (the winning
route); GitHub codeload → ProArt ~7 KB/s; two relay attempts via the
Thor reverse tunnel (from this VM, and from Oracle — which itself
fetched the GGUF at ≥90 MB/s and hash-verified it) managed only
~27 KB/s and were abandoned: **the Thor's tunnel + Wi-Fi hop is the
worst path into the house, not the best; the ProArt's own radio is the
best.** Final arrangement per the download doctrine: serial streams,
smallest first, direct to the ProArt, hash-gated.
