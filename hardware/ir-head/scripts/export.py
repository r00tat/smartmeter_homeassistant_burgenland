#!/usr/bin/env python3
"""Export checks, manufacturing data, images and STEP models (system python3, kicad-cli).

Usage: export.py

Outputs (NAME = ir-head-v1.0):
  manufacturing/NAME-gerber.zip                  Gerbers + Excellon drill files (JLCPCB upload)
  manufacturing/NAME-bom-jlc.csv                 JLC BOM: Comment, Designator, Footprint, JLCPCB Part #
  manufacturing/NAME-bom-jlc-ext-antenna.csv     JLC BOM, MINI-1U variant (U.FL)
  manufacturing/NAME-cpl-jlc.csv                 JLC CPL: Designator, Mid X, Mid Y, Layer, Rotation
  manufacturing/NAME-bom.csv                     generic BOM incl. the hand-soldered optics
  manufacturing/drc.json, erc.json               check reports
  images/top.png, bottom.png, 3d.png, 3d-bottom.png, schematic.pdf
  images/3d-ext-antenna.png                      same board with the MINI-1U model
  step/ir-head.step, step/ir-head-ext-antenna.step   3D models for the enclosure design
"""

import csv
import json
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from collections import defaultdict
from pathlib import Path

HW = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HW))
from scripts.parts import (ASSEMBLED, MODULE_MODEL_PLACEMENT, MODULE_MODELS, MODULE_VARIANTS, NAME,  # noqa: E402
                           NOT_ASSEMBLED, PARTS, parts_variant)

KCLI = shutil.which("kicad-cli") or "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
KICAD = HW / "kicad"
PCB = KICAD / f"{NAME}.kicad_pcb"
SCH = KICAD / f"{NAME}.kicad_sch"
OUT = HW / "manufacturing"
IMG = HW / "images"
STEP = HW / "step"
VERSION = "v1.0"
BASE = f"{NAME}-{VERSION}"
LAYERS = "F.Cu,B.Cu,F.Mask,B.Mask,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,Edge.Cuts"
RENDER = ["--quality", "high", "--background", "opaque", "--preset", "follow_pcb_editor"]


def run(*args: str) -> None:
    """Run kicad-cli, abort with its output on failure."""
    res = subprocess.run([KCLI, *args], capture_output=True, text=True)
    if res.returncode != 0:
        raise SystemExit(f"kicad-cli {' '.join(args[:3])} failed:\n{res.stdout}\n{res.stderr}")


def gerbers() -> Path:
    """Gerbers and drill files of the board, zipped for the JLCPCB upload."""
    with tempfile.TemporaryDirectory() as tmp:
        run("pcb", "export", "gerbers", "-o", tmp, "-l", LAYERS, "--subtract-soldermask", str(PCB))
        run("pcb", "export", "drill", "-o", tmp, "--format", "excellon", "-u", "mm",
            "--excellon-zeros-format", "decimal", "--excellon-separate-th", str(PCB))
        files = sorted(p for p in Path(tmp).iterdir() if p.is_file() and p.suffix != ".gbrjob")
        target = OUT / f"{BASE}-gerber.zip"
        with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as zf:
            for f in files:
                zf.write(f, f.name)
        print(f"{target.name}: {len(files)} files")
        return target


def positions() -> dict[str, tuple[float, float, float, str]]:
    """Footprint centres from kicad-cli (mm, Y up as JLC expects), keyed by reference."""
    with tempfile.TemporaryDirectory() as tmp:
        pos = Path(tmp) / "pos.csv"
        run("pcb", "export", "pos", "-o", str(pos), "--format", "csv", "--units", "mm", "--side", "both", str(PCB))
        rows = list(csv.DictReader(pos.open()))
    return {r["Ref"]: (float(r["PosX"]), float(r["PosY"]), float(r["Rot"]), r["Side"]) for r in rows}


def ref_key(ref: str):
    """Sort key for references: prefix, then number (R2 before R10)."""
    head = ref.rstrip("0123456789")
    tail = ref[len(head):]
    return head, int(tail) if tail else 0


