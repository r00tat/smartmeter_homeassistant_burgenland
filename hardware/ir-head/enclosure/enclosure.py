# /// script
# requires-python = ">=3.11,<3.15"
# dependencies = ["build123d>=0.10"]
# ///
"""Parametric 3D-printable enclosure for the IR reading head (build123d).

Run ``uv run --python 3.13 hardware/ir-head/enclosure/enclosure.py`` to write the STL files to
``enclosure/stl/``. All geometry uses the coordinate frame of the board STEP export
(``hardware/ir-head/step/*.step``): x as board x, y = -(board y), board bottom at z = 0 and board
top at z = 1.6. The meter-facing surface of the housing is at negative z.

Parts:

- ``base``: meter side. Flat face, ring-magnet pocket, optics bores with flange depth stops, the
  floor the board rests on, side wall with four snap-fit cantilevers.
- ``spacer``: 0.6 mm insulating ring that sits on the magnet, between magnet and board.
- ``cover``: user side. Clamps the board rim with an inner skirt, snaps onto the base, USB-C
  opening, RESET/BOOT poke holes, status LED hole, two vents, thin plate over the antenna.
- ``cover-ext-antenna``: taller cover with an SMA/RP-SMA bulkhead hole in the tongue end.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
import math
from pathlib import Path

from build123d import (
    Axis,
    Box,
    Circle,
    Cylinder,
    Face,
    Kind,
    Location,
    Polygon,
    Pos,
    Rectangle,
    RectangleRounded,
    Rot,
    Vector,
    Wire,
    export_stl,
    extrude,
    offset,
    revolve,
)

HERE = Path(__file__).resolve().parent
STL_DIR = HERE / "stl"


@dataclass(frozen=True)
class Params:
    """All dimensions in mm. Board data comes from ../mechanical.json (copied, not read)."""

    # --- board (mechanical.json) ---
    board_t: float = 1.6
    optic_center: tuple[float, float] = (16.0, -22.0)  # STEP frame
    disc_d: float = 32.0
    flat_y: float = -37.0  # flat bottom edge (board y = 37)
    tongue_w: float = 15.2  # x 8.4 .. 23.6
    tongue_corner_r: float = 1.0
    optic_pitch: float = 6.5
    # optics as (name, x offset from centre, body length below board incl. flange, flange height).
    # Body lengths/flanges measured from the EasyEDA models in the board STEP (approx).
    optics: tuple[tuple[str, float, float, float], ...] = (
        ("D1_tx", -3.25, 5.285, 1.1),  # IR204C-A, flange about 4.0 x 3.5
        ("T1_rx", 3.25, 4.935, 0.9),  # SFH 309 FA-4, flange about 3.8 x 3.4
    )
    # bottom-side pads of the four USB-C shell legs (THT), STEP frame centres. The rear pair lies
    # inside the magnet ring area, so the spacer has blind recesses there.
    usb_pads: tuple[tuple[float, float], ...] = (
        (11.67, -35.47), (20.33, -35.47), (11.67, -31.29), (20.33, -31.29))
    usb_pad_size: tuple[float, float] = (1.2, 2.0)
    # USB-C receptacle from the footprint fab outline (front face at board y 38.09)
    usb_x: tuple[float, float] = (11.53, 20.47)
    usb_y: tuple[float, float] = (-38.09, -30.74)
    usb_top_z: float = 1.6 + 3.26
    # RESET / BOOT / LED (STEP frame) and the switch plunger top
    reset_xy: tuple[float, float] = (4.4, -18.2)
    boot_xy: tuple[float, float] = (28.0, -19.8)
    led_xy: tuple[float, float] = (25.6, -12.4)
    button_top_z: float = 3.55
    # antenna keep-out (board rect x 7.9..24.1, y -0.5..5.1) in STEP frame
    antenna_rect: tuple[float, float, float, float] = (7.9, -5.1, 24.1, 0.5)
    module_top_z_ext: float = 3.95  # MINI-1U shield top

    # --- print tolerances ---
    pcb_clearance: float = 0.2  # board edge to wall, radial
    fit_gap: float = 0.1  # cover skirt to base wall

    # --- walls ---
    wall: float = 0.8  # side wall; 32 + 2 * (0.2 + 0.8) = 34.0 mm (IEC 62056-21 guidance)
    floor: float = 0.7  # plastic between magnet and meter
    spacer_t: float = 0.6  # plastic between magnet and board (>= 0.4 required)
    plate: float = 1.4  # cover top plate
    antenna_plate: float = 0.8  # cover plate over the antenna keep-out
    lid_space: float = 4.2  # free height above the board top inside the cover

    # --- magnet (ring, axial) ---
    magnet_od: float = 26.75
    magnet_id: float = 16.0
    magnet_h: float = 5.0
    magnet_radial_clearance: float = 0.15  # pocket OD = magnet OD + 2 * this (glue fit)
    magnet_bore_clearance: float = 0.1  # boss = magnet ID - 2 * this
    magnet_axial_clearance: float = 0.1

    # --- optics bores ---
    bore_d: float = 3.6  # 3 mm body; the D1 model body sits 0.25 mm off the pad centre
    counterbore_d: float = 4.4  # 4.0 mm flange
    lens_setback: float = 0.35  # lens tip behind the meter face (target 0.2..0.5)

    # --- tongue recess under the antenna / test pads ---
    tongue_recess_depth: float = 1.2
    usb_pad_relief_depth: float = 1.0

    # --- USB-C opening (plug overmold clearance) ---
    usb_open_w: float = 12.6
    usb_open_h: float = 7.0
    usb_open_zc: float = 3.0

    # --- buttons / LED / vents ---
    poke_d: float = 2.0
    poke_tube_od: float = 3.6
    poke_tube_gap: float = 0.5  # tube end above the plunger
    led_hole_d: float = 1.5
    vent_d: float = 2.0
    vents: tuple[tuple[float, float], ...] = ((8.5, -34.0), (23.5, -34.0))

    # --- snap fit ---
    split_z: float = 3.6  # top of the base wall
    skirt_t: float = 0.5  # cover skirt (clamps the board rim)
    hook_angles: tuple[float, ...] = (30.0, 150.0, 210.0, 330.0)  # deg around the optics, y up
    hook_w: float = 5.0  # cantilever width (tangential)
    hook_slot_w: float = 0.6
    hook_root_z: float = -3.5
    hook_groove: float = 0.6  # radial gap behind the cantilever below the board
    barb_depth: float = 0.5  # barb protrusion inwards from the wall
    barb_w: float = 3.5
    barb_z: float = 2.45  # lower (catch) face of the barb
    barb_h: float = 0.8
    window_margin: float = 0.05

    # --- spacer key ---
    key_w: float = 2.0
    key_r: float = 14.0
    pad_relief: float = 0.4  # blind recess depth in the spacer at the USB pads

    # --- external antenna cover ---
    ext_antenna: bool = False
    sma_hole_d: float = 6.6  # 1/4"-36 thread
    sma_zc: float = 7.9  # 1 mm of wall below the hole, above the base
    sma_block_t: float = 2.5  # tongue-end wall thickness for the bulkhead
    sma_block_w: float = 12.0
    sma_flange_ac: float = 9.2  # hex across corners inside the housing
    ext_lid_space: float = 11.3  # hex flange (9.2 mm across corners) fits below the ceiling

    # tessellation for STL export
    stl_tolerance: float = 0.02
    stl_angular_tolerance: float = 0.2

    # ----- derived -----
    @property
    def outer_offset(self) -> float:
        return self.pcb_clearance + self.wall

    @property
    def z_magnet_top(self) -> float:
        return -self.spacer_t - self.magnet_axial_clearance

    @property
    def z_pocket_bottom(self) -> float:
        return -(self.spacer_t + self.magnet_axial_clearance + self.magnet_h)

    @property
    def z_face(self) -> float:
        return self.z_pocket_bottom - self.floor

    @property
    def z_board_top(self) -> float:
        return self.board_t

    @property
    def z_ceiling(self) -> float:
        space = self.ext_lid_space if self.ext_antenna else self.lid_space
        return self.board_t + space

    @property
    def z_top(self) -> float:
        return self.z_ceiling + self.plate

    @property
    def pocket_ro(self) -> float:
        return self.magnet_od / 2 + self.magnet_radial_clearance

    @property
    def pocket_ri(self) -> float:
        return self.magnet_id / 2 - self.magnet_bore_clearance

    @property
    def wall_ri(self) -> float:
        """Inner radius of the side wall on the disc."""
        return self.disc_d / 2 + self.pcb_clearance

    def optic_xy(self, dx: float) -> tuple[float, float]:
        return (self.optic_center[0] + dx, self.optic_center[1])

    def flange_step_z(self, body_len: float, flange_h: float) -> float:
        """Z of the counterbore step: the flange rests on it when the lens tip is in place."""
        tip_z = self.z_face + self.lens_setback
        shift = -tip_z - body_len  # how far the optic sits below the board
        return -(shift + flange_h)


DEFAULT = Params()


# ---------------------------------------------------------------- helpers
def prism(sketch, z0: float, z1: float):
    """Extrude a 2D sketch (in the XY plane) from z0 to z1."""
    return extrude(Pos(0, 0, z0) * sketch, amount=z1 - z0)


def board_outline(p: Params):
    """Keyhole outline of the board in the STEP frame."""
    cx, cy = p.optic_center
    disc = Pos(cx, cy) * Circle(p.disc_d / 2)
    disc -= Pos(cx, p.flat_y - 20) * Rectangle(80, 40)
    tongue = Pos(cx, -6.0) * RectangleRounded(p.tongue_w, 12.0, p.tongue_corner_r)
    return disc + tongue


def outline(p: Params, off: float):
    """Board outline grown (positive) or shrunk (negative) by off."""
    base = board_outline(p)
    if abs(off) < 1e-9:
        return base
    return offset(base, off, kind=Kind.ARC)


def at_center(p: Params, shape, angle_deg: float = 0.0):
    """Rotate a shape about z by angle_deg and move it to the optical centre."""
    cx, cy = p.optic_center
    return Pos(cx, cy, 0) * Rot(0, 0, angle_deg) * shape


def sector(p: Params, r0: float, r1: float, angle_deg: float, half_deg: float, z0: float, z1: float):
    """Annular sector around the optical centre."""
    ring = Circle(r1) - Circle(r0)
    big = r1 * 2
    pts = [(0.0, 0.0)]
    for k in range(5):
        a = math.radians(-half_deg + k * half_deg / 2)
        pts.append((big * math.cos(a), big * math.sin(a)))
    wedge = Polygon(*pts, align=None)
    return at_center(p, prism(ring & wedge, z0, z1), angle_deg)


def cyl(x: float, y: float, d: float, z0: float, z1: float):
    """Vertical cylinder of diameter d from z0 to z1."""
    return prism(Pos(x, y) * Circle(d / 2), z0, z1)


def box(x0: float, y0: float, z0: float, x1: float, y1: float, z1: float):
    """Axis-aligned box between two corners."""
    return Pos((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2) * Box(x1 - x0, y1 - y0, z1 - z0)


def half_angle(width: float, radius: float) -> float:
    """Half the angle (deg) that an arc of the given width spans at the radius."""
    return math.degrees(width / 2 / radius)


def usb_opening(p: Params):
    """Cut-out for the USB-C plug overmold, through base and cover."""
    cx = p.optic_center[0]
    return box(cx - p.usb_open_w / 2, p.flat_y - 5, p.usb_open_zc - p.usb_open_h / 2,
               cx + p.usb_open_w / 2, p.flat_y + 1.0, p.usb_open_zc + p.usb_open_h / 2)


def usb_pad_reliefs(p: Params, z0: float, z1: float, grow: float = 0.4):
    """Relief pockets over the bottom-side USB-C shell pads."""
    w, h = p.usb_pad_size
    shapes = None
    for x, y in p.usb_pads:
        b = box(x - w / 2 - grow, y - h / 2 - grow, z0, x + w / 2 + grow, y + h / 2 + grow, z1)
        shapes = b if shapes is None else shapes + b
    return shapes


# ---------------------------------------------------------------- parts
def magnet(p: Params = DEFAULT):
    """Ring magnet in its assembled position (resting on the pocket floor)."""
    ring = Circle(p.magnet_od / 2) - Circle(p.magnet_id / 2)
    return at_center(p, prism(ring, p.z_pocket_bottom, p.z_pocket_bottom + p.magnet_h))


def spacer(p: Params = DEFAULT):
    """Insulating ring between magnet and board, in its assembled position."""
    ring = Circle(p.pocket_ro - 0.1) - Circle(p.pocket_ri + 0.1)
    part = at_center(p, prism(ring, -p.spacer_t, 0.0))
    # key tab towards USB-C so the pad recesses line up with the USB shell pads
    tab = at_center(p, prism(Pos(0, -(p.pocket_ro - 0.5 + p.key_r) / 2) * Rectangle(p.key_w, p.key_r - p.pocket_ro + 0.5), -p.spacer_t, 0.0))
    part += tab
    part -= usb_pad_reliefs(p, -p.pad_relief, 0.1)
    return part


def base(p: Params = DEFAULT):
    """Meter-side part, in its assembled position."""
    zf = p.z_face
    part = prism(outline(p, p.outer_offset), zf, p.split_z)
    # board pocket and free space above the board
    part -= prism(outline(p, p.pcb_clearance), 0.0, p.split_z + 1)

    # magnet pocket (open towards the board, closed by the spacer)
    ring = Circle(p.pocket_ro) - Circle(p.pocket_ri)
    part -= at_center(p, prism(ring, p.z_pocket_bottom, 0.5))
    # notch for the spacer key
    key = Pos(0, -(p.pocket_ro - 0.5 + p.key_r + 0.15) / 2) * Rectangle(p.key_w + 0.3, p.key_r + 0.15 - p.pocket_ro + 0.5)
    part -= at_center(p, prism(key, -p.spacer_t - 0.05, 0.5))

    # optics: through bores plus flange counterbores that act as depth stops
    for _name, dx, body_len, flange_h in p.optics:
        x, y = p.optic_xy(dx)
        part -= cyl(x, y, p.bore_d, zf - 1, 0.5)
        part -= cyl(x, y, p.counterbore_d, p.flange_step_z(body_len, flange_h), 0.5)

    # air pocket under the antenna end of the tongue (also clears the test pads)
    cx, _cy = p.optic_center
    rec = Pos(cx, -4.4) * Rectangle(p.tongue_w - 2.0, 7.2)
    rec -= Pos(*p.optic_center) * Circle(p.pocket_ro + 0.6)
    part -= prism(rec, -p.tongue_recess_depth, 0.5)

    # reliefs under the USB-C shell pads (solder, protruding legs)
    part -= usb_pad_reliefs(p, -p.usb_pad_relief_depth, 0.5)

    # snap-fit cantilevers in the side wall
    rmid = p.wall_ri + p.wall / 2
    for ang in p.hook_angles:
        off = p.hook_w / 2 + p.hook_slot_w / 2
        for sgn in (-1, 1):
            slot = Pos(rmid, sgn * off, (p.hook_root_z + p.split_z + 1) / 2) * Box(
                p.wall + 2.0, p.hook_slot_w, p.split_z + 1 - p.hook_root_z)
            part -= at_center(p, slot, ang)
        groove_half = half_angle(p.hook_w + 2 * p.hook_slot_w, p.wall_ri - p.hook_groove)
        part -= sector(p, p.wall_ri - p.hook_groove, p.wall_ri + 0.01, ang, groove_half, p.hook_root_z, 0.5)
        part += barb(p, ang)

    part -= usb_opening(p)
    return part


def barb(p: Params, ang: float):
    """Snap barb on the inside of a cantilever: flat catch face below, lead-in chamfer above."""
    r_in = p.wall_ri - p.barb_depth
    r_out = p.wall_ri + 0.05
    z0 = p.barb_z
    prof = Face(Wire.make_polygon([
        Vector(r_in, 0, z0), Vector(r_out, 0, z0), Vector(r_out, 0, z0 + p.barb_h),
        Vector(r_in, 0, z0 + p.barb_h - p.barb_depth),
    ], close=True))
    arc = 2 * half_angle(p.barb_w, p.wall_ri)
    solid = revolve(prof, Axis.Z, arc)
    return at_center(p, solid, ang - arc / 2)


def cover(p: Params = DEFAULT):
    """User-side part, in its assembled position (p.ext_antenna selects the SMA variant)."""
    zb = p.z_board_top
    skirt_out = p.pcb_clearance - p.fit_gap
    skirt_in = skirt_out - p.skirt_t
    part = prism(outline(p, p.outer_offset), p.split_z, p.z_top)
    part += prism(outline(p, skirt_out), zb, p.split_z + 0.01)
    part -= prism(outline(p, skirt_in), zb - 0.01, p.z_ceiling)

    # the MINI-1 module reaches the tongue end: no skirt there
    cx, _cy = p.optic_center
    half = p.tongue_w / 2 - 0.5
    part -= box(cx - half, -2.0, zb - 0.01, cx + half, p.pcb_clearance - 0.05, p.z_ceiling)

    # snap windows for the barbs
    for ang in p.hook_angles:
        h = half_angle(p.barb_w + 1.0, p.wall_ri)
        part -= sector(p, p.wall_ri - p.barb_depth - 0.6, p.wall_ri + 0.2, ang, h,
                       p.barb_z - p.window_margin, p.barb_z + p.barb_h + p.window_margin)

    # thin plate over the antenna keep-out
    x0, y0, x1, y1 = p.antenna_rect
    thin = box(x0, y0, p.z_ceiling - 0.01, x1, y1, p.z_top - p.antenna_plate)
    part -= thin & prism(outline(p, skirt_in), p.z_ceiling - 0.02, p.z_top)

    # RESET / BOOT: poke holes with guide tubes
    tube_bottom = p.button_top_z + p.poke_tube_gap
    for x, y in (p.reset_xy, p.boot_xy):
        part += cyl(x, y, p.poke_tube_od, tube_bottom, p.z_ceiling + 0.01)
        part -= cyl(x, y, p.poke_d, tube_bottom - 1, p.z_top + 1)

    part -= cyl(*p.led_xy, p.led_hole_d, p.z_ceiling - 1, p.z_top + 1)
    for x, y in p.vents:
        part -= cyl(x, y, p.vent_d, p.z_ceiling - 1, p.z_top + 1)

    if p.ext_antenna:
        top_y = p.outer_offset  # outer face of the tongue end
        blk = box(cx - p.sma_block_w / 2, top_y - p.sma_block_t, p.split_z,
                  cx + p.sma_block_w / 2, top_y - 0.1, p.z_ceiling + 0.01)
        part += blk
        hole = Pos(cx, 0, p.sma_zc) * Rot(90, 0, 0) * Cylinder(p.sma_hole_d / 2, 20)
        part -= hole

    part -= usb_opening(p)
    return part


def ext_params(p: Params = DEFAULT) -> Params:
    """Parameters of the external-antenna cover."""
    return replace(p, ext_antenna=True)


def build_all(p: Params = DEFAULT) -> dict:
    """All printable parts by STL name, in assembled position."""
    return {
        "base": base(p),
        "spacer": spacer(p),
        "cover": cover(p),
        "cover-ext-antenna": cover(ext_params(p)),
    }


# print orientation: rotate each part so that it lies flat on the bed without supports
def print_orientation(name: str, shape, p: Params = DEFAULT):
    """Place a part on the bed (z = 0) in its support-free print orientation."""
    if name == "base":  # meter face down
        return Pos(0, 0, -p.z_face) * shape
    if name == "spacer":
        return Pos(0, 0, p.spacer_t) * shape
    # covers: top plate down
    top = shape.bounding_box().max.Z
    return Pos(0, 0, top) * Rot(180, 0, 0) * shape


def export(parts: dict, p: Params = DEFAULT, out: Path = STL_DIR) -> dict[str, Path]:
    """Write the STL files in print orientation."""
    out.mkdir(parents=True, exist_ok=True)
    written = {}
    for name, shape in parts.items():
        path = out / f"{name}.stl"
        oriented = print_orientation(name, shape, p).moved(Location((0, 0, 0)))
        export_stl(oriented, str(path), tolerance=p.stl_tolerance, angular_tolerance=p.stl_angular_tolerance)
        written[name] = path
    return written


def main() -> None:
    """Build and export all parts."""
    parts = build_all()
    for name, path in export(parts).items():
        bb = parts[name].bounding_box()
        print(f"{name:18s} {path.stat().st_size / 1024:7.0f} KiB  "
              f"{bb.size.X:.1f} x {bb.size.Y:.1f} x {bb.size.Z:.1f} mm  vol {parts[name].volume:.0f} mm3")


if __name__ == "__main__":
    main()
