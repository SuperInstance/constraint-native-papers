# Relam experiment RB1: pre-registration of the bathtub-versus-memory test

Version 1.0. Filed: the date of the commit that adds this file to the paper repository, with the remote's push timestamp for that commit as the record (§13, F0). This document is not amended after filing. Deviations are handled only as §14 states.

## 0. Question and hypotheses

### 0.1 The effect under test

A token-budget governor sits in front of an LLM server. It keeps a ledger γ + H = C. Admitted work charges γ, H is remaining headroom, and a request is refused when its projected charge would breach a threshold θ on ledger state. The published relam protocol (C = 6000, 160 prompts, temperature 0) runs three arms:

- **Up-branch:** θ swept from 0.90 down to 0.34 on one continuous ledger, starting at genesis.
- **Down-branch:** θ swept from 0.34 back up to 0.90 on the same ledger, without restoring it.
- **Reset arm:** the ledger is wiped and a sweep is repeated.

At matched θ, refusal differs between branches by a peak of 85 pp (Thor, Qwen3-Coder-30B), 50 pp (ProArt, gemma2:2b) and 40 pp (Orin Nano, SmolLM2-360M). The gap is nil at both ends of the θ range and peaks mid-range. The reset arm differs from both branches.

"Up" and "down" name the direction of strictness, not of θ: the up-branch is the first sweep, with θ falling. This document keeps that naming.

### 0.2 State

The **stock state** at any moment is S = (θ, γ, H, Γ), where Γ is the cumulative charge admitted since genesis. If the governor has no drain or regeneration term (G4), Γ = γ and the stock state is (θ, γ, H). Everything else that persists across requests (in the governor process, the model server, the model, the hardware) is **non-stock state**.

### 0.3 Hypotheses

- **H-BATHTUB.** At every request, the decision is a function of the stock state and the request's own projected charge only. Gap size is therefore determined by the fill trajectory: any system with the same fill trajectory shows the same gap, and two histories that reach the same stock state behave identically from then on, up to sampling noise in costs that does not depend on history.
- **H-MEMORY.** The operating point depends on the path beyond what the stock state explains: two histories reaching an identical stock state can behave differently on an identical probe set.

H-BATHTUB is a claim of sufficiency (the stock is all that matters). H-MEMORY is a claim of existence (something else matters). This asymmetry sets the decision rules in §12: H-MEMORY dies only by demonstrated equivalence on every substrate, and H-BATHTUB dies by a replicated, confirmed effect of practical size.

The referee's round-1 form of H-BATHTUB ("gap size is set by one ratio, first-branch charge divided by C") is a special case. RB1 tests the general stock-only form, which is stronger: its prediction is parameter-free once the governor's code and the cost distribution are fixed, and it does not depend on that ratio being the only variable.

## 1. Stated assumptions, governor modifications and executability gate

### 1.1 Assumptions about the governor and harness

These are not established by the published results. Each is checked against the source code and a recorded test run at freeze point F1, with evidence committed in `RB1/F1-checklist.md`. Where the code differs, the code governs: the twin (§5) is built from the code, not from this list, and the difference is recorded in the checklist.

- **G1 (predicate).** Request i is refused at threshold θ iff (γ + ĉ_i) / C > θ, where ĉ_i is its projected charge.
- **G2 (charge).** An admitted request is charged its actual tokens (prompt plus completion) after it completes. A refused request is not charged and never reaches the model.
- **G3 (projection).** ĉ_i is computed from request i alone (for example prompt tokens plus max_tokens), with no dependence on earlier requests. If the projection uses history (for example a running mean of past completion lengths), that projector is non-stock state and is treated as in §7.5.
- **G4 (drain).** γ is non-decreasing over a ledger's life, with no drain, regeneration or wall-clock term. If there is one, it is declared at F1, Γ is tracked, histories in §7 are matched on Γ as well, and request pacing is fixed as in §9.4.
- **G5 (persistent state).** The governor's only state persisting across requests is γ (with H = C − γ), Γ if G4 needs it, and θ. Every other persistent variable is listed at F1.
- **G6 (serving stack).** Each substrate runs one llama.cpp server with one slot, prompt caching at its harness default, and per-request temperature and seed.
- **G7 (protocol).** The original harness configuration (θ grid, number of prompts per θ step, prompt order, max_tokens, chat template) is recoverable and is reused unchanged. Where this document needs numbers, it assumes the grid 0.90, 0.86, …, 0.34 (K = 15 steps, Δθ = 0.04) and that each branch presents the 160 prompts once, in fixed order, divided across the K steps. The actual values are frozen at F1.
- **G8 (reset).** The original reset arm set γ = 0 and H = C in the running governor process, without restarting the governor or the model server, and then ran a sweep with a schedule that is recoverable from the harness.
- **G9 (logs).** The original runs logged, per request: θ, γ before the decision, ĉ_i, the decision, and the charge.
- **G10 (substrates).** The three substrates are available with the same model files, quantisation and server builds as the published runs.

