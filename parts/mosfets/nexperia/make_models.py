#!/usr/bin/env python3
"""Turn Nexperia's STEP models (vendor/) into the library's (pip install cadquery-ocp).

    python parts/mosfets/nexperia/make_models.py            # missing models only
    python parts/mosfets/nexperia/make_models.py --force

Nexperia's files have pin 1 at the lower left, like the drawings. They are turned to pin 1 upper left,
set on the board, centred on the copper along the leads, and given the library's colours and lettering.
The logo on top is filled in, so that the lettering sits on a flat face.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_Transform
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder, BRepPrimAPI_MakePrism
from OCP.BRepTools import BRepTools
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec
from OCP.Message import Message, Message_Gravity
from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain
from OCP.TopAbs import TopAbs_FACE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[2]), str(HERE)]
import generate as gen  # noqa: E402
from common.marking import text_solid  # noqa: E402
from common.step import write  # noqa: E402
from common.vendor_step import bbox, read_coloured  # noqa: E402

DEPTH = 0.08                                           # deeper than the logo's grooves
BODY, TIN, DOT, INK = ((v,) * 3 for v in (0.09, 0.80, 0.32, 0.62))


def clean(body):
    """The body without the logo pressed into its top: fill everything inside the outline of the top face."""
    high = bbox([body])[5]
    tops = []
    e = TopExp_Explorer(body, TopAbs_FACE)
    while e.More():
        b = bbox([e.Current()])
        if b[2] > high - 0.002:
            tops.append(((b[3] - b[0]) * (b[4] - b[1]), TopoDS.Face(e.Current())))
        e.Next()
    face = max(tops, key=lambda t: t[0])[1]
    lid = BRepBuilderAPI_MakeFace(BRepTools.OuterWire_s(face)).Face()
    plug = BRepPrimAPI_MakePrism(lid, gp_Vec(0, 0, -DEPTH)).Shape()
    merged = ShapeUpgrade_UnifySameDomain(BRepAlgoAPI_Fuse(body, plug).Shape())
    merged.Build()
    return merged.Shape()


def build(package: str, p: dict, mpn: str = "") -> list:
    solids = read_coloured(HERE / "vendor" / f"{package}.step")
    body = max(solids, key=lambda s: (lambda b: (b[3] - b[0]) * (b[4] - b[1]) * (b[5] - b[2]))(bbox([s[0]])))
    turn = gp_Trsf()                                   # a quarter turn clockwise: (x, y) -> (y, -x)
    turn.SetValues(0, 1, 0, 0, -1, 0, 0, 0, 0, 0, 1, 0)
    if p.get("up") == "+Y":                            # some files stand on their edge: (x, y, z) -> (x, -z, y)
        stand = gp_Trsf()
        stand.SetValues(1, 0, 0, 0, 0, 0, -1, 0, 0, 1, 0, 0)
        turn = turn.Multiplied(stand)
    turned = [BRepBuilderAPI_Transform(s, turn, True).Shape() for s, _ in solids]
    x0, _, low, x1, _, _ = bbox(turned)
    body_box = bbox([turned[solids.index(body)]])
    pads = [b for q in p["pads"] for b in gen.slabs(gen.points(q))]
    move = gp_Trsf()                                   # centre of the part along the leads on that of the copper
    move.SetTranslation(gp_Vec((min(r[0] for r in pads) + max(r[2] for r in pads)) / 2 - (x0 + x1) / 2,
                               -(body_box[1] + body_box[4]) / 2, -low))
    place = move.Multiplied(turn)
    inner = bbox([body[0]])
    out = []
    for shape, colour in solids:
        b = bbox([shape])
        if shape is not body[0] and all(b[i] > inner[i] + 0.02 and b[i + 3] < inner[i + 3] - 0.02 for i in range(3)):
            continue                                   # die and clip inside the plastic: never seen
        moved = BRepBuilderAPI_Transform(shape, place, True).Shape()
        out.append((clean(moved), BODY) if shape is body[0] else (moved, TIN))

    bx0, by0, _, bx1, by1, high = bbox([next(s for s, c in out if c == BODY)])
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
