# Q1 — Lattice bridge checksum: does exact lattice training reproduce on the STM32U5?

**Queue item Q1** (two-Uno-Q experiment queue, 2026-12-27). **Verdict: SURVIVES —
with a measured size limit that is itself a design constraint for paper 12.**

Pre-stated test: identical lattice training on the QRB2210 Linux side and the
STM32U5 MCU side of Uno Q #1 stays bit-identical past 10³ steps, checksum every
100 steps. KILLED if divergence occurs before step 1000.

## Headline result

The S5 configuration (below) trained 1,000 steps on the STM32U5 and produced,
at **every** 100-step checkpoint, the identical checksum and the identical
refused/applied counts as the Python reference — and as C builds on x86-64,
aarch64 (Orin), and the board's own QRB2210 Linux side:

| step | checksum | refused | applied |
|------|----------|---------|---------|
| 100 | a83fcd8b0b4950dd | 754 | 135,222 |
| 200 | f495304e15be11eb | 1,960 | 270,016 |
| 300 | 019d57d3fe50f92b | 5,767 | 402,206 |
| 400 | 900181055c495605 | 14,948 | 529,018 |
| 500 | 34cae93f9cd7034b | 29,871 | 650,081 |
| 600 | 48a4159afbdb585a | 48,237 | 767,694 |
| 700 | c573218910e0458f | 70,715 | 881,173 |
| 800 | 8538b7aa9ac1b018 | 96,717 | 991,128 |
| 900 | d5705fb281ba50fb | 126,698 | 1,097,085 |
| 1000 | **18bd53b1f4f938ef** | **160,248** | **1,199,481** |

MCU records were read out of SRAM over SWD/OpenOCD (`data/mcu_s5_records.json`,
addresses 0x2000e070–0x2000e1d8, 40-byte stride) — the board's sketch Serial
channel remains unmapped on this firmware (see paper 08's bring-up record);
SWD readback is the working observation route and needs no cooperation from
the code under test.

## Configurations, and why there are three

The Q2 harness's full configuration (V=32, D=32, H=4, HD=8, T=16, HID=64;
10,816 params; published 10,000-step checksum `c5f49c25a695a2e6`) was ported
to C first (`code/lattice.c`; the one real porting bug found en route: numpy's
matmul shifts after the full-batch sum, so a per-sample C port must accumulate
raw products and shift once per step). The C port reproduces the full
configuration bit-exactly on every Linux-class substrate tried, including the
Uno Q's QRB2210 (all 10 checkpoints of the 1,000-step run, and the full
10,000-step checksum). **The MCU leg of the full configuration does not run:**
the sketch compiles, links (517,536 of 523,624 B of globals) and flashes, but
never executes. A probe series (below) isolated why: the base firmware's
loadable-module ceiling is far below the linker's limit.

Two reduced configurations of the *same* arithmetic (same LCG data rule, same
RandomState init procedure, same carry-Adam constants, same refusal
definition; only dims and the derived `SCQ = round(2¹⁶/√HD)` change):

- **S1** (V=32, D=16, H=4, HD=4, T=8, HID=32; 3,232 params): bit-identical
  across Python / x86 C / aarch64 C / QRB2210 C — step-1000 checksum
  `e68fd6346e8ef287`, refused 662,791, applied 2,566,376. On the MCU: 152,956 B
  of globals — still over the loadable ceiling; does not run.
- **S5** (V=32, D=8, H=2, HD=4, T=8, HID=32; 1,360 params): bit-identical on
  the same four Linux-class substrates **and on the STM32U5** (table above).
  69,180 B of globals.

## The loadable-module ceiling (measured, not documented anywhere upstream)

Probe sketches with a magic+counter struct, read back over SWD:

| module globals | runs? |
|---|---|
| 12 B (counter probe) | yes — counter 2,382 and counting |
| 64 KB BSS array | yes — counter 2,574 |
| 128 KB BSS array | yes — counter 6,843 |
| 144 KB BSS array | **no** — magic never written |
| 153 KB (S1 training) | **no** |
| 160 KB BSS array | **no** |
| 517 KB (full-config training) | **no** |

Module data lands at ≈0x2000c5xx. The ceiling for loadable globals on this
firmware (arduino:zephyr core 0.51.0) is between 128 KB and 144 KB — roughly a
quarter of the 523,624 B the linker advertises. A sketch that exceeds it fails
*silently*: upload reports success, nothing executes, no console output (the
base firmware prints nothing on USART1 at boot, verified with the router
stopped and the port captured across a reset). A `malloc(600 KB)` probe is
not a workaround: the returned block's `memset` faults/corrupts (magic bytes
land, fill and counter do not) — the malloc arena is not a safe route to more
state memory from a sketch.

**Consequence for paper 12's architecture:** the referee-on-MCU design is
sound — the MCU reproduces the learner's arithmetic bit-for-bit — but the
referee's *resident* state budget on this firmware is ≈128 KB of module
globals, not 512 KB. A referee that must shadow a larger learner has to
stream state or hold a smaller model than the learner. That is a workable
constraint (the S5 referee shadows a 1,360-param learner exactly), and it is
now a measured number rather than an assumption.

## What was verified where

- Full config C port: 1,000-step checkpoints identical on VM (Python + C),
  Orin (C), ProArt (C), QRB2210 (C); 10,000-step checksum `c5f49c25a695a2e6`
  reproduced by the C port (matches paper 09's published value).
- S1 and S5: Python reference generated independently of the C port
  (`code/q2_small.py`, `code/q2_s5.py`); C matched on every substrate above
  before any MCU attempt.
- MCU: results struct dumped from SRAM and compared field-by-field against
  the Python reference — all 10 checkpoints, checksums and both counters.

## Artefacts

`code/` — lattice.c (parameterised C port, host + MCU builds), q2_small.py,
q2_s5.py, the Q1S5 sketch, the three probe sketches (the ceiling measurement
instruments), OpenOCD dump configs. `data/` — reference checkpoint JSONs for
all three configurations, the MCU's extracted records, init/data fixtures
for S1 and S5.

## Open

- Uno Q #2 as second-board control (queue Q1's control arm): board #2 has
  never enumerated on its host (physical-layer stop, paper 08 record) — the
  control run is staged and takes minutes once the board enumerates.
- Serial readback remains unmapped; SWD readback is the standing route.