def _groups(parts) -> list[tuple[str, list]]:
    # one line per LCSC number (JLC unticks parts that several BOM lines match)
    groups: dict[str, list] = defaultdict(list)
    for p in parts:
        groups[p.lcsc or p.ref].append(p)
    return sorted(groups.items(), key=lambda kv: ref_key(kv[1][0].ref))


def _comment(ps) -> str:
    values = list(dict.fromkeys(p.value for p in ps))
    return values[0] if len(values) == 1 else " / ".join(values)


def write_jlc_bom(path: Path, parts) -> int:
    """Write a JLC BOM (one line per LCSC number); returns the line count."""
    with path.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Comment", "Designator", "Footprint", "JLCPCB Part #"])
        groups = _groups(parts)
        for lcsc, ps in groups:
            w.writerow([_comment(ps), ",".join(sorted((p.ref for p in ps), key=ref_key)), ps[0].footprint, lcsc])
    return len(groups)


def bom_and_cpl() -> None:
    """JLC BOMs (both antenna variants), generic BOM and JLC CPL."""
    pos = positions()
    missing = [p.ref for p in ASSEMBLED if p.ref not in pos]
    if missing:
        raise SystemExit(f"no position for {missing}")
    lines = write_jlc_bom(OUT / f"{BASE}-bom-jlc.csv", ASSEMBLED)
    for variant, (_, _, suffix) in MODULE_VARIANTS.items():
        if suffix:
            vparts = [p for p in parts_variant(variant) if p.mount not in NOT_ASSEMBLED]
            write_jlc_bom(OUT / f"{BASE}-bom-jlc{suffix}.csv", vparts)
    with (OUT / f"{BASE}-bom.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Designator", "Quantity", "Value", "Footprint", "Mount", "LCSC Part #"])
        listed = [p for p in PARTS if p.mount in ("SMD", "HAND")]
        for lcsc, ps in _groups(listed):
            w.writerow([",".join(sorted((p.ref for p in ps), key=ref_key)), len(ps), _comment(ps), ps[0].footprint,
                        ps[0].mount, lcsc])
    with (OUT / f"{BASE}-cpl-jlc.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        for p in sorted(ASSEMBLED, key=lambda p: ref_key(p.ref)):
            x, y, rot, side = pos[p.ref]
            layer = "Top" if side.lower().startswith("top") else "Bottom"
            w.writerow([p.ref, f"{x:.4f}mm", f"{y:.4f}mm", layer, f"{(rot + p.jlc_rot) % 360:g}"])
    print(f"JLC BOM {lines} lines, CPL {len(ASSEMBLED)} parts")


def checks() -> dict:
    """DRC with schematic parity and ERC; abort on errors, unconnected items or parity issues."""
    run("pcb", "drc", "--format", "json", "--severity-all", "--schematic-parity", "-o", str(OUT / "drc.json"), str(PCB))
    run("sch", "erc", "--format", "json", "--severity-all", "-o", str(OUT / "erc.json"), str(SCH))
    drc = json.loads((OUT / "drc.json").read_text())
    erc = json.loads((OUT / "erc.json").read_text())
    errors = [v for v in drc.get("violations", []) if v.get("severity") == "error"]
    warnings = [v for v in drc.get("violations", []) if v.get("severity") == "warning"]
    unconnected = drc.get("unconnected_items", [])
    # benign parity notes: unused pins (schematic: unconnected-(...), board: no net)
    parity = [v for v in drc.get("schematic_parity", []) if "unconnected-(" not in v.get("description", "")]
    erc_v = [v for s in erc.get("sheets", []) for v in s.get("violations", [])]
    result = {"drc_errors": len(errors), "drc_warnings": len(warnings), "unconnected": len(unconnected),
              "parity": len(parity), "erc": len(erc_v)}
    print(f"DRC {len(errors)} errors, {len(warnings)} warnings, {len(unconnected)} unconnected, "
          f"{len(parity)} parity issues; ERC {len(erc_v)} violations")
    for v in errors + parity:
        print("  ", v.get("type"), v.get("description"))
    if errors or unconnected or erc_v or parity:
        raise SystemExit("checks failed")
    return result


def renders() -> None:
    """2D/3D renders and the schematic PDF."""
    run("pcb", "render", "-o", str(IMG / "top.png"), "--side", "top", "-w", "1400", "-h", "1600", "--zoom", "0.95",
        *RENDER, str(PCB))
    run("pcb", "render", "-o", str(IMG / "bottom.png"), "--side", "bottom", "-w", "1400", "-h", "1600",
        "--zoom", "0.95", *RENDER, str(PCB))
    run("pcb", "render", "-o", str(IMG / "3d.png"), "-w", "2000", "-h", "1500", "--rotate", "-40,0,-30",
        "--perspective", "--floor", *RENDER, str(PCB))
    run("pcb", "render", "-o", str(IMG / "3d-bottom.png"), "-w", "2000", "-h", "1500", "--rotate", "140,0,-30",
        "--perspective", "--floor", *RENDER, str(PCB))
    run("sch", "export", "pdf", "-o", str(IMG / "schematic.pdf"), str(SCH))
    print("renders + schematic PDF")


def step(pcb: Path, target: Path) -> None:
    """STEP export of a board file."""
    run("pcb", "export", "step", "-o", str(target), "--force", "--subst-models", "--include-pads", "--no-dnp", str(pcb))
    print(f"{target.name} ({target.stat().st_size // 1024} kB)")


def _model_block(variant: str) -> str:
    (ox, oy, oz), (rx, ry, rz) = MODULE_MODEL_PLACEMENT[variant]
    return (f'(model "${{KIPRJMOD}}/lib/ir_head.3dshapes/{MODULE_MODELS[variant][0]}"\n'
            f"\t\t\t(offset\n\t\t\t\t(xyz {ox:g} {oy:g} {oz:g})\n\t\t\t)\n"
            "\t\t\t(scale\n\t\t\t\t(xyz 1 1 1)\n\t\t\t)\n"
            f"\t\t\t(rotate\n\t\t\t\t(xyz {rx:g} {ry:g} {rz:g})\n\t\t\t)\n\t\t)")


def ext_antenna_variant(render: bool = True) -> None:
    """Render and STEP with the MINI-1U model (temporary board copy, same layout)."""
    src = PCB.read_text(encoding="utf-8")
    pattern = re.compile(r'\(model "[^"]*/' + re.escape(MODULE_MODELS["pcb-antenna"][0]) + r'"(?:[^()]|\((?:[^()]|\([^()]*\))*\))*\)')
    new, n = pattern.subn(lambda _m: _model_block("ext-antenna"), src)
    if n != 1:
        raise SystemExit(f"module model block found {n} times in {PCB.name}")
    tmp_pcb = KICAD / f"{NAME}-ext-antenna.kicad_pcb"
    tmp_pro = tmp_pcb.with_suffix(".kicad_pro")
    try:
        tmp_pcb.write_text(new, encoding="utf-8")
        shutil.copy(PCB.with_suffix(".kicad_pro"), tmp_pro)
        if render:
            run("pcb", "render", "-o", str(IMG / "3d-ext-antenna.png"), "-w", "2000", "-h", "1500",
                "--rotate", "-40,0,-30", "--perspective", "--floor", *RENDER, str(tmp_pcb))
        step(tmp_pcb, STEP / f"{NAME}-ext-antenna.step")
    finally:
        for f in (tmp_pcb, tmp_pro, tmp_pcb.with_suffix(".kicad_prl")):
            f.unlink(missing_ok=True)
    print("MINI-1U render + STEP" if render else "MINI-1U STEP")


def main() -> int:
    """Run all checks and exports; with --step-only just the two STEP models (release CI)."""
    if not Path(KCLI).exists():
        raise SystemExit(f"kicad-cli not found: {KCLI}")
    for d in (OUT, IMG, STEP):
        d.mkdir(exist_ok=True)
    if "--step-only" in sys.argv[1:]:
        step(PCB, STEP / f"{NAME}.step")
        ext_antenna_variant(render=False)
        return 0
    summary = checks()
    gerbers()
    bom_and_cpl()
    renders()
    step(PCB, STEP / f"{NAME}.step")
    ext_antenna_variant()
    print(json.dumps(summary))
    return 0


if __name__ == "__main__":
    sys.exit(main())
