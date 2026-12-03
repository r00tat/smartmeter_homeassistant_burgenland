"""Shared fixtures: build the enclosure once per session, load the board STEPs if present."""

from pathlib import Path
import sys

import pytest

ENCLOSURE_DIR = Path(__file__).resolve().parents[1]
STEP_DIR = ENCLOSURE_DIR.parent / "step"
sys.path.insert(0, str(ENCLOSURE_DIR))

import enclosure  # noqa: E402


@pytest.fixture(scope="session")
def params():
    return enclosure.DEFAULT


@pytest.fixture(scope="session")
def parts(params):
    built = enclosure.build_all(params)
    built["magnet"] = enclosure.magnet(params)
    return built


def load_step(name: str):
    """Solids of a board STEP, or skip when the git-ignored file is missing."""
    path = STEP_DIR / name
    if not path.exists():
        pytest.skip(
            f"{path} missing (git-ignored). Build it with scripts/export.py --step-only "
            "or unpack ir-head-3d.zip from a release into hardware/ir-head/step/"
        )
    from build123d import import_step

    return import_step(str(path)).solids()


@pytest.fixture(scope="session")
def board_pcb_antenna():
    return load_step("ir-head.step")


@pytest.fixture(scope="session")
def board_ext_antenna():
    return load_step("ir-head-ext-antenna.step")