### 1.2 Governor modifications

Each adds input, output or a switch. None changes the predicate, the charge rule or what is stored.

- **M1 (snapshot and restore).** `snapshot()` returns every persistent governor variable listed at F1 as a byte image with its SHA-256. `restore(image)` loads one into a freshly started governor. A stock-only image (θ, γ, H and Γ, with every other variable at its genesis value) can be built from numbers. M1 is the minimal modification that makes the state-matched probe possible: without it, a history that reaches a target state with no governor history at all (history E, §7.2) cannot be built, and a wipe cannot be verified.
- **M2 (fixed-projection switch).** Only if G3 fails. A flag that replaces the history-dependent projector with a history-free one (prompt tokens plus max_tokens). Used only in the ablation of §7.5.
- **M3 (decision log).** If G9's fields are not all logged, add them, plus request start and end wall-clock times and SoC temperature.

### 1.3 Gate

If, at F1, the source cannot be read, M1 cannot be built, or G7 or G9 cannot be met, RB1 is not run under this document. A replacement pre-registration is filed before any RB1 data exists. This one is not edited.

## 2. Definitions

### 2.1 Substrates and prompts

Substrates s ∈ {Thor, ProArt, Orin}, as in §0.1. The prompt set is the published 160 prompts, in the published order. For the state-matched probe (§7), `random.Random(20261228).sample(range(160), 48)` selects the **probe set** P (kept in increasing index order). The other 112 prompts form the **loading pool** L.

### 2.2 Sampling settings

- **T0:** temperature 0, as published.
- **T7:** temperature 0.7, top-p 0.95, top-k disabled, with a per-request seed (§9.1). All other generation settings as in G7.

### 2.3 Arms of one protocol replicate

A **replicate** at capacity C and setting T0 or T7 is one run, started from freshly launched governor and server processes at genesis, of:

1. **UP:** the up-branch schedule.
2. **DOWN:** the down-branch schedule, on the same ledger, immediately after UP.
3. **W (reset):** in-process wipe as in G8, then the reset arm's original schedule. M1's snapshot after the wipe must equal the genesis snapshot byte for byte, or the replicate is invalid.
4. **F (fresh control):** governor and server processes stopped and relaunched, server cache cleared, ledger at genesis, then the same schedule and prompt order as W.

C-scan replicates (§6) run UP and DOWN only.

### 2.4 Curves and gap statistics

For arm a at θ step k, r_a(θ_k) is the fraction of that step's prompts refused. r̄_a(θ_k) is its mean over the replicates of a condition.

- **Gap curve:** g(θ_k) = r̄_DOWN(θ_k) − r̄_UP(θ_k), in pp.
- **Peak gap:** G* = g(θ_{k*}), signed, with k* = argmax_k |g(θ_k)| (lowest k on ties). θ_peak = θ_{k*}.
- **Reset divergence:** D_RF = max_k |r̄_W(θ_k) − r̄_F(θ_k)|.

### 2.5 Normalised capacity

m̄_s is the mean charge per request on substrate s at T7, from the calibration of §4 (governor bypassed, charge counted as G2 defines it). The **normalised capacity** is κ = C / m̄_s: the ledger's size measured in mean requests. σ_s is the coefficient of variation of the per-request charge, a summary of the cost distribution's shape.

## 3. Stage 0: replay audit of existing logs (not scored, a gate)

Feed the per-request charges logged in the published T0 runs (G9) to twin-code (§5.1), in the published order, and compare its decisions with the logged decisions, request by request, for all three substrates and all three arms.

- **Exact agreement** means the published curves, including the gap and the reset arm's distinct behaviour, are produced by the governor's code from the charges alone. That is not yet a verdict, since the charges themselves may depend on history (§7). It is reported as: "The published curves are reproduced exactly by the governor's decision code fed the logged charges."
- **Disagreement** means the predicate in the twin is not the one that ran, or the governor has state that the logs do not show. It must be traced to a line of code before F1 closes. If it is a predicate error, twin-code is corrected and Stage 0 rerun. If it is undeclared state, that state is added to G5's list and becomes a named candidate location for H-MEMORY, tested by §7.5.

V2 (§12.1) requires exact agreement after any correction.

## 4. Stage 1: calibration (real models, not scored)

On each substrate, with the governor bypassed and the model server freshly started:

- **T0 determinism:** the 160 prompts, 3 passes, each pass in an order drawn with `random.Random(1000 + pass)`. Record charges. A prompt is deterministic if all 3 charges are equal.
- **T7 cost table:** the 160 prompts × 8 seeds, each seed's pass in an order drawn with `random.Random(2000 + seed)`. This gives an empirical charge distribution per prompt, m̄_s and σ_s.
- **Latency:** mean wall-clock time per request, used only for the budget check of §11.3.

The cost table records what a prompt costs when it reaches the model. Running each pass in a different random order prevents any order effect from being built into the table, so the table describes a history-free cost process.

