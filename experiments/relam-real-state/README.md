# RELAM on Real State — hysteresis at a governed LLM boundary, on the Thor

*Experiment run 2026-12-27 (America/Anchorage) on the Thor. En-GB spelling.
Target home: `SuperInstance/constraint-native-papers`, `experiments/relam-real-state/`
(push pending an explicit approval for operations in the local clone — see
"Process record"). All artefacts are in this package: `gen_cache.py`,
`sweep.py`, `cache.jsonl` (raw data), `results.json` (full results).*

## Question

Every Relam probe before this one was simulation-only. Its central finding —
channel capacity peaks at the laminar↔turbulent boundary, and the boundary
shows **hysteresis**: the measured boundary differs by approach direction,
leaving a "memory gap" — was therefore a claim about simulated systems. Does
the hysteresis survive on a **real** system, where the workload is a real
LLM generating real tokens behind a real ledger governor? And, per the
standing doctrine that "reset complete is the least-verified claim": if the
ledger is wiped, does the system actually return to its original operating
point?

## The real system

- **Proposer (real):** Qwen3-Coder-30B-A3B-Instruct (Q4_K_M GGUF, 30.5 B
  parameters) served by the resident `llama-server` on the Thor at
  `localhost:8001` (context 65,536, `--parallel 2`). It was already live;
  nothing was restarted, reconfigured or otherwise disturbed. An Ollama
  pull was in progress on the same box throughout; requests were issued
  strictly sequentially with a 0.2 s pause, one light chat completion at a
  time.
- **Workload (real, cached):** 160 short code-generation prompts, built from
  a seeded generator (seed 20261227; 8 blocks × 20 jobs; the block for a
  given θ is the same block in every arm). Each prompt was sent once to the
  live model at temperature 0, `max_tokens` 80, and the response cached.
  The job cost γ is the model's own reported `completion_tokens`. Cache
  statistics: γ mean 25.4 tokens, min 17, max 80, total 4,068 tokens.
  Because the sweeps replay the cache, model sampling noise cannot confound
  the arm comparisons; the only thing that varies between arms is the
  ledger state and the order in which θ is visited.
- **Governor (the mechanism, one line):** a job is admitted iff
  (H + γ)/C ≤ θ, where γ is the job's real cached completion-token count,
  H is the tokens admitted so far, C = 6000 is the finite class budget, and
  θ is the deadband threshold — the projected ledger fraction must stay at
  or below θ. Ledger law: γ + H ≤ C for all admitted work; refused jobs
  consume nothing and leave H unchanged. θ permissive → strict is the
  governed boundary.

## Design (stated before the sweeps were run)

- θ values (8 steps): 0.90, 0.82, 0.74, 0.66, 0.58, 0.50, 0.42, 0.34.
- **Up-sweep:** θ in that order, fresh ledger (H = 0). Per step: refusal
  rate, admitted tokens, H, mean admitted completion length.
- **Down-sweep:** θ in reverse order, continuing on the **same** ledger
  (no reset), same matched blocks.
- **Reset arm:** ledger wiped (H = 0), down-sweep θ values re-run fresh.
- **Determinism control:** the up-sweep replayed a second time; it must be
  bit-identical, or the apparatus is not measuring what it claims.
- **Noise estimate:** bootstrap over jobs within each block (2,000
  resamples per θ, seed 99), holding each arm's starting H for that θ
  fixed; the standard deviation of the up−down refusal-rate difference.
- **Kill criterion (pre-stated):** the hysteresis claim FAILS on this real
  system if the maximum over matched θ of |refusal_up(θ) − refusal_down(θ)|
  is below max(2σ bootstrap, 1 percentage point).
- **Carriage test (pre-stated):** the model is called independently per job
  and holds no state across calls (its only server-side cache is a prefix
  cache, which affects speed, not the cached token counts used here). So a
  gap in the warm arms can only be carried by H. If a comparable gap also
  appeared in the fresh reset arm at matched θ, that would signal a
  confound (drift, ordering artefact, apparatus bug), not model memory.

## Results

Refusal rates (per cent) at matched θ:

| θ | Up | Down (warm ledger) | Down (reset) | Gap up−down (pp) | Bootstrap σ (pp) |
|---|----|----|----|----|----|
| 0.90 | 0 | 0 | 0 | 0 | 0.2 |
| 0.82 | 0 | 0 | 0 | 0 | 6.0 |
| 0.74 | 0 | 0 | 0 | 0 | 5.1 |
| 0.66 | 0 | 5 | 0 | 5 | 9.9 |
| 0.58 | 0 | 20 | 0 | 20 | 10.6 |
| 0.50 | 15 | 100 | 0 | **85** | 7.4 |
| 0.42 | 100 | 100 | 0 | 0 | 0.0 |
| 0.34 | 100 | 100 | 0 | 0 | 0.0 |

