"""Fit check against the real board STEP models (skipped when they are missing)."""

from build123d import Cylinder, Pos, Rot
import pytest

import enclosure

LIMIT = 1e-3  # mm^3


def overlap(shape, solids):
    """Total intersection volume of a shape with a list of solids (bounding-box prefilter)."""
    total = 0.0
    a = shape.bounding_box()
    for s in solids:
        b = s.bounding_box()
        if (b.min.X > a.max.X or b.max.X < a.min.X or b.min.Y > a.max.Y or b.max.Y < a.min.Y
                or b.min.Z > a.max.Z or b.max.Z < a.min.Z):
            continue
        total += (shape & s).volume
    return total


@pytest.mark.parametrize("name", ["base", "spacer", "cover", "magnet"])
def test_pcb_antenna_board_fits(parts, board_pcb_antenna, name):
    vol = overlap(parts[name], board_pcb_antenna)
    print(f"ir-head.step vs {name}: {vol:.6f} mm3")
    assert vol < LIMIT


@pytest.mark.parametrize("name", ["base", "spacer", "cover-ext-antenna", "magnet"])
def test_ext_antenna_board_fits(parts, board_ext_antenna, name):
    vol = overlap(parts[name], board_ext_antenna)
    print(f"ir-head-ext-antenna.step vs {name}: {vol:.6f} mm3")
    assert vol < LIMIT


def test_usb_receptacle_outline(parts, params):
    """The receptacle outline from the footprint/params is clear of base and covers."""
    rec = enclosure.box(params.usb_x[0], params.usb_y[0], params.board_t,
                        params.usb_x[1], params.usb_y[1], params.usb_top_z)
    for name in ("base", "cover", "cover-ext-antenna"):
        assert (parts[name] & rec).volume < LIMIT, name


@pytest.mark.parametrize("fixture", ["board_pcb_antenna", "board_ext_antenna"])
def test_usb_receptacle_model_matches_opening(request, params, fixture):
    """The STEP USB-C model sits where the housing expects it: front face just outside the wall."""
    solids = request.getfixturevalue(fixture)
    shell = [s for s in solids
             if params.usb_top_z - 0.2 < s.bounding_box().max.Z
             and params.usb_x[0] - 0.5 < s.bounding_box().min.X
             and params.usb_x[1] + 0.5 > s.bounding_box().max.X
             and params.flat_y > s.bounding_box().min.Y]
    assert shell, "USB-C model not found"
    bb = shell[0].bounding_box()
    assert pytest.approx(params.usb_y[0], abs=0.05) == bb.min.Y
    assert pytest.approx(params.usb_top_z, abs=0.05) == bb.max.Z
    wall_face = params.flat_y - params.outer_offset
    assert 0.0 <= wall_face - bb.min.Y <= 0.3  # plug overmold reaches the receptacle face
    # the receptacle front lies fully inside the plug opening
    cx = params.optic_center[0]
    assert cx - params.usb_open_w / 2 <= bb.min.X and cx + params.usb_open_w / 2 >= bb.max.X
    assert params.usb_open_zc + params.usb_open_h / 2 >= bb.max.Z


def test_sma_bulkhead_body_clears(parts, params, board_ext_antenna):
    p = enclosure.ext_params(params)
    cx = p.optic_center[0]
    inner = p.outer_offset - p.sma_block_t
    hex_body = Pos(cx, inner - 1.25, p.sma_zc) * Rot(90, 0, 0) * Cylinder(p.sma_flange_ac / 2, 2.5)
    ferrule = Pos(cx, inner - 2.5 - 3.0, p.sma_zc) * Rot(90, 0, 0) * Cylinder(1.75, 6.0)
    body = hex_body + ferrule
    assert (parts["cover-ext-antenna"] & body).volume < LIMIT
    assert overlap(body, board_ext_antenna) < LIMIT
