#!/usr/bin/env python3
"""Autoroute the board with Freerouting and import the result (run with KiCad's bundled Python).

Usage: route.py <freerouting.jar> [max_passes]

Reads kicad/ir-head.dsn (from build_pcb.py), writes kicad/ir-head.ses, imports it into
kicad/ir-head.kicad_pcb, adds ground stitching, refills the zones and saves the board.
Adapted from the eBUS-C6 v2 hardware (same author).
"""

import subprocess
import sys
from pathlib import Path

import pcbnew

HW = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HW))
from scripts.parts import NAME, SUPPLY_NETS  # noqa: E402

KICAD = HW / "kicad"
STEP = 2.0          # stitching grid (mm)
VIA_D, VIA_DRILL = 0.6, 0.3
CLEAR = 0.35        # clearance of a stitching via to any foreign object (mm)


def stitch_fragments(board) -> int:
    """Second pass: one via per filled zone fragment that has none yet (fine 0.2 mm search)."""
    count = 0
    for z in board.Zones():
        if z.GetIsRuleArea():
            continue
        name = z.GetNetname()
        others = [o for o in board.Zones() if o.GetNetname() == name and not o.GetIsRuleArea()]
        for layer, other_layer in ((pcbnew.F_Cu, pcbnew.B_Cu), (pcbnew.B_Cu, pcbnew.F_Cu)):
            if not z.IsOnLayer(layer):
                continue
            poly = z.GetFilledPolysList(layer)
            for i in range(poly.OutlineCount()):
                vias = [t for t in board.GetTracks() if t.GetClass() == "PCB_VIA" and t.GetNetname() == name]
                if any(poly.Contains(v.GetPosition(), i) for v in vias):
                    continue
                bb = poly.Outline(i).BBox()
                step = pcbnew.FromMM(0.2)
                done = False
                yy = bb.GetY()
                while yy <= bb.GetBottom() and not done:
                    xx = bb.GetX()
                    while xx <= bb.GetRight() and not done:
                        c = pcbnew.VECTOR2I(xx, yy)
                        if poly.Contains(c, i) and any(o.IsOnLayer(other_layer) and o.HitTestFilledArea(other_layer, c) for o in others) \
                                and place_via(board, name, c):
                            count += 1
                            done = True
                        xx += step
                    yy += step
    return count


def fanout_fragments(board) -> int:
    """Third pass: for a via-free top-layer fragment, route its ground pad to a nearby via (B.Cu fill)."""
    import math

    count = 0
    for z in board.Zones():
        if z.GetIsRuleArea():
            continue
        name = z.GetNetname()
        others = [o for o in board.Zones() if o.GetNetname() == name and not o.GetIsRuleArea()]
        if not z.IsOnLayer(pcbnew.F_Cu):
            continue
        poly = z.GetFilledPolysList(pcbnew.F_Cu)
        for i in range(poly.OutlineCount()):
            vias = [t for t in board.GetTracks() if t.GetClass() == "PCB_VIA" and t.GetNetname() == name]
            if any(poly.Contains(v.GetPosition(), i) for v in vias):
                continue
            pads = [pad for fp in board.GetFootprints() for pad in fp.Pads()
                    if pad.GetNetname() == name and pad.IsOnLayer(pcbnew.F_Cu) and poly.Contains(pad.GetPosition(), i)]
            done = False
            for pad in pads:
                pc = pad.GetPosition()
                for r in (1.0, 1.3, 1.6, 2.0, 2.5):
                    for deg in range(0, 360, 20):
                        c = pcbnew.VECTOR2I(pc.x + pcbnew.FromMM(r * math.cos(math.radians(deg))),
                                            pc.y + pcbnew.FromMM(r * math.sin(math.radians(deg))))
                        if not any(o.IsOnLayer(pcbnew.B_Cu) and o.HitTestFilledArea(pcbnew.B_Cu, c) for o in others):
                            continue
                        if not segment_clear(board, name, pc, c, 0.25, 0.2):
                            continue
                        if place_via(board, name, c):
                            t = pcbnew.PCB_TRACK(board)
                            t.SetStart(pc)
                            t.SetEnd(c)
                            t.SetWidth(pcbnew.FromMM(0.25))
                            t.SetLayer(pcbnew.F_Cu)
                            t.SetNet(board.FindNet(name))
                            board.Add(t)
                            t.thisown = 0
                            count += 1
                            done = True
                            break
                    if done:
                        break
                if done:
                    break
    return count


