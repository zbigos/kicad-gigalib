#!/usr/bin/env python3
"""Generate the KiCad library for the 6-digit 14-segment LED display.

Reads data/displays.toml and writes, next to this file:

    symbols/Generic_Displays.kicad_sym
    footprints/Generic_Displays.pretty/

Python 3.11+, standard library only.

    python parts/displays/generic/generate.py
"""
from __future__ import annotations

import argparse
import sys
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(REPO))
from common import kicad as g  # noqa: E402

MODEL_ROOT = f"${{GIGALIB_DIR}}/{HERE.relative_to(REPO).as_posix()}/3dmodels"
LIB = "Generic_Displays"
BASE = "DS_Generic_14Seg_6Digit_CC"
DATASHEET = ("https://github.com/zbigos/kicad-gigalib/blob/master/"
             "parts/displays/generic/datasheets/6digit-14segment.png")
FONT = "(effects (font (size 1.27 1.27)))"
HALF_W = 10.16        # symbol body half width
SILK, SILK_OUT = 0.12, 0.11


def pin_positions(pins: dict) -> dict[int, tuple[float, float]]:
    """Pin number -> footprint position. 1..11 run left to right along the bottom,
    12..22 right to left along the top."""
    half = pins["count"] // 2
    x0, y = -(half - 1) * pins["pitch"] / 2, pins["row_spacing"] / 2
    out = {n: (x0 + (n - 1) * pins["pitch"], y) for n in range(1, half + 1)}
    out |= {n: (-x0 - (n - half - 1) * pins["pitch"], -y) for n in range(half + 1, 2 * half + 1)}
    return out


