# Paper 08 — on-device addendum: Arduino Uno Q bring-up (2026-12-27)

**Status: LINUX SIDE REACHED VIA ADB ON THE ORIN (2026-12-27 ~15:12
AKST) — see the last update. NO ON-DEVICE MEASUREMENTS EXIST YET.**
This addendum records the state honestly so the E1→E3 ladder's first
real step is on record. Nothing below is a hardware result; paper 08's
numbers remain simulation-only (csi-snap 134,400 B fixed vs 23,584 B
snap; deadband-link packets −40%, alarm latency 85.8 s → 2.2 s) until
the experiments listed here actually run.

## Hardware now on the bench

Casey plugged an **Arduino Uno Q** (Ventuno Q) into the ProArt on
2026-12-27. Verified identification:

- Serial 577674802; USB VID:PID 2341:0078 (composite: ADB interface +
  CDC ACM serial)
- Dual-brain: Qualcomm QRB2210 (Linux/Debian side) + STM32U5 (MCU side)
- arduino-cli: FQBN `arduino:zephyr:unoq`, core `arduino:zephyr`
- Full bring-up record with exact working commands:
  `~/unoq-lab/BRINGUP.md` on the ProArt

## What works

- Board detection from WSL via usbipd attach (Windows BUSID 2-1 →
  `/dev/ttyACM0`); arduino-cli 1.6.1 sees the board by name/FQBN.
- Toolchain install path proven end-to-end except the download itself
  (see blockers).

## Blockers (why E1 has not run)

1. **Linux side unreachable.** `adb devices` reports the board
   `offline` persistently (~45 min after plug-in, across reconnects
   and a detach/attach cycle, from both Windows and WSL adb). The USB
   gadget enumerates but adbd never handshakes — first-boot
   provisioning incomplete or Debian userspace not fully up.
   First suspect: **power** — the Uno Q specifies 5 V ⎓ 3 A USB-C PD
   and is sitting on a laptop USB port. Second: first-run via Arduino
   App Lab on the Windows desktop.
2. **MCU core download in progress, very slow.** `arduino:zephyr`
   core install started 2026-12-27 ~12:58 AKST on the ProArt; the
   97 MB toolchain file moved at ~6 KB/s effective on the shared
   house pipe (ETA ~50 min for that file alone). No local copy of the
   core exists on either OS install (Windows Arduino15 has avr/esp32
   only). Detached + resumable; it finishes when it finishes.
3. Factory MCU firmware is silent on ttyACM0 (no banner, no console
   response) — expected until the first sketch upload lands.

A host-side trap worth recording: ASUS GlideX's elevated adb server
on the ProArt grabs the board's ADB interface and makes usbipd
re-attach fail with "Device busy (exported)" until it is stopped via
its own client's `kill-server`. Full detail in the bring-up record.

## Queued experiments (unchanged from the plan, in order)

- **E1a** deadband+snap pipeline on-device: sensor-like stream,
  measured bytes/state vs fixed-rate baseline, against the sim's
  134,400 B / 23,584 B pair.
- **E1b** a no_std constraint crate (deadband-filter or trit-algebra
  core) compiled for the STM32U5: what fits (flash/RAM), what doesn't.
- **E1c** snap-decision loop timing on-device vs the sim's assumptions;
  energy basics if instrumentation allows.

Each will be reported measured-vs-sim side by side, negatives kept.

## Update — replacement cord retry, 2026-12-27 ~13:19 AKST

Casey swapped the USB cord; the board was re-attached (GlideX grab
cleared by its own kill-server, as recorded) and re-tested.

- **Enumeration is now clean:** single attach, cdc_acm bind, no
  disconnect/brownout cycling in dmesg. The cord was plausibly part
  of the problem.
- **adb is still `offline`** — persistent across an adb-server
  restart, a 45 s boot wait, and `adb reconnect offline`. Serial
  remains silent (0 bytes in an 8 s listen).
