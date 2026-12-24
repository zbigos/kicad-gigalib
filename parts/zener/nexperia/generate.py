#!/usr/bin/env python3
"""Generate the Nexperia Zener diode symbols and footprints from data/.

    python parts/zener/nexperia/generate.py

data/packages.json is in footprint coordinates (mm, x right, y down, origin at the package centre).
Two-pad packages have pad 1, the cathode, on the left. Packages with more pads have pad 1 top or bottom left.
"""
from __future__ import annotations

import csv
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(REPO))
from common import kicad as g  # noqa: E402

LIB = "Nexperia_Zener"
MODELS = f"${{GIGALIB_DIR}}/{HERE.relative_to(REPO).as_posix()}/3dmodels/{LIB}.3dshapes"


def footprint_name(package: str, p: dict) -> str:
    side = "_Bidirectional" if p.get("bi") else ""
    return f"D_{p['name']}_Nexperia_{package.removesuffix('-BI')}{side}"


def multi(p: dict) -> bool:
    return len(p["pads"]) > 2


def variants(packages: dict, parts: list) -> list[str]:
    """Packages that have parts."""
    used = {r["package"] for r in parts}
    return [k for k in packages if k in used]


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


def footprint(package: str, p: dict) -> str:
    name = footprint_name(package, p)
    g.uid_scope(name)
    metal = [bounds(corners(q)) for q in p["pads"]]
    bw, bh = p["body"]
    dx = p.get("body_at", 0)                             # SOT89: the body is off the middle of the part
    bx0, by0, bx1, by1 = dx - bw / 2, -bh / 2, dx + bw / 2, bh / 2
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
    polar = not multi(p) and not p.get("bi")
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
    descr = f"Nexperia {package.removesuffix('-BI')}, {p['name']}, Zener diode, Nexperia's recommended reflow footprint"
    return (f"(footprint {g.q(name)}\n\t(version {g.FP_VERSION})\n\t(generator {g.q(g.GENERATOR)})\n"
            f"\t(generator_version \"1.0\")\n\t(layer \"F.Cu\")\n\t(descr {g.q(descr)})\n"
            f"\t(tags {g.q('Nexperia Zener diode ' + p['name'])})\n\t(attr smd)\n"
            + g.fp_text("Reference", "REF**", min(top - 1.1, y0 - sw / 2 - 0.75), "F.SilkS") + g.fp_text("Value", name, bottom + 1.1, "F.Fab")
            + ref + fab + silk + crt
            + "".join(pad(q, p["mask"]) for q in p["pads"]) + "".join(paste(r, p.get("round", False)) for r in p["paste"])
            + f"\t(model {g.q(f'{MODELS}/{name}.step')}\n"
              f"\t\t(offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))\n)\n")


# --------------------------------------------------------------- symbol --
def pin_map(pinout: str) -> dict[str, str]:
    return dict(t.split(":", 1) for t in pinout.split())


def diodes(pins: dict) -> list:
    """(anode pins, cathode pins) of each diode. A pad named "A1,K2" joins two of them."""
    found: dict[str, tuple[list, list]] = {}
    for number, does in pins.items():
        if does == "NC":
            continue
        for term in does.split(","):
            found.setdefault(term[1:], ([], []))["AK".index(term[0])].append(number)
    return [found[k] for k in sorted(found)]


def groups(pins: dict) -> list:
    """Diodes drawn together: alone, or two that share a pad."""
    todo, out = diodes(pins), []
    while todo:
        first = todo.pop(0)
        mate = next((d for d in todo if set(d[0] + d[1]) & set(first[0] + first[1])), None)
        if mate:
            todo.remove(mate)
        out.append((first, mate) if mate else (first,))
    return out


def poly(*pts, width=0.254) -> str:
    return ("\t\t\t(polyline (pts " + " ".join(f"(xy {g.f(x)} {g.f(y)})" for x, y in pts)
            + f")\n\t\t\t\t(stroke (width {width}) (type default)) (fill (type none)))\n")


def zener(x: float, y: float, way: int) -> str:
    """Zener diode on a level wire, anode to the left when way is 1."""
    def at(u, v):
        return x + way * u, y + v
    return (poly(at(-1.016, 1.016), at(-1.016, -1.016), at(1.016, 0), at(-1.016, 1.016))
            + poly(at(1.524, 1.016), at(1.016, 1.016), at(1.016, -1.016), at(0.508, -1.016)))


