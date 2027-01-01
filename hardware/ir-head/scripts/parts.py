"""Single source of truth for all parts of the IR reading head (one board, "keyhole" outline).

The board sits directly on the optical port of the meter:
  bottom side (meter side): phototransistor T1 and IR LED D1, centred on the port; the ring magnet of the
                            housing surrounds them, so nothing else is mounted on the bottom
  top side:                 Volkszaehler receiver/transmitter circuit, ESP32-C6-MINI-1(U), USB-C, LDO,
                            RESET/BOOT, status LED

Outline: a disc (diameter BOARD_D) around the optics, flattened at the bottom for the USB-C receptacle,
plus a short tongue at the top that carries the module antenna beyond the disc (farthest from magnet,
optics and USB cable). See spec.md "Board shape".

Coordinates: mm, origin top-left of the bounding box, y grows downwards (KiCad convention), rotation in
degrees. "Top view" is the view onto the top side, i.e. from the user, not from the meter.

Mount types:
  SMD    assembled by JLCPCB (in the JLC BOM/CPL)
  HAND   through-hole optics, inserted from the meter side and hand-soldered on the top (generic BOM only)
  TP     bare test pad (bottom side, outside the magnet ring)

The receiver/transmitter follows the Volkszaehler "IR-Schreib-Lesekopf, TTL-Interface" (CC BY-SA 4.0); its
reference designators (T1, D1, IC1 ...) are kept, see spec.md.
LCSC numbers and stock: JLC parts API on 22.12.2026 (scripts/jlc_stock.py).
"""

import json
import math
from dataclasses import dataclass, replace
from pathlib import Path

_MAP = Path(__file__).resolve().parent.parent / "kicad" / "lib" / "footprints.json"
NAME = "ir-head"              # KiCad project name (kicad/ir-head.kicad_pro)


@dataclass(frozen=True)
class Part:
    """One placed part (position, mount type, side, footprint)."""

    ref: str
    value: str
    lcsc: str
    x: float = 0.0
    y: float = 0.0
    rot: float = 0.0
    mount: str = "SMD"
    side: str = "top"     # top | bottom (optics and test pads sit on the bottom = meter side)
    jlc_rot: float = 0.0  # extra rotation for the JLC CPL
    footprint: str = ""   # filled from FOOTPRINTS (test pads: set directly)
    lib_lcsc: str = ""    # LCSC number of the library symbol/footprint, if it differs from the ordered part

    @property
    def lib_code(self) -> str:
        """LCSC number under which symbol and footprint are stored in kicad/lib."""
        return self.lib_lcsc or self.lcsc


FOOTPRINTS: dict[str, str] = json.loads(_MAP.read_text()) if _MAP.exists() else {}
TP_FP = "TestPoint_Pad_D1.5mm"  # copied from the KiCad TestPoint library

# ---------------------------------------------------------------------------------------------------
# Module and antenna variants (same land pattern, datasheet v1.5 fig. 11-1 / 11-2, see spec.md)
# ---------------------------------------------------------------------------------------------------
MODULE_VARIANTS = {
    # name: (value, LCSC, BOM file suffix)
    "pcb-antenna": ("ESP32-C6-MINI-1-H4", "C6553337", ""),
    "ext-antenna": ("ESP32-C6-MINI-1U-H4", "C20627095", "-ext-antenna"),
}
MODULE_FP_LCSC = "C6553337"     # both variants use the MINI-1 footprint (centre pads fixed to the datasheet)
# Espressif STEP models (datasheet v1.5 section 11.1), downloaded by fetch_footprints.py, not committed.
MODULE_MODELS = {
    "pcb-antenna": ("ESP32-C6-MINI-1.step", "https://www.espressif.com/sites/default/files/3dmodel/ESP32-C6-MINI-1.STEP"),
    "ext-antenna": ("ESP32-C6-MINI-1U.step", "https://www.espressif.com/sites/default/files/3dmodel/ESP32-C6-MINI-1U.STEP"),
}
# KiCad 3D offset (x, y up, z) and rotation per model, checked in the 3D render
MODULE_MODEL_PLACEMENT = {
    "pcb-antenna": ((-6.6, -5.62, 0.0), (0.0, 0.0, 0.0)),
    "ext-antenna": ((-6.6, 1.78, -8.5), (-90.0, 0.0, 0.0)),  # the 1U model is drawn standing (Y up)
}

