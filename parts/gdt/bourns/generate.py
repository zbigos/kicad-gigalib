#!/usr/bin/env python3
"""Generate the KiCad library for Bourns surface-mount gas discharge tubes.

Reads data/series.toml (read off datasheets/) and writes, next to this file:

    symbols/Bourns_GDT.kicad_sym       one symbol per orderable part number
    footprints/Bourns_GDT.pretty/      one footprint per series and voltage (for the lettered 3D model)
    data/generated/models.json         input for make_models.py

Python 3.11+, standard library only.

    python parts/gdt/bourns/generate.py
"""
from __future__ import annotations

import argparse
import json
import sys
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(REPO))
from common import kicad as g  # noqa: E402
from common.chip import ChipPackage, chip_footprint  # noqa: E402

MODEL_ROOT = f"${{GIGALIB_DIR}}/{HERE.relative_to(REPO).as_posix()}/3dmodels"
LIB = "Bourns_GDT"
REF_Y, VALUE_Y, SPEC_Y = 7.62, 5.715, 3.81          # all above: the ground pin leaves downwards
FONT = "(effects (font (size 1.27 1.27)))"
STROKE = "(stroke (width 0) (type default))"


def polyline(points: list[tuple[float, float]], fill: str = "none") -> str:
    """One symbol polyline."""
    pts = " ".join(f"(xy {g.f(x)} {g.f(y)})" for x, y in points)
    return f"\t\t\t(polyline (pts {pts})\n\t\t\t\t{STROKE} (fill (type {fill})))\n"


def base_symbol(electrodes: int) -> str:
    """Gas-filled tube: a circle, an arrow per line electrode, a dot for the gas."""
    P, name = g.symbol_property, f"GDT_Bourns_{electrodes}"
    pins = [(1, -5.08, 0, 0), (2, 5.08, 0, 180)] if electrodes == 2 else [
        (1, -5.08, 0, 0), (2, 0, -5.08, 90), (3, 5.08, 0, 180)]
    body = f"\t\t\t(circle (center 0 0) (radius 2.54)\n\t\t\t\t{STROKE} (fill (type none)))\n"
    body += f"\t\t\t(circle (center 1.27 1.27) (radius 0.381)\n\t\t\t\t{STROKE} (fill (type outline)))\n"
    for s in (-1, 1):
        body += polyline([(s * 2.54, 0), (s * 1.524, 0)])
        body += polyline([(s * 0.508, 0), (s * 1.524, 0.508), (s * 1.524, -0.508), (s * 0.508, 0)], "outline")
    if electrodes == 3:
        body += polyline([(0, -2.54), (0, -1.016)]) + polyline([(-0.762, -1.016), (0.762, -1.016)])
    pin_txt = "".join(
        f"\t\t\t(pin passive line (at {g.f(x)} {g.f(y)} {a}) (length 2.54)\n"
        f'\t\t\t\t(name "~" {FONT})\n\t\t\t\t(number "{n}" {FONT}))\n' for n, x, y, a in pins)
    numbers = "\t\t(pin_numbers hide)\n" if electrodes == 2 else ""
    return (
        f"\t(symbol {g.q(name)}\n{numbers}\t\t(pin_names (offset 0) hide)\n"
        "\t\t(exclude_from_sim no) (in_bom yes) (on_board yes)\n"
        + P("Reference", "GDT", 0, REF_Y, hidden=False) + P("Value", name, 0, VALUE_Y, hidden=False)
        + P("Footprint", "", 0, 0) + P("Datasheet", "~", 0, 0)
        + P("Description", f"Bourns gas discharge tube, {electrodes} electrodes, generic", 0, 0)
        + P("Spec", "", 0, SPEC_Y, hidden=False)
        + P("ki_keywords", "GDT gas discharge tube surge arrestor protection spark gap Bourns", 0, 0)
        + P("ki_fp_filters", "GDT_Bourns_*", 0, 0)
        + f"\t\t(symbol {g.q(name + '_0_1')}\n{body}\t\t)\n"
        + f"\t\t(symbol {g.q(name + '_1_1')}\n{pin_txt}\t\t)\n\t)\n"
    )


def part_symbol(series: str, info: dict, code: str, packing: str) -> str:
    """The symbol of one orderable part number."""
    P = g.symbol_property
    volts = info["parts"][code]
    mpn, fp = f"{series}-{code}-S1-{packing}", f"GDT_Bourns_{series}-{code}"
    surge = info.get("max_surge", info["surge"])
    hold = info.get("holdover")
    fields = [("Manufacturer", "Bourns"), ("MPN", mpn), ("DC sparkover", f"{volts[0]} V"),
              ("Tolerance", info["tolerance"]),
              ("Impulse sparkover 100V/us", f"{volts[1]} V" if len(volts) > 1 else ""),
              ("Impulse sparkover 1kV/us", f"{volts[2]} V" if len(volts) > 1 else ""),
              ("Surge current max", info.get("max_surge", "")), ("Nominal surge 8/20us", info["surge"]),
              ("Surge 10/350us", info.get("surge_10_350", "")), ("Surge 10/1000us", info.get("surge_10_1000", "")),
              ("AC current", info["ac"]), ("Capacitance", info["capacitance"]),
              ("Insulation resistance", info["insulation"]),
              ("DC holdover", f"{hold['low' if code in hold['low_codes'] else 'high']} V" if hold else ""),
              ("Electrodes", str(info["electrodes"])), ("Packing", "reel" if packing == "RP" else "bulk"),
              ("Operating temperature", info["temperature"]), ("Series", series)]
    return (
        f"\t(symbol {g.q(mpn)}\n\t\t(extends \"GDT_Bourns_{info['electrodes']}\")\n"
        + P("Reference", "GDT", 0, REF_Y, hidden=False) + P("Value", mpn, 0, VALUE_Y, hidden=False)
        + P("Footprint", f"{LIB}:{fp}", 0, 0) + P("Datasheet", info["datasheet"], 0, 0)
        + P("Description", f"Gas discharge tube, {info['electrodes']} electrodes, {volts[0]} V DC sparkover, "
                           f"{surge} 8/20 us, SMD, Bourns {series}", 0, 0)
        + P("Spec", f"{volts[0]}V {surge.replace(' ', '')}", 0, SPEC_Y, hidden=False)
        + "".join(P(n, v, 0, 0) for n, v in fields if v)
        + P("ki_keywords", f"GDT gas discharge tube surge arrestor protection Bourns {series}", 0, 0)
        + "\t)\n"
    )


