#!/usr/bin/env python3
"""Generate the Nexperia MOSFET symbols and footprints from data/.

    python parts/mosfets/nexperia/generate.py

The drawings have pin 1 at the lower left and y pointing up. Footprints have pin 1 at the upper
left and y pointing down, so a point (x, y) of a drawing becomes (y, x) here.
"""
from __future__ import annotations

import csv
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(REPO))
from common import kicad as g  # noqa: E402

LIB = "Nexperia_MOSFETs"
MODELS = f"${{GIGALIB_DIR}}/{HERE.relative_to(REPO).as_posix()}/3dmodels/{LIB}.3dshapes"
SW = 0.12            # silk width
BESIDE = 0.08        # silk to the body, so that no line runs under the part
ALIAS = {"SOT1220-4": "SOT1220-2"}     # the same body and reflow footprint under two package numbers
Pt = tuple[float, float]
KIND = {"N": "Dual N-channel MOSFET", "P": "Dual P-channel MOSFET", "N/P": "N- and P-channel MOSFET pair"}


def points(shape: dict) -> list[Pt]:
    """A drawing's rect or poly as points in footprint coordinates."""
    if "rect" in shape:
        x0, y0, x1, y1 = shape["rect"]
        pts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    else:
        pts = shape["poly"]
    pts = [(round(y, 4), round(x, 4)) for x, y in pts]
    return pts[::-1] if area(pts) < 0 else pts


def area(pts: list[Pt]) -> float:
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1])) / 2


def bounds(pts: list[Pt]) -> tuple[float, float, float, float]:
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return min(xs), min(ys), max(xs), max(ys)


def is_rect(pts: list[Pt]) -> bool:
    x0, y0, x1, y1 = bounds(pts)
    return len(pts) == 4 and all(x in (x0, x1) and y in (y0, y1) for x, y in pts)


def slabs(pts: list[Pt]) -> list[tuple]:
    """Rectangles covering a polygon, one per step along x."""
    if is_rect(pts):
        return [bounds(pts)]
    xs, out = sorted({x for x, _ in pts}), []
    for a, b in zip(xs, xs[1:]):
        if b - a < 0.02:
            continue
        ys = []
        for t in (0.01, 0.5, 0.99):
            x = a + (b - a) * t
            for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
                if min(x0, x1) <= x < max(x0, x1):
                    ys.append(y0 + (y1 - y0) * (x - x0) / (x1 - x0))
        out.append((a, round(min(ys), 3), b, round(max(ys), 3)))
    return out


def inside(p: Pt, pts: list[Pt]) -> bool:
    hit = False
    for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
        if (y0 > p[1]) != (y1 > p[1]) and p[0] < (x1 - x0) * (p[1] - y0) / (y1 - y0) + x0:
            hit = not hit
    return hit


def footprint_name(package: str, p: dict) -> str:
    return f"{p['name']}_Nexperia_{package}"


def pad(number: str, pts: list, mask: float) -> str:
    margin = f" (solder_mask_margin {g.f(mask)})"
    x0, y0, x1, y1 = bounds(pts)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    if is_rect(pts):
        return (f"\t(pad {g.q(number)} smd rect (at {g.f(cx)} {g.f(cy)}) (size {g.f(x1 - x0)} {g.f(y1 - y0)})\n"
                f"\t\t(layers \"F.Cu\" \"F.Mask\"){margin} (uuid {g.q(g.uid())}))\n")
    # custom shape: its anchor has to lie inside; take the most central spot that does
    spots = [(cx + i * (x1 - x0) / 20, cy + j * (y1 - y0) / 20) for i in range(-9, 10) for j in range(-9, 10)]
    spots = [s for s in spots if all(inside((s[0] + a, s[1] + b), pts) for a in (-0.11, 0.11) for b in (-0.11, 0.11))]
    ax, ay = (round(v, 3) for v in min(spots, key=lambda s: abs(s[0] - cx) + abs(s[1] - cy)))
    xy = " ".join(f"(xy {g.f(x - ax)} {g.f(y - ay)})" for x, y in pts)
    return (f"\t(pad {g.q(number)} smd custom (at {g.f(ax)} {g.f(ay)}) (size 0.2 0.2)\n"
            f"\t\t(layers \"F.Cu\" \"F.Mask\"){margin}\n"
            f"\t\t(options (clearance outline) (anchor rect))\n"
            f"\t\t(primitives (gr_poly (pts {xy}) (width 0) (fill yes))) (uuid {g.q(g.uid())}))\n")


