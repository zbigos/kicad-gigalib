#!/usr/bin/env python3
"""Build the 3D model of the 6-digit 14-segment display from data/displays.toml.

    python parts/displays/generic/make_models.py [--force]

Needs cadquery-ocp. Model axes: +y is the top of the digits, z = 0 is the board.
"""
from __future__ import annotations

import argparse
import math
import sys
import tomllib
from pathlib import Path

from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder, BRepPrimAPI_MakePrism
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt, gp_Vec

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
sys.path.insert(0, str(HERE))
from common.step import box, write  # noqa: E402
from back import back, marking  # noqa: E402
from generate import LIB, pin_positions  # noqa: E402

BLACK, CREAM = (0.03, 0.03, 0.03), (0.90, 0.87, 0.80)
SEGMENT, TIN = (0.74, 0.70, 0.68), (0.72, 0.73, 0.75)
FILM = 0.02           # segments stand this far proud of the face
GAP = 0.12            # between neighbouring segments


def prism(points: list[tuple[float, float]], z: float, height: float):
    """A polygon in the xy plane at z, extruded upwards."""
    poly = BRepBuilderAPI_MakePolygon()
    for x, y in points:
        poly.Add(gp_Pnt(x, y, z))
    poly.Close()
    face = BRepBuilderAPI_MakeFace(poly.Wire()).Face()
    return BRepPrimAPI_MakePrism(face, gp_Vec(0, 0, height)).Shape()


def bar(a: tuple[float, float], b: tuple[float, float], w: float) -> list[tuple[float, float]]:
    """Pointed hexagon from a to b, w wide: the shape of one segment."""
    length = math.dist(a, b)
    ux, uy = (b[0] - a[0]) / length, (b[1] - a[1]) / length

    def at(along: float, across: float) -> tuple[float, float]:
        return a[0] + ux * along - uy * across, a[1] + uy * along + ux * across
    h = w / 2
    return [at(0, 0), at(h, h), at(length - h, h), at(length, 0), at(length - h, -h), at(h, -h)]


def segments(width: float, height: float, stroke: float) -> list[list[tuple[float, float]]]:
    """The 14 segments of one upright digit centred on the origin."""
    x, y, m = width / 2 - stroke / 2, height / 2 - stroke / 2, stroke / 2 + GAP
    lines = [((-x, y), (x, y)), ((x, y), (x, 0)), ((x, 0), (x, -y)), ((x, -y), (-x, -y)),     # A B C D
             ((-x, -y), (-x, 0)), ((-x, 0), (-x, y)), ((-x, 0), (0, 0)), ((0, 0), (x, 0)),    # E F G1 G2
             ((0, y - m), (0, 0)), ((0, 0), (0, -y + m))]                                     # J M
    out = []
    for a, b in lines:
        length = math.dist(a, b)
        ux, uy = (b[0] - a[0]) / length * GAP / 2, (b[1] - a[1]) / length * GAP / 2
        out.append(bar((a[0] + ux, a[1] + uy), (b[0] - ux, b[1] - uy), stroke * 0.85))
    for sx in (-1, 1):                                                                        # H K N L
        for sy in (-1, 1):
            out.append(bar((sx * (x - m), sy * (y - m)), (sx * m, sy * m), stroke * 0.7))
    return out


def display(meta: dict) -> list:
    """[(shape, colour), ...] for the whole part."""
    body, pins, dig = meta["body"], meta["pins"], meta["digits"]
    hx, hy, top = body["length"] / 2, body["width"] / 2, body["height"]
    shell, wall = meta["shell"], meta["shell"]["wall"]
    face = top - shell["face"]
    case = box(-hx, -hy, 0, hx, hy, face)
    cavity = box(-hx + wall, -hy + wall, -1, hx - wall, hy - wall, shell["cavity_top"])
    step = box(-hx + body["foot"], -hy - 1, -1, hx - body["foot"], hy + 1, body["recess"])
    for hole in (cavity, step):
        case = BRepAlgoAPI_Cut(case, hole).Shape()
    shapes = [(case, CREAM), (box(-hx, -hy, face, hx, hy, top), BLACK)]
    shapes += back(meta, pin_positions(pins)) + [(marking(shell["marking"], hy, top / 2), BLACK)]
    shear = math.tan(math.radians(dig["slant"]))
    upright = dig["width"] - dig["height"] * shear       # 6.3 is the slanted digit's width
    for i in range(dig["count"]):
        cx = (i - (dig["count"] - 1) / 2) * dig["pitch"]
        for pts in segments(upright, dig["height"], dig["stroke"]):
            moved = [(cx + px + py * shear, py) for px, py in pts]
            shapes.append((prism(moved, top, FILM), SEGMENT))
        # decimal point, outside the lower right corner of the digit
        dot = gp_Ax2(gp_Pnt(cx + 3.5, -(dig["height"] - dig["stroke"]) / 2, top), gp_Dir(0, 0, 1))
        shapes.append((BRepPrimAPI_MakeCylinder(dot, dig["stroke"] / 2, FILM).Shape(), SEGMENT))
    for x, y in pin_positions(pins).values():            # footprint y is down, model y is up
        axis = gp_Ax2(gp_Pnt(x, -y, -body["pin_length"]), gp_Dir(0, 0, 1))
        length = body["pin_length"] + meta["shell"]["board"][1]
        shapes.append((BRepPrimAPI_MakeCylinder(axis, pins["diameter"] / 2, length).Shape(), TIN))
    return shapes


def main() -> None:
    """Write the STEP file unless it is already there."""
    ap = argparse.ArgumentParser(description="Build the display's 3D model.")
    ap.add_argument("--force", action="store_true", help="rebuild even if the model exists")
    args = ap.parse_args()
    meta = tomllib.loads((HERE / "data" / "displays.toml").read_text(encoding="utf-8"))
    dst = HERE / "3dmodels" / f"{LIB}.3dshapes" / f"{meta['part']['footprint']}.step"
    if dst.exists() and not args.force:
        print("0 display models written")
        return
    write(display(meta), dst, compact=True)
    print("1 display models written")


if __name__ == "__main__":
    main()
