# IR reading head ESP32-C6: specification

Status: **designed, not yet manufactured or tested.** All numbers below are calculations from data
sheets. None of them has been measured on a real board.

## Purpose

This board is an optical reading head for IEC 62056-21 meter ports (Burgenland: Landis+Gyr E450,
push mode, 9600 8N1). It replaces a USB FT230X reading head plus a separate host. The ESP32-C6 forwards
the raw UART bytes over Wi-Fi as TCP on port 6638 (ESPHome `stream_server`). Home Assistant (integration
`smartmeter_at` in this repository) connects to `socket://<ip>:6638` and does all decoding and
decryption.

**One device, one cable.** The board sits directly on the optical port and is held there by the ring
magnet in the housing. USB-C is the only connection; it carries 5 V, firmware flashing and logs.

## Board shape

The outline is a "keyhole":

- **Disc**: Ø 32 mm, centred on the optics. It is flattened at the bottom (chord 15 mm below the
  centre) for the USB-C receptacle.
- **Tongue**: 15.2 mm wide at the top. It carries the antenna end of the module.
- **Size**: 32 × 37 mm overall. The USB-C front overhangs the flat edge by about 1.1 mm.

Why this shape:

- **The disc is set by the magnet.** The ring magnet (Ø 26.75/16 × 5 mm) has to sit around the optics
  inside the housing, so the board cannot be smaller than the magnet. 32 mm leaves room for a housing
  wall and stays within the IEC 62056-21 limit for the head (≤ 34 mm wide, ≤ 45 mm long).
- **The module overlaps the disc.** An ESP32-C6-MINI-1 (13.2 × 16.6 mm) instead of a WROOM-1
  (18 × 25.5 mm) saves about 9 mm of length. The module covers the upper part of the disc on the top
  side, and its pins end 5.4 mm above the optics. Only the antenna area (4.6 mm) and the module margin
  stick out as the tongue.
- **The antenna is as far as possible from everything else.** It sits at the end farthest from the
  magnet (nickel-plated, conductive), from the USB cable, and from the IR LED and phototransistor.
- **USB-C points down.** The cable leaves the device downwards, which is the cable direction the IEC
  drawing shows, and it stays reachable when the device sits on the meter.
- **No mounting holes.** Holes outside the magnet would need a disc Ø ≥ 34 mm. The housing clamps the
  board edge instead (see `mechanical.md`).

Rejected alternatives:

- **A round board only (Ø ≈ 40 mm with the module inside).** It is larger. It also puts the antenna
  over the meter's metal parts and next to the magnet.
- **A rectangular board around the disc.** It wastes area in the corners.

## Sides

| Side | Content |
| --- | --- |
| bottom (meter side) | phototransistor T1 and IR LED D1 (through-hole, centred, 6.5 mm apart); test pads TP1 to TP4 below the tongue; nothing else. The magnet ring covers r = 8 to 13.4 mm around the optics. |
| top | optical circuit (Volkszähler topology), ESP32-C6-MINI-1(U), USB-C, ESD, PTC fuse, LDO, RESET/BOOT, status LED |

Bottom-side copper is a GND pour with tented vias. The housing must put an insulating floor of at least
0.4 mm between the magnet and the board.

## IEC 62056-21:2002 requirements (verified in the standard)

| Item | Requirement | Design |
| --- | --- | --- |
| Optical element spacing | 6.5 ± 0.5 mm, horizontal, symmetrical (fig. 2b, 4) | 6.5 mm, both on the centre line |
| Arrangement | looking into the head: receiver left, transmitter right, cable down (fig. 2a) | top view: T1 right, D1 left, USB-C down = from the meter: T1 left, D1 right |
| Wavelength | 800 to 1000 nm | D1 940 nm, T1 sensitivity peak 900 nm with daylight filter |
| Polarity | light ON = SPACE = binary 0 (4.3.5) | receiver: light → RX low; transmitter: TX low → LED on |
| Transmitter irradiance | ON 500 to 5000 µW/cm² at 10 mm; OFF ≤ 10 µW/cm² | about 2200 µW/cm² (below) |
| Receiver | definitely ON at ≥ 200 µW/cm², OFF at ≤ 20 µW/cm²; must tolerate 16000 lux | threshold about 12 to 23 µW/cm² (below) |
| Magnet | ring, d<sub>i</sub> 13 ± 1 mm, d<sub>a</sub> ≥ 28 mm, axial, north towards the meter | housing; default magnet 26.75/16 × 5 mm (twam size), see "Magnet" |

