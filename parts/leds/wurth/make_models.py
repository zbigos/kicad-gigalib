#!/usr/bin/env python3
"""Build the Würth chip LED 3D models and their solder models.

Not vendor models: drawn from the datasheet dimensions as a white substrate,
tin terminals under its ends, a green cathode mark on top, a clear see-through
lens and, inside it, a square block in the emitting colour standing for the die.
The block is there to tell the LEDs apart; it is not the size or colour of the
real die.
Run generate.py first; it writes data/generated/solder.json.

    pip install cadquery-ocp
    python parts/leds/wurth/make_models.py            # missing models only
    python parts/leds/wurth/make_models.py --force
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from common.solder import build_all  # noqa: E402
from common.step import box, write  # noqa: E402

sys.path.insert(0, str(HERE))
import generate  # noqa: E402



def srgb(r: float, g: float, b: float) -> tuple:
    """An on-screen (sRGB) colour as the linear RGB that common.step.write takes."""
    return tuple(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in (r, g, b))


SUBSTRATE = srgb(0.92, 0.92, 0.88)
TIN = (0.80, 0.80, 0.82)
MARK = srgb(0.10, 0.40, 0.20)
CLEAR = (*srgb(0.93, 0.95, 0.96), 0.30)   # water clear lens; last value is opacity
# die block: on-screen colours, picked by eye from the dominant wavelength
DIE = {
    "Red": srgb(0.93, 0.08, 0.08),            # 625 nm
    "Super Red": srgb(0.68, 0.00, 0.10),      # 630 nm
    "Amber": srgb(1.00, 0.50, 0.00),          # 605 nm
    "Yellow": srgb(1.00, 0.86, 0.00),         # 590 nm
    "Bright Green": srgb(0.60, 0.84, 0.00),   # 570 nm, yellow-green
    "Green": srgb(0.00, 0.76, 0.35),          # 525 nm
    "Blue": srgb(0.08, 0.30, 0.95),           # 470 nm
}
WRAP = 0.02           # terminal metal proud of the substrate ends, mm


def build(p: dict, colour: str):
    hx, hy, H, t = p["body_l"] / 2, p["body_w"] / 2, p["height"], p["pcb_h"]
    gap = p["terminal_gap"] / 2
    mt = min(0.05, t / 4)                   # terminal / mark thickness
    terminals = [box(min(s * gap, s * hx), -hy * 0.85, 0, max(s * gap, s * hx), hy * 0.85, t - mt)
                 for s in (-1, 1)]
    pcb = box(-hx + WRAP, -hy, 0, hx - WRAP, hy, t)
    for term in terminals:
        pcb = BRepAlgoAPI_Cut(pcb, term).Shape()
    ll = p["lens_l"] / 2
    lens = box(-ll, -hy, t, ll, hy, H)
    a = 0.65 * min(p["lens_l"], p["body_w"])        # die block: square side
    die = box(-a / 2, -a / 2, t, a / 2, a / 2, t + 0.8 * (H - t))
    lens = BRepAlgoAPI_Cut(lens, die).Shape()
    # cathode (pin 1, -x) mark: on the substrate beside the lens where there is
    # room, otherwise a stripe on the lens top (0402, lens over the whole body)
    if hx - ll > 0.1:
        mark = box(-hx + WRAP, -hy, t, -ll - 0.02, hy, t + mt)
    else:
        x0, x1 = -0.32 * hx * 2, -0.20 * hx * 2
        mark = box(x0, -hy * 0.6, H - mt, x1, hy * 0.6, H)
        lens = BRepAlgoAPI_Cut(lens, mark).Shape()
    return [(pcb, SUBSTRATE), (lens, CLEAR), (die, DIE[colour]), (mark, MARK)] + [(s, TIN) for s in terminals]


def main() -> None:
    ap = argparse.ArgumentParser(description="Build the Würth chip LED 3D models.")
    ap.add_argument("--force", action="store_true", help="rebuild models that already exist")
    ap.add_argument("--out", type=Path, default=HERE / "3dmodels")
    args = ap.parse_args()
    packages, parts = generate.load(HERE / "data")
    n = 0
    for r in parts:
        dst = args.out / f"{generate.LIB_FP}.3dshapes" / f"{generate.footprint_name(r['size'], r['colour'])}.step"
        if dst.exists() and not args.force:
            continue
        write(build(packages[r["size"]], r["colour"]), dst)
        n += 1
    k = build_all(HERE / "data" / "generated" / "solder.json", args.out, args.force)
    print(f"{n} LED models, {k} solder models written")


if __name__ == "__main__":
    main()
