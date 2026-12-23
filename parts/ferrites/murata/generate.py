#!/usr/bin/env python3
"""Generate the KiCad library for Murata high-current chip ferrite beads.

Reads data/parts/<SERIES>.csv (Murata product search export, see
fetch_parts.py), data/series.toml and data/packages.toml (read off the
reference specifications in datasheets/) and writes, next to this file:

    symbols/Murata_FerriteBeads.kicad_sym      one symbol per part number
    footprints/Murata_FerriteBeads.pretty/     one footprint per case size and thickness
    data/generated/models.json, solder.json    input for make_models.py

Python 3.11+, standard library only.

    python parts/ferrites/murata/generate.py
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(REPO))
from common import kicad as g  # noqa: E402
from common.chip import ChipPackage, chip_footprint  # noqa: E402

MODEL_ROOT = f"${{GIGALIB_DIR}}/{HERE.relative_to(REPO).as_posix()}/3dmodels"
LIB = "Murata_FerriteBeads"
BASE = "FB_Murata"
DOC_URL = ("https://pim.murata.com/asset/pim4/ferriteBeadInductortypefilter/"
           "{}_PDF_FERRITEBEADINDUCTORTYPEFILTER")
REF_Y, VALUE_Y, SPEC_Y = 4.445, 2.54, -2.54      # the bead is 3.7 mm high, taller than a capacitor


# --------------------------------------------------------------- parsing --
def quantity(text: str, unit: str) -> float | None:
    """'1,000Ω' -> 1000, '1,800mA' -> 1.8, '20A' -> 20; None when empty."""
    if not text:
        return None
    m = re.fullmatch(rf"([\d.]+)(m?){unit}", text.replace(",", ""))
    if not m:
        raise SystemExit(f"cannot read {text!r} as {unit}")
    return float(m[1]) * (1e-3 if m[2] else 1)


def ohm_text(v: float) -> str:
    return g.num(round(v / 1000, 4)) + "kOhm" if v >= 1000 else g.num(v) + "Ohm"


def amp_text(v: float | None) -> str:
    if v is None:
        return ""
    return f"{g.num(round(v * 1000, 3))} mA" if v < 1 else f"{g.num(round(v, 4))} A"


def footprint_name(p: dict) -> str:
    return f"FB_Murata_{p['case_inch']}_{p['case_metric']}Metric_T{g.num(p['T'])}"


def load(data: Path) -> tuple[dict, list[dict]]:
    packages = tomllib.loads((data / "packages.toml").read_text(encoding="utf-8"))["packages"]
    meta = tomllib.loads((data / "series.toml").read_text(encoding="utf-8"))
    parts = []
    for series, s in meta["series"].items():
        for r in csv.DictReader((data / "parts" / f"{series}.csv").open(encoding="utf-8")):
            if r["Product Status"] != "In Production":
                continue
            base = r["Part Number"].rstrip("#")
            m = re.fullmatch(rf"{series}(\d\d\d)([STB])([NZH])1", base)
            if not m:
                raise SystemExit(f"unexpected part number {base}")
            key = next((v for k, v in s.get("package_by_part", {}).items() if base.startswith(k)), s["package"])
            pkg = packages[key]
            size = [quantity(r[c].split(" ")[0], "m") * 1000 for c in ("Length", "Width")]
            t_max = quantity(r["Thickness(max.)"], "m") * 1000
            if [round(x, 3) for x in size] != [pkg["L"], pkg["W"]] or not 0 < t_max - pkg["T"] < 0.21:
                raise SystemExit(f"{base}: size in the CSV does not fit package {key}")
            z, tol = r["Impedance (at 100MHz)"].split(" ")
            z = quantity(z, "Ω")
            if z != int(m[1][:2]) * 10 ** int(m[1][2]):
                raise SystemExit(f"{base}: impedance {z} does not match the part number")
            z_min = next((v for k, v in s.get("z_min", {}).items() if base.startswith(k)), None)
            if (tol == "Typ.") != (z_min is not None):
                raise SystemExit(f"{base}: tolerance {tol!r} does not fit z_min in series.toml")
            parts.append({
                "mpn": base + s["packaging"], "series": series, "grade": meta["grades"][m[3]],
                "key": key, "pkg": pkg, "fp": footprint_name(pkg), "z": z, "ztext": ohm_text(z),
                "tol": "" if z_min else tol.replace("Ω", "Ohm"), "zmin": ohm_text(z_min) if z_min else "",
                "i": quantity(r["Rated Current"], "A"), "i125": quantity(r["Rated Current (at 125℃)"], "A"),
                "i150": quantity(r["Rated Current (at 150℃)"], "A"),
                "dcr": g.num(round(quantity(r["DC Resistance(max.)"], "Ω") * 1000, 4)) + " mOhm",
                "temp": r["Operating Temperature"].replace("～", " to ").replace("℃", " C"),
                "aec": r["AEC-Q200 Support"] == "YES",
                "apps": ", ".join(a.split("×")[-1] for a in r["Specific Applications"].split(",") if a),
                "datasheet": DOC_URL.format(s["docs"][m[2] + m[3]]),
            })
    return packages, parts


# ------------------------------------------------------------------ symbols --
def base_symbol() -> str:
    """KiCad's FerriteBead_Small, horizontal, same field layout as the other libraries."""
    P = g.symbol_property
    font = "(effects (font (size 1.27 1.27)))"
    pins = "".join(
        f"\t\t\t(pin passive line (at {x} 0 {a}) (length 1.27)\n"
        f'\t\t\t\t(name "~" {font})\n\t\t\t\t(number "{n}" {font}))\n'
        for n, x, a in ((1, -2.54, 0), (2, 2.54, 180)))
    wires = "".join(
        f"\t\t\t(polyline (pts (xy {x0} 0) (xy {x1} 0))\n"
        "\t\t\t\t(stroke (width 0) (type default)) (fill (type none)))\n"
        for x0, x1 in ((-1.27, -0.7874), (0.889, 1.2954)))
    return (
        f"\t(symbol {g.q(BASE)}\n"
        "\t\t(pin_numbers hide)\n\t\t(pin_names (offset 0.254) hide)\n"
        "\t\t(exclude_from_sim no) (in_bom yes) (on_board yes)\n"
        + P("Reference", "FB", 0, REF_Y, hidden=False)
        + P("Value", BASE, 0, VALUE_Y, hidden=False)
        + P("Footprint", "", 0, 0) + P("Datasheet", "~", 0, 0)
        + P("Description", "Murata chip ferrite bead, generic", 0, 0)
        + P("Spec", "", 0, SPEC_Y, hidden=False)
        + P("ki_keywords", "ferrite bead EMI filter Murata", 0, 0)
        + P("ki_fp_filters", "FB_Murata_*", 0, 0)
        + f"\t\t(symbol {g.q(BASE + '_0_1')}\n{wires}"
        "\t\t\t(polyline (pts (xy 0.2794 1.8288) (xy 1.4986 1.1176) (xy -0.2032 -1.8288)"
        " (xy -1.4224 -1.1176) (xy 0.2794 1.8288))\n"
        "\t\t\t\t(stroke (width 0) (type default)) (fill (type none)))\n"
        f"\t\t)\n\t\t(symbol {g.q(BASE + '_1_1')}\n{pins}\t\t)\n\t)\n"
    )


