#!/usr/bin/env python3
"""Generate the Nexperia TVS diode symbols and footprints from data/.

    python parts/tvs/nexperia/generate.py

data/packages.json is in footprint coordinates (mm, x right, y down, origin at the package centre).
Two-pad packages have pad 1 on the left; on a unidirectional part that is the cathode.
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

LIB = "Nexperia_TVS"
MODELS = f"${{GIGALIB_DIR}}/{HERE.relative_to(REPO).as_posix()}/3dmodels/{LIB}.3dshapes"
SW = 0.12            # silk width


def footprint_name(package: str, p: dict, bi: bool) -> str:
    return f"D_{p['name']}{'_Bidirectional' if bi else ''}_Nexperia_{package}"


def variants(packages: dict, parts: list) -> list[tuple[str, bool]]:
    """(package, bidirectional) pairs that have parts."""
    used = {(r["package"], r["direction"] == "bi") for r in parts}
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
    ax, ay = 0.0, round((y0 + y1) / 2, 3)                  # anchor: inside the big pad
    xy = " ".join(f"(xy {g.f(x - ax)} {g.f(y - ay)})" for x, y in q["poly"])
    return (f"\t(pad {g.q(q['pin'])} smd custom (at {g.f(ax)} {g.f(ay)}) (size 0.2 0.2)\n"
            f"\t\t(layers \"F.Cu\" \"F.Mask\"){margin}\n"
            f"\t\t(options (clearance outline) (anchor rect))\n"
            f"\t\t(primitives (gr_poly (pts {xy}) (width 0) (fill yes))) (uuid {g.q(g.uid())}))\n")


def paste(r: list) -> str:
    x0, y0, x1, y1 = r
    w, h = x1 - x0, y1 - y0
    return (f"\t(pad \"\" smd roundrect (at {g.f((x0 + x1) / 2)} {g.f((y0 + y1) / 2)}) (size {g.f(w)} {g.f(h)})\n"
            f"\t\t(layers \"F.Paste\") (roundrect_rratio {min(0.05 / min(w, h), 0.25):.4g}) (uuid {g.q(g.uid())}))\n")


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
    polar = not bi and not package.startswith("SOT")
    mx = max(max(-r[0], r[2]) for r in metal)            # outermost copper, either side of the centre
    my = max(max(-r[1], r[3]) for r in metal)
    bar_x = mx + g.SILK_CLEAR + bar_w / 2                 # cathode bar, right against pad 1
    if package.startswith("SOT") or min(keep((i * x1, j * y1)) for i in (-1, 1) for j in (-1, 1)) < 0:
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
    silk = "".join(g.draw(g.clip_path([a], keep, min_len=0.04), "F.SilkS", sw) for a in arms)
    ring = [(bx0, by0), (bx1, by0), (bx1, by1), (bx0, by1)]
    fab = "".join(g.line(*a, *b, "F.Fab", g.FAB_W) for a, b in zip(ring, ring[1:] + ring[:1]))

    lands = (0, min(r[1] for r in metal), max(r[2] for r in metal), max(r[3] for r in metal))
    hull = [(bx0, by0, bx1, by1), (min(r[0] for r in metal),) + lands[1:]]    # between pads belongs to the part
    crt = g.draw(g.grown_outline(g.union_outline(hull), g.CRT_MARGIN, g.CRT_FILLET), "F.CrtYd", g.CRT_W)
    if package.startswith("SOT"):                          # pin 1 is a corner pad
        one = metal[0]
        silk += g.pin1_triangle(x0 - sw / 2 - 0.06, (one[1] + one[3]) / 2, 0.4)
    elif polar:                                            # cathode: bar beside pad 1, and on the body
        silk += g.line(-bar_x, -half, -bar_x, half, "F.SilkS", bar_w)
        bar = bx0 + 0.2 * bw
        fab += g.line(bar, by0, bar, by1, "F.Fab", g.FAB_W)

    size = max(0.2, min(0.8, round(0.2 * bw, 2)))
    ref = g.fp_text("user", "${REFERENCE}", 0, "F.Fab").replace(
        "(size 0.8 0.8) (thickness 0.12)", f"(size {size:g} {size:g}) (thickness {size * 0.15:g})")
    kind = "bidirectional " if bi else ""
    descr = f"Nexperia {package}, {p['name']}, {kind}TVS diode, Nexperia's recommended reflow footprint"
    return (f"(footprint {g.q(name)}\n\t(version {g.FP_VERSION})\n\t(generator {g.q(g.GENERATOR)})\n"
            f"\t(generator_version \"1.0\")\n\t(layer \"F.Cu\")\n\t(descr {g.q(descr)})\n"
            f"\t(tags {g.q('Nexperia TVS diode ' + p['name'])})\n\t(attr smd)\n"
            + g.fp_text("Reference", "REF**", min(top - 1.1, y0 - sw / 2 - 0.75), "F.SilkS") + g.fp_text("Value", name, bottom + 1.1, "F.Fab")
            + ref + fab + silk + crt
            + "".join(pad(q, p["mask"]) for q in p["pads"]) + "".join(paste(r) for r in p["paste"])
            + f"\t(model {g.q(f'{MODELS}/{name}.step')}\n"
              f"\t\t(offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))\n)\n")


# --------------------------------------------------------------- symbol --
def pin_map(pinout: str) -> dict[str, str]:
    return dict(t.split(":", 1) for t in pinout.split())


def symbol_name(bi: bool, pins: dict) -> str:
    groups: dict[str, list] = {}
    for n, does in pins.items():
        groups.setdefault(does, []).append(n)
    return f"D_TVS_{'Bi' if bi else 'Uni'}_" + "_".join(k + "-".join(v) for k, v in groups.items())


def base_symbol(name: str, bi: bool, pins: dict) -> str:
    """TVS diode, cathode on the left. Pads with the same function share one place, only the first shows."""
    def line(*pts, width=0.254):
        return ("\t\t\t(polyline (pts " + " ".join(f"(xy {g.f(x)} {g.f(y)})" for x, y in pts)
                + f")\n\t\t\t\t(stroke (width {width}) (type default)) (fill (type none)))\n")
    if bi:
        art = (line((-2.54, 1.27), (-2.54, -1.27), (0, 0), (-2.54, 1.27))
               + line((2.54, 1.27), (2.54, -1.27), (0, 0), (2.54, 1.27))
               + line((0.508, 1.27), (0, 1.27), (0, -1.27), (-0.508, -1.27)))
    else:
        art = (line((1.27, 1.27), (1.27, -1.27), (-1.27, 0), (1.27, 1.27))
               + line((-0.762, 1.27), (-1.27, 1.27), (-1.27, -1.27), (-1.778, -1.27))
               + line((1.27, 0), (-1.27, 0), width=0))
    left = "A1" if bi else "K"
    seen, pin_text = set(), ""
    for num, does in pins.items():
        x, turn = (-3.81, 0) if does == left else (3.81, 180)
        hide = " hide" if does in seen else ""
        seen.add(does)
        pin_text += (f"\t\t\t(pin passive line (at {g.f(x)} 0 {turn}) (length {g.f(1.27 if bi else 2.54)}){hide}\n"
                     f"\t\t\t\t(name {g.q(does)} (effects (font (size 1.27 1.27))))\n"
                     f"\t\t\t\t(number {g.q(num)} (effects (font (size 1.27 1.27))))\n\t\t\t)\n")
    what = f"{'Bidirectional' if bi else 'Unidirectional'} TVS diode"
    return (f"\t(symbol {g.q(name)}\n\t\t(pin_numbers hide)\n\t\t(pin_names (offset 1.016) hide)\n"
            f"\t\t(exclude_from_sim no) (in_bom yes) (on_board yes)\n"
            + shown("Reference", "D", 2.54) + shown("Value", name, -2.54)
            + g.symbol_property("Footprint", "", 0, 0) + g.symbol_property("Datasheet", "~", 0, 0)
            + g.symbol_property("Description", what, 0, 0)
            + g.symbol_property("ki_keywords", "TVS diode transient suppressor", 0, 0)
            + f"\t\t(symbol {g.q(name + '_0_1')}\n{art}\t\t)\n\t\t(symbol {g.q(name + '_1_1')}\n{pin_text}\t\t)\n\t)\n")


def shown(key: str, value: str, y: float) -> str:
    return (f"\t\t(property {g.q(key)} {g.q(value)}\n\t\t\t(at 0 {g.f(y)} 0)\n"
            f"\t\t\t(effects (font (size 1.27 1.27)))\n\t\t)\n")


def unit(value: str, suffix: str) -> str:
    return f"{value} {suffix}" if value else ""


def part_symbol(r: dict, base: str, p: dict) -> str:
    bi = r["direction"] == "bi"
    kind = "bidirectional" if bi else "unidirectional"
    spec = " ".join(t for t in (f"{r['vrwm_V']}V", f"{r['pppm_W']}W" if r["pppm_W"] else "", "Bi" if bi else "Uni") if t)
    descr = ", ".join(t for t in (
        f"TVS diode, {kind}", f"{r['vrwm_V']} V standoff", f"{r['pppm_W']} W (10/1000 us)" if r["pppm_W"] else "",
        f"{r['vcl_V']} V clamping at {r['ipp_A']} A" if r["vcl_V"] else "", f"{p['name']} ({r['package']})") if t)
    fields = [("Manufacturer", "Nexperia"), ("MPN", r["mpn"]), ("Direction", kind), ("Vrwm", unit(r["vrwm_V"], "V")),
              ("Vbr min", unit(r["vbr_min_V"], "V")), ("Vbr typ", unit(r["vbr_typ_V"], "V")),
              ("Vbr max", unit(r["vbr_max_V"], "V")), ("Vclamp max", unit(r["vcl_V"], "V")),
              ("Ipp 10/1000us", unit(r["ipp_A"], "A")), ("Ipp 8/20us", unit(r["ipp_8_20_A"], "A")),
              ("Ppp 10/1000us", unit(r["pppm_W"], "W")), ("ESD IEC61000-4-2", unit(r["vesd_kV"], "kV")),
              ("Ir max", unit(r["irm_uA"], "uA")), ("Tj max", unit(r["tj_max_C"], "C")), ("Pinout", r["pinout"]),
              ("Package", f"{p['name']} ({r['package']})"), ("Qualification", r["qualification"]),
              ("Status", "not checked")]
    prop = g.symbol_property
    return (f"\t(symbol {g.q(r['mpn'])}\n\t\t(extends {g.q(base)})\n"
            + shown("Reference", "D", 2.54) + shown("Value", r["mpn"], -2.54)
            + prop("Footprint", f"{LIB}:{footprint_name(r['package'], p, bi)}", 0, 0)
            + prop("Datasheet", r["datasheet"], 0, 0) + prop("Description", descr, 0, 0) + prop("Spec", spec, 0, 0)
            + "".join(prop(k, v, 0, 0) for k, v in fields if v)
            + prop("ki_keywords", f"TVS diode {kind} Nexperia {p['name']}", 0, 0)
            + "\t)\n")


def library(r: dict) -> str:
    """Symbol library of a part: by package family."""
    name = {"SOD1001-1": "SMA", "SOD1002-1": "SMB", "SOD1003-1": "SMC",
            "SOD123W": "CFP", "SOD128": "CFP", "SOD128FL-1": "CFP"}.get(r["package"], "DFN")
    return f"{LIB}_{name}"


def read_parts() -> list:
    with open(HERE / "data" / "parts.csv", encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def symbols(packages: dict, parts: list) -> None:
    folder = HERE / "symbols"
    folder.mkdir(exist_ok=True)
    for old in folder.glob("*.kicad_sym"):
        old.unlink()
    for lib in sorted({library(r) for r in parts}):
        bases, derived = {}, []
        for r in parts:
            if library(r) != lib:
                continue
            bi, pins = r["direction"] == "bi", pin_map(r["pinout"])
            base = symbol_name(bi, pins)
            if base not in bases:
                bases[base] = base_symbol(base, bi, pins)
            derived.append(part_symbol(r, base, packages[r["package"]]))
        (folder / f"{lib}.kicad_sym").write_text(
            f"(kicad_symbol_lib\n\t(version {g.SYM_VERSION})\n\t(generator {g.q(g.GENERATOR)})\n"
            f'\t(generator_version "1.0")\n' + "".join(bases.values()) + "".join(derived) + ")\n", encoding="utf-8")
        print(f"{lib}: {len(derived)} TVS diodes, {len(bases)} base symbols")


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
