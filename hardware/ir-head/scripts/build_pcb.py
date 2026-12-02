#!/usr/bin/env python3
"""Build the IR reading head board with the KiCad pcbnew API (run with KiCad's bundled Python).

Usage: build_pcb.py

Creates kicad/ir-head.kicad_pcb (+ .kicad_pro) from parts.py and netlist.py: keyhole outline, footprints,
nets, ground pours, antenna keepout, edge band, silkscreen. Exports kicad/ir-head.dsn for Freerouting.
"""

import json
import math
import sys
from pathlib import Path

import pcbnew

HW = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HW))
from scripts.netlist import NETS  # noqa: E402
from scripts.parts import (  # noqa: E402
    ANT_RECT, BOARD_R, CORNER_R, CX, CY, ESP_PINS, FLAT_HALF, FLAT_Y, MAGNET_KEEPOUT_R, MOD_X, MODULE_MODEL_PLACEMENT,
    MODULE_MODELS, NAME, PARTS, SILK, SUPPLY_NETS, TONGUE_JOIN_Y, TONGUE_X0, TONGUE_X1, UFL_POS, outline_polygon)

KICAD = HW / "kicad"
LIB = KICAD / "lib" / "ir_head.pretty"
LIBNAME = "ir_head"
GND_VIA_MULTI = ("IC1", "IC2")  # multi-pin parts that also get a ground pad via (buffers)
KEEP = []  # keep SWIG proxies of board items alive


def mm(v: float) -> int:
    """Millimetres to KiCad internal units."""
    return pcbnew.FromMM(v)


def pt(x: float, y: float) -> pcbnew.VECTOR2I:
    """Point in millimetres as VECTOR2I."""
    return pcbnew.VECTOR2I(mm(x), mm(y))


def _edge(board, shape) -> None:
    shape.SetLayer(pcbnew.Edge_Cuts)
    shape.SetWidth(mm(0.1))
    board.Add(shape)


def _seg(board, a, b) -> None:
    s = pcbnew.PCB_SHAPE(board)
    s.SetShape(pcbnew.SHAPE_T_SEGMENT)
    s.SetStart(pt(*a))
    s.SetEnd(pt(*b))
    _edge(board, s)


def _arc(board, center, start, angle) -> None:
    """Arc from start around center; positive angle = clockwise on screen (y down)."""
    s = pcbnew.PCB_SHAPE(board)
    s.SetShape(pcbnew.SHAPE_T_ARC)
    s.SetCenter(pt(*center))
    s.SetStart(pt(*start))
    s.SetArcAngleAndEnd(pcbnew.EDA_ANGLE(angle, pcbnew.DEGREES_T), True)
    _edge(board, s)


def add_keyhole_outline(board) -> None:
    """Tongue (module) on top of a disc (optics) with a flat bottom edge (USB-C)."""
    r = CORNER_R
    _seg(board, (TONGUE_X0 + r, 0), (TONGUE_X1 - r, 0))
    _arc(board, (TONGUE_X1 - r, r), (TONGUE_X1 - r, 0), 90)
    _seg(board, (TONGUE_X1, r), (TONGUE_X1, TONGUE_JOIN_Y))
    a0 = math.degrees(math.atan2(TONGUE_JOIN_Y - CY, TONGUE_X1 - CX))
    a1 = math.degrees(math.atan2(FLAT_Y - CY, FLAT_HALF))
    _arc(board, (CX, CY), (TONGUE_X1, TONGUE_JOIN_Y), a1 - a0)
    _seg(board, (CX + FLAT_HALF, FLAT_Y), (CX - FLAT_HALF, FLAT_Y))
    _arc(board, (CX, CY), (CX - FLAT_HALF, FLAT_Y), a1 - a0)
    _seg(board, (TONGUE_X0, TONGUE_JOIN_Y), (TONGUE_X0, r))
    _arc(board, (TONGUE_X0 + r, r), (TONGUE_X0, r), 90)


def circle_poly(cx, cy, r, n=48):
    """Polygon approximation of a circle (n corners)."""
    return [(cx + r * math.cos(2 * math.pi * k / n), cy + r * math.sin(2 * math.pi * k / n)) for k in range(n)]