def pins_at(numbers: list, does: str, x: float, y: float, turn: int, length: float) -> str:
    """Pads with the same job share one place; only the first shows."""
    return "".join(
        f"\t\t\t(pin passive line (at {g.f(x)} {g.f(y)} {turn}) (length {g.f(length)}){' hide' if i else ''}\n"
        f"\t\t\t\t(name {g.q(does)} (effects (font (size 1.27 1.27))))\n"
        f"\t\t\t\t(number {g.q(n)} (effects (font (size 1.27 1.27))))\n\t\t\t)\n"
        for i, n in enumerate(numbers))


def dot(x: float, y: float) -> str:
    return (f"\t\t\t(circle (center {g.f(x)} {g.f(y)}) (radius 0.254)\n"
            "\t\t\t\t(stroke (width 0) (type default)) (fill (type outline)))\n")


def alone(d: tuple, y: float, way: int) -> tuple[str, str]:
    """One diode across the symbol; way 1: anode left."""
    anode, cathode = d
    left, right = (anode, cathode) if way == 1 else (cathode, anode)
    art = poly((-1.27, y), (1.27, y), width=0) + zener(0, y, way)
    names = ("A", "K") if way == 1 else ("K", "A")
    return art, pins_at(left, names[0], -3.81, y, 0, 2.54) + pins_at(right, names[1], 3.81, y, 180, 2.54)


def pair(two: tuple, y: float) -> tuple[str, str]:
    """Two diodes with a shared pad, which comes out underneath."""
    a, b = two
    shared = sorted(set(a[0] + a[1]) & set(b[0] + b[1]))
    mine = [sorted(set(d[0] + d[1]) - set(shared)) for d in (a, b)]
    if mine[0] > mine[1]:                                    # lower pin number on the left
        a, b, mine = b, a, mine[::-1]
    ways = [1 if set(a[0]) == set(mine[0]) else -1, 1 if set(b[1]) == set(mine[1]) else -1]
    if ways == [-1, -1]:                                     # in series: current from left to right
        a, b, mine, ways = b, a, mine[::-1], [1, 1]
    art, text = "", ""
    for side, d, outer, way in zip((-1, 1), (a, b), mine, ways):
        art += poly((side * 5.08, y), (0, y), width=0) + zener(side * 2.54, y, way)
        name = "A" if set(d[0]) == set(outer) else "K"
        text += pins_at(outer, name, side * 7.62, y, 0 if side < 0 else 180, 2.54)
    name = {(1, -1): "K", (-1, 1): "A", (1, 1): "M"}[tuple(ways)]
    return art + dot(0, y), text + pins_at(shared, name, 0, y - 5.08, 90, 5.08)


def symbol_name(pins: dict) -> str:
    by: dict[str, list] = {}
    for n, does in pins.items():
        by.setdefault(does.replace(",", ""), []).append(n)
    return "D_Zener_" + "_".join(k + "-".join(v) for k, v in by.items())


def base_symbol(name: str, pins: dict) -> str:
    what = groups(pins)
    art, text = "", ""
    if sorted(pins.values()) == ["K1", "K2"]:                 # back to back inside, only the cathodes come out
        for side, (number, does) in zip((-1, 1), sorted(pins.items())):
            art += poly((side * 5.08, 0), (0, 0), width=0) + zener(side * 2.54, 0, side)
            text += pins_at([number], does, side * 7.62, 0, 0 if side < 0 else 180, 2.54)
        top, bottom = 1.016, -1.016
    elif len(what) == 1 and len(what[0]) == 1:                  # one diode: cathode left, like pad 1
        art, text = alone(what[0][0], 0, -1)
        top, bottom = 1.016, -1.016
    else:
        heights = [8.89 if len(w) == 2 else 5.08 for w in what]
        y = sum(heights) / 2
        ys = []
        for w, h in zip(what, heights):
            ys.append(round((y - (2.54 if len(w) == 1 else 2.54)) / 1.27) * 1.27)
            y -= h
        for w, at in zip(what, ys):
            a, t = alone(w[0], at, 1) if len(w) == 1 else pair(w, at)
            art, text = art + a, text + t
        top = ys[0] + 1.016
        bottom = ys[-1] - (5.08 if len(what[-1]) == 2 else 1.016)
    spare = [n for n, f in pins.items() if f == "NC"]
    for n in spare:
        text += (f"\t\t\t(pin no_connect line (at 0 {g.f(bottom)} 90) (length 0) hide\n"
                 f'\t\t\t\t(name "NC" (effects (font (size 1.27 1.27))))\n'
                 f"\t\t\t\t(number {g.q(n)} (effects (font (size 1.27 1.27))))\n\t\t\t)\n")
    numbers = "" if len(pins) > 2 else "\t\t(pin_numbers hide)\n"
    above, below = top + 1.524, bottom - 1.524
    return (f"\t(symbol {g.q(name)}\n{numbers}\t\t(pin_names (offset 1.016) hide)\n"
            f"\t\t(exclude_from_sim no) (in_bom yes) (on_board yes)\n"
            + shown("Reference", "D", above) + shown("Value", name, below)
            + g.symbol_property("Footprint", "", 0, 0) + g.symbol_property("Datasheet", "~", 0, 0)
            + g.symbol_property("Description", "Zener diode", 0, 0)
            + g.symbol_property("ki_keywords", "Zener diode", 0, 0)
            + f"\t\t(symbol {g.q(name + '_0_1')}\n{art}\t\t)\n\t\t(symbol {g.q(name + '_1_1')}\n{text}\t\t)\n\t)\n")


