#!/usr/bin/env python3
"""Generate the Nexperia ESD protection diode symbols and footprints from data/.

    python parts/esd/nexperia/generate.py

data/packages.json is in footprint coordinates (mm, x right, y down, origin at the package centre).
Two-pad packages have pad 1 on the left; on a unidirectional part that is the cathode, and on an asymmetric
one the side with the higher voltage. Packages with more pads have pad 1 top or bottom left and one footprint
each, whatever the direction of the parts in them.
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(REPO))
from common import kicad as g  # noqa: E402

LIB = "Nexperia_ESD"
MODELS = f"${{GIGALIB_DIR}}/{HERE.relative_to(REPO).as_posix()}/3dmodels/{LIB}.3dshapes"
SW = 0.12            # silk width


def footprint_name(package: str, p: dict, bi: bool) -> str:
    return f"D_{p['name']}{'_Bidirectional' if bi else ''}_Nexperia_{package}"


def multi(p: dict) -> bool:
    return len(p["pads"]) > 2


def variants(packages: dict, parts: list) -> list[tuple[str, bool]]:
    """(package, bidirectional) pairs that have parts."""
    used = {(r["package"], r["direction"] == "bi" and not multi(packages[r["package"]])) for r in parts}
    return [(k, bi) for k in packages for bi in (False, True) if (k, bi) in used]


def corners(q: dict) -> list:
    if "poly" in q:
        return [tuple(v) for v in q["poly"]]
    x0, y0, x1, y1 = q["rect"]
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def bounds(pts: list) -> tuple:
    xs, ys = [v[0] for v in pts], [v[1] for v in pts]
    return min(xs), min(ys), max(xs), max(ys)


def pad(q: dict, mask: float) -> str:
    margin = f" (solder_mask_margin {g.f(mask)})" if mask else ""
    x0, y0, x1, y1 = bounds(corners(q))
    if "rect" in q:
        return (f"\t(pad {g.q(q['pin'])} smd rect (at {g.f((x0 + x1) / 2)} {g.f((y0 + y1) / 2)}) "
                f"(size {g.f(x1 - x0)} {g.f(y1 - y0)})\n\t\t(layers \"F.Cu\" \"F.Mask\"){margin} (uuid {g.q(g.uid())}))\n")
    ax, ay = q.get("anchor", (0.0, round((y0 + y1) / 2, 3)))        # anchor: inside the copper
    xy = " ".join(f"(xy {g.f(x - ax)} {g.f(y - ay)})" for x, y in q["poly"])
    return (f"\t(pad {g.q(q['pin'])} smd custom (at {g.f(ax)} {g.f(ay)}) (size 0.2 0.2)\n"
            f"\t\t(layers \"F.Cu\" \"F.Mask\"){margin}\n"
            f"\t\t(options (clearance outline) (anchor rect))\n"
            f"\t\t(primitives (gr_poly (pts {xy}) (width 0) (fill yes))) (uuid {g.q(g.uid())}))\n")


def paste(r: list, circle: bool = False) -> str:
    x0, y0, x1, y1 = r
    w, h = x1 - x0, y1 - y0
    return (f"\t(pad \"\" smd roundrect (at {g.f((x0 + x1) / 2)} {g.f((y0 + y1) / 2)}) (size {g.f(w)} {g.f(h)})\n"
            f"\t\t(layers \"F.Paste\") (roundrect_rratio {0.5 if circle else min(0.05 / min(w, h), 0.25):.4g}) (uuid {g.q(g.uid())}))\n")


# corner line width by body area, shared by the Nexperia TVS and ESD footprints:
# SOD962 (0.6 x 0.3 mm) gets the thinnest, SOD1003-1 (SMC) the widest
SILK_AREA = (0.18, 40.405)
SILK_WIDTH = (0.15, 0.3)


def silk_width(body: list) -> float:
    (a0, a1), (w0, w1) = SILK_AREA, SILK_WIDTH
    a = min(max(body[0] * body[1], a0), a1)
    return round(w0 + (a - a0) / (a1 - a0) * (w1 - w0), 2)


def footprint(package: str, p: dict, bi: bool) -> str:
    name = footprint_name(package, p, bi)
    g.uid_scope(name)
    metal = [bounds(corners(q)) for q in p["pads"]]
    bw, bh = p["body"]
    bx0, by0, bx1, by1 = -bw / 2, -bh / 2, bw / 2, bh / 2
    rects = [(bx0, by0, bx1, by1)] + metal
    left = min(r[0] for r in rects)
    top, bottom = min(r[1] for r in rects), max(r[3] for r in rects)

    sw = silk_width(p["body"])
    bar_w = max(0.2, sw)                                  # cathode bar: never thinner than the corners

    def keep(q):
        return min(max(r[0] - q[0], q[0] - r[2], r[1] - q[1], q[1] - r[3]) - g.SILK_CLEAR - sw / 2 for r in metal)

    # silk: four corners at the body, or around the pads where those are in the way
    d = sw / 2 + 0.05
    x1, y1 = bx1 + d, by1 + d
    polar = not bi and not multi(p)
    # outermost copper either side of the centre; on leaded parts the corner leads set it, so a longer
    # middle land (SOT665, SOT666) sticks out past the corners instead of pushing them off the part
    mx = max(max(-r[0], r[2]) for r in metal if not p.get("leaded") or abs(r[1] + r[3]) > 0.01)
    my = max(max(-r[1], r[3]) for r in metal)
    bar_x = mx + g.SILK_CLEAR + bar_w / 2                 # cathode bar, right against pad 1
    if p.get("leaded") or min(keep((i * x1, j * y1)) for i in (-1, 1) for j in (-1, 1)) < 0:
        clear = g.SILK_CLEAR + sw / 2 + 0.01                 # a hair more, or rounding clips the arms away
        x1, y1 = max(x1, mx + clear), max(y1, my + clear)
        if polar:
            x1 = max(x1, bar_x)                           # the bar stands between the two corners on that side
    half = max(0.075, (metal[0][3] - metal[0][1]) / 2 - bar_w / 2)
    gap = bar_w / 2 + sw / 2 + 0.05                       # centre to centre, bar to corner arm
    shared = polar and abs(x1 - bar_x) < gap              # corner arms in line with the bar
    if shared:
        y1 = max(y1, half + gap + 0.05)
    x0, y0 = -x1, -y1
    ax, ay = (min(1.6, max(0.15, 0.22 * v)) for v in (x1 - x0, y1 - y0))
    arms = [("L", (x, y), (x + s * ax, y)) for x, s in ((x0, 1), (x1, -1)) for y in (y0, y1)]
    for y, s in ((y0, 1), (y1, -1)):
        for x in (x0, x1):
            n = min(ay, y1 - half - gap) if shared and x == x0 else ay
            arms.append(("L", (x, y), (x, y + s * n)))
    for side in (-1, 1):                                  # a lone lead (SOT23): its two corners close in on it
        lone = [r for r in metal if (r[0] + r[2]) * side > 0]
        if p.get("leaded") and len(lone) == 1:
            x, clear = side * x1, g.SILK_CLEAR + sw / 2 + 0.01
            ya, yb = lone[0][1] - clear, lone[0][3] + clear
            n = min(ay, 0.3 * (yb - ya))                  # leaves a gap between the two
            arms = [a for a in arms if a[1][0] != x]
            for y, s in ((ya, 1), (yb, -1)):
                arms += [("L", (x, y), (x - side * ax, y)), ("L", (x, y), (x, y + s * n))]
    silk = "".join(g.draw(g.clip_path([a], keep, min_len=0.04), "F.SilkS", sw) for a in arms)
    ring = [(bx0, by0), (bx1, by0), (bx1, by1), (bx0, by1)]
    fab = "".join(g.line(*a, *b, "F.Fab", g.FAB_W) for a, b in zip(ring, ring[1:] + ring[:1]))

    lands = (0, min(r[1] for r in metal), max(r[2] for r in metal), max(r[3] for r in metal))
    hull = [(bx0, by0, bx1, by1), (min(r[0] for r in metal),) + lands[1:]]    # between pads belongs to the part
    crt = g.draw(g.grown_outline(g.union_outline(hull), g.CRT_MARGIN, g.CRT_FILLET), "F.CrtYd", g.CRT_W)
    if multi(p):                                           # pin 1 is a corner pad, or the end one
        one = metal[0]
        tip = min(x0 - sw / 2 - 0.06, -mx - g.SILK_CLEAR - 0.06)   # outside the corner and the pads
        silk += g.pin1_triangle(tip, (one[1] + one[3]) / 2, 0.4)
    elif polar:                                            # cathode: bar beside pad 1, and on the body
        silk += g.line(-bar_x, -half, -bar_x, half, "F.SilkS", bar_w)
        bar = bx0 + 0.2 * bw
        fab += g.line(bar, by0, bar, by1, "F.Fab", g.FAB_W)

    size = max(0.2, min(0.8, round(0.2 * bw, 2)))
    ref = g.fp_text("user", "${REFERENCE}", 0, "F.Fab").replace(
        "(size 0.8 0.8) (thickness 0.12)", f"(size {size:g} {size:g}) (thickness {size * 0.15:g})")
    kind = "bidirectional " if bi else ""
    descr = f"Nexperia {package}, {p['name']}, {kind}ESD protection diode, Nexperia's recommended reflow footprint"
    return (f"(footprint {g.q(name)}\n\t(version {g.FP_VERSION})\n\t(generator {g.q(g.GENERATOR)})\n"
            f"\t(generator_version \"1.0\")\n\t(layer \"F.Cu\")\n\t(descr {g.q(descr)})\n"
            f"\t(tags {g.q('Nexperia ESD protection diode ' + p['name'])})\n\t(attr smd)\n"
            + g.fp_text("Reference", "REF**", min(top - 1.1, y0 - sw / 2 - 0.75), "F.SilkS") + g.fp_text("Value", name, bottom + 1.1, "F.Fab")
            + ref + fab + silk + crt
            + "".join(pad(q, p["mask"]) for q in p["pads"]) + "".join(paste(r, p.get("round", False)) for r in p["paste"])
            + f"\t(model {g.q(f'{MODELS}/{name}.step')}\n"
              f"\t\t(offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))\n)\n")


# --------------------------------------------------------------- symbol --
def pin_map(pinout: str) -> dict[str, str]:
    return dict(t.split(":", 1) for t in pinout.split())


WORDS = {"uni": ("Uni", "unidirectional"), "bi": ("Bi", "bidirectional"), "asym": ("Asym", "asymmetric bidirectional"),
         "rail": ("Rail", "rail-to-rail"), "filter": ("Filter", "pi filter")}


def symbol_name(direction: str, pins: dict) -> str:
    groups: dict[str, list] = {}
    for n, does in pins.items():
        groups.setdefault(does, []).append(n)
    return f"D_ESD_{WORDS[direction][0]}_" + "_".join(
        k + ("-" if k.startswith("IO") else "") + "-".join(v) for k, v in groups.items())


def poly(*pts, width=0.254) -> str:
    return ("\t\t\t(polyline (pts " + " ".join(f"(xy {g.f(x)} {g.f(y)})" for x, y in pts)
            + f")\n\t\t\t\t(stroke (width {width}) (type default)) (fill (type none)))\n")


def pin(number: str, does: str, x: float, y: float, turn: int, length: float, hide: bool = False,
        kind: str = "passive") -> str:
    return (f"\t\t\t(pin {kind} line (at {g.f(x)} {g.f(y)} {turn}) (length {g.f(length)}){' hide' if hide else ''}\n"
            f"\t\t\t\t(name {g.q(does)} (effects (font (size 1.27 1.27))))\n"
            f"\t\t\t\t(number {g.q(number)} (effects (font (size 1.27 1.27))))\n\t\t\t)\n")


def dot(x: float, y: float) -> str:
    return (f"\t\t\t(circle (center {g.f(x)} {g.f(y)}) (radius 0.254)\n"
            "\t\t\t\t(stroke (width 0) (type default)) (fill (type outline)))\n")


def diode(x: float, y: float, h: float = 1.27, zener: bool = True) -> str:
    """Diode on a vertical wire, cathode at y + h/2 (h < 0: cathode down), zener-style unless told otherwise."""
    top, low = y + h / 2, y - h / 2
    w = 1.016
    bar = (poly((x - w - 0.381, top - h * 0.25), (x - w, top), (x + w, top), (x + w + 0.381, top + h * 0.25)) if zener
           else poly((x - w, top), (x + w, top)))
    return poly((x - w, low), (x + w, low), (x, top), (x - w, low)) + bar


def two_sided(x: float) -> str:
    """Back-to-back pair on a vertical wire."""
    return (poly((x - 1.016, 1.524), (x + 1.016, 1.524), (x, 0), (x - 1.016, 1.524))
            + poly((x - 1.016, -1.524), (x + 1.016, -1.524), (x, 0), (x - 1.016, -1.524))
            + poly((x - 1.397, -0.381), (x - 1.016, 0), (x + 1.016, 0), (x + 1.397, 0.381)))


def array_art(pins: dict) -> tuple:
    """Lines side by side on top, the common pin(s) underneath: graphics, pins, right edge."""
    spare = [n for n, f in pins.items() if f == "NC"]
    funcs = [f for f in pins.values() if f != "NC"]
    line_f = "IO" if "IO" in funcs else ("K" if funcs.count("K") > funcs.count("A") else "A")
    lines = [n for n, f in pins.items() if f == line_f]
    commons = [n for n, f in pins.items() if f not in (line_f, "NC")]
    xs = [(i - (len(lines) - 1) / 2) * 5.08 for i in range(len(lines))]
    art, pin_text = "", ""
    for n, x in zip(lines, xs):
        pin_text += pin(n, pins[n], x, 5.08, 270, 2.54)
        art += poly((x, 2.54), (x, -2.54), width=0)
        art += two_sided(x) if line_f == "IO" else diode(x, 0, 2.032 if line_f == "K" else -2.032)
    art += poly((xs[0], -2.54), (xs[-1], -2.54), width=0)
    cx = 0.0
    art += "".join(dot(x, -2.54) for x in xs[1:-1]) + (dot(cx, -2.54) if xs[0] < cx < xs[-1] else "")
    for i, n in enumerate(commons):
        pin_text += pin(n, pins[n], cx, -7.62, 90, 5.08, hide=i > 0)
    for n in spare:
        pin_text += pin(n, "NC", cx, -2.54, 90, 1.27, hide=True, kind="no_connect")
    return art, pin_text, xs[-1] + 1.524


def series_art(pins: dict) -> tuple:
    """One line between two diodes, to GND below and VCC above."""
    at = {"VCC": (0, 7.62, 270, 2.54), "GND": (0, -7.62, 90, 2.54), "IO": (-5.08, 0, 0, 5.08)}
    art = poly((0, 5.08), (0, -5.08), width=0) + diode(0, 2.54, 2.032, zener=False) + diode(0, -2.54, 2.032, zener=False) + dot(0, 0)
    return art, "".join(pin(n, f, *at[f]) for n, f in pins.items()), 1.524


def box_art(pins: dict, direction: str) -> tuple:
    """A supply-rail part: a box holding the circuit of the datasheet's graphic symbol.

    Each line has a diode to GND and one to VCC, with a zener across the supply. Four circuits: two lines on one
    pin each (SOT143B), two lines passing through from pin to pin, four lines, and two lines with a series
    resistor between their pins (the filter).
    """
    at_pin = {f: n for n, f in pins.items() if f in ("VCC", "GND")}
    lines = {}
    for n, f in pins.items():
        if f.startswith("IO"):
            lines.setdefault(f, []).append(n)
    rail = 7.62
    art, pin_text, columns, nodes, labels = "", "", [], [], []

    def wire(*pts):
        return poly(*pts, width=0)

    def label(value: str, x: float, y: float) -> str:          # names as text, so that no wire runs through them
        return f"\t\t\t(text {g.q(value)} (at {g.f(x)} {g.f(y)} 0)\n\t\t\t\t(effects (font (size 1.27 1.27))))\n"

    def io(number: str, side: int, y: float) -> str:
        labels.append(label(pins[number], side * (half_w - 2.032), y + 1.016))
        return pin(number, pins[number], side * (half_w + 2.54), y, 0 if side < 0 else 180, 2.54)

    if direction == "filter":                                 # a line on each side, pin - R - pin
        half_w = 15.24
        for side, (name, (one, two)) in zip((-1, 1), lines.items()):
            outer, inner = side * 8.89, side * 3.81
            columns += [outer, inner]
            pin_text += io(one, side, 2.54) + io(two, side, -2.54)
            art += wire((side * half_w, 2.54), (outer, 2.54)) + wire((side * half_w, -2.54), (inner, -2.54))
            a, b = sorted((outer, inner))
            r0, r1 = (-7.62, -5.08) if side < 0 else (5.08, 7.62)
            art += wire((a, 0), (r0, 0)) + wire((r1, 0), (b, 0))
            art += (f"\t\t\t(rectangle (start {g.f(r0)} 0.635) (end {g.f(r1)} -0.635)\n"
                    "\t\t\t\t(stroke (width 0.254) (type default)) (fill (type none)))\n"
                    f'\t\t\t(text "R" (at {g.f((r0 + r1) / 2)} 1.524 0)\n'
                    "\t\t\t\t(effects (font (size 1.27 1.27))))\n")
            nodes += [(outer, 2.54), (outer, 0), (inner, 0), (inner, -2.54)]
    elif len(lines) == 4:
        half_w = 13.97
        columns = [-7.62, -3.81, 3.81, 7.62]
        order = list(lines.values())
        for (number,), x, side, y in zip(order, columns, (-1, -1, 1, 1), (2.54, -2.54, -2.54, 2.54)):
            pin_text += io(number, side, y)
            art += wire((side * half_w, y), (x, y))
            nodes.append((x, y))
    else:
        half_w = 10.16
        columns = [-3.81, 3.81]
        through = all(len(v) == 2 for v in lines.values())
        for i, (x, numbers) in enumerate(zip(columns, lines.values())):
            side = -1 if i == 0 else 1
            y = (2.54 if i == 0 else -2.54) if through else 0
            if through:                                       # both pins of a line are one net
                pin_text += io(numbers[0], -1, y) + io(numbers[1], 1, y)
                art += wire((-half_w, y), (half_w, y))
            else:
                pin_text += io(numbers[0], side, y)
                art += wire((side * half_w, y), (x, y))
            nodes.append((x, y))

    half_h = 12.7
    for x in columns:
        art += wire((x, -rail), (x, rail)) + diode(x, 5.08, 2.032, zener=False) + diode(x, -5.08, 2.032, zener=False)
    art += wire((0, -rail), (0, rail)) + diode(0, 0, 2.032)
    for y in (rail, -rail):
        art += wire((columns[0] if columns[0] < 0 else 0, y), (max(columns), y))
        span = sorted(columns + [0])
        nodes += [(x, y) for x in span[1:-1]]
    for y, name in ((half_h, "VCC"), (-half_h, "GND")):
        art += wire((0, y), (0, rail if y > 0 else -rail))
        labels.append(label(name, 2.54, y * 0.8))
    art += "".join(dot(x, y) for x, y in nodes) + "".join(labels)
    art = (f"\t\t\t(rectangle (start {g.f(-half_w)} {g.f(half_h)}) (end {g.f(half_w)} {g.f(-half_h)})\n"
           "\t\t\t\t(stroke (width 0.254) (type default)) (fill (type background)))\n") + art
    pin_text += pin(at_pin["VCC"], "VCC", 0, half_h + 2.54, 270, 2.54)
    pin_text += pin(at_pin["GND"], "GND", 0, -half_h - 2.54, 90, 2.54)
    return art, pin_text, half_h


def multi_symbol(name: str, direction: str, pins: dict) -> str:
    """Symbol of a part in a leaded package."""
    funcs = sorted(f for f in pins.values() if f != "NC")
    box = any(f.startswith("IO") and f != "IO" for f in funcs)
    if box:
        art, pin_text, right = box_art(pins, direction)
    elif funcs == ["GND", "IO", "VCC"]:
        art, pin_text, right = series_art(pins)
    else:
        art, pin_text, right = array_art(pins)
    what = f"{WORDS[direction][1].capitalize()} ESD protection array"
    if box:                                                  # texts beside the supply pins
        texts = (beside("Reference", "D", 1.27, right + 1.27) + beside("Value", name, 1.27, -right - 1.27))
    else:
        texts = (beside("Reference", "D", right + 1.27, 1.27) + beside("Value", name, right + 1.27, -1.27))
    return (f"\t(symbol {g.q(name)}\n" + "\t\t(pin_names (offset 1.016) hide)\n"
            + "\t\t(exclude_from_sim no) (in_bom yes) (on_board yes)\n" + texts
            + g.symbol_property("Footprint", "", 0, 0) + g.symbol_property("Datasheet", "~", 0, 0)
            + g.symbol_property("Description", what, 0, 0)
            + g.symbol_property("ki_keywords", "ESD protection diode array", 0, 0)
            + f"\t\t(symbol {g.q(name + '_0_1')}\n{art}\t\t)\n\t\t(symbol {g.q(name + '_1_1')}\n{pin_text}\t\t)\n\t)\n")


def beside(key: str, value: str, x: float, y: float) -> str:
    return (f"\t\t(property {g.q(key)} {g.q(value)}\n\t\t\t(at {g.f(x)} {g.f(y)} 0)\n"
            f"\t\t\t(effects (font (size 1.27 1.27)) (justify left))\n\t\t)\n")


def base_symbol(name: str, direction: str, pins: dict) -> str:
    """ESD protection diode, cathode on the left. Pads with the same function share one place, only the first shows."""
    bi, asym = direction == "bi", direction == "asym"

    def line(*pts, width=0.254):
        return ("\t\t\t(polyline (pts " + " ".join(f"(xy {g.f(x)} {g.f(y)})" for x, y in pts)
                + f")\n\t\t\t\t(stroke (width {width}) (type default)) (fill (type none)))\n")
    if asym:                                                # two zeners back to back, pin 1 on the left
        art = (line((-2.54, 1.27), (-2.54, -1.27), (0, 0), (-2.54, 1.27))
               + line((2.54, 1.27), (2.54, -1.27), (0, 0), (2.54, 1.27))
               + line((0.508, 1.27), (0, 1.27), (0, -1.27), (-0.508, -1.27)))
    elif bi:
        art = (line((-2.54, 1.27), (-2.54, -1.27), (0, 0), (-2.54, 1.27))
               + line((2.54, 1.27), (2.54, -1.27), (0, 0), (2.54, 1.27))
               + line((0.508, 1.27), (0, 1.27), (0, -1.27), (-0.508, -1.27)))
    else:
        art = (line((1.27, 1.27), (1.27, -1.27), (-1.27, 0), (1.27, 1.27))
               + line((-0.762, 1.27), (-1.27, 1.27), (-1.27, -1.27), (-1.778, -1.27))
               + line((1.27, 0), (-1.27, 0), width=0))
    left = "K1" if asym else "A1" if bi else "K"
    seen, pin_text = set(), ""
    for num, does in pins.items():
        if does == "NC":
            pin_text += pin(num, does, 0, -2.54, 90, 1.27, hide=True, kind="no_connect")
            continue
        x, turn = (-3.81, 0) if does == left else (3.81, 180)
        hide = " hide" if does in seen else ""
        seen.add(does)
        pin_text += (f"\t\t\t(pin passive line (at {g.f(x)} 0 {turn}) (length {g.f(1.27 if bi or asym else 2.54)}){hide}\n"
                     f"\t\t\t\t(name {g.q(does)} (effects (font (size 1.27 1.27))))\n"
                     f"\t\t\t\t(number {g.q(num)} (effects (font (size 1.27 1.27))))\n\t\t\t)\n")
    what = f"{WORDS[direction][1].capitalize()} ESD protection diode"
    numbers = "" if asym else "\t\t(pin_numbers hide)\n"       # which side is which matters on those
    return (f"\t(symbol {g.q(name)}\n{numbers}\t\t(pin_names (offset 1.016) hide)\n"
            f"\t\t(exclude_from_sim no) (in_bom yes) (on_board yes)\n"
            + shown("Reference", "D", 2.54) + shown("Value", name, -2.54)
            + g.symbol_property("Footprint", "", 0, 0) + g.symbol_property("Datasheet", "~", 0, 0)
            + g.symbol_property("Description", what, 0, 0)
            + g.symbol_property("ki_keywords", "ESD protection diode", 0, 0)
            + f"\t\t(symbol {g.q(name + '_0_1')}\n{art}\t\t)\n\t\t(symbol {g.q(name + '_1_1')}\n{pin_text}\t\t)\n\t)\n")


def shown(key: str, value: str, y: float) -> str:
    return (f"\t\t(property {g.q(key)} {g.q(value)}\n\t\t\t(at 0 {g.f(y)} 0)\n"
            f"\t\t\t(effects (font (size 1.27 1.27)))\n\t\t)\n")


def unit(value: str, suffix: str) -> str:
    number, _, note = value.partition(" ")                  # "0.25 max.", "24 A average"
    note = note.removeprefix(suffix).strip()
    return " ".join(t for t in (number, suffix, note) if t) if value else ""


def part_symbol(r: dict, base: str, drawn: str, p: dict) -> str:
    bi = r["direction"] == "bi"
    cd, ipp = unit(r["cd_pF"], "pF"), unit(r["ipp_A"], "A")
    short, kind = WORDS[r["direction"]]
    spec = " ".join(t for t in (f"{r['vrwm_V']}V" if r["vrwm_V"] else "", f"{r['cd_pF'].split()[0]}pF" if r["cd_pF"] else "",
                                short) if t)
    descr = ", ".join(t for t in (
        f"ESD protection diode, {kind}", f"{r['vrwm_V']} V standoff" if r["vrwm_V"] else "",
        (cd if "max" in cd else f"{cd} typ") if cd else "", f"{r['vesd_kV']} kV ESD" if r["vesd_kV"] else "",
        f"{p['name']} ({r['package']})") if t)
    fields = [("Manufacturer", "Nexperia"), ("MPN", r["mpn"]), ("Direction", kind), ("Vrwm", unit(r["vrwm_V"], "V")),
              ("Cd typ", cd), ("Ipp max", ipp),
              ("ESD", unit(r["vesd_kV"], "kV")), ("Pinout", r["pinout"]),
              ("Package", f"{p['name']} ({r['package']})"), ("Qualification", r["qualification"]),
              ("Status", r["status"])]
    prop = g.symbol_property
    return (f"\t(symbol {g.q(r['mpn'])}\n\t\t(extends {g.q(base)})\n"
            # reference and value where the base symbol has them, clear of its drawing
            + drawn[drawn.index('\t\t(property "Reference"'):drawn.index('\t\t(property "Footprint"')].replace(
                f'"Value" {g.q(base)}', f'"Value" {g.q(r["mpn"])}')
            + prop("Footprint", f"{LIB}:{footprint_name(r['package'], p, bi and not multi(p))}", 0, 0)
            + prop("Datasheet", r["datasheet"], 0, 0) + prop("Description", descr, 0, 0) + prop("Spec", spec, 0, 0)
            + "".join(prop(k, v, 0, 0) for k, v in fields if v)
            + prop("ki_keywords", f"ESD protection diode {kind} Nexperia {p['name']}", 0, 0)
            + "\t)\n")


def library(r: dict, p: dict) -> str:
    """Symbol library of a part: by package family."""
    family = "SOD" if r["package"] in ("SOD323", "SOD323F", "SOD523") else "DFN"
    return f"{LIB}_{'SOT' if p.get('leaded') else family}"


def read_parts() -> list:
    with open(HERE / "data" / "parts.csv", encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def symbols(packages: dict, parts: list) -> None:
    folder = HERE / "symbols"
    folder.mkdir(exist_ok=True)
    for old in folder.glob("*.kicad_sym"):
        old.unlink()
    for lib in sorted({library(r, packages[r["package"]]) for r in parts}):
        bases, derived = {}, []
        for r in parts:
            if library(r, packages[r["package"]]) != lib:
                continue
            pins = pin_map(r["pinout"])
            base = symbol_name(r["direction"], pins)
            one = r["package"] == "SOT1061-3"                # one diode, two pads on its cathode
            base += "_Single" if one else ""
            if base not in bases:
                single = one or len([f for f in pins.values() if f != "NC"]) == 2
                bases[base] = (base_symbol(base, r["direction"], pins) if single
                               else multi_symbol(base, r["direction"], pins))
            derived.append(part_symbol(r, base, bases[base], packages[r["package"]]))
        (folder / f"{lib}.kicad_sym").write_text(
            f"(kicad_symbol_lib\n\t(version {g.SYM_VERSION})\n\t(generator {g.q(g.GENERATOR)})\n"
            f'\t(generator_version "1.0")\n' + "".join(bases.values()) + "".join(derived) + ")\n", encoding="utf-8")
        print(f"{lib}: {len(derived)} ESD protection diodes, {len(bases)} base symbols")


def main() -> None:
    packages = json.loads((HERE / "data" / "packages.json").read_text(encoding="utf-8"))
    parts = read_parts()
    folder = HERE / "footprints" / f"{LIB}.pretty"
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob("*.kicad_mod"):
        old.unlink()
    todo = variants(packages, parts)
    for package, bi in todo:
        p = packages[package]
        (folder / f"{footprint_name(package, p, bi)}.kicad_mod").write_text(footprint(package, p, bi), encoding="utf-8")
    symbols(packages, parts)
    print(f"{len(todo)} footprints")


if __name__ == "__main__":
    main()