## 5. The synthetic twin

### 5.1 Two twins

- **twin-code** imports the decision, charge and projection functions from the pinned governor source. Only the LLM call is replaced: each admitted request's charge is drawn from that prompt's T7 cost table (or its T0 charge, for T0 runs), independently of everything that came before. Any non-stock state in the governor code (G5) is simulated, because the code is the code.
- **twin-stock** is twin-code with every non-stock governor variable held at its genesis value and, if G3 fails, the projector replaced by M2's history-free projection. If F1 finds that G3 and G5 hold, twin-stock and twin-code are identical.

Both twins are bathtubs with respect to the model: costs never depend on history. twin-stock is also a bathtub with respect to the governor. H-BATHTUB's predictions are twin-stock's outputs.

### 5.2 Frozen predictions (F2)

Before any scored real run, twin-stock is run with 10,000 replicates per condition, and the following are committed at F2 for every substrate:

- Predicted curves r̄_UP, r̄_DOWN, r̄_W, r̄_F at C = 6000 (T0 and T7), and r̄_UP, r̄_DOWN at C ∈ {1500, 3000, 12000, 24000, C_κ,s} (T7).
- Predicted G*, θ_peak and their full replicate-level distributions at the replicate counts of §11.
- κ values, C_κ,s (§10) and the predicted collapse curve of §6.1.
- θ*_s, γ*_s and the four loading designs of §7.2.
- twin-code minus twin-stock differences for every condition (the simulated size of governor-internal memory, if any).
- The power and null results of §5.3 and the final replicate counts.

### 5.3 Design validation on the twin

Each of three synthetic memory mechanisms is added to twin-stock, one at a time:

- **Refusal momentum:** θ_eff = θ − β · (fraction refused among the last 20 requests).
- **Projector drift:** ĉ_i = ĉ_i^stock + α · (running mean of past completion charges − m̄_s).
- **History-dependent cost:** a prompt already seen by the server in this replicate has its charge multiplied by (1 + η).

For each mechanism, β, α or η is set so that the twin's E_s(6000) (§6.3) equals 10 pp, and separately so that the largest probe contrast (§7.3) equals 10 pp. Then the full scoring of §12 is run on 1,000 simulated datasets per setting, at the replicate counts of §11:

- Under the plain twin (no memory): the fraction of datasets in which H-BATHTUB is killed must be ≤ 0.05, and the fraction in which H-MEMORY is killed must be ≥ 0.80.
- Under each injected mechanism: the fraction in which H-BATHTUB is killed must be ≥ 0.80, and the fraction in which H-MEMORY is killed must be ≤ 0.05.

If a requirement fails, the replicate counts in §11 are multiplied by 1.5 (rounded up), up to twice their stated values, and the validation is rerun. Thresholds are never changed. If the requirements still fail at twice the counts, V4 fails (§12.1).

## 6. Component A: C-scaling (requirement 1)

### 6.1 What H-BATHTUB predicts

Under G1 and G2, the decision reads γ/C and ĉ_i/C, and the fill evolves by adding c_i/C. With the prompt set, schedule and settings fixed, multiplying C by λ is therefore exactly the same as dividing every charge by λ. It follows that, under H-BATHTUB:

1. **Scale law.** G*_s(C) = Φ(C / m̄_s ; σ_s, schedule) = Φ(κ ; shape). Capacity enters only through κ, the ledger's size in mean requests. The same is true of θ_peak and of the whole gap curve.
2. **Parameter-free curve.** Φ is twin-stock's output, computed from the frozen code and the calibration cost table, and committed at F2 before any C-scan run. It has no fitted constants.
3. **Exact zeros.** Under G1, G* = 0 when C < c_min,s / θ_max (every request is refused even at genesis, on every branch) and when C ≥ D_s / θ_min, where D_s is the total charge of every request in the UP and DOWN schedules (nothing is ever refused). twin-stock computes the zero region for the actual predicate.
4. **Moving peak.** As κ grows, the point in the up-branch where the fill first reaches the threshold moves toward strict θ, so θ_peak moves with κ, by the amount twin-stock predicts.
5. **Collapse across substrates.** At equal κ, the three substrates' gaps differ only by the shape effect (σ_s) that twin-stock predicts. The referee's ratio x = Γ_UP / C (charge admitted in the up-branch divided by C) is itself a function of κ, and is reported for every condition.

### 6.2 What H-MEMORY predicts instead

A memory component does not scale with κ in the way the stock does. The curve shapes that support H-MEMORY are:

- an **excess** G*_real − G*_twin of the same sign at most capacities, including capacities where twin-stock predicts a small gap;
- a gap that is roughly **constant in C**, or a θ_peak that stays put where twin-stock predicts it moves;
- **no collapse**: at matched κ, the substrates differ by more than twin-stock's shape correction.

### 6.3 Statistic and decision threshold