- Revised reading: clean enumeration with zero brownout resets
  weakens the under-power theory. Prime suspect is now the board's
  Debian userspace/adbd never completing first-boot provisioning;
  next step is the Arduino App Lab first-run on the Windows desktop.
- The arduino:zephyr core download continues (~21% of the 97 MB
  toolchain, ETA ~46 min at check time); the MCU route may open
  independently of the Linux side once it lands.
- Still no on-device measurements. E1a–E1c remain queued, unchanged.

## Update — board moved to the Orin, 2026-12-27 ~15:08 AKST

Casey unplugged the Uno Q from the ProArt and plugged it into the
Orin (Jetson Orin Nano, kernel 6.8.12-1021-tegra). Checked from the
Orin over SSH within minutes of the move.

- **Found, clean enumeration:** `lsusb` shows Bus 001 Device 006,
  ID 2341:0078 "Arduino SA Uno Q - uno-q", serial 577674802 — the
  same board. dmesg shows a single attach at uptime 4626 s:
  tegra-xusb registered the device and cdc_acm bound it as
  `/dev/ttyACM0`. No brownout/disconnect cycling (contrast the
  early ProArt session).
- **Interfaces:** the composite descriptor carries the ADB
  interface (vendor-specific class 255 / subclass 66 / protocol 1)
  plus the CDC ACM comm + data pair — the full composite is
  presented to this host, as on the ProArt.
- **Serial:** `/dev/ttyACM0` present; a 6 s listen at 115200 baud
  returned 0 bytes — factory MCU firmware still silent, as before.
- **adb state: not testable from the Orin yet — there is no adb
  binary installed on that box.** The board-side question (does
  adbd complete its handshake on a fresh host with the good cord?)
  stays open until adb is installed there; that install is the
  recorded next step. No claim made either way.
- Still no on-device measurements. E1a–E1c remain queued, unchanged.

## Update — adb installed on the Orin: board is ONLINE, 2026-12-27 ~15:12 AKST

The recorded next step was done: `android-tools-adb` installed on
the Orin from the Ubuntu archive (adb 1.0.41 / platform-tools
34.0.4). Result, exactly as observed:

- **First contact state:** `adb devices` (run as the `casey` user)
  reported `577674802  no permissions (missing udev rules?)` — a
  host-side device-node access issue, not a board state.
- **Root-server test:** with the adb server run under sudo,
  `adb devices` reported **`577674802  device`** — online — and
  stayed online across repeated polls.
- **Permanent fix:** udev rule
  `/etc/udev/rules.d/51-arduino-unoq.rules` (VID 2341, PID 0078,
  MODE 0666 + uaccess) added on the Orin; after a server restart the
  plain user-level `adb devices` also reports `device`.
- **Verdict on the ProArt "offline":** the board's adbd handshakes
  fine on a fresh host with the good cord. The persistent ProArt
  `offline` was a ProArt-host-side problem (its adb stack / GlideX
  interference are the standing suspects), NOT a board fault and NOT
  incomplete first-boot provisioning. Blocker 1 above is retired.

**Shell access confirmed** (`adb shell`, user `arduino`, uid 1000,
member of sudo/docker/dialout groups):

- `Linux uno-q 6.16.7-g0dd6551ae96b aarch64`, **Debian GNU/Linux 13
  (trixie) 13.1**, uptime normal, load ~0.
- RAM 3.7 GB total (~3.3 GB available); root filesystem 9.8 GB on
  eMMC, 3.0 GB free (69% used).
- Running services include **adbd**, **arduino-app-cli** (App CLI
  daemon), **arduino-router** + **arduino-router-serial** (MCU
  bridge), docker + containerd (Arduino Apps runtime), lightdm,
  NetworkManager.
- Board-side **arduino-cli 1.3.1** is installed at `/usr/bin`, and
  the **`arduino:zephyr` core 0.51.0 is already installed on the
  board itself** — the slow ProArt-side core download is not needed
  for the board's own toolchain.
