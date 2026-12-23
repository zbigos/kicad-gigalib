#!/usr/bin/env python3
"""Generate the KiCad library for Abracon power inductors.

Reads data/parts.toml and writes, next to this file:

    symbols/Abracon_Inductors.kicad_sym
    footprints/Abracon_Inductors.pretty/
    data/generated/solder.json            input for make_models.py

Python 3.11+, standard library only.

    python parts/inductors/abracon/generate.py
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
from common.inductor import amps, base_name, base_symbol, dot_graphics, field_rows, inductance_text  # noqa: E402

MAKER = "Abracon"
LIB = "Abracon_Inductors"
MODEL_ROOT = f"${{GIGALIB_DIR}}/{HERE.relative_to(REPO).as_posix()}/3dmodels"


def load() -> dict[str, dict]:
    return tomllib.loads((HERE / "data" / "parts.toml").read_text())["parts"]


def package(mpn: str, p: dict) -> g.Package:
    return g.Package(name=mpn, manufacturer=MAKER,
                     **{k: p[k] for k in ("body_l", "body_w", "height", "pad_span", "pad_l", "pad_w")})


def part_symbol(mpn: str, p: dict) -> str:
    P, pkg = g.symbol_property, package(mpn, p)
    L, isat, iheat = inductance_text(p["inductance_uH"]), amps(p["isat_A"]), amps(p["iheat_A"])
    fields = [("Manufacturer", MAKER), ("MPN", mpn), ("Inductance", L), ("Tolerance", p["tolerance"]),
              ("Isat", f"{isat} A"), ("Isat typ", f"{amps(p['isat_typ_A'])} A"),
              ("Iheat", f"{iheat} A"), ("Iheat typ", f"{amps(p['iheat_typ_A'])} A"),
              ("DCR typ", f"{p['dcr_typ_mOhm']} mOhm"), ("DCR max", f"{p['dcr_max_mOhm']} mOhm"),
              ("SRF", f"{p['srf_MHz']} MHz"), ("Voltage", f"{p['voltage_V']} V"), ("Polarity", "pin 1 = white dot"),
              ("Size", f"{pkg.size_text} mm"), ("Operating temperature", p["temp"]), ("Series", p["series"])]
    ref, val, spec = field_rows()
    return (
        f"\t(symbol {g.q(mpn)}\n\t\t(extends {g.q(base_name(MAKER, polarized=True))})\n"
        + P("Reference", "L", 0, ref, hidden=False)
        + P("Value", mpn, 0, val, hidden=False)
        + P("Footprint", f"{LIB}:{pkg.footprint}", 0, 0)
        + P("Datasheet", p["datasheet"], 0, 0)
        + P("Description", f"{L} {p['tolerance']} {p['series']}, polarized (dot = pin 1), Isat {isat} A (30% drop), "
                           f"Iheat {iheat} A, DCR {p['dcr_typ_mOhm']} mOhm typ, {pkg.size_text} mm", 0, 0)
        + P("Spec", f"{L} {g.num(min(float(isat), float(iheat)))}A", 0, spec, hidden=False)
        + "".join(P(k, v, 0, 0) for k, v in fields)
        + P("ki_keywords", f"inductor choke polarized {MAKER} {p['series']}", 0, 0)
        + "\t)\n"
    )


def footprint(mpn: str, p: dict, model_dir: str) -> str:
    """The library's style for the smallest inductors, with a dot beside pad 1;
    the part's own dot is also drawn on Fab."""
    pkg, dot = package(mpn, p), p["dot"]
    name = pkg.footprint
    g.uid_scope(name)
    graphics, cy = dot_graphics(pkg)
    graphics += (f"\t(fp_circle (center {g.f(dot['x'])} {g.f(-dot['y'])}) (end {g.f(dot['x'] + dot['d'] / 2)} {g.f(-dot['y'])})\n"
                 f"\t\t(stroke (width {g.f(g.FAB_W)}) (type solid)) (fill none) (layer \"F.Fab\") (uuid {g.q(g.uid())}))\n")
    pads = "".join(
        f"\t(pad {g.q(d['num'])} smd roundrect (at {g.f(d['x'])} 0) (size {g.f(d['w'])} {g.f(d['h'])})\n"
        f"\t\t(layers \"F.Cu\" \"F.Paste\" \"F.Mask\") "
        f"(roundrect_rratio {g.pad_rrect(d, pkg).r / min(d['w'], d['h']):.6g}) (uuid {g.q(g.uid())}))\n"
        for d in g.pad_list(pkg))
    text = (
        f"(footprint {g.q(name)}\n\t(version {g.FP_VERSION})\n\t(generator {g.q(g.GENERATOR)})\n"
        f"\t(generator_version \"1.0\")\n\t(layer \"F.Cu\")\n"
        f"\t(descr {g.q(f'Abracon {mpn} polarized power inductor, {pkg.size_text} mm, pin 1 = white dot, Abracon recommended land pattern')})\n"
        f"\t(tags {g.q(f'inductor polarized Abracon {mpn}')})\n\t(attr smd)\n"
        + g.fp_text("Reference", "REF**", -(cy + 1.0), "F.SilkS")
        + g.fp_text("Value", name, cy + 1.0, "F.Fab")
        + g.fp_text("user", "${REFERENCE}", 0, "F.Fab")
        + graphics + pads
        + f"\t(model {g.q(f'{model_dir}/{name}.step')}\n"
          f"\t\t(offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))\n)\n"
    )
    return g.with_solder(text, model_dir, 0.05)          # terminals are underneath: next to no fillet


def main() -> None:
    ap = argparse.ArgumentParser(description="Generate the Abracon power inductor library.")
    ap.add_argument("--out", type=Path, default=HERE, help="write symbols/ and footprints/ here instead")
    ap.add_argument("--3d-path", dest="model_root", default=MODEL_ROOT,
                    help="model folder written into the footprints")
    args = ap.parse_args()
    parts = load()
    symdir, fpdir, gen = args.out / "symbols", args.out / "footprints" / f"{LIB}.pretty", args.out / "data" / "generated"
    for d in (symdir, fpdir, gen):
        d.mkdir(parents=True, exist_ok=True)
    (symdir / f"{LIB}.kicad_sym").write_text(
        f"(kicad_symbol_lib\n\t(version {g.SYM_VERSION})\n\t(generator {g.q(g.GENERATOR)})\n"
        f'\t(generator_version "1.0")\n{base_symbol(MAKER, polarized=True)}'
        + "".join(part_symbol(m, p) for m, p in parts.items()) + ")\n")
    for old in fpdir.glob("*.kicad_mod"):
        old.unlink()
    names = []
    for mpn, p in parts.items():
        name = package(mpn, p).footprint
        (fpdir / f"{name}.kicad_mod").write_text(footprint(mpn, p, f"{args.model_root.rstrip('/')}/{LIB}.3dshapes"))
        names.append(name)
    g.write_solder_manifest(gen / "solder.json", names)
    print(f"{LIB}: {len(parts)} inductors, {len(names)} footprints")


if __name__ == "__main__":
    main()
