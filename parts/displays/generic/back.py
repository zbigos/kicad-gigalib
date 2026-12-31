"""The open back of the display (board, traces, see-through epoxy) and the part
number on its side. The traces are for looks, not the real wiring.

Used by make_models.py.
"""
from __future__ import annotations

import math

from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
from OCP.gp import gp_Ax1, gp_Ax2, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec

from common.marking import text_solid
from common.step import box

BOARD, EPOXY, GOLD = (0.10, 0.13, 0.08), (0.01, 0.01, 0.01), (0.80, 0.62, 0.28)
CLEAR = 0.01          # epoxy kept this far off the walls and the board
TRACE, COPPER = 0.22, 0.08     # trace width and thickness


def disc(x: float, y: float, z: float, r: float, h: float):
    """A cylinder of radius r from z upwards."""
    return BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(x, y, z), gp_Dir(0, 0, 1)), r, h).Shape()


def track(points: list[tuple[float, float]], z: float) -> list:
    """A trace along a polyline: one bar per leg, a dot on every corner."""
    out = [disc(x, y, z, TRACE / 2, COPPER) for x, y in points]
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        turn = gp_Trsf()
        turn.SetRotation(gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1)), math.atan2(y1 - y0, x1 - x0))
        move = gp_Trsf()
        move.SetTranslation(gp_Vec(x0, y0, 0))
        leg = box(0, -TRACE / 2, z, math.dist((x0, y0), (x1, y1)), TRACE / 2, z + COPPER)
        out.append(BRepBuilderAPI_Transform(leg, move.Multiplied(turn), True).Shape())
    return out


def traces(pins: dict[int, tuple[float, float]], z: float) -> list:
    """A pad per pin, a fan into buses running along the board, and LED bond pads."""
    out = []
    for n, (x, y) in pins.items():
        y = -y                                       # footprint y is down, model y is up
        s = 1 if y > 0 else -1
        lane = s * (0.55 + 0.42 * ((n - 1) % 6))
        side = -1 if x < 0 else 1
        end = side * (15.0 + 1.3 * ((n * 5) % 6))
        knee = x + side * (abs(y - lane) - 1.0)      # a 45 degree run down to the lane
        out.append(disc(x, y, z, 0.6, COPPER))
        out += track([(x, y), (x, y - s), (knee, lane), (end, lane)], z)
    for digit in range(6):
        cx = (digit - 2.5) * 8.0
        for i in range(5):
            x = cx - 2.4 + 1.2 * i
            for s in (-1, 1):
                out.append(box(x - 0.3, s * 3.55 - 0.3, z, x + 0.3, s * 3.55 + 0.3, z + COPPER))
                out += track([(x, s * 3.55), (x + 0.6, s * 4.15), (x + 0.6, s * 4.9)], z)
    out += [box(19.5 + 0.7 * i, -2.6, z, 19.9 + 0.7 * i, 2.6, z + COPPER) for i in range(4)]
    return out


def back(meta: dict, pins: dict[int, tuple[float, float]]) -> list:
    """[(shape, colour), ...] inside the shell."""
    body, shell = meta["body"], meta["shell"]
    hx = body["length"] / 2 - shell["wall"] - CLEAR
    hy = body["width"] / 2 - shell["wall"] - CLEAR
    z0, z1 = shell["board"]
    board = box(-hx, -hy, z0, hx, hy, z1)
    epoxy = box(-hx, -hy, shell["epoxy_bottom"], hx, hy, z0 - CLEAR)
    radius = meta["pins"]["diameter"] / 2
    for x, y in pins.values():                       # the epoxy flows round the pins
        hole = disc(x, -y, 0, radius + CLEAR, z0)
        epoxy = BRepAlgoAPI_Cut(epoxy, hole).Shape()
    copper = [(t, GOLD) for t in traces(pins, z0 - COPPER - CLEAR)]
    return [(board, BOARD), (epoxy, (*EPOXY, shell["epoxy_opacity"])), *copper]


def marking(text: str, hy: float, z: float):
    """The part number standing on the long side below pin 1 (model y = -hy)."""
    flat = text_solid(text, 0, 0, 0, 2.4, 20)
    stand = gp_Trsf()
    stand.SetRotation(gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(1, 0, 0)), math.pi / 2)
    move = gp_Trsf()
    move.SetTranslation(gp_Vec(0, -hy, z))
    return BRepBuilderAPI_Transform(flat, move.Multiplied(stand), True).Shape()
