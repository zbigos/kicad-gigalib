#!/usr/bin/env python3
"""Build the Vishay inductor 3D models from Vishay's own STEP files, and the
solder models. Run generate.py first; it writes data/generated/solder.json.

Vishay's files are Y-up with an arbitrary origin. They are moved by rewriting
every CARTESIAN_POINT and DIRECTION (quarter turn about X, then a shift to the
centre and the board), which leaves the geometry and names untouched. Faces
Vishay left in its CAD program's default lavender become tin (IHLP terminals)
or, on IHTH, a dark body with tin leads.
Sizes without a STEP file (IHLP-1212 EZ, two IHLE) get a plain body.

    pip install cadquery-ocp
    python parts/inductors/vishay/make_models.py            # missing models only
    python parts/inductors/vishay/make_models.py --force
"""
from __future__ import annotations

import argparse
import re
import sys
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[2]), str(HERE)]
import generate  # noqa: E402
from common import kicad as g  # noqa: E402
from common.solder import build_all  # noqa: E402

BODY = (0.20, 0.20, 0.22)
TIN = (0.80, 0.80, 0.82)
IRON = (0.27, 0.27, 0.28)      # IHTH body
UNPAINTED = re.compile(r"COLOUR_RGB\s*\(\s*''\s*,\s*0\.792156\d*\s*,\s*0\.819607\d*\s*,\s*0\.933333\d*\s*\)")
FOOT = 0.05           # terminal thickness under a drawn body
# lead length below the seating plane, from the dimension drawings
LEADS = {"IHTH-0750IZ": 4.191, "IHTH-1125KZ": 4.191, "IHTH-1500MZ": 9.53, "IHTH-1500TZ": 9.53}

NUM = r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[Ee][-+]?\d+)?"
ENTITY = re.compile(r"#(\d+)\s*=\s*(CARTESIAN_POINT|DIRECTION)\s*\(\s*'([^']*)'\s*,\s*\(([^)]*)\)\s*\)\s*;")
AXIS = r"#{}\s*=\s*AXIS2_PLACEMENT_3D\s*\(\s*'[^']*'\s*,\s*([^;]*)\)\s*;"


def vendor_file(model: str) -> Path:
    """L_Vishay_IHLP-2020BZ.step -> vendor_step/IHLP2020BZ.STEP"""
    return HERE / "vendor_step" / (model.removeprefix("L_Vishay_").removesuffix(".step").replace("-", "", 1) + ".STEP")


def rot(p):
    """+90 deg about X: Y-up becomes Z-up."""
    return p[0], -p[2], p[1]


def fmt(v: float) -> str:
    s = f"{v:.15G}"
    return s if any(c in s for c in ".E") else s + "."


def convert(src: Path, dst: Path, lead: float) -> None:
    """Turn the model upright and centre it, its lowest point `lead` mm below
    the board."""
    text = src.read_text(encoding="latin-1")
    unit = 25.4 if re.search(r"CONVERSION_BASED_UNIT\s*\(\s*'INCH'", text) else 1.0
    points = {int(m[1]): tuple(float(v) for v in m[4].split(",")) for m in ENTITY.finditer(text)}

    def axis(ref: str) -> list[int]:
        m = re.search(AXIS.format(ref), text)
        return [int(r) for r in re.findall(r"#(\d+)", m[1])] if m else []

    # extents: the vertices, plus every circle with a vertical axis (round
    # bodies have no vertices on their circumference)
    pts = [rot(points[int(i)]) for i in re.findall(r"VERTEX_POINT\s*\(\s*'[^']*'\s*,\s*#(\d+)\s*\)", text)]
    for ref, radius in re.findall(rf"CIRCLE\s*\(\s*'[^']*'\s*,\s*#(\d+)\s*,\s*({NUM})\s*\)", text):
        centre, normal = (rot(points[i]) for i in axis(ref)[:2])
        if abs(normal[2]) > 0.999:
            r = float(radius)
            pts += [(centre[0] + dx, centre[1] + dy, centre[2]) for dx, dy in ((-r, 0), (r, 0), (0, -r), (0, r))]
    lo, hi = ([fn(p[i] for p in pts) for i in range(3)] for fn in (min, max))
    shift = (-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2] - lead / unit)

    # the file's own coordinate frame must stay put, or the move is applied
    # twice when the file is read back
    frame = {i for items in re.findall(r"SHAPE_REPRESENTATION\s*\(\s*'[^']*'\s*,\s*\(([^)]*)\)", text)
             for ref in re.findall(r"#(\d+)", items) for i in axis(ref)}

    def move(m: re.Match) -> str:
        v = [float(x) for x in m[4].split(",")]
        if len(v) != 3 or int(m[1]) in frame:
            return m[0]
        v = rot(v)
        if m[2] == "CARTESIAN_POINT":
            v = [a + b for a, b in zip(v, shift)]
        return f"#{m[1]} = {m[2]} ( '{m[3]}', ( {', '.join(map(fmt, v))} ) ) ;"

    out = UNPAINTED.sub("COLOUR_RGB ( '', 0.75, 0.75, 0.75 )", ENTITY.sub(move, text))
    out = re.sub(r"FILE_NAME\s*\(\s*'[^']*'", f"FILE_NAME ('{dst.name}'", out, count=1)
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(out, encoding="latin-1")