## Optical circuit: Volkszähler attribution and changes

The receiver and transmitter follow **"IR-Schreib-Lesekopf, TTL-Interface"** from the Volkszähler
wiki:

- Page: <https://wiki.volkszaehler.org/hardware/controllers/ir-schreib-lesekopf-ttl-ausgang>
- Authors: Volkszähler wiki contributors. The page was last edited by user "jau" on 2020-03-27.
- License: CC BY-SA 4.0.
- Schematic: `ir_schreib_lesekopf_ttl_neu_v1_stromlaufplan.png`.

The reference designators are the ones from Volkszähler (T1, T2, T3, D1, R1 to R4, C1 to C3, IC1, IC2).
This derived design is licensed CC BY-SA 4.0 as well (`LICENSE`).

How closely the design matches: the topology and all component values of the optical part are
identical. `tests/test_netlist.py::test_volkszaehler_topology` checks every Volkszähler net against
`scripts/netlist.py`.

| Item | Volkszähler | This design | Reason |
| --- | --- | --- | --- |
| T1 | SFH 309 FA-4 | SFH 309 FA-4 (C2900255) | same |
| R1, R3, R4 | 13 kΩ | 13 kΩ | same |
| T3 / T2 | BC817-40 / BC807-40 | same | same |
| IC1, IC2 | 74LVC1G17 | SN74LVC1G17DBVR (C19829662) | same function |
| D1 | SFH 487-2 | IR204C-A (C2936547), 940 nm, 3 mm | SFH 487-2 is not available at JLC |
| R2 | 180 Ω | 180 Ω | same |
| C1 to C3 | 1 µF | 1 µF | same |
| D2 | BAT46W in series with the supply | **removed** | it protected the cable against reverse polarity; there is no cable any more. The circuit now runs from +3V3 directly, so IC2 drives RX with 3.3 V instead of about 2.85 V |
| R5 | none | **added**: 100 kΩ from TX to +3V3 | keeps the LED dark while the ESP pin floats during reset and boot |
| X1 to X4 (cable pads) | +Ub, TXD, RXD, GND | nets +3V3, IR_TX, IR_RX, GND | on-board connection to the ESP |

## Electrical calculations

All values are typical at 25 °C.

**Notation:**

- V<sub>CC</sub> = 3.3 V
- V<sub>BE</sub>: base-emitter voltage, about 0.6 to 0.7 V
- I<sub>ph</sub>: photocurrent of T1

### Receiver

How it works: light makes T1 conduct. Its emitter current flows through R1 13 kΩ and into the base of
T3. T3 starts to turn on when the voltage across R1 reaches V<sub>BE</sub>.

**Switching threshold**

- I<sub>ph,min</sub> ≈ 0.6 V / 13 kΩ ≈ **46 µA**.
- T1 sensitivity: SFH 309 FA-4 delivers I<sub>CA</sub> = 1.0 to 2.0 mA at 0.5 mW/cm². That is 2 to
  4 µA per µW/cm². *This value is from memory of the OSRAM datasheet and still needs checking against
  the current datasheet.*
- So the threshold is about **12 to 23 µW/cm²**.
- At the IEC minimum ON level (200 µW/cm²) that is 9 to 17 times the threshold current. At the minimum
  meter output (500 µW/cm²) it is 20 to 40 times.
- The upper end of the threshold is close to the IEC OFF limit for the receiver (20 µW/cm²). If ambient
  IR causes false bits, lower R1 (for example to 6.8 kΩ, which halves the sensitivity). R1 is the
  sensitivity knob.

**Speed**

- At 9600 baud one bit lasts 104 µs.
- The collector node of T3 has R4 13 kΩ against roughly 7 pF (C<sub>ob</sub> of T3 plus the input of
  IC2). That gives τ ≈ 91 ns and a rise time of about 0.2 µs, which is negligible.
- T1 itself is the slow element. T3 clamps its emitter at about 0.6 V, so T1 barely changes voltage.
  Volkszähler reports that the circuit works up to 19200 baud (52 µs per bit).
- The 74LVC1G17 Schmitt trigger squares the edges.

**RX levels**