def add_zone(board, net, layers, poly, priority=0, rule_area=False, holes=(), allow_fill=False):
    """Copper pour of a net, or a rule area (keepout) when rule_area is set."""
    z = pcbnew.ZONE(board)
    ls = pcbnew.LSET()
    for layer in layers:
        ls.AddLayer(layer)
    z.SetLayerSet(ls)
    outline = z.Outline()
    outline.NewOutline()
    for x, y in poly:
        outline.Append(mm(x), mm(y))
    for hole in holes:
        outline.NewHole()
        for x, y in hole:
            outline.Append(mm(x), mm(y), 0, 0)
    if rule_area:
        z.SetIsRuleArea(True)
        z.SetDoNotAllowTracks(True)
        z.SetDoNotAllowVias(True)
        z.SetDoNotAllowZoneFills(not allow_fill)
        z.SetDoNotAllowPads(False)
        z.SetDoNotAllowFootprints(False)
    else:
        z.SetNet(net)
        z.SetAssignedPriority(priority)
        z.SetLocalClearance(mm(0.25))
        z.SetMinThickness(mm(0.25))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        z.SetThermalReliefGap(mm(0.3))
        z.SetThermalReliefSpokeWidth(mm(0.4))
    board.Add(z)
    return z


def add_text(board, text, x, y, size=1.0, layer=pcbnew.F_SilkS, rot=0.0):
    """Silkscreen or documentation text; bottom layers are mirrored."""
    t = pcbnew.PCB_TEXT(board)
    t.SetText(text)
    t.SetPosition(pt(x, y))
    t.SetLayer(layer)
    t.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size)))
    t.SetTextThickness(mm(max(0.15, size * 0.15)))
    t.SetTextAngleDegrees(rot)
    if layer in (pcbnew.B_SilkS, pcbnew.B_Fab):
        t.SetMirrored(True)
    board.Add(t)


def project(name: str) -> dict:
    """Content of the .kicad_pro file: JLCPCB design rules and net classes."""
    return {
        "meta": {"filename": f"{name}.kicad_pro", "version": 3},
        "board": {"design_settings": {
            "rules": {  # JLCPCB 2-layer capabilities with some margin
                "min_track_width": 0.127, "min_clearance": 0.1, "min_via_diameter": 0.45,
                "min_through_hole_diameter": 0.3, "min_via_annular_width": 0.075, "min_hole_to_hole": 0.5,
                "min_copper_edge_clearance": 0.3, "min_hole_clearance": 0.25, "min_text_height": 0.7,
                "min_text_thickness": 0.12, "min_silk_clearance": 0.0,
            },
        }},
        "net_settings": {
            "classes": [
                {"name": "Default", "clearance": 0.2, "track_width": 0.25, "via_diameter": 0.6, "via_drill": 0.3,
                 "priority": 2147483647},
                {"name": "Supply", "clearance": 0.2, "track_width": 0.5, "via_diameter": 0.6, "via_drill": 0.3,
                 "priority": 0},
            ],
            "netclass_patterns": [{"netclass": "Supply", "pattern": n} for n in SUPPLY_NETS],
        },
    }


def write_project(name: str) -> None:
    """Write the project file and the footprint/symbol library tables."""
    (KICAD / f"{name}.kicad_pro").write_text(json.dumps(project(name), indent=2) + "\n")
    (KICAD / "fp-lib-table").write_text(
        f'(fp_lib_table\n  (version 7)\n  (lib (name "{LIBNAME}")(type "KiCad")'
        f'(uri "${{KIPRJMOD}}/lib/{LIBNAME}.pretty")(options "")(descr "EasyEDA parts (easyeda2kicad)"))\n)\n')
    (KICAD / "sym-lib-table").write_text(
        f'(sym_lib_table\n  (version 7)\n  (lib (name "{LIBNAME}")(type "KiCad")'
        f'(uri "${{KIPRJMOD}}/lib/{LIBNAME}.kicad_sym")(options "")(descr "EasyEDA parts (easyeda2kicad)"))\n)\n')


def ground_vias(board, nets) -> int:
    """One via plus short track next to every GND pad of two-pad parts, before autorouting.

    Every ground pad then reaches the B.Cu pour no matter how the router cuts up the F.Cu pour.
    """
    from scripts.route import place_via

    count = 0
    for fp in list(board.GetFootprints()):
        pads = list(fp.Pads())
        multi = fp.GetReference() in GND_VIA_MULTI
        if (len(pads) != 2 and not multi) or fp.IsFlipped():
            continue
        for pad in pads:
            if pad.GetNetname() != "GND" or pad.HasHole():
                continue
            pc = pad.GetPosition()
            if multi:  # away from the package centre, perpendicular to the pin row
                fc = fp.GetPosition()
                axis = math.atan2(pc.y - fc.y, 0.0) if pc.y != fc.y else 0.0
            else:
                other = pads[1] if pad is pads[0] else pads[0]
                axis = math.atan2(pc.y - other.GetPosition().y, pc.x - other.GetPosition().x)
            done = False
            for off in (0, 90, -90, 45, -45, 180):
                ang = axis + math.radians(off)
                for r in (1.0, 1.25, 1.5):
                    c = pcbnew.VECTOR2I(pc.x + mm(r * math.cos(ang)), pc.y + mm(r * math.sin(ang)))
                    if place_via(board, "GND", c):
                        t = pcbnew.PCB_TRACK(board)
                        t.SetStart(pc)
                        t.SetEnd(c)
                        t.SetWidth(mm(0.3))
                        t.SetLayer(pcbnew.F_Cu)
                        t.SetNet(nets["GND"])
                        board.Add(t)
                        t.thisown = 0
                        KEEP.append(t)
                        count += 1
                        done = True
                        break
                if done:
                    break
    return count


