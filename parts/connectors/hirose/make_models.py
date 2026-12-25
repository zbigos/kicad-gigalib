#!/usr/bin/env python3
"""Draw the 3D models of Hirose's BM28 and DF40C connectors from data/generated/models.json (needs cadquery-ocp).

    python parts/connectors/hirose/make_models.py [--force]

The models are our own, drawn from the outline dimensions and the sections of the drawings in datasheets/. Hirose's STEP
files are not used: their Readme doesn't allow distributing or changing them. Insides are simplified.

Each contact is one solid placed many times in an assembly, which keeps the files small.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))

from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse  # noqa: E402
from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec  # noqa: E402
from OCP.Interface import Interface_Static  # noqa: E402
from OCP.Quantity import Quantity_Color, Quantity_TOC_RGB  # noqa: E402
from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain  # noqa: E402
from OCP.STEPCAFControl import STEPCAFControl_Writer  # noqa: E402
from OCP.STEPControl import STEPControl_AsIs  # noqa: E402
from OCP.TCollection import TCollection_ExtendedString  # noqa: E402
from OCP.TDocStd import TDocStd_Document  # noqa: E402
from OCP.TopLoc import TopLoc_Location  # noqa: E402
from OCP.XCAFDoc import XCAFDoc_ColorSurf, XCAFDoc_DocumentTool  # noqa: E402

from common.sfp_step import BLACK, GOLD, cut  # noqa: E402
from common.step import box  # noqa: E402

LIB = "Hirose_B2B"
Z0 = 0.04                                     # stand-off under the housing


def block(x0, x1, y0, y1, z0, z1):
    return box(x0, y0, z0, x1, y1, z1)


def metal(w: float, *bars):
    """One piece of metal, w wide about x = 0, on the +y side: bars are (y0, y1, z0, z1)."""
    shape = None
    for y0, y1, z0, z1 in bars:
        b = block(-w / 2, w / 2, y0, y1, z0, z1)
        shape = b if shape is None else BRepAlgoAPI_Fuse(shape, b).Shape()
    u = ShapeUpgrade_UnifySameDomain(shape)
    u.Build()
    return u.Shape()


def both_sides(xs) -> list[tuple[float, bool]]:
    """Places for a +y piece: at every x, and turned half round for the -y side."""
    return [(x, turned) for x in xs for turned in (False, True)]


def columns(p: dict) -> list[float]:
    return [-p["span"] / 2 + i * p["pitch"] for i in range(p["n"] // 2)]


def bm28_ds(p):
    hx, s, h = p["length"] / 2, p["span"] / 2, p["height"]
    black = [cut(block(-hx, hx, -0.85, 0.85, Z0, h - 0.06), block(-hx + 0.18, hx - 0.18, -0.68, 0.68, 0.14, h)),
             block(-s - 0.3, s + 0.3, -0.11, 0.11, 0.1, h - 0.05)]
    shield = cut(block(-0.24, 0.24, -0.78, 0.78, Z0, h), block(-0.16, 0.16, -0.34, 0.34, 0.2, h))
    contact = metal(0.12, (0.62, 0.9, 0, 0.09), (0.62, 0.72, 0.09, h - 0.03), (0.3, 0.62, 0.09, 0.17),
                    (0.27, 0.37, 0.17, h - 0.14), (0.22, 0.27, h - 0.24, h - 0.16))
    foot = metal(0.38, (0.7, 0.93, 0, 0.09))
    return black, [(contact, both_sides(columns(p))), (shield, [(-s - 0.66, False), (s + 0.66, False)]),
                   (foot, both_sides([-p["power"][-1][1], p["power"][-1][1]]))]


def bm28_dp(p):
    hx, s, h = p["length"] / 2, p["span"] / 2, p["height"]
    black = [cut(block(-hx, hx, -0.425, 0.425, Z0, h - 0.05), block(-s - 0.22, s + 0.22, -0.2, 0.2, 0.13, h))]
    a, b = s + 0.36, hx - 0.1
    cap = cut(block(-(b - a) / 2, (b - a) / 2, -0.43, 0.43, h - 0.3, h),
              block(-(b - a) / 2 + 0.07, (b - a) / 2 - 0.07, -0.16, 0.16, 0.0, h + 0.1))
    contact = metal(0.12, (0.38, 0.75, 0, 0.08), (0.38, 0.44, 0.08, h), (0.19, 0.38, h - 0.05, h),
                    (0.19, 0.24, 0.16, h - 0.05))
    foot = metal(0.32, (0.2, 0.55, 0, 0.08))
    return black, [(contact, both_sides(columns(p))), (cap, [(-(a + b) / 2, False), ((a + b) / 2, False)]),
                   (foot, both_sides([-p["power"][-1][1], p["power"][-1][1]]))]


def df40c_ds(p):
    hx, s, h = p["length"] / 2, p["span"] / 2, p["height"]
    cavity = block(-s - 0.6, s + 0.6, -1.08, 1.08, 0.4, h + 0.1)
    lead_in = block(-hx + 0.45, hx - 0.45, -1.2, 1.2, h - 0.18, h + 0.1)
    black = [cut(block(-hx, hx, -1.44, 1.44, Z0, h), cavity, lead_in),
             block(-s - 0.35, s + 0.35, -0.3, 0.3, 0.4, h - 0.2)]
    lead = metal(0.12, (1.3, 1.69, 0, 0.12), (1.3, 1.46, 0.12, 0.4))
    spring = metal(0.17, (0.95, 1.08, 0.4, h - 0.2), (0.55, 0.95, 0.4, 0.52), (0.52, 0.65, 0.52, h - 0.28),
                   (0.44, 0.52, h - 0.55, h - 0.36))
    return black, [(lead, both_sides(columns(p))), (spring, both_sides(columns(p)))]


def df40c_dp(p):
    hx, s, h = p["length"] / 2, p["span"] / 2, p["height"]
    black = [cut(block(-hx, hx, -0.925, 0.925, Z0, h - 0.04), block(-hx + 0.3, hx - 0.3, -0.5, 0.5, 0.36, h))]
    parts = []
    for w, xs in ((0.15, columns(p)), (0.27, [-s - 0.475, s + 0.475])):
        piece = metal(w, (1.02, 1.485, 0, 0.1), (1.02, 1.14, 0.1, 0.24), (0.9, 1.02, 0.14, 0.24),
                      (0.46, 0.53, 0.45, h - 0.04), (0.46, 0.72, h - 0.04, h))
        parts.append((piece, both_sides(xs)))
    return black, parts


DRAW = {("BM28", "DS"): bm28_ds, ("BM28", "DP"): bm28_dp, ("DF40C", "DS"): df40c_ds, ("DF40C", "DP"): df40c_dp}


def place(x: float, turned: bool) -> TopLoc_Location:
    t = gp_Trsf()
    if turned:
        t.SetRotation(gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1)), math.pi)
    t.SetTranslationPart(gp_Vec(x, 0, 0))
    return TopLoc_Location(t)


def write_assembly(black: list, metals: list, dst: Path) -> None:
    """common.step.write, with each metal piece stored once and placed where it goes."""
    doc = TDocStd_Document(TCollection_ExtendedString("XmlOcaf"))
    st = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main())
    ct = XCAFDoc_DocumentTool.ColorTool_s(doc.Main())
    asm = st.NewShape()
    for shapes, rgb, places in [([b], BLACK, [(0.0, False)]) for b in black] + [([m], GOLD, at) for m, at in metals]:
        label = st.AddShape(shapes[0], False)
        ct.SetColor(label, Quantity_Color(*rgb, Quantity_TOC_RGB), XCAFDoc_ColorSurf)
        for x, turned in places:
            st.AddComponent(asm, label, place(x, turned))
    st.UpdateAssemblies()
    Interface_Static.SetCVal_s("write.step.schema", "AP214IS")
    Interface_Static.SetIVal_s("write.surfacecurve.mode", 0)
    w = STEPCAFControl_Writer()
    w.SetColorMode(True)
    w.Transfer(doc, STEPControl_AsIs)
    dst.parent.mkdir(parents=True, exist_ok=True)
    w.Write(str(dst))


def main() -> None:
    models = json.loads((HERE / "data" / "generated" / "models.json").read_text(encoding="utf-8"))
    done = 0
    for name, p in models.items():
        dst = HERE / "3dmodels" / f"{LIB}.3dshapes" / f"{name}.step"
        if dst.exists() and "--force" not in sys.argv:
            continue
        write_assembly(*DRAW[p["series"], p["kind"]](p), dst)
        done += 1
    print(f"{done} models written")


if __name__ == "__main__":
    main()
