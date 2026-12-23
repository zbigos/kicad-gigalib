"""Power inductors, shared by the vendor generate.py scripts: the generic
inductor symbol, the silkscreen / Fab / courtyard of a moulded two-pad part,
and the text forms of inductance and current.

Python 3.11+, standard library only.
"""
from __future__ import annotations

import math

from common.kicad import (CRT_MARGIN, CRT_W, FAB_W, SILK_CLEAR, Package, Pt, RRect, Seg, as_items, at, chain,
                          clip_path, draw, f, num, outline_of, pad_list, pad_rrect, piece, q, silk_width,
                          symbol_property, uid)

CRT_FILLET = 0.1      # radius of the concave courtyard corners


def inductance_text(uh: float) -> str:
    """0.047 -> 0.047uH, 0.1 -> 0.10uH, 1.0 -> 1uH, 1.5 -> 1.5uH."""
    return (f"{uh:.2f}" if uh < 1 and abs(round(uh, 2) - uh) < 1e-9 else num(uh)) + "uH"


def amps(text: str) -> str:
    """Datasheet current with at least one decimal: 5 -> 5.0, 13.43 -> 13.43."""
    if not text:
        return ""
    return text if "." in text else text + ".0"


def base_symbol(maker: str, shield: bool = False, polarized: bool = False) -> str:
    """The L_Small drawing turned horizontal, fields above/below like:

            L6
        IHLP2020...
         ‿‿‿‿
       0.10uH 5A

    shield: with an e-field shield under the coil on pins 3 and 4 (stacked,
    one connection), and all fields above.
    polarized: with a dot at pin 1, for parts that mark one end."""
    name = base_name(maker, shield, polarized)
    ref, val, spec = field_rows(shield)
    font = "(effects (font (size 1.27 1.27)))"

    def pin(num_: str, label: str, x, y, angle: int, length, hidden: bool = False) -> str:
        return (f"\t\t\t(pin passive line (at {f(x)} {f(y)} {angle}) (length {f(length)}){' hide' if hidden else ''}\n"
                f"\t\t\t\t(name {q(label)} {font})\n"
                f"\t\t\t\t(number {q(num_)} {font}))\n")
    art = "".join(
        f"\t\t\t(arc (start {f(x)} 0) (mid {f(x + 0.508)} 0.5058) (end {f(x + 1.016)} 0)\n"
        f"\t\t\t\t(stroke (width 0) (type default)) (fill (type none)))\n"
        for x in (-2.032, -1.016, 0, 1.016)
    )
    if polarized:
        art += ("\t\t\t(circle (center -2.159 0.762) (radius 0.254)\n"
                "\t\t\t\t(stroke (width 0) (type default)) (fill (type outline)))\n")
    pins = pin("1", "~", -2.54, 0, 0, 0.508) + pin("2", "~", 2.54, 0, 180, 0.508)
    if shield:
        art += ("\t\t\t(polyline (pts (xy -2.032 -0.762) (xy 2.032 -0.762))\n"
                "\t\t\t\t(stroke (width 0) (type dash)) (fill (type none)))\n")
        pins += pin("3", "Shield", 0, -2.54, 90, 1.778) + pin("4", "Shield", 0, -2.54, 90, 1.778, hidden=True)
    return (
        f"\t(symbol {q(name)}\n"
        "\t\t(pin_numbers hide)\n"
        "\t\t(pin_names (offset 0.254) hide)\n"
        "\t\t(exclude_from_sim no) (in_bom yes) (on_board yes)\n"
        + symbol_property("Reference", "L", 0, ref, hidden=False)
        + symbol_property("Value", name, 0, val, hidden=False)
        + symbol_property("Footprint", "", 0, 0)
        + symbol_property("Datasheet", "~", 0, 0)
        + symbol_property("Description", f"{maker} power inductor, generic" + (", with e-field shield" if shield else "")
                          + (", polarized, dot = pin 1" if polarized else ""),
                          0, 0)
        + symbol_property("Spec", "", 0, spec, hidden=False)
        + symbol_property("ki_keywords", f"inductor choke {maker}", 0, 0)
        + symbol_property("ki_fp_filters", f"L_{maker}_*", 0, 0)
        + f"\t\t(symbol {q(name + '_0_1')}\n{art}\t\t)\n"
        f"\t\t(symbol {q(name + '_1_1')}\n{pins}\t\t)\n"
        "\t)\n"
    )


