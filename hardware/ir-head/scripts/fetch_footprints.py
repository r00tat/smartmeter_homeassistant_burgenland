#!/usr/bin/env python3
"""Fetch footprints, symbols and 3D models for all LCSC parts via easyeda2kicad.

Usage: fetch_footprints.py [easyeda2kicad command]   (default: "uvx --from easyeda2kicad easyeda2kicad")

Writes kicad/lib/ir_head.{pretty,kicad_sym,3dshapes} and kicad/lib/footprints.json (LCSC number ->
footprint name), which parts.py loads. Also fetches the ESP32-C6-MINI-1U (only to compare its land
pattern with the MINI-1 in the tests), fixes the centre ground pads of the MINI-1 footprint to the
datasheet land pattern, copies the KiCad test pad footprint and downloads the Espressif module STEP models.
The USB-C receptacle (GCT USB4110-GF-A) has no model anywhere fetchable; scripts/usb_c_model.py builds a
simplified one from the GCT drawing (needs uv; build123d is installed on the fly).
"""

import json
import re
import shlex
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

HW = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HW))
from scripts.parts import MODULE_FP_LCSC, MODULE_MODELS, MODULE_VARIANTS, PARTS, TP_FP  # noqa: E402

LIBDIR = HW / "kicad" / "lib"
LIB = LIBDIR / "ir_head"
MAP = LIBDIR / "footprints.json"
# Waits between easyeda2kicad attempts; None marks the last attempt
RETRY_DELAYS_S: tuple[int | None, ...] = (10, 30, 90, None)
# KiCad's bundled footprint library: macOS app bundle, or the Linux package / kicad/kicad Docker image
SYS_FP = next(
    (p for p in (Path("/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints"),
                 Path("/usr/share/kicad/footprints")) if p.exists()),
    Path("/usr/share/kicad/footprints"),
)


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


USB_C_LCSC = "C5143397"
USB_C_MODEL = "USB4110-GF-A.step"
# The model is built in the footprint frame, so no offset/rotation (see scripts/usb_c_model.py)
USB_C_MODEL_BLOCK = (
    f'\t(model "${{KIPRJMOD}}/lib/ir_head.3dshapes/{USB_C_MODEL}"\n'
    "\t\t(offset (xyz 0 0 0))\n\t\t(scale (xyz 1 1 1))\n\t\t(rotate (xyz 0 0 0))\n\t)\n"
)


def add_usb_c_model_ref(path: Path) -> None:
    """Reference the own USB4110 model from its footprint (EasyEDA ships none)."""
    text = path.read_text(encoding="utf-8")
    if "(model " in text:
        return
    text = text.rstrip()
    assert text.endswith(")")
    path.write_text(text[:-1].rstrip() + "\n" + USB_C_MODEL_BLOCK + ")\n", encoding="utf-8")


# GCT's land pattern leaves only 0.17 mm between the 0.65 mm peg holes and the inner ends of the
# A1B12/B1A12/A4B9/B4A9 pads (y -2.25, 1.15 mm long). Trim those pads by 0.10 mm at the inner end
# (the solder tail sits at the outer end) to get 0.27 mm >= the 0.25 mm hole clearance rule.
USB_C_POWER_PAD = re.compile(r"\(pad (A1B12|B1A12|A4B9|B4A9) smd rect \(at ([-\d.]+) -2\.25 0\.00\) \(size 0\.600 1\.150\)")


def trim_usb_c_power_pads(path: Path) -> None:
    """Shorten the four wide USB-C pads at the peg side (idempotent)."""
    text, n = USB_C_POWER_PAD.subn(lambda m: f"(pad {m.group(1)} smd rect (at {m.group(2)} -2.30 0.00) (size 0.600 1.050)",
                                   path.read_text(encoding="utf-8"))
    if n:
        path.write_text(text, encoding="utf-8")
        print(f"{path.name}: {n} power pads trimmed by 0.10 mm (peg hole clearance)")