# ---------------------------------------------------------------------------------------------------
# Geometry
# ---------------------------------------------------------------------------------------------------
BOARD_D = 32.0                # disc diameter: magnet 26.75 mm + housing wall; IEC 62056-21 allows <= 34 mm width
BOARD_R = BOARD_D / 2
BOARD_W = BOARD_D
CX = BOARD_W / 2              # optics centre = disc centre (x)
CY = 22.0                     # optics centre (y): 5.4 mm below the module, room for the module's bottom pins
FLAT_Y = CY + 15.0            # bottom chord (flat edge) for the USB-C receptacle
BOARD_H = FLAT_Y
OPTIC_PITCH = 6.5             # IEC 62056-21:2002 fig. 2b / fig. 4: 6.5 mm +- 0.5 mm, symmetrical, horizontal
MAGNET_OD, MAGNET_ID, MAGNET_H = 26.75, 16.0, 5.0  # ring magnet as twam/IEC-62056-21-Optical-Probe (facts only)
# Bottom side: nothing but the optics inside MAGNET_OD (+0.5 mm margin); the housing puts an insulating
# floor (>= 0.4 mm) between magnet and board, the bottom copper there is GND pour with tented vias only.
MAGNET_KEEPOUT_R = MAGNET_OD / 2 + 0.5

# ESP32-C6-MINI-1 in datasheet orientation (antenna up), flush with the top edge of the tongue.
MOD_W, MOD_H, MOD_H_1U = 13.2, 16.6, 12.5
MOD_X = CX
MOD_TOP = 0.0
MOD_FP_TOP = 10.98            # EasyEDA footprint origin = pad field centre; module outline y -10.98 .. +5.62
MOD_Y = MOD_TOP + MOD_FP_TOP
MOD_BOTTOM = MOD_TOP + MOD_H
TONGUE_W = MOD_W + 2.0        # 1 mm board margin on both sides of the module
TONGUE_X0, TONGUE_X1 = CX - TONGUE_W / 2, CX + TONGUE_W / 2
# Antenna: datasheet fig. 10-1, the shield can starts 6.0 mm below the top edge; antenna area about 4.6 mm.
# Keepout: no copper on any layer from the top edge to 5.1 mm, across the full tongue width.
ANT_H = 4.6
ANT_RECT = (TONGUE_X0 - 0.5, -0.5, TONGUE_X1 + 0.5, MOD_TOP + ANT_H + 0.5)
# MINI-1U (12.5 mm long, pads aligned at the bottom edge): top edge 4.1 mm lower; U.FL centre 1.70 mm from
# the left and 1.55 mm from the top module edge (datasheet v1.5 fig. 10-2, top view = board top view)
UFL_POS = (MOD_X - MOD_W / 2 + 1.70, MOD_TOP + (MOD_H - MOD_H_1U) + 1.55)
SUPPLY_NETS = ("VBUS_USB", "+5V", "+3V3")


def _disc_y(x: float, lower: bool = False) -> float:
    dy = math.sqrt(max(BOARD_R ** 2 - (x - CX) ** 2, 0.0))
    return CY + dy if lower else CY - dy


# where the tongue meets the disc, and the ends of the flat bottom edge
TONGUE_JOIN_Y = _disc_y(TONGUE_X0)
FLAT_HALF = math.sqrt(BOARD_R ** 2 - (FLAT_Y - CY) ** 2)
CORNER_R = 1.0                # tongue corners

# Seen from the top with USB-C pointing down, the receiver T1 is on the RIGHT and the transmitter D1 on the
# LEFT. Seen into the head from the meter (IEC fig. 2a "view into reading head") that is receiver left,
# transmitter right, cable down, as the standard draws it.
_cx, _cy = CX, CY