def paste(r: list) -> str:
    x0, y0, x1, y1 = bounds(points({"rect": r}))
    w, h = x1 - x0, y1 - y0
    return (f"\t(pad \"\" smd roundrect (at {g.f((x0 + x1) / 2)} {g.f((y0 + y1) / 2)}) (size {g.f(w)} {g.f(h)})\n"
            f"\t\t(layers \"F.Paste\") (roundrect_rratio {min(0.05 / min(w, h), 0.25):.4g}) (uuid {g.q(g.uid())}))\n")


def footprint(package: str, p: dict) -> str:
    name = footprint_name(package, p)
    g.uid_scope(name)
    pads = [(q["pin"], points(q)) for q in p["pads"]]
    metal = [r for _, pts in pads for r in slabs(pts)]
    bx0, by0, bx1, by1 = bounds(points({"rect": p["body"]}))
    extra = [points({"rect": r}) for r in p["leads"]]
    leads = [r for pts in extra for r in slabs(pts)]
    ox, oy = (bx0 + bx1) / 2, (by0 + by1) / 2

    # silk: the four corners of the body, beside it, clear of pads and leads
    d = SW / 2 + BESIDE
    x0, y0, x1, y1 = bx0 - d, by0 - d, bx1 + d, by1 + d

    def far(r, q):
        return max(r[0] - q[0], q[0] - r[2], r[1] - q[1], q[1] - r[3])

    def keep(q):
        return min([far(r, q) - g.SILK_CLEAR - SW / 2 for r in metal] + [far(r, q) - BESIDE - SW / 2 for r in leads])

    ax, ay = (min(1.6, max(0.35, 0.22 * v)) for v in (x1 - x0, y1 - y0))
    arms = [("L", (x, y), (x + s * ax, y)) for x, s in ((x0, 1), (x1, -1)) for y in (y0, y1)]
    arms += [("L", (x, y), (x, y + s * ay)) for y, s in ((y0, 1), (y1, -1)) for x in (x0, x1)]
    silk = "".join(g.draw(g.clip_path([a], keep, min_len=0.15), "F.SilkS", SW) for a in arms)

    # fab: body with the pin 1 corner cut off, plus the metal beside it
    c = min(1.0, 0.25 * min(bx1 - bx0, by1 - by0))
    ring = [(bx0 + c, by0), (bx1, by0), (bx1, by1), (bx0, by1), (bx0, by0 + c)]
    fab = "".join(g.line(*a, *b, "F.Fab", g.FAB_W) for a, b in zip(ring, ring[1:] + ring[:1]))
    for pts in extra:
        fab += "".join(g.line(*a, *b, "F.Fab", g.FAB_W) for a, b in zip(pts, pts[1:] + pts[:1]))

    # courtyard: hugs body, pads and leads; the space between the legs of a side belongs to the part
    rects = [(bx0, by0, bx1, by1)] + metal + leads
    sides: dict[str, list] = {}
    for r in metal + leads:
        for side, out in (("l", r[0] < bx0 - 0.01), ("r", r[2] > bx1 + 0.01),
                          ("t", r[1] < by0 - 0.01), ("b", r[3] > by1 + 0.01)):
            if out:
                sides.setdefault(side, []).append(r)
    for side, rs in sides.items():
        a, b, c1, d1 = min(r[0] for r in rs), min(r[1] for r in rs), max(r[2] for r in rs), max(r[3] for r in rs)
        rects.append({"l": (a, b, bx0, d1), "r": (bx1, b, c1, d1), "t": (a, b, c1, by0), "b": (a, by1, c1, d1)}[side])
    crt = g.draw(g.grown_outline(g.union_outline(tidy(rects)), g.CRT_MARGIN, g.CRT_FILLET), "F.CrtYd", g.CRT_W)
    left, top, bottom = min(r[0] for r in rects), min(r[1] for r in rects), max(r[3] for r in rects)

    # pin 1: triangle just outside the courtyard, pointing at the pad
    one = slabs(next(pts for n, pts in pads if n == "1"))
    first = min(one, key=lambda r: (r[0], r[1]))
    row = min(first[1] + 0.6, (first[1] + first[3]) / 2) if len(one) > 1 else (first[1] + first[3]) / 2
    silk += g.pin1_triangle(left - g.CRT_MARGIN - g.CRT_W, row, min(1.0, max(0.4, 0.15 * min(bx1 - bx0, by1 - by0))))

    size = 0.4 if min(bx1 - bx0, by1 - by0) < 2 else 0.8
    ref = g.fp_text("user", "${REFERENCE}", oy, "F.Fab").replace(
        "(at 0 ", f"(at {g.f(ox)} ").replace("(size 0.8 0.8) (thickness 0.12)",
                                               f"(size {size:g} {size:g}) (thickness {size * 0.15:g})")
    descr = f"Nexperia {package}, {p['name']}, Nexperia's recommended reflow footprint"
    return (f"(footprint {g.q(name)}\n\t(version {g.FP_VERSION})\n\t(generator {g.q(g.GENERATOR)})\n"
            f"\t(generator_version \"1.0\")\n\t(layer \"F.Cu\")\n\t(descr {g.q(descr)})\n"
            f"\t(tags {g.q('Nexperia MOSFET ' + p['name'])})\n\t(attr smd)\n"
            + g.fp_text("Reference", "REF**", top - 1.1, "F.SilkS") + g.fp_text("Value", name, bottom + 1.1, "F.Fab")
            + ref + fab + silk + crt
            + "".join(pad(n, pts, p["mask"]) for n, pts in pads) + "".join(paste(r) for r in p["paste"])
            + f"\t(model {g.q(f'{MODELS}/{name}.step')}\n"
              f"\t\t(offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))\n)\n")


