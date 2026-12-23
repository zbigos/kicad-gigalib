#!/usr/bin/env python3
"""Generate the KiCad libraries for Wuerth WA-SMST and WA-SMSA SMT spacers.

Reads data/spacers.csv (order codes) and data/geometry.toml (dimensions and
lands) and writes symbols/, footprints/ and data/generated/models.json.

    python parts/spacers/wurth/generate.py
"""
from __future__ import annotations

import csv
import json
import math
import sys
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(REPO))
from common import kicad as g  # noqa: E402

LIB_FP = "Wurth_Spacers"
BASE = "H_Wurth"
MODEL_DIR = f"${{GIGALIB_DIR}}/{HERE.relative_to(REPO).as_posix()}/3dmodels/{LIB_FP}.3dshapes"
DATASHEET = "https://www.we-online.com/components/products/datasheet/{}.pdf"
PACKING = {"R": "tape and reel, polyimide tape with flap", "RX": "tape and reel, no polyimide tape"}


def size_key(geo: dict) -> str:
    return geo.get("thread") or f"D{g.num(geo['hole'])}"


def fp_name(geo: dict, length: float) -> str:
    return f"Spacer_Wurth_{size_key(geo)}_L{g.num(length)}"


def sector(r_in: float, r_out: float, a0: float, a1: float, web: float, at) -> str:
    """Polygon (relative to `at`) of a ring sector; the straight ends are kept
    web/2 from the rays at a0 and a1, so neighbours leave a gap of `web`."""
    def arc(r, start, end):
        d = math.asin(web / 2 / r) if web else 0.0
        s, e = math.radians(start) + d, math.radians(end) - d
        if start > end:
            s, e = math.radians(start) - d, math.radians(end) + d
        return [(r * math.cos(s + (e - s) * i / 48), r * math.sin(s + (e - s) * i / 48)) for i in range(49)]
    pts = arc(r_out, a0, a1) + arc(r_in, a1, a0)
    return " ".join(f"(xy {g.f(x - at[0])} {g.f(y - at[1])})" for x, y in pts)


def custom_pad(num: str, r_in: float, r_out: float, mid: float, sectors, web: float, layers: str) -> str:
    rm, size = (r_in + r_out) / 2, (r_out - r_in) / 2
    a = math.radians(mid)
    at = (round(rm * math.cos(a), 4), round(rm * math.sin(a), 4))
    polys = "".join(f"\t\t\t(gr_poly (pts {sector(r_in, r_out, a0, a1, web, at)}) (width 0) (fill yes))\n"
                    for a0, a1 in sectors)
    return (f'\t(pad "{num}" smd custom (at {g.f(at[0])} {g.f(at[1])}) (size {g.f(size)} {g.f(size)}) '
            f"(layers {layers})\n\t\t(options (clearance outline) (anchor circle))\n"
            f"\t\t(primitives\n{polys}\t\t)\n\t\t(uuid {g.q(g.uid())}))\n")


def ring(r: float, layer: str, width: float) -> str:
    """Full circle as four arcs."""
    out = ""
    for k in range(4):
        pts = [(r * math.cos(math.radians(a)), r * math.sin(math.radians(a))) for a in (90 * k, 90 * k + 45, 90 * k + 90)]
        s, m, e = (f"{g.f(x)} {g.f(y)}" for x, y in pts)
        out += (f"\t(fp_arc (start {s}) (mid {m}) (end {e})\n\t\t(stroke (width {g.f(width)}) (type solid)) "
                f"(layer {g.q(layer)}) (uuid {g.q(g.uid())}))\n")
    return out


def footprint(geo: dict, length: float, vendor: str = "") -> str:
    name = fp_name(geo, length)
    g.uid_scope(name)
    pad_r, silk_w = geo["pad"] / 2, 0.12
    silk_r = pad_r + g.SILK_CLEAR + silk_w / 2
    crt_r = max(pad_r + g.CRT_MARGIN, silk_r + silk_w / 2 + 0.01)
    what = f"{geo['thread']} thread" if "thread" in geo else f"{g.num(geo['hole'])} mm through hole"
    out = (f"(footprint {g.q(name)}\n\t(version {g.FP_VERSION})\n\t(generator {g.q(g.GENERATOR)})\n"
           f'\t(layer "F.Cu")\n'
           f"\t(descr {g.q(f'Wuerth SMT spacer, {what}, length {g.num(length)} mm, OD {g.num(geo[chr(111) + chr(100)])} mm')})\n"
           f'\t(tags "Wurth WA-SMST WA-SMSA spacer standoff")\n'
           + g.fp_text("Reference", "REF**", -(crt_r + 1), "F.SilkS")
           + g.fp_text("Value", name, crt_r + 1, "F.Fab")
           + "\t(attr smd)\n"
           + ring(geo["od"] / 2, "F.Fab", g.FAB_W) + ring(silk_r, "F.SilkS", silk_w)
           + ring(crt_r, "F.CrtYd", g.CRT_W))
    d = g.f(geo["npth"])
    out += (f'\t(pad "" np_thru_hole circle (at 0 0) (size {d} {d}) (drill {d}) '
            f'(layers "*.Cu" "*.Mask") (uuid {g.q(g.uid())}))\n')
    out += custom_pad("1", geo["npth"] / 2, pad_r, 90, [(0, 180), (180, 360)], 0.0, '"F.Cu" "F.Mask"')
    for k in range(4):
        out += custom_pad("", geo["paste_in"] / 2, geo["paste_out"] / 2, 45 + 90 * k,
                          [(90 * k, 90 * k + 90)], geo["web"], '"F.Paste"')
    model = f"wurth/{vendor}" if vendor else f"{name}.step"
    out += (f"\t(model {g.q(f'{MODEL_DIR}/{model}')}\n"
            "\t\t(offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))\n)\n")
    return out


