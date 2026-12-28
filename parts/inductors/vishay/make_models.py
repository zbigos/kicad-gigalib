#!/usr/bin/env python3
"""Build the Vishay inductor 3D models from Vishay's own STEP files, and the
solder models. Run generate.py first; it writes data/generated/solder.json.

Vishay's files are Y-up with an arbitrary origin. They are moved by rewriting
every CARTESIAN_POINT and DIRECTION (quarter turn about X, then a shift to the
centre and the board), which leaves the geometry untouched. Colours are unified: Vishay's
files range from black to bluish bodies, and IHTH is all lavender.
IHLP-1212 EZ has no STEP file and is drawn from its dimensions.

    pip install cadquery-ocp
    python parts/inductors/vishay/make_models.py            # missing models only
    python parts/inductors/vishay/make_models.py --force
"""
from __future__ import annotations

import argparse
import math
import re
import sys
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[2]), str(HERE)]
import generate  # noqa: E402
from common import kicad as g  # noqa: E402
from common.solder import build_all  # noqa: E402

# one body and one metal colour for the whole library; Vishay's files differ from size to size
BODY = (0.19, 0.19, 0.19)
TIN = (0.80, 0.80, 0.80)
COLOUR = re.compile(r"COLOUR_RGB\s*\(\s*''\s*,([^)]*)\)")
SHEET = 0.1           # terminal thickness of the drawn models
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

    def recolour(m: re.Match) -> str:
        """Vishay's darker colours are the moulded body, the lighter ones metal."""
        linear = (BODY if max(map(float, m[1].split(","))) < 0.6 else TIN)[0]
        v = fmt(1.055 * linear ** (1 / 2.4) - 0.055)                # STEP files hold sRGB
        return f"COLOUR_RGB ( '', {v}, {v}, {v} )"

    out = COLOUR.sub(recolour, ENTITY.sub(move, text))
    out = re.sub(r"FILE_NAME\s*\(\s*'[^']*'", f"FILE_NAME ('{dst.name}'", out, count=1)
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(out, encoding="latin-1")


def finish_leads(path: Path, pkg: g.Package) -> None:
    """IHTH: one solid, one colour. Split it at the board, paint the leads and
    move any lead that is not where the datasheet has it (the support lead of
    IHTH-1125KZ). Vishay's models are for looks; the datasheet is the reference."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common, BRepAlgoAPI_Cut
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
    from OCP.gp import gp_Trsf, gp_Vec
    from OCP.TopAbs import TopAbs_SOLID
    from OCP.TopExp import TopExp_Explorer

    from common.step import box, write
    from common.vendor_step import bbox, read_coloured
    below = box(-50, -50, -20, 50, 50, -0.01)         # the 1500 bodies dip 5 um below the board plane
    # pad positions in the model's frame: undo the footprint's model rotation, Y up
    a = math.radians(-pkg.model_rotate)            # KiCad turns models clockwise
    pads = [(p["x"] * math.cos(a) - p["y"] * math.sin(a), -p["x"] * math.sin(a) - p["y"] * math.cos(a))
            for p in g.pad_list(pkg)]
    out = []
    for shape, _ in read_coloured(path):
        out.append((BRepAlgoAPI_Cut(shape, below).Shape(), BODY))
        e = TopExp_Explorer(BRepAlgoAPI_Common(shape, below).Shape(), TopAbs_SOLID)
        while e.More():
            lead = e.Current()
            b = bbox([lead])
            x, y = (b[0] + b[3]) / 2, (b[1] + b[4]) / 2
            px, py = min(pads, key=lambda q: math.dist(q, (x, y)))
            if math.dist((px, py), (x, y)) > 0.1:
                print(f"{pkg.name}: lead moved {math.dist((px, py), (x, y)):.2f} mm to the datasheet position")
                t = gp_Trsf()
                t.SetTranslation(gp_Vec(px - x, py - y, 0))
                lead = BRepBuilderAPI_Transform(lead, t, True).Shape()
            out.append((lead, TIN))
            e.Next()
    write(out, path)


def draw_model(pkg: g.Package, terminal: list, dst: Path) -> None:
    """A moulded body with L-shaped terminals folded round its ends:
    terminal = [foot length, width, height up the end face]."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse

    from common.step import box, rounded, write
    (ox, oy, r), (foot, width, climb) = g.outline_of(pkg), terminal
    body = rounded(box(-ox / 2 + SHEET / 2, -oy / 2, SHEET / 2, ox / 2 - SHEET / 2, oy / 2, pkg.height), r)
    terminals = []
    for side in (-1, 1):
        def slab(x0, x1, z):
            lo, hi = sorted((side * x0, side * x1))
            return box(lo, -width / 2, 0, hi, width / 2, z)
        ell = BRepAlgoAPI_Fuse(slab(ox / 2 - foot, ox / 2, SHEET), slab(ox / 2 - SHEET, ox / 2, climb)).Shape()
        terminals.append((ell, TIN))
        body = BRepAlgoAPI_Cut(body, ell).Shape()
    write([(body, BODY)] + terminals, dst)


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
                finish_leads(dst, pkg)
        else:
            print(f"{pkg.name}: no STEP from Vishay, drawn from the dimensions")
            draw_model(pkg, raw[pkg.name]["terminal"], dst)
        n += 1
    k = build_all(HERE / "data" / "generated" / "solder.json", HERE / "3dmodels", args.force)
    print(f"{n} part models, {k} solder models written")


if __name__ == "__main__":
    main()