# --------------------------------------------------------------- symbol --
def pin_map(pinout: str, p: dict) -> dict[str, str]:
    """{pad number: G, D, S, KS, TS or NC}. A pad that joins several pins must have one function."""
    named = dict(t.split(":", 1) for t in pinout.split())
    tab = named.pop("tab", None)
    out: dict[str, str] = {}
    tabs: set[str] = set()
    for q in p["pads"]:
        does = {named[q["pin"]]} if q["pin"] in named else set()
        if not does:                                        # a pad without a pin is the tab, and there is one
            tabs.add(q["pin"])
            does = {tab or "D"}
        if len(does) != 1:
            raise SystemExit(f"pad {q['pin']} joins {sorted(does)}")
        out[q["pin"]] = does.pop()
    if len(tabs) > 1:
        raise SystemExit(f"{p['name']}: pads {sorted(tabs)} have no pin in {pinout}")
    wanted = [{"G", "D", "S"}]
    if any(v[-1] in "12" for v in out.values()):            # two transistors, or a half-bridge of them
        wanted = [{"G1", "D1", "S1", "G2", "D2", "S2"}, {"G1", "D1", "S1/D2", "G2", "S2"}]
    if not any(w <= set(out.values()) for w in wanted):
        raise SystemExit(f"{p['name']}: no complete transistor in {out}")
    return out


def by_number(n: str) -> tuple:
    return (not n.isdigit(), int(n) if n.isdigit() else 0, n)


def symbol_name(channel: str, pins: dict[str, str]) -> str:
    groups = {}
    for n in sorted(pins, key=by_number):
        groups.setdefault(pins[n], []).append(n)
    tail = "_".join(k.replace("/", "") + "-".join(v) for k, v in sorted(groups.items()))
    if "S1/D2" in groups:
        return "Q_HalfBridge_NMOS_" + tail
    if "G1" in groups:
        return f"Q_Dual_{channel.replace('/', '') if '/' in channel else channel * 2}MOS_" + tail
    return f"Q_{channel}MOS_" + tail


def poly(*pts: Pt, fill: str = "none") -> str:
    return ("\t\t\t(polyline (pts " + " ".join(f"(xy {g.f(x)} {g.f(y)})" for x, y in pts)
            + f")\n\t\t\t\t(stroke (width 0.254) (type default)) (fill (type {fill})))\n")


def dot(x: float, y: float) -> str:
    return (f"\t\t\t(circle (center {g.f(x)} {g.f(y)}) (radius 0.254)\n"
            "\t\t\t\t(stroke (width 0) (type default)) (fill (type outline)))\n")


