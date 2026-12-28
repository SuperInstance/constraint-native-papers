# Paper 08 — on-device addendum: Arduino Uno Q bring-up (2026-12-27)

**Status: BRING-UP PARTIAL — NO ON-DEVICE MEASUREMENTS EXIST YET.**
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
