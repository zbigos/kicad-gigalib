"""Solids for moulded packages with bent leads (pip install cadquery-ocp)."""
from __future__ import annotations

import math

from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakeWire
from OCP.BRepOffsetAPI import BRepOffsetAPI_ThruSections
from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
from OCP.GC import GC_MakeArcOfCircle
from OCP.gp import gp_Pnt, gp_Vec

LEG = math.radians(80)              # slope of the lead between its two bends


def wire(edges):
    mk = BRepBuilderAPI_MakeWire()
    for e in edges:
        mk.Add(e)
    return mk.Wire()


def line(a, b):
    return BRepBuilderAPI_MakeEdge(gp_Pnt(*a), gp_Pnt(*b)).Edge()


def arc(a, m, b):
    return BRepBuilderAPI_MakeEdge(GC_MakeArcOfCircle(gp_Pnt(*a), gp_Pnt(*m), gp_Pnt(*b)).Value()).Edge()


def prism(edges, vec):
    return BRepPrimAPI_MakePrism(BRepBuilderAPI_MakeFace(wire(edges)).Face(), gp_Vec(*vec)).Shape()


def section(body, inset, z, r):
    """Rounded rectangle at height z, `inset` inside the body outline."""
    x0, x1, y0, y1 = body[0] + inset, body[1] - inset, -body[3] + inset, -body[2] - inset
    d = r * (1 - math.sqrt(0.5))
    return wire([
        line((x0 + r, y0, z), (x1 - r, y0, z)), arc((x1 - r, y0, z), (x1 - d, y0 + d, z), (x1, y0 + r, z)),
        line((x1, y0 + r, z), (x1, y1 - r, z)), arc((x1, y1 - r, z), (x1 - d, y1 - d, z), (x1 - r, y1, z)),
        line((x1 - r, y1, z), (x0 + r, y1, z)), arc((x0 + r, y1, z), (x0 + d, y1 - d, z), (x0, y1 - r, z)),
        line((x0, y1 - r, z), (x0, y0 + r, z)), arc((x0, y0 + r, z), (x0 + d, y0 + d, z), (x0 + r, y0, z))])


def moulded(o):
    """Moulded body: widest where the leads leave it, tapering up and down."""
    b, (z0, z1), zl = o["body"], o["z"], o["lead_z"]
    k = math.tan(math.radians(o["draft"]))
    r = 0.03 * min(b[1] - b[0], b[3] - b[2])
    c = 0.4 * r                                             # broken top edge
    ts = BRepOffsetAPI_ThruSections(True, True)
    for inset, z in ((k * (zl - z0), z0), (0, zl - o["t"] / 2), (0, zl + o["t"] / 2),
                     (k * (z1 - c - zl), z1 - c), (k * (z1 - c - zl) + c, z1)):
        ts.AddWire(section(b, inset, z, r))
    ts.Build()
    return ts.Shape()


def gull(s, edge, tip, foot, y, w, t, zl, cap=0.1):
    """Bent lead on side s (-1 left, 1 right): out of the body at height zl, foot on z = 0."""
    zf = t / 2
    knee = tip - s * foot                                   # heel, end of the foot
    top = knee - s * (zl - zf) / math.tan(LEG)
    pts = [(edge - s * cap, zl), (top, zl), (knee, zf), (tip, zf)]
    turn = LEG / 2                                          # half the bend angle
    if zl - zf < 2.2 * t:                                   # little drop: gentler bends
        r = 0.55 * (zl - zf) / math.tan(turn)
    else:
        r = 1.1 * t
    r = min(max(r, 0.55 * t), 0.95 * (zl - zf) / math.sin(LEG) / 2 / math.tan(turn))
    r = min(r, 0.95 * max(abs(top - edge) + cap, 0.02) / math.tan(turn), 0.95 * foot / math.tan(turn))

    def side(d):
        """Tangent and middle points of both bends, offset by d from the centre line."""
        out = []
        for (c, before, after, sg) in ((pts[1], pts[0], pts[2], -1), (pts[2], pts[1], pts[3], 1)):
            u = _unit(before, c)
            v = _unit(c, after)
            q = r * math.tan(turn)
            a, b = (c[0] - u[0] * q, c[1] - u[1] * q), (c[0] + v[0] * q, c[1] + v[1] * q)
            n = (0.0, 1.0)                                  # both straight ends run level
            flat = a if sg < 0 else b
            cen = (flat[0] + n[0] * sg * r, flat[1] + n[1] * sg * r)
            rr = r - sg * d
            pa, pb = [(cen[0] + (p[0] - cen[0]) * rr / r, cen[1] + (p[1] - cen[1]) * rr / r) for p in (a, b)]
            m = _unit(cen, ((pa[0] + pb[0]) / 2, (pa[1] + pb[1]) / 2))
            out += [pa, (cen[0] + m[0] * rr, cen[1] + m[1] * rr), pb]
        return out

    Y = -y - w / 2
    P = lambda p: (p[0], Y, p[1])
    up, lo = side(t / 2), side(-t / 2)
    a0, a1 = (pts[0][0], zl + t / 2), (pts[0][0], zl - t / 2)
    e0, e1 = (tip, t), (tip, 0.0)
    edges = [line(P(a0), P(up[0])), arc(*map(P, up[:3])), line(P(up[2]), P(up[3])), arc(*map(P, up[3:])),
             line(P(up[5]), P(e0)), line(P(e0), P(e1)), line(P(e1), P(lo[5])),
             arc(P(lo[5]), P(lo[4]), P(lo[3])), line(P(lo[3]), P(lo[2])), arc(P(lo[2]), P(lo[1]), P(lo[0])),
             line(P(lo[0]), P(a1)), line(P(a1), P(a0))]
    return prism(edges, (0, w, 0))


def _unit(a, b):
    d = math.hypot(b[0] - a[0], b[1] - a[1])
    return ((b[0] - a[0]) / d, (b[1] - a[1]) / d)


def plate(pts, z0, z1):
    p = [(x, -y, z0) for x, y in pts]
    return prism([line(a, b) for a, b in zip(p, p[1:] + p[:1])], (0, 0, z1 - z0))