def base_name(maker: str, shield: bool = False, polarized: bool = False) -> str:
    return f"L_{maker}" + ("_Shield" if shield else "") + ("_Polarized" if polarized else "")


def field_rows(shield: bool = False) -> tuple[float, float, float]:
    """Y positions of Reference, Value and Spec."""
    return (5.715, 3.81, 1.905) if shield else (3.81, 1.905, -1.905)


def corner_arc(c: Pt, r: float, a0: float, a1: float) -> Seg:
    """Arc around centre c from angle a0 to a1 (degrees, KiCad Y-down)."""
    pt = lambda a: (c[0] + r * math.cos(math.radians(a)), c[1] + r * math.sin(math.radians(a)))
    return ("arc", pt(a0), pt((a0 + a1) / 2), pt(a1))


def mirror_x(p: Pt) -> Pt:
    return (-p[0], p[1])


def side_path(right: list, flip: bool) -> list:
    """Points/arcs for the right side; mirrored (and reversed) for the left."""
    if not flip:
        return right
    out = []
    for it in reversed(right):
        if it[0] == "arc":
            out.append(("arc", mirror_x(it[3]), mirror_x(it[2]), mirror_x(it[1])))
        else:
            out.append(mirror_x(it))
    return out


def poly(segs: list[Seg], layer: str, width: float) -> str:
    """Filled polygon; arcs are kept as true arcs."""
    pts = []
    for i, sg in enumerate(segs):
        if sg[0] == "arc":
            (x0, y0), (xm, ym), (x1, y1) = sg[1:]
            pts.append(f"(arc (start {f(x0)} {f(y0)}) (mid {f(xm)} {f(ym)}) (end {f(x1)} {f(y1)}))")
        elif i == 0 or segs[i - 1][0] != "arc":
            pts.append(f"(xy {f(sg[1][0])} {f(sg[1][1])})")
    return (f"\t(fp_poly (pts {' '.join(pts)})\n"
            f"\t\t(stroke (width {f(width)}) (type solid)) (fill yes) (layer {q(layer)}) (uuid {q(uid())}))\n")


# Silkscreen width scales with the IHLP size code (body size in 1/100 inch):
# 0.15 mm on the smallest (0806) up to 1.0 mm on the largest (8787).


def reverse(pr):
    return ("L", pr[2], pr[1]) if pr[0] == "L" else ("A", pr[1], pr[2], pr[4], pr[3])


def project(prims: list, p: Pt) -> tuple[int, float]:
    """Index and parameter of the point on a path closest to p."""
    best = (math.inf, 0, 0.0)
    for i, pr in enumerate(prims):
        if pr[0] == "L":
            (x0, y0), (x1, y1) = pr[1], pr[2]
            dx, dy = x1 - x0, y1 - y0
            t = min(1, max(0, ((p[0] - x0) * dx + (p[1] - y0) * dy) / (dx * dx + dy * dy)))
        else:
            (cx, cy), r, a0, a1 = pr[1:]
            a = math.degrees(math.atan2(p[1] - cy, p[0] - cx))
            lo, hi = min(a0, a1), max(a0, a1)
            while a < lo - 1e-9:
                a += 360
            while a > hi + 1e-9 and a - 360 >= lo - 1e-9:
                a -= 360
            t = min(1, max(0, (a - a0) / (a1 - a0)))
        dist = math.dist(at(pr, t), p)
        if dist < best[0]:
            best = (dist, i, t)
    return best[1], best[2]