def transistor(n: bool, foot: float = -5.08, dy: float = 0) -> str:
    """One MOSFET with body diode, its middle at height dy."""
    line = lambda *pts, fill="none": poly(*((x, y + dy) for x, y in pts), fill=fill)      # noqa: E731
    a, b = (1.016, 2.032) if n else (2.286, 1.27)           # arrow: into the channel for N
    c, d = (0.381, -0.508) if n else (-0.508, 0.381)        # diode: bar towards the drain for N
    return (line((0.254, 1.905), (0.254, -1.905)) + line((0.254, 0), (-2.54, 0))
            + line((0.762, 2.286), (0.762, 1.27)) + line((0.762, 0.508), (0.762, -0.508))
            + line((0.762, -1.27), (0.762, -2.286))
            + line((0.762, 1.778), (3.302, 1.778), (3.302, -1.778), (0.762, -1.778))
            + line((2.54, 2.54), (2.54, 1.778)) + line((2.54, foot + 2.54), (2.54, 0), (0.762, 0))
            + line((a, 0), (b, 0.381), (b, -0.381), (a, 0), fill="outline")
            + line((2.921, c), (3.683, c)) + line((3.302, c), (2.921, d), (3.683, d), (3.302, c))
            + f"\t\t\t(circle (center 1.651 {g.f(dy)}) (radius 2.794)\n"
              "\t\t\t\t(stroke (width 0.254) (type default)) (fill (type none)))\n"
            + dot(2.54, 1.778 + dy) + dot(2.54, -1.778 + dy))


def symbol_pins(pins: dict[str, str], where: dict) -> str:
    """Pads with the same function share one place, only the first shows. where: {function: (x, y, angle, type, name)}."""
    seen, out, spare = set(), "", 0
    for num in sorted(pins, key=by_number):
        does = pins[num]
        if does not in where:                               # not connected: hidden, out of the way
            x, y, turn, kind, label, hide = 5.08, -2.54 * spare, 180, "no_connect", does, " hide"
            spare += 1
        else:
            x, y, turn, kind, label = where[does]
            hide = " hide" if does in seen else ""
            kind = "passive" if hide else kind
            seen.add(does)
        out += (f"\t\t\t(pin {kind} line (at {g.f(x)} {g.f(y)} {turn}) (length 2.54){hide}\n"
                f"\t\t\t\t(name {g.q(label)} (effects (font (size 1.27 1.27))))\n"
                f"\t\t\t\t(number {g.q(num)} (effects (font (size 1.27 1.27))))\n\t\t\t)\n")
    return out


def wrap(name: str, description: str, keywords: str, units: str) -> str:
    return (f"\t(symbol {g.q(name)}\n\t\t(pin_names (offset 0) hide)\n"
            f"\t\t(exclude_from_sim no) (in_bom yes) (on_board yes)\n"
            + shown("Reference", "Q", 2.54) + shown("Value", name, 0)
            + g.symbol_property("Footprint", "", 0, 0) + g.symbol_property("Datasheet", "~", 0, 0)
            + g.symbol_property("Description", description, 0, 0)
            + g.symbol_property("ki_keywords", keywords, 0, 0) + units + "\t)\n")


def base_symbol(name: str, channel: str, pins: dict[str, str]) -> str:
    """The symbol a part derives from: one MOSFET, two of them as units, or a half-bridge."""
    if "S1/D2" in pins.values():
        return half_bridge(name, pins)
    if "G1" in pins.values():
        return dual_symbol(name, channel, pins)
    kelvin = "KS" in pins.values()
    foot = -7.62 if kelvin else -5.08                       # room for the driver source's branch
    art = transistor(channel == "N", foot)
    if kelvin:
        art += poly((-2.54, -5.08), (2.54, -5.08)) + dot(2.54, -5.08)
    if "TS" in pins.values():
        art += ("\t\t\t(text \"TS\" (at -1.143 5.08 0)\n\t\t\t\t(effects (font (size 1.27 1.27))))\n")
    where = {"G": (-5.08, 0, 0, "input", "G"), "D": (2.54, 5.08, 270, "passive", "D"),
             "S": (2.54, foot, 90, "passive", "S"), "KS": (-5.08, -5.08, 0, "passive", "KS"),
             "TS": (-5.08, 5.08, 0, "passive", "TS")}
    return wrap(name, f"{channel}-channel MOSFET", f"MOSFET transistor {channel}-channel",
                f"\t\t(symbol {g.q(name + '_0_1')}\n{art}\t\t)\n"
                f"\t\t(symbol {g.q(name + '_1_1')}\n{symbol_pins(pins, where)}\t\t)\n")


