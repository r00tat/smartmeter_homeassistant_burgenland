"""Consistency of the generated manufacturing files (run scripts/export.py first)."""

import csv
import zipfile
from pathlib import Path

import pytest

from scripts.parts import ASSEMBLED, MODULE_VARIANTS, PARTS

OUT = Path(__file__).resolve().parents[1] / "manufacturing"
BASE = "ir-head-v1.0"
BOM = OUT / f"{BASE}-bom-jlc.csv"
BOM_EXT = OUT / f"{BASE}-bom-jlc-ext-antenna.csv"
CPL = OUT / f"{BASE}-cpl-jlc.csv"
GEN = OUT / f"{BASE}-bom.csv"
ZIP = OUT / f"{BASE}-gerber.zip"

pytestmark = pytest.mark.skipif(not BOM.exists(), reason="run scripts/export.py first")


def rows(path):
    return list(csv.DictReader(path.open()))


def test_bom_cpl_parts_same_refs():
    bom_refs = [r for row in rows(BOM) for r in row["Designator"].split(",")]
    cpl_refs = [row["Designator"] for row in rows(CPL)]
    part_refs = sorted(p.ref for p in ASSEMBLED)
    assert sorted(bom_refs) == part_refs
    assert sorted(cpl_refs) == part_refs


def test_bom_lcsc_matches_parts():
    lcsc = {p.ref: p.lcsc for p in ASSEMBLED}
    for row in rows(BOM):
        for ref in row["Designator"].split(","):
            assert lcsc[ref] == row["JLCPCB Part #"]


def test_one_line_per_lcsc():
    codes = [row["JLCPCB Part #"] for row in rows(BOM)]
    assert len(codes) == len(set(codes))


def test_hand_and_test_pads_not_assembled():
    refs = {r for row in rows(BOM) for r in row["Designator"].split(",")}
    assert not refs & {"T1", "D1", "TP1", "TP2", "TP3", "TP4"}
    gen = {r for row in rows(GEN) for r in row["Designator"].split(",")}
    assert {"T1", "D1"} <= gen and not gen & {"TP1", "TP2", "TP3", "TP4"}


def test_ext_antenna_bom_differs_only_in_module():
    a = {row["Designator"]: row for row in rows(BOM)}
    b = {row["Designator"]: row for row in rows(BOM_EXT)}
    assert a.keys() == b.keys()
    diff = [k for k in a if a[k] != b[k]]
    assert diff == ["U1"]
    assert b["U1"]["JLCPCB Part #"] == MODULE_VARIANTS["ext-antenna"][1]
    assert a["U1"]["Footprint"] == b["U1"]["Footprint"]


def test_cpl_all_top():
    assert {row["Layer"] for row in rows(CPL)} == {"Top"}


def test_gerber_zip_complete():
    names = zipfile.ZipFile(ZIP).namelist()
    for suffix in ("-F_Cu.gtl", "-B_Cu.gbl", "-F_Mask.gts", "-B_Mask.gbs", "-F_Silkscreen.gto",
                   "-B_Silkscreen.gbo", "-F_Paste.gtp", "-Edge_Cuts.gm1"):
        assert any(n.endswith(suffix) for n in names), suffix
    assert any(n.endswith(".drl") for n in names)


def test_every_part_in_some_output():
    listed = {r for path in (BOM, GEN) for row in rows(path) for r in row["Designator"].split(",")}
    assert {p.ref for p in PARTS if p.mount != "TP"} <= listed