def paint_leads(path: Path) -> None:
    """IHTH: one solid, one colour. Split it at the board and paint the leads."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common, BRepAlgoAPI_Cut

    from common.step import box, write
    from common.vendor_step import read_coloured
    below = box(-50, -50, -20, 50, 50, 0)
    shapes = [s for s, _ in read_coloured(path)]
    write([(BRepAlgoAPI_Cut(s, below).Shape(), IRON) for s in shapes]
          + [(BRepAlgoAPI_Common(s, below).Shape(), TIN) for s in shapes], path)


def draw_model(pkg: g.Package, terminal: list | None, dst: Path) -> None:
    """A plain body of the datasheet's size. Its terminals are `terminal` =
    [length, width] at the body ends, or else sit where the pads are."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut

    from common.step import box, write
    ox, oy, _ = g.outline_of(pkg)
    body, feet = box(-ox / 2, -oy / 2, FOOT, ox / 2, oy / 2, pkg.height), []
    for p in g.pad_list(pkg):
        if terminal:
            x0, x1 = sorted((p["x"] / abs(p["x"]) * (ox / 2 + 0.01), p["x"] / abs(p["x"]) * (ox / 2 - terminal[0])))
            y0, y1 = -terminal[1] / 2, terminal[1] / 2
        else:
            w, h = p["w"] * 0.425, p["h"] * 0.425
            x0, x1 = max(p["x"] - w, -ox / 2), min(p["x"] + w, ox / 2)
            y0, y1 = max(p["y"] - h, -oy / 2), min(p["y"] + h, oy / 2)
        feet.append(box(x0, y0, 0, x1, y1, FOOT + 0.2))
        body = BRepAlgoAPI_Cut(body, feet[-1]).Shape()
    write([(body, BODY)] + [(t, TIN) for t in feet], dst)


def main() -> None:
    ap = argparse.ArgumentParser(description="Build the Vishay inductor 3D models.")
    ap.add_argument("--force", action="store_true", help="rebuild models that already exist")
    args = ap.parse_args()
    raw = tomllib.loads((HERE / "data" / "packages.toml").read_text())["packages"]
    n = 0
    for model, pkg in sorted({p.package.model: p.package for p in generate.load()}.items()):
        dst = HERE / "3dmodels" / f"{generate.LIB}.3dshapes" / model
        if dst.exists() and not args.force:
            continue
        src = vendor_file(model)
        if src.exists():
            lead = LEADS.get(pkg.name.split("_")[0], 0.0)
            convert(src, dst, lead)
            if lead:
                paint_leads(dst)
        else:
            print(f"{pkg.name}: no STEP from Vishay, plain body")
            draw_model(pkg, raw[pkg.name].get("terminal"), dst)
        n += 1
    k = build_all(HERE / "data" / "generated" / "solder.json", HERE / "3dmodels", args.force)
    print(f"{n} part models, {k} solder models written")


if __name__ == "__main__":
    main()
