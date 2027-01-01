#!/usr/bin/env python3
"""Generate the label-based KiCad schematic kicad/ir-head.kicad_sch.

Usage: make_schematic.py

Every part is placed as a symbol from kicad/lib/ir_head.kicad_sym, every connected pin gets a global
label with its net name, every unconnected pin a no-connect flag. Pin types are set to passive, so the
ERC checks connectivity (open pins, label typos) rather than the EasyEDA pin typing.
Adapted from the eBUS-C6 v2 hardware (same author).
"""

import sys
import uuid
from pathlib import Path

HW = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HW))
from scripts.netlist import NETS  # noqa: E402
from scripts.parts import ESP_PINS, NAME, PARTS  # noqa: E402

KICAD = HW / "kicad"
SYMLIB = KICAD / "lib" / "ir_head.kicad_sym"
LIBNAME = "ir_head"
ROOT_UUID = "7d2a4c1e-5b3f-4e8a-9c21-3f6b8d0e1a33"
TITLE = "IR reading head - ESP32-C6, IEC 62056-21 optical port"
COMMENT = ("Optical part adapted from Volkszaehler IR-Schreib-Lesekopf TTL (CC BY-SA 4.0): R5 added, D2 dropped; "
           "MINI-1 or MINI-1U (same land pattern)")

GROUPS = [
    ("Optical part, receiver: light = 0 (SPACE) -> IR_RX low", ["T1", "R1", "T3", "R4", "IC2", "C3"]),
    ("Optical part, transmitter: IR_TX low -> LED on", ["R5", "IC1", "C2", "R3", "T2", "C1", "D1", "R2"]),
    (f"ESP32-C6-MINI-1(U)-H4 (GPIO{ESP_PINS['IR_RX']} = RX, GPIO{ESP_PINS['IR_TX']} = TX, "
     f"GPIO{ESP_PINS['LED']} = LED)", ["U1", "C4", "C5", "R6", "C6", "SW1", "R7", "SW2", "R8", "R9", "LED1"]),
    ("USB-C 5 V, protection and 3.3 V regulator", ["J1", "R10", "R11", "F1", "U2", "C7", "U3", "C8"]),
    ("Test pads (bottom side)", ["TP1", "TP2", "TP3", "TP4"]),
]


# --- minimal S-expression reader/writer ----------------------------------------------------------
def tokenize(text: str):
    """Split S-expression text into tokens."""
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        if c in "()":
            yield c
            i += 1
        elif c.isspace():
            i += 1
        elif c == '"':
            j = i + 1
            buf = []
            while text[j] != '"':
                if text[j] == "\\":
                    j += 1
                buf.append(text[j])
                j += 1
            yield ("str", "".join(buf))
            i = j + 1
        else:
            j = i
            while j < n and not text[j].isspace() and text[j] not in "()":
                j += 1
            yield text[i:j]
            i = j


def parse(text: str):
    """Parse S-expression text into nested lists."""
    stack = [[]]
    for tok in tokenize(text):
        if tok == "(":
            stack.append([])
        elif tok == ")":
            done = stack.pop()
            stack[-1].append(done)
        else:
            stack[-1].append(tok)
    return stack[0][0]


def dump(node, indent=0) -> str:
    """Serialise nested lists back to S-expression text."""
    if isinstance(node, tuple):
        return '"' + node[1].replace("\\", "\\\\").replace('"', '\\"') + '"'
    if isinstance(node, str):
        return node
    inner = " ".join(dump(x, indent + 1) for x in node if not isinstance(x, list) or len(x) == 0)
    children = [x for x in node if isinstance(x, list) and len(x) > 0]
    pad = "\n" + "  " * (indent + 1)
    out = "(" + inner
    for ch in children:
        out += pad + dump(ch, indent + 1)
    return out + ")"


def s(text: str):
    """Mark a value as a quoted string for dump()."""
    return ("str", text)


def find(node, head):
    """Child lists of a node with the given head."""
    return [x for x in node if isinstance(x, list) and x and x[0] == head]


def uid() -> str:
    """Random UUID string."""
    return str(uuid.uuid4())