def shown(key: str, value: str, y: float) -> str:
    return (f"\t\t(property {g.q(key)} {g.q(value)}\n\t\t\t(at 0 {g.f(y)} 0)\n"
            f"\t\t\t(effects (font (size 1.27 1.27)))\n\t\t)\n")


def part_symbol(r: dict, base: str, drawn: str, p: dict) -> str:
    def unit(key: str, name: str) -> str:
        return f"{r[key]} {name}" if r[key] else ""
    package = r["package"].removesuffix("-BI")
    both = "" if r["config"] == "single" else r["config"]
    spec = " ".join(t for t in (f"{r['vz_V']}V", r["tolerance"].replace(" ", ""), both) if t)
    descr = ", ".join(t for t in (
        "Zener diode", both, " ".join(t for t in (unit("vz_V", "V"), r["tolerance"]) if t), unit("ptot_mW", "mW"),
        f"{p['name']} ({package})") if t)
    fields = [("Manufacturer", "Nexperia"), ("MPN", r["mpn"]), ("Configuration", r["config"]),
              ("Vz", unit("vz_V", "V")), ("Tolerance", r["tolerance"]), ("Vz min", unit("vz_min_V", "V")),
              ("Vz max", unit("vz_max_V", "V")), ("Iz test", unit("iz_mA", "mA")), ("If max", unit("if_mA", "mA")),
              ("Ptot max", unit("ptot_mW", "mW")), ("Pzsm max", unit("pzsm_W", "W")), ("Pinout", r["pinout"]),
              ("Package", f"{p['name']} ({package})"), ("Qualification", r["qualification"])]
    prop = g.symbol_property
    return (f"\t(symbol {g.q(r['mpn'])}\n\t\t(extends {g.q(base)})\n"
            # reference and value where the base symbol has them, clear of its drawing
            + drawn[drawn.index('\t\t(property "Reference"'):drawn.index('\t\t(property "Footprint"')].replace(
                f'"Value" {g.q(base)}', f'"Value" {g.q(r["mpn"])}')
            + prop("Footprint", f"{LIB}:{footprint_name(r['package'], p)}", 0, 0)
            + prop("Datasheet", r["datasheet"], 0, 0) + prop("Description", descr, 0, 0) + prop("Spec", spec, 0, 0)
            + "".join(prop(k, v, 0, 0) for k, v in fields if v)
            + prop("ki_keywords", f"Zener diode Nexperia {p['name']}", 0, 0)
            + "\t)\n")


def library(r: dict, p: dict) -> str:
    """Symbol library of a part: by package family; the SOD parts by size, as there are so many."""
    if p.get("leaded"):
        return f"{LIB}_SOT"
    if p["name"].startswith("DFN"):
        return f"{LIB}_DFN"
    return f"{LIB}_{re.match(r'SOD(123|323|523|80)', r['package'])[0]}"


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
            base = symbol_name(pins)
            if base not in bases:
                bases[base] = base_symbol(base, pins)
            derived.append(part_symbol(r, base, bases[base], packages[r["package"]]))
        (folder / f"{lib}.kicad_sym").write_text(
            f"(kicad_symbol_lib\n\t(version {g.SYM_VERSION})\n\t(generator {g.q(g.GENERATOR)})\n"
            f'\t(generator_version "1.0")\n' + "".join(bases.values()) + "".join(derived) + ")\n", encoding="utf-8")
        print(f"{lib}: {len(derived)} Zener diodes, {len(bases)} base symbols")


def main() -> None:
    packages = json.loads((HERE / "data" / "packages.json").read_text(encoding="utf-8"))
    parts = read_parts()
    folder = HERE / "footprints" / f"{LIB}.pretty"
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob("*.kicad_mod"):
        old.unlink()
    todo = variants(packages, parts)
    for package in todo:
        p = packages[package]
        (folder / f"{footprint_name(package, p)}.kicad_mod").write_text(footprint(package, p), encoding="utf-8")
    symbols(packages, parts)
    print(f"{len(todo)} footprints")


if __name__ == "__main__":
    main()