def setup_rules(board) -> None:
    """Design rules and net classes on the board object (mirrors project())."""
    ds = board.GetDesignSettings()
    ds.SetCopperLayerCount(2)
    ds.m_TrackMinWidth = mm(0.127)
    ds.m_MinClearance = mm(0.2)
    ds.m_ViasMinSize = mm(0.45)
    ds.m_MinThroughDrill = mm(0.3)
    ds.m_HoleToHoleMin = mm(0.5)
    ds.m_CopperEdgeClearance = mm(0.3)
    nc = ds.m_NetSettings.GetDefaultNetclass()
    nc.SetTrackWidth(mm(0.25))
    nc.SetClearance(mm(0.2))
    nc.SetViaDiameter(mm(0.6))
    nc.SetViaDrill(mm(0.3))
    supply = pcbnew.NETCLASS("Supply")
    supply.SetTrackWidth(mm(0.5))
    supply.SetClearance(mm(0.2))
    supply.SetViaDiameter(mm(0.6))
    supply.SetViaDrill(mm(0.3))
    supply.thisown = 0
    ds.m_NetSettings.SetNetclass("Supply", supply)
    for name in SUPPLY_NETS:
        ds.m_NetSettings.SetNetclassPatternAssignment(name, "Supply")


def module_model(variant: str) -> pcbnew.FP_3DMODEL:
    """3D model entry of the module for the given antenna variant."""
    model = pcbnew.FP_3DMODEL()
    model.m_Filename = "${KIPRJMOD}/lib/ir_head.3dshapes/" + MODULE_MODELS[variant][0]
    offset, rot = MODULE_MODEL_PLACEMENT[variant]
    model.m_Offset = pcbnew.VECTOR3D(*offset)
    model.m_Rotation = pcbnew.VECTOR3D(*rot)
    return model


def place_footprints(board, nets) -> None:
    """Load, place and connect every footprint from parts.py / netlist.py."""
    pad_net = {pad: net for net, pads in NETS.items() for pad in pads}
    for p in PARTS:
        fp = pcbnew.FootprintLoad(str(LIB), p.footprint)
        if fp is None:
            raise SystemExit(f"footprint not found: {p.footprint}")
        fp.SetReference(p.ref)
        fp.SetValue(p.value)
        fp.SetPosition(pt(p.x, p.y))
        fp.SetOrientationDegrees(p.rot)
        fp.SetField("LCSC Part", p.lcsc)  # the shared library footprint carries the last fetched number
        ref = fp.Reference()
        ref.SetTextSize(pcbnew.VECTOR2I(mm(0.7), mm(0.7)))
        ref.SetTextThickness(mm(0.12))
        ref.SetVisible(False)  # dense boards: refs go to the assembly drawing, not the silkscreen
        fp.Value().SetVisible(False)
        if p.mount in ("TP", "HAND"):
            fp.SetExcludedFromBOM(p.mount != "HAND")  # HAND parts stay in the generic BOM
            fp.SetExcludedFromPosFiles(True)
        if p.ref == "J1":
            fp.SetLocalClearance(mm(0.1))  # 0.5 mm pitch USB-C pads
        if p.ref == "U1":
            fp.Models().clear()
            fp.Models().push_back(module_model("pcb-antenna"))
        board.Add(fp)
        fp.thisown = 0
        KEEP.append(fp)
        if p.side == "bottom":
            fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
        for pad in fp.Pads():
            num = pad.GetNumber()
            if (p.ref, num) in pad_net:
                pad.SetNet(nets[pad_net[(p.ref, num)]])
            elif p.ref == "U1" and num == "":
                # thermal vias of the module ground pad: no paste in the holes, tented below
                pad.SetNet(nets["GND"])
                ls = pcbnew.LSET()
                for layer in (pcbnew.F_Cu, pcbnew.B_Cu, pcbnew.F_Mask):
                    ls.AddLayer(layer)
                pad.SetLayerSet(ls)
            elif p.ref == "J1" and num == "":
                pad.SetAttribute(pcbnew.PAD_ATTRIB_NPTH)  # USB-C locating pegs
                pad.SetLayerSet(pad.UnplatedHoleMask())


