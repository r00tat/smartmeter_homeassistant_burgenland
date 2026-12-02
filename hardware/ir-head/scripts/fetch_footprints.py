#!/usr/bin/env python3
"""Fetch footprints, symbols and 3D models for all LCSC parts via easyeda2kicad.

Usage: fetch_footprints.py [easyeda2kicad command]   (default: "uvx --from easyeda2kicad easyeda2kicad")

Writes kicad/lib/ir_head.{pretty,kicad_sym,3dshapes} and kicad/lib/footprints.json (LCSC number ->
footprint name), which parts.py loads. Also fetches the ESP32-C6-MINI-1U (only to compare its land
pattern with the MINI-1 in the tests), fixes the centre ground pads of the MINI-1 footprint to the
datasheet land pattern, copies the KiCad test pad footprint and downloads the Espressif module STEP models.
"""

import json
import re
import shlex
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

HW = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HW))
from scripts.parts import MODULE_FP_LCSC, MODULE_MODELS, MODULE_VARIANTS, PARTS, TP_FP  # noqa: E402

LIBDIR = HW / "kicad" / "lib"
LIB = LIBDIR / "ir_head"
MAP = LIBDIR / "footprints.json"
SYS_FP = Path("/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints")


# ESP32-C6-MINI-1/-1U datasheet v1.5 fig. 11-1/11-2: 3 x 3 centre ground pads 1.45 mm, outer span 5.40 mm,
# centred on the pad field. The EasyEDA MINI-1 footprint uses a 1.80 mm pitch, the MINI-1U one 1.97 mm.
CENTRE_PITCH = (5.40 - 1.45) / 2
CENTRE_PAD = re.compile(r"\(pad 49 smd rect \(at ([-\d.]+) ([-\d.]+)")


def fix_module_centre_pads(path: Path) -> None:
    """Move the 3 x 3 centre ground pads of the MINI-1 footprint to the datasheet grid."""
    text = path.read_text(encoding="utf-8")
    found = CENTRE_PAD.findall(text)
    if len(found) != 9:
        return  # already fixed (positions rewritten with a different number format) or unexpected
    xs = sorted({float(x) for x, _ in found})
    ys = sorted({float(y) for _, y in found})

    def snap(v: float, axis: list[float]) -> float:
        return (axis.index(v) - 1) * CENTRE_PITCH

    def repl(m: re.Match) -> str:
        x, y = snap(float(m.group(1)), xs), snap(float(m.group(2)), ys)
        return f"(pad 49 smd rect (at {x:.4f} {y:.4f}"

    path.write_text(CENTRE_PAD.sub(repl, text), encoding="utf-8")
    print(f"{path.name}: centre pads moved to the datasheet grid ({CENTRE_PITCH:.3f} mm)")


def main() -> int:
    """Fetch all parts, write footprints.json and the extra footprints/models."""
    exe = shlex.split(sys.argv[1]) if len(sys.argv) > 1 else ["uvx", "--from", "easyeda2kicad", "easyeda2kicad"]
    LIBDIR.mkdir(parents=True, exist_ok=True)
    mapping = json.loads(MAP.read_text()) if MAP.exists() else {}
    codes = {p.lcsc for p in PARTS if p.lcsc}
    codes |= {v[1] for v in MODULE_VARIANTS.values()}
    for code in sorted(codes):
        if code in mapping:
            continue
        res = subprocess.run([*exe, "--full", "--overwrite", f"--lcsc_id={code}", "--output", str(LIB)],
                             capture_output=True, text=True, cwd=LIBDIR)
        out = res.stdout + res.stderr
        match = re.search(r"Footprint name:\s*(\S+)", out) or re.search(r'footprint[^\n]*"([^"]+)"', out)
        if not match:
            # easyeda2kicad 1.0 does not print the name; take the newest .kicad_mod
            mods = sorted((LIB.parent / "ir_head.pretty").glob("*.kicad_mod"), key=lambda p: p.stat().st_mtime)
            if res.returncode != 0 or not mods:
                print(f"{code}: no footprint\n{out}")
                return 1
            name = mods[-1].stem
        else:
            name = match.group(1)
        mapping[code] = name
        print(f"{code}\t{name}\t{'no 3D model' if 'No 3D model' in out else '3D ok'}")
    MAP.write_text(json.dumps(mapping, indent=1, sort_keys=True) + "\n")
    pretty = LIBDIR / "ir_head.pretty"
    shutil.copy(SYS_FP / "TestPoint.pretty" / f"{TP_FP}.kicad_mod", pretty / f"{TP_FP}.kicad_mod")
    fix_module_centre_pads(pretty / f"{mapping[MODULE_FP_LCSC]}.kicad_mod")
    # Espressif module STEP models (EasyEDA has none); not committed, see .gitignore
    for fname, url in MODULE_MODELS.values():
        target = LIBDIR / "ir_head.3dshapes" / fname
        if not target.exists():
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=60) as resp:
                target.write_bytes(resp.read())
            print(f"downloaded {fname}")
    # easyeda2kicad writes absolute 3D model paths; make them project-relative (projects live in kicad/)
    shapes = str(LIBDIR / "ir_head.3dshapes")
    for mod in pretty.glob("*.kicad_mod"):
        text = mod.read_text(encoding="utf-8")
        if shapes in text:
            mod.write_text(text.replace(shapes, "${KIPRJMOD}/lib/ir_head.3dshapes"), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
