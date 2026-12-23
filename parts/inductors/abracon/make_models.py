#!/usr/bin/env python3
"""Build the Abracon inductor 3D models and their solder models.

Not vendor models: drawn from the datasheet dimensions, a dark moulded body with
two terminals underneath and the white polarity dot on top, at pin 1 (-X).
Run generate.py first.

    pip install cadquery-ocp
    python parts/inductors/abracon/make_models.py            # missing models only
    python parts/inductors/abracon/make_models.py --force
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[2])]
import generate  # noqa: E402
from common.solder import build_all  # noqa: E402
from common.step import box, rounded, write  # noqa: E402

BODY, TIN, WHITE = (0.19, 0.19, 0.19), (0.80, 0.80, 0.82), (0.90, 0.90, 0.90)
FOOT = 0.05          # terminal thickness; not dimensioned, scaled off the front view
INK = 0.01           # dot height


def build(p: dict) -> list:
    hx, hy, top, dot = p["body_l"] / 2, p["body_w"] / 2, p["height"] - INK, p["dot"]
    body = rounded(box(-hx, -hy, FOOT, hx, hy, top), 0.03)
    feet = [box(min(s * hx, s * (hx - p["terminal_l"])), -hy + 0.01, 0,
                max(s * hx, s * (hx - p["terminal_l"])), hy - 0.01, FOOT + 0.05) for s in (-1, 1)]
    for foot in feet:
        body = BRepAlgoAPI_Cut(body, foot).Shape()
    ink = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(dot["x"], dot["y"], top), gp_Dir(0, 0, 1)), dot["d"] / 2, INK).Shape()
    return [(body, BODY), (ink, WHITE)] + [(foot, TIN) for foot in feet]


def main() -> None:
    ap = argparse.ArgumentParser(description="Build the Abracon inductor 3D models.")
    ap.add_argument("--force", action="store_true", help="rebuild models that already exist")
    ap.add_argument("--out", type=Path, default=HERE / "3dmodels")
    args = ap.parse_args()
    n = 0
    for mpn, p in generate.load().items():
        dst = args.out / f"{generate.LIB}.3dshapes" / f"{generate.package(mpn, p).footprint}.step"
        if dst.exists() and not args.force:
            continue
        write(build(p), dst)
        n += 1
    k = build_all(HERE / "data" / "generated" / "solder.json", args.out, args.force)
    print(f"{n} part models, {k} solder models written")


if __name__ == "__main__":
    main()
