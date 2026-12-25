#!/usr/bin/env python3
"""Build the Littelfuse resettable fuse 3D models.

Not vendor models: a grey body with a green top, tin end terminals and their half-round
notches, at the datasheet's mid size, with the trip current printed on top (the
real parts carry an LF code instead). Run generate.py first.

    pip install cadquery-ocp
    python parts/fuses/littelfuse/make_models.py            # missing models only
    python parts/fuses/littelfuse/make_models.py --force    # all
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from OCP.BRepAlgoAPI import BRepAlgoAPI_Common, BRepAlgoAPI_Cut
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from common.marking import text_solid  # noqa: E402
from common.step import box, write  # noqa: E402

TIN = (0.80, 0.80, 0.82)
GREEN = (0.05, 0.40, 0.18)       # the top face only
GRAY = (0.45, 0.45, 0.47)        # sides and bottom
MASK = 0.02                      # thickness of the green top layer, mm
INK = (0.90, 0.90, 0.88)
SKIN = 0.03          # terminal plating thickness, mm


def cylinder(x: float, r: float, z0: float, z1: float):
    return BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(x, 0, z0), gp_Dir(0, 0, 1)), r, z1 - z0).Shape()


def cut(a, b):
    return BRepAlgoAPI_Cut(a, b).Shape()


def build(L: float, W: float, T: float, D: float, E: float, text: str) -> list:
    """L along X (terminals at +-X), W along Y. The top of the body is at T; the lettering stands on it."""
    body = box(-L / 2, -W / 2, 0, L / 2, W / 2, T)
    tin = []
    for s in (-1, 1):
        x0, x1 = sorted((s * L / 2, s * (L / 2 - D)))
        notch = cylinder(s * L / 2, E, -1, T + 1)
        body = cut(body, notch)
        for z0, z1 in ((0, SKIN), (T - SKIN, T)):                      # top and bottom pads
            plate = cut(box(x0, -W / 2, z0, x1, W / 2, z1), notch)
            body = cut(body, plate)
            tin.append(plate)
        wall = cut(cylinder(s * L / 2, E + SKIN, SKIN, T - SKIN), notch)       # plated notch
        wall = BRepAlgoAPI_Common(wall, box(-L / 2, -W / 2, 0, L / 2, W / 2, T)).Shape()
        body = cut(body, wall)
        tin.append(wall)
    mark = text_solid(text, 0, 0, T, max_h=1.0, max_w=L - 2 * D - min(0.3, 0.1 * L))
    top = box(-L / 2, -W / 2, T - MASK, L / 2, W / 2, T)
    green = BRepAlgoAPI_Common(body, top).Shape()
    return [(cut(body, top), GRAY), (green, GREEN)] + [(t, TIN) for t in tin] + [(mark, INK)]


def main() -> None:
    ap = argparse.ArgumentParser(description="Build the Littelfuse fuse 3D models.")
    ap.add_argument("--force", action="store_true", help="rebuild models that already exist")
    ap.add_argument("--out", type=Path, default=HERE / "3dmodels")
    args = ap.parse_args()
    n = 0
    for name, m in json.loads((HERE / "data" / "generated" / "models.json").read_text()).items():
        dst = args.out / "Littelfuse_Fuses.3dshapes" / f"{name}.step"
        if dst.exists() and not args.force:
            continue
        write(build(**m), dst)
        n += 1
    print(f"{n} fuse models written")


if __name__ == "__main__":
    main()
