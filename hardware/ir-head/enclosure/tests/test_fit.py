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


def test_usb_receptacle_from_footprint(parts, params):
    # the KiCad STEP places the USB-C model about 2.5 mm too far inboard; check the footprint position
    rec = enclosure.box(params.usb_x[0], params.usb_y[0], params.board_t,
                        params.usb_x[1], params.usb_y[1], params.usb_top_z)
    for name in ("base", "cover", "cover-ext-antenna"):
        assert (parts[name] & rec).volume < LIMIT, name


def test_sma_bulkhead_body_clears(parts, params, board_ext_antenna):
    p = enclosure.ext_params(params)
    cx = p.optic_center[0]
    inner = p.outer_offset - p.sma_block_t
    hex_body = Pos(cx, inner - 1.25, p.sma_zc) * Rot(90, 0, 0) * Cylinder(p.sma_flange_ac / 2, 2.5)
    ferrule = Pos(cx, inner - 2.5 - 3.0, p.sma_zc) * Rot(90, 0, 0) * Cylinder(1.75, 6.0)
    body = hex_body + ferrule
    assert (parts["cover-ext-antenna"] & body).volume < LIMIT
    assert overlap(body, board_ext_antenna) < LIMIT
