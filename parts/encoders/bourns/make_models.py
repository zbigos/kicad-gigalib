#!/usr/bin/env python3
"""Draw the PEC11R encoders from the datasheet's dimensions (cadquery-ocp).

    python parts/encoders/bourns/make_models.py            # missing models only
    python parts/encoders/bourns/make_models.py --force
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))

from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse  # noqa: E402
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon  # noqa: E402
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCone, BRepPrimAPI_MakeCylinder, BRepPrimAPI_MakePrism  # noqa: E402
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt, gp_Vec  # noqa: E402

from common.step import box, write  # noqa: E402

# Colours as in the photo on page 1 of the datasheet.
NICKEL, ZINC, SHAFT, TIN = (0.72, 0.71, 0.67), (0.45, 0.49, 0.54), (0.90, 0.90, 0.92), (0.86, 0.85, 0.80)
PLASTIC, WAFER = (0.05, 0.05, 0.08), (0.02, 0.38, 0.24)
# Not dimensioned: read off the drawing.
WAFER_H, PLATE, SIDE = 0.9, 0.7, 0.5              # contact wafer, front plate, side plates (thickness)
SHEET, BEND = 0.3, {1: 2.9, -1: 1.5}              # pins: thickness, and height of the bend (signal side, switch side)
NECK_R, NECK_H = 1.7, 0.9                         # narrow part of the shaft over the bushing
RIVETS = (5.2, 4.3)


def cylinder(x: float, y: float, z0: float, z1: float, r: float):
    return BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(x, y, z0), gp_Dir(0, 0, 1)), r, z1 - z0).Shape()


def cone(x: float, y: float, z0: float, z1: float, r0: float, r1: float):
    return BRepPrimAPI_MakeCone(gp_Ax2(gp_Pnt(x, y, z0), gp_Dir(0, 0, 1)), r0, r1, z1 - z0).Shape()


def fuse(first, *others):
    for other in others:
        first = BRepAlgoAPI_Fuse(first, other).Shape()
    return first


def pin(x: float, y: float, inward: int, edge: float, b: dict):
    """A flat pin beside the body, bent into it."""
    w, t, top = b["pin_width"] / 2, SHEET / 2, BEND[inward]
    x0, x1 = sorted((x - inward * t, edge + inward * 0.4))
    return fuse(box(x - t, y - w, -b["pin_length"], x + t, y + w, top), box(x0, y - w, top - SHEET, x1, y + w, top))


def plate(cx: float, cy: float, b: dict):
    """The front plate with its two sides folded down, and the mounting legs: through the slots, with the knee under the board."""
    w, d, h, out = b["size"][0] / 2, b["size"][1] / 2, b["height"], b["leg_spread"] / 2
    shape = fuse(box(cx - w, cy - d, h - PLATE, cx + w, cy + d, h), cylinder(cx, cy, h - 0.1, h + 0.25, 4.5))
    for side in (-1, 1):
        y0, y1 = sorted((cy + side * (d - SIDE), cy + side * d))
        poly = BRepBuilderAPI_MakePolygon()
        for v, z in ((d - SIDE, 2.8), (d, 2.8), (d, -1.65), (out, -2.3), (6.5, -3.2), (6.1, -3.0), (out - 0.6, -2.3), (d - SIDE, -1.8)):
            poly.Add(gp_Pnt(cx - b["leg"] / 2, cy + side * v, z))
        poly.Close()
        leg = BRepPrimAPI_MakePrism(BRepBuilderAPI_MakeFace(poly.Wire()).Face(), gp_Vec(b["leg"], 0, 0)).Shape()
        shape = fuse(shape, box(cx - 5.2, y0, 2.4, cx + 5.2, y1, h - 0.1), leg)
    return shape


def bushing(cx: float, cy: float, z: float, length: float, b: dict):
    """The thread as a stack of rings, not a helix."""
    r, pitch, core = b["bushing"] / 2, b["thread_pitch"], b["bushing"] / 2 - 0.4
    rings, z0 = [], z + 0.7
    while z0 + pitch <= z + length + 1e-6:
        rings += [cone(cx, cy, z0, z0 + pitch / 2, core, r), cone(cx, cy, z0 + pitch / 2, z0 + pitch, r, core)]
        z0 += pitch
    return BRepAlgoAPI_Cut(fuse(cylinder(cx, cy, z, z + length, core), *rings), cylinder(cx, cy, z - 1, z + 50, b["shaft"] / 2 - 0.2)).Shape()


def shaft(cx: float, cy: float, z: float, m: dict):
    """The shaft with its chamfer, its flat towards the signal pins and the narrow part over the bushing."""
    b, top, low = m["body"], z + m["length"], z + m["thread"] + NECK_H
    r, c = b["shaft"] / 2, b["chamfer"]
    body = fuse(cylinder(cx, cy, low, top - c, r), cone(cx, cy, top - c, top, r, r - c))
    body = BRepAlgoAPI_Cut(body, box(cx - 5, cy - 5, top - m["flat_length"], cx - (b["flat"] - r), cy + 5, top + 1)).Shape()
    return fuse(body, cylinder(cx, cy, z, low + 0.1, NECK_R))


def encoder(m: dict) -> list:
    """Every solid of the encoder with its colour. y up, pin A at 0, 0."""
    b, land = m["body"], m["land"]
    cx, cy, h = -land["signal_x"], -land["pitch"], b["height"]
    w, d = b["size"][0] / 2 - 0.1, b["size"][1] / 2 - SIDE
    out = [(box(cx - w + 0.4, cy - d, 0, cx + w - 0.4, cy + d, WAFER_H), WAFER), (box(cx - w, cy - d, WAFER_H, cx + w, cy + d, h - PLATE), PLASTIC),
           (plate(cx, cy, b), NICKEL), (bushing(cx, cy, h, m["thread"], b), ZINC), (shaft(cx, cy, h, m), SHAFT)]
    out += [(cylinder(cx + sx * RIVETS[0], cy + sy * RIVETS[1], h - 0.3, h + 0.03, 0.5), PLASTIC) for sx in (-1, 1) for sy in (-1, 1)]
    out += [(pin(0, -y, 1, cx - w, b), TIN) for y in (0, 2.5, 5)]
    return out + [(pin(cx + land["switch_x"], -y, -1, cx + w, b), TIN) for y in (0, 5)]


def main() -> None:
    lib = next((HERE / "footprints").glob("*.pretty")).stem
    out = HERE / "3dmodels" / f"{lib}.3dshapes"
    out.mkdir(parents=True, exist_ok=True)
    for name, m in json.loads((HERE / "data" / "generated" / "models.json").read_text(encoding="utf-8")).items():
        if "--force" in sys.argv or not (out / f"{name}.step").exists():
            write(encoder(m), out / f"{name}.step", compact=True)
            print(name)


if __name__ == "__main__":
    main()
