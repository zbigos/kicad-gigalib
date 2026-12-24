#!/usr/bin/env python3
"""Build the Murata LQH inductor 3D models.

Not vendor models: a drum core (two ferrite flanges with the winding between
them) with tin electrodes under the lower flange, at the datasheet size. The
LQH66S has a ferrite cup over the winding instead of the upper flange. Run
generate.py first; it writes data/generated/models.json.

    pip install cadquery-ocp
    python parts/inductors/murata/make_models.py            # missing models only
    python parts/inductors/murata/make_models.py --force    # all
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from common.step import box, rounded, write  # noqa: E402

TIN = (0.80, 0.80, 0.82)
FERRITE = (0.30, 0.30, 0.32)
COILS = {"wire": (0.72, 0.42, 0.20), "resin": (0.17, 0.17, 0.18)}      # free choices: Murata gives no colours


def block(lx: float, ly: float, z0: float, z1: float, r: float):
    return rounded(box(-lx / 2, -ly / 2, z0, lx / 2, ly / 2, z1), r)


def build(L: float, W: float, T: float, e: float, ew: float, top: list, coil: str, foot: list | None = None) -> list:
    """L along X (electrodes at +-X), W along Y. Flange heights are proportions of T, taken off the drawings."""
    t = 0.04                                             # electrode thickness
    fl, fw = foot or (L, W)
    h_low, h_top = 0.28 * T, 0.22 * T
    r = 0.03 * min(W, 3.0)
    low = block(fl - 2 * t, fw, t, h_low, min(r, 0.3 * (h_low - t)))
    if coil == "cup":
        out = [(low, FERRITE), (block(0.8 * fl, 0.8 * fw, h_low, 0.32 * T, 0), COILS["wire"]),
               (block(*top, 0.32 * T, T, r), FERRITE)]
    else:
        wl, ww = top[0] * 0.92, W * 0.92
        out = [(low, FERRITE), (block(wl, ww, h_low, T - h_top, 0.06 * W if T > 1.2 else 0.02 * W), COILS[coil]),
               (block(*top, T - h_top, T, min(r, 0.3 * h_top)), FERRITE)]
    for s in (-1, 1):                                    # sole and the strip up the end face
        x0, x1 = sorted((s * (fl / 2 - e), s * fl / 2))
        cap = box(x0, -ew / 2, 0, x1, ew / 2, 0.6 * h_low)
        core = box(x0 - (t if s > 0 else -t), -ew, t, x1 - (t if s > 0 else -t), ew, h_low)
        out.append((BRepAlgoAPI_Cut(cap, core).Shape(), TIN))
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description="Build the Murata LQH inductor 3D models.")
    ap.add_argument("--force", action="store_true", help="rebuild models that already exist")
    ap.add_argument("--out", type=Path, default=HERE / "3dmodels")
    args = ap.parse_args()
    n = 0
    for name, m in json.loads((HERE / "data" / "generated" / "models.json").read_text()).items():
        dst = args.out / "Murata_Inductors.3dshapes" / f"{name}.step"
        if dst.exists() and not args.force:
            continue
        write(build(**m), dst)
        n += 1
    print(f"{n} inductor models written")


if __name__ == "__main__":
    main()
