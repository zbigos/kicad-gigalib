"""Shared KiCad writers and footprint geometry, used by every parts/*/*/generate.py.

* s-expression helpers (q, f, line, fp_text, symbol_property) and
  deterministic UUIDs (uid_scope / uid)
* rounded-rectangle outlines with exact line/arc clipping (RRect, clip_path),
  so silkscreen keeps its clearance to copper and courtyards follow the shape
* multi_wrap_graphics: silk + Fab + courtyard for a body on its pads
* with_solder: adds the solder model to a footprint and records its geometry
  for common/solder.py

Python 3.11+, standard library only.
"""
from __future__ import annotations

import json
import math
import re
import uuid
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

GENERATOR = "gigalib"
SYM_VERSION = "20231120"  # KiCad 8 (opens in 8 and 9)
FP_VERSION = "20240108"


@dataclass(frozen=True)
class Package:
    name: str
    body_l: float
    body_w: float
    height: float
    pad_span: float = 0.0
    pad_l: float = 0.0
    pad_w: float = 0.0
    model: str = ""
    manufacturer: str = ""
    pads: tuple = ()                 # explicit pads: ({num, x, y, w, h[, drill]}, ...)
    tht: bool = False
    shape: str = "rect"              # "round" for cylindrical bodies
    model_scale: tuple[float, float, float] = (1.0, 1.0, 1.0)
    pad_radius: float = 0.0          # > 0: roundrect pads
    outline: float | tuple[float, float] | None = None  # set: "wrap" footprint style
    outline_radius: float = 0.0
    terminal_w: float = 0.0          # terminals poking out of the body ends
    model_rotate: float = 0.0        # model rotation about Z (degrees, clockwise from above, as KiCad)

    @property
    def footprint(self) -> str:
        return f"L_{self.manufacturer}_{self.name}"

    @property
    def pad_x(self) -> float:
        return self.pad_span / 2 - self.pad_l / 2

    @property
    def size_text(self) -> str:
        def dim(v: float) -> str:  # 3.0, 3.3, 3.56, 5.18
            return num(round(v, 2), 1)
        return f"{dim(self.body_w)}x{dim(self.body_l)}x{dim(self.height)}"


def num(v: float, min_decimals: int = 0) -> str:
    """Shortest decimal text for v, with at least min_decimals decimals."""
    s = f"{v:.3f}".rstrip("0").rstrip(".")
    if min_decimals and "." not in s:
        s += "." + "0" * min_decimals
    return s


def q(s: str) -> str:
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def f(v: float) -> str:
    return num(round(v, 4)) if v else "0"


_uid_scope = ["", 0]


def uid_scope(name: str) -> None:
    """Start a new UUID sequence so regenerated files diff cleanly."""
    _uid_scope[:] = [name, 0]


def uid() -> str:
    _uid_scope[1] += 1
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"{GENERATOR}/{_uid_scope[0]}/{_uid_scope[1]}"))


def symbol_property(key: str, value: str, x: float, y: float, hidden: bool = True) -> str:
    hide = " hide" if hidden else ""
    return (f'\t\t(property {q(key)} {q(value)}\n'
            f'\t\t\t(at {f(x)} {f(y)} 0)\n'
            f'\t\t\t(effects (font (size 1.27 1.27)){hide})\n'
            f'\t\t)\n')


FAB_W, CRT_W = 0.10, 0.05
SILK_CLEAR = 0.2      # silk to pad copper
CRT_MARGIN = 0.25     # courtyard around body and pads
CRT_FILLET = 0.1      # radius of its inner corners


def line(x1, y1, x2, y2, layer, width) -> str:
    return (f"\t(fp_line (start {f(x1)} {f(y1)}) (end {f(x2)} {f(y2)})\n"
            f"\t\t(stroke (width {f(width)}) (type solid)) (layer {q(layer)}) (uuid {q(uid())}))\n")


def fp_text(kind: str, value: str, y: float, layer: str, hidden: bool = False) -> str:
    hide = " hide" if hidden else ""
    if kind == "user":
        return (f"\t(fp_text user {q(value)} (at 0 {f(y)} 0) (layer {q(layer)}) (uuid {q(uid())})\n"
                f"\t\t(effects (font (size 0.8 0.8) (thickness 0.12))))\n")
    return (f"\t(property {q(kind)} {q(value)} (at 0 {f(y)} 0) (layer {q(layer)}){hide} (uuid {q(uid())})\n"
            f"\t\t(effects (font (size 1 1) (thickness 0.15))))\n")


