#!/usr/bin/env python3
"""Draw the SMA 3D model from the outline drawing (cadquery-ocp). Existing files are kept without --force."""
import sys

from generate import FPLIB, HERE, load  # also puts the repository on the path

from common.solder import build_all
from common.step import box, write

BODY, BAND, TIN = (0.12, 0.12, 0.13), (0.62, 0.62, 0.60), (0.78, 0.79, 0.80)


def build(p: dict) -> list:
    """Moulded body, the cathode band on top and the two leads folded under it."""
    hx, hy, top = p["body"][0] / 2, p["body"][1] / 2, p["height"]
    half, w, t, foot = p["span"] / 2, p["lead_w"] / 2, p["t"], p["foot"]
    shapes = [(box(-hx, -hy, p["standoff"], hx, hy, top), BODY),
              (box(-hx + 0.45, -hy, top - 0.002, -hx + 1.05, hy, top + 0.006), BAND)]
    for s in (-1, 1):
        shapes += [(box(s * hx, -w, 1.0, s * half, w, 1.0 + t), TIN),
                   (box(s * (half - t), -w, 0, s * half, w, 1.0 + t), TIN),
                   (box(s * (half - foot), -w, 0, s * half, w, p["standoff"]), TIN)]
    return shapes


if __name__ == "__main__":
    pkg = load()["package"]
    dst = HERE / "3dmodels" / f"{FPLIB}.3dshapes" / f"{pkg['name']}.step"
    if "--force" in sys.argv or not dst.exists():
        write(build(pkg), dst)
        print("1 model written")
    build_all(HERE / "data" / "generated" / "solder.json", HERE / "3dmodels", "--force" in sys.argv)
