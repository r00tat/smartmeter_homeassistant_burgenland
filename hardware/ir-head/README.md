# IR reading head ESP32-C6 (Wi-Fi, IEC 62056-21)

> **Status: designed, not yet manufactured or tested.** DRC and ERC are clean and the ESPHome
> configuration compiles, but no board has been built yet. Treat the first batch as a prototype.

This is one compact board that sits directly on the optical port of the smart meter, held there by
the ring magnet of its housing.

- **Bottom side (meter):** phototransistor and IR LED, wired like the Volkszähler TTL reading head.
- **Top side:** ESP32-C6-MINI-1, USB-C, LDO, RESET/BOOT and a status LED.
- **USB-C** is the only cable: 5 V, flashing and logs.
- **Firmware:** the ESP runs ESPHome and forwards the raw meter UART (9600 8N1) as TCP on port 6638.
  The `smartmeter_at` integration in this repository connects to it with `socket://<ip>:6638`.

| Top | Bottom (meter side) | 3D |
| --- | --- | --- |
| ![top](images/top.png) | ![bottom](images/bottom.png) | ![3d](images/3d.png) |

External-antenna variant: ![3d ext](images/3d-ext-antenna.png)

Details and calculations are in [spec.md](spec.md). Data for the enclosure is in
[mechanical.md](mechanical.md) and [mechanical.json](mechanical.json).

The 3D-printable housing (base with ring magnet, cover, external-antenna cover) is in
[enclosure/](enclosure/README.md).

## Folder layout

```text
hardware/ir-head/
  README.md, spec.md, mechanical.md, mechanical.json, LICENSE (CC BY-SA 4.0)
  esphome/ir-head.yaml        ESPHome configuration (GPL-3.0 like the repository)
  scripts/                    generator scripts (source of truth: parts.py, netlist.py)
  tests/                      pytest: parts, netlist (incl. Volkszaehler topology), manufacturing files
  kicad/                      ir-head.kicad_pro/.kicad_pcb/.kicad_sch + lib/ (generated)
  manufacturing/              Gerber zip, JLC BOM (2 variants), JLC CPL, generic BOM, order prompt, drc.json, erc.json
  images/                     renders, schematic PDF
  step/                       ir-head.step, ir-head-ext-antenna.step (generated, not committed)
  enclosure/                  3D-printable housing: enclosure.py (build123d), stl/, images/, tests/
```

## Antenna variants

The MINI-1 and MINI-1U share the same land pattern, so one board takes either. Only the BOM differs:

| Variant | Module | BOM file | Notes |
| --- | --- | --- | --- |
| PCB antenna (default) | ESP32-C6-MINI-1-H4 (C6553337) | `manufacturing/ir-head-v1.0-bom-jlc.csv` | Economic or Standard PCBA (X-ray); only 1 in stock at JLC on 01.01.2027, otherwise pre-order |
| External antenna | ESP32-C6-MINI-1U-H4 (C20627095) | `manufacturing/ir-head-v1.0-bom-jlc-ext-antenna.csv` | Economic or Standard PCBA (X-ray); 1797 in stock on 01.01.2027; W.FL at board (11.10, 5.65) mm → pigtail to an SMA bulkhead in the housing |

Use the W.FL variant when the meter sits in a metal cabinet. The antenna end of the board (the tongue)
always points away from the magnet and the USB cable.

### Parts for the external antenna