# A path is a list of ("line", p0, p1) and ("arc", p0, mid, p1) segments.
Pt = tuple[float, float]
Seg = tuple


def chain(*pts_and_arcs) -> list[Seg]:
    """Join points and arcs into a closed path; straight lines fill the gaps."""
    segs, cur = [], None
    items = list(pts_and_arcs)
    first = items[0] if items[0][0] != "arc" else items[0][1]
    for it in items + [first]:
        start = it[1] if it[0] == "arc" else it
        if cur is not None and math.dist(cur, start) > 1e-3:
            segs.append(("line", cur, start))
        if it[0] == "arc":
            segs.append(it)
            cur = it[3]
        else:
            cur = it
    return merge_lines(segs)


def merge_lines(segs: list[Seg]) -> list[Seg]:
    """Join consecutive collinear lines (also across the path's start)."""
    def collinear(a, b):
        if math.dist(a[2], b[1]) > 1e-6:                  # must touch
            return False
        (x0, y0), (x1, y1), (x2, y2) = a[1], a[2], b[2]
        cross = (x1 - x0) * (y2 - y1) - (y1 - y0) * (x2 - x1)
        dot = (x1 - x0) * (x2 - x1) + (y1 - y0) * (y2 - y1)
        return abs(cross) < 1e-6 and dot > 0
    out: list[Seg] = []
    for sg in segs:
        if out and sg[0] == "line" and out[-1][0] == "line" and collinear(out[-1], sg):
            out[-1] = ("line", out[-1][1], sg[2])
        else:
            out.append(sg)
    while len(out) > 1 and out[0][0] == "line" and out[-1][0] == "line" and collinear(out[-1], out[0]):
        out[0] = ("line", out[-1][1], out[0][2])
        out.pop()
    return out


def draw(segs: list[Seg], layer: str, width: float) -> str:
    out = []
    for sg in segs:
        if sg[0] == "line":
            out.append(line(*sg[1], *sg[2], layer, width))
        else:
            (x0, y0), (xm, ym), (x1, y1) = sg[1:]
            out.append(f"\t(fp_arc (start {f(x0)} {f(y0)}) (mid {f(xm)} {f(ym)}) (end {f(x1)} {f(y1)})\n"
                       f"\t\t(stroke (width {f(width)}) (type solid)) (layer {q(layer)}) (uuid {q(uid())}))\n")
    return "".join(out)


# Silkscreen width scales with the body size (in 1/100 inch):
# 0.15 mm on the smallest (0806) up to 1.0 mm on the largest (8787).
SILK_W_RANGE = ((8, 0.15), (87, 1.0))


def silk_width(pkg: Package) -> float:
    m = re.match(r"IH(?:LP|LE)-(\d\d)", pkg.name)            # Vishay's size code says it outright
    code = int(m[1]) if m else round(max(pkg.body_l, pkg.body_w) / 0.254)
    (c0, w0), (c1, w1) = SILK_W_RANGE
    code = min(max(code, c0), c1)
    return round(w0 + (code - c0) / (c1 - c0) * (w1 - w0), 2)


@dataclass(frozen=True)
class RRect:
    cx: float
    cy: float
    hx: float          # half sizes
    hy: float
    r: float           # corner radius

    def grow(self, d: float) -> "RRect":
        return RRect(self.cx, self.cy, self.hx + d, self.hy + d, self.r + d)

    def sdf(self, p: Pt) -> float:
        """Signed distance: negative inside."""
        qx = abs(p[0] - self.cx) - (self.hx - self.r)
        qy = abs(p[1] - self.cy) - (self.hy - self.r)
        if qx > 0:                                     # no min() / max(): this is called millions of times
            return (math.hypot(qx, qy) if qy > 0 else qx) - self.r
        return (qy if qy > 0 or qy > qx else qx) - self.r

    def prims(self) -> list:
        cx, cy, hx, hy, r = self.cx, self.cy, self.hx, self.hy, self.r
        x0, x1, y0, y1 = cx - hx, cx + hx, cy - hy, cy + hy
        out = [
            ("L", (cx, y0), (x1 - r, y0)),
            ("A", (x1 - r, y0 + r), r, -90, 0),
            ("L", (x1, y0 + r), (x1, y1 - r)),
            ("A", (x1 - r, y1 - r), r, 0, 90),
            ("L", (x1 - r, y1), (x0 + r, y1)),
            ("A", (x0 + r, y1 - r), r, 90, 180),
            ("L", (x0, y1 - r), (x0, y0 + r)),
            ("A", (x0 + r, y0 + r), r, 180, 270),
            ("L", (x0 + r, y0), (cx, y0)),
        ]
        return [pr for pr in out
                if (pr[0] == "A" and pr[2] > 1e-9) or (pr[0] == "L" and math.dist(pr[1], pr[2]) > 1e-9)]