def symbol(meta: dict) -> str:
    """One box: segment (anode) pins on the left, digit (cathode) pins on the right."""
    P, part, pinout = g.symbol_property, meta["part"], meta["pinout"]
    name, segs, digs = part["name"], pinout["segments"], pinout["digits"]
    top = 2.54 * (len(segs) // 2)
    bottom = top - 2.54 * (len(segs) - 1)
    pins = ""
    for names, x, angle in ((segs, -HALF_W - 2.54, 0), (digs, HALF_W + 2.54, 180)):
        for i, (label, number) in enumerate(names.items()):
            pins += (f"\t\t\t(pin passive line (at {g.f(x)} {g.f(top - 2.54 * i)} {angle}) (length 2.54)\n"
                     f'\t\t\t\t(name "{label}" {FONT})\n\t\t\t\t(number "{number}" {FONT}))\n')
    for number in pinout["nc"]:
        pins += (f"\t\t\t(pin no_connect line (at {g.f(HALF_W)} {g.f(bottom)} 180) (length 2.54) hide\n"
                 f'\t\t\t\t(name "NC" {FONT})\n\t\t\t\t(number "{number}" {FONT}))\n')
    body = (f"\t\t\t(rectangle (start {g.f(-HALF_W)} {g.f(top + 2.54)}) (end {g.f(HALF_W)} {g.f(bottom - 2.54)})\n"
            "\t\t\t\t(stroke (width 0.254) (type default)) (fill (type background)))\n")
    ref_y, value_y = top + 6.35, top + 4.445
    def shown(value: str, footprint: str) -> str:
        """The three fields a part repeats from its base symbol."""
        return (P("Reference", "DS", 0, ref_y, hidden=False)
                + P("Value", value, 0, value_y, hidden=False)
                + P("Footprint", footprint, 0, 0))

    fields = (shown(BASE, "")
              + P("Datasheet", DATASHEET, 0, 0)
              + P("Description", "6-digit 14-segment LED display with decimal points, common cathode, "
                                 "10 mm digits, through hole", 0, 0)
              + P("Spec", part["spec"], 0, bottom - 4.445, hidden=False)
              + P("Digits", str(len(digs)), 0, 0)
              + P("Segments", "14 + DP", 0, 0)
              + P("Common", "Cathode", 0, 0)
              + P("Digit height", f"{g.num(meta['digits']['height'])} mm", 0, 0)
              + P("Size", "49x15x8 mm", 0, 0)
              + P("ki_keywords", "LED display alphanumeric 14 segment starburst multiplexed", 0, 0)
              + P("ki_fp_filters", "Display_6Digit_14Seg_*", 0, 0))
    extra = fields[fields.index('\t\t(property "Datasheet"'):]
    return (f"\t(symbol {g.q(BASE)}\n\t\t(exclude_from_sim no) (in_bom yes) (on_board yes)\n{fields}"
            f"\t\t(symbol {g.q(BASE + '_0_1')}\n{body}\t\t)\n"
            f"\t\t(symbol {g.q(BASE + '_1_1')}\n{pins}\t\t)\n\t)\n"
            f"\t(symbol {g.q(name)}\n\t\t(extends {g.q(BASE)})\n"
            f"{shown(name, f'{LIB}:' + part['footprint'])}{extra}\t)\n")


def outline(hx: float, hy: float, layer: str, width: float) -> str:
    """A rectangle of four lines centred on the origin."""
    pts = ((-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy), (-hx, -hy))
    return "".join(g.line(*a, *b, layer, width) for a, b in zip(pts, pts[1:]))


def footprint(meta: dict, model_dir: str) -> str:
    """Two rows of through-hole pads under the body."""
    name, body, pins = meta["part"]["footprint"], meta["body"], meta["pins"]
    hx, hy = body["length"] / 2, body["width"] / 2
    g.uid_scope(name)
    silk_x, silk_y = hx + SILK_OUT, hy + SILK_OUT
    out = (
        f"(footprint {g.q(name)}\n\t(version {g.FP_VERSION})\n\t(generator {g.q(g.GENERATOR)})\n"
        '\t(layer "F.Cu")\n'
        f"\t(descr {g.q('6-digit 14-segment LED display, 49 x 15 mm, 2 x 11 pins at 2.54 mm, rows 12 mm apart')})\n"
        f"\t(tags {g.q('LED display 14 segment alphanumeric 6 digit')})\n"
        "\t(attr through_hole)\n"
        + g.fp_text("Reference", "REF**", -(hy + 1.3), "F.SilkS")
        + g.fp_text("Value", name, hy + 1.3, "F.Fab")
        + outline(hx, hy, "F.Fab", g.FAB_W)
        + outline(silk_x, silk_y, "F.SilkS", SILK)
        + g.pin1_triangle(-silk_x - 0.3, pins["row_spacing"] / 2, 1.2)
        + outline(hx + g.CRT_MARGIN, hy + g.CRT_MARGIN, "F.CrtYd", g.CRT_W)
        + g.fp_text("user", "${REFERENCE}", 0, "F.Fab")
    )
    for n, (x, y) in sorted(pin_positions(pins).items()):
        shape = "rect" if n == 1 else "circle"
        out += (f"\t(pad \"{n}\" thru_hole {shape} (at {g.f(x)} {g.f(y)}) "
                f"(size {g.f(pins['pad'])} {g.f(pins['pad'])}) (drill {g.f(pins['drill'])})\n"
                f'\t\t(layers "*.Cu" "*.Mask") (uuid {g.q(g.uid())}))\n')
    return out + (f"\t(model {g.q(model_dir + '/' + name + '.step')}\n"
                  "\t\t(offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))\n)\n")


def main() -> None:
    """Write the symbol library and the footprint."""
    ap = argparse.ArgumentParser(description="Generate the generic display library.")
    ap.add_argument("--out", type=Path, default=HERE, help="write symbols/ and footprints/ here instead")
    ap.add_argument("--3d-path", dest="model_root", default=MODEL_ROOT,
                    help="model folder written into the footprints")
    args = ap.parse_args()
    meta = tomllib.loads((HERE / "data" / "displays.toml").read_text(encoding="utf-8"))
    fpdir = args.out / "footprints" / f"{LIB}.pretty"
    for d in (args.out / "symbols", fpdir):
        d.mkdir(parents=True, exist_ok=True)
    (args.out / "symbols" / f"{LIB}.kicad_sym").write_text(
        f"(kicad_symbol_lib\n\t(version {g.SYM_VERSION})\n\t(generator {g.q(g.GENERATOR)})\n"
        f'\t(generator_version "1.0")\n{symbol(meta)})\n', encoding="utf-8")
    mdir = f"{args.model_root.rstrip('/')}/{LIB}.3dshapes"
    (fpdir / f"{meta['part']['footprint']}.kicad_mod").write_text(footprint(meta, mdir), encoding="utf-8")
    print("1 display, 1 footprint")


if __name__ == "__main__":
    main()
