#!/usr/bin/env python3
"""Generate the KiCad library for the C&K PTS810 tactile switches.

Reads data/pts810.toml and writes, next to this file:

    symbols/CK_Switches.kicad_sym      one symbol per orderable part number
    footprints/CK_Switches.pretty/     one footprint, shared by all of them

Python 3.11+, standard library only.

    python parts/switches/ck/generate.py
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
LIB, BASE, FP = "CK_Switches", "SW_CK", "SW_CK_PTS810"
REF_Y, VALUE_Y, SPEC_Y = 5.08, -2.54, -4.445
FONT = "(effects (font (size 1.27 1.27)))"


def base_symbol() -> str:
    """The shape of KiCad's Switch:SW_Push."""
    P = g.symbol_property
    line = "(stroke (width 0) (type default)) (fill (type none))"
    body = "".join(
        f"\t\t\t(circle (center {x} 0) (radius 0.508) {line})\n" for x in (-2.032, 2.032)
    ) + (f"\t\t\t(polyline (pts (xy 2.54 1.27) (xy -2.54 1.27)) {line})\n"
         f"\t\t\t(polyline (pts (xy 0 1.27) (xy 0 3.048)) {line})\n")
    pins = "".join(
        f"\t\t\t(pin passive line (at {x} 0 {a}) (length 2.54)\n"
        f'\t\t\t\t(name "{n}" {FONT})\n\t\t\t\t(number "{n}" {FONT}))\n'
        for n, x, a in ((1, -5.08, 0), (2, 5.08, 180)))
    return (
        f"\t(symbol {g.q(BASE)}\n\t\t(pin_numbers hide)\n\t\t(pin_names (offset 1.016) hide)\n"
        "\t\t(exclude_from_sim no) (in_bom yes) (on_board yes)\n"
        + P("Reference", "SW", 0, REF_Y, hidden=False)
        + P("Value", BASE, 0, VALUE_Y, hidden=False)
        + P("Footprint", "", 0, 0) + P("Datasheet", "~", 0, 0)
        + P("Description", "C&K tactile switch, generic", 0, 0)
        + P("Spec", "", 0, SPEC_Y, hidden=False)
        + P("ki_keywords", "switch tactile button pushbutton SPST C&K", 0, 0)
        + P("ki_fp_filters", "SW_CK_*", 0, 0)
        + f"\t\t(symbol {g.q(BASE + '_0_1')}\n{body}\t\t)\n"
        + f"\t\t(symbol {g.q(BASE + '_1_1')}\n{pins}\t\t)\n\t)\n"
    )


def part_symbol(p: dict, meta: dict) -> str:
    P = g.symbol_property
    c = meta["common"]
    name = f"PTS810SJ{p['code']}250SMTRLFS"
    mpn = f"PTS810 SJ{p['code']} 250 SMTR LFS"
    force = g.num(p["force"], 1)
    spec = f"{force}N {g.num(c['height'])}mm"
    fields = [
        ("Manufacturer", "C&K"), ("MPN", mpn), ("Littelfuse part number", p["littelfuse"]),
        ("Operating force", f"{force} N"), ("Force tolerance", f"+/- {g.num(p['force_tol'])} N"),
        ("Operating life", f"{p['life']} operations"), ("Travel", f"{g.num(p['travel'])} mm"),
        ("Actuator colour", p["colour"]), ("Contacts", "SPST-NO, momentary"),
        ("Voltage", f"{c['voltage']} V"), ("Current", f"{g.num(c['current'])} A"),
        ("Contact resistance max", f"{g.num(c['contact_resistance'])} Ohm"),
        ("Bounce time max", f"{c['bounce']} ms"),
        ("Size", f"{g.num(c['length'])}x{g.num(c['width'])}x{g.num(c['height'])} mm"),
        ("Height", f"{g.num(c['height'])} mm"), ("Operating temperature", c["temperature"]),
        ("Series", "PTS810")]
    return (
        f"\t(symbol {g.q(name)}\n\t\t(extends {g.q(BASE)})\n"
        + P("Reference", "SW", 0, REF_Y, hidden=False)
        + P("Value", name, 0, VALUE_Y, hidden=False)
        + P("Footprint", f"{LIB}:{FP}", 0, 0)
        + P("Datasheet", meta["datasheet"], 0, 0)
        + P("Description", f"Tactile switch, SPST-NO, {force} N, {p['colour'].lower()} actuator, "
                           "4.2 x 3.2 x 2.5 mm, J-lead SMT, C&K PTS810", 0, 0)
        + P("Spec", spec, 0, SPEC_Y, hidden=False)
        + "".join(P(n, v, 0, 0) for n, v in fields)
        + P("ki_keywords", f"switch tactile button pushbutton SPST C&K PTS810 {mpn}", 0, 0)
        + "\t)\n"
    )