def at(pr, t: float) -> Pt:
    if pr[0] == "L":
        (x0, y0), (x1, y1) = pr[1], pr[2]
        return (x0 + (x1 - x0) * t, y0 + (y1 - y0) * t)
    (cx, cy), r, a0, a1 = pr[1:]
    a = math.radians(a0 + (a1 - a0) * t)
    return (cx + r * math.cos(a), cy + r * math.sin(a))


def piece(pr, t0: float, t1: float):
    """Part of a primitive between parameters t0 and t1."""
    if pr[0] == "L":
        return ("L", at(pr, t0), at(pr, t1))
    a0, a1 = pr[3], pr[4]
    return ("A", pr[1], pr[2], a0 + (a1 - a0) * t0, a0 + (a1 - a0) * t1)


def as_items(prims: list) -> list:
    """Primitives -> the point/arc items understood by chain()."""
    items = []
    for pr in prims:
        if pr[0] == "L":
            items += [pr[1], pr[2]]
        elif abs(math.radians(pr[4] - pr[3])) * pr[2] < 0.05:   # sliver of an arc
            items += [at(pr, 0), at(pr, 1)]
        else:
            items.append(("arc", at(pr, 0), at(pr, 0.5), at(pr, 1)))
    return items


def outline_of(pkg: Package) -> tuple[float, float, float]:
    """Body outline (x size, y size, corner radius): from the 3D model when
    measured, else the datasheet body with a modest default radius."""
    if pkg.outline:
        ox, oy = pkg.outline if isinstance(pkg.outline, tuple) else (pkg.outline, pkg.outline)
        return ox, oy, pkg.outline_radius
    if pkg.shape == "round":
        return pkg.body_l, pkg.body_w, min(pkg.body_l, pkg.body_w) / 2
    r = round(min(1.0, max(0.08, 0.05 * min(pkg.body_l, pkg.body_w))), 2)
    return pkg.body_l, pkg.body_w, r


def pad_list(pkg: Package) -> list[dict]:
    if pkg.pads:
        return [dict(p) for p in pkg.pads]
    return [{"num": "1", "x": -pkg.pad_x, "y": 0.0, "w": pkg.pad_l, "h": pkg.pad_w},
            {"num": "2", "x": pkg.pad_x, "y": 0.0, "w": pkg.pad_l, "h": pkg.pad_w}]


def pad_rrect(p: dict, pkg: Package) -> RRect:
    if "drill" in p:                                   # THT pads are round/oval
        r = min(p["w"], p["h"]) / 2
    else:
        r = pkg.pad_radius or round(0.126 * min(p["w"], p["h"]), 2)
    return RRect(p["x"], p["y"], p["w"] / 2, p["h"] / 2, r)


def clip_path(prims: list, keep, min_len: float = 0.05) -> list[Seg]:
    """Pieces of a path where keep(point) > 0, as draw() segments."""
    out = []
    for pr in prims:
        n = 600
        ts = [k / n for k in range(n + 1)]
        inside = [keep(at(pr, t)) > 0 for t in ts]
        k = 0
        while k <= n:
            if not inside[k]:
                k += 1
                continue
            j = k
            while j + 1 <= n and inside[j + 1]:
                j += 1

            def edge(a, b):                            # bisect the keep boundary
                lo, hi = a, b
                for _ in range(50):
                    mid = (lo + hi) / 2
                    if (keep(at(pr, mid)) > 0) == (keep(at(pr, lo)) > 0):
                        lo = mid
                    else:
                        hi = mid
                return lo if keep(at(pr, lo)) > 0 else hi
            t0 = ts[k] if k == 0 else edge(ts[k - 1], ts[k])
            t1 = ts[j] if j == n else edge(ts[j + 1], ts[j])
            if t1 - t0 > 1e-6:
                pc = piece(pr, t0, t1)
                if pc[0] == "L":
                    if math.dist(pc[1], pc[2]) > min_len:
                        out.append(("line", pc[1], pc[2]))
                elif abs(math.radians(pc[4] - pc[3])) * pc[2] > min_len:
                    out.append(("arc", at(pc, 0), at(pc, 0.5), at(pc, 1)))
            k = j + 1
    return merge_lines(out) if out else out


