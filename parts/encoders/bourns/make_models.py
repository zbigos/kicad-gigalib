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

METAL, SHAFT, PLASTIC, TIN = (0.62, 0.62, 0.64), (0.75, 0.75, 0.77), (0.08, 0.08, 0.08), (0.8, 0.8, 0.78)
BASE = 1.2                                        # height of the plastic under the metal, read off the drawing
SHEET = 0.3                                       # thickness of the pins, read off the drawing


def cylinder(x: float, y: float, z0: float, z1: float, r: float):
    return BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(x, y, z0), gp_Dir(0, 0, 1)), r, z1 - z0).Shape()


def pin(x: float, y: float, inward: int, edge: float, b: dict):
    """A flat pin beside the body, bent into it 3 mm up."""
    w, t = b["pin_width"] / 2, SHEET / 2
    down = box(x - t, y - w, -b["pin_length"], x + t, y + w, 3.2)
    x0, x1 = sorted((x - inward * t, edge + inward * 0.2))
    return BRepAlgoAPI_Fuse(down, box(x0, y - w, 3.2 - SHEET, x1, y + w, 3.2)).Shape()


def leg(x: float, y: float, side: int, b: dict):
    """A mounting leg: straight through the slot, with its knee under the board."""
    out = b["leg_spread"] / 2
    pts = [(5.9, BASE + 0.5), (6.4, BASE + 0.5), (6.4, -1.65), (out, -2.3), (6.5, -3.2), (6.1, -3.0), (out - 0.6, -2.3), (5.9, -1.8)]
    poly = BRepBuilderAPI_MakePolygon()
    for v, z in pts:
        poly.Add(gp_Pnt(x - b["leg"] / 2, y + side * v, z))
    poly.Close()
    return BRepPrimAPI_MakePrism(BRepBuilderAPI_MakeFace(poly.Wire()).Face(), gp_Vec(b["leg"], 0, 0)).Shape()


def encoder(m: dict) -> list:
    """Every solid of the encoder with its colour. y up, pin A at 0, 0."""
    b, land = m["body"], m["land"]
    cx, cy, h, top = -land["signal_x"], -land["pitch"], b["height"], b["height"] + m["length"]
    w, d = b["size"][0] / 2, b["size"][1] / 2
    r, c = b["shaft"] / 2, b["chamfer"]
    shaft = BRepAlgoAPI_Fuse(cylinder(cx, cy, h, top - c, r),
                             BRepPrimAPI_MakeCone(gp_Ax2(gp_Pnt(cx, cy, top - c), gp_Dir(0, 0, 1)), r, r - c, c).Shape()).Shape()
    shaft = BRepAlgoAPI_Cut(shaft, box(cx - 5, cy - 5, top - m["flat_length"], cx - (b["flat"] - r), cy + 5, top + 1)).Shape()
    bushing = BRepAlgoAPI_Cut(cylinder(cx, cy, h, h + m["thread"], b["bushing"] / 2), cylinder(cx, cy, h - 1, h + 50, r)).Shape()
    out = [(box(cx - w + 1.0, cy - d + 0.4, 0, cx + w - 1.0, cy + d - 0.4, BASE), PLASTIC), (box(cx - w, cy - d, BASE, cx + w, cy + d, h), METAL),
           (bushing, METAL), (shaft, SHAFT)]
    out += [(pin(0, -y, 1, cx - w, b), TIN) for y in (0, 2.5, 5)] + [(pin(cx + land["switch_x"], -y, -1, cx + w, b), TIN) for y in (0, 5)]
    return out + [(leg(cx, cy, s, b), METAL) for s in (-1, 1)]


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
