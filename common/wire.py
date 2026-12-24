"""Round wire for the 3D models: coils, bent leads and the posts they go round
(pip install cadquery-ocp)."""
from __future__ import annotations

import math

from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakeWire
from OCP.BRepGProp import BRepGProp
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakePipe, BRepOffsetAPI_ThruSections
from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism, BRepPrimAPI_MakeSphere
from OCP.GC import GC_MakeArcOfCircle
from OCP.GeomAPI import GeomAPI_Interpolate
from OCP.GProp import GProp_GProps
from OCP.gp import gp_Ax2, gp_Circ, gp_Dir, gp_Elips, gp_Pnt, gp_Vec

try:
    from OCP.TColgp import TColgp_HArray1OfPnt as Points
except ImportError:                                      # cadquery-ocp 8 and later
    from OCP.collections import HArray1_gp_Pnt as Points


def _edge_ring(p, q, d: float):
    """Disc of diameter d at p, facing q."""
    ring = gp_Circ(gp_Ax2(gp_Pnt(*p), gp_Dir(*(q[i] - p[i] for i in range(3)))), d / 2)
    return BRepBuilderAPI_MakeFace(BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(ring).Edge()).Wire()).Face()


def bent(corners: list[tuple], d: float, r: float) -> list:
    """Solids of a wire of diameter d along a polyline: straight pieces, and bends of radius r
    (less where the legs are short). The first end is a ball, to join another wire at any angle."""
    out = [BRepPrimAPI_MakeSphere(gp_Pnt(*corners[0]), d / 2).Shape()]
    spine, at = BRepBuilderAPI_MakeWire(), corners[0]
    for p, c, q in zip(corners, corners[1:], corners[2:]):
        u, v = ([(e[i] - c[i]) / math.dist(e, c) for i in range(3)] for e in (p, q))
        half = math.acos(max(-1, min(1, sum(a * b for a, b in zip(u, v))))) / 2
        t = min(r / math.tan(half), 0.45 * math.dist(p, c), 0.45 * math.dist(q, c))
        m = [u[i] + v[i] for i in range(3)]
        rr, k = t * math.tan(half), 1 / math.hypot(*m)
        s, e = (tuple(c[i] + t * w[i] for i in range(3)) for w in (u, v))
        mid = tuple(c[i] + m[i] * k * (rr / math.sin(half) - rr) for i in range(3))
        spine.Add(BRepBuilderAPI_MakeEdge(gp_Pnt(*at), gp_Pnt(*s)).Edge())
        spine.Add(BRepBuilderAPI_MakeEdge(GC_MakeArcOfCircle(gp_Pnt(*s), gp_Pnt(*mid), gp_Pnt(*e)).Value()).Edge())
        at = e
    spine.Add(BRepBuilderAPI_MakeEdge(gp_Pnt(*at), gp_Pnt(*corners[-1])).Edge())
    return out + [BRepOffsetAPI_MakePipe(spine.Wire(), _edge_ring(corners[0], corners[1], d)).Shape()]


def tube(points: list[tuple], d: float, piece: int = 0) -> list:
    """Solids of a round wire of diameter d on a smooth curve through the points (a coil), cut
    into pieces of `piece` points: OCC fails without a word on long sweeps."""
    out, piece = [], piece or len(points)
    for k in range(0, len(points) - 1, piece):
        pts = points[k:k + piece + 1]
        arr = Points(1, len(pts))
        for i, p in enumerate(pts, 1):
            arr.SetValue(i, gp_Pnt(*p))
        ip = GeomAPI_Interpolate(arr, False, 1e-6)
        ip.Perform()
        spine = BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(ip.Curve()).Edge()).Wire()
        out.append(BRepOffsetAPI_MakePipe(spine, _edge_ring(pts[0], pts[1], d)).Shape())
        want, props = sum(map(math.dist, pts, pts[1:])) * math.pi * d * d / 4, GProp_GProps()
        BRepGProp.VolumeProperties_s(out[-1], props)
        if abs(props.Mass() / want - 1) > 0.05:
            raise SystemExit(f"wire sweep failed: volume {props.Mass():.4g} instead of {want:.4g}")
    return out


def barrel(sections: list[tuple]):
    """Upright body, round or oval, through sections (half width x, half width y, z)."""
    loft = BRepOffsetAPI_ThruSections(True, False)
    for a, b, z in sections:
        big, small, x = (a, b, gp_Dir(1, 0, 0)) if a >= b else (b, a, gp_Dir(0, 1, 0))
        e = BRepBuilderAPI_MakeEdge(gp_Elips(gp_Ax2(gp_Pnt(0, 0, z), gp_Dir(0, 0, 1), x), big, small)).Edge()
        loft.AddWire(BRepBuilderAPI_MakeWire(e).Wire())
    loft.Build()
    return loft.Shape()


def prism(outline: list[tuple], z0: float, z1: float):
    """Upright prism on a polygon of (x, y) corners."""
    w = BRepBuilderAPI_MakeWire()
    for a, b in zip(outline, outline[1:] + outline[:1]):
        w.Add(BRepBuilderAPI_MakeEdge(gp_Pnt(*a, z0), gp_Pnt(*b, z0)).Edge())
    return BRepPrimAPI_MakePrism(BRepBuilderAPI_MakeFace(w.Wire()).Face(), gp_Vec(0, 0, z1 - z0)).Shape()