def footprint(meta: dict, model_dir: str) -> str:
    """The datasheet's four pads. Each pair joined inside the switch shares a number."""
    c, land = meta["common"], meta["land"]
    w = round((land["span_outer"] - land["gap_x"]) / 2, 4)
    h = round((land["span_y"] - land["gap_y"]) / 2, 4)
    x, y = round((land["gap_x"] + w) / 2, 4), round((land["gap_y"] + h) / 2, 4)
    pads = tuple({"num": n, "x": sx * x, "y": sy * y, "w": w, "h": h}
                 for n, sy in (("1", -1), ("2", 1)) for sx in (-1, 1))
    pkg = g.Package(name="PTS810", body_l=c["length"], body_w=c["width"], height=c["height"],
                    pads=pads, outline=(c["length"], c["width"]), outline_radius=0.16)
    g.uid_scope(FP)
    graphics, ext = g.multi_wrap_graphics(pkg, pin1=False)
    out = (
        f"(footprint {g.q(FP)}\n\t(version {g.FP_VERSION})\n\t(generator {g.q(g.GENERATOR)})\n"
        '\t(layer "F.Cu")\n'
        f"\t(descr {g.q('C&K PTS810 tactile switch, 4.2 x 3.2 x 2.5 mm, recommended land pattern')})\n"
        f"\t(tags {g.q('switch tactile button SPST C&K PTS810')})\n"
        "\t(attr smd)\n"
        + g.fp_text("Reference", "REF**", -round(ext + 0.9, 2), "F.SilkS")
        + g.fp_text("Value", FP, round(ext + 0.9, 2), "F.Fab")
        + graphics
        + g.fp_text("user", "${REFERENCE}", 0, "F.Fab")
    )
    for p in pads:
        r = g.pad_rrect(p, pkg).r
        out += (f"\t(pad {g.q(p['num'])} smd roundrect (at {g.f(p['x'])} {g.f(p['y'])}) "
                f"(size {g.f(w)} {g.f(h)})\n"
                f'\t\t(layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio {r / min(w, h):.6g}) '
                f"(uuid {g.q(g.uid())}))\n")
    return out + (f"\t(model {g.q(model_dir + '/' + FP + '.step')}\n"
                  "\t\t(offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))\n)\n")


def main() -> None:
    ap = argparse.ArgumentParser(description="Generate the C&K switch library.")
    ap.add_argument("--out", type=Path, default=HERE, help="write symbols/ and footprints/ here instead")
    ap.add_argument("--3d-path", dest="model_root", default=MODEL_ROOT,
                    help="model folder written into the footprints")
    args = ap.parse_args()
    meta = tomllib.loads((HERE / "data" / "pts810.toml").read_text(encoding="utf-8"))
    fpdir = args.out / "footprints" / f"{LIB}.pretty"
    for d in (args.out / "symbols", fpdir):
        d.mkdir(parents=True, exist_ok=True)
    (args.out / "symbols" / f"{LIB}.kicad_sym").write_text(
        f"(kicad_symbol_lib\n\t(version {g.SYM_VERSION})\n\t(generator {g.q(g.GENERATOR)})\n"
        f'\t(generator_version "1.0")\n{base_symbol()}'
        f'{"".join(part_symbol(p, meta) for p in meta["part"])})\n')
    mdir = f"{args.model_root.rstrip('/')}/{LIB}.3dshapes"
    (fpdir / f"{FP}.kicad_mod").write_text(footprint(meta, mdir))
    print(f"{len(meta['part'])} switches, 1 footprint")


if __name__ == "__main__":
    main()
