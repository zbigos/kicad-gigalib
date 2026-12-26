#!/usr/bin/env python3
"""Draw the two TO-220 models from data/to220.toml (cadquery-ocp). Existing files are kept without --force."""
import sys

from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt

from generate_to220 import FPLIB, HERE, load  # also puts the repository on the path

from common.step import box, write

PLASTIC, TIN = (0.08, 0.08, 0.09), (0.78, 0.79, 0.80)


def holed(solid, start: tuple, axis: tuple, radius: float, length: float):
    """solid with a round hole cut along axis."""
    hole = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(*start), gp_Dir(*axis)), radius, length).Shape()
    return BRepAlgoAPI_Cut(solid, hole).Shape()


def upright(d: dict) -> list:
    """Standing on its leads, tab at +y (the footprint's -y)."""
    o, z = d["outline"], d["upright"]["standoff"]
    hx, back, front = o["E"] / 2, o["A2"], o["A2"] - o["A"]
    tab = box(-hx, back - o["A1"], z, hx, back, z + o["D"])
    tab = holed(tab, (0, back + 1, z + o["D"] - o["Q"]), (0, -1, 0), o["P"] / 2, o["A1"] + 2)
    shapes = [(tab, TIN), (box(-hx, front, z, hx, back - o["A1"], z + o["D1"]), PLASTIC)]
    t = o["c"] / 2
    for x in (-o["e"], 0, o["e"]):
        shapes.append((box(x - o["b1"] / 2, -t, z - o["L1"] + 0.4, x + o["b1"] / 2, t, z), TIN))
        shapes.append((box(x - o["b"] / 2, -t, -3.2, x + o["b"] / 2, t, z - o["L1"] + 0.4), TIN))
    return shapes


def cutout(d: dict) -> list:
    """Flat, metal face at the heatsink depth below the board top (z = 0), leads bent up through the holes from below."""
    o, v = d["outline"], d["cutout"]
    hx, z, near = o["E"] / 2, -v["heatsink"], v["bend"]            # model y is the footprint's -y
    far = near + o["D"]
    tab = box(-hx, near, z, hx, far, z + o["A1"])
    tab = holed(tab, (0, far - o["Q"], z - 1), (0, 0, 1), o["P"] / 2, o["A1"] + 2)
    shapes = [(tab, TIN), (box(-hx, near, z + o["A1"], hx, near + o["D1"], z + o["A"]), PLASTIC)]
    lead, t = z + o["A2"], o["c"] / 2
    low, high = min(lead - t, -3.2), max(lead + t, 1.5)          # ends 1.5 above the board, or 3.2 below it
    for x in (-o["e"], 0, o["e"]):
        wide = near - o["L1"] + 0.4
        shapes.append((box(x - o["b1"] / 2, wide, lead - t, x + o["b1"] / 2, near, lead + t), TIN))
        shapes.append((box(x - o["b"] / 2, -t, lead - t, x + o["b"] / 2, wide, lead + t), TIN))
        shapes.append((box(x - o["b"] / 2, -t, low, x + o["b"] / 2, t, high), TIN))
    return shapes


if __name__ == "__main__":
    data = load()
    for key, maker in (("upright", upright), ("cutout", cutout)):
        dst = HERE / "3dmodels" / f"{FPLIB}.3dshapes" / f"{data[key]['name']}.step"
        if "--force" in sys.argv or not dst.exists():
            write(maker(data), dst)
