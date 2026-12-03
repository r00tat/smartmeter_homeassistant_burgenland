# Enclosure for the IR reading head

> **Status: designed and checked against the board STEP models, not printed yet.** Print one set
> and check the fit before you print several.

A 3D-printable housing for the keyhole board (`../mechanical.md`). It holds the board on the
meter's optical port with a ring magnet, as IEC 62056-21 describes.

| Exploded | Assembled | External antenna |
| --- | --- | --- |
| ![exploded](images/exploded.png) | ![assembled](images/assembled.png) | ![ext](images/assembled-ext-antenna.png) |

| Section through the optics | Long section | Meter face |
| --- | --- | --- |
| ![section](images/section.png) | ![long](images/section-long.png) | ![face](images/meter-face.png) |

## Parts

| STL | Count | What it is |
| --- | --- | --- |
| `stl/base.stl` | 1 | Meter side: flat face, magnet pocket, optics windows, the floor the board rests on, side wall with four snap cantilevers |
| `stl/spacer.stl` | 1 | 0.6 mm insulating ring between magnet and board, with a key tab towards USB-C |
| `stl/cover.stl` | 1 | User side for the PCB-antenna board (ESP32-C6-MINI-1) |
| `stl/cover-ext-antenna.stl` | 1 (instead of `cover`) | Taller cover for the MINI-1U board, with a Ø 6.6 mm hole for an SMA/RP-SMA bulkhead |

Hardware:

- Ring magnet Ø 26.75/16 × 5 mm, axially magnetised (N42). Which pole faces the meter does not
  matter for holding, because the meter ring is plain steel (IEC suggests north towards the meter).
- No screws.
- External antenna only: a U.FL to RP-SMA (or SMA) bulkhead pigtail with 1.13 mm cable, at most about
  10 cm long, and a 2.4 GHz antenna.

Size: 34.0 × 39.0 mm. The housing is 13.6 mm high, or 20.7 mm with the external-antenna cover. The
width is exactly the IEC 62056-21 guidance for the head (≤ 34 mm wide, ≤ 45 mm long): 32 mm board,
0.2 mm clearance and a 0.8 mm wall on each side.

## Design

- **Stack, from the meter:** meter face → 0.7 mm floor → magnet (5 mm, 0.1 mm play) → 0.6 mm spacer →
  board. The magnet is fully enclosed in plastic. The 0.6 mm spacer is the insulating floor of at
  least 0.4 mm that `mechanical.md` asks for (bottom copper is GND pour).
- **Magnet retention:** the magnet pocket opens towards the board. Magnet, spacer and board are stacked
  into it and the snapped-on cover clamps the stack, so the magnet needs no glue. Pocket Ø 27.05 mm
  (0.15 mm radial play), centre boss Ø 15.8 mm. For a press fit, set `magnet_radial_clearance` to
  about 0.05. If you want to glue it, use a drop of CA or epoxy on the floor.
- **Optics windows:** two through-holes Ø 3.6 mm, 6.5 mm apart, on the optical axis. The holes are
  open, because PETG and ASA do not pass 940 nm reliably. Each window has a counterbore (Ø 4.4 mm) for
  the flange of the 3 mm package. The step of the counterbore is the depth stop: with the flange on the
  step, the lens tip sits 0.35 mm behind the meter face (target 0.2 to 0.5 mm). Between the windows
  there is a solid web at least 2.1 mm wide over the full height, and the boss touches the board. That
  is the opaque light barrier: there is no path from D1 to T1 inside the housing. Seen from the meter,
  the receiver (RX, T1) is left and the transmitter (TX, D1) is right, as IEC 62056-21 shows.
- **Board support:** the board lies flat on the base (the bottom keep-out inside r = 13.9 mm only
  carries the optics, which sit in the bores). Reliefs leave room for the four USB-C shell pads on the
  bottom side, and an air pocket 1.2 mm deep under the antenna end of the tongue keeps the test pads
  free and reduces plastic below the antenna.