def snap_ends(segs: list[Seg], tol: float = 0.002) -> list[Seg]:
    """Make end points that are meant to coincide identical, so a closed
    outline stays closed after rounding."""
    pts: list[Pt] = []

    def snap(p: Pt) -> Pt:
        for q_ in pts:
            if math.dist(p, q_) < tol:
                return q_
        pts.append(p)
        return p
    out = []
    for sg in segs:
        if sg[0] == "line":
            out.append(("line", snap(sg[1]), snap(sg[2])))
        else:
            out.append(("arc", snap(sg[1]), sg[2], snap(sg[3])))
    return out


def order_loop(segs: list[Seg]) -> list[Seg]:
    """Put snapped segments head to tail (flipping any that run backwards)."""
    left, out = list(segs[1:]), [segs[0]]
    while left:
        end = out[-1][-1]
        for k, sg in enumerate(left):
            if sg[1] == end:
                out.append(left.pop(k))
                break
            if sg[-1] == end:
                out.append((sg[0], sg[-1], *reversed(sg[1:-1]), sg[1]) if sg[0] == "arc"
                           else ("line", sg[2], sg[1]))
                left.pop(k)
                break
        else:                                          # open: start a new run
            out.append(left.pop(0))
    return out


def multi_wrap_graphics(pkg: Package, pin1: bool = True, extra_crt: tuple = (),
                        body=None, crt_r: float | None = None) -> tuple[str, float]:
    """wrap_graphics for any pad list (three-terminal SER, through-hole):
    silk on the body outline, wrapping round the inner side of every pad
    that crosses the body edge; pin 1 marked with the double-width "C" round
    its pad, or with the outward band when pad 1 is under the body;
    courtyard = body and pads grown by CRT_MARGIN; crt_r: one plain
    box around them instead, with this corner radius."""
    if body is None:
        ox, oy, r = outline_of(pkg)
        body = RRect(0, 0, ox / 2, oy / 2, r)
    plist = pad_list(pkg)
    pads = [pad_rrect(p, pkg) for p in plist]
    i1 = next((i for i, p in enumerate(plist) if str(p["num"]) == "1"), 0)
    sw = silk_width(pkg)
    clr = SILK_CLEAR + sw / 2
    keep = [pd.grow(clr) for pd in pads]

    def crosses(rr: RRect) -> bool:
        ds = [body.sdf(at(pr, t)) for pr in rr.prims() for t in (0, 0.25, 0.5, 0.75, 1)]
        return min(ds) < 0 < max(ds)

    def off_others(pt, skip):
        return min([k.sdf(pt) for j, k in enumerate(keep) if j != skip] or [1.0])

    # ---- silkscreen
    segs = clip_path(body.prims(), lambda pt: min(k.sdf(pt) for k in keep))
    for i, k in enumerate(keep):
        if crosses(k):
            segs += clip_path(k.prims(), lambda pt, i=i: min(-body.sdf(pt), off_others(pt, i)))
    if not pin1:                                       # non-polar part (resistor)
        pass
    elif crosses(keep[i1]):                            # thick "C" hugging pad 1
        c = pads[i1].grow(SILK_CLEAR + 1.5 * sw)
        segs += clip_path(c.prims(), lambda pt: min(-body.sdf(pt), off_others(pt, i1)))
    else:                                              # band outside the body edge nearest pad 1
        p1 = pads[i1]
        ax = "x" if abs(p1.cx) / body.hx >= abs(p1.cy) / body.hy else "y"
        s_ = (-1 if p1.cx <= 0 else 1) if ax == "x" else (-1 if p1.cy <= 0 else 1)
        k_ = 0 if ax == "x" else 1
        h = body.hx if ax == "x" else body.hy
        lim = max(h - body.r, 0.6 * h)                 # straight edge, or a sector of a round body
        inner = body.grow(-sw)                         # second line just inside the outline
        lim = max(lim - sw, 0.6 * (h - sw))
        segs += clip_path(inner.prims(),
                          lambda pt: min(s_ * pt[k_] - lim, min(k.sdf(pt) for k in keep)))
    silk = draw(merge_lines(segs), "F.SilkS", sw)

    fab = draw(chain(*as_items(body.prims())), "F.Fab", FAB_W)

    # ---- courtyard: outline of the union of body and pads, grown
    m = CRT_MARGIN
    base = body
    bg, pg = base.grow(m), [pd.grow(m) for pd in [*pads, *extra_crt]]
    if crt_r is not None:
        bx = RRect(0, 0, max(abs(rr.cx) + rr.hx for rr in (bg, *pg)), max(abs(rr.cy) + rr.hy for rr in (bg, *pg)), crt_r)
        return fab + silk + draw(chain(*as_items(bx.prims())), "F.CrtYd", CRT_W), bx.hy
    # edges shared by two outlines go to the body (then to the lower-numbered pad)
    eps = 1e-6
    crt = clip_path(bg.prims(), lambda pt: min(g_.sdf(pt) for g_ in pg) + eps, min_len=0.005)
    for i, g_ in enumerate(pg):
        crt += clip_path(g_.prims(), lambda pt, i=i: min([bg.sdf(pt) - eps] + [h.sdf(pt) + (-eps if j < i else eps)
                                                                             for j, h in enumerate(pg) if j != i]),
                         min_len=0.005)
    crt_txt = draw(order_loop(snap_ends(crt, tol=0.006)), "F.CrtYd", CRT_W)
    ext = max([bg.hy + abs(bg.cy)] + [abs(g_.cy) + g_.hy for g_ in pg])
    return fab + silk + crt_txt, ext