def first_hit(prims: list, inside) -> tuple[int, float] | None:
    """Walk a path and return where it first enters the region inside(p) <= 0."""
    for i, pr in enumerate(prims):
        n = 400
        prev = 0.0
        for k in range(1, n + 1):
            t = k / n
            if inside(at(pr, t)) <= 0:
                lo, hi = prev, t
                for _ in range(60):
                    mid = (lo + hi) / 2
                    lo, hi = (lo, mid) if inside(at(pr, mid)) <= 0 else (mid, hi)
                return i, hi
            prev = t
    return None


def until_axis(prims: list, start: tuple[int, float]) -> list:
    """Primitives from `start` up to where the path crosses y = 0."""
    i, t = start
    out = []
    while True:
        pr = prims[i % len(prims)]
        p0, p1 = at(pr, t), at(pr, 1)
        if p0[1] < -1e-9 <= p1[1] + 2e-9 or (abs(p1[1]) < 1e-9 and p0[1] < 0):
            lo, hi = t, 1.0                          # bisect the y = 0 crossing
            for _ in range(60):
                mid = (lo + hi) / 2
                lo, hi = (mid, hi) if at(pr, mid)[1] < 0 else (lo, mid)
            out.append(piece(pr, t, hi))
            return out
        out.append(piece(pr, t, 1.0))
        i, t = i + 1, 0.0


def mirror_y_items(items: list) -> list:
    out = []
    for it in reversed(items):
        if it[0] == "arc":
            out.append(("arc", (it[3][0], -it[3][1]), (it[2][0], -it[2][1]), (it[1][0], -it[1][1])))
        else:
            out.append((it[0], -it[1]))
    return out


def notch_part(base: RRect, other: RRect) -> list:
    """The part of quarter(base, other, union=False) that follows `other`
    (from where it leaves the base outline down to y = 0)."""
    a = base.prims()
    hit = first_hit(a, other.sdf)
    if hit is None:
        return []
    b = [reverse(pr) for pr in reversed(other.prims())]
    return as_items(until_axis(b, project(b, at(a[hit[0]], hit[1]))))


def quarter(base: RRect, other: RRect, union: bool, fillet: float = 0.0) -> list:
    """Top-right quarter of the outline of base minus other (union=False) or
    base plus other (union=True), from the top edge to y = 0. `other` sits on
    the right (a pad). With fillet > 0 the concave join is rounded."""
    a = base.prims()
    hit = first_hit(a, other.grow(fillet).sdf if fillet else other.sdf)
    if hit is None:                                   # pad never reaches the body
        return as_items(until_axis(a, (0, 0.0)))
    b = other.prims()
    if not union:                                     # follow the pad anticlockwise
        b = [reverse(pr) for pr in reversed(b)]
    if fillet:
        # fillet centre: where the base grown by r meets the pad grown by r
        ga = base.grow(fillet).prims()
        fh = first_hit(ga, other.grow(fillet).sdf)
        if fh is None:                                # pad barely touches: no room to round
            return quarter(base, other, union)
        i, t = fh
        c = at(ga[i], t)
        ia, ta = project(a, c)
        ib, tb = project(b, c)
        t1, t2 = at(a[ia], ta), at(b[ib], tb)
        m = ((t1[0] + t2[0]) / 2 - c[0], (t1[1] + t2[1]) / 2 - c[1])
        k = fillet / math.hypot(*m)
        mid = (c[0] + m[0] * k, c[1] + m[1] * k)
        head = as_items([*a[:ia], piece(a[ia], 0, ta)])
        if math.dist(t1, t2) < 0.02:                  # corners just touch: keep it sharp
            return quarter(base, other, union)
        return head + [("arc", t1, mid, t2)] + as_items(until_axis(b, (ib, tb)))
    i, t = hit
    p = at(a[i], t)
    head = as_items([*a[:i], piece(a[i], 0, t)])
    return head + as_items(until_axis(b, project(b, p)))


