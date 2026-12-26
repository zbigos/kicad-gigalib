#!/usr/bin/env python3
"""Draw the VR37 3D model from its dimensions (cadquery-ocp). Existing files are kept without --force."""
import sys

from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder, BRepPrimAPI_MakeSphere
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt

from generate import FPLIB, HERE, load  # also puts the repository on the path

from common.step import write

BLUE, TIN = (0.55, 0.72, 0.85), (0.78, 0.79, 0.80)
ORANGE, YELLOW = (0.95, 0.45, 0.05), (0.95, 0.82, 0.10)


def cylinder(start: tuple, axis: tuple, radius: float, length: float):
    """A cylinder from start along axis."""
    return BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(*start), gp_Dir(*axis)), radius, length).Shape()


def build(p: dict) -> list:
    """Light blue body with swollen end caps, colour bands for 330k 5 % and leads bent into the holes."""
    r, half, x, lead = p["body_d"] / 2, p["body_l"] / 2, p["pitch"] / 2, p["lead_d"] / 2
    shapes = [(cylinder((-half + 2, 0, r), (1, 0, 0), r * 0.85, 2 * half - 4), BLUE)]
    shapes += [(cylinder((s * half, 0, r), (-s, 0, 0), r, 2), BLUE) for s in (-1, 1)]
    for bx, colour in zip((-3.6, -1.9, -0.6, 2.8), (ORANGE, ORANGE, YELLOW, YELLOW)):    # yellow stands for gold
        radius = r + 0.01 if abs(bx + 0.35) > half - 2 else r * 0.85 + 0.01
        shapes.append((cylinder((bx, 0, r), (1, 0, 0), radius, 0.7), colour))
    for s in (-1, 1):
        shapes.append((cylinder((s * half, 0, r), (s, 0, 0), lead, x - half), TIN))
        shapes.append((cylinder((s * x, 0, r), (0, 0, -1), lead, r + 3.0), TIN))
        shapes.append((BRepPrimAPI_MakeSphere(gp_Pnt(s * x, 0, r), lead).Shape(), TIN))
    return shapes


if __name__ == "__main__":
    pkg = load()["package"]
    dst = HERE / "3dmodels" / f"{FPLIB}.3dshapes" / f"{pkg['name']}.step"
    if "--force" in sys.argv or not dst.exists():
        write(build(pkg), dst)
        print("1 model written")