def dual_symbol(name: str, channel: str, pins: dict[str, str]) -> str:
    units = ""
    for k, c in zip("12", channel.split("/") * 2 if "/" not in channel else channel.split("/")):
        where = {"G" + k: (-5.08, 0, 0, "input", "G"), "D" + k: (2.54, 5.08, 270, "passive", "D"),
                 "S" + k: (2.54, -5.08, 90, "passive", "S")}
        mine = {n: does for n, does in pins.items() if does.endswith(k)}
        units += f"\t\t(symbol {g.q(f'{name}_{k}_1')}\n{transistor(c == 'N')}{symbol_pins(mine, where)}\t\t)\n"
    return wrap(name, KIND[channel], f"MOSFET transistor dual {channel}-channel", units)


def half_bridge(name: str, pins: dict[str, str]) -> str:
    """Two N-channel MOSFETs in series with the middle brought out."""
    art = (transistor(True, dy=5.08) + transistor(True, dy=-5.08)
           + poly((2.54, 2.54), (2.54, -2.54)) + poly((2.54, 0), (-2.54, 0)) + dot(2.54, 0))
    where = {"D1": (2.54, 10.16, 270, "passive", "D1"), "G1": (-5.08, 5.08, 0, "input", "G1"),
             "S1/D2": (-5.08, 0, 0, "passive", "S1/D2"), "G2": (-5.08, -5.08, 0, "input", "G2"),
             "S2": (2.54, -10.16, 90, "passive", "S2")}
    return wrap(name, "Half-bridge of two N-channel MOSFETs", "MOSFET transistor half-bridge N-channel",
                f"\t\t(symbol {g.q(name + '_0_1')}\n{art}\t\t)\n"
                f"\t\t(symbol {g.q(name + '_1_1')}\n{symbol_pins(pins, where)}\t\t)\n")


def shown(key: str, value: str, y: float) -> str:
    """Visible property to the right of the transistor."""
    return (f"\t\t(property {g.q(key)} {g.q(value)}\n\t\t\t(at 5.715 {g.f(y)} 0)\n"
            f"\t\t\t(effects (font (size 1.27 1.27)) (justify left))\n\t\t)\n")


def unit(value: str, suffix: str) -> str:
    return f"{value} {suffix}" if value else ""


def ohms(milli: str, gap: str = " ") -> str:
    """'0.9' -> '0.9 mOhm', '8000' -> '8 Ohm', '670/1400' -> '670/1400 mOhm' (transistor 1 / 2)."""
    if not milli:
        return ""
    both = milli.split("/")
    if all(float(v) >= 1000 for v in both):
        return "/".join(f"{float(v) / 1000:g}" for v in both) + f"{gap}Ohm"
    return f"{milli}{gap}mOhm"


def part_symbol(r: dict, base: str, package: str, p: dict, land: str) -> str:
    minus = "-" if r["channel"] == "P" else ""
    spec = " ".join(t for t in (f"{r['vds_V']}V", f"{r['id_A']}A" if r["id_A"] else "", ohms(r["rds_on_mOhm"], "")) if t)
    kind = "Half-bridge of two N-channel MOSFETs" if "S1/D2" in r["pinout"] else \
        KIND[r["channel"]] if "G1" in r["pinout"] else f"{r['channel']}-channel MOSFET"
    descr = ", ".join(t for t in (
        kind, f"{minus}{r['vds_V']} V", f"{minus}{r['id_A']} A" if r["id_A"] else "",
        f"{ohms(r['rds_on_mOhm'])} max at {minus}{r['rds_on_at_V']} V" if r["rds_on_mOhm"] else "",
        f"{p['name']} ({package})") if t)
    vgs = ""
    if r["vgs_max_V"]:
        lo, hi = r["vgs_min_V"].lstrip("-"), r["vgs_max_V"].lstrip("+")
        vgs = f"+-{hi} V" if lo == hi else f"-{lo}/+{hi} V"
    th = "/".join(v.lstrip("-") or "-" for v in (r["vgsth_min_V"], r["vgsth_typ_V"], r["vgsth_max_V"]))
    at = lambda value, volts: f"{value} at {minus}{volts} V" if value and volts != "10" else value      # noqa: E731
    fields = [("Manufacturer", "Nexperia"), ("MPN", r["mpn"]), ("Channel", r["channel"]), ("Vds", unit(r["vds_V"], "V")),
              ("Id", unit(r["id_A"], "A")), ("Rds(on)", at(ohms(r["rds_on_mOhm"]), r["rds_on_at_V"])), ("Vgs max", vgs),
              ("Vgs(th)", unit(r["vgsth_typ_V"].lstrip("-"), "V")),
              ("Vgs(th) min/typ/max", f"{th} V" if r["vgsth_min_V"] or r["vgsth_max_V"] else ""),
              ("Qg", at(unit(r["qg_nC"], "nC"), r["qg_at_V"])), ("Pinout", r["pinout"]),
              ("Package", f"{p['name']} ({package})"),
              ("Operating temperature", r["temp_C"] and r["temp_C"] + " C"), ("Qualification", r["qualification"])]
    prop = g.symbol_property
    return (f"\t(symbol {g.q(r['mpn'])}\n\t\t(extends {g.q(base)})\n"
            + shown("Reference", "Q", 2.54) + shown("Value", r["mpn"], 0)
            + prop("Footprint", f"{LIB}:{footprint_name(land, p)}", 0, 0)
            + prop("Datasheet", r["datasheet"], 0, 0) + prop("Description", descr, 0, 0) + shown("Spec", spec, -2.54)
            + "".join(prop(k, v, 0, 0) for k, v in fields if v)
            + prop("ki_keywords", f"MOSFET transistor {r['channel']}-channel Nexperia {p['name']}", 0, 0)
            + "\t)\n")


