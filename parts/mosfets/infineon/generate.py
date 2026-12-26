#!/usr/bin/env python3
"""Generate the Infineon MOSFET symbols and footprints from data/.

    python parts/mosfets/infineon/generate.py

Reads
    data/packages.csv, lands.json, outlines.json   packages, see packages.py
    data/parts.csv                                 part numbers, ratings, pinouts
Writes
    symbols/Infineon_MOSFETs_*.kicad_sym   (P, N_40V, N_100V, N_300V, N_HV, N_Auto)
    footprints/Infineon_MOSFETs.pretty/
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path[:0] = [str(REPO), str(HERE)]
import packages as pk  # noqa: E402
from common import kicad as g  # noqa: E402

LIB = "Infineon_MOSFETs"
MODELS = f"${{GIGALIB_DIR}}/{HERE.relative_to(REPO).as_posix()}/3dmodels/{LIB}.3dshapes"
SW = 0.12            # silk width
BESIDE = 0.08        # silk to the body, so that no line runs under the part
UNDER_MASK = 0.05    # copper under the edge of the mask on solder-mask defined pads


# ------------------------------------------------------------ footprint --
def pad_number(pins: list[str]) -> str:
    """Pads that join several pins carry the lowest number."""
    return min(pins, key=lambda n: (not n.isdigit(), int(n) if n.isdigit() else 0, n))


def copper(p: dict, smd: bool) -> list:
    pts = pk.corners(p)
    return pk.grown(pts, UNDER_MASK) if smd else pts


def pad(number: str, pts: list, smd: bool) -> str:
    margin = f" (solder_mask_margin {g.f(-UNDER_MASK)})" if smd else ""
    x0, y0, x1, y1 = pk.bounds(pts)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    if pk.is_rect(pts):
        return (f"\t(pad {g.q(number)} smd rect (at {g.f(cx)} {g.f(cy)}) (size {g.f(x1 - x0)} {g.f(y1 - y0)})\n"
                f"\t\t(layers \"F.Cu\" \"F.Mask\"){margin} (uuid {g.q(g.uid())}))\n")
    # custom shape: its anchor has to lie inside; take the most central spot that does
    spots = [(cx + i * (x1 - x0) / 20, cy + j * (y1 - y0) / 20) for i in range(-9, 10) for j in range(-9, 10)]
    spots = [s for s in spots if all(pk.inside((s[0] + a, s[1] + b), pts) for a in (-0.11, 0.11) for b in (-0.11, 0.11))]
    ax, ay = (round(v, 3) for v in min(spots, key=lambda s: abs(s[0] - cx) + abs(s[1] - cy)))
    xy = " ".join(f"(xy {g.f(x - ax)} {g.f(y - ay)})" for x, y in pts)
    return (f"\t(pad {g.q(number)} smd custom (at {g.f(ax)} {g.f(ay)}) (size 0.2 0.2)\n"
            f"\t\t(layers \"F.Cu\" \"F.Mask\"){margin}\n"
            f"\t\t(options (clearance outline) (anchor rect))\n"
            f"\t\t(primitives (gr_poly (pts {xy}) (width 0) (fill yes))) (uuid {g.q(g.uid())}))\n")


def paste(shape: dict) -> str:
    if "circle" in shape:
        x, y, d = shape["circle"]
        return (f"\t(pad \"\" smd circle (at {g.f(y)} {g.f(x)}) (size {g.f(d)} {g.f(d)})\n"
                f"\t\t(layers \"F.Paste\") (uuid {g.q(g.uid())}))\n")
    x0, y0, x1, y1 = pk.bounds(pk.corners(shape))
    w, h = x1 - x0, y1 - y0
    return (f"\t(pad \"\" smd roundrect (at {g.f((x0 + x1) / 2)} {g.f((y0 + y1) / 2)}) (size {g.f(w)} {g.f(h)})\n"
            f"\t\t(layers \"F.Paste\") (roundrect_rratio {min(0.05 / min(w, h), 0.25):.4g}) (uuid {g.q(g.uid())}))\n")


def footprint(package: str, p: dict) -> str:
    name = pk.footprint_name(p)
    g.uid_scope(name)
    land, outline, (ox, oy) = p["land"], p["outline"], p["offset"]
    smd = land["mask"] == "smd"
    pads = [(pad_number(q["pins"]), copper(q, smd), q["pins"]) for q in land["pads"]]
    metal = [r for _, pts, _ in pads for r in pk.slabs(pts)]
    body, *extra = [pk.moved(pk.corners(s), ox, oy) for s in outline["top"] if "circle" not in s]
    bx0, by0, bx1, by1 = pk.bounds(pk.moved(pk.corners({"rect": outline["body"]}), ox, oy))
    leads = [r for pts in extra for r in pk.slabs(pts)]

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
    one = pk.slabs(next(pts for _, pts, pins in pads if "1" in pins))
    first = min(one, key=lambda r: (r[0], r[1]))
    row = min(first[1] + 0.6, (first[1] + first[3]) / 2) if len(one) > 1 else (first[1] + first[3]) / 2
    silk += g.pin1_triangle(left - g.CRT_MARGIN - g.CRT_W, row, min(1.0, max(0.4, 0.15 * min(bx1 - bx0, by1 - by0))))

    size = 0.4 if min(bx1 - bx0, by1 - by0) < 2 else 0.8
    ref = g.fp_text("user", "${REFERENCE}", oy, "F.Fab").replace(
        "(at 0 ", f"(at {g.f(ox)} ").replace("(size 0.8 0.8) (thickness 0.12)",
                                               f"(size {size:g} {size:g}) (thickness {size * 0.15:g})")
    kind = {"smd": "solder-mask defined", "nsmd": "non solder-mask defined"}.get(land["mask"], "")
    descr = ", ".join(t for t in (f"Infineon {package}", *p["also"], p["name"], "Infineon's recommended footprint", kind) if t)
    return (f"(footprint {g.q(name)}\n\t(version {g.FP_VERSION})\n\t(generator {g.q(g.GENERATOR)})\n"
            f"\t(generator_version \"1.0\")\n\t(layer \"F.Cu\")\n\t(descr {g.q(descr)})\n"
            f"\t(tags {g.q('Infineon MOSFET ' + p['name'])})\n\t(attr smd)\n"
            + g.fp_text("Reference", "REF**", top - 1.1, "F.SilkS") + g.fp_text("Value", name, bottom + 1.1, "F.Fab")
            + ref + fab + silk + crt
            + "".join(pad(n, pts, smd) for n, pts, _ in pads) + "".join(paste(s) for s in land["paste"])
            + f"\t(model {g.q(f'{MODELS}/{name}.step')}\n"
              f"\t\t(offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))\n)\n")


# --------------------------------------------------------------- symbol --
def pin_map(pinout: str, p: dict) -> dict[str, str]:
    """{pad number: G, D, S, KS, TS or NC}. A pad that joins several pins must have one function."""
    named = dict(t.split(":", 1) for t in pinout.split())
    tab = named.pop("tab", None)
    out: dict[str, str] = {}
    tabs: set[str] = set()
    for q in p["land"]["pads"]:
        does = {named[n] for n in q["pins"] if n in named}
        if not does:                                        # a pad without a pin is the tab, and there is one
            tabs.add(pad_number(q["pins"]))
            does = {tab or "D"}
        if len(does) != 1:
            raise SystemExit(f"pad {q['pins']} joins {sorted(does)}")
        out[pad_number(q["pins"])] = does.pop()
    if len(tabs) > 1:
        raise SystemExit(f"{p['name']}: pads {sorted(tabs)} have no pin in {pinout}")
    if not {"D", "S"} <= set(out.values()) or not {"G"} <= set(out.values()) and not {"G_ON", "G_LIN"} <= set(out.values()):
        raise SystemExit(f"{p['name']}: no complete transistor in {out}")
    return out


def by_number(n: str) -> tuple:
    return (not n.isdigit(), int(n) if n.isdigit() else 0, n)


def depletion(r: dict) -> bool:
    """Conducts at 0 V, the threshold is on the other side of zero."""
    return "depletion" in r["features"].lower()


def symbol_name(channel: str, pins: dict[str, str], normally_on: bool = False) -> str:
    groups = {}
    for n in sorted(pins, key=by_number):
        groups.setdefault(pins[n], []).append(n)
    return f"Q_{channel}MOS_" + "Depletion_" * normally_on + "_".join(k + "-".join(v) for k, v in sorted(groups.items()))


def base_symbol(name: str, channel: str, pins: dict[str, str], normally_on: bool = False) -> str:
    """MOSFET with body diode. Pads with the same function share one place, only the first shows."""
    if two_gates(pins):
        return two_gate_symbol(name, pins)
    kelvin = "KS" in pins.values()
    foot = -7.62 if kelvin else -5.08                       # room for the driver source's branch
    line = lambda *pts, fill="none": (                      # noqa: E731
        "\t\t\t(polyline (pts " + " ".join(f"(xy {g.f(x)} {g.f(y)})" for x, y in pts)
        + f")\n\t\t\t\t(stroke (width 0.254) (type default)) (fill (type {fill})))\n")
    dot = lambda x, y: (f"\t\t\t(circle (center {g.f(x)} {g.f(y)}) (radius 0.254)\n"           # noqa: E731
                        "\t\t\t\t(stroke (width 0) (type default)) (fill (type outline)))\n")
    n = channel == "N"
    a, b = (1.016, 2.032) if n else (2.286, 1.27)           # arrow: into the channel for N
    c, d = (0.381, -0.508) if n else (-0.508, 0.381)        # diode: bar towards the drain for N
    bars = ((2.286, -2.286),) if normally_on else ((2.286, 1.27), (0.508, -0.508), (-1.27, -2.286))   # the channel
    art = (line((0.254, 1.905), (0.254, -1.905)) + line((0.254, 0), (-2.54, 0))
           + "".join(line((0.762, top), (0.762, bottom)) for top, bottom in bars)
           + line((0.762, 1.778), (3.302, 1.778), (3.302, -1.778), (0.762, -1.778))
           + line((2.54, 2.54), (2.54, 1.778)) + line((2.54, foot + 2.54), (2.54, 0), (0.762, 0))
           + line((a, 0), (b, 0.381), (b, -0.381), (a, 0), fill="outline")
           + line((2.921, c), (3.683, c)) + line((3.302, c), (2.921, d), (3.683, d), (3.302, c))
           + "\t\t\t(circle (center 1.651 0) (radius 2.794)\n"
             "\t\t\t\t(stroke (width 0.254) (type default)) (fill (type none)))\n"
           + dot(2.54, 1.778) + dot(2.54, -1.778))
    if kelvin:
        art += line((-2.54, -5.08), (2.54, -5.08)) + dot(2.54, -5.08)
    if "TS" in pins.values():
        art += ("\t\t\t(text \"TS\" (at -1.143 5.08 0)\n\t\t\t\t(effects (font (size 1.27 1.27))))\n")
    where = {"G": (-5.08, 0, 0, "input"), "D": (2.54, 5.08, 270, "passive"), "S": (2.54, foot, 90, "passive"),
             "KS": (-5.08, -5.08, 0, "passive"), "TS": (-5.08, 5.08, 0, "passive")}
    seen, pin_text, spare = set(), "", 0
    for num in sorted(pins, key=by_number):
        does = pins[num]
        if does not in where:                               # not connected: hidden, out of the way
            x, y, turn, kind, hide = 5.08, -2.54 * spare, 180, "no_connect", " hide"
            spare += 1
        else:
            x, y, turn, kind = where[does]
            hide = " hide" if does in seen else ""
            kind = "passive" if hide else kind
            seen.add(does)
        pin_text += (f"\t\t\t(pin {kind} line (at {g.f(x)} {g.f(y)} {turn}) (length 2.54){hide}\n"
                     f"\t\t\t\t(name {g.q(does)} (effects (font (size 1.27 1.27))))\n"
                     f"\t\t\t\t(number {g.q(num)} (effects (font (size 1.27 1.27))))\n\t\t\t)\n")
    return (f"\t(symbol {g.q(name)}\n\t\t(pin_names (offset 0) hide)\n"
            f"\t\t(exclude_from_sim no) (in_bom yes) (on_board yes)\n"
            + shown("Reference", "Q", 2.54) + shown("Value", name, 0)
            + g.symbol_property("Footprint", "", 0, 0) + g.symbol_property("Datasheet", "~", 0, 0)
            + g.symbol_property("Description", f"{channel}-channel{' depletion-mode' * normally_on} MOSFET", 0, 0)
            + g.symbol_property("ki_keywords", f"MOSFET transistor {channel}-channel", 0, 0)
            + f"\t\t(symbol {g.q(name + '_0_1')}\n{art}\t\t)\n\t\t(symbol {g.q(name + '_1_1')}\n{pin_text}\t\t)\n\t)\n")


def two_gates(pins: dict[str, str]) -> bool:
    """A low-resistance FET and a linear FET in parallel, each with its own gate."""
    return "G_LIN" in pins.values()


def two_gate_symbol(name: str, pins: dict[str, str]) -> str:
    """Two N-channel transistors that share drain, source and body diode, like the drawing in the datasheet."""
    line = lambda pts, fill="none": (                       # noqa: E731
        "\t\t\t(polyline (pts " + " ".join(f"(xy {g.f(x)} {g.f(y)})" for x, y in pts)
        + f")\n\t\t\t\t(stroke (width 0.254) (type default)) (fill (type {fill})))\n")
    dot = lambda x, y: (f"\t\t\t(circle (center {g.f(x)} {g.f(y)}) (radius 0.254)\n"           # noqa: E731
                        "\t\t\t\t(stroke (width 0) (type default)) (fill (type outline)))\n")
    art = ""
    for side in (-1, 1):                                    # left: G_ON, right: G_LIN
        for pts, fill in ((((3.302, 1.905), (3.302, -1.905)), "none"), (((3.302, 0), (5.08, 0)), "none"),
                          (((2.794, 2.286), (2.794, 1.27)), "none"), (((2.794, 0.508), (2.794, -0.508)), "none"),
                          (((2.794, -1.27), (2.794, -2.286)), "none"), (((2.794, 1.778), (0, 1.778)), "none"),
                          (((2.794, -1.778), (0, -1.778)), "none"), (((2.794, 0), (1.27, 0), (1.27, -1.778)), "none"),
                          (((2.54, 0), (1.524, 0.381), (1.524, -0.381), (2.54, 0)), "outline")):
            art += line([(side * x, y) for x, y in pts], fill)
        art += dot(side * 1.27, -1.778)
    art += (line(((0, 5.08), (0, -5.08))) + line(((-0.381, 0.381), (0.381, 0.381)))
            + line(((0, 0.381), (-0.381, -0.508), (0.381, -0.508), (0, 0.381))) + dot(0, 1.778) + dot(0, -1.778)
            + "\t\t\t(circle (center 0 0) (radius 4.064)\n"
              "\t\t\t\t(stroke (width 0.254) (type default)) (fill (type none)))\n")
    for label, x in (("ON", -6.35), ("LIN", 6.35)):
        art += f"\t\t\t(text {g.q(label)} (at {g.f(x)} 1.27 0)\n\t\t\t\t(effects (font (size 1.27 1.27))))\n"
    where = {"G_ON": (-7.62, 0, 0, "input"), "G_LIN": (7.62, 0, 180, "input"),
             "D": (0, 7.62, 270, "passive"), "S": (0, -7.62, 90, "passive")}
    seen, pin_text = set(), ""
    for num in sorted(pins, key=by_number):
        x, y, turn, kind = where[pins[num]]
        hide = " hide" if pins[num] in seen else ""
        seen.add(pins[num])
        pin_text += (f"\t\t\t(pin {kind} line (at {g.f(x)} {g.f(y)} {turn}) (length 2.54){hide}\n"
                     f"\t\t\t\t(name {g.q(pins[num])} (effects (font (size 1.27 1.27))))\n"
                     f"\t\t\t\t(number {g.q(num)} (effects (font (size 1.27 1.27))))\n\t\t\t)\n")
    return (f"\t(symbol {g.q(name)}\n\t\t(pin_names (offset 0) hide)\n"
            f"\t\t(exclude_from_sim no) (in_bom yes) (on_board yes)\n"
            + shown("Reference", "Q", 2.54, True) + shown("Value", name, 0, True)
            + g.symbol_property("Footprint", "", 0, 0) + g.symbol_property("Datasheet", "~", 0, 0)
            + g.symbol_property("Description", "N-channel MOSFET with two gates, low-resistance FET and linear FET", 0, 0)
            + g.symbol_property("ki_keywords", "MOSFET transistor N-channel dual gate linear FET", 0, 0)
            + f"\t\t(symbol {g.q(name + '_0_1')}\n{art}\t\t)\n\t\t(symbol {g.q(name + '_1_1')}\n{pin_text}\t\t)\n\t)\n")


def shown(key: str, value: str, y: float, two: bool = False) -> str:
    """Visible property to the right of the transistor, or above the second gate."""
    x, y = (2.54, y + 6.35) if two else (5.715, y)
    return (f"\t\t(property {g.q(key)} {g.q(value)}\n\t\t\t(at {g.f(x)} {g.f(y)} 0)\n"
            f"\t\t\t(effects (font (size 1.27 1.27)) (justify left))\n\t\t)\n")


def unit(value: str, suffix: str) -> str:
    return f"{value} {suffix}" if value else ""


def ohms(milli: str, gap: str = " ") -> str:
    """'0.9' -> '0.9 mOhm', '8000' -> '8 Ohm'."""
    if not milli:
        return ""
    return f"{float(milli) / 1000:g}{gap}Ohm" if float(milli) >= 1000 else f"{milli}{gap}mOhm"


def part_symbol(r: dict, base: str, p: dict) -> str:
    minus = "-" if r["channel"] == "P" else ""
    on = depletion(r)
    two = "G_LIN" in r["pinout"]
    volts = lambda v: v if on else v.lstrip("-")            # noqa: E731  (a depletion-mode threshold keeps its sign)
    spec = " ".join(t for t in (f"{r['vds_V']}V", f"{r['id_A']}A" if r["id_A"] else "", ohms(r["rds_on_mOhm"], ""),
                                  "depletion" if on else "", "dual gate" if two else "") if t)
    descr = ", ".join(t for t in (
        f"{r['channel']}-channel MOSFET", "low-resistance FET and linear FET with a gate each" if two else "",
        f"{minus}{r['vds_V']} V", f"{minus}{r['id_A']} A" if r["id_A"] else "",
        f"{ohms(r['rds_on_mOhm'])} max at {minus}10 V" if r["rds_on_mOhm"] else "", r["technology"], r["features"],
        f"{p['name']} ({r['package']})") if t)
    vgs = ""
    if r["vgs_max_V"]:
        lo, hi = r["vgs_min_V"].lstrip("-"), r["vgs_max_V"].lstrip("+")
        vgs = f"+-{hi} V" if lo == hi else f"-{lo}/+{hi} V"
    th = "/".join(volts(v) or "-" for v in (r["vgsth_min_V"], r["vgsth_typ_V"], r["vgsth_max_V"]))
    fields = [("Manufacturer", "Infineon"), ("MPN", r["mpn"]), ("Channel", r["channel"] + " depletion" * on), ("Vds", unit(r["vds_V"], "V")),
              ("Id", unit(r["id_A"], "A")), ("Rds(on)", ohms(r["rds_on_mOhm"])), ("Vgs max", vgs),
              ("Vgs(th)", unit(volts(r["vgsth_typ_V"]), "V")),
              ("Vgs(th) min/typ/max", f"{th} V" if r["vgsth_min_V"] or r["vgsth_max_V"] else ""),
              ("Qg", unit(r["qg_nC"], "nC")), ("Pinout", r["pinout"]), ("Package", f"{p['name']} ({r['package']})"),
              ("Operating temperature", r["temp_C"] and r["temp_C"] + " C"), ("Technology", r["technology"]),
              ("Features", r["features"]), ("Qualification", r["qualification"])]
    prop = g.symbol_property
    return (f"\t(symbol {g.q(r['mpn'])}\n\t\t(extends {g.q(base)})\n"
            + shown("Reference", "Q", 2.54, two) + shown("Value", r["mpn"], 0, two)
            + prop("Footprint", f"{LIB}:{pk.footprint_name(p)}", 0, 0)
            + prop("Datasheet", r["datasheet"], 0, 0) + prop("Description", descr, 0, 0) + shown("Spec", spec, -2.54, two)
            + "".join(prop(k, v, 0, 0) for k, v in fields if v)
            + prop("ki_keywords", f"MOSFET transistor {r['channel']}-channel Infineon {r['technology']} {p['name']}", 0, 0)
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
    """Symbol library of a part: by polarity, automotive or not, and voltage."""
    volts = float(r["vds_V"])
    if r["channel"] == "P":
        return f"{LIB}_P"
    if volts > 300:
        return f"{LIB}_N_HV"
    if r["qualification"] == "Automotive":
        return f"{LIB}_N_Auto"
    return f"{LIB}_N_40V" if volts <= 40 else f"{LIB}_N_100V" if volts <= 100 else f"{LIB}_N_300V"


def main() -> None:
    P = pk.load()
    used = {r["package"] for r in csv.DictReader(open(pk.DATA / "parts.csv", encoding="utf-8", newline=""))}
    P = {k: v for k, v in P.items() if k in used}
    drawn = {p["package"]: p for p in P.values()}
    folder = HERE / "footprints" / f"{LIB}.pretty"
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob("*.kicad_mod"):
        old.unlink()
    for package, p in drawn.items():
        (folder / f"{pk.footprint_name(p)}.kicad_mod").write_text(footprint(package, p), encoding="utf-8")

    with open(pk.DATA / "parts.csv", encoding="utf-8", newline="") as fh:
        parts = list(csv.DictReader(fh))
    if len({r["mpn"] for r in parts}) != len(parts):
        raise SystemExit("a part number is listed twice")
    folder = HERE / "symbols"
    folder.mkdir(exist_ok=True)
    for old in folder.glob(f"{LIB}_*.kicad_sym"):     # Infineon_THT is generate_to220.py's
        old.unlink()
    for lib in sorted({library(r) for r in parts}):
        bases, derived = {}, []
        for r in parts:
            if library(r) != lib:
                continue
            pins = pin_map(r["pinout"], P[r["package"]])
            base = symbol_name(r["channel"], pins, depletion(r))
            if base not in bases:
                bases[base] = base_symbol(base, r["channel"], pins, depletion(r))
            derived.append(part_symbol(r, base, P[r["package"]]))
        (folder / f"{lib}.kicad_sym").write_text(
            f"(kicad_symbol_lib\n\t(version {g.SYM_VERSION})\n\t(generator {g.q(g.GENERATOR)})\n"
            f'\t(generator_version "1.0")\n' + "".join(bases.values()) + "".join(derived) + ")\n", encoding="utf-8")
        print(f"{lib}: {len(derived)} MOSFETs, {len(bases)} base symbols")
    print(f"{len(drawn)} footprints")


if __name__ == "__main__":
    main()