_PARTS = [
    # --- optics (bottom side, through-hole, hand-soldered), leads along y --------------------------------
    Part("T1", "SFH 309 FA-4", "C2900255", _cx + OPTIC_PITCH / 2, _cy, 90, "HAND", "bottom"),
    Part("D1", "IR204C-A", "C2936547", _cx - OPTIC_PITCH / 2, _cy, 90, "HAND", "bottom"),
    # --- receiver (right): emitter resistor, NPN stage, collector pull-up, Schmitt trigger ----------------
    Part("R1", "13k", "C22797", 21.6, 21.4, 90),
    Part("T3", "BC817-40", "C52801", 22.0, 24.6, 0),
    Part("R4", "13k", "C22797", 25.4, 23.0, 90),
    Part("IC2", "74LVC1G17DBVR", "C19829662", 26.0, 26.4, 90),
    Part("C3", "1uF", "C15849", 28.6, 23.6, 90),
    # --- transmitter (left): buffer, PNP high-side switch, LED series resistor ---------------------------
    Part("IC1", "74LVC1G17DBVR", "C19829662", 5.2, 23.4, 90),
    Part("R5", "100k", "C25803", 5.2, 20.9, 0),        # added: TXD idle pull-up (not in Volkszaehler)
    Part("C2", "1uF", "C15849", 3.0, 26.4, 90),
    Part("R3", "13k", "C22797", 8.4, 23.0, 90),
    Part("T2", "BC807-40", "C82369", 9.8, 26.4, 0),
    Part("R2", "180R", "C22828", 12.2, 27.6, 90),
    Part("C1", "1uF", "C15849", 10.0, 19.6, 90),        # T2 emitter / LED supply
    # --- module ---------------------------------------------------------------------------------------
    Part("U1", MODULE_VARIANTS["pcb-antenna"][0], MODULE_VARIANTS["pcb-antenna"][1], MOD_X, MOD_Y, 0),
    # left shoulder: 3V3 decoupling (pin 3), EN RC (pin 8), RESET
    Part("C5", "100nF", "C14663", 8.4, 10.0, 270),
    Part("C4", "10uF", "C15850", 6.4, 12.6, 90),
    Part("R6", "10k", "C25804", 5.6, 15.6, 0),         # EN pull-up
    Part("C6", "1uF", "C15849", 8.4, 13.6, 90),         # EN RC
    Part("SW1", "RESET", "C720477", 4.4, 18.2, 0),
    # right shoulder: status LED (GPIO21, pin 27), strapping pull-ups (GPIO8/9), BOOT
    Part("R9", "1k", "C21190", 23.6, 11.4, 90),
    Part("LED1", "yellow", "C2296", 25.6, 12.4, 90),
    Part("R8", "10k", "C25804", 24.4, 16.6, 90),        # GPIO8 pull-up
    Part("R7", "10k", "C25804", 26.0, 16.6, 90),        # GPIO9 pull-up (BOOT)
    Part("SW2", "BOOT", "C720477", 28.0, 19.8, 0),
    # --- USB-C, protection, regulator (bottom of the disc) -----------------------------------------------
    Part("J1", "USB-C", "C5143397", CX, FLAT_Y - 4.0, 0),
    Part("U2", "USBLC6-2SC6", "C2687116", CX, 26.2, 0),
    Part("R10", "5.1k", "C23186", 10.0, 29.4, 180),      # CC1
    Part("R11", "5.1k", "C23186", 21.8, 28.7, 90),      # CC2
    Part("F1", "500mA PTC", "C69688", 7.2, 31.8, 90),
    Part("C7", "10uF", "C15850", 5.0, 28.6, 90),        # regulator input
    # MSKSEMI AP2112K-3.3TRG1(MS), same pinout; the Diodes original C51118 had 1 left at JLC on 22.12.2026
    Part("U3", "AP2112K-3.3", "C22365427", 24.8, 31.4, 90, lib_lcsc="C51118",
         jlc_rot=-90),  # EasyEDA draws C22365427 with pin 1 bottom right, our footprint has it bottom left
    Part("C8", "22uF", "C45783", 28.9, 27.6, 90),       # regulator output
    # --- test pads, bottom side, outside the magnet ring (below the module) --------------------------------
    Part("TP1", "IR_RX", "", 21.0, 6.9, 0, "TP", "bottom", footprint=TP_FP),
    Part("TP2", "IR_TX", "", 11.0, 6.9, 0, "TP", "bottom", footprint=TP_FP),
    Part("TP3", "+3V3", "", 13.8, 6.9, 0, "TP", "bottom", footprint=TP_FP),
    Part("TP4", "GND", "", 18.2, 6.9, 0, "TP", "bottom", footprint=TP_FP),
]

