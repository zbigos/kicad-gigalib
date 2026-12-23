"""3D model of a four-pad ceramic package with a metal lid (pip install cadquery-ocp)."""
from __future__ import annotations

from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.BRepFilletAPI import BRepFilletAPI_MakeFillet
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
from OCP.TopAbs import TopAbs_EDGE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS
from OCP.BRepAdaptor import BRepAdaptor_Curve

from common.ceramic import PIN_SIGN
from common.step import box

CERAMIC = (0.09, 0.09, 0.09)
LID = (0.52, 0.51, 0.48)
TIN = (0.80, 0.80, 0.80)
DOT = (0.03, 0.03, 0.03)
FOOT = 0.02                       # terminals stand this far below the ceramic


def cylinder(x, y, z, r, h):
    return BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(x, y, z), gp_Dir(0, 0, 1)), r, h).Shape()


def round_corners(shape, r):
    """Fillet the vertical edges."""
    fil, e = BRepFilletAPI_MakeFillet(shape), TopExp_Explorer(shape, TopAbs_EDGE)
    while e.More():
        edge = TopoDS.Edge_s(e.Current()) if hasattr(TopoDS, "Edge_s") else TopoDS.Edge(e.Current())
        c = BRepAdaptor_Curve(edge)
        a, b = c.Value(c.FirstParameter()), c.Value(c.LastParameter())
        if abs(a.Z() - b.Z()) > 1e-6:
            fil.Add(r, edge)
        e.Next()
    fil.Build()
    return fil.Shape()


def build(p: dict) -> list:
    """Shapes and colours. The STEP's y axis points up, so pin 1 is at (-x, -y)."""
    hx, hy, H = p["body_l"] / 2, p["body_w"] / 2, p["height"]
    zl = H - p["lid_t"]
    base = box(-hx, -hy, FOOT, hx, hy, zl)
    notches = [(sx * hx, sy * hy, p["corner_r"]) for sx in (-1, 1) for sy in (-1, 1)]
    if p.get("side_notch_r"):
        notches += [(0, s * hy, p["side_notch_r"]) for s in (-1, 1)]
    for x, y, r in notches:
        base = BRepAlgoAPI_Cut(base, cylinder(x, y, -1, r, H + 2)).Shape()
    ix, iy = p["lid_inset_x"], p["lid_inset_y"]
    lid = round_corners(box(-hx + ix, -hy + iy, zl, hx - ix, hy - iy, H), p["lid_r"])
    out = [(base, CERAMIC), (lid, LID)]
    tx, ty = p["term_gap_x"] / 2, p["term_gap_y"] / 2
    for n, (sx, sy) in PIN_SIGN.items():
        sy = -sy
        x0, x1, y0, y1 = sx * tx, sx * (tx + p["term_l"]), sy * ty, sy * (ty + p["term_w"])
        t = box(min(x0, x1), min(y0, y1), 0, max(x0, x1), max(y0, y1), FOOT + 0.01)
        for x, y, r in notches:
            t = BRepAlgoAPI_Cut(t, cylinder(x, y, -1, r + 0.01, 3)).Shape()
        out.append((t, TIN))
    if p.get("dot_r"):                                      # pin 1 dot on the lid
        out.append((cylinder(-hx + p["dot_x"], -hy + p["dot_y"], H - 0.004, p["dot_r"], 0.008), DOT))
    return out