def part_symbol(p: dict) -> str:
    P = g.symbol_property
    k = p["pkg"]
    size = f"{g.num(k['L'])}x{g.num(k['W'])}x{g.num(k['T'])}"
    fields = [("Manufacturer", "Murata"), ("MPN", p["mpn"]), ("Impedance", f"{p['ztext']} at 100 MHz"),
              ("Tolerance", p["tol"]), ("Impedance min", p["zmin"]), ("Rated current", amp_text(p["i"])),
              ("Rated current 125C", amp_text(p["i125"])), ("Rated current 150C", amp_text(p["i150"])),
              ("DCR max", p["dcr"]), ("Size", f"{k['case_inch']} ({size} mm)"),
              ("Operating temperature", p["temp"]), ("Series", f"{p['series']} ({p['grade']})"),
              ("AEC-Q200", "yes" if p["aec"] else ""), ("Applications", p["apps"])]
    return (
        f"\t(symbol {g.q(p['mpn'])}\n\t\t(extends {g.q(BASE)})\n"
        + P("Reference", "FB", 0, REF_Y, hidden=False)
        + P("Value", p["mpn"], 0, VALUE_Y, hidden=False)
        + P("Footprint", f"{LIB}:{p['fp']}", 0, 0)
        + P("Datasheet", p["datasheet"], 0, 0)
        + P("Description", f"{p['ztext']} {p['tol'] or 'typ, ' + p['zmin'] + ' min'} at 100 MHz, {amp_text(p['i'])}, {p['dcr']} max, "
                           f"{k['case_inch']} Murata {p['series']} ferrite bead ({p['grade']}), {size} mm", 0, 0)
        + P("Spec", f"{p['ztext']} {amp_text(p['i']).replace(' ', '')}", 0, SPEC_Y, hidden=False)
        + "".join(P(n, v, 0, 0) for n, v in fields if v)
        + P("ki_keywords", f"ferrite bead EMI filter Murata {p['series']} {k['case_inch']}"
            + (" AEC-Q200" if p["aec"] else ""), 0, 0)
        + "\t)\n"
    )


