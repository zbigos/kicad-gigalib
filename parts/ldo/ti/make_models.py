#!/usr/bin/env python3
"""Build the 3D models of the TI packages: TI's own STEP file where
vendor_step/<drawing>.stp exists, otherwise one drawn from the dimensions.
Run generate.py first; it writes data/generated/models.json.

    pip install cadquery-ocp
    python parts/ldo/ti/make_models.py            # missing models only
    python parts/ldo/ti/make_models.py --force
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder, BRepPrimAPI_MakeSphere
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from common.step import box as _box, rounded, write  # noqa: E402

BODY = (0.09, 0.09, 0.09)
TIN = (0.80, 0.80, 0.80)
DOT = (0.32, 0.32, 0.32)


def box(x0, y0, z0, x1, y1, z1):
    return _box(min(x0, x1), min(y0, y1), z0, max(x0, x1), max(y0, y1), z1)


def gull(x, y, w, h, lw, body, so, H, out):
    """Lead leaving the nearest body side at mid-height, down to a foot on the pad."""
    bx0, bx1, by0, by1 = body
    t = min(0.25, max(0.1, 0.15 * lw))
    zm = so + 0.4 * (H - so)
    if x - w / 2 >= bx1 - 1e-6 or x + w / 2 <= bx0 + 1e-6 or (y > by0 and y < by1):
        s = 1 if x > (bx0 + bx1) / 2 else -1
        edge = bx1 if s > 0 else bx0
        tip = x + s * 0.4 * w
        knee = max(edge + s * 0.25, x - s * 0.35 * w) if s > 0 else min(edge + s * 0.25, x - s * 0.35 * w)
        Y = -y
        out += [(box(edge - s * 0.1, Y - lw / 2, zm - t / 2, knee + s * t / 2, Y + lw / 2, zm + t / 2), TIN),
                (box(knee - s * t / 2, Y - lw / 2, 0.0, knee + s * t / 2, Y + lw / 2, zm + t / 2), TIN),
                (box(knee - s * t / 2, Y - lw / 2, 0.0, tip, Y + lw / 2, t), TIN)]
    else:
        s = 1 if y > (by0 + by1) / 2 else -1                 # footprint y
        edge = by1 if s > 0 else by0
        tip = y + s * 0.4 * h
        knee = edge + s * max(0.25, abs(y - edge) - 0.35 * h)
        X = x
        out += [(box(X - lw / 2, -(edge - s * 0.1), zm - t / 2, X + lw / 2, -(knee + s * t / 2), zm + t / 2), TIN),
                (box(X - lw / 2, -(knee - s * t / 2), 0.0, X + lw / 2, -(knee + s * t / 2), zm + t / 2), TIN),
                (box(X - lw / 2, -(knee - s * t / 2), 0.0, X + lw / 2, -tip, t), TIN)]


def build(spec: dict) -> list:
    style, H = spec["style"], spec["H"]
    bx0, bx1, by0, by1 = spec["body"]
    so = spec.get("standoff", {"gullwing": 0.1, "nolead": 0.0, "bga": 0.1}[style])
    out = []
    rr = min(0.08, 0.06 * min(bx1 - bx0, by1 - by0, H - so))
    out.append((rounded(box(bx0, -by0, so, bx1, -by1, H), rr), BODY))
    for x0, x1, y0, y1, t in spec.get("plates", ()):
        out.append((box(x0, -y0, 0.0, x1, -y1, t), TIN))
    for x, y, w, h, lw in spec.get("leads", ()):
        if style == "gullwing":
            gull(x, y, w, h, lw, spec["body"], so, H, out)
        elif style == "bga":
            r = lw / 2
            out.append((BRepPrimAPI_MakeSphere(gp_Pnt(x, -y, so * 0.9), max(r, so)).Shape(), TIN))
        else:                                                # flush terminal at the body edge
            if abs(x) / (bx1 - bx0) >= abs(y) / (by1 - by0):
                s = 1 if x > 0 else -1
                e = bx1 if s > 0 else bx0
                ln = min(w, 0.45)
                out.append((box(e, -(y - lw / 2), 0.0, e - s * ln, -(y + lw / 2), 0.05), TIN))
                out.append((box(e - s * 0.002, -(y - lw / 2), 0.0, e + s * 0.002, -(y + lw / 2), 0.15), TIN))
            else:
                s = 1 if y > 0 else -1
                e = by1 if s > 0 else by0
                ln = min(h, 0.45)
                out.append((box(x - lw / 2, -e, 0.0, x + lw / 2, -(e - s * ln), 0.05), TIN))
                out.append((box(x - lw / 2, -(e - s * 0.002), 0.0, x + lw / 2, -(e + s * 0.002), 0.15), TIN))
    for y, lw in spec.get("stubs", ()):
        t = 0.5
        zm = so + 0.4 * (H - so)
        out.append((box(bx0 + 0.1, -(y - lw / 2), zm - t / 2, bx0 - 0.6, -(y + lw / 2), zm + t / 2), TIN))
    p1 = spec.get("pin1")
    if p1:
        r = max(0.06, min(0.5, 0.08 * min(bx1 - bx0, by1 - by0)))
        out.append((BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(p1[0], -p1[1], H), gp_Dir(0, 0, 1)), r, 0.008).Shape(), DOT))
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description="Build the TI package 3D models.")
    ap.add_argument("--force", action="store_true", help="rebuild models that already exist")
    args = ap.parse_args()
    n = 0
    for name, spec in json.loads((HERE / "data" / "generated" / "models.json").read_text()).items():
        dst = HERE / "3dmodels" / "TI_Packages.3dshapes" / f"{name}.step"
        if dst.exists() and not args.force:
            continue
        write(build(spec), dst)
        n += 1
    print(f"{n} models written")


if __name__ == "__main__":
    main()