@dataclass(frozen=True)
class RPoly:
    """Convex polygon with rounded corners: the points `verts` (clockwise on
    screen, KiCad y-down) grown by r. Same interface as RRect, so the outline
    code works on chamfered seat plates too."""
    verts: tuple
    r: float = 0.0
    cx: float = 0.0
    cy: float = 0.0

    @property
    def hx(self) -> float:
        return max(abs(x) for x, _ in self.verts) + self.r

    @property
    def hy(self) -> float:
        return max(abs(y) for _, y in self.verts) + self.r

    def grow(self, d: float) -> "RPoly":
        if self.r + d >= 0:
            return RPoly(self.verts, self.r + d)
        # shrink below the corner radius: move every edge inwards and re-intersect
        k = -(self.r + d)
        n = len(self.verts)
        lines = []
        for i in range(n):
            (x0, y0), (x1, y1) = self.verts[i], self.verts[(i + 1) % n]
            nx, ny = self._normal(i)
            lines.append(((x0 - nx * k, y0 - ny * k), (x1 - x0, y1 - y0)))
        out = []
        for i in range(n):
            (p, u), (q, v) = lines[i - 1], lines[i]
            den = u[0] * v[1] - u[1] * v[0]
            t = ((q[0] - p[0]) * v[1] - (q[1] - p[1]) * v[0]) / den
            out.append((p[0] + u[0] * t, p[1] + u[1] * t))
        return RPoly(tuple(out), 0.0)

    @cached_property
    def _edges(self) -> list:
        """Per edge: start, outward normal, direction, length squared."""
        out = []
        for i, a in enumerate(self.verts):
            b = self.verts[(i + 1) % len(self.verts)]
            ux, uy = b[0] - a[0], b[1] - a[1]
            out.append((*a, *self._normal(i), ux, uy, ux * ux + uy * uy))
        return out

    def _normal(self, i: int) -> Pt:
        (x0, y0), (x1, y1) = self.verts[i], self.verts[(i + 1) % len(self.verts)]
        L = math.hypot(x1 - x0, y1 - y0)
        return ((y1 - y0) / L, -(x1 - x0) / L)

    def sdf(self, p: Pt) -> float:
        px, py = p
        inside, best, dmin = True, -1e9, 1e9
        for ax, ay, nx, ny, ux, uy, l2 in self._edges:
            s = nx * (px - ax) + ny * (py - ay)
            if s > best:
                best = s
            if s > 0:
                inside = False
            t = ((px - ax) * ux + (py - ay) * uy) / l2
            t = 0.0 if t < 0 else 1.0 if t > 1 else t
            d = math.hypot(px - ax - ux * t, py - ay - uy * t)
            if d < dmin:
                dmin = d
        return (best if inside else dmin) - self.r

    def prims(self) -> list:
        n, r, out = len(self.verts), self.r, []
        for i in range(n):
            a, b = self.verts[i], self.verts[(i + 1) % n]
            nx, ny = self._normal(i)
            out.append(("L", (a[0] + nx * r, a[1] + ny * r), (b[0] + nx * r, b[1] + ny * r)))
            if r > 1e-9:
                mx, my = self._normal((i + 1) % n)
                a0 = math.degrees(math.atan2(ny, nx))
                a1 = math.degrees(math.atan2(my, mx))
                while a1 <= a0:
                    a1 += 360
                out.append(("A", b, r, a0, a1))
        return [pr for pr in out
                if (pr[0] == "A" and pr[2] > 1e-9 and pr[4] - pr[3] > 1e-6)
                or (pr[0] == "L" and math.dist(pr[1], pr[2]) > 1e-9)]