- `/home/arduino/ArduinoApps` exists and is empty: no apps deployed
  yet. `arduino-cli board list` over adb returned empty (the router
  service owns the MCU path; enumeration route still to be mapped).

**App Lab-less route works:** the App CLI daemon + arduino-router
services are running on the board, so the app/sketch workflow is
reachable over adb + arduino-cli without the App Lab GUI. What
remains unmapped: the exact sketch-upload path to the STM32U5 from
this shell, and whether the zephyr toolchain on the board can
compile locally or expects host-side builds.

- Still no on-device measurements. E1a–E1c remain queued; the path
  to them is now through this adb shell instead of the ProArt.

## Update — BOARD PROGRAMMABLE; queue remade and flashed (2026-12-27 ~16:0x AKST)

The Orin move unblocked everything except serial readback:

- **adb is ONLINE from the Orin** (`577674802 device`, shell as
  `arduino` on the board's Debian). The ProArt `offline` was a
  ProArt-host fault (usbipd/GlideX path), not the board: no power
  problem, no missing first-run. Both earlier theories are dead.
- The board carries its own toolchain (arduino-cli + zephyr core
  0.51.0, openocd). Working recipe, exact: push sketch to the board
  over adb; compile and upload **on the board** with
  `TMPDIR=/home/arduino/tmpbuild` (required — the board's
  arduino-cli defaults to the nonexistent Android path
  /data/local/tmp); upload flashes the STM32U5 via the board's own
  openocd/gpiod path (idcode verified, sketch slot 0x080F0000,
  reset run). Full record: `~/unoq-lab/BRINGUP.md` on the ProArt.
- The ProArt x86_64 core (1.1.0) also finished installing (toolchain
  sha256-verified against the official index and relayed into
  staging), so the ProArt route is ready whenever the board is
  plugged back into it.
- **The queue was remade for the board** (Casey's direction: the
  remake is its own innovation): `deadband-link-unoq` — a header-only
  C++ port of the deadband-link policy (deadband+heartbeat admission,
  priority store-and-forward, windowed packer, γ+H=C ledger) plus a
  Rust mirror, pinned decision-for-decision by a cross-check test.
  Its bench sketch runs the full deadband-link scenario (6 channels,
  1800 s simulated time) on-device. Host run of the identical code:
  naive 520 packets / 1,200 drops / 92.6 s alarm latency vs policy
  325 / 0 / 1.0 s — the sim's verdicts (520→312, 1,201→0,
  85.8→2.2 s) reproduced in direction and magnitude.
- The bench sketch **compiled on the board and was flashed**;
  CPU execution post-reset is evidenced (openocd halt on the hello
  sketch: PC in flash, live stack, thread mode).