# --- symbols ---------------------------------------------------------------------------------------
def ensure_tp_symbol() -> None:
    """Add the test point symbol to the project symbol library once (ERC checks the library link)."""
    for name, sym in (("TestPoint", tp_symbol),):
        text = SYMLIB.read_text(encoding="utf-8")
        if f'(symbol "{name}"' in text:
            continue
        end = text.rstrip().rfind(")")  # keep the generated file as it is, insert before the closing paren
        SYMLIB.write_text(text[:end] + "  " + dump(sym(), 1) + "\n)\n", encoding="utf-8")


def load_symbols():
    """Library symbols keyed by LCSC number (plus the test point symbol)."""
    ensure_tp_symbol()
    lib = parse(SYMLIB.read_text(encoding="utf-8"))
    by_lcsc = {}
    for sym in find(lib, "symbol"):
        lcsc = next((p[2][1] for p in find(sym, "property") if p[1][1] == "LCSC Part"), None)
        if lcsc:
            by_lcsc[lcsc] = sym
        if sym[1][1] == "TestPoint":
            by_lcsc[sym[1][1]] = sym
    return by_lcsc


def symbol_pins(sym):
    """Pins as {number: (x, y, angle)} in symbol coordinates (y up)."""
    pins = {}
    for sub in find(sym, "symbol"):
        for pin in find(sub, "pin"):
            at = find(pin, "at")[0]
            num = find(pin, "number")[0][1][1]
            pins[num] = (float(at[1]), float(at[2]), float(at[3]) if len(at) > 3 else 0.0)
    return pins


def embed(sym):
    """Copy a library symbol into lib_symbols with the library prefix and passive pins."""
    name = sym[1][1]
    out = ["symbol", s(f"{LIBNAME}:{name}")]
    for item in sym[2:]:
        if isinstance(item, list) and item and item[0] == "symbol":
            sub = list(item)
            for k, pin in enumerate(sub):
                if isinstance(pin, list) and pin and pin[0] == "pin":
                    sub[k] = ["pin", "passive"] + pin[2:]
            out.append(sub)
        elif isinstance(item, list) and item and item[0] == "property":
            out.append([x for x in item if not (isinstance(x, list) and x and x[0] == "id")])
        else:
            out.append(item)
    return out


def tp_symbol():
    """Minimal one-pin test point symbol (test pads have no LCSC part)."""
    return parse('''(symbol "TestPoint" (pin_names (offset 0)) (in_bom no) (on_board yes)
      (property "Reference" "TP" (at 0 3.81 0) (effects (font (size 1.27 1.27))))
      (property "Value" "TestPoint" (at 0 -3.81 0) (effects (font (size 1.27 1.27))))
      (symbol "TestPoint_0_1" (circle (center 0 1.27) (radius 0.762) (stroke (width 0) (type default)) (fill (type none))))
      (symbol "TestPoint_1_1" (pin passive line (at 0 -1.27 90) (length 1.778)
        (name "1" (effects (font (size 1.27 1.27)))) (number "1" (effects (font (size 1.27 1.27)))))))''')


def bbox(pins):
    """Bounding box of the pin positions of a symbol."""
    xs = [p[0] for p in pins.values()] or [0]
    ys = [p[1] for p in pins.values()] or [0]
    return min(xs), max(xs), min(ys), max(ys)


def snap(v: float, grid: float = 2.54) -> float:
    """Snap a coordinate to the schematic grid."""
    return round(v / grid) * grid


