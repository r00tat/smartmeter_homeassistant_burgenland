"""Consistency of parts.py: references, LCSC numbers, footprints, geometry (IEC 62056-21, magnet, antenna)."""

import math
import re
from pathlib import Path

import pytest

from scripts.parts import (ANT_RECT, ASSEMBLED, BOARD_D, CX, CY, MAGNET_ID, MAGNET_KEEPOUT_R, MAGNET_OD, MOD_TOP,
                           MOD_X, MODULE_FP_LCSC, MODULE_VARIANTS, OPTIC_PITCH, PARTS, UFL_POS, inside_outline,
                           outline_polygon, parts_variant)

LIB = Path(__file__).resolve().parents[1] / "kicad" / "lib" / "ir_head.pretty"
FOOTPRINTS_JSON = LIB.parent / "footprints.json"
needs_lib = pytest.mark.skipif(not LIB.exists(), reason="run scripts/fetch_footprints.py first")
PAD = re.compile(r'\(pad "?([^" ]*)"? (\w+) (\w+) \(at ([-\d.]+) ([-\d.]+)(?: [-\d.]+)?\) \(size ([\d.]+) ([\d.]+)\)')


def by_ref(ref):
    return next(p for p in PARTS if p.ref == ref)


def test_refs_unique():
    refs = [p.ref for p in PARTS]
    assert len(refs) == len(set(refs))


def test_lcsc_for_every_real_part():
    assert [p.ref for p in PARTS if not p.lcsc and p.mount != "TP"] == []


def test_only_optics_and_test_pads_on_the_bottom():
    bottom = {p.ref for p in PARTS if p.side == "bottom"}
    assert bottom == {"T1", "D1", "TP1", "TP2", "TP3", "TP4"}


def test_assembled_parts_are_top_smd():
    assert all(p.mount == "SMD" and p.side == "top" for p in ASSEMBLED)


@needs_lib
def test_footprints_exist():
    missing = [p.ref for p in PARTS if not p.footprint or not (LIB / f"{p.footprint}.kicad_mod").exists()]
    assert missing == []


def test_optics_iec_62056_21():
    t1, d1 = by_ref("T1"), by_ref("D1")
    assert t1.y == d1.y == CY                                  # horizontal
    assert math.isclose(t1.x - d1.x, OPTIC_PITCH)              # 6.5 mm apart
    assert math.isclose((t1.x + d1.x) / 2, CX)                 # symmetrical to the centre
    assert 6.0 <= OPTIC_PITCH <= 7.0
    # top view, USB-C down: receiver right -> seen from the meter: receiver left, transmitter right (IEC fig. 2a)
    assert t1.x > d1.x
    assert by_ref("J1").y > CY


def test_optics_inside_magnet_bore():
    for ref in ("T1", "D1"):
        p = by_ref(ref)
        assert math.hypot(p.x - CX, p.y - CY) + 2.0 < MAGNET_ID / 2   # body radius ~2 mm


def test_bottom_test_pads_outside_magnet_and_antenna():
    for p in PARTS:
        if p.mount == "TP":
            assert math.hypot(p.x - CX, p.y - CY) - 0.75 > MAGNET_KEEPOUT_R
            assert p.y - 0.75 > ANT_RECT[3]
            assert inside_outline(p.x, p.y, 1.0)


def test_board_holds_magnet():
    assert BOARD_D > MAGNET_OD and BOARD_D <= 34.0              # IEC 62056-21: head at most 34 mm wide


def test_parts_inside_outline():
    outside = [p.ref for p in PARTS if p.ref != "J1" and not inside_outline(p.x, p.y, 1.0)]
    assert outside == []


def test_outline_polygon_closed_and_sized():
    pts = outline_polygon()
    xs, ys = [x for x, _ in pts], [y for _, y in pts]
    assert math.isclose(min(xs), 0.0, abs_tol=0.05) and math.isclose(max(xs), BOARD_D, abs_tol=0.05)
    assert math.isclose(min(ys), 0.0, abs_tol=0.01)


def test_antenna_at_far_edge():
    # antenna keepout at the top edge, farthest from the optics (disc centre) and USB-C (bottom)
    assert ANT_RECT[1] <= MOD_TOP and ANT_RECT[3] < CY - MAGNET_KEEPOUT_R
    parts_in_keepout = [p.ref for p in PARTS if p.ref != "U1" and ANT_RECT[0] <= p.x <= ANT_RECT[2]
                        and ANT_RECT[1] <= p.y <= ANT_RECT[3]]
    assert parts_in_keepout == []


def test_ufl_position_on_module():
    x, y = UFL_POS
    assert MOD_X - 6.6 < x < MOD_X and MOD_TOP + 4.1 < y < MOD_TOP + 8.0


def test_module_variants_same_footprint():
    fps = {next(p for p in parts_variant(v) if p.ref == "U1").footprint for v in MODULE_VARIANTS}
    assert len(fps) == 1
    lcsc = {next(p for p in parts_variant(v) if p.ref == "U1").lcsc for v in MODULE_VARIANTS}
    assert lcsc == {v[1] for v in MODULE_VARIANTS.values()}


def _pads(path: Path):
    return [(m.group(1), float(m.group(4)), float(m.group(5))) for m in PAD.finditer(path.read_text())]


@needs_lib
def test_mini_1u_land_pattern_matches_mini_1():
    """Every pad of the MINI-1U footprint lies on a pad of the MINI-1 footprint we use (datasheet fig. 11-1/11-2)."""
    import json

    mapping = json.loads(FOOTPRINTS_JSON.read_text())
    ours = _pads(LIB / f"{mapping[MODULE_FP_LCSC]}.kicad_mod")
    one_u = _pads(LIB / f"{mapping[MODULE_VARIANTS['ext-antenna'][1]]}.kicad_mod")
    assert len(ours) == len(one_u) == 61
    for name, x, y in one_u:
        hit = [q for q in ours if abs(q[1] - x) <= 0.15 and abs(q[2] - y) <= 0.15]
        assert hit, f"MINI-1U pad {name} at ({x}, {y}) has no counterpart"
        # numbered signal pads must keep their number; the 1U names its ground pads 49..61, ours 49..53
        if int(name) <= 48:
            assert hit[0][0] == name


def _board_xy(part, x: float, y: float) -> tuple[float, float]:
    """Footprint pad position -> board position (KiCad: rotation counter-clockwise on screen, y down)."""
    if part.side == "bottom":
        x = -x
    a = math.radians(part.rot)
    return part.x + x * math.cos(a) + y * math.sin(a), part.y - x * math.sin(a) + y * math.cos(a)


@needs_lib
def test_no_through_hole_joints_under_the_magnet():
    """Inside the bottom keepout only the optics have holes; J1 may add its two unplated plastic peg holes."""
    pegs = 0
    for part in PARTS:
        if part.ref in ("T1", "D1"):
            continue
        for m in PAD.finditer((LIB / f"{part.footprint}.kicad_mod").read_text()):
            if m.group(2) not in ("thru_hole", "np_thru_hole"):
                continue
            x, y = _board_xy(part, float(m.group(4)), float(m.group(5)))
            edge = math.hypot(x - CX, y - CY) - max(float(m.group(6)), float(m.group(7))) / 2
            if edge >= MAGNET_KEEPOUT_R:
                continue
            assert part.ref == "J1" and m.group(1) == "", f"{part.ref} pad {m.group(1)!r} at r = {edge:.2f} mm"
            pegs += 1
    assert pegs <= 2
