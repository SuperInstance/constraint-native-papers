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
