#!/usr/bin/env python3
"""Turn Nexperia's STEP models (vendor/) into the library's (pip install cadquery-ocp).

    python parts/mosfets/nexperia/make_models.py            # missing models only
    python parts/mosfets/nexperia/make_models.py --force

Where Nexperia has no file, the package is drawn from the outline.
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
from common.step import box, rounded, write  # noqa: E402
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


def drawn(p: dict) -> list:
    """A package from the outline drawing, gull-wing or leadless, for those Nexperia gives no usable model of."""
    d = p["drawn"]
    flip = lambda r: (lambda b: (b[0], -b[3], b[2], -b[1]))(gen.bounds(gen.points({"rect": r})))   # noqa: E731
    bx0, by0, bx1, by1 = flip(p["body"])
    if "terminals" in d:                               # leadless: lands under the body
        out = [(box(bx0, by0, 0.008, bx1, by1, d["height"]), BODY)]
        for r in d["terminals"]:
            x0, y0, x1, y1 = flip(r)
            out.append((box(x0, y0, 0, x1, y1, 0.008), TIN))
        return out
    out = [(rounded(box(bx0, by0, d["standoff"], bx1, by1, d["height"]), 0.05), BODY)]
    t, foot, mid = d["lead_t"], d["foot"], (d["standoff"] + d["height"]) / 2
    for lead in p["leads"]:
        x0, y0, x1, y1 = flip(lead)
        side = -1 if x0 + x1 < 0 else 1
        tip, edge = (x0, bx0) if side < 0 else (x1, bx1)
        knee = tip - side * foot
        for a, b, z0, z1 in ((tip, knee, 0, t), (knee, knee + side * t, 0, mid), (knee, edge, mid - t, mid)):
            out.append((box(min(a, b), y0, z0, max(a, b), y1, z1), TIN))
    return out


def build(package: str, p: dict, mpn: str = "") -> list:
    if "drawn" in p:
        out = drawn(p)
        return out + marking(out[0][0], mpn)
    solids = read_coloured(HERE / "vendor" / f"{package}.step")
    body = max(solids, key=lambda s: (lambda b: (b[3] - b[0]) * (b[4] - b[1]) * (b[5] - b[2]))(bbox([s[0]])))
    turn = gp_Trsf()                                   # a quarter turn clockwise: (x, y) -> (y, -x)
    turn.SetValues(0, 1, 0, 0, -1, 0, 0, 0, 0, 0, 1, 0)
    if p.get("up"):                                    # some files stand on their edge, +Y or -Y up
        stand = gp_Trsf()
        sign = 1 if p["up"] == "+Y" else -1
        stand.SetValues(1, 0, 0, 0, 0, 0, -sign, 0, 0, sign, 0, 0)
        turn = turn.Multiplied(stand)
    if p.get("spin"):                                  # and some have pin 1 at the upper right
        half = gp_Trsf()
        half.SetValues(-1, 0, 0, 0, 0, -1, 0, 0, 0, 0, 1, 0)
        turn = half.Multiplied(turn)
    turned = [BRepBuilderAPI_Transform(s, turn, True).Shape() for s, _ in solids]
    x0, _, low, x1, _, _ = bbox(turned)
    body_box = bbox([turned[solids.index(body)]])
    pads = [b for q in p["pads"] for b in gen.slabs(gen.points(q))]
    move = gp_Trsf()                                   # centre of the part along the leads on that of the copper
    move.SetTranslation(gp_Vec((min(r[0] for r in pads) + max(r[2] for r in pads)) / 2 - (x0 + x1) / 2,
                               -(body_box[1] + body_box[4]) / 2,
                               -low - p.get("sink", 0)))   # sink: one lead or lip of a file hangs lower than the rest
    place = move.Multiplied(turn)
    # the plastic may come in two halves: join them, so that there is one body to clean and letter
    plastic = [s for s, c in solids if s is body[0] or max(c or (1,)) < 0.1]
    inner = bbox(plastic)
    out = []
    for shape, colour in solids:
        b = bbox([shape])
        if p.get("unmark") and colour and colour[0] > colour[2] + 0.1:     # red marks drawn on the top face
            continue
        if shape in plastic or all(b[i] > inner[i] + 0.02 and b[i + 3] < inner[i + 3] - 0.02 for i in range(3)):
            continue                                   # die and clip inside the plastic: never seen
        out.append((BRepBuilderAPI_Transform(shape, place, True).Shape(), TIN))
    whole = plastic[0]
    for other in plastic[1:]:
        whole = BRepAlgoAPI_Fuse(whole, other).Shape()
    out.insert(0, (clean(BRepBuilderAPI_Transform(whole, place, True).Shape()), BODY))
    return out + marking(out[0][0], mpn, p.get("rim"))


def marking(body, mpn: str, metal: float | None = None) -> list:
    """Pin 1 dot, maker's name and part number, on top of the body.

    metal: half width of a heatsink pad on top; the lettering then runs along the plastic left and right of it.
    """
    out = []
    bx0, by0, _, bx1, by1, high = bbox([body])
    w, h = bx1 - bx0, by1 - by0
    cx, cy = (bx0 + bx1) / 2, (by0 + by1) / 2
    lines = ["NEXPERIA"] + ([mpn.upper()] if mpn else [])
    if metal:
        rim = w / 2 - metal
        x = metal + rim / 2
        out.append((BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(cx - x, by1 - 1.2, high - 0.004), gp_Dir(0, 0, 1)),
                                             0.35 * rim, 0.008).Shape(), DOT))
        for i, text in enumerate(lines):
            out.append((text_solid(text, cx + (x if i else -x), cy, high, 0.75 * rim, 0.6 * h, rot90=-1), INK))
        return out
    r = max(0.05, min(0.5, 0.06 * min(w, h)))
    m = 2.2 * r + 0.05                                 # pin 1: left and, in the model's y-up, top
    out.append((BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(bx0 + m, by1 - m, high - 0.004), gp_Dir(0, 0, 1)),
                                         r, 0.008).Shape(), DOT))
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