def segment_clear(board, net_name: str, a, b, width: float, clear: float, layer=None) -> bool:
    """True if a segment a-b on the layer (default F.Cu) does not collide with copper of other nets or keepouts."""
    layer = pcbnew.F_Cu if layer is None else layer
    seg = pcbnew.SHAPE_SEGMENT(a, b, pcbnew.FromMM(width))
    gap = pcbnew.FromMM(clear)
    for z in board.Zones():  # never through keepouts (antenna, isolation gap, mounting holes)
        if z.GetIsRuleArea() and z.Outline().Collide(seg, 0):
            return False
    items = [pad for fp in board.GetFootprints() for pad in fp.Pads()] + list(board.GetTracks())
    for item in items:
        if item.GetNetname() == net_name:
            continue
        if item.IsOnLayer(layer) and item.GetEffectiveShape(layer).Collide(seg, gap):
            return False
    return True


def ground_groups(board, net: str) -> list[list]:
    """Connected groups of zone fill fragments (layer, poly, index) of a net, largest group first.

    Fragments are joined through vias, tracks and pads of the net (union-find on geometric contact).
    """
    layers = (pcbnew.F_Cu, pcbnew.B_Cu)
    parent: dict = {}

    def find(a):
        parent.setdefault(a, a)
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    def union(a, b):
        parent[find(a)] = find(b)

    frags = []
    for zi, z in enumerate(board.Zones()):
        if z.GetIsRuleArea() or z.GetNetname() != net:
            continue
        for layer in layers:
            if not z.IsOnLayer(layer):
                continue
            poly = z.GetFilledPolysList(layer)
            for i in range(poly.OutlineCount()):
                key = ("Z", zi, layer, i)
                find(key)
                frags.append((key, layer, poly, i))
    items = [(("T", k), tr) for k, tr in enumerate(board.GetTracks()) if tr.GetNetname() == net]
    items += [(("P", k), pad) for k, pad in enumerate(pad for fp in board.GetFootprints() for pad in fp.Pads())
              if pad.GetNetname() == net]
    for key, it in items:
        find(key)
        pts = [it.GetStart(), it.GetEnd()] if it.GetClass() == "PCB_TRACK" else [it.GetPosition()]
        for fkey, layer, poly, i in frags:
            if it.IsOnLayer(layer) and any(poly.Contains(pt, i) for pt in pts):
                union(key, fkey)
    for n, (ka, a) in enumerate(items):
        for kb, b in items[n + 1:]:
            if any(a.IsOnLayer(lay) and b.IsOnLayer(lay) and a.GetEffectiveShape(lay).Collide(b.GetEffectiveShape(lay), 0)
                   for lay in layers):
                union(ka, kb)
    groups: dict = {}
    for fkey, layer, poly, i in frags:
        groups.setdefault(find(fkey), []).append((layer, poly, i))
    return sorted(groups.values(), key=lambda g: -sum(pl.Outline(i).Area() for _, pl, i in g))


def _add_track(board, net: str, a, b, layer, width: float = 0.3) -> None:
    t = pcbnew.PCB_TRACK(board)
    t.SetStart(a)
    t.SetEnd(b)
    t.SetWidth(pcbnew.FromMM(width))
    t.SetLayer(layer)
    t.SetNet(board.FindNet(net))
    board.Add(t)
    t.thisown = 0


def bridge_islands(board, nets=("GND",), reach: float = 8.0) -> int:
    """Join isolated ground pour groups to the main pour with the shortest clear 0.3 mm track.

    Per island fragment point (0.3 mm grid): a straight track on the same layer to the main pour, or a via at
    the point plus a track on the other layer. Repeats until no island is left or nothing helps.
    """
    added = 0
    filler = pcbnew.ZONE_FILLER(board)
    for _ in range(6):
        progress = False
        for net in nets:
            groups = ground_groups(board, net)
            for island in groups[1:]:
                if _try_bridge(board, net, island, groups[0], reach):
                    added += 1
                    progress = True
                    filler.Fill(board.Zones())
                    break  # groups changed, recompute
        if not progress:
            break
    return added