SILK: list[tuple[str, float, float, float, float, str]] = [
    # text, x, y, size, rotation, layer (F | B)
    ("RST", 2.6, 15.6, 0.7, 0, "F"), ("BOOT", 28.0, 17.6, 0.7, 0, "F"),
    ("RX", _cx + OPTIC_PITCH / 2, _cy - 2.8, 0.7, 0, "B"), ("TX", _cx - OPTIC_PITCH / 2, _cy - 2.8, 0.7, 0, "B"),
    ("RX", 21.0, 8.5, 0.7, 0, "B"), ("TX", 11.0, 8.5, 0.7, 0, "B"),
    ("3V3", 13.8, 5.2, 0.7, 0, "B"), ("GND", 18.2, 5.2, 0.7, 0, "B"),
]

ESP_PINS = {"IR_RX": 19, "IR_TX": 1, "LED": 21}   # GPIO numbers, used by the ESPHome YAML and the silkscreen


def _resolve(raw: list[Part]) -> list[Part]:
    out = []
    for p in raw:
        fp = p.footprint or FOOTPRINTS.get(MODULE_FP_LCSC if p.ref == "U1" else p.lib_code, "")
        out.append(replace(p, footprint=fp))
    return out


PARTS = _resolve(_PARTS)
NOT_ASSEMBLED = ("HAND", "TP")
ASSEMBLED = [p for p in PARTS if p.mount not in NOT_ASSEMBLED]


def parts_variant(variant: str) -> list[Part]:
    """Parts with the module of the given antenna variant (same footprint)."""
    value, lcsc, _ = MODULE_VARIANTS[variant]
    return [replace(p, value=value, lcsc=lcsc) if p.ref == "U1" else p for p in PARTS]


def outline_polygon(inset: float = 0.0, step_deg: float = 3.0) -> list[tuple[float, float]]:
    """Board outline as a polygon (clockwise in screen coordinates), optionally shrunk by `inset` mm.

    Used for zones, keepout bands, checks and mechanical.json (the Edge.Cuts outline uses true arcs).
    """
    r_disc, r_c = BOARD_R - inset, max(CORNER_R - inset, 0.05)
    x0, x1, top, flat = TONGUE_X0 + inset, TONGUE_X1 - inset, inset, FLAT_Y - inset
    join_y = CY - math.sqrt(r_disc ** 2 - (x1 - CX) ** 2)
    half = math.sqrt(r_disc ** 2 - (flat - CY) ** 2)
    pts = []
    for k in range(9):  # top-left corner
        a = math.radians(180 + 90 * k / 8)
        pts.append((x0 + r_c + r_c * math.cos(a), top + r_c + r_c * math.sin(a)))
    for k in range(9):  # top-right corner
        a = math.radians(270 + 90 * k / 8)
        pts.append((x1 - r_c + r_c * math.cos(a), top + r_c + r_c * math.sin(a)))
    a0 = math.degrees(math.atan2(join_y - CY, x1 - CX))
    a1 = math.degrees(math.atan2(flat - CY, half))
    n = max(2, int((a1 - a0) / step_deg))
    pts += [(CX + r_disc * math.cos(math.radians(a0 + (a1 - a0) * k / n)),
             CY + r_disc * math.sin(math.radians(a0 + (a1 - a0) * k / n))) for k in range(n + 1)]
    b0, b1 = 180 - a1, 180 - a0
    pts += [(CX + r_disc * math.cos(math.radians(b0 + (b1 - b0) * k / n)),
             CY + r_disc * math.sin(math.radians(b0 + (b1 - b0) * k / n))) for k in range(n + 1)]
    return pts


def inside_outline(x: float, y: float, margin: float = 0.0) -> bool:
    """True if (x, y) lies inside the board with at least `margin` to the edge (approximate for the corners)."""
    in_disc = math.hypot(x - CX, y - CY) <= BOARD_R - margin and y <= FLAT_Y - margin
    in_tongue = TONGUE_X0 + margin <= x <= TONGUE_X1 - margin and margin <= y <= TONGUE_JOIN_Y + 1.0
    return in_disc or in_tongue
