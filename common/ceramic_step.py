"""3D model of a crystal or oscillator: ceramic with a metal lid, or moulded plastic
(pip install cadquery-ocp)."""
from __future__ import annotations

from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.BRepFilletAPI import BRepFilletAPI_MakeFillet
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
from OCP.TopAbs import TopAbs_EDGE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS
from OCP.BRepAdaptor import BRepAdaptor_Curve

from common.ceramic import places
from common.step import box

CERAMIC = (0.09, 0.09, 0.09)
LID = (0.52, 0.51, 0.48)
TIN = (0.80, 0.80, 0.80)
DOT = (0.03, 0.03, 0.03)           # marking on metal
PRINT = (0.70, 0.70, 0.68)         # marking on black plastic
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


def ink(p: dict) -> tuple:
    return DOT if p["lid_t"] else PRINT


def build(p: dict) -> list:
    """Shapes and colours. The STEP's y axis points up, so pin 1 is at (-x, -y).
    lid_t = 0: plastic body without a lid."""
    hx, hy, H = p["body_l"] / 2, p["body_w"] / 2, p["height"]
    zl = H - p["lid_t"]
    base = box(-hx, -hy, FOOT, hx, hy, zl)
    r = p.get("notch_r", 0)                                 # half-round notches in the long and short sides
    notches = [(sx * hx, sy * hy, p["corner_r"]) for sx in (-1, 1) for sy in (-1, 1) if p.get("corner_r")]
    notches += [(x, s * hy, r) for x in p.get("notch_x", []) for s in (-1, 1)]
    notches += [(s * hx, y, r) for y in p.get("notch_y", []) for s in (-1, 1)]
    for x, y, r in notches:
        base = BRepAlgoAPI_Cut(base, cylinder(x, y, -1, r, H + 2)).Shape()
    out = [(base, CERAMIC)]
    if p["lid_t"]:
        ix, iy = p["lid_inset_x"], p["lid_inset_y"]
        out.append((round_corners(box(-hx + ix, -hy + iy, zl, hx - ix, hy - iy, H), p["lid_r"]), LID))
    for _, x, y, l, w in places(p, "term"):
        t = box(x - l / 2, -y - w / 2, 0, x + l / 2, -y + w / 2, FOOT + 0.01)
        for nx, ny, r in notches:
            t = BRepAlgoAPI_Cut(t, cylinder(nx, ny, -1, r + 0.01, 3)).Shape()
        out.append((t, TIN))
    if p.get("dot_r"):                                      # pin 1 dot
        out.append((cylinder(-hx + p["dot_x"], -hy + p["dot_y"], H - 0.004, p["dot_r"], 0.008), ink(p)))
    return out
