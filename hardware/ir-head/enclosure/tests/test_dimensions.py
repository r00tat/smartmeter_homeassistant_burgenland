"""Key dimensions of the enclosure that do not need the board STEP files."""

from dataclasses import replace
import math

from build123d import Vector
import pytest

import enclosure

MAX_STL_BYTES = 2 * 1024 * 1024


def inside(shape, x, y, z):
    return any(s.is_inside(Vector(x, y, z)) for s in shape.solids())


@pytest.mark.parametrize("name", ["base", "spacer", "cover", "cover-ext-antenna"])
def test_each_part_is_one_solid(parts, name):
    assert len(parts[name].solids()) == 1


def test_outer_size_within_iec_guidance(parts, params):
    for name in ("base", "cover", "cover-ext-antenna"):
        bb = parts[name].bounding_box()
        assert bb.size.X <= 34.0 + 1e-6, name  # IEC 62056-21 head width
        assert bb.size.Y <= 45.0, name


def test_optical_windows_spacing_and_baffle(parts, params):
    cx, cy = params.optic_center
    zf = params.z_face
    xs = [params.optic_xy(dx)[0] for _n, dx, _l, _f in params.optics]
    assert math.isclose(abs(xs[1] - xs[0]), 6.5, abs_tol=1e-9)
    base = parts["base"]
    for x in xs:  # open windows on the meter face and through to the board
        for z in (zf + 0.05, -1.0, -0.05):
            assert not inside(base, x, cy, z), (x, z)
    # opaque web between the windows over the full height
    web = params.optic_pitch - params.counterbore_d
    assert web >= 1.5
    for z in (zf + 0.05, -3.0, -0.05):
        for dx in (-web / 2 + 0.1, 0.0, web / 2 - 0.1):
            assert inside(base, cx + dx, cy, z), (dx, z)


def test_window_order_seen_from_meter(params):
    # seen from the meter (mirror of the top view): receiver left, transmitter right
    by_name = {n: dx for n, dx, _l, _f in params.optics}
    assert by_name["T1_rx"] > 0 > by_name["D1_tx"]


def test_lens_tips_and_flange_stops(params):
    for _n, _dx, body_len, flange_h in params.optics:
        step = params.flange_step_z(body_len, flange_h)
        tip = step + flange_h - body_len
        setback = tip - params.z_face
        assert 0.2 <= setback <= 0.5
        assert step <= -flange_h  # the as-modelled (fully seated) optic fits too


def test_floor_and_spacer(parts, params):
    assert params.floor >= 0.6
    assert params.spacer_t >= 0.4
    cx, cy = params.optic_center
    r = (params.magnet_od + params.magnet_id) / 4
    base = parts["base"]
    assert inside(base, cx + r, cy, params.z_face + params.floor - 0.05)
    assert not inside(base, cx + r, cy, params.z_face + params.floor + 0.05)
    mag = parts["magnet"].bounding_box()
    sp = parts["spacer"].bounding_box()
    assert sp.size.Z >= 0.4
    assert -mag.max.Z >= 0.4  # plastic between magnet and board
    assert mag.min.Z - params.z_face >= 0.6  # floor towards the meter
    assert sp.min.Z >= mag.max.Z - 1e-6


def test_magnet_pocket_clearances(params):
    assert params.pocket_ro * 2 - params.magnet_od == pytest.approx(0.3)
    assert params.magnet_id - params.pocket_ri * 2 == pytest.approx(0.2)


def test_walls_and_plates(params):
    assert params.wall >= 0.8
    assert params.antenna_plate >= 0.8
    assert params.plate >= params.antenna_plate
    assert params.z_ceiling - params.board_t >= 4.0  # mechanical.md: 4 mm above the board


@pytest.mark.parametrize("name", ["base", "cover", "cover-ext-antenna", "spacer"])
def test_parts_do_not_overlap(parts, name):
    for other in ("base", "spacer", "magnet", "cover", "cover-ext-antenna"):
        if other == name or {name, other} == {"cover", "cover-ext-antenna"}:
            continue
        assert (parts[name] & parts[other]).volume < 1e-4, other


def test_magnet_30mm_variant_fits():
    p = replace(enclosure.DEFAULT, magnet_od=30.0)
    base = enclosure.base(p)
    assert (base & enclosure.magnet(p)).volume < 1e-4
    assert (base & enclosure.spacer(p)).volume < 1e-4
    assert len(base.solids()) == 1


@pytest.mark.parametrize("name", ["base", "spacer", "cover", "cover-ext-antenna"])
def test_stl_committed_and_small(name):
    path = enclosure.STL_DIR / f"{name}.stl"
    assert path.exists(), "run enclosure.py"
    assert 0 < path.stat().st_size < MAX_STL_BYTES