- **Still missing: the serial capture.** MCU serial has not been
  read on any channel (host ttyACM0 with DTR, board monitor proxy
  :7500, ttyHS1 busy behind arduino-router). So E1a's on-device
  metrics line — above all the wall-clock for the 1800 s scenario —
  is still owed; what is claimed is verified flash + verified
  execution, not numbers. Next steps recorded in BRINGUP.md
  (router RPC monitor session; vendor App path; brief router stop
  to read ttyHS1 — the last needs the board's sudo password).
## Update — full actualization on the Orin, 2026-12-27 ~15:14–15:35 AKST

Casey placed the board permanently on the Orin. Both brains are now
working from the Orin's adb shell; every step below was executed
headless, no App Lab GUI.

**Linux side (QRB2210).** adb online throughout (`577674802 device`).
Board facts confirmed from the shell: Debian 13.1, kernel 6.16.7
aarch64, 3.7 GB RAM, eMMC root 9.8 GB / 3.0 GB free; user `arduino`
(sudo/docker/dialout). **Blocker found: the `arduino` account
password is EXPIRED** — sudo demands a password reset before it
will run anything, so all sudo-requiring board administration is
blocked until Casey resets it (an `arduino-passwd` helper exists
on the board). Nothing below needed sudo.

**MCU side (STM32U5) — toolchain mapped and proven end to end:**

- The board carries its own toolchain: arduino-cli 1.3.1 +
  `arduino:zephyr` core 0.51.0 preinstalled. No host-side core
  download is needed at all (retires blocker 2 for this host).
- Compile quirk: arduino-cli defaults its temp dir to the missing
  `/data/local/tmp`; setting `TMPDIR=/home/arduino/tmp` fixes it.
- Flash path mapped: `arduino-flash <sketch.elf-zsk.bin>` is an
  OpenOCD script (GPIOD SWD bitbang) writing the sketch image at
  0x80F0000. It probed the STM32U5 unaided (Cortex-M33, DPIDR read).
- **Hello-world compiled and flashed**: a serial-heartbeat sketch
  (2,444 B) built with `arduino-cli compile --fqbn
  arduino:zephyr:unoq` and written via `arduino-flash` — OpenOCD
  reported the erase/write/reset sequence cleanly.
- **App framework also proven**: `arduino-app-cli app new hello` +
  `app start` (full path argument required) built, deployed, and
  started the app; the Python side runs (logs show its output in
  its container). Two framework gotchas recorded: the default
  sketch profile pulls Bridge libraries (MsgPack etc.) from the
  network — the board has no working route for that, so the
  profile's library list was emptied for a no-Bridge sketch; and
  the daemon shows the same `/Data/Local/Tmp` temp-path symptom
  from its own environment.
- **The one unmapped link: reading MCU Serial output.**
  `Serial` traffic is owned by arduino-router on `/dev/ttyHS1`
  (busy to any other reader); the host-side `/dev/ttyACM0` stayed
  silent in repeated listens; `arduino-app-cli app monitor` (and
  `app ps`) are literally `panic: not implemented` in this build;
  the router's local listener (127.0.0.1:7500) accepts TCP but
  answered neither a raw read nor a websocket handshake in
  probing. So: compile ✓, flash ✓, app deploy ✓, Python side ✓ —
  the sketch's serial stream itself is not yet observed. Candidate
  remaining routes: App Lab GUI monitor, a router-protocol client,
  or board sudo (expired password) to free ttyHS1.

**First experiment — deadband-link queue remade ON the Uno Q
(Linux side, first rung).** `deadband_link_unoq.py` (Python stdlib,
archived in `experiments/unoq-2026-12-27/` with both result files)
records a REAL stream from the board itself — CPU load, SoC
temperature, free memory at 10 Hz for 120 s, plus 6 injected alarms
and 60 bulk messages (200 B each) — then replays that one recorded
stream through two packers under an 80 B MTU link draining at
4 packets/s, queue cap 200 packets:

| metric (120 s stream, ~1,153 telemetry) | FIFO baseline | deadband-link |
|---|---|---|
| drops | 660–661 | 156–198 (−70…−76%) |
| alarms delivered in window | 1/6 | 5/6 and 6/6 (two runs) |
| alarm latency | 18.4 s (the one) | ≤0.25 s max |
| telemetry value-age staleness (mean) | 37.2 s | 31.6 s (−15%) |
| packets sent | 599 | 599 (link-bound in both) |
| bytes sent | 16,184 | 19,000–19,976 (more, not less) |

Honest reading, measured-vs-sim: the sim claimed packets −40%,
bytes down, staleness 82.9 s → 4.2 s. **None of those three
reproduced as stated in this regime** — with a 10 Hz stream into a
320 B/s link both arms saturate the link, so packet count is
identical and the deadband arm actually moves more bytes (fewer
24 B telemetry packets, more 80 B bulk fragments per slot). What
DID reproduce, strongly, is the protection story: drops cut ~4×,
and the alarm class goes from effectively lost (1/6, 18.4 s) to
essentially immediate (≤0.25 s). The γ+H=C ledger was implemented
and accounted in the deadband arm but never bound (0 refusals at
these parameters) — it was bookkeeping here, not a constraint.
Regime lesson: deadband-link's headline sim numbers belong to a
link that is NOT saturated; under saturation its value is
prioritisation and drop control, not traffic reduction. Run 1's
staleness figure used a delivery-cadence proxy and is superseded
by run 2's value-age metric; both files are kept.

**Crate status:** the queue genuinely runs on-device (Linux side),
which was Casey's bar for "worth a crate". The Rust crate port +
sequencer enqueue is the named next step, not claimed here. The
raw recorded stream is on the board at
`/home/arduino/unoq-lab/recorded_stream.json`.

## Update — BOARD PROGRAMMABLE; queue remade and flashed (2026-12-27 ~16:0x AKST)

The Orin move unblocked everything except serial readback:

- **adb is ONLINE from the Orin** (`577674802 device`, shell as
  `arduino` on the board's Debian). The ProArt `offline` was a
  ProArt-host fault (usbipd/GlideX path), not the board: no power
  problem, no missing first-run. Both earlier theories are dead.
- The board carries its own toolchain (arduino-cli + zephyr core
  0.51.0, openocd). Working recipe, exact: push sketch to the board
  over adb; compile and upload **on the board** with
  `TMPDIR=/home/arduino/tmpbuild` (required — the board's
  arduino-cli defaults to the nonexistent Android path
  /data/local/tmp); upload flashes the STM32U5 via the board's own
  openocd/gpiod path (idcode verified, sketch slot 0x080F0000,
  reset run). Full record: `~/unoq-lab/BRINGUP.md` on the ProArt.
- The ProArt x86_64 core (1.1.0) also finished installing (toolchain
  sha256-verified against the official index and relayed into
  staging), so the ProArt route is ready whenever the board is
  plugged back into it.
- **The queue was remade for the board** (Casey's direction: the
  remake is its own innovation): `deadband-link-unoq` — a header-only
  C++ port of the deadband-link policy (deadband+heartbeat admission,
  priority store-and-forward, windowed packer, γ+H=C ledger) plus a
  Rust mirror, pinned decision-for-decision by a cross-check test.
  Its bench sketch runs the full deadband-link scenario (6 channels,
  1800 s simulated time) on-device. Host run of the identical code:
  naive 520 packets / 1,200 drops / 92.6 s alarm latency vs policy
  325 / 0 / 1.0 s — the sim's verdicts (520→312, 1,201→0,
  85.8→2.2 s) reproduced in direction and magnitude.
- The bench sketch **compiled on the board and was flashed**;
  CPU execution post-reset is evidenced (openocd halt on the hello
  sketch: PC in flash, live stack, thread mode).
- **Still missing: the serial capture.** MCU serial has not been
  read on any channel (host ttyACM0 with DTR, board monitor proxy
  :7500, ttyHS1 busy behind arduino-router). So E1a's on-device
  metrics line — above all the wall-clock for the 1800 s scenario —
  is still owed; what is claimed is verified flash + verified
  execution, not numbers. Next steps recorded in BRINGUP.md
  (router RPC monitor session; vendor App path; brief router stop
  to read ttyHS1 — the last needs the board's sudo password).

## Password expiry resolved + serial retries (2026-12-27 ~15:37–15:45 AKST)

- **The blocker is retired.** The board's `arduino` account was in
  the factory "password must be changed" state, which made sudo
  refuse everything. Routes tried, in order: `adb root` — refused
  (adbd will not restart as root on this build); sudo with the
  current password — authentication accepted, then sudo aborted at
  the forced password-change prompts; **the board's own
  `arduino-passwd` helper, which the board's sudoers file already
  allows passwordlessly (`NOPASSWD: /usr/local/bin/arduino-passwd`)
  — this worked.** The helper reads a password silently from stdin
  and applies it with `chpasswd`. Afterwards `chage -l arduino`
  reads "Password expires: never" with a real last-change date, and
  sudo was verified end-to-end (a sudo command returned uid=0).
- **This board runs a deliberate generic password, on purpose.**
  It is proof-of-concept software on a lab bench, and the password
  is the board-family conventional default: `arduino`. That is a
  documented convenience for PoC work, **not** a deployment
  posture: any real deployment of this board must change it before
  the board is trusted with anything.
- **How to change the password** (complete steps; needs a computer
  with `adb` installed and the board connected by USB):
  1. Open a terminal on the computer and run: `adb shell`
     (you should land in a shell on the board as user `arduino`).
  2. In that shell, run: `sudo arduino-passwd`
     (no password is asked for this command).
  3. Type the new password and press Enter. Nothing appears on
     screen while you type — that is expected; the helper reads
     silently and applies the password immediately.
  4. Verify: run `sudo id`. It will ask for a password — type the
     new one. If it prints `uid=0(root)`, the new password works.
  5. Type `exit` to leave the board's shell.
- **Serial readback: three more attempts, still 0 bytes.** With
  sudo recovered, the router was stopped and the port read
  directly: (1) listen on /dev/ttyHS1 for 20 s — 0 bytes;
  (2) listen across an OpenOCD reset of the MCU (reset verified in
  the OpenOCD log) — 0 bytes; (3) fresh-flash the known heartbeat
  sketch (`HELLO-UNOQ n`, 1 print/second, 115200 baud — flash write
  to 0x080F0000 verified) and listen on both ttyHS1 and the Orin's
  /dev/ttyACM0 for 30 s — 0 bytes on both; a further 20 s listen on
  ttyACM0 with the router running also gave 0 bytes. The router
  service was restarted and verified active after every stop. The
  heartbeat sketch is the firmware currently flashed. Conclusion so
  far: in this Zephyr build the sketch's Serial output does not
  appear on the raw HS1 UART or the raw gadget port — the remaining
  route is a client speaking the arduino-router monitor protocol,
  which owns the stream. On-device metrics are still owed; nothing
  above claims them.

## Board #2 — second Uno Q on the ProArt (attempted 2026-12-27 ~15:53–16:05 AKST)

Casey plugged a **second Arduino Uno Q** into the ProArt at 15:44
AKST, for parallel/distributed experimentation alongside board #1
(serial 577674802, now on the Orin). Bring-up result so far:
**the board has not enumerated on the ProArt's Windows host at all** —
this is a physical-layer stop, not a software one. Checks performed
from WSL + Windows (via the Thor hub, `ssh proart-lan`):

- `usbipd list`: connected devices are only the ASUS input device,
  MediaTek Bluetooth, the ESP32-S3 (BUSID 2-1, 303a:1001, COM14),
  and the webcam. No 2341:0078. The persisted entry
  (ADB Interface / COM7) is board #1's, currently not present.
- `Get-PnpDevice -PresentOnly` filtered on VID_2341 / "Arduino":
  zero matches.
- Full USB/Ports device inventory: no Arduino, no Qualcomm EDL
  (05C6:9008), no unknown/problem device.
- `Get-PnpDevice` (all, incl. not-present) for VID_2341 returns only
  board #1's three ghost entries (serial 577674802, Present=False).
  Board #2 has therefore **never** enumerated on this host — it is
  not an adb-offline case (board #1's ProArt failure mode) and not a
  driver case; nothing has reached the host electrically.
- WSL sees no new ttyACM/ttyUSB (nothing to attach until Windows
  sees the board).

Next steps are physical and take seconds at the desk: reseat the
cable at both ends; try the known-good Uno Q cord (the replacement
cord that enumerated board #1 cleanly); try a different USB port on
the laptop; confirm the board's power LED is lit. Once it enumerates
(2341:0078), the remaining bring-up is fully remote and follows
board #1's proven recipe: kill the GlideX adb server if it grabs
the board, `adb` online check, shell as `arduino`, inventory
(serial recorded distinctly from 577674802), `arduino-passwd`
posture per the fleet PoC ruling, heartbeat flash.