def build() -> None:
    """Write kicad/ir-head.kicad_sch."""
    by_lcsc = load_symbols()
    parts = {p.ref: p for p in PARTS}
    pad_net = {pad: net for net, pads in NETS.items() for pad in pads}

    lib_symbols = ["lib_symbols"]
    embedded = set()
    items = []
    y_cursor = 25.4
    label_margin = 17.78
    max_w = 380.0
    for title, refs in GROUPS:
        items.append(["text", s(title), ["exclude_from_sim", "no"], ["at", "20.32", f"{y_cursor:.2f}", "0"],
                      ["effects", ["font", ["size", "2.54", "2.54"], ["bold", "yes"]], ["justify", "left"]],
                      ["uuid", s(uid())]])
        y_cursor += 7.62
        x_cursor, row_h = 20.32, 0.0
        for ref in refs:
            part = parts[ref]
            sym = by_lcsc[part.lib_code or "TestPoint"]
            name = sym[1][1]
            if name not in embedded:
                lib_symbols.append(embed(sym))
                embedded.add(name)
            pins = symbol_pins(sym)
            x0, x1, y0, y1 = bbox(pins)
            w = (x1 - x0) + 2 * label_margin
            h = (y1 - y0) + 12.7
            if x_cursor + w > max_w:
                x_cursor, y_cursor, row_h = 20.32, y_cursor + row_h, 0.0
            sx = snap(x_cursor + label_margin - x0)
            sy = snap(y_cursor + 5.08 + y1)
            footprint = f"{LIBNAME}:{part.footprint}"
            inst = ["symbol", ["lib_id", s(f"{LIBNAME}:{name}")], ["at", f"{sx:.2f}", f"{sy:.2f}", "0"],
                    ["unit", "1"], ["exclude_from_sim", "no"], ["in_bom", "yes"], ["on_board", "yes"],
                    ["dnp", "no"], ["uuid", s(uid())]]
            if part.mount == "TP":  # bare pad, nothing assembled
                inst[inst.index(["in_bom", "yes"])] = ["in_bom", "no"]
            for key, val, dy, hide in (("Reference", ref, -(y1 - y0) / 2 - 2.54, False),
                                       ("Value", part.value, (y1 - y0) / 2 + 2.54, False),
                                       ("Footprint", footprint, 0, True), ("LCSC Part", part.lcsc, 0, True)):
                eff = ["effects", ["font", ["size", "1.27", "1.27"]]] + ([["hide", "yes"]] if hide else [])
                inst.append(["property", s(key), s(val), ["at", f"{sx:.2f}", f"{sy + dy:.2f}", "0"], eff])
            for num in pins:
                inst.append(["pin", s(num), ["uuid", s(uid())]])
            inst.append(["instances", ["project", s(NAME),
                                       ["path", s(f"/{ROOT_UUID}"), ["reference", s(ref)], ["unit", "1"]]]])
            items.append(inst)
            for num, (px, py, ang) in pins.items():
                cx, cy = sx + px, sy - py
                net = pad_net.get((ref, num))
                if net is None:
                    items.append(["no_connect", ["at", f"{cx:.2f}", f"{cy:.2f}"], ["uuid", s(uid())]])
                    continue
                lab_ang = (ang + 180) % 360
                justify = "right" if lab_ang == 180 else "left"
                items.append(["global_label", s(net), ["shape", "passive"],
                              ["at", f"{cx:.2f}", f"{cy:.2f}", f"{lab_ang:g}"],
                              ["effects", ["font", ["size", "1.27", "1.27"]], ["justify", justify]],
                              ["uuid", s(uid())]])
            x_cursor += w
            row_h = max(row_h, h)
        y_cursor += row_h + 7.62

    sch = ["kicad_sch", ["version", "20250114"], ["generator", s("ir_head_make_schematic")],
           ["generator_version", s("10.0")], ["uuid", s(ROOT_UUID)], ["paper", s("A3")],
           ["title_block", ["title", s(TITLE)], ["date", s("2026-12-02")], ["rev", s("1.0")],
            ["comment", "1", s(COMMENT)],
            ["comment", "2", s("Generated from scripts/netlist.py, do not edit by hand")]],
           lib_symbols] + items + [["sheet_instances", ["path", s("/"), ["page", s("1")]]],
                                   ["embedded_fonts", "no"]]
    out = KICAD / f"{NAME}.kicad_sch"
    out.write_text(dump(sch) + "\n", encoding="utf-8")
    print(f"written {out.name}: {len(parts)} symbols, {len(NETS)} nets, height {y_cursor:.0f} mm")


def main() -> None:
    """Command line entry point."""
    build()


if __name__ == "__main__":
    main()