- **Joining: snap fit.** Four cantilevers (5 mm wide, about 6 mm long) are cut free in the base wall at
  30°, 150°, 210° and 330°. A barb on each one catches a window in the cover's inner skirt. The skirt
  presses the board rim down (rim contact 0.4 mm). I chose snaps over 2 × M2 screws for two reasons.
  First, screws have no room outside the board, magnet and antenna areas without widening the housing
  beyond 34 mm. Second, the antenna end would have needed a fixing near the antenna, and snaps put no
  metal there at all. The barbs already hold the board in the base before the cover goes on, which
  helps when you solder the optics.
- **Cover:** USB-C opening 12.6 × 7 mm (plug overmold clearance; the wall face sits 0.1 mm behind the
  receptacle front), Ø 2 mm poke holes with guide tubes over RESET and BOOT (use a paperclip), a
  Ø 1.5 mm hole over the status LED, two Ø 2 mm vents next to USB-C, 4.2 mm free above the board, and
  a 0.8 mm plate over the antenna keep-out (1.4 mm elsewhere).
- **External antenna:** `cover-ext-antenna.stl` is 7.1 mm taller, which leaves room for the pigtail loop
  over the module. The tongue end has a 2.5 mm thick wall with a Ø 6.6 mm hole for a 1/4"-36
  bulkhead, centred at x = 16, 6.3 mm above the board top. The hex flange (9.2 mm across corners)
  fits inside, and the flat outer face takes the nut and washer.

## Printing

FDM, 0.4 mm nozzle, 0.2 mm layers. The STLs are already in print orientation:

| Part | Orientation | Notes |
| --- | --- | --- |
| base | meter face on the bed | no supports; the barbs have a 0.5 mm overhang |
| spacer | flat | 3 layers |
| cover / cover-ext-antenna | top plate on the bed | no supports; the skirt windows bridge 4.5 mm, and the SMA hole is a horizontal Ø 6.6 mm hole that prints without support |

- **Material: PETG or ASA, in an opaque colour.** Do **not** use black PLA: some black PLA passes IR
  at 940 nm and would let ambient light reach the receiver around the windows. PETG also takes the
  snap deflection better (strain about 1.4 %).
- **Check the IR opacity with a phone camera:** point a TV remote through a printed sample (for
  example the spacer) at the phone camera and press a button. Most phone cameras show 940 nm as a
  purple-white flash. If the flash shows through the plastic, use another filament or colour.
- **Settings:** 3 perimeters (the 0.8 mm walls come out as 2 solid lines), 30 %
  infill, no supports, no brim needed. Tolerances assume a printer that holds about ±0.1 mm. If parts
  are too tight, raise `pcb_clearance`, `fit_gap` or `magnet_radial_clearance` and regenerate.

## Assembly

1. Push the magnet into the base pocket (either side up).
2. Put the spacer on the magnet, with the key tab in the notch towards the USB-C opening. The tab lines
   up the small recesses with the USB-C shell legs. **Trim the shell legs on the bottom of the board
   flush (≤ 0.3 mm)**, because two of them sit above the magnet.
3. Insert T1 and D1 from the bottom side of the board, but do not solder them yet.
4. Lay the board into the base, USB-C at the opening, with the optics in their bores. The board pushes
   the four snap cantilevers outwards and clicks in below the barbs.
5. With the base face down on the table, the optics drop onto their depth stops. Solder them on the
   top side and cut the leads.
6. External antenna: fit the bulkhead into the cover hole (flange inside, nut outside), plug the
   pigtail into the U.FL socket and lay the cable loop over the module.
7. Press the cover on (USB-C opening over USB-C) until all four barbs click into the skirt windows.
   To open it, lever each cantilever outwards at its slot with a fingernail or a small screwdriver.

## Regenerating

```sh
uv run --python 3.13 hardware/ir-head/enclosure/enclosure.py   # STLs in print orientation
uv run --python 3.13 hardware/ir-head/enclosure/render.py      # PNG previews
uv run --python 3.13 --with pytest --with build123d pytest -q hardware/ir-head/enclosure/tests
uvx ruff check hardware/ir-head/enclosure
```

- Use `--python 3.13`. The build123d kernel (OCP) has no wheels for Python 3.15 yet, and the scripts'
  inline metadata asks for Python < 3.15.
- The fit tests import `../step/ir-head.step` and `../step/ir-head-ext-antenna.step` and skip with a
  message when these git-ignored files are missing. See `../mechanical.md` for how to get them.
