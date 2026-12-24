#!/usr/bin/env python3
"""Build the TDK ACM choke 3D models.

Not vendor models: drawn at the datasheet size after TDK's drawings. Two
copper wires lie side by side on one ferrite core, and each runs to a weld on
its own terminals: pin 1 to 4, pin 2 to 3. Number of turns, wire thickness and
inner sizes are approximate. Run generate.py first; it writes
data/generated/models.json.

    pip install cadquery-ocp
    python parts/common_mode_chokes/tdk/make_models.py            # missing models only
    python parts/common_mode_chokes/tdk/make_models.py --force    # all
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder, BRepPrimAPI_MakeSphere
from OCP.gp import gp_Ax1, gp_Ax2, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from common.step import box, rounded, write  # noqa: E402
from common.wire import barrel, bent, tube  # noqa: E402

TIN, FERRITE = (0.80, 0.80, 0.82), (0.30, 0.30, 0.32)
COPPER, UNDER, FRAME = ((0.76, 0.43, 0.20), (0.66, 0.31, 0.13)), (0.50, 0.25, 0.10), (0.14, 0.14, 0.15)      # the two wires, two shades
TURN = 20                                                # points per turn
t = 0.12                                                 # terminal thickness


def helix(at, w0: float, turns: float) -> list[tuple]:
    n = round(TURN * turns)
    return [at(w0 + 2 * math.pi * turns * i / n, i / n) for i in range(n + 1)]


def terminal(s: int, y: float, L: float, e: float, ew: float, top: float) -> tuple:
    """Sole under the part and strip up its end face; s = -1 left, 1 right."""
    x0, x1 = sorted((s * (L / 2 - e), s * L / 2))
    cap = box(x0, y - ew / 2, 0, x1, y + ew / 2, top)
    return BRepAlgoAPI_Cut(cap, box(x0 - s * t, y - ew, t, x1 - s * t, y + ew, top + 1)).Shape(), TIN


def lying(x0: float, x1: float, ry: float, rz: float, zc: float):
    """Oval body along x: what is under the wires, so that no core shows between them."""
    turn, move = gp_Trsf(), gp_Trsf()
    turn.SetRotation(gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(0, 1, 0)), math.pi / 2)      # z becomes x
    move.SetTranslation(gp_Vec(0, 0, zc))
    return BRepBuilderAPI_Transform(barrel([(rz, ry, x0), (rz, ry, x1)]), move.Multiplied(turn), True).Shape()


def bar(L, W, T, e, ew, gap) -> list:
    """Wound round a bar along x, between two flanges that carry the terminals, under a ferrite cover."""
    yt, zf, x_in = (gap + ew) / 2, 0.60 * T, L / 2 - e
    span = 0.86 * 2 * x_in
    turns, d = 4, span / 9.2                             # two wires, 8 strands and a bit
    zc, ry, rz = 0.40 * T, 0.36 * W - d / 2, 0.325 * T - d / 2
    out = []
    for s in (-1, 1):
        x0, x1 = sorted((s * x_in, s * (L / 2 - t)))
        out.append((rounded(box(x0, -0.40 * W, t, x1, 0.40 * W, zf), 0.02 * W), FERRITE))
        out += [terminal(s, y, L, e, ew, zf) for y in (yt, -yt)]
    out.append((box(-x_in, -(ry - d), zc - (rz - d) * 0.7, x_in, ry - d, zc + (rz - d) * 0.7), FERRITE))
    out.append((lying(-span / 2 + 0.8 * d, span / 2 - 0.8 * d, ry - 0.2 * d, rz - 0.2 * d, zc), UNDER))

    cover = rounded(box(-0.465 * L, -W / 2, 0.06 * T, 0.465 * L, W / 2, T), 0.012 * W)
    for tool in (box(-L, -0.42 * W, -1, L, 0.42 * W, 0.76 * T),               # room for the flanges and the coil
                 box(-0.31 * L, -W, -1, 0.31 * L, W, 0.76 * T)):              # window over the coil, front and back
        cover = BRepAlgoAPI_Cut(cover, tool).Shape()
    out.append((cover, FERRITE))

    lean, pitch = math.acos(yt / ry), 2 * d              # the wires leave the coil above their terminals
    start = -turns * pitch / 2 - d / 2
    for k, (w0, y) in enumerate(((lean, yt), (math.pi - lean, -yt))):
        x0 = start + k * (d + pitch * (math.pi - 2 * lean) / (2 * math.pi)) - pitch * (math.pi - 2 * lean) / (4 * math.pi)
        coil = helix(lambda w, f: (x0 + pitch * turns * f + 0.05 * d * math.sin(1.4 * w) * min(1, 6 * f, 6 - 6 * f),
                                  ry * math.cos(w), zc + rz * math.sin(w)), w0, turns)
        out += [(w, COPPER[k]) for w in tube(coil, d, TURN)]
        for s, p in ((-1, coil[0]), (1, coil[-1])):      # over the flange to the weld on top of the terminal
            path = [p, (s * (x_in + 0.1 * e), y, zf + 0.55 * d), (s * (L / 2 - t), y, zf + 0.55 * d)]
            out += [(w, COPPER[k]) for w in bent(path, d, d)]
            weld = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(s * (L / 2 - 0.32 * e), y, zf), gp_Dir(s, 0, 0)), 0.40 * ew, 0.32 * e)
            half = BRepAlgoAPI_Cut(weld.Shape(), box(-L, -W, -1, L, W, zf)).Shape()
            out.append((half, TIN))
    return out


def drum(L, W, T, e, ew, gap) -> list:
    """Upright winding on a round drum, in a frame that carries the terminals, under a ferrite cover."""
    yt, r_drum, zt = (gap + ew) / 2, 0.375 * L, 0.52 * T
    axis = lambda z: gp_Ax2(gp_Pnt(0, 0, z), gp_Dir(0, 0, 1))      # noqa: E731
    low, high, turns = 0.24 * T, 0.60 * T, 2
    d = (high - low) / 5.2
    r, pitch = 0.90 * r_drum - d / 2, 2 * d
    out = [(BRepPrimAPI_MakeCylinder(axis(0.05), r_drum, low - 0.05).Shape(), FERRITE),
           (barrel([(r - 0.15 * d, r - 0.15 * d, z) for z in (low, high)]), UNDER)]
    cover = rounded(box(-0.415 * L, -W / 2, 0.05, 0.415 * L, W / 2, T), 0.012 * W)
    cover = BRepAlgoAPI_Cut(cover, BRepPrimAPI_MakeCylinder(axis(-1), 0.39 * L, 1 + high).Shape()).Shape()
    out.append((BRepAlgoAPI_Cut(cover, box(-L, -0.32 * W, -1, L, 0.32 * W, high)).Shape(), FERRITE))
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.395 * L, s * (L / 2 - t)))
        out.append((box(x0, -0.31 * W, t, x1, 0.31 * W, zt - 0.6 * d), FRAME))
        out.append((box(min(s * 0.418 * L, s * (L / 2 - t)), -0.31 * W, zt + 1.4 * d, max(s * 0.418 * L, s * (L / 2 - t)), 0.31 * W, 0.92 * T), FRAME))
        out += [terminal(s, y, L, e, ew, 0.94 * T) for y in (yt, -yt)]
    lean = math.asin(yt / r)                             # wire 1 leaves at y = +yt on both sides, wire 2 at -yt
    for k, (w0, y) in enumerate(((math.pi - lean, yt), (math.pi + lean, -yt))):
        sweep = turns + ((lean if k == 0 else -lean) - w0) / (2 * math.pi) + 1
        z0 = low + 0.6 * d + k * d
        coil = helix(lambda w, f: (r * math.cos(w), r * math.sin(w), z0 + pitch * (w - w0) / (2 * math.pi)), w0, sweep)
        out += [(w, COPPER[k]) for w in tube(coil, d, TURN)]
        for s, p in ((-1, coil[0]), (1, coil[-1])):
            end = (s * (L / 2 - 0.55 * e), y, zt)
            out += [(w, COPPER[k]) for w in bent([p, (s * (r + 0.6 * d), y, (p[2] + zt) / 2), end], d, d)]
            out.append((BRepPrimAPI_MakeSphere(gp_Pnt(*end), 0.95 * d).Shape(), TIN))
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description="Build the TDK ACM choke 3D models.")
    ap.add_argument("--force", action="store_true", help="rebuild models that already exist")
    ap.add_argument("--out", type=Path, default=HERE / "3dmodels")
    args = ap.parse_args()
    n = 0
    for name, m in json.loads((HERE / "data" / "generated" / "models.json").read_text()).items():
        dst = args.out / "TDK_Chokes.3dshapes" / f"{name}.step"
        if dst.exists() and not args.force:
            continue
        build = drum if m.pop("style", "") == "drum" else bar
        write(build(**m), dst, compact=True)
        n += 1
    print(f"{n} choke models written")


if __name__ == "__main__":
    main()
