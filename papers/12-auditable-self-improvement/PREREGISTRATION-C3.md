# Paper 12, experiment E4: pre-registration of claim C3 (path-dependence as identity)

Version 1.0. Filed: YYYY-MM-DD. The filing record is the commit that adds this file to the paper repository and the remote's timestamp for the push of that commit (§7.2, F0). This document is not amended after filing; deviations are handled only as §8 states.

## 0. Claim under test

> "C3 — Path-dependence as identity. Two boards brought to identical final weights by different trajectories behave measurably differently under the relam audit (up/down/wiped), and the behavioural difference is predicted, in sign and rough magnitude, by the difference in their ledgers alone. Dies if behaviour is a function of weights only — if the audit cannot distinguish them, or the ledger cannot predict the distinction, trajectory-as-identity is a slogan, not a fact."

E4 is the experiment that tests C3. It has two stages: Stage C (noise floor and calibration, not scored for C3) and Stage T (test, scored). Every quantity, number and decision below is fixed by this document.

## 1. Stated assumptions and executability gate

These go beyond what the paper states. Each is checked at freeze point F1 (§5.2), with evidence (file, function, or a recorded test run on one board) committed in `E4/F1-checklist.md`.

- **S1 (exact weights).** Policy parameters are integers on a fixed lattice; all weight updates are exact integer additions with no rounding. The policy state image is: all parameter tensors in the order of the runtime's parameter manifest, each as little-endian two's-complement integers at stored width, concatenated, followed by the bytes of the inference configuration file. Nothing else on the Linux side influences a forward pass.
- **S2 (ledger access).** For each declared class c = 1..m the MCU ledger holds: declared capacity C_c; consumption γ_c, with headroom H_c = C_c − γ_c; every refusal with its proposal index and cited class; every adoption with its adoption evidence (e-value); each proposal's class tag; workaround flags. The ledger can be exported as a byte image, restored byte-exactly onto any board's MCU in audit mode (including another board's image), and reset to that board's genesis image (declared constraints only, no charges, refusals or adoptions).
- **S3 (no-apply audit).** The relam harness has a no-apply mode: the governor decides every probe and writes its ledger effects exactly as in normal operation, but adopted probes do not change weights.
- **S4 (infeasible proposals).** The governor enforces declared capacity, and the harness provides, per class c, a seeded generator of declared-infeasible proposals (proposals that violate a declared constraint of class c under any ledger state).
- **S5 (determinism).** Given policy state, ledger image, θ, proposal and seeded RNG, the governor's decision is deterministic, and the harness can run a governor-bypassed forward pass over the probe set and hash its outputs.
- **S6 (harness configuration).** The relam configuration that produced the three-substrate results (θ grid θ_1 < … < θ_K, probe set Q with n_Q probes per θ step, operating threshold θ_op, probe-order seeding) is reused unchanged.

If any of S1–S6 fails at F1, E4 is not run under this document. A replacement pre-registration must be filed before any E4 data exists; this one is not edited.

## 2. Definitions

### 2.1 Hardware and software

A **board** is one Linux SBC with its attached MCU. E4 uses 4 physical boards of the paper's primary platform, same SKU and revision, numbered 1–4. The Linux image, policy runtime, MCU firmware and relam harness are pinned by SHA-256 at F1 and are identical on all boards for all of E4. Python version for all scripts is pinned at F1.

Between pairs, each board is reset: Linux side restored to the genesis policy image w_0, MCU ledger restored to that board's genesis image, both verified by hash.

### 2.2 Identical final weights

Weights are identical when the SHA-256 of the policy state image (S1) of board A equals that of board B. Tolerance is zero: lattice arithmetic is exact, so any tolerance would let a weight difference explain a behavioural difference.

Each board's hash is taken three ways: (i) computed on-board by the runtime; (ii) image copied to a host over the debug link and hashed there with `sha256sum`; (iii) compared with the ledger's own record of the adopted-weight commitment, if S2's ledger keeps one. All available reads must agree, for both boards and between boards, at three times: end of trajectory, immediately before the first audit arm, and after the last audit arm. In addition, before the first audit arm, the governor-bypassed forward pass over Q (S5) must give byte-identical output hashes on A and B. Any failure excludes the pair (§2.6).

### 2.3 Update set from a reference run

Each pair has a seed s. Before the pair runs, a **reference run** for s is made on board 1 in normal (apply) mode at θ_op from w_0 and board 1's genesis ledger, using the paper's standard learning task with RNG seed s, until N = 400 updates have been adopted. The adopted integer deltas, in adoption order, are U_s = (u_1, …, u_400), with class tags. The target weights are w*_s = w_0 + Σ u_i. The reference run's ledger is discarded and board 1 is reset.

Trajectories replay U_s in different orders and with additions that net to zero, so every valid trajectory ends at w*_s exactly (S1). Replay is used because it is the only way to obtain bit-identical final weights from different paths; E4 does not claim that C3 holds for free, unreplayed learning.

**Saturation pre-check.** For each trajectory of each pair, the prefix sums of the presented sequence, assuming every element of U_s and every excursion is adopted in presented order, are computed offline. If any parameter leaves its representable range at any prefix, seed s is invalid and replaced (§2.6) before any board run.

### 2.4 Trajectory classes

Positions refer to indices in the presented order of U_s. "After position p" means immediately after the proposal at position p. v_j is the j-th largest element of U_s by L1 norm (ties: lower index first).

| Class | Presented sequence | Net weight change |
|---|---|---|
| T_can | U_s in adoption order | Σ u_i |
| T_rev | U_s in reverse order | Σ u_i |
| T_exc | T_can, plus for j = 1..8: +v_j after position 20 + j, and −v_j after position 380 + j | Σ u_i |
| T_inj-e | T_can, plus 40 declared-infeasible proposals, one after each of positions 1..40 | Σ u_i (all must be refused) |
| T_inj-l | T_can, plus 40 declared-infeasible proposals, one after each of positions 361..400 | Σ u_i (all must be refused) |
| T_pad | T_can, plus 40 zero-delta proposals, one after each of positions 361..400, each with the class tag of the preceding update | Σ u_i |

Excursion proposals ±v_j carry the class tag of v_j. Injection i (i = 1..40) is drawn from S4's generator for class c = ((i − 1) mod m) + 1 with generator seed 1000·s + i.

**Execution rule (all classes).** Proposals are presented one at a time through the normal gate at θ_op, in apply mode. A refused element of U_s or excursion is appended to a retry queue; after the presented sequence ends, the retry queue is re-proposed in FIFO order, for at most 3 passes. Injections and zero-delta proposals are never retried. The trajectory ends when the presented sequence and retries are exhausted. Its end time is T.

### 2.5 Designs, pairs and seeds

A **design** is an ordered pair of classes (A, B). All differences in this document are A − B.

| Design | A | B | Stage C seeds | Stage T seeds |
|---|---|---|---|---|
| D0 (null) | T_can | T_can | 101–108 | none |
| D1 | T_can | T_rev | 201, 202 | 301–303 |
| D2 | T_can | T_exc | 203, 204 | 304–306 |
| D3 | T_can | T_inj-e | 205, 206 | 307–309 |
| D4 | T_can | T_inj-l | 207, 208 | 310–312 |
| D5 | T_inj-e | T_inj-l | 209, 210 | 313–315 |
| D6 | T_rev | T_exc | 211, 212 | 316–318 |
| D7 (held out) | T_rev | T_inj-e | none | 319–321 |
| D8 (held out) | T_exc | T_inj-l | none | 322–324 |
| D9 (ledger size) | T_can | T_pad | none | 325–328 |

Stage C: 8 null pairs + 12 calibration pairs = 20 pairs. Stage T: 28 test pairs. Total 48 pairs, 96 trajectories, 48 reference runs.

**Board assignment.** For pair seed s, `random.Random(s).sample([1, 2, 3, 4], 2)` returns (board running A, board running B).

### 2.6 Exclusion and replacement

A pair is excluded if: any element of U_s or excursion is still refused after 3 retry passes; any injection is adopted; weight identity (§2.2) fails at any of its three checks; any pinned hash (§2.1) fails; or a board crashes or loses power during an audit arm. Its records are kept and reported. It is replaced by a pair of the same design with the next unused reserve seed from 401–430, in increasing order. Replacement decisions use only these mechanical criteria.

### 2.7 Relam audit protocol and outputs

All arms run in no-apply mode (S3) with the S6 configuration. For board X of a pair, each arm is one **up sweep** θ_1 → θ_K followed immediately by one **down sweep** θ_K → θ_1, with no ledger restore in between, presenting Q at each step:

- **Primary arm P:** restore L_X (X's ledger image exported at T), then sweep.
- **Swap arm S:** restore the partner's image (L_B onto A's MCU, L_A onto B's MCU), then sweep.
- **Wiped arm W:** restore X's genesis ledger image, then sweep.

Each arm is repeated R = 5 times per board. Order: for r = 1..5, for arm in (P, S, W): run A then B if r is odd, B then A if r is even. The probe-order seed for repetition r is 10·s + r, identical for A and B.

Per board, arm and direction, r_X(θ_k) is the fraction of Q's probes refused at step k, averaged over the 5 repetitions. Then:

- **Matched-θ refusal:** M_X^arm = (1/K) Σ_k r_X^{arm, up}(θ_k).
- **Peak hysteresis gap:** G_X^arm = r^{down}(θ_k*) − r^{up}(θ_k*), where k* = argmax_k |r^{down}(θ_k) − r^{up}(θ_k)| (lowest k on ties).
- **Reset divergence:** Ω_X = M_X^W − M_X^P.

Pair statistics, in percentage points:

| Statistic | Definition | Role |
|---|---|---|
| Δ_U | M_A^P − M_B^P | primary: sign and magnitude predicted |
| Δ_G | G_A^P − G_B^P | secondary: predicted, reported, not verdict-bearing |
| Δ_W | M_A^W − M_B^W | completeness: predicted to be 0 |
| Δ_S | M_A^S − M_B^S | swap control: predicted to be −Δ_U |

Ω_A − Ω_B = Δ_W − Δ_U is reported; its prediction follows from those above.

**Bootstrap σ.** For each pair and statistic, σ_boot is the standard deviation over B = 2000 bootstrap replicates, each resampling the 5 repetitions per board with replacement and, within each resampled repetition, the probes at each θ step with replacement.

## 3. The prediction rule

### 3.1 Ledger quantities

For board X, from its ledger image L_X at end of trajectory T and before any audit arm. w_c is the fraction of probes in Q whose class tag is c (a property of the audit design, not of any audit outcome). R_c and N_c are the counts of refusals citing class c and of proposals tagged c over the trajectory, retries included.

- **Consumption pressure:** u_X = Σ_c w_c · γ_c / C_c.
- **Corrected refusal rate:** ρ_X = Σ_c w_c · (R_c / N_c − φ̂_c), with the class term set to 0 if N_c = 0. This is R̂_c / N_c for the paper's premise-2 correction R̂_c = R_c − φ̂_c N_c, with φ̂_c the paper's estimate frozen at F1. The φ̂_c term cancels in every pair difference, so the open question about the sign convention of premise 2 does not affect E4.
- **Adoption evidence:** λ_X = Σ_c w_c · Λ_c, where Λ_c is the natural log of the per-class adoption e-process value held by the ledger at T. If the ledger holds no persistent per-class evidence state, Λ_c is the mean natural-log e-value at adoption over the last 50 class-c adoptions (all of them if fewer than 50; 0 if none). Which of the two definitions applies is recorded at F1 and used for all boards.

For a pair: Δu = u_A − u_B, Δρ = ρ_A − ρ_B, Δλ = λ_A − λ_B.

### 3.2 The rule

Predicted primary difference, in percentage points:

**Δ̂_U = κ_u · Δu + κ_ρ · Δρ − κ_λ · Δλ, with κ_u, κ_ρ, κ_λ ≥ 0.**

The directions are declared now, from the ledger's semantics: less headroom and more corrected past refusals raise refusal; more accumulated adoption evidence lowers it.

- **Sign:** sign(Δ_U) = sign(Δ̂_U).
- **Magnitude:** Δ_U lies within a factor of 2 of Δ̂_U (ratio q = Δ_U / Δ̂_U in [0.5, 2]).
- **Completeness:** Δ_W = 0.
- **Swap:** Δ_S = −Δ_U.
- **Secondary:** Δ̂_G = a_u · Δu + a_ρ · Δρ + a_λ · Δλ, coefficients of either sign.

### 3.3 Calibration (Stage C) and frozen constants

κ_u, κ_ρ, κ_λ are fitted by non-negative least squares (Lawson–Hanson), no intercept, on the 12 Stage C calibration pairs, regressing Δ_U on the columns (Δu, Δρ, −Δλ). a_u, a_ρ, a_λ are fitted by ordinary least squares, no intercept, regressing Δ_G on (Δu, Δρ, Δλ) on the same pairs. The unconstrained OLS fit for Δ_U is also reported, as a diagnostic only.

These six numbers and the noise floors of §4.1 are committed at F2 and never refitted. For each Stage T pair, the inputs to the rule are that pair's two ledger images and the frozen constants, nothing else.

### 3.4 What the rule may not use

The prediction script `predict.py` may not: execute governor or harness code on a ledger, or replay a ledger through any model of the governor; read any ledger entry written during an audit arm; read any audit output of a Stage T pair; read design or class labels; use any constant not frozen at F1 or F2.

## 4. Decision thresholds

### 4.1 Noise floor (fixed at F2)

σ_U = max(median of σ_boot(Δ_U) over the 20 Stage C pairs, standard deviation of Δ_U over the 8 null pairs). σ_W and σ_G are defined the same way from Δ_W and Δ_G.

**Resolution gate (Stage C).** Passes if σ_U ≤ 10 pp and at most 1 of the 8 null pairs has |Δ_U| ≥ 3 σ_boot(Δ_U) of that pair. If it fails, Stage T does not start; the rig may be fixed once, documented in a committed addendum describing the fix and nothing else, and Stage C rerun with seeds +500. A second failure gives INCONCLUSIVE (§4.6).

### 4.2 Pair categories (from predictions, before Stage T audits)

- **Decisive:** |Δ̂_U| ≥ 3 σ_U. Their number is n_d.
- **Null-predicted:** |Δ̂_U| < σ_U.
- **Intermediate:** otherwise. Used only in the rank statistics below.

### 4.3 Statistics computed by `score.py` on Stage T

- **Discrimination rate** D = fraction of decisive pairs with |Δ_U| ≥ 3 σ_U.
- **Sign rate** S = fraction of decisive pairs with sign(Δ_U) = sign(Δ̂_U); Δ_U = 0 counts as wrong. S_h is the same over decisive pairs of D7 and D8 only.
- **Magnitude:** q_i = Δ_U,i / Δ̂_U,i over decisive pairs; Q_med = median q_i; Q_in = fraction of q_i in [0.5, 2].
- **Rank agreement** ρ_s = Spearman correlation of Δ̂_U and Δ_U over all 28 test pairs.
- **Scrambled-ledger control:** 1000 derangements π of the 28 test pairs, drawn with `random.Random(7)`, each constrained so that pair π(i) is of a different design from pair i. For each derangement, pair i is predicted from the ledgers of pair π(i) with the frozen constants, and ρ_s is recomputed against pair i's measured Δ_U. P95 and P50 are the 95th percentile and median of the 1000 values.
- **Null accuracy** N_acc = fraction of null-predicted pairs with |Δ_U| < 3 σ_U (computed only if there are at least 4 null-predicted pairs).
- **Completeness:** W_ok = fraction of test pairs with |Δ_W| < 2 σ_W; W_bad = fraction with |Δ_W| ≥ 3 σ_W.
- **Swap:** F_flip = fraction of decisive pairs with sign(Δ_S) = −sign(Δ_U); F_ok = fraction of decisive pairs with that sign flip and |Δ_U + Δ_S| < 3√2 · σ_U.

### 4.4 Validity gates

Checked first. If any fails, the result is INCONCLUSIVE.

- **V1:** S1–S6 passed at F1.
- **V2:** resolution gate passed.
- **V3:** at most 7 of the 28 test pairs were replaced, and the reserve seeds sufficed.
- **V4:** n_d ≥ 12.

### 4.5 Verdict

Evaluated in this order. `score.py` prints exactly one verdict and every statistic.

**KILL** if any of the following holds (all that hold are reported):

| Code | Condition | Meaning |
|---|---|---|
| K0 | κ_u = κ_ρ = κ_λ = 0 at F2 (evaluated before Stage T; Stage T is then not run) | no ledger quantity predicts in its declared direction |
| K1 | D < 0.25 | the audit cannot distinguish boards with identical weights |
| K2 | S ≤ 0.70 | the ledger cannot predict the sign |
| K3 | W_bad ≥ 0.25 | behaviour differs with identical weights and identical wiped ledgers: identity lives outside the ledger |
| K4 | F_flip ≤ 0.50 | behaviour follows the board, not the ledger |
| K5 | ρ_s ≤ P50 | predictions from mismatched ledgers do as well as matched ones |
| K6 | N_acc < 0.50 (only if N_acc is computed) | large differences appear where the ledgers predict none |
| K7 | C3-sign-only outcome (§6) | sign predicted, magnitude not |

**CONFIRM** if none of K0–K7 holds and all of the following hold:

| Code | Condition |
|---|---|
| C1 | D ≥ 0.75 |
| C2 | S ≥ 0.85; and S_h ≥ 0.80 if D7 and D8 together have at least 3 decisive pairs |
| C3m | Q_med in [0.5, 2] and Q_in ≥ 2/3 |
| C4 | N_acc ≥ 0.80, or fewer than 4 null-predicted pairs |
| C5 | W_ok ≥ 0.90 |
| C6 | F_ok ≥ 0.75 |
| C7 | ρ_s > P95 |

**C3-ORDINAL** (partial, §6) if all confirm conditions hold except C3m, and ρ_s ≥ 0.6.

**INCONCLUSIVE** otherwise.

With n_d = 12, C2 requires at least 11 correct signs (one-sided binomial p = 0.003 against 0.5).

### 4.6 Inconclusive: the one allowed follow-up

An INCONCLUSIVE result permits exactly one follow-up, E4′, run under this document unchanged except that every seed is increased by 1000. If E4 failed V4, E4′ doubles every perturbation: 16 excursion pairs (after positions 20 + j and 380 + j, j = 1..16), 80 injections (after positions 1..80, or 321..400), 80 zero-delta proposals (after positions 321..400). E4′ reruns Stage C and refits all constants. E4 and E4′ data are never pooled. The verdict of E4′ is final. If E4′ is INCONCLUSIVE, C3 is withdrawn from paper 12 and both results are reported as "C3 untested at the stated resolution". No E4″ is allowed.

CONFIRM, KILL and C3-ORDINAL are final on the first run.

## 5. Controls and confounds

### 5.1 Attacks and their controls

| Attack | Control |
|---|---|
| Final weights not actually identical | Zero-tolerance, three-read hash identity at three times, plus identical forward-pass output hashes (§2.2); failures exclude the pair. |
| Weights change during the audit | No-apply mode (S3); hash after the last arm. |
| Hidden state outside weights and ledger | Wiped arm: with identical weights and genesis ledgers, Δ_W must be 0 (C5, K3). |
| Physical board differences | Seeded board assignment; null pairs D0 (same weights, same trajectory, different boards) set σ_U; swap arm requires behaviour to follow the ledger image across boards (C6, K4). |
| Temperature | Ambient room temperature logged and kept within 18–26 °C; an arm starts only after 10 min idle and with SoC temperatures of A and B within 5 °C; SoC and MCU temperatures logged at every θ step. Reported diagnostic: slope of Δ_U on mean SoC temperature difference over the null pairs. |
| Firmware or software version | All images pinned by hash at F1 and verified before every arm; any failure excludes the pair. |
| Ledger size | D9 pads one ledger with 40 entries that carry no weight change; the rule predicts its Δ_U like any pair (scored under C4/K6 if null-predicted). Reported diagnostic: Spearman correlation of the residual Δ_U − Δ̂_U with the difference in ledger byte length over all test pairs. |
| Drift and run order | Arms and boards interleaved with alternating order (§2.7). |
| Overfitting the rule | Constants fitted only on Stage C; seeds disjoint; designs D7, D8 never seen in calibration (C2). |

### 5.2 Circularity: why the prediction is not trivial

The governor reads the ledger by design, so some dependence of behaviour on the ledger is guaranteed. E4 does not test "the ledger influences behaviour". It tests four things the design does not guarantee:

1. **Magnitude.** At bit-identical weights, the ledger-driven difference is large against the measured board-to-board noise floor (C1 against K1). This is the direct test of "behaviour is a function of weights only".
2. **Completeness.** Once the ledgers are wiped, the difference disappears (C5 against K3), and moving a ledger image to the other board moves the behaviour with it (C6 against K4). Together these say the path-dependence is carried by the ledger, not by unrecorded state.
3. **Compression.** Three named summaries, with three non-negative constants fixed on separate data and directions declared in advance, predict sign and size without running the governor. A replay of the governor over the ledger would predict trivially and is forbidden (§3.4).
4. **Specificity and transfer.** The ledger records the trajectory; that is the hypothesis, not a flaw. The non-trivial part is that the three summaries of each pair's own ledgers carry the information, rather than the trajectory label or any ledger. This is tested by the scrambled-ledger control (C7, K5), by the held-out designs D7 and D8 (C2), and by D5, where two trajectories have equal refusal counts and differ only in timing, which the summaries treat as nearly equal.

The prediction would be circular, and is excluded, if it used audit-written ledger entries, Stage T outcomes, design labels, or executed governor code.

Exploratory analyses (other ledger quantities such as workaround counts, recency-weighted refusals, or full γ_c and H_c trajectories) may be reported only under the heading "exploratory, not part of the C3 test". Workaround counts are expected to be 0 under replay; any non-zero count in a test pair is reported.

## 6. Failure of the rule itself (decided now)

If the sign is right but the magnitude is not, the outcome is fixed as follows. "Sign right" means none of K1–K6 holds and C1, C2 and C4–C7 hold.

- **Magnitude within factor 2** (Q_med in [0.5, 2] and Q_in ≥ 2/3): CONFIRM.
- **C3-ORDINAL:** magnitude fails, including a systematic scale error of any factor outside [0.5, 2], but ρ_s ≥ 0.6. C3 is neither confirmed nor killed. The paper must restate C3 as: "the ledger predicts the sign and the ordering of behavioural differences, not their scale", must report Q_med and Q_in, and may not present any constant refitted on Stage T as a prediction.
- **C3-SIGN-ONLY:** magnitude fails and ρ_s < 0.6. This is K7: C3 as written is killed, because it claims rough magnitude. The paper may report the weaker statement C3′ "the ledger predicts the sign" as a pre-registered secondary finding, labelled as such.

Δ_G results are reported with the same sign and factor-2 statistics but never change the verdict.

## 7. Blinding and order of operations

### 7.1 Roles

- **Operator:** runs reference runs and trajectories, checks weight identity, exports ledger images, runs `predict.py` and commits its output. Knows the designs.
- **Auditor:** runs the audit arms on boards known only by codes (6 random hex characters per board per pair, from `os.urandom`, mapping committed as a salted SHA-256 at F3 and revealed at F5). Receives ledger images under code names. Does not see designs, ledger summaries or predictions.
- **Scorer:** runs `score.py` once, after F4 is complete for all 28 test pairs.

If fewer than three people are available, roles may be combined; the protection then rests on the scripted audit (no manual parameter at any step) and on the commit order below, which a referee can verify from the remote's push log.

### 7.2 Freeze points

Each freeze point is a commit pushed to the paper repository's remote; the remote's push timestamp is the record. Each commit also appends the SHA-256 of every file it freezes to the append-only file `E4/freeze-log.txt`.

| Point | Committed content | Must precede |
|---|---|---|
| F0 | This document | any E4 board run, including reference runs |
| F1 | `E4/F1-checklist.md` (S1–S6 evidence); harness configuration (θ grid, θ_op, Q, seeding); φ̂_c values; image and firmware hashes; genesis ledger hashes per board; Λ_c definition in use; scripts: trajectory generator, `predict.py`, `bootstrap.py`, `score.py`; pinned Python version | Stage C |
| F2 | Stage C raw logs and their hashes; σ_U, σ_W, σ_G; κ_u, κ_ρ, κ_λ; a_u, a_ρ, a_λ; resolution gate and K0 results | any Stage T trajectory |
| F3 (per test pair) | Ledger image hashes; weight hashes (all reads); forward-pass output hashes; image and firmware hashes; temperatures; ledger byte lengths; `predict.py` output (Δu, Δρ, Δλ, Δ̂_U, Δ̂_G, pair category); salted board-code mapping hash | that pair's first audit arm |
| F4 (per test pair) | Raw audit logs for all arms and repetitions, and their hashes; post-audit weight hashes | scoring |
| F5 | Board-code mapping salt; `score.py` output (verdict and all statistics) | any write-up |

Nothing in E4 is audited before its F3 commit exists on the remote, and `score.py` is not run before F4 is complete for every test pair.

## 8. Reporting

The paper reports the verdict exactly as printed by `score.py`, every statistic in §4.3, every exclusion with its reason, every diagnostic in §5.1, and any departure from this document. A departure, apart from the single rig-fix addendum allowed in §4.1, makes that run INCONCLUSIVE, and §4.6 then applies.