def build_usb_c_model() -> None:
    """Build the simplified USB4110 STEP model (own work, CC BY-SA like the board)."""
    target = LIBDIR / "ir_head.3dshapes" / USB_C_MODEL
    if target.exists():
        return
    subprocess.run(["uv", "run", "--python", "3.13", "--with", "build123d", "python",
                    str(HW / "scripts" / "usb_c_model.py"), str(target)], check=True)


def download_module_models() -> None:
    """Espressif module STEP models (EasyEDA has none); not committed, see .gitignore."""
    for fname, url in MODULE_MODELS.values():
        target = LIBDIR / "ir_head.3dshapes" / fname
        if not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=60) as resp:
                target.write_bytes(resp.read())
            print(f"downloaded {fname}")


def fetch_models_only(exe: list[str]) -> int:
    """Fetch only the 3D models of the committed footprints (CI, fresh checkout).

    Footprints, symbols and footprints.json are committed; the 3D models are not
    (size, and the Espressif models are not ours to redistribute). The committed
    footprints reference them as ${KIPRJMOD}/lib/ir_head.3dshapes/<name>.
    """
    shapes = LIBDIR / "ir_head.3dshapes"
    shapes.mkdir(parents=True, exist_ok=True)
    codes = sorted({p.lib_code for p in PARTS if p.lib_code} | {v[1] for v in MODULE_VARIANTS.values()})
    for code in codes:
        for attempt, delay in enumerate(RETRY_DELAYS_S, start=1):
            res = subprocess.run([*exe, "--3d", "--overwrite", f"--lcsc_id={code}", "--output", str(LIB)],
                                 capture_output=True, text=True, cwd=LIBDIR)
            out = res.stdout + res.stderr
            if res.returncode == 0:
                break
            # The EasyEDA API answers 403 when it rate-limits a burst of requests (seen in CI)
            if delay is None:
                print(f"{code}: easyeda2kicad failed after {attempt} attempts\n{out}")
                return 1
            print(f"{code}: easyeda2kicad failed (attempt {attempt}), retrying in {delay} s")
            time.sleep(delay)
        print(f"{code}\t{'no 3D model' if 'No 3D model' in out else '3D ok'}")
    download_module_models()
    build_usb_c_model()
    missing = sorted(
        name
        for mod in (LIBDIR / "ir_head.pretty").glob("*.kicad_mod")
        for name in re.findall(r"\$\{KIPRJMOD\}/lib/ir_head\.3dshapes/([^\s\"]+)", mod.read_text(encoding="utf-8"))
        if not (shapes / name).exists()
    )
    if missing:
        print("3D models still missing: " + ", ".join(missing))
        return 1
    return 0


def main() -> int:
    """Fetch all parts, write footprints.json and the extra footprints/models.

    With --models-only, fetch only the 3D models for the committed footprints.
    """
    args = [a for a in sys.argv[1:] if a != "--models-only"]
    exe = shlex.split(args[0]) if args else ["uvx", "--from", "easyeda2kicad", "easyeda2kicad"]
    if "--models-only" in sys.argv[1:]:
        return fetch_models_only(exe)
    LIBDIR.mkdir(parents=True, exist_ok=True)
    mapping = json.loads(MAP.read_text()) if MAP.exists() else {}
    codes = {p.lib_code for p in PARTS if p.lib_code}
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
    add_usb_c_model_ref(pretty / f"{mapping[USB_C_LCSC]}.kicad_mod")
    trim_usb_c_power_pads(pretty / f"{mapping[USB_C_LCSC]}.kicad_mod")
    download_module_models()
    build_usb_c_model()
    # easyeda2kicad writes absolute 3D model paths; make them project-relative (projects live in kicad/)
    shapes = str(LIBDIR / "ir_head.3dshapes")
    for mod in pretty.glob("*.kicad_mod"):
        text = mod.read_text(encoding="utf-8")
        if shapes in text:
            mod.write_text(text.replace(shapes, "${KIPRJMOD}/lib/ir_head.3dshapes"), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