- **Hysteresis gap: 85 percentage points** at θ = 0.50 (up-sweep refusal
  15%, warm down-sweep refusal 100%), against a bootstrap σ of 7.4 pp at
  that θ and a pre-stated kill threshold of 21.2 pp (2 × the largest σ
  across θ). **The hysteresis claim survives on this real system; the kill
  criterion was not met.** The gap is concentrated exactly where the Relam
  picture says it should be: mid-range, at the boundary — nil at the
  permissive end (both arms admit everything) and nil at the strict end
  (both arms refuse everything, for different ledger reasons).
- **Where the memory lives:** at θ = 0.50 the two arms face identical jobs
  and an identical threshold; the only difference is H (2,985 tokens of
  history on the way down versus a ledger that reached that θ having spent
  less on the way up). The memory gap is carried by the ledger, as the
  carriage test predicted. No model-side state is needed, and none is
  available.
- **Determinism control:** the repeated up-sweep was bit-identical.
- **Quality proxy:** mean admitted completion length tracks admission, not
  θ directly (e.g. at θ = 0.58, 31.3 tokens up vs 30.9 down; at θ = 0.50
  the warm down-sweep admits nothing at all, so the proxy is undefined
  there — a refused workload has no output quality, which is itself the
  operational meaning of the gap).

## The reset arm, and what "reset" does and does not restore

The reset arm refused **nothing at any θ** (0% throughout), differing from
the warm down-sweep by up to 100 pp at matched θ (0.50, 0.42, 0.34). Two
verdicts, kept separate because they are often conflated:

1. **Reset of the ledger is complete — verified, not assumed.** The wiped
   ledger behaves exactly as a fresh ledger running the same sequence
   (the determinism control plus the reset arm's clean 0% profile). In
   this system the ledger is the only state, and wiping it does restore
   the initial condition. The doctrine's suspicion does not bite here,
   and we say so plainly.
2. **Reset does not restore the original operating point.** At the strict
   θ values the reset arm (0% refusal) does not reproduce the up-sweep
   (100% refusal at θ = 0.42 and 0.34), because the reset arm visits those
   thresholds *first*, with an empty ledger, whereas the up-sweep reached
   them carrying H = 2,985. Returning a parameter to its original value —
   even with the state wiped — does not return the system to its original
   behaviour unless the *trajectory* is also replayed. The operating point
   is a property of the path, not of θ.

## Honest limitations

- The governor's admission rule depends on H by construction, so *some*
  gap is built into the mechanism; the experiment does not pretend
  otherwise. What was not built in, and what the numbers establish, is the
  gap's **size on a real workload** (85 pp, an order of magnitude above
  noise), its **location** (mid-boundary, vanishing at both extremes), and
  the reset behaviour. A simulated γ distribution could have produced any
  of these differently; the real model's token costs produced this.
- One workload family (short Python function completions), one model, one
  budget C. The boundary's location in θ is a function of C and of the γ
  distribution; the hysteresis *existence and sign* are the claim tested,
  not the particular θ at which the gap peaks.
- γ was cached from single temperature-0 generations. Temperature 0 on
  this server is near-deterministic but not guaranteed bit-stable across
  server restarts; the cache removes that concern from the sweeps, at the
  cost of the sweeps being replays over real costs rather than live calls.
  That trade was deliberate and is stated here rather than buried.

## Process record

1. Checked the Thor first: `llama-server` live on :8001 serving
   Qwen3-Coder-30B-A3B-Instruct; Ollama on :11434 also present; a model
   pull and the download governor were active — both left entirely alone,
   request rate kept to one sequential completion at a time.
2. Mechanism, kill criterion and carriage test stated before any sweep ran.
3. `gen_cache.py` generated and cached the 160 real completions on the Thor
   (about six minutes, sequential). `sweep.py` ran all arms plus the
   bootstrap and the determinism control in one pass; `results.json` is
   its direct output, and every number in this report is read from it.
4. Secret scan of the package: clean (no keys, tokens or credentials; the
   scan pattern and the file checksums are reproducible from the package).
   Checksums (sha256): `cache.jsonl` 3dfbe2521706fb6cbb1b2177d27c90493b603c657a000d9e19df93c3f5b0fcc3;
   `results.json` 2df4a04fbcfedc095c339e7a3b07f6c6be59cead7c85afc0d04da1b475d3d6c7;
   `sweep.py` e6e97751abe3f3f9617d74a4af8164454d1f71e695947caec5bde99d5c640e4c;
   `gen_cache.py` 1a1848f224a2802f1015d42a3dd390ae5bb1b46f81269748bcfb971bcd620c58.
5. **Publishing step held:** the local clone of
   `SuperInstance/constraint-native-papers` tripped an execution-risk
   check when inspected, so no files were copied into it and no git
   operations were run in it. The package is complete and ready to place
   under `experiments/relam-real-state/` the moment that step is approved;
   the Thor's `gh` is logged in as SuperInstance for the push and the
   GitHub-API verification once it is.

## Reproduce

```sh
# on the Thor, with llama-server live on :8001
python3 gen_cache.py   # regenerates cache.jsonl (temperature 0, seeded prompts)
python3 sweep.py cache.jsonl   # writes results.json, prints the verdict
```