The capacities are C ∈ {1500, 3000, 6000, 12000, 24000}, plus C_κ,s for ProArt and Orin (§10), with the prompt set, order and θ schedule fixed. At T7 on real models, for each substrate and capacity:

**C-scaling excess:** E_s(C) = G*_real,s(C) − G*_twin,s(C), in pp.

G*_twin is the mean of twin-stock's G* distribution at the same replicate count (so both sides carry the same upward bias of a maximum over θ). The confidence interval for E combines the real bootstrap of §9.2 with twin-stock's Monte Carlo distribution, and also resamples the calibration table's 8 seeds per prompt, so the twin's own estimation error is counted.

- **Supports H-MEMORY (BK2):** E_s(C) ≥ 10 pp with the 95% lower bound > 0, at ≥ 3 of the 5 grid capacities, all with the same sign.
- **Supports H-BATHTUB (MK2):** the 90% interval of E_s(C) lies inside [−10, +10] pp at ≥ 4 of the 5 grid capacities and at C_κ,s, and no capacity meets the BK2 condition.

θ_peak (real versus twin) and the curve-level residual max over θ and branch of |r̄_real − r̄_twin| are reported for every condition. They do not enter the verdict.

## 7. Component B: the state-matched probe (requirement 2)

### 7.1 What can and cannot differ by construction

If G1 to G5 hold, the governor's decision at a given stock state depends only on that state and the request's projection. At T0, with a cold server, two histories that reach the same (θ, γ, H, Γ) and are then given the same probes in the same order must make identical decisions. **At the governor level, the probe cannot differ by construction.**

That does not make the probe empty. It moves the question to where H-MEMORY must then live: the cost process. A model server that has seen different prompts (prompt cache, KV cache reuse, batch-dependent arithmetic) can return different completions for the same probe, at T0 as well as T7, and therefore different charges and different later decisions. The probe below separates three places memory could be:

- **governor-internal** (only possible if G3 or G5 fails);
- **serving stack** (server state carried from the history into the probe);
- **neither** (H-BATHTUB).

The only governor change needed is M1. Without `restore`, the reference history E, which reaches the target state with no governor history at all, cannot be built, and stochastic histories cannot be forced to land on exactly the same γ. Building history E by restore is the minimal, mechanism-preserving change.

### 7.2 Histories

Per substrate, F2 fixes a target state (θ*_s, γ*_s, Γ*_s). θ*_s is chosen from the schedule's grid values between 0.50 and 0.74, and γ*_s ≤ 0.9 · C. Every loading design is checked on twin-stock to admit exactly its planned set, using the actual projection ĉ. Among the pairs that can be reached exactly by all four loading designs below, the one with twin-stock's predicted mean probe refusal at T7 closest to 0.5 is chosen (ties: lower θ*, then lower γ*). C = 6000 throughout.

Loading runs at T0, from loading-pool prompts, with subsets chosen offline by exact subset-sum on the T0 charges (deterministic prompts only, §4):

| History | Loading | Admitted set | Refusals during loading |
|---|---|---|---|
| A (direct) | θ = 0.90 throughout, then θ set to θ* | S_A: smallest-charge pool prompts that sum to γ* exactly, in increasing pool index | 0 |
| Rev (order) | as A | S_A in reverse order | 0 |
| D (composition) | as A | S_D: largest-charge pool prompts, disjoint from S_A, summing to γ* exactly | 0 |
| B (θ excursion) | θ swept 0.90 → 0.34 → θ*, presenting a sequence designed on twin-stock | S_B ≠ S_A, summing to γ* exactly | ≥ 20 |
| E_warm (no governor history, warm server) | the S_A prompts sent straight to the model server, bypassing the governor, in A's order; then a fresh governor, `restore(γ*, Γ*)`, θ = θ* | none | 0 |
| E_cold (no history at all) | fresh governor and server, `restore(γ*, Γ*)`, θ = θ* | none | 0 |

Cold variants: **A_cold** and **B_cold** run A's or B's loading, then stop and relaunch the model server with its cache cleared, keeping the governor process.

At the end of loading, the ledger is read. If γ ≠ γ* or Γ ≠ Γ* (for B, if the realised admitted set differs from the design), the unit is invalid. That mismatch is itself a finding and is reported per history. F2 provides 3 alternative designs for B, used in order.

### 7.3 Probe phase and statistics

After loading, the 48 probes in P are presented in index order at θ*, through the normal gate. Admitted probes charge the ledger as usual. The outcome of a unit is its probe refusal fraction p (refused / 48) and its 48-entry decision vector.

**Exact probe (T0 probes).** Each of the 8 history types (A, Rev, D, B, E_warm, E_cold, A_cold, B_cold) is run 3 times with T0 probes. A difference between two types is **reproducible** if their decision vectors differ in all 3 repeats in the same positions, and each type's own 3 repeats agree.

**Stochastic probe (T7 probes).** Each history type is run with 24 probe seeds. Each (history, seed) unit starts from freshly launched processes (loading at T0, so every unit of a history has the same loading). Units are run in an order drawn with `random.Random(7)` per substrate, so drift cannot line up with history type.