def base_symbol() -> str:
    P = g.symbol_property
    return (
        f"\t(symbol {g.q(BASE)}\n\t\t(pin_numbers hide)\n\t\t(pin_names (offset 1.016) hide)\n"
        "\t\t(exclude_from_sim yes) (in_bom yes) (on_board yes)\n"
        + P("Reference", "H", 0, 6.35, hidden=False) + P("Value", BASE, 0, 4.445, hidden=False)
        + P("Footprint", "", 0, 0) + P("Datasheet", "~", 0, 0)
        + P("Description", "Wuerth SMT spacer, generic", 0, 0)
        + P("Spec", "", 0, -2.54, hidden=False)
        + P("ki_keywords", "spacer standoff mounting Wurth", 0, 0) + P("ki_fp_filters", "Spacer_Wurth_*", 0, 0)
        + f"\t\t(symbol {g.q(BASE + '_0_1')}\n\t\t\t(circle (center 0 1.27) (radius 1.27)\n"
        "\t\t\t\t(stroke (width 1.27) (type default)) (fill (type none)))\n\t\t)\n"
        f"\t\t(symbol {g.q(BASE + '_1_1')}\n\t\t\t(pin passive line (at 0 -2.54 90) (length 2.54)\n"
        '\t\t\t\t(name "1" (effects (font (size 1.27 1.27))))\n'
        '\t\t\t\t(number "1" (effects (font (size 1.27 1.27)))))\n\t\t)\n\t)\n')


def part_symbol(row: dict, geo: dict) -> str:
    P = g.symbol_property
    mpn, length = row["order_code"], float(row["L_mm"])
    thread = geo.get("thread", "")
    hole = "" if thread else f"{g.num(geo['hole'])} mm"
    spec = f"{thread or 'D' + g.num(geo['hole'])} L{g.num(length)}"
    packing = PACKING["RX" if mpn.endswith("RX") else "R"]
    aec = "automotive" if row["series"] == "WA-SMSA" else ""
    desc = (f"SMT steel spacer, {thread + ' internal thread' if thread else hole + ' through hole'}, "
            f"L {g.num(length)} mm, OD {g.num(geo['od'])} mm, {row['series']}" + (f", {aec}" if aec else ""))
    fields = [("Manufacturer", "Wurth Elektronik"), ("MPN", mpn), ("Series", row["series"]),
              ("Length", f"{g.num(length)} mm"), ("Thread", thread), ("Hole", hole),
              ("Outer diameter", f"{g.num(geo['od'])} mm"), ("Material", "steel, tin plated"),
              ("Packaging", packing), ("Status", row["status"])]
    return (f"\t(symbol {g.q(mpn)}\n\t\t(extends {g.q(BASE)})\n"
            + P("Reference", "H", 0, 6.35, hidden=False) + P("Value", mpn, 0, 4.445, hidden=False)
            + P("Footprint", f"{LIB_FP}:{fp_name(geo, length)}", 0, 0)
            + P("Datasheet", DATASHEET.format(mpn), 0, 0) + P("Description", desc, 0, 0)
            + P("Spec", spec, 0, -2.54, hidden=False)
            + "".join(P(k, v, 0, 0) for k, v in fields if v)
            + P("ki_keywords", f"spacer standoff mounting Wurth {row['series']} {aec}".strip(), 0, 0)
            + "\t)\n")


def main() -> None:
    geos = tomllib.loads((HERE / "data" / "geometry.toml").read_text())
    rows = list(csv.DictReader((HERE / "data" / "spacers.csv").open()))
    if len({r["order_code"] for r in rows}) != len(rows):
        raise SystemExit("duplicate order codes")
    symdir, fpdir = HERE / "symbols", HERE / "footprints" / f"{LIB_FP}.pretty"
    gen = HERE / "data" / "generated"
    for d in (symdir, fpdir, gen):
        d.mkdir(parents=True, exist_ok=True)
    for old in [*symdir.glob("*.kicad_sym"), *fpdir.glob("*.kicad_mod")]:
        old.unlink()
    vendor = json.loads((HERE / "data" / "wurth_models.json").read_text())
    libs: dict[str, str] = {}
    models = {}
    done: set[str] = set()
    for row in rows:
        geo = geos["g" + row["order_code"].rstrip("RX")[-3:]]
        length = float(row["L_mm"])
        libs[row["series"]] = libs.get(row["series"], "") + part_symbol(row, geo)
        name = fp_name(geo, length)
        if name not in done:
            done.add(name)
            (fpdir / f"{name}.kicad_mod").write_text(footprint(geo, length, vendor.get(name, "")))
        if name not in vendor:                       # no Wuerth model: draw one
            models[name] = {"od": geo["od"], "spigot": geo["spigot"], "depth": geos["spigot_depth"],
                            "bore": geo.get("minor", geo.get("hole")), "L": length}
    for series, body in libs.items():
        (symdir / f"Wurth_{series.replace('-', '_')}.kicad_sym").write_text(
            f"(kicad_symbol_lib\n\t(version {g.SYM_VERSION})\n\t(generator {g.q(g.GENERATOR)})\n"
            f'\t(generator_version "1.0")\n{base_symbol()}{body})\n')
    (gen / "models.json").write_text(json.dumps(dict(sorted(models.items())), indent=1) + "\n")
    print(f"{len(rows)} spacers in {len(libs)} symbol libraries, {len(done)} footprints")


if __name__ == "__main__":
    main()