def full_outline(q: list) -> list:
    """Closed path from a top-right quarter (mirrored in y, then in x)."""
    right = q + mirror_y_items(q)
    right = [it for it in right if not (it[0] != "arc" and abs(it[0]) < 1e-9)]  # drop centre points
    return chain(*right, *side_path(right, flip=True))


def wrap_graphics(pkg: Package) -> tuple[str, float]:
    """Silkscreen on the body outline, cut back around the inner side of the
    pads, with a filled pin-1 bracket; Fab = body + terminals; courtyard =
    body and pads grown by CRT_MARGIN, corners concentric, concave joins
    rounded. Body outline comes from the 3D model."""
    ox, oy = pkg.outline if isinstance(pkg.outline, tuple) else (pkg.outline, pkg.outline)
    body = RRect(0, 0, ox / 2, oy / 2, pkg.outline_radius)
    rp = pkg.pad_radius or pad_radius_default(pkg)
    pad = RRect(pkg.pad_x, 0, pkg.pad_l / 2, pkg.pad_w / 2, rp)
    sw = silk_width(pkg)

    # ---- silkscreen: centreline on the body outline, kept SILK_CLEAR from copper
    q = quarter(body, pad.grow(SILK_CLEAR + sw / 2), union=False)
    xn = q[-1][0] if q[-1][0] != "arc" else q[-1][3][0]       # notch x at y = 0
    notched = xn < body.hx - 1e-6
    if notched and xn < 1.5 * sw:
        # Pads too close together for silk between them: plain outline
        # broken at the pads, plus a pin-1 dot.
        return dot_graphics(pkg)
    if not notched:
        # Pads entirely under the body (bottom terminations, e.g. Coilcraft
        # XAL): plain body outline, broken only where it would crowd a pad,
        # and the pin-1 side doubled.
        keep_off = pad.grow(SILK_CLEAR + sw / 2)
        mirror = RRect(-keep_off.cx, 0, keep_off.hx, keep_off.hy, keep_off.r)
        silk = draw(clip_path(body.prims(), lambda pt: min(keep_off.sdf(pt), mirror.sdf(pt))),
                    "F.SilkS", sw)
        # pin 1: a second line just inside the outline on the pad-1 side,
        # clipped where it would crowd copper
        yb = body.hy - body.r
        band = [("L", (-body.hx + sw, -yb), (-body.hx + sw, yb))]
        silk += draw(clip_path(band, lambda pt: min(keep_off.sdf(pt), mirror.sdf(pt))), "F.SilkS", sw)
    else:
        silk = draw(full_outline(q), "F.SilkS", sw)

    # pin-1 bracket: the pad-1 half filled in, closed by a bar one line wide
    # along the inner edge of pad 1, inside corners rounded like the body's.
    ear = body.hy - (pad.hy + SILK_CLEAR + sw / 2)       # silk between notch and body edge
    if notched and ear > 3 * sw:
        # Large body around a short pad (e.g. MLC): filling the ears would
        # cover half the part. Mark pin 1 with a double-width "C" hugging the
        # inner side of pad 1 instead.
        inner = notch_part(body, pad.grow(SILK_CLEAR + sw / 2))
        outer = notch_part(body, pad.grow(SILK_CLEAR + 1.5 * sw))
        def rev(items):
            return [("arc", it[3], it[2], it[1]) if it[0] == "arc" else it for it in reversed(items)]
        # inner edge top -> bottom, then outer edge bottom -> top
        c_right = inner + mirror_y_items(inner) + rev(mirror_y_items(outer)) + rev(outer)
        silk += poly(chain(*side_path(c_right, flip=True)), "F.SilkS", sw)
    elif notched:
        left = side_path(q + mirror_y_items(q), flip=True)
        left = [it for it in left if not (it[0] != "arc" and abs(it[0]) < 1e-9)]
        xbar = -xn + sw
        rf = min(body.r, body.hy / 2) if xbar < 0 else 0.0
        if rf > 1e-6:
            items = [corner_arc((xbar + rf, body.hy - rf), rf, 180, 90), *left,
                     corner_arc((xbar + rf, -(body.hy - rf)), rf, -90, -180)]
        else:
            items = [(xbar, body.hy), *left, (xbar, -body.hy)]
        silk += poly(chain(*items), "F.SilkS", sw)

    # ---- fab: body plus the terminal tabs sticking out at each end
    if pkg.terminal_w and pkg.body_l / 2 > body.hx + 1e-6:
        x0, x1 = body.hx - 0.1, pkg.body_l / 2        # tab overlaps the body a little
        tab = RRect((x0 + x1) / 2, 0, (x1 - x0) / 2, pkg.terminal_w / 2, 0)
        fab = draw(full_outline(quarter(body, tab, union=True)), "F.Fab", FAB_W)
    else:
        fab = draw(full_outline(as_items(until_axis(body.prims(), (0, 0.0)))), "F.Fab", FAB_W)

    # ---- courtyard
    m = CRT_MARGIN
    # Terminal tabs poking out of the body ends and not covered by the pads
    # would miss the courtyard: widen the body part to cover them.
    base = body
    tabs_out = pkg.terminal_w and pkg.body_l / 2 > body.hx + 1e-6
    tabs_under_pads = (pkg.terminal_w / 2 <= pad.hy + 1e-6
                       and pkg.body_l / 2 <= pad.cx + pad.hx + 1e-6)
    if tabs_out and not tabs_under_pads:
        base = RRect(0, 0, max(base.hx, pkg.body_l / 2), body.hy, body.r)
    cq = quarter(base.grow(m), pad.grow(m), union=True, fillet=CRT_FILLET)
    crt = draw(full_outline(cq), "F.CrtYd", CRT_W)
    return fab + silk + crt, max(body.hy, pad.hy) + m