- IC2 runs from 3.3 V: V<sub>OH</sub> ≈ 3.3 V, V<sub>OL</sub> ≈ 0 V.
- ESP32-C6 input thresholds: V<sub>IH</sub> = 0.75 × V<sub>CC</sub> = 2.48 V and
  V<sub>IL</sub> = 0.25 × V<sub>CC</sub> = 0.83 V.
- So both levels have a full margin. With D2 in the original circuit, the high level was only 0.37 V
  above V<sub>IH</sub>.

**Polarity**

- Light (SPACE, 0) turns T3 on, so the IC2 input goes low and RX goes low.
- Dark (idle, MARK, 1) gives RX high.
- So the UART line is **not inverted** (ESPHome `inverted: false`).

**Receiver current**

- Dark: T3 off. Only leakage and the IC2 supply current flow, a few µA.
- Lit: R4 draws 3.3 V / 13 kΩ ≈ 0.25 mA, plus I<sub>ph</sub>.

### Transmitter

How it works: TX low → IC1 output low → current flows through R3 13 kΩ out of the base of T2 (PNP,
emitter at +3V3) → T2 saturates → D1 lights, with R2 180 Ω limiting the current.

**T2 drive**

- I<sub>B</sub> ≈ (3.3 − 0.7) V / 13 kΩ ≈ **200 µA**.
- With h<sub>FE</sub> ≥ 250 (BC807-40), T2 can carry up to 50 mA, so it saturates easily at 11 mA.

**LED current**

- I<sub>F</sub> ≈ (3.3 − V<sub>CE,sat</sub> 0.1 − V<sub>F</sub> 1.2) / 180 Ω ≈ **11 mA**.
- With D2, as in the original circuit, it would be about 8.9 mA.

**Irradiance at 10 mm**

- IR204C-A: 4 mW/sr at 20 mA. Assuming the output scales linearly, that is about 2.2 mW/sr at 11 mA.
- Treated as a point source on the axis, the irradiance at d = 1 cm is E = I<sub>e</sub> / d²
  ≈ 2.2 mW/cm² = **2200 µW/cm²**.
- That is inside the IEC window of 500 to 5000 µW/cm², about 4 times above the minimum and 2.3 times
  below the maximum.
- An LED with a narrow beam would exceed the maximum. For example, SFH 4350 with 200 mW/sr at 100 mA
  would reach about 20 mW/cm² at 11 mA. That is why it was rejected.

**Power**

| Part | Power | Comment |
| --- | --- | --- |
| LED | 11 mA × 1.2 V ≈ 13 mW | only during 0 bits |
| R2 | 11² mA² × 180 Ω ≈ 22 mW | 0603, 100 mW rated |
| R5 | 3.3 V / 100 kΩ = 33 µA | only while the ESP drives TX low |

**Idle**

- With TX high, or floating and held by R5, IC1's output is high, T2 is off and the LED is dark.

### ESP32-C6 and power supply

**Load**

- With Wi-Fi on and `power_save_mode: none`, the module draws about 80 mA on average. Wi-Fi TX peaks
  reach about 350 mA (MINI-1 datasheet: up to 354 mA at 21 dBm).
- The optical part adds 0.25 mA, plus 11 mA during TX.

**LDO: AP2112K-3.3TRG1(MS) from MSKSEMI (C22365427), 600 mA**

- It replaces the Diodes Incorporated original (C51118), which had 1 piece left at JLC on 22.12.2026.
  The datasheet gives the same SOT-23-5 pinout (1 VIN, 2 GND, 3 EN, 4 NC, 5 VOUT) and an input range
  up to 6 V.
- Dropout is 320 mV at 600 mA, so the minimum input is about 3.62 V, well below USB's 4.75 V.
- Average dissipation: (5.0 − 3.3) V × 0.08 A ≈ **0.14 W**. With R<sub>θJA</sub> of about 250 K/W for
  SOT-23-5 on the copper pour, that gives about +35 K.
- TX peaks raise this to 0.6 W, but only for milliseconds.
- In a 40 °C meter cabinet the junction stays around 75 °C, below the 125 °C limit. The part has thermal
  shutdown.
- The SOT-223 AMS1117 used before would run cooler, but it is 3 times larger.
- C7 is 10 µF at the input and C8 22 µF at the output. Next to the module, C4 10 µF and C5 100 nF
  decouple pin 3.

**USB**