def set_metadata(board) -> None:
    """Library links of the footprints; mounting holes are board-only."""
    for fp in board.GetFootprints():
        ref = fp.GetReference()
        if ref.startswith("H") and ref[1:].isdigit():
            fp.SetBoardOnly(True)
            fp.SetExcludedFromBOM(True)
            fp.SetExcludedFromPosFiles(True)
        else:
            fp.SetFPID(pcbnew.LIB_ID(LIBNAME, fp.GetFPID().GetLibItemName().wx_str()))


def build(board, nets) -> None:
    """Outline, pours, keepouts, ground vias and silkscreen."""
    add_keyhole_outline(board)
    both = (pcbnew.F_Cu, pcbnew.B_Cu)
    # GND pour on both layers over the whole board (bottom: under the magnet only behind the housing's
    # insulating floor, vias are tented)
    add_zone(board, nets["GND"], both, outline_polygon(0.5))
    ax0, ay0, ax1, ay1 = ANT_RECT
    add_zone(board, None, both, [(ax0, ay0), (ax1, ay0), (ax1, ay1), (ax0, ay1)], rule_area=True)
    # 0.45 mm band along the edge without tracks (Freerouting only keeps the netclass clearance to the
    # outline, the DRC wants 0.3 mm to copper); the GND pour may fill it up to its own inset
    big = [(-5, -5), (BOARD_R * 2 + 5, -5), (BOARD_R * 2 + 5, FLAT_Y + 5), (-5, FLAT_Y + 5)]
    add_zone(board, None, both, big, rule_area=True, holes=[outline_polygon(0.45)[::-1]], allow_fill=True)
    print(f"ground pad vias: {ground_vias(board, nets)}")
    for text, x, y, size, rot, side in SILK:
        add_text(board, text, x, y, size, pcbnew.F_SilkS if side == "F" else pcbnew.B_SilkS, rot)
    # documentation layer: antenna keepout, U.FL of the MINI-1U, magnet ring
    add_text(board, "ANTENNA KEEPOUT", MOD_X, ay1 - 1.0, 0.7, pcbnew.Cmts_User)
    add_text(board, "U.FL (1U)", UFL_POS[0] + 2.4, UFL_POS[1], 0.6, pcbnew.Cmts_User)
    for rad in (MAGNET_KEEPOUT_R - 0.5, 8.0):
        c = pcbnew.PCB_SHAPE(board)
        c.SetShape(pcbnew.SHAPE_T_CIRCLE)
        c.SetCenter(pt(CX, CY))
        c.SetEnd(pt(CX + rad, CY))
        c.SetLayer(pcbnew.B_Fab)
        c.SetWidth(mm(0.1))
        board.Add(c)
    add_text(board, "magnet", CX, CY + 10.6, 0.7, pcbnew.B_Fab)
    # bottom silkscreen (meter side, inside the magnet bore / below the tongue)
    add_text(board, "IR head v1.0", CX, CY - 5.4, 0.7, pcbnew.B_SilkS)
    add_text(board, "CC BY-SA 4.0", CX, CY + 5.4, 0.7, pcbnew.B_SilkS)
    add_text(board, f"RX=IO{ESP_PINS['IR_RX']} TX=IO{ESP_PINS['IR_TX']} LED=IO{ESP_PINS['LED']}", CX, 9.6, 0.7,
             pcbnew.B_SilkS)


def main() -> None:
    """Build the board, fill the zones, save it and export the DSN."""
    write_project(NAME)
    board = pcbnew.BOARD()
    setup_rules(board)
    nets = {}
    for net in NETS:
        ni = pcbnew.NETINFO_ITEM(board, net)
        board.Add(ni)
        nets[net] = ni
    place_footprints(board, nets)
    build(board, nets)
    set_metadata(board)
    pcb = KICAD / f"{NAME}.kicad_pcb"
    board.Save(str(pcb))
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    board.Save(str(pcb))
    dsn = KICAD / f"{NAME}.dsn"
    if not pcbnew.ExportSpecctraDSN(board, str(dsn)):
        raise SystemExit("DSN export failed")
    print(f"saved {pcb.name}, {dsn.name}; footprints: {len(PARTS)}, nets: {len(NETS)}")


if __name__ == "__main__":
    main()
