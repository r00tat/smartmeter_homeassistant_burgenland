# /// script
# requires-python = ">=3.11,<3.15"
# dependencies = ["build123d>=0.10", "matplotlib", "numpy"]
# ///
"""Headless preview renders of the enclosure (matplotlib, no OpenGL needed).

``uv run --python 3.13 hardware/ir-head/enclosure/render.py`` writes ``images/*.png``. The board is
a simplified stand-in (outline, module, USB-C, optics), so the renders work without the
git-ignored board STEP files.
"""

from __future__ import annotations

from pathlib import Path
import sys

import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.collections import PolyCollection  # noqa: E402
from mpl_toolkits.mplot3d.art3d import Poly3DCollection  # noqa: E402
import numpy as np  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build123d import Box, Pos  # noqa: E402

import enclosure as enc  # noqa: E402

IMG_DIR = Path(__file__).resolve().parent / "images"
LIGHT = np.array([0.4, -0.5, 0.8])
LIGHT = LIGHT / np.linalg.norm(LIGHT)

COLORS = {
    "base": (0.85, 0.55, 0.20),
    "spacer": (0.95, 0.85, 0.30),
    "magnet": (0.60, 0.62, 0.66),
    "board": (0.10, 0.45, 0.20),
    "parts": (0.75, 0.75, 0.78),
    "optics": (0.30, 0.30, 0.35),
    "cover": (0.25, 0.50, 0.80),
    "cover-ext-antenna": (0.25, 0.50, 0.80),
}


def board_standin(p: enc.Params = enc.DEFAULT, ext: bool = False):
    """Simplified board: outline, module, USB-C receptacle, switches."""
    board = enc.prism(enc.board_outline(p), 0.0, p.board_t)
    y0 = -16.6
    y1 = -4.1 if ext else 0.0
    parts = enc.box(9.4, y0, p.board_t, 22.6, y1, p.board_t + 2.4)
    parts += enc.box(p.usb_x[0], p.usb_y[0], p.board_t, p.usb_x[1], p.usb_y[1], p.usb_top_z)
    for x, y in (p.reset_xy, p.boot_xy):
        parts += Pos(x, y, p.board_t + 1.0) * Box(3.9, 2.9, 2.0)
    optics = None
    for _n, dx, body_len, _f in p.optics:
        x, y = p.optic_xy(dx)
        c = enc.cyl(x, y, 3.0, -body_len, 0.0)
        optics = c if optics is None else optics + c
    return board, parts, optics


def mesh(shape, tol: float = 0.08):
    """Triangles of a shape as an (n, 3, 3) array."""
    verts, tris = shape.tessellate(tol, 0.3)
    v = np.array([(q.X, q.Y, q.Z) for q in verts])
    return subdivide(v[np.array(tris)])


def subdivide(tri, max_edge: float = 1.5, rounds: int = 6):
    """Split long, thin triangles so that matplotlib's per-triangle depth sort looks right."""
    for _ in range(rounds):
        edge = np.max(np.linalg.norm(tri - np.roll(tri, 1, axis=1), axis=2), axis=1)
        big = edge > max_edge
        if not big.any():
            break
        t = tri[big]
        a, b, c = t[:, 0], t[:, 1], t[:, 2]
        ab, bc, ca = (a + b) / 2, (b + c) / 2, (c + a) / 2
        parts = [np.stack(q, axis=1) for q in ((a, ab, ca), (ab, b, bc), (ca, bc, c), (ab, bc, ca))]
        tri = np.concatenate([tri[~big], *parts])
    return tri


def shaded(shape, color, dz: float = 0.0):
    """Triangles and lit face colours of one shape."""
    tri = mesh(shape)
    tri[:, :, 2] += dz
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    norm = np.linalg.norm(n, axis=1, keepdims=True)
    norm[norm == 0] = 1
    shade = 0.35 + 0.65 * np.clip((n / norm) @ LIGHT, 0, 1)
    return tri, np.clip(np.outer(shade, color), 0, 1)


def render(scene, path: Path, title: str, elev: float = 28, azim: float = -60, size: float = 7):
    """Render all shapes of a scene in one collection, so matplotlib depth-sorts them together."""
    fig = plt.figure(figsize=(size, size), dpi=110)
    ax = fig.add_subplot(projection="3d")
    tris, cols = zip(*(shaded(shape, COLORS[key], dz) for key, shape, dz in scene), strict=True)
    tri, col = np.concatenate(tris), np.concatenate(cols)
    ax.add_collection3d(Poly3DCollection(tri, facecolors=col, edgecolors="none"))
    pts = tri.reshape(-1, 3)
    lo, hi = pts.min(axis=0), pts.max(axis=0)
    mid, span = (lo + hi) / 2, (hi - lo).max() / 2
    ax.set_xlim(mid[0] - span, mid[0] + span)
    ax.set_ylim(mid[1] - span, mid[1] + span)
    ax.set_zlim(mid[2] - span, mid[2] + span)
    ax.set_box_aspect((1, 1, 1))
    ax.view_init(elev=elev, azim=azim)
    ax.set_axis_off()
    ax.set_title(title)
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
    print("wrote", path)