def _try_bridge(board, net, island, main, reach) -> bool:
    """Collect all bridge candidates (cheapest first) and place the first one that is clear."""
    import math

    cands = []
    for layer, poly, i in island:
        bb = poly.Outline(i).BBox()
        step = pcbnew.FromMM(0.3)
        y = bb.GetY()
        while y <= bb.GetBottom():
            x = bb.GetX()
            while x <= bb.GetRight():
                p0 = pcbnew.VECTOR2I(x, y)
                if poly.Contains(p0, i):
                    for deg in range(0, 360, 10):
                        for r10 in range(5, int(reach * 10) + 1, 3):
                            r = r10 / 10
                            q = pcbnew.VECTOR2I(p0.x + pcbnew.FromMM(r * math.cos(math.radians(deg))),
                                                p0.y + pcbnew.FromMM(r * math.sin(math.radians(deg))))
                            hit = [ml for ml, mpoly, mi in main if mpoly.Contains(q, mi)]
                            if hit:
                                if layer in hit:
                                    cands.append((r, p0, q, layer, False))
                                else:
                                    cands.append((r + 1.0, p0, q, hit[0], True))
                                break
                x += step
            y += step
    cands.sort(key=lambda c: c[0])
    for _, p0, q, layer, via in cands[:4000]:
        if not segment_clear(board, net, p0, q, 0.3, 0.2, layer):
            continue
        if via and not place_via(board, net, p0):
            continue
        _add_track(board, net, p0, q, layer)
        return True
    return False


def _hole(item) -> int:
    """Drill diameter of a via or a pad with a hole (internal units), else 0."""
    if item.GetClass() == "PCB_VIA":
        return item.GetDrillValue()  # GetDrill() is -1 for vias using the netclass drill (SES import)
    if item.GetClass() in ("PAD", "PCB_PAD") and item.HasHole():
        return item.GetDrillSizeX()
    return 0


def _dist(a, b) -> float:
    """Distance between board items or VECTOR2I points (pad positions can come back as untyped SWIG objects)."""
    import math

    def xy(o):
        return (o.x, o.y) if hasattr(o, "x") else (o.GetX(), o.GetY())

    (ax, ay), (bx, by) = xy(a), xy(b)
    return math.hypot(ax - bx, ay - by)


def place_via(board, net_name: str, center, via_d: float = 0.5, clear: float = 0.2) -> bool:
    """Small via (0.5/0.3 mm, 0.2 mm clearance) for zone fragments too small for the grid vias."""
    probe = pcbnew.SHAPE_CIRCLE(center, pcbnew.FromMM(via_d / 2))
    gap = pcbnew.FromMM(clear)
    for z in board.Zones():  # never into keepouts (antenna, isolation gap)
        if z.GetIsRuleArea() and z.Outline().Collide(center, pcbnew.FromMM(via_d / 2)):
            return False
    items = [pad for fp in board.GetFootprints() for pad in fp.Pads()] + list(board.GetTracks())
    for item in items:
        for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
            if item.IsOnLayer(layer) and item.GetEffectiveShape(layer).Collide(probe, gap):
                return False
        # hole to hole >= 0.5 mm (DRC rule min_hole_to_hole), also against vias and holes of other nets
        hole = _hole(item)
        if hole and _dist(item, center) < (hole + pcbnew.FromMM(VIA_DRILL)) / 2 + pcbnew.FromMM(0.5):
            return False
    via = pcbnew.PCB_VIA(board)
    via.SetPosition(center)
    via.SetWidth(pcbnew.FromMM(via_d))
    via.SetDrill(pcbnew.FromMM(VIA_DRILL))
    via.SetNet(board.FindNet(net_name))
    board.Add(via)
    via.thisown = 0
    return True


