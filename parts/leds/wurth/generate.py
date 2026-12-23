#!/usr/bin/env python3
"""Generate the KiCad libraries for Würth Elektronik WL-SMCC / WL-SMCW chip LEDs.

Reads data/leds.csv (one row per order code) and data/packages.toml, and writes,
next to this file:

    symbols/Wurth_LED.kicad_sym           one symbol per order code
    footprints/Wurth_LEDs.pretty/         one footprint per size and colour
    data/generated/solder.json            input for make_models.py

The colours of a size share their copper; they get a footprint each because
each has its own 3D model.

Python 3.11+, standard library only.

    python parts/leds/wurth/generate.py
"""
from __future__ import annotations

import argparse
import re
import csv
import sys
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(REPO))
from common import kicad as g  # noqa: E402

MODEL_ROOT = f"${{GIGALIB_DIR}}/{HERE.relative_to(REPO).as_posix()}/3dmodels"
LIB_FP = "Wurth_LEDs"
BASE = "D_Wurth_LED"
DATASHEET = "https://www.we-online.com/components/products/datasheet/{}.pdf"


def load(data_dir: Path) -> tuple[dict, list[dict]]:
    packages = tomllib.loads((data_dir / "packages.toml").read_text())["packages"]
    with (data_dir / "leds.csv").open(newline="") as fh:
        parts = list(csv.DictReader(fh))
    return packages, parts


def footprint_name(size: str, colour: str) -> str:
    return f"D_Wurth_{size}_{colour.replace(' ', '')}"


def size_text(p: dict) -> str:
    return f"{g.num(p['body_l'], 1)}x{g.num(p['body_w'], 1)}x{g.num(p['height'], 1)}"


# ------------------------------------------------------------------ symbols --
def base_symbol() -> str:
    """KiCad's LED_Small: pin 1 = K (left), pin 2 = A, as in Würth's schematic."""
    P = g.symbol_property

    def poly(*pts, width=0.254):
        xy = " ".join(f"(xy {g.f(x)} {g.f(y)})" for x, y in pts)
        return f"\t\t\t(polyline (pts {xy})\n\t\t\t\t(stroke (width {g.f(width)}) (type default)) (fill (type none)))\n"

    def pin(name, num, x, rot):
        return (f"\t\t\t(pin passive line (at {g.f(x)} 0 {rot}) (length 1.27)\n"
                f'\t\t\t\t(name {g.q(name)} (effects (font (size 1.27 1.27))))\n'
                f'\t\t\t\t(number {g.q(num)} (effects (font (size 1.27 1.27)))))\n')

    arrow = lambda x: (poly((x, 1.27), (x - 1.016, 2.286), width=0.15)
                       + poly((x - 1.016, 1.778), (x - 1.016, 2.286), (x - 0.508, 2.286), width=0.15))
    return (
        f"\t(symbol {g.q(BASE)}\n"
        "\t\t(pin_numbers hide)\n\t\t(pin_names (offset 0.254) hide)\n"
        "\t\t(exclude_from_sim no) (in_bom yes) (on_board yes)\n"
        + P("Reference", "D", 0, 3.81, hidden=False)
        + P("Value", BASE, 0, -2.54, hidden=False)
        + P("Footprint", "", 0, 0) + P("Datasheet", "~", 0, 0)
        + P("Description", "Würth Elektronik chip LED, generic", 0, 0)
        + P("Spec", "", 0, -4.445, hidden=False)
        + P("ki_keywords", "D LED diode Wurth", 0, 0)
        + P("ki_fp_filters", "D_Wurth_*", 0, 0)
        + f"\t\t(symbol {g.q(BASE + '_0_1')}\n"
        + poly((-0.762, -1.016), (-0.762, 1.016))
        + poly((0.762, -1.016), (-0.762, 0), (0.762, 1.016), (0.762, -1.016))
        + poly((-1.27, 0), (1.27, 0), width=0)
        + arrow(0) + arrow(1.27)
        + "\t\t)\n"
        + f"\t\t(symbol {g.q(BASE + '_1_1')}\n"
        + pin("K", "1", -2.54, 0) + pin("A", "2", 2.54, 180)
        + "\t\t)\n\t)\n"
    )


