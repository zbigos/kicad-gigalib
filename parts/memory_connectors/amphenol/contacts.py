"""3D model of the SOCAMM2 connector: housing with its pockets, pegs, and one spring contact that is repeated 694 times.

The contact's profile is read off detail A on sheet 1 of the drawing. Its upper end stands free, as without a module.
The lower end is drawn pressed flat, as on the board, or it would stick 0.30 mm into it.
"""
from __future__ import annotations

import math

from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon, BRepBuilderAPI_MakeWire
from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism, BRepPrimAPI_MakeRevol
from OCP.gp import gp_Ax1, gp_Ax2, gp_Circ, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec
from OCP.TopLoc import TopLoc_Location

BLACK, GOLD = (0.10, 0.10, 0.11), (0.80, 0.60, 0.22)
# middle of the strip, from its waist to the tip and round: along the housing from the tip, height over the housing
PROFILE = [(0.86, -0.50), (0.86, -0.15), (0.84, -0.09), (0.78, -0.055), (0.25, 0.075), (0.17, 0.11), (0.115, 0.16), (0.07, 0.22),
           (0.04, 0.25), (0.0, 0.265), (-0.05, 0.255), (-0.09, 0.23), (-0.12, 0.19), (-0.125, 0.14), (-0.105, 0.09), (-0.03, -0.06),
           (0.03, -0.17)]


def polygon(points):
    """Closed wire through 3D points."""
    w = BRepBuilderAPI_MakePolygon()
    for p in points:
        w.Add(gp_Pnt(*p))
    w.Close()
    return w.Wire()


def prism(face, dx: float, dy: float, dz: float):
    return BRepPrimAPI_MakePrism(face, gp_Vec(dx, dy, dz)).Shape()


def outline(m: dict) -> list[tuple[float, float]]:
    """The housing from above, y up: bevel at A1, round corners, a shallow notch in both ends."""
    x, y, r, c = m["size"][0] / 2, m["size"][1] / 2, m["radius"], m["chamfer"]
    deep, half = m["side_notch"][0], m["side_notch"][1] / 2

    def corner(cx: float, cy: float, start: int) -> list[tuple[float, float]]:
        turns = [math.radians(start + a) for a in range(0, 91, 15)]
        return [(cx + r * math.cos(a), cy + r * math.sin(a)) for a in turns]

    right = [(x, -half), (x - deep, -half), (x - deep, half), (x, half)]
    left = [(-x, half), (-x + deep, half), (-x + deep, -half), (-x, -half)]
    return [*corner(x - r, -y + r, 270), *right, *corner(x - r, y - r, 0), (-x + c, y), (-x, y - c), *left, *corner(-x + r, -y + r, 180)]


def housing(m: dict):
    """The plate, with an opening for every contact and screw."""
    face = BRepBuilderAPI_MakeFace(polygon([(x, y, 0) for x, y in outline(m)]))
    near, far, wide = m["pocket"]
    for x, y, side in m["contacts"]:                        # KiCad's y points down
        a, b = sorted((x - side * near, x - side * far))
        ring = [(a, -y - wide / 2, 0), (a, -y + wide / 2, 0), (b, -y + wide / 2, 0), (b, -y - wide / 2, 0)]  # clockwise: a hole
        face.Add(polygon(ring))
    for x, y, _ in m["holes"]:
        circle = gp_Circ(gp_Ax2(gp_Pnt(x, -y, 0), gp_Dir(0, 0, -1)), m["peg"]["hole"] / 2)
        face.Add(BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(circle).Edge()).Wire())
    return prism(face.Face(), 0, 0, m["size"][2])


def peg(x: float, y: float, d: float, m: dict, z: float, up: int):
    """The collar round a screw on one side of the housing."""
    r0, r1, (inset, tall), long = m["peg"]["hole"] / 2, d / 2, m["peg"]["bevel"], m["peg"]["long"]
    side = [(r0, 0), (r1, 0), (r1, long - tall), (r1 - inset, long), (r0, long)]
    face = BRepBuilderAPI_MakeFace(polygon([(x + r, -y, z + up * h) for r, h in side])).Face()
    return BRepPrimAPI_MakeRevol(face, gp_Ax1(gp_Pnt(x, -y, 0), gp_Dir(0, 0, 1))).Shape()


def contact(m: dict):
    """One spring with its tip at x = 0, pointing to +x."""
    wide, thick, high = m["contact"]["width"], m["contact"]["thick"], m["size"][2]
    top = [(-x, high + z) for x, z in PROFILE]
    low = [(-x, max(-z, thick / 2)) for x, z in PROFILE[1:-3]]           # pressed flat, without the curl
    path = low[::-1] + top
    sides: tuple[list, list] = ([], [])
    for i, (x, z) in enumerate(path):
        (x0, z0), (x1, z1) = path[max(i - 1, 0)], path[min(i + 1, len(path) - 1)]
        n = math.hypot(x1 - x0, z1 - z0)
        for s, out in zip((1, -1), sides):
            out.append((x - s * (z1 - z0) / n * thick / 2, -wide / 2, z + s * (x1 - x0) / n * thick / 2))
    return prism(BRepBuilderAPI_MakeFace(polygon(sides[0] + sides[1][::-1])).Face(), 0, wide, 0)


def place(x: float, y: float, side: int) -> TopLoc_Location:
    t, turn = gp_Trsf(), gp_Trsf()
    t.SetTranslation(gp_Vec(x, -y, 0))
    if side < 0:
        turn.SetRotation(gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1)), math.pi)
    return TopLoc_Location(t.Multiplied(turn))


def connector(m: dict) -> tuple[list, dict]:
    """[(shape, colour), ...] and where to repeat them, for common.step.write."""
    pegs = [peg(x, y, d, m, z, up) for (x, y, _), d in zip(m["holes"], m["pegs"]) for z, up in ((m["size"][2], 1), (0, -1))]
    shapes = [(contact(m), GOLD), (housing(m), BLACK), *((p, BLACK) for p in pegs)]
    return shapes, {0: [place(*c) for c in m["contacts"]]}
