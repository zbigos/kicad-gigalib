#!/usr/bin/env python3
"""Draw the FL2015 3D model from the package 1 outline (cadquery-ocp). Existing files are kept without --force."""
import sys

from generate import FPLIB, HERE, load, pads  # also puts the repository on the path

from common.moulded import gull
from common.solder import build_all
from common.step import box, write

PLASTIC, FERRITE = (0.08, 0.08, 0.09), (0.25, 0.25, 0.27)
COPPER, TIN = (0.72, 0.42, 0.20), (0.78, 0.79, 0.80)


def build(p: dict) -> list:
    """Base with end walls, six wound sections between flanges, the core on top and ten-position leads."""
    hx, hy = p["body"][0] / 2, p["body"][1] / 2
    shapes = [(box(-hx, -hy, 0.66, hx, hy, 1.6), PLASTIC)]
    shapes += [(box(s * (hx - 1.4), -hy, 1.6, s * hx, hy, 5.35), PLASTIC) for s in (-1, 1)]
    left, right = -hx + 1.4, hx - 1.4
    step = (right - left) / 6
    for i in range(7):                                   # flanges
        x = left + i * step
        shapes.append((box(max(left, x - 0.25), -6.4, 1.6, min(right, x + 0.25), 6.4, 6.9), PLASTIC))
    for i in range(6):                                   # winding sections
        x = left + i * step
        shapes.append((box(x + 0.25, -6.0, 1.6, x + step - 0.25, 6.0, 6.5 - 0.15 * (i % 2)), COPPER))
    shapes.append((box(left, -3.5, 6.9, right, 3.5, 7.87), FERRITE))
    for _, x, y in pads(p):
        s = 1 if x > 0 else -1
        shapes.append((gull(s, s * hx, s * 24.51 / 2, 1.13, -y, 0.7, 0.2, 1.2), TIN))
    return shapes


if __name__ == "__main__":
    pkg = load()["package"]
    dst = HERE / "3dmodels" / f"{FPLIB}.3dshapes" / f"{pkg['name']}.step"
    if "--force" in sys.argv or not dst.exists():
        write(build(pkg), dst)
        print("1 model written")
    build_all(HERE / "data" / "generated" / "solder.json", HERE / "3dmodels", "--force" in sys.argv)