- Generated STEP files of the enclosure are git-ignored (`.gitignore`).

All parameters sit in the `Params` dataclass at the top of `enclosure.py`:

| Parameter | Default | Meaning |
| --- | --- | --- |
| `pcb_clearance`, `wall` | 0.2, 0.8 | board edge to wall, side wall (gives the 34.0 mm width) |
| `floor`, `spacer_t` | 0.7, 0.6 | plastic on the meter side of the magnet, and between magnet and board |
| `magnet_od`, `magnet_id`, `magnet_h` | 26.75, 16, 5 | ring magnet (30 × 16 × 5 also fits; the tests build it) |
| `magnet_radial_clearance`, `magnet_bore_clearance`, `magnet_axial_clearance` | 0.15, 0.1, 0.1 | magnet fit |
| `bore_d`, `counterbore_d`, `lens_setback` | 3.6, 4.4, 0.35 | optics windows and lens tip position |
| `optics` | model values | per optic: x offset, body length incl. flange, flange height (sets the depth stops) |
| `lid_space`, `plate`, `antenna_plate` | 4.2, 1.4, 0.8 | cover inside height and plate thicknesses |
| `usb_open_w`, `usb_open_h` | 12.6, 7.0 | plug overmold opening |
| `hook_*`, `barb_*`, `skirt_t`, `fit_gap`, `split_z` | see file | snap fit |
| `sma_hole_d`, `sma_zc`, `sma_block_t`, `ext_lid_space` | 6.6, 7.9, 2.5, 11.3 | external-antenna cover |
| `stl_tolerance`, `stl_angular_tolerance` | 0.02, 0.2 | STL tessellation (each STL is about 30 to 170 KiB) |

## Fit check

`tests/test_fit.py` intersects every part with every solid of the board STEP (both variants), as well
as the magnet. All intersection volumes are 0.000 mm³ (limit 0.001 mm³). Further checks:

- the parts against each other;
- the USB-C receptacle at its footprint position;
- a stand-in for the SMA bulkhead body against the MINI-1U board and the external-antenna cover.

`tests/test_dimensions.py` checks:

- window spacing 6.5 mm and the order RX left / TX right seen from the meter;
- the opaque web between the windows;
- lens setback 0.2 to 0.5 mm;
- floor ≥ 0.6 mm and spacer ≥ 0.4 mm;
- walls and plates ≥ 0.8 mm;
- width ≤ 34 mm, one solid per part;
- the 30 mm magnet variant;
- STL sizes below 2 MB.

## Assumptions and open points

- **Optics depth stops** use the body and flange lengths of the EasyEDA models (D1 5.29 / 1.1 mm,
  T1 4.94 / 0.9 mm). Measure your parts and adjust `optics` if they differ. The D1 model body is
  0.25 mm off its pad centre, so the bores are Ø 3.6 instead of 3.4 mm.
- **USB-C position:** in the KiCad STEP export, the USB-C model sits about 2.5 mm further inboard and
  0.9 mm lower than the footprint's fab outline (front face at board y = 35.6 instead of 38.09). The
  housing follows the footprint (front at 38.09; the wall face is 0.1 mm behind it), and the 12.6 ×
  7 mm opening leaves the plug free in both cases. Check this on the first board.
- **USB-C shell legs** have bottom pads at r ≈ 10.3 and 14.2 mm from the optical centre, inside the
  magnet area and the "optics only" bottom keep-out. The spacer has 0.4 mm deep recesses there, which
  leave 0.2 mm of plastic, so trim the legs flush.
- **Snap fit strength** (PETG, 0.5 mm barb, about 0.4 mm engagement) is calculated, not tested. If the
  cover sits loose, raise `barb_depth` to 0.6. If it is too stiff, lower `hook_root_z` (longer
  cantilevers).
- **SMA bulkhead dimensions** (hex 9.2 mm across corners, ferrule Ø 3.5 mm) are typical values, not
  taken from a specific part.
- The RF effect of the 0.8 mm plate and of the air pocket on the antenna is not measured.

## License

Part of the hardware folder: **CC BY-SA 4.0** (see `../LICENSE`). The scripts were written for this
project, and no files from other enclosure projects were used.
