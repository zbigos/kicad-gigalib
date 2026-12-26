#!/usr/bin/env python3
"""Draw the axial and 2512 3D models from their dimensions (cadquery-ocp). Existing files are kept without --force."""
import sys

from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder, BRepPrimAPI_MakeSphere
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt

from generate import FPLIB, HERE, load  # also puts the repository on the path

from common.solder import build_all
from common.step import box, write

BLUE, TIN = (0.55, 0.72, 0.85), (0.78, 0.79, 0.80)
ALUMINA, FILM = (0.92, 0.92, 0.90), (0.10, 0.22, 0.18)


def cylinder(start: tuple, axis: tuple, radius: float, length: float):
    """A cylinder from start along axis."""
    return BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(*start), gp_Dir(*axis)), radius, length).Shape()


def build(p: dict) -> list:
    """Light blue body with swollen end caps and leads bent into the holes. No colour bands: two values share it."""
    r, half, x, lead = p["body_d"] / 2, p["body_l"] / 2, p["pitch"] / 2, p["lead_d"] / 2
    shapes = [(cylinder((-half + 2, 0, r), (1, 0, 0), r * 0.85, 2 * half - 4), BLUE)]
    shapes += [(cylinder((s * half, 0, r), (-s, 0, 0), r, 2), BLUE) for s in (-1, 1)]
    for s in (-1, 1):
        shapes.append((cylinder((s * half, 0, r), (s, 0, 0), lead, x - half), TIN))
        shapes.append((cylinder((s * x, 0, r), (0, 0, -1), lead, r + 3.0), TIN))
        shapes.append((BRepPrimAPI_MakeSphere(gp_Pnt(s * x, 0, r), lead).Shape(), TIN))
    return shapes


def build_chip(p: dict) -> list:
    """Alumina substrate, the glazed element on top and a wraparound termination on each end."""
    hx, hy, top, t = p["body"][0] / 2, p["body"][1] / 2, p["height"], p["terminal"]
    shapes = [(box(-hx + t, -hy, 0, hx - t, hy, top - 0.04), ALUMINA),
              (box(-hx + t, -hy + 0.2, top - 0.042, hx - t, hy - 0.2, top), FILM)]
    shapes += [(box(s * (hx - t), -hy, 0, s * hx, hy, top), TIN) for s in (-1, 1)]
    return shapes


if __name__ == "__main__":
    packages = load()["packages"]
    folder = HERE / "3dmodels" / f"{FPLIB}.3dshapes"
    for key, maker in (("axial", build), ("chip", build_chip)):
        dst = folder / f"{packages[key]['name']}.step"
        if "--force" in sys.argv or not dst.exists():
            write(maker(packages[key]), dst)
    build_all(HERE / "data" / "generated" / "solder.json", HERE / "3dmodels", "--force" in sys.argv)