Contrasts, in pp, against the reference A_warm (A as deployed):

- **Path contrasts** Δ_c = p̄_c − p̄_A for c ∈ {Rev, D, B, E_warm}: the same stock state reached by a different order, composition, θ path, or no governor path at all, with the server warmed the same way. These are the scored contrasts.
- **Locus contrasts** (reported, not scored): A − A_cold and B − B_cold (serving-stack memory); A_cold − E_cold and B_cold − E_cold (governor-internal memory); A − E_cold (total).

**Decisive probe statistic:** D_SM = max over the four path contrasts of |Δ_c|. Its null distribution comes from 10,000 permutations of history labels among the 5 × 24 warm units, recomputing the maximum each time. This controls the family-wise error across the four contrasts. Its interval comes from the bootstrap of §9.2, with the maximising contrast re-chosen in each replicate.

### 7.4 What a difference falsifies

- **A reproducible exact difference in any path contrast:** the exact, strict form of H-BATHTUB is false for this system: two histories at an identical stock state behave differently. Whether that matters is decided by size, in §12.
- **D_SM above the BK1 threshold (§12.2):** H-BATHTUB as defined in §0.3 is false at a size that matters.
- **Locus:** if the difference survives in A_cold − E_cold, the governor holds non-stock state, and F1's account of the code (G5) was wrong. If it appears only in A − A_cold and its relatives, the memory is in the serving stack. Neither locus is the programme's designed mechanism. What may then be claimed is stated in §12.4.
- **A path difference that does not explain the gap:** if D_SM is above threshold but E_s(C) is within margin (§6.3), trajectory information beyond the stock exists but is not what produces the published gap.

### 7.5 Projector ablation (only if G3 or G5 fails)

If F1 finds a history-dependent projector or other non-stock governor state, the C = 6000 T7 protocol (§2.3, UP and DOWN only, 16 replicates) is also run with M2 switched on. **Memory share** μ_s = (G*_M2-off − G*_M2-on) / G*_M2-off is reported with its bootstrap interval. It is not part of the verdict. It says how much of the gap the governor's own memory carries.

### 7.6 Restore-replay sweep (the referee's state-restore test)

At T0, at C = 6000, for one T0 replicate of UP and DOWN, take M1's stock-only image before each θ step k. For each step, start fresh governor and server processes, restore that image, set θ_k, present step k's prompts, and compare decisions with the original. 3 repeats. Under H-BATHTUB every decision matches. Reproducible mismatches are reported per step as δ(θ_k), in pp of that step's prompts. This is an existence check that feeds §12.3's exact flags.

## 8. Component C: the fresh-state reset control (requirement 3)

### 8.1 The correct comparison

The published reset arm was compared with UP and DOWN. Neither branch is at a fresh state at the θ values where the reset arm runs: UP starts fresh but is not fresh later, and DOWN never is. A stock-only rule predicts that a wiped ledger differs from both, so that comparison cannot discriminate.

The correct control is **F** (§2.3): a fresh system, with governor and server processes relaunched, server cache cleared and the ledger at genesis, running exactly the reset arm's schedule and prompt order. W and F are compared at every θ step. Every W unit must pass the post-wipe snapshot check (§2.3); a W unit that fails it is invalid and reported, since then the wipe, not memory, explains whatever follows.

16 T7 replicates and 2 T0 replicates at C = 6000, per substrate (§11).

**Statistic:** D_RF (§2.4). Null distribution: 10,000 permutations that swap the W and F labels within each replicate. Interval: the bootstrap of §9.2, with the maximising θ step re-chosen in each replicate. The per-step difference r̄_W − r̄_F also gets a 90% simultaneous band (bootstrap max-t over the K steps).

### 8.2 What each outcome means

| Outcome | Meaning under H-BATHTUB | Meaning under H-MEMORY |
|---|---|---|
| W = F (band within ±10 pp at every step) | Predicted: wiping restores state and behaviour | The flagship reset evidence is gone. "Reset restores state, not behaviour" must be withdrawn |
| W ≠ F, snapshot check passed | False as defined: something outside the stock survives the wipe | Supported. The locus contrasts of §7.3 and a W variant with only the server relaunched (reported, 4 replicates) say where |
| W equals UP or DOWN at matched θ | Indicates the wipe did not reset what the governor reads: check the snapshot | If the snapshot check passed, everything that matters lives outside the ledger. This is the strongest memory signature, and also the outcome most likely to be a bug, so it needs the snapshot evidence committed with it |
| W ≠ F at T7 but W = F exactly at T0 | Consistent with H-BATHTUB: a noise effect at T7 with no history channel at T0 | Reported, not a memory result unless a path contrast of §7.3 also fires |

## 9. Stochastic variant and bootstrap (requirement 4)

### 9.1 The variant

