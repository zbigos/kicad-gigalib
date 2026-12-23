#!/usr/bin/env python3
"""Draw footprints flat, layer by layer, for a pull request. See docs/rendering.md.

    pip install shapely matplotlib
    python tools/render/footprints.py --out sheet.png parts/ldo/ti/footprints/TI_Packages.pretty
    python tools/render/footprints.py --out sheet.png a.kicad_mod b.kicad_mod
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import PathPatch, Rectangle  # noqa: E402
from matplotlib.path import Path as Outline  # noqa: E402
from shapely.affinity import rotate, translate  # noqa: E402
from shapely.geometry import LineString, Point, Polygon, box  # noqa: E402
from shapely.ops import unary_union  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import check_footprints as cf  # noqa: E402

BACK = "#001023"
COLOUR = {"copper": "#c83434", "solder paste": "#b4a09a", "solder mask opening": "#d864ff", "hole": "#e3b72e",
          "silkscreen": "#f2eda1", "courtyard": "#ff26e2", "body outline (fab)": "#8f8f8f"}
LAYER = {"F.SilkS": "silkscreen", "F.CrtYd": "courtyard", "F.Fab": "body outline (fab)"}


def pads(text: str):
    """(number, shape, layers, drill, centre, mask margin) of every pad."""
    for m in re.finditer(r'\(pad "([^"]*)" \w+ (\w+)', text):
        depth, end = 0, m.start()
        while True:
            depth += (text[end] == "(") - (text[end] == ")")
            end += 1
            if depth == 0:
                break
        s = text[m.start():end]
        x, y, turn = re.search(r"\(at ([-\d.]+) ([-\d.]+)(?: ([-\d.]+))?\)", s).groups()
        w, h = map(float, re.search(r"\(size ([-\d.]+) ([-\d.]+)", s).groups())
        layers = re.findall(r'"([^"]+)"', re.search(r"\(layers ([^)]*)\)", s)[1])
        if m[2] in ("circle", "oval"):
            r = min(w, h) / 2
            shape = LineString([(r - w / 2, r - h / 2), (w / 2 - r, h / 2 - r)]).buffer(r) if w != h else Point(0, 0).buffer(r, 32)
        elif m[2] == "custom":
            shape = box(-w / 2, -h / 2, w / 2, h / 2) if "anchor rect" in s else Point(0, 0).buffer(w / 2)
            for pts in re.findall(r"\(gr_poly \(pts (.*?)\) \(width", s, re.S):
                xy = re.findall(r"\(xy ([-\d.]+) ([-\d.]+)\)", pts)
                shape = shape.union(Polygon([(float(a), float(b)) for a, b in xy]).buffer(0))
        else:
            q = re.search(r"rratio ([\d.]+)", s)
            r = float(q[1]) * min(w, h) if q else 0
            shape = box(r - w / 2, r - h / 2, w / 2 - r, h / 2 - r)
            shape = shape.buffer(r) if r else shape
        drill, margin = re.search(r"\(drill ([\d.]+)", s), re.search(r"solder_mask_margin ([-\d.]+)", s)
        shape = translate(rotate(shape, -float(turn or 0), origin=(0, 0)), float(x), float(y))
        yield m[1], shape, layers, float(drill[1]) if drill else 0, (float(x), float(y)), float(margin[1]) if margin else 0


def draw(ax, shape, **style) -> None:
    for p in getattr(shape, "geoms", [shape]):
        if p.is_empty or p.geom_type != "Polygon":
            continue
        pts, codes = [], []
        for ring in [p.exterior, *p.interiors]:
            c = list(ring.coords)
            pts += c
            codes += [Outline.MOVETO] + [Outline.LINETO] * (len(c) - 2) + [Outline.CLOSEPOLY]
        ax.add_patch(PathPatch(Outline(pts, codes), **style))


def footprint(ax, path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    seen, everything = set(), []
    todo = list(pads(text))
    for num, shape, layers, drill, at, margin in todo:
        if {"F.Cu", "*.Cu"} & set(layers):
            draw(ax, shape, fc=COLOUR["copper"], ec="none", zorder=2)
            everything.append(shape)
        if "F.Paste" in layers:
            draw(ax, shape, fc=COLOUR["solder paste"], ec="none", alpha=0.55, zorder=3)
        if {"F.Mask", "*.Mask"} & set(layers):
            draw(ax, shape.buffer(margin, join_style=2), fc="none", ec=COLOUR["solder mask opening"], lw=1, zorder=5)
        if drill:
            draw(ax, Point(at).buffer(drill / 2), fc=COLOUR["hole"], ec=BACK, lw=0.6, zorder=6)
    courtyard = []
    for kind, layer, width, pts in cf.graphics(text):
        if layer not in LAYER or len(pts) < 2:
            continue
        shape = Polygon(pts).buffer(width / 2) if kind == "poly" else LineString(pts).buffer(max(width / 2, 0.012))
        draw(ax, shape, fc=COLOUR[LAYER[layer]], ec="none", zorder=4)
        everything.append(shape)
        courtyard += pts if layer == "F.CrtYd" else []
    x0, y0, x1, y1 = unary_union(everything).bounds
    size = max(x1 - x0, y1 - y0)
    for num, shape, layers, drill, *_ in todo:
        if num and not drill and num not in seen and {"F.Cu", "*.Cu"} & set(layers):
            seen.add(num)
            c = shape.centroid
            ax.text(c.x, c.y, num, color="white", ha="center", va="center", weight="bold",
                    fontsize=min(13, 39 / size + 7), zorder=8)
    m = 0.06 * size
    ax.set_xlim(x0 - m, x1 + m)
    ax.set_ylim(y1 + m, y0 - m)
    ax.set_aspect("equal")
    w = max(p[0] for p in courtyard) - min(p[0] for p in courtyard)
    h = max(p[1] for p in courtyard) - min(p[1] for p in courtyard)
    ax.set_title(f"{path.stem}\ncourtyard {w:.2f} x {h:.2f} mm", color="white", fontsize=11)


def main() -> None:
    ap = argparse.ArgumentParser(description="Draw footprints flat, layer by layer.")
    ap.add_argument("footprints", nargs="+", type=Path, help=".kicad_mod files or .pretty folders")
    ap.add_argument("--out", type=Path, required=True, help="picture to write; don't commit it")
    ap.add_argument("--columns", type=int, default=5)
    args = ap.parse_args()
    files = [f for p in args.footprints for f in (sorted(p.glob("*.kicad_mod")) if p.is_dir() else [p])]
    cols = min(args.columns, len(files) + 1)
    rows = -(-(len(files) + 1) // cols)
    fig, axes = plt.subplots(rows, cols, figsize=(4.4 * cols, 4.7 * rows), facecolor=BACK, squeeze=False,
                             layout="constrained")
    for ax in axes.flat:
        ax.axis("off")
    for ax, f in zip(axes.flat, files):
        footprint(ax, f)
    key = axes.flat[len(files)]
    key.set_xlim(0, 10)
    key.set_ylim(9, 0)
    for i, (name, colour) in enumerate(COLOUR.items()):
        key.add_patch(Rectangle((0.5, i * 1.1 + 0.6), 0.8, 0.6, color=colour))
        key.text(1.8, i * 1.1 + 0.9, name, color="white", va="center", fontsize=13)
    fig.savefig(args.out, dpi=95, facecolor=BACK, bbox_inches="tight", pad_inches=0.2)
    print(f"{args.out}  {len(files)} footprints")


if __name__ == "__main__":
    main()