def part_symbol(r: dict, p: dict) -> str:
    P = g.symbol_property
    spec = f"{r['colour']} {r['dom_nm']}nm {r['iv_typ_mcd']}mcd"
    desc = (f"{r['colour']} LED {r['size']}, {r['dom_nm']} nm, {r['iv_typ_mcd']} mcd typ at 20 mA, "
            f"Vf {r['vf_typ_V']} V, {r['series']} water clear, {size_text(p)} mm")
    fields = [("Manufacturer", "Würth Elektronik"), ("MPN", r["mpn"]), ("Series", r["series"]),
              ("Colour", r["colour"]), ("Dominant wavelength", f"{r['dom_nm']} nm"),
              ("Peak wavelength", f"{r['peak_nm']} nm"), ("Spectral bandwidth", f"{r['bandwidth_nm']} nm"),
              ("Luminous intensity", f"{r['iv_typ_mcd']} mcd typ, {r['iv_min_mcd']} mcd min (20 mA)"),
              ("Forward voltage", f"{r['vf_typ_V']} V typ, {r['vf_max_V']} V max (20 mA)"),
              ("Forward current max", f"{r['if_max_mA']} mA"), ("Peak current max", f"{r['if_peak_mA']} mA (1/10 duty, 1 kHz)"),
              ("Reverse voltage max", r["vr_V"] and f"{r['vr_V']} V"), ("Power max", f"{r['p_max_mW']} mW"),
              ("Viewing angle", f"{r['angle_deg']} deg"), ("ESD (HBM)", f"{r['esd_V']} V"),
              ("Chip", r["chip"]), ("Case", f"{r['size']} ({p['case_metric']})"),
              ("Operating temperature", "-40 to +85 C")]
    return (
        f"\t(symbol {g.q(r['mpn'])}\n\t\t(extends {g.q(BASE)})\n"
        + P("Reference", "D", 0, 3.81, hidden=False)
        + P("Value", r["mpn"], 0, -2.54, hidden=False)
        + P("Footprint", f"{LIB_FP}:{footprint_name(r['size'], r['colour'])}", 0, 0)
        + P("Datasheet", DATASHEET.format(r["mpn"]), 0, 0)
        + P("Description", desc, 0, 0)
        + P("Spec", spec, 0, -4.445, hidden=False)
        + "".join(P(k, v, 0, 0) for k, v in fields if v)
        + P("ki_keywords", f"D LED diode Wurth {r['colour']} {r['size']} {r['series']}", 0, 0)
        + "\t)\n"
    )


# --------------------------------------------------------------- footprints --
INSIDE_MARK_FROM = 2.0   # body length, mm: 0805 and up are marked between the pads
DOT_D = 0.3              # cathode dot diameter on the smaller sizes, mm


def silk_triangle(a: tuple, b: tuple, c: tuple, width: float) -> str:
    pts = " ".join(f"(xy {g.f(x)} {g.f(y)})" for x, y in (a, b, c))
    return (f"\t(fp_poly (pts {pts})\n"
            f"\t\t(stroke (width {g.f(width)}) (type solid)) (fill solid) (layer \"F.SilkS\") (uuid {g.q(g.uid())}))\n")


def silk_dot(x: float, y: float, d: float) -> str:
    w = d / 2                                            # stroke and radius add up to d
    return (f"\t(fp_circle (center {g.f(x)} {g.f(y)}) (end {g.f(x + d / 4)} {g.f(y)})\n"
            f"\t\t(stroke (width {g.f(w)}) (type solid)) (fill solid) (layer \"F.SilkS\") (uuid {g.q(g.uid())}))\n")