def chamfer_rect(hx: float, hy: float, c: float, side: int = -1, r: float = 0.0) -> RPoly:
    """Rectangle (half sizes, including the radius r) with the two corners on
    `side` (-1 = left, the + terminal) cut off by c."""
    x, y = hx - r, hy - r
    c = max(0.0, c - r * (2 - math.sqrt(2)))       # the rounding cuts this much off the corner itself
    if side < 0:
        v = [(-x + c, -y), (x, -y), (x, y), (-x + c, y), (-x, y - c), (-x, -y + c)]
    else:
        v = [(-x, -y), (x - c, -y), (x, -y + c), (x, y - c), (x - c, y), (-x, y)]
    return RPoly(tuple(v), r)


def plus_mark(body, pads: list, sw: float, side: int = -1) -> tuple[str, "RRect | None"]:
    """A "+" in the top corner on `side` (the chamfered + corner of an
    electrolytic's seat plate): inside the outline, as near the corner as it
    fits clear of the outline line and of copper; where it doesn't fit inside
    (small cans), just outside the chamfer. Returns the silk and, when it sits
    outside the body, the box it takes up."""
    arm = round(max(2 * sw, min(0.9, 0.09 * 2 * min(body.hx, body.hy))), 2)
    clr = SILK_CLEAR + sw / 2 + sw                  # clear of copper and of the wrap line round the pad
    edge = 1.5 * sw                                 # keep off the outline silk

    def pts(cx, cy):
        return [(cx + dx, cy + dy) for dx, dy in ((-arm, 0), (arm, 0), (0, -arm), (0, arm), (0, 0))]

    def clear(ps):
        return all(pd.sdf(p) >= clr for pd in pads for p in ps)

    corner = (side * body.hx, -body.hy)
    step = 0.05
    cands = [(side * (body.hx - i * step), -(body.hy - j * step))
             for i in range(-int(2 * arm / step), int(body.hx / step))
             for j in range(-int(2 * arm / step), int(body.hy / step))]
    cands.sort(key=lambda c: math.dist(c, corner))   # nearest first, so the first fit is the best
    best = None
    for outside in (False, True):
        for cx, cy in cands:
            ps = pts(cx, cy)
            if outside:
                ok = all(body.sdf(p) >= edge + sw / 2 for p in ps)
            else:
                ok = all(body.sdf(p) <= -(edge + sw / 2) for p in ps)
            if ok and clear(ps):
                best = (cx, cy)
                break
        if best:
            break
    if best is None:
        return "", None
    cx, cy = best
    silk = (line(cx - arm, cy, cx + arm, cy, "F.SilkS", sw)
            + line(cx, cy - arm, cx, cy + arm, "F.SilkS", sw))
    box_ = RRect(cx, cy, arm + sw / 2, arm + sw / 2, sw / 2) if outside else None
    return silk, box_


SOLDER: dict[str, dict] = {}      # footprint name -> what common/solder.py needs
def union_outline(rects: list) -> list:
    """Corners of the union of rects, as one closed loop with the inside on the left (y up)."""
    xs, ys = sorted({v for r in rects for v in (r[0], r[2])}), sorted({v for r in rects for v in (r[1], r[3])})

    def full(i, j):
        if not (0 <= i < len(xs) - 1 and 0 <= j < len(ys) - 1):
            return False
        x, y = (xs[i] + xs[i + 1]) / 2, (ys[j] + ys[j + 1]) / 2
        return any(r[0] < x < r[2] and r[1] < y < r[3] for r in rects)

    step = {}
    for i in range(len(xs) - 1):
        for j in range(len(ys) - 1):
            if full(i, j):
                a, b, c, d = (xs[i], ys[j]), (xs[i + 1], ys[j]), (xs[i + 1], ys[j + 1]), (xs[i], ys[j + 1])
                for free, u, v in ((not full(i, j - 1), a, b), (not full(i + 1, j), b, c),
                                   (not full(i, j + 1), c, d), (not full(i - 1, j), d, a)):
                    if free:
                        assert u not in step, "courtyard outline touches itself"
                        step[u] = v
    start = min(step)
    loop, q = [start], step.pop(start)
    while q != start:
        loop.append(q)
        q = step.pop(q)
    assert not step, "courtyard is not one closed outline"
    n = len(loop)
    return [loop[k] for k in range(n)
            if not (loop[k - 1][0] == loop[k][0] == loop[(k + 1) % n][0]
                    or loop[k - 1][1] == loop[k][1] == loop[(k + 1) % n][1])]


