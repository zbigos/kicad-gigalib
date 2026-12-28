#!/usr/bin/env python3
"""Draw the Micro-Fit 3.0 headers from their dimensions (cadquery-ocp).

    python parts/connectors/molex/make_models.py            # missing models only
    python parts/connectors/molex/make_models.py --force
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))

from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse  # noqa: E402
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon  # noqa: E402
from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism, BRepPrimAPI_MakeWedge  # noqa: E402
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt, gp_Vec  # noqa: E402

from common.step import box, write  # noqa: E402

BLACK, TIN = (0.05, 0.05, 0.05), (0.78, 0.78, 0.78)
CAVITY, FLOOR = 2.54, 3.3          # opening of each circuit and height of its floor
# Which corners at the back of the cavities are cut off (circuit: side), 0.65 wide: read for 2 circuits (3D model) and 5 (drawing).
KEYS = {2: {1: 1}, 5: {1: -1, 3: -1, 5: 1}}


def cut(a, b):
    return BRepAlgoAPI_Cut(a, b).Shape()


def fuse(a, b):
    return BRepAlgoAPI_Fuse(a, b).Shape()


def prism(points: list[tuple], along: tuple[float, float, float]):
    """A flat polygon of 3D points, pushed along a vector."""
    poly = BRepBuilderAPI_MakePolygon()
    for p in points:
        poly.Add(gp_Pnt(*p))
    poly.Close()
    return BRepPrimAPI_MakePrism(BRepBuilderAPI_MakeFace(poly.Wire()).Face(), gp_Vec(*along)).Shape()


def housing(m: dict):
    """The housing, y up (the solder tails point to -y), standing on z = 0."""
    hl, h, back, front, rib = m["half_l"], m["height"], -m["back"], -m["front"], m["rib"]
    pin_y = back - 1.96
    body = box(-hl, front, 0, hl, back, h)
    for s in (-1, 1):
        a, b = sorted((s * (hl - 1.4), s * (hl + 1)))
        body = cut(body, prism([(s * (hl - 1.4), front - 1, h), (s * hl, front - 1, h - 1.668), (s * (hl + 1), front - 1, h - 1.668),
                                (s * (hl + 1), front - 1, h + 1), (s * (hl - 1.4), front - 1, h + 1)], (0, 10, 0)))
        body = cut(body, box(a, back - 3.22, h - 1.668, b, back - 1.15, h + 1))
        body = cut(body, prism([(s * (hl - 0.935), back, 1.85), (s * hl, back - 0.51, 1.85), (s * (hl + 1), back + 1, 1.85)], (0, 0, h - 1.85 - 0.554)))
        a, b = sorted((s * (hl - 0.935), s * hl))
        body = fuse(body, box(a, back - 0.01, 0, b, back + rib, 1.85))
        body = fuse(body, box(s * m["rib_x"] - 0.5, back - 0.01, 1.84, s * m["rib_x"] + 0.5, back + rib, h - 1.6))
    body = cut(body, box(-hl - 1, back - 3.2, -1, hl + 1, back - 0.66, 0.67))                  # channel under the housing
    lw, ld = m["latch"][0] / 2, m["latch"][1]
    body = fuse(body, prism([(-lw, front, h - 0.54), (-lw, front - ld, h - 2.2), (-lw, front - ld, h - 2.95), (-lw, front, h - 2.95)], (2 * lw, 0, 0)))
    c = CAVITY / 2
    for i, x in enumerate(m["xs"], 1):
        hole = box(x - c, pin_y - c, FLOOR, x + c, pin_y + c + 0.03, h + 1)
        side = KEYS.get(m["n"], {}).get(i)
        if side:
            corner, y = x + side * c, pin_y + c + 0.03
            hole = cut(hole, prism([(corner, y, FLOOR), (corner - side * 0.65, y, FLOOR), (corner, y - 0.65, FLOOR)], (0, 0, h)))
        body = cut(body, hole)
        body = cut(body, box(x - 0.42, front - 1, -1, x + 0.42, back - 3.2, 1.25))              # slot for the solder tail
    return body


def terminal(m: dict, x: float) -> list:
    """The post in the cavity and the solder tail, whose curve is drawn with short straight lines."""
    p, h, back, front = m["pin"], m["height"], -m["back"], -m["front"]
    pin_y, tail = back - 1.96, -m["tail"]
    post = box(x - p / 2, pin_y - p / 2, FLOOR, x + p / 2, pin_y + p / 2, h - 3.33)
    axis = gp_Ax2(gp_Pnt(x - p / 2, pin_y + p / 2, h - 3.33), gp_Dir(0, -1, 0), gp_Dir(1, 0, 0))
    inset = 0.2
    post = fuse(post, BRepPrimAPI_MakeWedge(axis, p, 0.84, p, inset, inset, p - inset, p - inset).Solid())
    under = [(front + 0.6, 0.67), (front, 0.363), (front - 0.3, 0.15), (front - 0.6, 0.035), (front - 0.94, 0.0), (tail + 0.32, 0.0),
             (tail + 0.09, 0.09), (tail, 0.32), (tail + 0.09, 0.55), (tail + 0.32, 0.64)]
    over = [(front - 0.94, 0.64), (front - 0.6, 0.72), (front - 0.3, 0.9), (front, 1.177), (front + 0.6, 1.177)]
    return [post, prism([(x - p / 2, y, z) for y, z in under + over], (p, 0, 0))]


def nail(m: dict, side: int):
    """A solder nail: flat on the board, going up into the end wall."""
    length, width, t = m["nail"]
    hl, y = m["half_l"], -m["nail_y"]
    pts = [(hl - 0.55, 0.12), (hl - 0.45, 0.0), (hl + length, 0.0), (hl + length, t), (hl - 0.55, t), (hl - 0.75, t + 0.2), (hl - 0.75, 1.2), (hl - 1.2, 1.2),
           (hl - 1.2, 0.65), (hl - 1.0, 0.3)]
    return prism([(side * x, y - width / 2, z) for x, z in pts], (0, width, 0))


def header(m: dict) -> list:
    """Every solid of the header with its colour."""
    metal = [s for x in m["xs"] for s in terminal(m, x)] + [nail(m, s) for s in (-1, 1)]
    return [(housing(m), BLACK)] + [(s, TIN) for s in metal]


def main() -> None:
    lib = next((HERE / "footprints").glob("*.pretty")).stem
    out = HERE / "3dmodels" / f"{lib}.3dshapes"
    out.mkdir(parents=True, exist_ok=True)
    for name, m in json.loads((HERE / "data" / "generated" / "models.json").read_text(encoding="utf-8")).items():
        if "--force" in sys.argv or not (out / f"{name}.step").exists():
            write(header(m), out / f"{name}.step", compact=True)
            print(name)


if __name__ == "__main__":
    main()