def footprint(size: str, colour: str, p: dict, model_dir: str) -> str:
    """Polar two-pad chip in the library's "wrap" style; pin 1 (cathode) marked."""
    name = footprint_name(size, colour)
    g.uid_scope(name)
    px = p["pad_span"] / 2 - p["pad_l"] / 2
    hx, hy = p["body_l"] / 2, p["body_w"] / 2
    pk = g.Package(name=size, body_l=p["body_l"], body_w=p["body_w"], height=p["height"],
                   pad_span=p["pad_span"], pad_l=p["pad_l"], pad_w=p["pad_w"], manufacturer="Wurth",
                   pads=tuple({"num": n, "x": x, "y": 0.0, "w": p["pad_l"], "h": p["pad_w"]}
                              for n, x in (("1", -px), ("2", px))))
    # the library's "wrap" style, which is symmetric; the cathode mark is added
    # afterwards so that it has no say in the courtyard
    sw = g.silk_width(pk)
    graphics, cy = g.multi_wrap_graphics(pk, pin1=False)
    if p["body_l"] >= INSIDE_MARK_FROM:
        # no silk outline on these, only a filled arrow between the pads,
        # centred and pointing at the cathode
        graphics = re.sub(r'\t\(fp_(?:line|arc) [^\n]*\n[^\n]*\(layer "F\.SilkS"\)[^\n]*\n', "", graphics)
        x = px - p["pad_l"] / 2 - g.SILK_CLEAR - 0.1         # half length of the arrow
        h = 0.6 * hy
        graphics += silk_triangle((-x, 0), (x, -h), (x, h), 0.1)
    else:
        # dot left of pad 1, just outside the courtyard
        x = px + p["pad_l"] / 2 + g.CRT_MARGIN + DOT_D / 2 + 0.05
        graphics += silk_dot(-x, 0, DOT_D)
    ratio = 0.126
    pad_txt = "".join(
        f"\t(pad \"{n}\" smd roundrect (at {g.f(x)} 0) (size {g.f(p['pad_l'])} {g.f(p['pad_w'])})\n"
        f"\t\t(layers \"F.Cu\" \"F.Paste\" \"F.Mask\") (roundrect_rratio {ratio}) (uuid {g.q(g.uid())}))\n"
        for n, x in (("1", -px), ("2", px)))
    txt_y = cy + (0.8 if cy < 1.5 else 1.0)
    descr = f"Würth Elektronik {colour} chip LED {size}, {size_text(p)} mm body, recommended land pattern, pin 1 = cathode"
    return (
        f"(footprint {g.q(name)}\n"
        f"\t(version {g.FP_VERSION})\n\t(generator {g.q(g.GENERATOR)})\n\t(generator_version \"1.0\")\n"
        f"\t(layer \"F.Cu\")\n"
        f"\t(descr {g.q(descr)})\n"
        f"\t(tags {g.q(f'LED diode Wurth {size} {colour}')})\n"
        f"\t(attr smd)\n"
        + g.fp_text("Reference", "REF**", -txt_y, "F.SilkS")
        + g.fp_text("Value", name, txt_y, "F.Fab")
        + (g.fp_text("user", "${REFERENCE}", 0, "F.Fab") if p["body_l"] >= 2.0 else "")
        + graphics + pad_txt
        + f"\t(model {g.q(model_dir.rstrip('/') + '/' + name + '.step')}\n"
          f"\t\t(offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))\n"
        + ")\n"
    )


# --------------------------------------------------------------------- main --
def main() -> None:
    ap = argparse.ArgumentParser(description="Generate the Würth chip LED KiCad libraries.")
    ap.add_argument("--out", type=Path, default=HERE, help="write symbols/ and footprints/ here instead")
    ap.add_argument("--3d-path", dest="model_root", default=MODEL_ROOT,
                    help="model folder written into the footprints")
    args = ap.parse_args()

    packages, parts = load(HERE / "data")
    mpns = [r["mpn"] for r in parts]
    if len(set(mpns)) != len(mpns):
        raise SystemExit("duplicate part numbers")

    symdir = args.out / "symbols"
    fpdir = args.out / "footprints" / f"{LIB_FP}.pretty"
    gen = args.out / "data" / "generated"
    for d in (symdir, fpdir, gen):
        d.mkdir(parents=True, exist_ok=True)
    for old in [*symdir.glob("*.kicad_sym"), *fpdir.glob("*.kicad_mod")]:
        old.unlink()

    body = base_symbol() + "".join(part_symbol(r, packages[r["size"]]) for r in parts)
    (symdir / "Wurth_LED.kicad_sym").write_text(
        f"(kicad_symbol_lib\n\t(version {g.SYM_VERSION})\n\t(generator {g.q(g.GENERATOR)})\n"
        f'\t(generator_version "1.0")\n{body})\n')

    mdir = f"{args.model_root.rstrip('/')}/{LIB_FP}.3dshapes"
    names = []
    for r in parts:
        p = packages[r["size"]]
        name = footprint_name(r["size"], r["colour"])
        (fpdir / f"{name}.kicad_mod").write_text(
            g.with_solder(footprint(r["size"], r["colour"], p, mdir), mdir, 0.8 * p["pcb_h"]))
        names.append(name)
    g.write_solder_manifest(gen / "solder.json", names)
    print(f"{len(parts)} LEDs, {len(names)} footprints")


if __name__ == "__main__":
    main()