def stitch(board, net_name: str, y0: float, y1: float, x1: float) -> int:
    """Place ground stitching vias on a grid where both layers are filled with the given net."""
    net = board.FindNet(net_name)
    zones = [z for z in board.Zones() if z.GetNetname() == net_name]
    obstacles = []
    for fp in board.GetFootprints():
        obstacles += list(fp.Pads())
    obstacles += list(board.GetTracks())
    keepouts = [z for z in board.Zones() if z.GetIsRuleArea()]
    count = 0
    y = y0 + 1.5
    while y < y1 - 1.0:
        x = 1.5
        while x < x1 - 1.0:
            center = pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y))
            filled = all(any(z.IsOnLayer(layer) and z.HitTestFilledArea(layer, center) for z in zones)
                         for layer in (pcbnew.F_Cu, pcbnew.B_Cu))
            if filled and any(k.Outline().Collide(center, pcbnew.FromMM(VIA_D / 2 + 0.2)) for k in keepouts):
                filled = False
            if filled:
                probe = pcbnew.SHAPE_CIRCLE(center, pcbnew.FromMM(VIA_D / 2))
                gap = pcbnew.FromMM(CLEAR)
                hit = False
                for item in obstacles:
                    for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
                        if item.IsOnLayer(layer) and item.GetEffectiveShape(layer).Collide(probe, gap):
                            hit = True
                            break
                    if hit:
                        break
                if not hit:
                    via = pcbnew.PCB_VIA(board)
                    via.SetPosition(center)
                    via.SetWidth(pcbnew.FromMM(VIA_D))
                    via.SetDrill(pcbnew.FromMM(VIA_DRILL))
                    via.SetNet(net)
                    board.Add(via)
                    via.thisown = 0
                    obstacles.append(via)
                    count += 1
            x += STEP
        y += STEP
    return count


def widen_power(board, nets=SUPPLY_NETS, width: float = 0.5) -> int:
    """Freerouting necks power tracks down near pads; widen every such segment where clearance allows."""
    gap = pcbnew.FromMM(0.2)
    items = [pad for fp in board.GetFootprints() for pad in fp.Pads()] + list(board.GetTracks())
    count = 0
    for t in board.GetTracks():
        if t.GetClass() != "PCB_TRACK" or t.GetNetname() not in nets or t.GetWidth() >= pcbnew.FromMM(width):
            continue
        layer = t.GetLayer()
        seg = pcbnew.SHAPE_SEGMENT(t.GetStart(), t.GetEnd(), pcbnew.FromMM(width))
        if any(i.GetNetname() != t.GetNetname() and i.IsOnLayer(layer)
               and i.GetEffectiveShape(layer).Collide(seg, gap) for i in items):
            continue
        t.SetWidth(pcbnew.FromMM(width))
        count += 1
    return count


def drop_close_ground_vias(board, min_gap: float = 0.5) -> int:
    """Remove GND vias whose hole is closer than min_gap to another hole, plus their stub tracks.

    Freerouting ignores the hole-to-hole rule and may set a signal via next to a pre-placed ground-pad via;
    the later stitching passes reconnect the ground pad.
    """
    # Collect first, remove afterwards: removing board items while SWIG proxies of them are still
    # being compared crashes pcbnew's Python bindings.
    vias = [t for t in board.GetTracks() if t.GetClass() == "PCB_VIA"]
    pads = [pad for fp in board.GetFootprints() for pad in fp.Pads() if pad.HasHole()]
    gone: set[int] = set()
    doomed = []
    for i, v in enumerate(vias):
        if v.GetNetname() != "GND":
            continue
        others = [h for j, h in enumerate(vias) if j != i and j not in gone and h.GetNetname() != "GND"] + pads
        if any(_dist(h, v) - (_hole(h) + _hole(v)) / 2 < pcbnew.FromMM(min_gap) for h in others):
            gone.add(i)
            doomed.append(v)
    ends = {(v.GetPosition().x, v.GetPosition().y) for v in doomed}
    stubs = [t for t in board.GetTracks() if t.GetClass() == "PCB_TRACK" and t.GetNetname() == "GND" and
             ({(t.GetStart().x, t.GetStart().y), (t.GetEnd().x, t.GetEnd().y)} & ends)]
    for item in stubs + doomed:
        board.Remove(item)
        _REMOVED.append(item)  # keep the proxies alive; pcbnew does not take them back
    for v in doomed:
        print(f"  dropped GND via at ({pcbnew.ToMM(v.GetPosition().x):.2f}, {pcbnew.ToMM(v.GetPosition().y):.2f})")
    board.BuildConnectivity()
    return len(doomed)


_REMOVED: list = []