def grown_outline(poly: list, m: float, r: float) -> list:
    """Outline m outside a right-angled polygon; outer corners have radius m, inner ones r."""
    n, big = len(poly), m + r
    d = [((poly[(i + 1) % n][0] - x) / math.dist(poly[i], poly[(i + 1) % n]),
          (poly[(i + 1) % n][1] - y) / math.dist(poly[i], poly[(i + 1) % n])) for i, (x, y) in enumerate(poly)]
    nor = [(uy, -ux) for ux, uy in d]                       # pointing out
    size = [math.dist(poly[i], poly[(i + 1) % n]) for i in range(n)]
    convex = [d[i - 1][0] * d[i][1] - d[i - 1][1] * d[i][0] > 0 for i in range(n)]

    # Grow by m + r first. Every inner corner then is a point: the fillet centre.
    centre = {}
    for i in range(n):
        if convex[i]:
            continue
        e, k = (i - 1) % n, i                               # edges before and after the corner
        x, y = poly[i]
        se, sk = size[e] < big, size[k] < big               # too short: the next corner's arc is there
        if se and sk:                                       # the arcs of both neighbours meet
            a, b = poly[e], poly[(i + 1) % n]
            w = math.dist(a, b)
            h = math.sqrt(big ** 2 - w ** 2 / 4)
            u = ((b[1] - a[1]) / w, -(b[0] - a[0]) / w)
            c = ((a[0] + b[0]) / 2 + h * u[0], (a[1] + b[1]) / 2 + h * u[1])
        elif se:                                            # arc round the start of e, line of k
            a = math.sqrt(big ** 2 - (big - size[e]) ** 2)
            c = (x + nor[k][0] * big + nor[e][0] * a, y + nor[k][1] * big + nor[e][1] * a)
        elif sk:
            a = math.sqrt(big ** 2 - (big - size[k]) ** 2)
            c = (x + nor[e][0] * big + nor[k][0] * a, y + nor[e][1] * big + nor[k][1] * a)
        else:
            c = (x + big * (nor[e][0] + nor[k][0]), y + big * (nor[e][1] + nor[k][1]))
        centre[i] = (c, se, sk)

    def toward(a, b, dist):
        s = dist / math.dist(a, b)
        return (a[0] + (b[0] - a[0]) * s, a[1] + (b[1] - a[1]) * s)

    segs = []
    for i in range(n):
        e, k = (i - 1) % n, i
        x, y = poly[i]
        if convex[i]:
            a = (x + m * nor[e][0], y + m * nor[e][1])
            b = (x + m * nor[k][0], y + m * nor[k][1])
            if e in centre and centre[e][2]:                # starts at the fillet of a short edge
                a = toward(poly[i], centre[e][0], m)
            nxt = (i + 1) % n
            if nxt in centre and centre[nxt][1]:
                b = toward(poly[i], centre[nxt][0], m)
            mid = ((a[0] + b[0]) / 2 - x, (a[1] + b[1]) / 2 - y)
            q = m / math.hypot(*mid)
            segs.append(("arc", a, (x + mid[0] * q, y + mid[1] * q), b))
        else:
            c, se, sk = centre[i]
            a = toward(c, poly[e], r) if se else (c[0] - r * nor[e][0], c[1] - r * nor[e][1])
            b = toward(c, poly[(i + 1) % n], r) if sk else (c[0] - r * nor[k][0], c[1] - r * nor[k][1])
            mid = ((a[0] + b[0]) / 2 - c[0], (a[1] + b[1]) / 2 - c[1])
            q = r / math.hypot(*mid)
            segs.append(("arc", a, (c[0] + mid[0] * q, c[1] + mid[1] * q), b))
    out = []
    for sg, nx in zip(segs, segs[1:] + segs[:1]):
        out.append(sg)
        if math.dist(sg[3], nx[1]) > 1e-6:
            out.append(("line", sg[3], nx[1]))
    return out