The socket on the MINI-1U is **W.FL, not U.FL**. U.FL (MHF I) pigtails are larger and do not fit. The
[module datasheet](https://documentation.espressif.com/esp32-c6-mini-1_mini-1u_datasheet_en.pdf)
(section 10.2) lists Hirose W.FL, I-PEX MHF III and Amphenol AMMC as compatible.

Example parts (checked on 01.01.2027, not yet tested with this board):

| Part | Example | Data | Price |
| --- | --- | --- | --- |
| Pigtail | [Adafruit 5444, RP-SMA to W.FL/MHF3](https://www.berrybase.de/rp-sma-auf-w.fl-mhf3-adapter) (BerryBase ADA5444) | panel mount, cable just over 20 cm | 3.90 € |
| Antenna | [Waveshare RP-SMA antenna, white](https://www.berrybase.de/waveshare-rp-sma-antenne-2-4-2-5ghz-2db-omnidirektional-rp-sma-male-3600-10-8cm-weiss) (BerryBase WS-6387) | 2.4 to 2.5 GHz, 2 dB, omnidirectional, 10.8 cm, RP-SMA male (internal thread, centre socket) | 1.90 € |

- **Cable length:** the pigtail is about twice the 10 cm recommended for the
  [housing](enclosure/README.md). Check that the loop fits under the cover, or use a shorter one.
- **RP-SMA and SMA do not mate electrically.** Buy the pigtail and the antenna in the same system.

## Ordering at JLCPCB

The file list and a ready-made prompt for ordering with Claude in Chrome (German) are in
[manufacturing/jlcpcb-order-prompt.md](manufacturing/jlcpcb-order-prompt.md).

1. **PCB:** upload `manufacturing/ir-head-v1.0-gerber.zip`. Use 2 layers, 1.6 mm, any colour, HASL
   or ENIG. The outline is not rectangular; JLC accepts it as is.
2. **PCB Assembly:** top side only. Economic is possible for both modules.
3. **BOM and placement:**
   - Upload the BOM of your variant and `manufacturing/ir-head-v1.0-cpl-jlc.csv`.
   - Check the part rotations in the JLC placement preview, especially U1, U2, U3, IC1, IC2, T2, T3
     and J1. The CPL rotations come from KiCad; U3 has a
     -90° correction, because JLC draws C22365427 turned by 90° (`jlc_rot` in `parts.py`).
4. **Not assembled by JLC:**
   - The optics T1 (SFH 309 FA-4, C2900255) and D1 (IR204C-A, C2936547): order them as loose parts.
   - The ring magnet, Ø 26.75/16 × 5 mm, axially magnetised.

Part stock and PCBA type were checked on 01.01.2027 with `python3 scripts/jlc_stock.py check` and
`python3 scripts/jlc_stock.py pcba`. Run both again before ordering.

## Bring-up

1. **Visual check, then USB-C at 5 V with a current-limited supply if available.** Expect 3.3 V
   on TP3, and about 20 to 80 mA once the ESP boots.
2. **Flash:** use `esphome run esphome/ir-head.yaml` over USB. If the chip does not enumerate, hold
   BOOT, tap RESET, release BOOT, then flash again. After that, updates go over OTA.
3. **Fit the optics:**
   - Insert T1 (receiver, marked RX on the bottom) and D1 (transmitter, TX) from the bottom side.
   - T1: the collector (pad 2) is the side with the package marking. D1: anode (pad 2), the longer lead.
   - Set their depth in the housing (see mechanical.md), then solder them on the top.
4. **Without a meter:** the logs (USB) should show Wi-Fi and API connected.
   - A TV remote pointed at T1 must produce bytes on the TCP stream: `nc <ip> 6638 | xxd`.
   - Pulling GPIO1 low (or TP2 to GND) must light D1. A phone camera shows the 940 nm light.
5. **On the meter:** the E450 pushes a telegram every few seconds. `nc <ip> 6638 | xxd` shows binary
   (encrypted M-Bus/DLMS) frames in that rhythm. Then add the TCP port in the integration.
6. **No data or garbage:**
   - Check that the head is centred on the port.
   - Try `inverted: true` on `rx_pin` (see the comment in the YAML).
   - With strong ambient light, lower R1 (see spec.md, "Receiver").

## ESPHome

`esphome/ir-head.yaml` settings:

- ESP32-C6, ESP-IDF, 4 MB flash.
- Wi-Fi with `power_save_mode: none`, encrypted API and OTA; all secrets via `!secret`.
- UART 9600 baud on RX GPIO19 / TX GPIO1, `rx_buffer_size: 1024`.
- Status LED on GPIO21; logger on USB Serial/JTAG.
- `stream_server` on port 6638, a "client connected" binary sensor and a Wi-Fi signal sensor.

**stream_server:** the upstream component
[oxan/esphome-stream-server](https://github.com/oxan/esphome-stream-server) has been unmaintained since
2026-03 and has failed to compile since ESPHome 2026.7 when `logger:` is enabled. The configuration
therefore uses the fork `github://r00tat/esphome-stream-server` as a fallback, which carries the fix
from <https://github.com/oxan/esphome-stream-server/pull/82>. Switch back once upstream merges it.

Compile check (ESPHome 2026.11.0, Device Builder Python, dummy secrets):

- Exit code 0.
- RAM 31.4 % (141934 of 452112 bytes).
- Flash 52.5 % (962490 of 1835008 bytes, one OTA slot).
- One warning: ESPHome recommends OTA `encryption` instead of a password.

## Regenerating the design

Requirements:

- KiCad 10. The scripts that need pcbnew run with KiCad's bundled Python, `KPY`.
- Java plus Freerouting 2.5.
- `uv` (for easyeda2kicad and pytest).

```sh
cd hardware/ir-head
KPY=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3
python3 scripts/fetch_footprints.py             # EasyEDA footprints/symbols/models, Espressif STEPs, USB-C model (uv)
$KPY scripts/build_pcb.py                        # board from parts.py/netlist.py, DSN for Freerouting
$KPY scripts/route.py ~/.cache/freerouting/freerouting-2.5.0.jar
python3 scripts/make_schematic.py                # label-based schematic
python3 scripts/export.py                        # DRC/ERC, Gerber, BOM/CPL, renders, STEP
python3 scripts/mechanical.py                    # mechanical.json
uv run --with pytest pytest -q tests
```

Notes:

- 3D data is not committed (`.gitignore`): the part models (`kicad/lib/ir_head.3dshapes/`) come
  from EasyEDA/LCSC and Espressif, the USB-C model from `scripts/usb_c_model.py` (simplified, after
  the GCT drawing), the board STEPs (`step/`) from `export.py`. For a fresh
  checkout `python3 scripts/fetch_footprints.py --models-only` fetches just the models for the
  committed footprints, `python3 scripts/export.py --step-only` builds just the STEPs.
  `.github/workflows/hardware-3d.yml` does both in KiCad's Docker image and every release
  attaches the result as `ir-head-3d.zip`.
- `route.py` retries Freerouting until no connection is unrouted and the ground pour is in one piece.

## License and attribution

The hardware files and documentation in this folder are licensed **CC BY-SA 4.0** (see `LICENSE`).
The ESPHome configuration `esphome/ir-head.yaml` stays under the repository license (GPL-3.0).

The optical circuit is adapted from **"IR-Schreib-Lesekopf, TTL-Interface"** in the Volkszähler wiki:

- Page: <https://wiki.volkszaehler.org/hardware/controllers/ir-schreib-lesekopf-ttl-ausgang>
- Authors: Volkszähler wiki contributors; the page was last edited by user "jau" on 2020-03-27.
- License: CC BY-SA 4.0.

What I changed:

- The topology and values are kept, including the refs T1 to T3, D1, R1 to R4, C1 to C3, IC1 and IC2.
- D1 is an IR204C-A instead of the SFH 487-2.
- The supply diode D2 is removed, because there is no cable any more.
- R5 (100 kΩ TX pull-up) is added.
- Everything is placed on one board together with the ESP32-C6.

See spec.md for the full comparison.

The magnet size (Ø 26.75/16 × 5 mm) is taken as a dimension from
[twam/IEC-62056-21-Optical-Probe](https://github.com/twam/IEC-62056-21-Optical-Probe). No files of that
project were used.