def remove_dangling(board) -> int:
    """Remove Freerouting leftovers: signal vias and track stubs that connect to nothing on one side.

    Repeats until stable (removing a stub can leave another one). GND vias stay: they connect the pours.
    """
    removed = 0
    for _ in range(10):
        board.BuildConnectivity()
        conn = board.GetConnectivity()
        dead = [t for t in board.GetTracks() if t.GetNetname() != "GND" and conn.TestTrackEndpointDangling(t, False)]
        dead += [v for v in board.GetTracks() if v.GetClass() == "PCB_VIA" and v.GetNetname() != "GND"
                 and len(conn.GetConnectedItems(v)) < 2]
        if not dead:
            break
        for item in set(dead):
            board.Remove(item)
            removed += 1
    return removed


def route_once(jar: str, passes: str) -> tuple[int, int]:
    """One Freerouting run on the unrouted board; returns (unrouted connections, isolated ground groups)."""
    pcb, dsn, ses = (KICAD / f"{NAME}.{ext}" for ext in ("kicad_pcb", "dsn", "ses"))
    ses.unlink(missing_ok=True)
    cmd = ["java", "-jar", jar, "-de", str(dsn), "-do", str(ses), "-mp", passes, "--gui.enabled=false"]
    res = subprocess.run(cmd, capture_output=True, text=True)
    tail = [line for line in (res.stdout + res.stderr).splitlines() if "INFO" in line]
    print("\n".join(tail[-2:]))
    if not ses.exists():
        raise SystemExit("Freerouting produced no session file")
    board = pcbnew.LoadBoard(str(UNROUTED))
    if not pcbnew.ImportSpecctraSES(board, str(ses)):
        raise SystemExit("SES import failed")
    print(f"dangling items removed: {remove_dangling(board)}")
    print(f"widened supply segments: {widen_power(board)}")
    print(f"ground vias dropped (hole spacing): {drop_close_ground_vias(board)}")
    filler = pcbnew.ZONE_FILLER(board)
    filler.Fill(board.Zones())
    bb = board.GetBoardEdgesBoundingBox()
    added = stitch(board, "GND", 0.0, pcbnew.ToMM(bb.GetBottom()), pcbnew.ToMM(bb.GetRight()))
    filler.Fill(board.Zones())
    added += stitch_fragments(board)
    filler.Fill(board.Zones())
    added += fanout_fragments(board)
    filler.Fill(board.Zones())
    print(f"stitching vias: {added}")
    bridges = bridge_islands(board)
    filler.Fill(board.Zones())
    islands = len(ground_groups(board, "GND")) - 1
    board.BuildConnectivity()
    unrouted = board.GetConnectivity().GetUnconnectedCount(False)
    print(f"island bridges: {bridges}, isolated ground groups left: {islands}, unrouted: {unrouted}")
    board.Save(str(pcb))
    tracks = [t for t in board.GetTracks() if t.GetClass() == "PCB_TRACK"]
    vias = [t for t in board.GetTracks() if t.GetClass() == "PCB_VIA"]
    print(f"imported: {len(tracks)} track segments, {len(vias)} vias")
    return unrouted, islands


UNROUTED = KICAD / "unrouted.kicad_pcb"


def main() -> int:
    """Route with retries until nothing is unrouted and the ground pour is in one piece."""
    global UNROUTED
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    jar = sys.argv[1]
    passes = sys.argv[2] if len(sys.argv) > 2 else "40"
    pcb = KICAD / f"{NAME}.kicad_pcb"
    UNROUTED = KICAD / f".{NAME}-unrouted.kicad_pcb"
    import shutil
    shutil.copy(pcb, UNROUTED)  # state from build_pcb.py, reused for every attempt
    # the copy needs the project file, otherwise pcbnew loads default rules and Save() writes them back
    unrouted_pro = UNROUTED.with_suffix(".kicad_pro")
    shutil.copy(pcb.with_suffix(".kicad_pro"), unrouted_pro)
    try:
        for attempt in range(1, 9):
            print(f"--- attempt {attempt}")
            unrouted, islands = route_once(jar, passes)
            if unrouted == 0 and islands == 0:
                return 0
        print("no complete routing found")
        return 1
    finally:
        for f in (UNROUTED, unrouted_pro, UNROUTED.with_suffix(".kicad_prl")):
            f.unlink(missing_ok=True)


if __name__ == "__main__":
    sys.exit(main())