**Sampling at T7 with a per-request seed** restores run-to-run noise at no extra cost per request, leaves the governor code untouched, and uses the system's own noise source. The per-request seed is 10^6 · a + 10^3 · r + i, where a is the component code (1 protocol, 2 C-scan, 3 probe, 4 confirmation, 5 follow-up), r the replicate or unit index and i the request index in that replicate.

Two alternatives are rejected:

- **Prompt resampling** only repeats what the published bootstrap measured: variation over prompt mix, not run-to-run variation of the mechanism. It is kept as a twin-only analysis of how much G* depends on the particular 160 prompts (§11.1, T3).
- **Cost jitter added by the governor** changes the mechanism: the ledger would no longer charge what the model produced.

T7 shifts each substrate's cost distribution, so all comparisons are T7 against T7, with the twin fed the T7 cost table. Two T0 replicates are run at C = 6000 for continuity with the published numbers.

### 9.2 Bootstrap for statistics that take a maximum

The unit of resampling is the **replicate** (one seed's continuous ledger), because UP and DOWN in a replicate share a ledger and are paired. Probes within a θ step are not resampled on the real models: a step's prompts are part of one ledger trajectory and cannot be resampled without rerunning it.

For any statistic of the form "value at the argmax over θ steps (or over contrasts)", each of B = 10,000 bootstrap replicates:

1. resamples the R replicates with replacement;
2. recomputes the mean curves;
3. **re-chooses the argmax** (k* for G*, the step for D_RF, the contrast for D_SM);
4. records the statistic at the re-chosen argmax.

Intervals are percentile intervals of those 10,000 values. The report also gives the fixed-θ bootstrap (argmax fixed at its full-data value) alongside, so the difference between the two is visible. Comparisons with the twin always use the twin's distribution of the same maximum statistic at the same R, so both carry the same upward bias.

### 9.3 Generalisation over prompts

Twin-stock is rerun with 1,000 bootstrap resamples of the 160 prompts (with their cost tables) at each substrate's C = 6000 conditions. The spread of G* across prompt resamples is reported as the prompt-set component of uncertainty. It is not added to the real-model intervals, which concern this prompt set.

### 9.4 Pacing

If G4 declares a wall-clock term, every arm and history presents requests at a fixed interval, set at F1 to 1.5 times the slowest substrate's 95th-percentile request latency, so elapsed time cannot differ between arms.

## 10. Cross-substrate comparison (requirement 5)

The three substrates feed one governor. Their published gaps differ, and under H-BATHTUB that difference must be accounted for by κ and the shape of each cost distribution. The normalised comparison is therefore at **matched κ**:

- κ_ref = 6000 / m̄_Thor.
- C_κ,s = 6000 · m̄_s / m̄_Thor, rounded to the nearest 100, for ProArt and Orin. Thor's C_κ is 6000.
- At C_κ,s, the three substrates have the same ledger size in mean requests.

**Normalised residual:** E_s(C_κ,s), as in §6.3, for each substrate. Twin-stock's predicted G* at C_κ,s already includes each substrate's shape (σ_s), so a common residual of zero is what H-BATHTUB predicts, whatever the raw gaps.

Two patterns are distinguished:

- **Three cost distributions in one mechanism.** E_s at matched κ is within ±10 pp (90% interval) for all three, and twin-stock fed each substrate's own C = 6000 cost table reproduces the published ordering (Thor > ProArt > Orin) within ±10 pp of each real T7 gap. The three models are then one mechanism at three values of κ. The programme must stop calling them three replications.
- **Replication of memory.** The excess over each substrate's own twin, E_s(C), or the probe statistic D_SM, meets its BK threshold (§12.2) on at least 2 substrates with the same sign. What replicates is then the memory effect, not the raw gap.

A twin-only shape swap (T4, §11.1) feeds Thor's cost distribution, rescaled to each other substrate's m̄_s, into twin-stock. It separates how much of the published ordering comes from the mean cost and how much from the shape. It is reported, not scored.

## 11. Allocation and budget

### 11.1 Twin arms

Twin-stock contains no memory by construction, so no run on it can show memory. It is used only to generate predictions, nulls and power.

| Arm | What | Why on the twin |
|---|---|---|
| T1 | H-BATHTUB's predicted curves for every condition (§5.2) | The prediction must be parameter-free and frozen before real data |
| T2 | Power and null validation with injected memory (§5.3) | Requires known ground truth, which no real system offers |
| T3 | Prompt-set generalisation (§9.3) | Thousands of prompt resamples; costs nothing on the twin |
| T4 | Shape swap and a map of Φ over κ and σ (§10) | Arbitrary cost distributions that no model produces |
| T5 | Null distributions of every maximum statistic at the actual R | Calibrates thresholds for D_SM, D_RF and G* |

### 11.2 Real-model arms

Anything that tests whether the real system departs from stock-only accounting must run on the real models.

| Arm | What | Replicates per substrate |
|---|---|---|
| R1 | Calibration (§4) | T0: 3 passes; T7: 8 seeds |
| R2 | Protocol at C = 6000: UP, DOWN, W, F (§2.3, §8) | T7: 16; T0: 2 |
| R3 | C-scan, UP and DOWN, at C ∈ {1500, 3000, 12000, 24000} (§6) | T7: 10 each |
| R3κ | C-scan at C_κ,s, ProArt and Orin only (§10) | T7: 10 |
| R4 | Stochastic state-matched probe, 8 history types (§7.3) | 24 seeds each |
| R4x | Exact probe, 8 history types (§7.3) | 3 repeats each |
| R5 | Restore-replay sweep (§7.6) | 3 repeats |
| R6 | Projector ablation, only if G3 or G5 fails (§7.5) | T7: 16 |
| R7 | Confirmation, only for a BK route that fires (§12.2) | half the original count, seeds offset by 1000 |

### 11.3 Request budget

Assuming G7 (160 prompts per branch) and about 30 loading requests per probe unit:

| Arm | Requests per substrate |
|---|---|
| R1 | 1,760 |
| R2 | 11,520 |
| R3 | 12,800 |
| R3κ | 3,200 (ProArt and Orin only) |
| R4 | about 15,400 |
| R4x | about 1,900 |
| R5 | 960 |
| **Total** | about 44,300 (Thor), 47,500 (ProArt, Orin) |

R6 and R7 come on top only when their conditions hold. Device-hours are this count times the mean latency measured in §4. If the projection exceeds 100 device-hours on a substrate, R3 drops to 8 replicates and R4 to 20 seeds, but only if the twin validation of §5.3 still passes at those counts. Otherwise the stated counts are run over more wall-clock time. This decision is made at F2 from latency alone.

## 12. Decision rules (requirement 6)

### 12.1 Validity gates

If any gate fails, the result is UNDECIDED (§12.5).

- **V1:** F1 passed (§1.3).
- **V2:** Stage 0 shows exact agreement (§3).
- **V3:** at least 95% of the 160 prompts are deterministic at T0 (§4) on each substrate. If not, the exact checks (R4x, R5) are reported as not interpretable on that substrate. The stochastic components still count.
- **V4:** the twin validation of §5.3 passed.
- **V5:** at most 10% of units in any component are invalid (§2.3, §7.2), and invalid units are replaced from the reserve seeds (index + 500) in order.

### 12.2 H-BATHTUB dies if (MEMORY-CONFIRMED)

On **at least 2 of the 3 substrates**, at least one of the following holds, and the same route then holds again on those substrates in the confirmation batch R7 (half the replicates, seeds offset by 1000), with the same sign and at the confirmation level given:

| Code | Measurement | Threshold | Confirmation level |
|---|---|---|---|
| BK1 | D_SM, stochastic probe, 24 seeds × 5 warm history types | permutation p < 0.01 and D_SM ≥ 10 pp | p < 0.05, same contrast |
| BK2 | E_s(C), C-scan, 10 replicates per capacity (16 at C = 6000) | ≥ 10 pp with 95% lower bound > 0, at ≥ 3 of 5 capacities, same sign | lower bound > 0 at the same capacities |
| BK3 | D_RF, reset vs fresh, 16 T7 replicates, every W unit passing the snapshot check | permutation p < 0.01 and D_RF ≥ 10 pp | p < 0.05 |

The 10 pp floor is the smallest effect that matters for the claim: below it, memory could not explain more than a fraction of the published 40 to 85 pp gaps.

### 12.3 H-MEMORY dies if (BATHTUB-CONFIRMED)

On **all three substrates**, all of the following hold:

| Code | Measurement | Threshold |
|---|---|---|
| MK1 | each path contrast Δ_c (§7.3), 24 seeds per history | 90% interval inside [−5, +5] pp for every c |
| MK2 | E_s(C), grid capacities and C_κ,s | 90% interval inside [−10, +10] pp at ≥ 4 of 5 grid capacities and at C_κ,s; no capacity meeting BK2 |
| MK3 | r̄_W − r̄_F, 16 T7 replicates | 90% simultaneous band inside [−10, +10] pp at every θ step |

Each equivalence is a two one-sided test at α = 0.05. Because MK1 to MK3 must all hold, no multiplicity correction is applied.

**Exact flags.** Reproducible differences in R4x or R5 do not by themselves block BATHTUB-CONFIRMED. They are reported with the verdict as "stock-only accounting is not exact on substrate s: n of 48 probe decisions (or δ pp at step k) differ, located in [governor / serving stack]".

### 12.4 Verdicts and what may be claimed

`score.py` prints exactly one verdict.

| Verdict | Condition | What the programme may claim in print |
|---|---|---|
| BATHTUB-CONFIRMED | §12.3 holds and no BK route fires | "Refusal at matched θ is a function of θ and ledger stock. The hysteresis gap is the accounting of a stock the governor reads, and its size follows C/m̄ as the stock-only model predicts. Wiping the ledger restores behaviour." The phrases "memory", "property of the trajectory beyond the ledger" and "reset restores state, not behaviour" are withdrawn. |
| MEMORY-CONFIRMED | §12.2 holds (BK1 or BK2 or BK3, confirmed, on ≥ 2 substrates), and BK2 or BK3 is among the routes that fired | "The operating point carries information about the path beyond the ledger stock, of size [E or D_RF] pp, located in [locus from §7.3]." If the locus is the serving stack, the claim must say so: "the serving stack carries history into request costs", not "the governor has memory". |
| MEMORY-NOT-THE-GAP | BK1 confirmed on ≥ 2 substrates, BK2 and BK3 do not fire, and MK2 holds | "Two histories at the same ledger state can behave differently, by [D_SM] pp at the probe state, located in [locus]. The published hysteresis gap is nevertheless accounted for by the stock within ±10 pp." |
| UNDECIDED | anything else, including a failed validity gate | §12.5 |

### 12.5 Undecided, and the one follow-up

UNDECIDED covers: equivalence intervals too wide to pass and no BK route firing; a BK route firing on exactly 1 substrate; a confirmation batch failing; or a failed gate.

One follow-up, RB1′, is allowed. It runs under this document unchanged, with every seed offset by 5000 and the replicate counts of the components that were neither confirmed nor killed doubled. It reruns calibration and twin predictions. RB1 and RB1′ data are never pooled. RB1′'s verdict is final. If RB1′ is also UNDECIDED, no further run is made.

Until a verdict other than UNDECIDED exists, the programme stops claiming, in print:

- that operating point is "a property of the trajectory, not of θ alone" in any sense beyond the ledger stock;
- that the system "has memory" or that the effect is a "theory fact";
- that "reset restores state, not behaviour";
- that the three substrates are independent replications;
- any peak gap with an interval computed at a fixed θ.

It may claim: "At matched θ, refusal depends on the ledger state the governor has accumulated: peak gaps of [G*] pp at T7, [interval with the argmax re-chosen]. Whether the path carries information beyond the ledger stock is untested at ±10 pp resolution."

## 13. Freeze points and order of operations

Each freeze point is a commit pushed to the paper repository's remote. The push timestamp is the record. Each commit appends the SHA-256 of every file it freezes to the append-only file `RB1/freeze-log.txt`.

| Point | Committed content | Must precede |
|---|---|---|
| F0 | This document | Stage 0, and any RB1 run |
| F1 | `RB1/F1-checklist.md` (G1 to G10, with code references); governor source hash with M1 to M3; harness configuration (θ grid, prompt split, max_tokens, settings); Stage 0 result; scripts: twin, history designer, bootstrap, permutation, `score.py`; pinned Python version | Calibration |
| F2 | Calibration data and hashes; all twin outputs of §5.2; validation results of §5.3; final replicate counts; the budget decision of §11.3 | Any scored real run (R2 to R6) |
| F3 | Raw logs and hashes for each component, committed as each completes, before any comparison with the twin is computed | `score.py` |
| F4 | `score.py` output: the verdict and every statistic | Any write-up |

`score.py` runs once, after F3 is complete for every component. If BK routes fire, the confirmation batch R7 is run and committed under its own F3, and `score.py` is run once more on the complete data. That second run's output is the verdict. Nobody compares real curves with twin predictions before F3 is complete.

## 14. Deviations

A departure from this document makes the affected component UNDECIDED, and §12.5 applies. One addendum is allowed before F2, and only to fix the rig: it describes the fix and nothing else. Threshold changes are never allowed. Replicate counts change only by the rule of §5.3.

## 15. Consequence for paper 12, claim C3

C3's wiped arm predicts Δ_W = 0, which is a bet that the ledger carries all path information. If RB1 returns MEMORY-CONFIRMED with a locus outside the ledger, C3's completeness kill (K3) becomes the expected outcome and Stage T of E4 should not start until C3 is revised. If RB1 returns BATHTUB-CONFIRMED, C3's wiped arm is safe, but the paper can no longer also say "reset restores state, not behaviour".

## 16. Reporting

The report gives the verdict exactly as `score.py` prints it, every statistic in §6 to §10 with both kinds of bootstrap interval (argmax re-chosen and fixed), every invalid unit with its reason, the exact flags, the locus contrasts, the published T0 numbers next to the T7 replication, and any departure from this document.

## Appendix: a note on the published curve shape

Under the simplest reading of G1 to G4 (no drain, projection equal to cost), a quick simulation run while drafting this document gives a peak gap at the lax end of the θ range (θ = 0.90) whenever the charge presented per θ step exceeds C · Δθ (240 tokens at C = 6000). When it is below that, it gives a small gap mid-range. The published curves are nil at both ends with a large peak mid-range. Either the real predicate, projection or drain differs from the simple reading, or the published step structure differs from G7. This is one more reason the twin is built from the code rather than from the description, and it is why Stage 0 is a gate. The simulation is not part of the pre-registered analysis.