def three_pad_footprint(name: str, info: dict, model_dir: str, descr: str, tags: str) -> str:
    """GDT35: three pads in a row, ground (2) in the middle; not polarized, so no pin-1 mark."""
    g.uid_scope(name)
    body, land = info["body"], info["land"]
    xs = (("1", -land["pitch"]), ("2", 0.0), ("3", land["pitch"]))
    pkg = g.Package(name=name, body_l=body["L"], body_w=body["plate"], height=body["plate"],
                    pads=tuple({"num": n, "x": x, "y": 0.0, "w": land["pad_l"], "h": land["pad_w"]} for n, x in xs))
    graphics, cy = g.multi_wrap_graphics(pkg, pin1=False)
    rp = round(0.126 * min(land["pad_l"], land["pad_w"]), 3)
    pads = "".join(
        f"\t(pad \"{n}\" smd roundrect (at {g.f(x)} 0) (size {g.f(land['pad_l'])} {g.f(land['pad_w'])})\n"
        f"\t\t(layers \"F.Cu\" \"F.Paste\" \"F.Mask\") (roundrect_rratio {rp / land['pad_l']:.6g}) "
        f"(uuid {g.q(g.uid())}))\n" for n, x in xs)
    return (
        f"(footprint {g.q(name)}\n\t(version {g.FP_VERSION})\n\t(generator {g.q(g.GENERATOR)})\n"
        f"\t(generator_version \"1.0\")\n\t(layer \"F.Cu\")\n\t(descr {g.q(descr)})\n\t(tags {g.q(tags)})\n"
        f"\t(attr smd)\n"
        + g.fp_text("Reference", "REF**", -(cy + 1.0), "F.SilkS") + g.fp_text("Value", name, cy + 1.0, "F.Fab")
        + g.fp_text("user", "${REFERENCE}", 0, "F.Fab") + graphics + pads
        + f"\t(model {g.q(model_dir + '/' + name + '.step')}\n"
          f"\t\t(offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))\n)\n"
    )


def main() -> None:
    """Write symbols, footprints and the model list."""
    ap = argparse.ArgumentParser(description="Generate the Bourns GDT library.")
    ap.add_argument("--out", type=Path, default=HERE, help="write symbols/ and footprints/ here instead")
    ap.add_argument("--3d-path", dest="model_root", default=MODEL_ROOT, help="model folder in the footprints")
    args = ap.parse_args()
    data = tomllib.loads((HERE / "data" / "series.toml").read_text(encoding="utf-8"))
    gen, fpdir = args.out / "data" / "generated", args.out / "footprints" / f"{LIB}.pretty"
    for d in (args.out / "symbols", gen, fpdir):
        d.mkdir(parents=True, exist_ok=True)
    for old in fpdir.glob("*.kicad_mod"):
        old.unlink()
    mdir = f"{args.model_root.rstrip('/')}/{LIB}.3dshapes"
    symbols, manifest = [], {}
    for series, info in data.items():
        body, land = info["body"], info["land"]
        for code, volts in info["parts"].items():
            name = f"GDT_Bourns_{series}-{code}"
            symbols += [part_symbol(series, info, code, p) for p in info["packing"]]
            manifest[name] = {"series": series, "code": code, "volts": volts[0], **body}
            descr = (f"Bourns {series}-{code} gas discharge tube, {volts[0]} V, {info['electrodes']} electrodes, "
                     "Bourns recommended land pattern")
            tags = f"GDT gas discharge tube surge arrestor Bourns {series}"
            if info["electrodes"] == 3:
                text = three_pad_footprint(name, info, mdir, descr, tags)
            else:
                pkg = ChipPackage(name=name, body_l=body["L"], body_w=body.get("plate", body.get("W")),
                                  height=body.get("plate", body.get("H")),
                                  pad_span=round(land["gap"] + 2 * land["pad_l"], 4),
                                  pad_l=land["pad_l"], pad_w=land["pad_w"])
                text = chip_footprint(pkg, mdir, name=name, descr=descr, tags=tags)
            (fpdir / f"{name}.kicad_mod").write_text(text)
    (args.out / "symbols" / f"{LIB}.kicad_sym").write_text(
        f"(kicad_symbol_lib\n\t(version {g.SYM_VERSION})\n\t(generator {g.q(g.GENERATOR)})\n"
        f'\t(generator_version "1.0")\n{base_symbol(2)}{base_symbol(3)}{"".join(symbols)})\n')
    (gen / "models.json").write_text(json.dumps(manifest, indent=1, sort_keys=True))
    print(f"{len(symbols)} gas discharge tubes, {len(manifest)} footprints")


if __name__ == "__main__":
    main()
