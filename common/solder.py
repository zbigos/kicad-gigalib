"""Solder 3D models: reflowed solder on each SMD pad, with a concave fillet
climbing from the pad's outer edge to the part's termination at the body
edge. KiCad shows it as the footprint's second model, so the board looks
soldered whatever the part model is.

generate.py records the geometry in data/generated/solder.json (through
common.kicad.with_solder); the vendor's make_models.py calls build_all().
"""
from __future__ import annotations

import json
from pathlib import Path

from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakePrism
from OCP.gp import gp_Pnt, gp_Vec

from common.step import write

SOLDER = (0.72, 0.73, 0.75)
LAYER = 0.06          # solder on the pad, mm (above KiCad's ~0.035 mm copper)
EDGE = 0.01           # solder kept inside the copper edge
FALLBACK: list = []          # fillets whose shoulders couldn't be rounded
# No face of the solder may lie in a plane of the part, the pad or the board,
# or the 3D viewer flickers between them (z-fighting):
SINK = 0.02           # solder bottom below the board surface (inside the board)
INSET = 0.02          # fillet starts this far inside the termination
SIDE = 0.01           # fillet sides kept inside the part's own sides


def fillet(axis: str, sign: int, edge: float, outer: float, lo: float, hi: float, h: float):
    """Solder from inside the termination (height h at the body edge) out to
    the pad's outer edge: a concave circular-arc meniscus extruded across the
    pad, with the two side edges rounded (radius shrinking towards the pad
    edge). Exact geometry, no fitted surfaces."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeWire
    from OCP.BRepFilletAPI import BRepFilletAPI_MakeFillet
    from OCP.GC import GC_MakeArcOfCircle
    from OCP.BRep import BRep_Tool
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopAbs import TopAbs_EDGE
    from OCP.TopoDS import TopoDS
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.GeomAbs import GeomAbs_Circle

    end = outer - sign * EDGE
    back = edge - sign * INSET
    run = abs(end - edge)
    h = max(h, LAYER * 1.5)

    def P(a, z, u):
        return gp_Pnt(a, u, z) if axis == "x" else gp_Pnt(u, a, z)
    # concave arc: from (edge, h) to (end, LAYER), sagging towards the corner (edge, 0)
    mx, mz = (edge + end) / 2, (h + LAYER) / 2
    cx, cz = edge, LAYER
    k = 0.38
    mid = (mx + (cx - mx) * k, mz + (cz - mz) * k)
    u0 = lo
    arc = GC_MakeArcOfCircle(P(edge, h, u0), P(mid[0], mid[1], u0), P(end, LAYER, u0)).Value()
    w = BRepBuilderAPI_MakeWire()
    w.Add(BRepBuilderAPI_MakeEdge(P(back, -SINK, u0), P(back, h, u0)).Edge())
    w.Add(BRepBuilderAPI_MakeEdge(P(back, h, u0), P(edge, h, u0)).Edge())
    w.Add(BRepBuilderAPI_MakeEdge(arc).Edge())
    w.Add(BRepBuilderAPI_MakeEdge(P(end, LAYER, u0), P(end, -SINK, u0)).Edge())
    w.Add(BRepBuilderAPI_MakeEdge(P(end, -SINK, u0), P(back, -SINK, u0)).Edge())
    face = BRepBuilderAPI_MakeFace(w.Wire()).Face()
    vec = gp_Vec(0, hi - lo, 0) if axis == "x" else gp_Vec(hi - lo, 0, 0)
    body = BRepPrimAPI_MakePrism(face, vec).Shape()

    # round the two arc edges (where the meniscus meets the sides)
    r_top = min(0.45 * (h - LAYER), 0.3 * (hi - lo), 0.6 * run)
    r_end = min(0.8 * LAYER, r_top)
    if r_top < 0.01:
        return body
    fil = BRepFilletAPI_MakeFillet(body)
    ex = TopExp_Explorer(body, TopAbs_EDGE)
    n = 0
    while ex.More():
        e = TopoDS.Edge_s(ex.Current()) if hasattr(TopoDS, "Edge_s") else TopoDS.Edge(ex.Current())
        c = BRepAdaptor_Curve(e)
        if c.GetType() == GeomAbs_Circle:
            p0 = c.Value(c.FirstParameter())
            z0 = p0.Z()
            r0, r1 = (r_top, r_end) if z0 > (h + LAYER) / 2 else (r_end, r_top)
            fil.Add(r0, r1, e)
            n += 1
        ex.Next()
    try:
        fil.Build()
        if fil.IsDone() and n:
            return fil.Shape()
    except Exception:
        pass
    FALLBACK.append(round(r_top, 3))
    return body


def solder_shapes(spec: dict) -> list:
    bx0, by0, bx1, by1 = spec["body"]
    h = spec["h"]
    out = []
    for x, y, w, hh in spec["pads"]:
        px0, px1, py0, py1 = x - w / 2, x + w / 2, y - hh / 2, y + hh / 2
        lo_y, hi_y = py0 + EDGE, py1 - EDGE
        lo_x, hi_x = px0 + EDGE, px1 - EDGE
        made = False
        # fillets where the pad sticks out from under the body
        if px1 > bx1 + 0.02 and px0 < bx1:
            out.append(fillet("x", 1, bx1, px1, lo_y, hi_y, h)); made = True
        if px0 < bx0 - 0.02 and px1 > bx0:
            out.append(fillet("x", -1, bx0, px0, lo_y, hi_y, h)); made = True
        if not made:
            if py1 > by1 + 0.02 and py0 < by1:
                out.append(fillet("y", 1, by1, py1, lo_x, hi_x, h)); made = True
            if py0 < by0 - 0.02 and py1 > by0:
                out.append(fillet("y", -1, by0, py0, lo_x, hi_x, h)); made = True
        # flat solder on the rest of the pad: only under the body, where
        # it's hidden, when there is a fillet; the whole pad otherwise
        if made:
            cx0, cx1 = max(lo_x, bx0 + INSET), min(hi_x, bx1 - INSET)
            cy0, cy1 = max(lo_y, by0 + INSET), min(hi_y, by1 - INSET)
            if cx1 - cx0 > 1e-3 and cy1 - cy0 > 1e-3:
                out.append(BRepPrimAPI_MakeBox(gp_Pnt(cx0, cy0, -SINK), gp_Pnt(cx1, cy1, LAYER)).Shape())
        else:
            out.append(BRepPrimAPI_MakeBox(gp_Pnt(lo_x, lo_y, -SINK), gp_Pnt(hi_x, hi_y, LAYER)).Shape())
    return [(s, SOLDER) for s in out]


def build_all(manifest: Path, models: Path, force: bool = False) -> int:
    """Write the solder models listed in solder.json that don't exist yet."""
    n = 0
    for name, spec in json.loads(manifest.read_text()).items():
        dst = models / spec["lib"] / f"{name}_solder.step"
        if dst.exists() and not force:
            continue
        write(solder_shapes(spec), dst)
        n += 1
    if FALLBACK:
        print(f"{len(FALLBACK)} fillets left with square shoulders")
    return n
