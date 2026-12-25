#!/usr/bin/env python3
"""Draw the FBGA models from data/ddr3.toml (cadquery-ocp). Existing files are kept without --force."""
import sys

from generate import FPLIB, HERE, balls, load  # also puts the repository on the path

from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder, BRepPrimAPI_MakeSphere
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt

from common.step import box, write

MOULD, TIN, DOT = (0.11, 0.11, 0.12), (0.78, 0.78, 0.76), (0.32, 0.32, 0.32)


def model(p: dict) -> list:
    """Balls, the body above them and a dot at ball A1."""
    (bx, by), z0, z1, r = p["body"], p["standoff"], p["height"], p["ball"] / 2
    shapes = [(box(-bx / 2, -by / 2, z0, bx / 2, by / 2, z1), MOULD)]
    for _, x, y in balls(p):                                # footprint y points down, model y up
        ball = BRepPrimAPI_MakeSphere(gp_Pnt(x, -y, z0 / 2), r).Shape() if r <= z0 / 2 else \
            BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(x, -y, 0), gp_Dir(0, 0, 1)), r, z0).Shape()
        shapes.append((ball, TIN))
    dot = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(-bx / 2 + 0.8, by / 2 - 0.8, z1 - 0.01), gp_Dir(0, 0, 1)), 0.3, 0.015)
    return shapes + [(dot.Shape(), DOT)]


def main() -> None:
    """Write the missing models."""
    n = 0
    for p in load()["packages"].values():
        dst = HERE / "3dmodels" / f"{FPLIB}.3dshapes" / f"{p['name']}.step"
        if "--force" in sys.argv or not dst.exists():
            write(model(p), dst, compact=True)
            n += 1
    print(f"{n} models written")


if __name__ == "__main__":
    main()