def tidy(rects: list) -> list:
    """Pull edges that are almost in line onto one line, outwards, so the courtyard has no tiny steps."""
    out = [list(r) for r in rects]
    for i, sign in ((0, -1), (1, -1), (2, 1), (3, 1)):
        values = sorted({r[i] for r in out}, key=lambda v: -sign * v)
        level: dict[float, float] = {}
        for v in values:
            level[v] = next((w for w in level.values() if abs(w - v) < 0.12), v)
        for r in out:
            r[i] = level[r[i]]
    return [tuple(r) for r in out]


def library(r: dict) -> str:
    """Symbol library of a part: the duals together, the single ones by polarity and voltage."""
    if "G1" in r["pinout"]:
        return f"{LIB}_Dual"
    volts = float(r["vds_V"])
    if r["channel"] == "P":
        return f"{LIB}_P"
    return f"{LIB}_N_40V" if volts <= 40 else f"{LIB}_N_100V" if volts <= 100 else f"{LIB}_N_300V" if volts <= 300 \
        else f"{LIB}_N_HV"


def symbols(packages: dict) -> None:
    with open(HERE / "data" / "parts.csv", encoding="utf-8", newline="") as fh:
        parts = list(csv.DictReader(fh))
    if len({r["mpn"] for r in parts}) != len(parts):
        raise SystemExit("a part number is listed twice")
    folder = HERE / "symbols"
    folder.mkdir(exist_ok=True)
    for old in folder.glob("*.kicad_sym"):
        old.unlink()
    for lib in sorted({library(r) for r in parts}):
        bases, derived = {}, []
        for r in parts:
            if library(r) != lib:
                continue
            land = ALIAS.get(r["package"], r["package"])
            p = packages[land]
            pins = pin_map(r["pinout"], p)
            base = symbol_name(r["channel"], pins)
            if base not in bases:
                bases[base] = base_symbol(base, r["channel"], pins)
            derived.append(part_symbol(r, base, r["package"], p, land))
        (folder / f"{lib}.kicad_sym").write_text(
            f"(kicad_symbol_lib\n\t(version {g.SYM_VERSION})\n\t(generator {g.q(g.GENERATOR)})\n"
            f'\t(generator_version "1.0")\n' + "".join(bases.values()) + "".join(derived) + ")\n", encoding="utf-8")
        print(f"{lib}: {len(derived)} MOSFETs, {len(bases)} base symbols")


def main() -> None:
    packages = json.loads((HERE / "data" / "packages.json").read_text(encoding="utf-8"))
    folder = HERE / "footprints" / f"{LIB}.pretty"
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob("*.kicad_mod"):
        old.unlink()
    for package, p in packages.items():
        (folder / f"{footprint_name(package, p)}.kicad_mod").write_text(footprint(package, p), encoding="utf-8")
    symbols(packages)
    print(f"{len(packages)} footprints")


if __name__ == "__main__":
    main()