# --------------------------------------------------------------------- main --
def main() -> None:
    ap = argparse.ArgumentParser(description="Generate the Murata ferrite bead library.")
    ap.add_argument("--out", type=Path, default=HERE, help="write symbols/ and footprints/ here instead")
    ap.add_argument("--3d-path", dest="model_root", default=MODEL_ROOT,
                    help="model folder written into the footprints")
    args = ap.parse_args()
    packages, parts = load(HERE / "data")
    if len({p["mpn"] for p in parts}) != len(parts):
        raise SystemExit("duplicate part numbers")
    gen, fpdir = args.out / "data" / "generated", args.out / "footprints" / f"{LIB}.pretty"
    for d in (args.out / "symbols", gen, fpdir):
        d.mkdir(parents=True, exist_ok=True)

    parts.sort(key=lambda p: (p["pkg"]["L"], p["pkg"]["W"], p["series"], p["z"], p["mpn"]))
    (args.out / "symbols" / f"{LIB}.kicad_sym").write_text(
        f"(kicad_symbol_lib\n\t(version {g.SYM_VERSION})\n\t(generator {g.q(g.GENERATOR)})\n"
        f'\t(generator_version "1.0")\n{base_symbol()}{"".join(part_symbol(p) for p in parts)})\n')

    for old in fpdir.glob("*.kicad_mod"):
        old.unlink()
    mdir = f"{args.model_root.rstrip('/')}/{LIB}.3dshapes"
    manifest = {}
    for key, k in packages.items():
        name = footprint_name(k)
        series = sorted({p["series"] for p in parts if p["key"] == key})
        if not series:
            raise SystemExit(f"package {key} has no parts")
        a, b, c = (k["land"][x] for x in "abc")
        pkg = ChipPackage(name=name, body_l=k["L"], body_w=k["W"], height=k["T"], pad_span=b,
                          pad_l=round((b - a) / 2, 4), pad_w=c, terminal_l=k["e"], case=k["case_inch"])
        text = chip_footprint(
            pkg, mdir, name=name,
            descr=f"Murata chip ferrite bead {k['case_inch']} ({g.num(k['L'])}x{g.num(k['W'])} mm), thickness "
                  f"{g.num(k['T'])} mm, {', '.join(series)}, Murata recommended reflow land",
            tags=f"ferrite bead Murata {k['case_inch']} {' '.join(series)}")
        (fpdir / f"{name}.kicad_mod").write_text(g.with_solder(text, mdir, 0.45 * k["T"]))
        manifest[name] = {x: k[x] for x in ("L", "W", "T", "e")}
    (gen / "models.json").write_text(json.dumps(manifest, indent=1, sort_keys=True))
    g.write_solder_manifest(gen / "solder.json", manifest)
    print(f"{len(parts)} ferrite beads, {len(manifest)} footprints")


if __name__ == "__main__":
    main()
