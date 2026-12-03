"""Simplified STEP model of the GCT USB4110-GF-A USB-C receptacle (J1).

Neither EasyEDA/LCSC nor the KiCad library ships a 3D model of this part, and
GCT's own download is not fetchable by scripts. This builds an envelope model
from the GCT drawing (USB4110 rev. B4, 2024-05-22) that is accurate where the
enclosure needs it: outer shell 8.94 x 3.26 mm, 7.35 mm long, front face 5.10 mm
in front of the footprint origin, mating opening 8.34 x 2.56 mm, four SMD shell
tabs and two plastic pegs that reach 0.63 mm into the board (they do not come
out of the 1.6 mm board on the meter side).

The model is built directly in the footprint frame (KiCad model frame: x right,
y = -footprint y, z up from the board top), so the footprint uses it with zero
offset and rotation.

Run with build123d available, e.g.
    uv run --python 3.13 --with build123d python scripts/usb_c_model.py <out.step>
"""

from __future__ import annotations

import sys
from pathlib import Path

from build123d import Box, Cylinder, Location, Pos, RectangleRounded, export_step, extrude

# GCT USB4110 drawing, footprint frame (y towards the mating face)
SHELL_W = 8.94          # outer shell width
SHELL_H = 3.16          # outer shell height
STANDOFF = 0.10         # shell bottom above the board (3.26 overall)
INNER_W = 8.34          # mating opening width
INNER_H = 2.56          # mating opening height
FRONT_Y = 5.10          # front (mating) face, = courtyard front of the footprint
LENGTH = 7.35           # shell length -> rear at y = -2.25
OPENING_DEPTH = 6.2     # depth of the plug cavity (approx.)
TAB_Y = (-1.68, 2.25)   # SMD shell tab centres (footprint pads 8-11)
TAB_X = 5.11
PEG_X = 2.89
PEG_Y = -1.18
PEG_D = 0.50
PEG_LEN = 0.63          # below the seating plane
TAIL_Y = -2.25          # signal pad row
TAIL_W = 6.40


def build():
    """Return the receptacle solid in the KiCad model frame."""
    rear_y = FRONT_Y - LENGTH
    centre_z = STANDOFF + SHELL_H / 2
    # shell: rounded rectangle cross-section (XZ), extruded along y
    profile = RectangleRounded(SHELL_W, SHELL_H, SHELL_H / 2 - 0.01)
    shell = extrude(profile, amount=LENGTH)          # along local +z
    # rotate local z to model -y (front face at model y = -FRONT_Y)
    shell = Location((0, -rear_y, centre_z), (90, 0, 0)) * shell
    cavity = extrude(RectangleRounded(INNER_W, INNER_H, INNER_H / 2 - 0.01), amount=OPENING_DEPTH)
    cavity = Location((0, -(FRONT_Y - OPENING_DEPTH), centre_z), (90, 0, 0)) * cavity
    body = shell - cavity
    # tongue inside the opening (0.7 mm thick, 5.6 mm wide)
    body += Pos(0, -(FRONT_Y - OPENING_DEPTH / 2 - 0.3), centre_z) * Box(5.6, OPENING_DEPTH - 0.6, 0.7)
    for ty in TAB_Y:
        for sx in (-1, 1):
            body += Pos(sx * (TAB_X + 0.2), -ty, 0.15) * Box(1.6, 1.2, 0.3)
    for sx in (-1, 1):
        body += Pos(sx * PEG_X, -PEG_Y, STANDOFF / 2 - PEG_LEN / 2) * Cylinder(PEG_D / 2, PEG_LEN + STANDOFF)
    # signal tails behind the shell
    body += Pos(0, -(TAIL_Y - 0.1), 0.05) * Box(TAIL_W, 0.9, 0.1)
    return body


def main() -> int:
    """Write the STEP file given as the only argument."""
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    out = Path(sys.argv[1])
    out.parent.mkdir(parents=True, exist_ok=True)
    export_step(build(), str(out))
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