def dot_graphics(pkg: Package) -> tuple[str, float]:
    """The smallest parts: silk on the body outline, broken around the pads,
    and a pin-1 dot left of pad 1; Fab = body; courtyard = box round body and
    pads (not round the dot)."""
    ox, oy, r = outline_of(pkg)
    body = RRect(0, 0, ox / 2, oy / 2, r)
    pads = [pad_rrect(p, pkg) for p in pad_list(pkg)]
    sw = silk_width(pkg)
    grown = [pd.grow(SILK_CLEAR + sw / 2) for pd in pads]
    silk = draw(clip_path(body.prims(), lambda pt: min(k.sdf(pt) for k in grown)), "F.SilkS", sw)
    dx = max(body.hx, abs(pads[0].cx) + pads[0].hx) + SILK_CLEAR + 1.5 * sw
    silk += (f"\t(fp_circle (center {f(-dx)} 0) (end {f(-dx + sw / 2)} 0)\n"
             f"\t\t(stroke (width {f(sw)}) (type solid)) (fill yes) (layer \"F.SilkS\") (uuid {q(uid())}))\n")
    fab = draw(chain(*as_items(body.prims())), "F.Fab", FAB_W)
    m = CRT_MARGIN
    box = RRect(0, 0, max([body.hx] + [abs(pd.cx) + pd.hx for pd in pads]) + m,
                max([body.hy] + [pd.hy for pd in pads]) + m, min(r + m, 1.0))
    return fab + silk + draw(chain(*as_items(box.prims())), "F.CrtYd", CRT_W), box.hy


def pad_radius_default(pkg: Package) -> float:
    """Same proportion as the 2020's 0.25 mm on a 1.983 mm pad."""
    return round(0.126 * min(pkg.pad_l, pkg.pad_w), 2)