def pin1_triangle(tip: float, y: float, h: float) -> str:
    """Filled triangle of height h pointing right; the round outline rounds its corners."""
    r = 0.13 * h
    x1, x0, hy = tip - r, tip - 0.85 * h + r, h / 2 - r
    pts = " ".join(f"(xy {f(a)} {f(b)})" for a, b in ((x1, y), (x0, y - hy), (x0, y + hy)))
    return (f"\t(fp_poly (pts {pts})\n\t\t(stroke (width {f(2 * r)}) (type solid)) (fill solid) "
            f"(layer \"F.SilkS\") (uuid {q(uid())}))\n")


_PAD_RE = re.compile(r'\(pad "[^"]*" smd \w+ \(at ([-\d.]+) ([-\d.]+)(?: [-\d.]+)?\) \(size ([\d.]+) ([\d.]+)\)')
_FAB_RE = re.compile(r'\((?:start|end|mid|xy|center) ([-\d.]+) ([-\d.]+)\)')


def with_solder(text: str, model_dir: str, fillet_h: float) -> str:
    """Add the solder model (reflowed solder on each SMD pad, with a fillet
    climbing the part's termination) as a second model of the footprint and
    record its geometry for common/solder.py. fillet_h: fillet height at
    the body edge."""
    name = re.search(r'^\(footprint "([^"]+)"', text)[1]
    pads = [tuple(map(float, m.groups())) for m in _PAD_RE.finditer(text)]
    if not pads:
        return text
    fab = []
    for blk in re.findall(r'\t\(fp_(?:line|arc|poly|circle|rect)[^\n]*\n[^\n]*\(layer "F\.Fab"\)', text):
        fab += [tuple(map(float, m)) for m in _FAB_RE.findall(blk)]
    if not fab:
        return text
    xs, ys = [p[0] for p in fab], [p[1] for p in fab]
    lib = Path(model_dir.rstrip("/")).name
    SOLDER[name] = {"lib": lib, "pads": pads, "body": [min(xs), min(ys), max(xs), max(ys)],
                    "h": round(fillet_h, 4)}
    model = (f"\t(model {q(model_dir.rstrip('/') + '/' + name + '_solder.step')}\n"
             f"\t\t(offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))\n")
    return text[: text.rstrip().rfind(")")] + model + ")\n"


_PASTE_RE = re.compile(r'(\t\(pad "[^"]*" smd roundrect \(at ([-\d.]+) ([-\d.]+)\) \(size ([\d.]+) ([\d.]+)\)\n'
                       r'\t\t\(layers "F\.Cu") "F\.Paste"( "F\.Mask"\) \(roundrect_rratio ([\d.]+)\))')


def split_paste(text: str, limit: float = 5.0, bar: float = 0.75) -> str:
    """Replace the paste opening of every pad longer or wider than `limit` by a
    grid of rounded rectangles no larger than limit x limit, `bar` apart. The
    grid fills the pad to its edges and the corners keep the pad's radius, so
    paste never reaches past the copper. Call it last: it adds paste-only pads."""
    windows = []

    def cells(size: float) -> tuple[list[float], float]:
        n = math.ceil(round((size + bar) / (limit + bar), 6))
        w = (size - (n - 1) * bar) / n
        return [(i - (n - 1) / 2) * (w + bar) for i in range(n)], w

    def split(m: re.Match) -> str:
        x, y, w, h, ratio = (float(m[i]) for i in (2, 3, 4, 5, 7))
        if max(w, h) <= limit:
            return m[0]
        (xs, cw), (ys, ch) = cells(w), cells(h)
        r = min(ratio * min(w, h), min(cw, ch) / 2)
        windows.extend(
            f"\t(pad \"\" smd roundrect (at {f(x + dx)} {f(y + dy)}) (size {f(cw)} {f(ch)})\n"
            f"\t\t(layers \"F.Paste\") (roundrect_rratio {r / min(cw, ch):.6g}) (uuid {q(uid())}))\n"
            for dy in ys for dx in xs)
        return m[1] + m[6]

    text = _PASTE_RE.sub(split, text)
    end = text.index("\t(model ") if "\t(model " in text else text.rstrip().rfind(")")
    return text[:end] + "".join(windows) + text[end:]


def write_solder_manifest(path: Path, names) -> None:
    path.write_text(json.dumps({n: SOLDER[n] for n in sorted(names) if n in SOLDER}, indent=1))
