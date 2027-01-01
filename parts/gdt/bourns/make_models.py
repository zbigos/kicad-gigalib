#!/usr/bin/env python3
"""Build the Bourns gas discharge tube 3D models.

Not vendor models: ceramic tube, metal electrodes and lettering (Minecraft font), drawn from the
datasheet's mid dimensions. On the round tubes the lettering is wrapped onto the ceramic.
Run generate.py first.

    pip install cadquery-ocp
    python parts/gdt/bourns/make_models.py            # missing models only
    python parts/gdt/bourns/make_models.py --force    # all
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

from OCP.BRepAlgoAPI import BRepAlgoAPI_Common, BRepAlgoAPI_Cut
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder, BRepPrimAPI_MakePrism
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt, gp_Vec

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from common.marking import text_solid  # noqa: E402
from common.step import box, rounded, write  # noqa: E402

TIN = (0.80, 0.80, 0.82)
CERAMIC = (0.90, 0.88, 0.82)
BRAZE = (0.70, 0.60, 0.44)
INK = (0.10, 0.10, 0.11)
GROOVE = (1.95 / 2, 2.65 / 2, 0.1)     # dimple ring on the end faces: radii and depth
BRAZE_W = 0.12


def cylinder(x0: float, x1: float, r: float, z: float):
    """Cylinder along X from x0 to x1, axis at height z."""
    return BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(x0, 0, z), gp_Dir(1, 0, 0)), r, x1 - x0).Shape()


def cut(a, b):
    return BRepAlgoAPI_Cut(a, b).Shape()


def common(a, b):
    return BRepAlgoAPI_Common(a, b).Shape()


def square_plate(x0: float, x1: float, side: float):
    """GDT25 electrode: a square across the flats with its corners cut off, standing on z = 0."""
    h, cy, cz = side / 2, 0.75, 0.93
    pts = [(-h + cy, 0), (h - cy, 0), (h, cz), (h, side - cz), (h - cy, side), (-h + cy, side),
           (-h, side - cz), (-h, cz)]
    poly = BRepBuilderAPI_MakePolygon()
    for y, z in pts:
        poly.Add(gp_Pnt(x0, y, z))
    poly.Close()
    face = BRepBuilderAPI_MakeFace(poly.Wire()).Face()
    return BRepPrimAPI_MakePrism(face, gp_Vec(x1 - x0, 0, 0)).Shape()


def flat_disc(x0: float, x1: float, side: float, dia: float):
    """GDT35 electrode: a disc with four flats (so it stands either way), on z = 0."""
    return common(cylinder(x0, x1, dia / 2, side / 2), box(x0, -side / 2, 0, x1, side / 2, side))


def dimple(plate, face_x: float, inward: int, z: float):
    """plate with a ring groove sunk into its outer face at face_x."""
    x0, x1 = sorted((face_x, face_x + inward * GROOVE[2]))
    return cut(plate, cut(cylinder(x0, x1, GROOVE[1], z), cylinder(x0, x1, GROOVE[0], z)))


def wrapped(lines: list[tuple[str, float]], x: float, width: float, r: float, z: float) -> list:
    """(text, letter height) lines, printed round the top of a tube of radius r along X."""
    gap = 0.22
    up = (sum(h for _, h in lines) + gap * (len(lines) - 1)) / 2
    low = z + math.sqrt(r * r - (up + 0.05) ** 2) - 0.05
    skin = cut(cylinder(x - width, x + width, r + 0.008, z), cylinder(x - width, x + width, r - 0.002, z))
    out = []
    for text, h in lines:
        prisms = text_solid(text, x, up - h / 2, low, h, width, thick=r)
        out.append((common(prisms, skin), INK))
        up -= h + gap
    return out


def tube(x0: float, x1: float, r: float, z: float) -> list:
    """Ceramic insulator between two electrodes, with the braze seam at each end."""
    return [(cylinder(x0 + BRAZE_W, x1 - BRAZE_W, r, z), CERAMIC),
            (cylinder(x0, x0 + BRAZE_W, r + 0.04, z), BRAZE),
            (cylinder(x1 - BRAZE_W, x1, r + 0.04, z), BRAZE)]


def two_electrode(m: dict) -> list:
    half, t, side = m["L"] / 2, m["plate_t"], m["plate"]
    r, z = m["ceramic_d"] / 2, side / 2
    shapes = []
    for s in (-1, 1):
        x0, x1 = sorted((s * half, s * (half - t)))
        plate = rounded(square_plate(x0, x1, side), 0.1)
        shapes.append((dimple(plate, s * half, -s, z), TIN))
    series = m["series"].removeprefix("GDT")
    lines = [("BOURNS", 0.5), (f"{series}-{m['code']}", 0.68), (f"{m['volts']}V", 0.62)]
    return shapes + tube(-half + t, half - t, r, z) + wrapped(lines, 0, 2 * (half - t) - 0.5, r, z)


def three_electrode(m: dict) -> list:
    half, t, mid, side = m["L"] / 2, m["plate_t"], m["middle_t"] / 2, m["plate"]
    r, z = m["ceramic_d"] / 2, side / 2
    shapes = [(rounded(flat_disc(-mid, mid, side, m["plate_d"]), 0.08), TIN)]
    for s in (-1, 1):
        x0, x1 = sorted((s * half, s * (half - t)))
        plate = rounded(flat_disc(x0, x1, side, m["plate_d"]), 0.1)
        shapes.append((dimple(plate, s * half, -s, z), TIN))
        shapes += tube(*sorted((s * mid, s * (half - t))), r, z)
    centre, width = (mid + half - t) / 2, half - t - mid - 0.4
    left = [("BOURNS", 0.5), (f"{m['series'].removeprefix('GDT')}-{m['code']}", 0.65)]
    right = [(f"{m['volts']}V", 0.75)]
    return shapes + wrapped(left, -centre, width, r, z) + wrapped(right, centre, width, r, z)


def chip(m: dict) -> list:
    """GDT21: square ceramic block with a metal cap on each end."""
    half, w, h, e = m["L"] / 2, m["W"] / 2, m["H"], m["terminal"]
    body = box(-half + e, -w + 0.03, 0.03, half - e, w - 0.03, h - 0.03)
    shapes = [(body, CERAMIC)]
    for s in (-1, 1):
        x0, x1 = sorted((s * half, s * (half - e)))
        shapes.append((rounded(box(x0, -w, 0, x1, w, h), 0.1), TIN))
    room = 2 * (half - e) - 0.4
    for text, y, size in (("GDT", 0.32, 0.4), (f"{m['volts']}V", -0.28, 0.5)):
        shapes.append((text_solid(text, 0, y, h - 0.03, size, room), INK))
    return shapes


def build(m: dict) -> list:
    if "terminal" in m:
        return chip(m)
    return three_electrode(m) if "middle_t" in m else two_electrode(m)


def main() -> None:
    ap = argparse.ArgumentParser(description="Build the Bourns GDT 3D models.")
    ap.add_argument("--force", action="store_true", help="rebuild models that already exist")
    ap.add_argument("--out", type=Path, default=HERE / "3dmodels")
    args = ap.parse_args()
    n = 0
    for name, m in json.loads((HERE / "data" / "generated" / "models.json").read_text()).items():
        dst = args.out / "Bourns_GDT.3dshapes" / f"{name}.step"
        if dst.exists() and not args.force:
            continue
        write(build(m), dst, compact=True)
        n += 1
    print(f"{n} GDT models written")


if __name__ == "__main__":
    main()
