#!/usr/bin/env python3
"""Build the Murata LQH inductor 3D models.

Not vendor models: a ferrite drum core at the datasheet size with a copper
wire wound round its post and led down to tin electrodes. On shielded parts
the winding is under resin (LQH66S: under a ferrite cup) and only the ends of
the wire show. Wire thickness and number of turns are the same for a whole
size, not those of one inductance. Run generate.py first; it writes
data/generated/models.json.

    pip install cadquery-ocp
    python parts/inductors/murata/make_models.py            # missing models only
    python parts/inductors/murata/make_models.py --force    # all
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from common.step import box, rounded, write  # noqa: E402
from common.wire import bent, ellipse_post, prism, tube  # noqa: E402

TIN = (0.80, 0.80, 0.82)
FERRITE = (0.30, 0.30, 0.32)
COPPER, RESIN = (0.76, 0.43, 0.20), (0.17, 0.17, 0.18)      # free choices: Murata gives no colours


def cut(shape, *tools):
    for tool in tools:
        shape = BRepAlgoAPI_Cut(shape, tool).Shape()
    return shape


def block(lx: float, ly: float, z0: float, z1: float, r: float):
    return rounded(box(-lx / 2, -ly / 2, z0, lx / 2, ly / 2, z1), r)


def build(L: float, W: float, T: float, e: float, ew: float, top: list, coil: str, foot: list | None = None) -> list:
    """L along X (electrodes at +-X), W along Y. The drum core stands upright, as in Murata's
    drawings: the wire goes round the post, both ends run down notches in the front edge of the lower
    flange and end in slots in the electrodes. Flange heights are proportions of T, taken off the drawings.
    """
    t = 0.04                                             # electrode thickness
    fl, fw = foot or (L, W)
    low, high = 0.29 * T, (0.32 if coil == "cup" else 0.77) * T      # upper face of the lower flange, lower face of the upper one
    r = 0.03 * min(W, 3.0)
    window = (0.77 - 0.29) * T
    turns = 6 if T < 0.8 else 8 if T < 1.8 else 9
    d = window / (turns + 1.15)                          # wire; the coil fills the window
    a, b = 0.475 * top[0] - d / 2, 0.475 * top[1] - d / 2        # centre line of the outer layer
    xs, yn = fl / 2 - 0.62 * e, fw / 2 - 0.65 * d        # slots and notches
    y_end = -0.22 * ew                                   # the wire ends here, under the electrode

    slots = []
    for s in (-1, 1):
        deep = yn - 0.75 * d
        slots += [prism([(s * xs - 0.65 * d, deep), (s * xs + 0.65 * d, deep), (s * xs + 1.5 * d, fw), (s * xs - 1.5 * d, fw)], -1, low + 1),
                  box(s * xs - 0.55 * d, y_end - 0.3 * d, -1, s * xs + 0.55 * d, fw, 1.02 * d)]
    lower = cut(block(fl - 2 * t, fw, t, low, min(r, 0.3 * (low - t))), *slots)
    upper = block(*top, high, T, min(r, 0.3 * (T - high)))
    out = [(upper, FERRITE)]

    def lead(s, x, y, z):                                # from the coil down the notch, then under the electrode
        return [(w, COPPER) for w in bent([(x, y, z), (s * xs, yn, z - 0.5 * d), (s * xs, yn, d / 2), (s * xs, y_end, d / 2)], d, 0.9 * d)]

    if coil == "wire":
        z0 = low + 0.55 * d
        t0, t1 = math.pi - math.acos(xs / a), 2 * math.pi * turns + math.acos(xs / a)      # leave the coil towards the notches
        steps = 20 * turns
        helix = []
        for i in range(steps + 1):
            w = t0 + (t1 - t0) * i / steps
            helix.append((a * math.cos(w), b * math.sin(w), z0 + d * (w - t0) / (2 * math.pi)))
        out += [*((w, COPPER) for w in tube(helix, d, 20)), *lead(-1, *helix[0]), *lead(1, *helix[-1]), (ellipse_post(a - 0.9 * d, b - 0.9 * d, low, high), FERRITE), (lower, FERRITE)]
    else:                                                # the coil is under the resin or the cup: only its ends show
        lx, ly = (0.86 * fl, 0.86 * fw) if coil == "cup" else (0.95 * top[0], 0.95 * W)
        ly = min(ly, 2 * (yn - 0.5 * d))
        out += [(block(lx, ly, low, high, min(0.05 * W, 0.4 * (high - low))), RESIN), (lower, FERRITE)]
        for s in (-1, 1):
            out += lead(s, s * xs, ly / 2 - d, low + 0.75 * d)
    for s in (-1, 1):                                    # sole and the strip up the end face
        x0, x1 = sorted((s * (fl / 2 - e), s * fl / 2))
        cap = box(x0, -ew / 2, 0, x1, ew / 2, 0.6 * low)
        inner = box(x0 - s * t, -ew, t, x1 - s * t, ew, low)
        out.append((cut(cap, inner, *slots), TIN))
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
        write(build(**m), dst, compact=True)
        n += 1
    print(f"{n} inductor models written")


if __name__ == "__main__":
    main()
