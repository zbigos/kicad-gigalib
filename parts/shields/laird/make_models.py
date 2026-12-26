#!/usr/bin/env python3
"""Draw the frames and covers of Laird's BMI-S shields from their dimensions.

Outer sizes, heights, material and castellations follow the drawings. Dimples, latches
and lettering are left out; the holes of a cover are a regular grid, not the drawn pattern.

    python parts/shields/laird/make_models.py [--force]
"""
from __future__ import annotations

import argparse
import math
import sys
import tomllib
from pathlib import Path
from typing import Any

from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(REPO))
from common import step  # noqa: E402

TIN = (0.80, 0.80, 0.80)
BOSS = 3.0            # radius of the pick-up disc (6.00 mm on the drawings)

Shield = dict[str, Any]


def cut(a: Any, b: Any) -> Any:
    """a without b."""
    return BRepAlgoAPI_Cut(a, b).Shape()


def fuse(a: Any, b: Any) -> Any:
    """a and b as one solid."""
    return BRepAlgoAPI_Fuse(a, b).Shape()


def cylinder(x: float, y: float, z: float, r: float, h: float) -> Any:
    """An upright cylinder."""
    return BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(x, y, z), gp_Dir(0, 0, 1)), r, h).Shape()


def block(hx: float, hy: float, z0: float, z1: float) -> Any:
    """A box centred on the origin in X and Y."""
    return step.box(-hx, -hy, z0, hx, hy, z1)


def frame(s: Shield, common: dict[str, Any]) -> Any:
    """Walls with a notch over every gap of the land, a top rim, and the pick-up cross."""
    x, y, h = s["frame"]
    t, rim = common["wall"], s["rim"]
    hx, hy = x / 2, y / 2
    top = cut(block(hx, hy, h - t, h), block(hx - rim, hy - rim, h - t - 1, h + 1))
    top = fuse(top, step.box(-hx + rim / 2, -rim / 2, h - t, hx - rim / 2, rim / 2, h))
    top = fuse(top, step.box(-rim / 2, -hy + rim / 2, h - t, rim / 2, hy - rim / 2, h))
    top = fuse(top, cylinder(0, 0, h - t, BOSS, t))
    walls = cut(block(hx, hy, 0, h - t), block(hx - t, hy - t, -1, h))
    for axis, runs in enumerate((s["xs"], s["ys"])):
        half = runs[-1] / 2
        for a, b in zip(runs[1:-1:2], runs[2:-1:2]):       # the gaps between the pads
            lo, hi = a - half - 0.4, b - half + 0.4        # the pads reach 0.4 past each tooth
            slot = (step.box(lo, -hy - 1, -1, hi, hy + 1, common["notch"]) if axis == 0
                    else step.box(-hx - 1, lo, -1, hx + 1, hi, common["notch"]))
            walls = cut(walls, slot)
    return fuse(walls, top)


def hole_positions(size: float, pitch: float, edge: float) -> list[float]:
    """Centres of a row of holes, centred, no closer than edge to the sides."""
    n = int(math.floor((size - 2 * edge) / pitch + 1e-6)) + 1
    return [(i - (n - 1) / 2) * pitch for i in range(n)]


def cover(s: Shield, holes: bool = True) -> Any:
    """A lid with its skirt, seated on the frame."""
    x, y, h = s["cover"]
    t = s["cover_t"]
    top = s["frame"][2] + t
    lid = cut(block(x / 2, y / 2, top - h, top), block(x / 2 - t, y / 2 - t, top - h - 1, top - t))
    if holes:
        hd = s["holes"]
        for px in hole_positions(x, hd["px"], hd["edge"]):
            for py in hole_positions(y, hd["py"], hd["edge"]):
                if math.hypot(px, py) > BOSS + hd["d"]:    # solid middle for the nozzle
                    lid = cut(lid, cylinder(px, py, top - t - 0.5, hd["d"] / 2, t + 1))
    return lid


def main() -> None:
    """Write the STEP models that are missing (all of them with --force)."""
    ap = argparse.ArgumentParser(description="Draw the Laird shield models.")
    ap.add_argument("--force", action="store_true", help="rebuild existing models")
    args = ap.parse_args()
    meta = tomllib.loads((HERE / "data" / "shields.toml").read_text(encoding="utf-8"))
    out = HERE / "3dmodels" / "Laird_Shields.3dshapes"
    written = 0
    for s in meta["shield"]:
        for kind in ("F", "C"):
            dst = out / f"Laird_BMI-S-{s['number']}-{kind}.step"
            if dst.exists() and not args.force:
                continue
            shape = frame(s, meta["common"]) if kind == "F" else cover(s)
            step.write([(shape, TIN)], dst, compact=True)
            written += 1
    print(f"{written} shield models written")


if __name__ == "__main__":
    main()