- R10 and R11 (5.1 kΩ on CC1/CC2) identify the board as a sink, so it gets 5 V from any USB-C source.
- USBLC6-2SC6 protects the D+/D- lines and VBUS against ESD.
- F1 (500 mA hold, PTC) limits the current from the host.
- J1 is a GCT USB4110-GF-A: USB 2.0, 16 pins, and its shell is soldered with four SMD tabs on the
  top side. Receptacles with through-hole shell legs (such as the TYPE-C-31-M-12 used before) put
  solder joints on the bottom inside the magnet ring. The USB4110 only has two plastic locating pegs
  (NPTH 0.65 mm, r ≈ 10.2 mm from the optical centre). They end 0.63 mm into the 1.6 mm board, so
  nothing comes out on the meter side. The footprint keeps GCT's land pattern, except that the four
  wide VBUS/GND pads are 0.10 mm shorter at the peg end. That gives 0.27 mm between pad and peg hole,
  above the 0.25 mm rule.
- No 3D model of the USB4110 can be fetched (none at EasyEDA/LCSC or in the KiCad library, and GCT's
  download blocks scripts). `scripts/usb_c_model.py` builds a simplified model from the GCT drawing
  (shell, opening, tabs, pegs) in the footprint frame, so its front face sits exactly at the
  courtyard front (y + 5.10 mm).
- Native USB Serial/JTAG of the ESP32-C6 (GPIO12/13) handles flashing and logs, so no USB-UART chip is
  needed.

**Reset and boot**

- EN: R6 10 kΩ and C6 1 µF give τ = 10 ms.
- GPIO9 (BOOT): R7 10 kΩ pull-up; SW2 pulls it to GND for download mode.
- GPIO8: R8 10 kΩ pull-up, needed for download mode.
- RESET (SW1) pulls EN to GND.

**Pin choice**

| Function | GPIO | Module pin | Reason |
| --- | --- | --- | --- |
| IR RX | GPIO19 | 25 | right-hand pin row, next to the receiver |
| IR TX | GPIO1 | 13 | bottom pin row, next to the transmitter |
| Status LED | GPIO21 | 27 | right-hand pin row, next to LED1 |
| USB | GPIO12/13 | 17/18 | fixed |

UART0 (GPIO16/17) is avoided because the ROM boot log on TXD0 would flash the IR LED at the meter on
every reset. The strapping pins (GPIO8/9/15) are not used for IR.

**Thermal aspect:** the module and the LDO warm the board by a few kelvin near the optics. The dark
current of the phototransistor stays at nA levels and is irrelevant at a 46 µA threshold. The IR LED and
phototransistor are kept away from the RF section: the antenna is at the opposite end of the board.

## Antenna variants

Both modules use the same land pattern (MINI-1/MINI-1U datasheet v1.5, figures 11-1 and 11-2):

- 48 perimeter pads, 4 corner pads and 3 × 3 centre ground pads.
- The pad field is aligned to the bottom (pin) edge.
- The MINI-1U is 12.5 mm long instead of 16.6 mm. It ends 4.1 mm lower and has no PCB antenna.

One board serves both variants; only U1 in the BOM changes:

| Variant | U1 | LCSC | JLC stock 01.01.2027 | JLC PCBA type | BOM |
| --- | --- | --- | --- | --- | --- |
| PCB antenna (default) | ESP32-C6-MINI-1-H4 | C6553337 | **1** | Economic and Standard (X-ray) | `manufacturing/ir-head-v1.0-bom-jlc.csv` |
| External antenna (W.FL) | ESP32-C6-MINI-1U-H4 | C20627095 | 1797 | Economic and Standard (X-ray) | `manufacturing/ir-head-v1.0-bom-jlc-ext-antenna.csv` |

Footprint details:

- **Footprint used:** the EasyEDA MINI-1 footprint. `fetch_footprints.py` moves its centre ground pads
  to the datasheet grid of 1.975 mm (EasyEDA uses 1.80 mm).
- **Test:** `tests/test_parts.py::test_mini_1u_land_pattern_matches_mini_1` checks that every pad of
  the EasyEDA MINI-1U footprint lies on a pad of this footprint.
- **Pin compatibility:** both modules have identical pin tables (one datasheet for both).
- **Antenna keepout:** no copper on either layer from the top edge to y = 5.1 mm across the whole
  tongue. For the MINI-1U this area is simply empty board.
- **W.FL of the MINI-1U:** 1.70 mm from the left and 1.55 mm from the top module edge (datasheet
  figure 10-2). That is board coordinate (11.10, 5.65) mm, or 4.9 mm left of and 16.35 mm above the
  optical centre (top view).
