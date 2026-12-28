# ESP32-S3 bring-up on the Thor — 2026-12-27

## Layout (Casey, 2026-12-27 14:04 AKST)

- ESP32-S3-WROOM-1 dev board (dual USB-C, from Casey's photo: middle board of five) plugged into the **Thor** by USB.
- The **Thor is ~20 ft from the ProArt**, which has the **Arduino Uno Q** plugged in — a ~20 ft baseline between the two edge nodes.
- The **Orin** is also on the LAN (192.168.0.50). Three-substrate edge geometry: S3-on-Thor ↔ Uno-Q-on-ProArt (~20 ft), Orin on LAN.

## ROM download-mode attempt — NOT ENUMERATED (2026-12-27 ~14:28–14:33 AKST)

- Photo evidence (Casey, 14:26 AKST): the board's two ports are labelled **USB** and **COM**. The good cord in the **USB** port lights the board's LED; the **COM** port lit nothing.
- Casey performed the BOOT+RST download-mode sequence at ~14:28 AKST (cable in the USB-labelled port). A Thor-side loop then polled `lsusb` every ~4 s for 2 minutes (plus earlier VM-side polls): **no Espressif 303a:1001, no /dev/ttyACM\*** — the ROM bootloader did not enumerate either. The USB device set was byte-identical to before.
- Interpretation (inference, labelled): either the sequence did not enter download mode (timing/release order), the board was reset or unplugged before the scan window (the scan connection itself took ~3 min to establish over the saturated pipe), or this clone board's native port/boot strapping differs. Most reliable retry: **hold BOOT, plug the cable in while holding it, release BOOT after ~2 s** — power-on strapping rather than RST timing. esptool chip_id/MAC and any flashing remain blocked on enumeration; no measurements claimed.

## Detection — NOT DETECTED on the Thor (checked twice, 14:05–14:08 AKST)

- `lsusb` and `/sys/bus/usb/devices/*/idVendor`: only the Thor's known devices (Bluetooth 13d3:3586, Realtek USB2/USB3 hubs 0bda:5489/0489, Holtek 04d9:a0be, Toshiba external drive 0480:0901). **No Espressif 303a, no CP210x (10c4), no CH340/CH343 (1a86)** — no ESP32-class device at any USB tier.
- No `/dev/ttyACM*` or `/dev/ttyUSB*` exists.
- Kernel log shows no new USB enumeration event.

Interpretation (inference, labelled): the board is not electrically visible to the Thor. Candidate causes, in order: (1) the cable is charge-only (no data lines) — the classic for this symptom; (2) the cable is in the board's native-USB port while its current firmware does not enable USB, and the board's UART-bridge port is the unconnected one — bridge chips enumerate regardless of firmware, native ports do not; (3) the plug went into a hub/dock not connected to the Thor. Next physical step: a known data cable into the board's UART-labelled USB-C port, then re-run detection.

## Toolchain on the Thor — absent

- Present: python3, pip3 only.
- Absent: esp-idf (`idf.py`), arduino-cli, platformio, esptool. No `~/esp`, no `~/.arduino15`.
- Needed: `pip install esptool` (minutes, gives chip_id/flash over serial once the board enumerates) and, for CSI work, the esp-idf install (large; single-stream download discipline applies) — or arduino-cli + the esp32 core as the lighter path for hello-world, with esp-idf reserved for the CSI firmware.

## Hello-world — not run

Blocked on detection (above), not on toolchain: esptool alone would suffice for a chip_id + MAC read and a serial heartbeat check once the board appears. No measurements claimed.

## WiFi CSI feasibility — path clear in principle, two conditions

- The ESP32-S3 supports WiFi CSI under esp-idf (`esp_wifi_set_csi` / `esp_wifi_set_csi_config`); the S3 is the right silicon for the csi-snap on-device ladder (paper 08, E1→E3).
- The Thor's WiFi (wlP1p1s0) is associated to the home AP on **channel 149 (5 GHz, 80 MHz)**. CSI capture happens on the channel the ESP32 is associated/promiscuous on; the ESP32-S3 is 2.4 GHz-only, so **the Thor's 5 GHz association cannot be the CSI traffic source directly**. Workable sources: (a) the ESP joins the same AP's 2.4 GHz band and captures CSI of its own/others' 2.4 GHz traffic; (b) a second ESP32 (Casey has WROOM-32 boards) as a dedicated 2.4 GHz traffic generator — the cleanest controlled source; (c) the Thor's radio is not usable as a 2.4 GHz source while associated at 5 GHz. Verdict: CSI path is clear via (a) or (b); option (b) is the designed experiment (fixed geometry, known packet rate).

## Status summary

| Step | State |
|---|---|
| Board detected on Thor | **No** — not on USB |
| Chip confirmed (esptool chip_id / MAC) | Not possible until detection |
| Toolchain | Absent — esptool via pip is the first install |
| Hello-world / heartbeat | Not run — blocked on detection |
| CSI path | Clear in principle (esp-idf on S3); traffic source = 2.4 GHz (second board preferred) |

## Re-scan — 2026-12-27 ~14:15 AKST (after Casey adjusted the connection)

- `lsusb`: unchanged device set (Bluetooth 13d3:3586, Realtek hubs 0bda:5489/0489, Holtek 04d9:a0be, Toshiba drive 0480:0901). **Still no Espressif 303a, no CP210x, no CH340-class bridge.**
- No `/dev/ttyACM*` or `/dev/ttyUSB*`.
- Kernel log: no new host-side USB attach event in the minutes before the scan (the only USB activity is the Thor's own tegra-xudc device-mode interface at 14:13).
- Verdict: board still not electrically visible to the Thor after the adjustment. Same candidate causes as the first scan: charge-only cable, cable in the board's native-USB port instead of the UART-bridge port, or an unconnected hub in between. esptool chip_id/MAC remains blocked on enumeration.

## Re-scan — 2026-12-27 ~14:20 AKST (known-good Uno Q cord, power LED lit)

- Casey reconnected the S3 with the known-good cord previously used for the Uno Q; his photo (14:19 AKST) shows the board's **red power LED lit** — the board has power.
- `lsusb` on the Thor: **unchanged** (Bluetooth 13d3:3586, Realtek hubs 0bda:5489/0489, Holtek 04d9:a0be, Toshiba 0480:0901). No Espressif 303a, no CP210x/CH340/CH343 bridge.
- No `/dev/ttyACM*` or `/dev/ttyUSB*`; no new host-side USB attach event in dmesg (only the Thor's own tegra-xudc device-mode activity at 14:13).
- Verdict: **power is reaching the board but no data is enumerating.** With a known data-capable cord, the prime suspect is now the **board's native-USB port**: this board has two USB-C ports — one routes to the USB-UART bridge (enumerates with stock firmware), the other to the S3's native USB pins (invisible to the host until firmware enables USB). Next step: move the cord to the port silkscreened **UART** and re-scan.

## 14:35 attempt — power-on strapping (BOOT held while plugging in)

- Casey held BOOT, plugged the cable in (USB-labelled/native port), released BOOT after ~2 s — the power-on strapping method, no RST timing involved.
- Thor-side scan: a remote polling loop (40 polls × 4 s, `lsusb` grepping for 303a/Espressif) plus serial-port checks — **NOT FOUND**. The Thor's USB device set was again byte-identical (Bluetooth, Realtek hubs, Holtek, Toshiba drive). No 303a:1001, no /dev/ttyACM*.
- Caveat: the scan's SSH connection took ~2–4 minutes to establish over the saturated house pipe, so the first effective polls landed a few minutes after the strapping. ROM download mode persists until reset or unplug, so if the board entered it and stayed plugged in, it should still have been caught — it was not.
- Verdict: this clone board's native port / boot strapping does not behave like a standard S3 devkit, OR the COM port (which lit no LED when tried) is faulty in a way that also implicates the board. Remaining untried routes: (1) a UART-bridge connection via the COM port with a *different* cable end confirmed seated + LED check, (2) esptool over a USB-UART adapter wired to the board's TX/RX/GND header pins (the silkscreen shows GND/TX/RX pins broken out), (3) trying the board on a different host (ProArt/Orin) to separate board-fault from Thor-port-fault.

## ProArt host — 2026-12-27 ~14:44–14:57 AKST (board moved; host is now the ProArt)

Casey moved the board to the ProArt (photo 14:43 AKST: module silkscreen **ESP32-S3-WROOM-1 N16R8**, power LED lit, cable in the board's left USB-C port). Result: **the board enumerates on the ProArt's Windows side — the Thor's USB path was the fault, not the board.**

- **Windows (usbipd list):** BUSID 2-1, **303a:4001 "USB Serial Device (COM13)"**, state Not shared. Espressif VID 303a on the native USB port; PID 4001 = application-firmware USB CDC (not the 1001 ROM bootloader).
- **WSL:** nothing attached (no /dev/ttyACM*/ttyUSB*); `usbipd attach` is blocked because `usbipd bind` requires administrator elevation on the Windows side — an admin bind is the one step that would move COM13 into WSL. Not done.
- **esptool from Windows** (v5.3.1, Python 3.14 user install) against COM13: `--before usb-reset` and default reset both fail sync — "Failed to connect to Espressif device: No serial data received." The running firmware does not implement esptool's auto-reset over USB-Serial-JTAG.
- **1200-baud touch** (Arduino-style bootloader trigger): port opened at 1200 baud, DTR dropped — device did **not** re-enumerate (still 303a:4001). This firmware does not implement that either.
- **Serial read at 115200 baud: the chip is alive and talking.** It streams `50%B / 50%R / 50%G` lines continuously — a demo sketch cycling the onboard RGB LED at 50% (matches the lit LED in Casey's photos). So: genuine ESP32-S3 (silkscreen + Espressif VID + live firmware console), running an RGB-demo firmware over native USB CDC.
- **Chip confirmed?** By silkscreen/VID/live console: yes, ESP32-S3-WROOM-1 N16R8. esptool chip_id / read_mac: **not yet** — both need the ROM bootloader, which needs a physical BOOT-held reset on this host: hold BOOT, tap RST (or BOOT held while plugging in), then esptool against the re-enumerated 303a:1001 port within the same session. Casey action, ~10 seconds at the desk.
