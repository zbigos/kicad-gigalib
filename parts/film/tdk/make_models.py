#!/usr/bin/env python3
"""Draw the B32652 3D models from its dimensions (cadquery-ocp). Existing files are kept without --force."""
import sys

from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt

from generate import FPLIB, HERE, load  # also puts the repository on the path

from common.step import box, write

CASE, RESIN, TIN = (0.85, 0.66, 0.10), (0.70, 0.55, 0.12), (0.78, 0.79, 0.80)


def build(p: dict) -> list:
    """Plastic box with its resin seal showing at the bottom, and two straight leads."""
    hl, hw, h, x = p["length"] / 2, p["width"] / 2, p["height"], p["pitch"] / 2
    shapes = [(box(-hl, -hw, 0.5, hl, hw, h), CASE), (box(-hl + 0.8, -hw + 0.8, 0.2, hl - 0.8, hw - 0.8, 0.5), RESIN)]
    for s in (-1, 1):
        axis = gp_Ax2(gp_Pnt(s * x, 0, -3.0), gp_Dir(0, 0, 1))
        shapes.append((BRepPrimAPI_MakeCylinder(axis, p["lead_d"] / 2, 3.2).Shape(), TIN))
    return shapes


if __name__ == "__main__":
    for pkg in load()["packages"].values():
        dst = HERE / "3dmodels" / f"{FPLIB}.3dshapes" / f"{pkg['name']}.step"
        if "--force" in sys.argv or not dst.exists():
            write(build(pkg), dst)
            print(dst.name)