- **Flash:** the H4 variants have 4 MB in-package flash and are rated −40 to +105 °C. The ESPHome
  firmware uses 52.5 % of one 1.75 MB OTA slot.

Why MINI rather than WROOM:

- Size. A WROOM-1 board would be about 46 mm long.
- The WROOM-1U (C18212191) has 0 stock at JLC, while the MINI-1U is in stock and Economic.
- JLC listed the MINI-1 with PCB antenna as "Standard only" in December 2026. On 01.01.2027 it was
  listed as "Economic and Standard", like the MINI-1U.

## Magnet

Default: a ring magnet 26.75 × 16 × 5 mm, axially magnetised, N42 class. These are the dimensions from
the twam/IEC-62056-21-Optical-Probe project; facts only, no files were copied (that project is
CC BY-NC-SA).

It meets IEC d<sub>a</sub> ≥ 28 mm only approximately: 26.75 mm is 1.25 mm smaller. It is the common
size of commercial and DIY heads and holds well on L+G E450 ports. A 30 × 16 × 5 mm ring also fits the
disc if you want strict IEC compliance (housing change only).

Board-side keepout: on the bottom, nothing but the optics within r = 13.9 mm. That includes solder
joints of through-hole parts. `tests/test_parts.py` checks that every hole inside that radius belongs
to T1, D1, a via or an NPTH peg of J1. On the top, no restriction.

## Parts (JLCPCB, checked 02.12.2026 with `scripts/jlc_stock.py check` and `pcba`; J1 on 03.12.2026, U3 on 22.12.2026)

| Ref | Part | LCSC | Mount |
| --- | --- | --- | --- |
| U1 | ESP32-C6-MINI-1-H4 / MINI-1U-H4 | C6553337 / C20627095 | SMD |
| U2 | USBLC6-2SC6 | C2687116 | SMD |
| U3 | AP2112K-3.3TRG1(MS), MSKSEMI | C22365427 | SMD |
| J1 | USB-C GCT USB4110-GF-A (all-SMD shell) | C5143397 (3069 in stock) | SMD |
| F1 | PTC 500 mA (nSMD050) | C69688 | SMD |
| SW1, SW2 | TS-1088-AR02016 4 × 3 mm | C720477 | SMD |
| LED1 | KT-0805Y yellow | C2296 | SMD |
| IC1, IC2 | SN74LVC1G17DBVR | C19829662 | SMD |
| T2 | BC807-40 | C82369 | SMD |
| T3 | BC817-40 | C52801 | SMD |
| R1, R3, R4 | 13 kΩ 0603 | C22797 | SMD |
| R2 | 180 Ω 0603 | C22828 | SMD |
| R5 | 100 kΩ 0603 | C25803 | SMD |
| R6, R7, R8 | 10 kΩ 0603 | C25804 | SMD |
| R9 | 1 kΩ 0603 | C21190 | SMD |
| R10, R11 | 5.1 kΩ 0603 | C23186 | SMD |
| C1, C2, C3, C6 | 1 µF 0603 | C15849 | SMD |
| C4, C7 | 10 µF 0805 | C15850 | SMD |
| C5 | 100 nF 0603 | C14663 | SMD |
| C8 | 22 µF 0805 | C45783 | SMD |
| T1 | SFH 309 FA-4 | C2900255 (127 in stock) | hand-soldered, bottom |
| D1 | IR204C-A | C2936547 | hand-soldered, bottom |
| TP1 to TP4 | test pads RX, TX, 3V3, GND | — | bottom |

T1 notes: OSRAM lists the SFH 309 FA as discontinued, and JLC has 127 left. A replacement must be a
3 mm NPN phototransistor with a daylight filter (850 to 950 nm), for example from the Everlight
PT204-6B family; check its sensitivity, because R1 may need changing.

## Checks (scripts/export.py, KiCad 10)

| Check | Result |
| --- | --- |
| DRC | 0 errors, 0 unconnected items, 0 schematic parity issues, 10 warnings |
| ERC | 0 violations |

The 10 warnings break down as follows:

- 7 × silkscreen clipped at the board edge: the U1 and J1 silk runs up to the edge by design.
- 2 × T1 bottom silkscreen over its own pads.
- 1 × J1 differs from the library copy: `build_pcb.py` turns its two locating peg holes into NPTH.