def render_section(scene, y: float, path: Path, title: str):
    """2D cross-section in the XZ plane at the given y."""
    fig, ax = plt.subplots(figsize=(9, 4.5), dpi=110)
    cut = Pos(16, y, 0) * Box(80, 0.02, 80)
    for key, shape in scene:
        sec = shape & cut
        for face in sec.faces():
            if abs(face.normal_at().Y) < 0.99:
                continue
            verts, tris = face.tessellate(0.02, 0.2)
            xz = np.array([(v.X, v.Z) for v in verts])
            ax.add_collection(PolyCollection(xz[np.array(tris)], facecolors=COLORS[key], edgecolors=COLORS[key],
                                             linewidths=0.2))
    ax.autoscale()
    ax.set_aspect("equal")
    ax.set_xlabel("x (mm)")
    ax.set_ylabel("z (mm), meter face at the bottom")
    ax.set_title(title)
    handles = [plt.Rectangle((0, 0), 1, 1, color=COLORS[k]) for k, _s in scene]
    ax.legend(handles, [k for k, _s in scene], loc="upper left", fontsize=7, ncol=4)
    ax.grid(alpha=0.3)
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
    print("wrote", path)


def render_meter_face(base, p: enc.Params, path: Path) -> None:
    """Plan view of the meter face as seen from the meter (x mirrored), with the windows labelled."""
    fig, ax = plt.subplots(figsize=(5, 6), dpi=110)
    cut = Pos(16, -18, p.z_face + 0.05) * Box(60, 60, 0.02)
    for face in (base & cut).faces():
        if abs(face.normal_at().Z) < 0.99:
            continue
        verts, tris = face.tessellate(0.02, 0.2)
        xy = np.array([(-v.X, v.Y) for v in verts])
        ax.add_collection(PolyCollection(xy[np.array(tris)], facecolors=COLORS["base"],
                                         edgecolors=COLORS["base"], linewidths=0.2))
    for name, dx, _l, _f in p.optics:
        x, y = p.optic_xy(dx)
        label = "RX (T1)" if name.startswith("T1") else "TX (D1)"
        ax.annotate(label, (-x, y), (-x, y - 5.5), ha="center", arrowprops={"arrowstyle": "->"})
    ax.annotate("USB-C cable", (-16, -38), (-16, -42), ha="center")
    ax.autoscale()
    ax.set_aspect("equal")
    ax.set_title("Meter face, seen from the meter")
    ax.set_xticks([])
    ax.set_yticks([])
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
    print("wrote", path)


def main() -> None:
    """Write all preview images."""
    IMG_DIR.mkdir(exist_ok=True)
    p = enc.DEFAULT
    parts = enc.build_all(p)
    board, comps, optics = board_standin(p)
    mag = enc.magnet(p)

    render([
        ("base", parts["base"], 0), ("magnet", mag, 14), ("spacer", parts["spacer"], 24),
        ("board", board, 34), ("parts", comps, 34), ("optics", optics, 34),
        ("cover", parts["cover"], 52),
    ], IMG_DIR / "exploded.png", "Exploded: base, magnet, spacer, board, cover", elev=22)
    render([("base", parts["base"], 0), ("cover", parts["cover"], 0)],
           IMG_DIR / "assembled.png", "Assembled (USB-C side)", elev=25, azim=-75)
    render_meter_face(parts["base"], p, IMG_DIR / "meter-face.png")
    render([("base", parts["base"], 0), ("cover-ext-antenna", parts["cover-ext-antenna"], 0)],
           IMG_DIR / "assembled-ext-antenna.png", "External antenna cover (SMA in the tongue end)",
           elev=20, azim=60)

    scene = [("base", parts["base"]), ("magnet", mag), ("spacer", parts["spacer"]), ("board", board),
             ("parts", comps), ("optics", optics), ("cover", parts["cover"])]
    render_section(scene, p.optic_center[1], IMG_DIR / "section.png",
                   "Section through the optics (y = optical centre)")
    # second section along the long axis (x = 16): USB-C, magnet, tongue
    ext_board, ext_comps, _o = board_standin(p, ext=True)
    render_section_x(parts, mag, board, comps, ext_board, ext_comps, p)


def render_section_x(parts, mag, board, comps, ext_board, ext_comps, p) -> None:
    """Long-axis sections (x = 16) of both covers, drawn by rotating the parts 90 deg about z."""
    from build123d import Rot

    turn = Pos(16, -22, 0) * Rot(0, 0, 90) * Pos(-16, 22, 0)
    for name, cov, b, c in (("section-long", parts["cover"], board, comps),
                            ("section-long-ext-antenna", parts["cover-ext-antenna"], ext_board, ext_comps)):
        scene = [("base", turn * parts["base"]), ("magnet", turn * mag), ("spacer", turn * parts["spacer"]),
                 ("board", turn * b), ("parts", turn * c), ("cover", turn * cov)]
        render_section(scene, p.optic_center[1], IMG_DIR / f"{name}.png",
                       "Long section (x = 16): antenna tongue left, USB-C right")


if __name__ == "__main__":
    main()
