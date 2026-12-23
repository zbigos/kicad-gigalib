#!/usr/bin/env python3
"""Turn Nexperia's STEP models (vendor/) into the library's (pip install cadquery-ocp).

    python parts/mosfets/nexperia/make_models.py            # missing models only
    python parts/mosfets/nexperia/make_models.py --force

Nexperia's files have pin 1 at the lower left, like the drawings. They are turned to pin 1 upper left,
set on the board, centred on the copper along the leads, and given the library's colours and lettering.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec
from OCP.Message import Message, Message_Gravity

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[2]), str(HERE)]
import generate as gen  # noqa: E402
from common.marking import text_solid  # noqa: E402
from common.step import write  # noqa: E402
from common.vendor_step import bbox, read_coloured  # noqa: E402

BODY, TIN, DOT, INK = ((v,) * 3 for v in (0.09, 0.80, 0.32, 0.62))


def build(package: str, p: dict, mpn: str = "") -> list:
    solids = read_coloured(HERE / "vendor" / f"{package}.step")
    body = max(solids, key=lambda s: (lambda b: (b[3] - b[0]) * (b[4] - b[1]) * (b[5] - b[2]))(bbox([s[0]])))
    low = bbox([s for s, _ in solids])[2]
    turn = gp_Trsf()                                   # a quarter turn clockwise: (x, y) -> (y, -x)
    turn.SetValues(0, 1, 0, 0, -1, 0, 0, 0, 0, 0, 1, 0)
    x0, _, _, x1, _, _ = bbox([BRepBuilderAPI_Transform(s, turn, True).Shape() for s, _ in solids])
    pads = [b for q in p["pads"] for b in gen.slabs(gen.points(q))]
    move = gp_Trsf()                                   # centre of the part along the leads on that of the copper
    move.SetTranslation(gp_Vec((min(r[0] for r in pads) + max(r[2] for r in pads)) / 2 - (x0 + x1) / 2, 0, -low))
    place = move.Multiplied(turn)
    inner = bbox([body[0]])
    out = []
    for shape, colour in solids:
        b = bbox([shape])
        if shape is not body[0] and all(b[i] > inner[i] + 0.02 and b[i + 3] < inner[i + 3] - 0.02 for i in range(3)):
            continue                                   # die and clip inside the plastic: never seen
        out.append((BRepBuilderAPI_Transform(shape, place, True).Shape(), BODY if shape is body[0] else TIN))

    bx0, by0, _, bx1, by1, high = bbox([BRepBuilderAPI_Transform(body[0], place, True).Shape()])
    w, h = bx1 - bx0, by1 - by0
    r = max(0.05, min(0.5, 0.06 * min(w, h)))
    m = 2.2 * r + 0.05                                 # pin 1: left and, in the model's y-up, top
    out.append((BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(bx0 + m, by1 - m, high - 0.004), gp_Dir(0, 0, 1)),
                                         r, 0.008).Shape(), DOT))
    cx, cy = (bx0 + bx1) / 2, (by0 + by1) / 2
    lines = ["NEXPERIA"] + ([mpn.upper()] if mpn else [])
    for i, text in enumerate(lines):
        up = (0.14 - 0.28 * i) * w if mpn else 0.0
        out.append((text_solid(text, cx + up, cy, high, 0.17 * w, (0.8 if i else 0.62) * h, rot90=-1), INK))
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description="Make the Nexperia 3D models.")
    ap.add_argument("--force", action="store_true", help="rebuild models that already exist")
    args = ap.parse_args()
    for printer in Message.DefaultMessenger_s().Printers():
        printer.SetTraceLevel(Message_Gravity.Message_Fail)
    n = 0
    for package, p in json.loads((HERE / "data" / "packages.json").read_text(encoding="utf-8")).items():
        dst = HERE / "3dmodels" / f"{gen.LIB}.3dshapes" / f"{gen.footprint_name(package, p)}.step"
        if dst.exists() and not args.force:
            continue
        write(build(package, p), dst, compact=True)
        n += 1
    print(f"{n} models written")


if __name__ == "__main__":
    main()
