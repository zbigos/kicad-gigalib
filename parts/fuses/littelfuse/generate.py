#!/usr/bin/env python3
"""Generate the KiCad library for Littelfuse surface-mount resettable PTC fuses.

Reads data/parts/<series>.csv, data/series.toml and data/packages.toml (read off
datasheets/<series>.pdf) and writes, next to this file:

    symbols/Littelfuse_Fuses.kicad_sym       one symbol per orderable part number
    footprints/Littelfuse_Fuses.pretty/      one footprint per trip current and thickness
    data/generated/models.json               input for make_models.py

Python 3.11+, standard library only.

    python parts/fuses/littelfuse/generate.py
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import tomllib
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(REPO))
from common import kicad as g  # noqa: E402
from common.chip import ChipPackage, chip_footprint  # noqa: E402

MODEL_ROOT = f"${{GIGALIB_DIR}}/{HERE.relative_to(REPO).as_posix()}/3dmodels"
LIB = "Littelfuse_Fuses"
BASE = "F_Littelfuse"
REF_Y, VALUE_Y, SPEC_Y = 5.08, 3.175, -3.175


def load(data: Path) -> tuple[dict, list[dict]]:
    meta = tomllib.loads((data / "series.toml").read_text(encoding="utf-8"))
    parts = []
    for series, info in meta["series"].items():
        rows = []
        for r in csv.DictReader((data / "parts" / f"{series}.csv").open(encoding="utf-8")):
            if r["part"] in meta["leave_out"]:
                continue
            ordering_of = r["part"].replace("/060", "/60")
            if not r["ordering"].startswith(ordering_of) or float(r["i_hold"]) >= float(r["i_trip"]):
                raise SystemExit(f"bad row {r['part']}")
            dim = {k: (float(r[k + "_min"]) + float(r[k + "_max"])) / 2 for k in "ABC"}
            rows.append(dict(r, series=series, case=series.rstrip("L"),
                             L=round(dim["A"], 3), W=round(dim["B"], 3), T=round(dim["C"], 3)))
        usual = Counter((p["L"], p["W"]) for p in rows).most_common(1)[0][0]
        for p in rows:
            size = "" if (p["L"], p["W"]) == usual else f"_{g.num(p['L'])}x{g.num(p['W'])}"
            p["trip"] = g.num(float(p["i_trip"])) + "A"
            p["fp"] = f"F_Littelfuse_{series}{size}_T{g.num(p['T'])}_{p['trip']}"
        parts += rows
    return meta, parts


def base_symbol() -> str:
    """KiCad's Polyfuse_Small, turned horizontal like the other two-pin libraries."""
    P = g.symbol_property
    font = "(effects (font (size 1.27 1.27)))"
    stroke = "\t\t\t\t(stroke (width 0) (type default)) (fill (type none)))\n"
    pins = "".join(
        f"\t\t\t(pin passive line (at {x} 0 {a}) (length 0.635)\n"
        f'\t\t\t\t(name "~" {font})\n\t\t\t\t(number "{n}" {font}))\n'
        for n, x, a in ((1, -2.54, 0), (2, 2.54, 180)))
    body = (
        "\t\t\t(rectangle (start -1.905 0.762) (end 1.905 -0.762)\n" + stroke +
        "\t\t\t(polyline (pts (xy -1.905 -1.524) (xy -1.143 -1.524) (xy 1.143 1.524) (xy 1.905 1.524))\n" + stroke)
    return (
        f"\t(symbol {g.q(BASE)}\n"
        "\t\t(pin_numbers hide)\n\t\t(pin_names (offset 0) hide)\n"
        "\t\t(exclude_from_sim no) (in_bom yes) (on_board yes)\n"
        + P("Reference", "F", 0, REF_Y, hidden=False)
        + P("Value", BASE, 0, VALUE_Y, hidden=False)
        + P("Footprint", "", 0, 0) + P("Datasheet", "~", 0, 0)
        + P("Description", "Littelfuse resettable PTC fuse, generic", 0, 0)
        + P("Spec", "", 0, SPEC_Y, hidden=False)
        + P("ki_keywords", "resettable fuse PTC PPTC polyfuse PolySwitch Littelfuse", 0, 0)
        + P("ki_fp_filters", "F_Littelfuse_*", 0, 0)
        + f"\t\t(symbol {g.q(BASE + '_0_1')}\n{body}"
        + f"\t\t)\n\t\t(symbol {g.q(BASE + '_1_1')}\n{pins}\t\t)\n\t)\n"
    )


def part_symbol(p: dict, meta: dict) -> str:
    P = g.symbol_property
    num = lambda key: g.num(float(p[key]))  # noqa: E731
    size = f"{g.num(p['L'])}x{g.num(p['W'])}x{g.num(p['T'])}"
    aec = p["part"] in meta["series"][p["series"]]["aec_q200"]
    spec = f"{num('i_hold')}A/{num('i_trip')}A {num('v_max')}V"
    fields = [("Manufacturer", "Littelfuse"), ("MPN", p["ordering"]),
              ("Hold current", f"{num('i_hold')} A"), ("Trip current", f"{num('i_trip')} A"),
              ("Voltage", f"{num('v_max')} V"), ("Fault current max", f"{num('i_max')} A"),
              ("Power tripped", f"{num('p_d')} W"),
              ("Time to trip max", f"{num('trip_time')} s at {num('trip_at')} A"),
              ("Resistance min", f"{num('r_min')} Ohm"), ("Resistance max", f"{num('r1_max')} Ohm"),
              ("Marking", p["marking"].replace("-", " ")), ("Size", f"{p['case']} ({size} mm)"),
              ("Height max", f"{num('C_max')} mm"), ("Operating temperature", meta["temperature"]),
              ("Series", p["series"]), ("AEC-Q200", "yes" if aec else "")]
    return (
        f"\t(symbol {g.q(p['ordering'])}\n\t\t(extends {g.q(BASE)})\n"
        + P("Reference", "F", 0, REF_Y, hidden=False)
        + P("Value", p["ordering"], 0, VALUE_Y, hidden=False)
        + P("Footprint", f"{LIB}:{p['fp']}", 0, 0)
        + P("Datasheet", meta["series"][p["series"]]["datasheet"], 0, 0)
        + P("Description", f"Resettable PTC fuse, {num('i_hold')} A hold, {num('i_trip')} A trip, "
                           f"{num('v_max')} V, {p['case']}, Littelfuse {p['part']}", 0, 0)
        + P("Spec", spec, 0, SPEC_Y, hidden=False)
        + "".join(P(n, v, 0, 0) for n, v in fields if v)
        + P("ki_keywords", f"resettable fuse PTC PPTC polyfuse PolySwitch Littelfuse {p['series']} {p['part']}"
            + (" AEC-Q200" if aec else ""), 0, 0)
        + "\t)\n"
    )


def main() -> None:
    ap = argparse.ArgumentParser(description="Generate the Littelfuse fuse library.")
    ap.add_argument("--out", type=Path, default=HERE, help="write symbols/ and footprints/ here instead")
    ap.add_argument("--3d-path", dest="model_root", default=MODEL_ROOT,
                    help="model folder written into the footprints")
    args = ap.parse_args()
    meta, parts = load(HERE / "data")
    packs = tomllib.loads((HERE / "data" / "packages.toml").read_text(encoding="utf-8"))
    gen, fpdir = args.out / "data" / "generated", args.out / "footprints" / f"{LIB}.pretty"
    for d in (args.out / "symbols", gen, fpdir):
        d.mkdir(parents=True, exist_ok=True)

    parts.sort(key=lambda p: (float(p["i_hold"]), float(p["v_max"]), p["ordering"]))
    (args.out / "symbols" / f"{LIB}.kicad_sym").write_text(
        f"(kicad_symbol_lib\n\t(version {g.SYM_VERSION})\n\t(generator {g.q(g.GENERATOR)})\n"
        f'\t(generator_version "1.0")\n{base_symbol()}{"".join(part_symbol(p, meta) for p in parts)})\n')

    for old in fpdir.glob("*.kicad_mod"):
        old.unlink()
    mdir = f"{args.model_root.rstrip('/')}/{LIB}.3dshapes"
    manifest, series_of = {}, {}
    for p in parts:
        name, series = p["fp"], p["series"]
        series_of[name] = series
        term = packs[series]["terminal"]
        model = {"L": p["L"], "W": p["W"], "T": p["T"], "D": term["D"], "E": term["E"], "text": p["trip"]}
        if manifest.setdefault(name, model) != model:
            raise SystemExit(f"two different parts want footprint {name}")
    for name, m in manifest.items():
        same = [p["part"] for p in parts if p["fp"] == name]
        series = series_of[name]
        case, land = series.rstrip("L"), packs[series]["land"]
        pkg = ChipPackage(name=name, body_l=m["L"], body_w=m["W"], height=m["T"],
                          pad_span=round(land["gap"] + 2 * land["pad_l"], 4),
                          pad_l=land["pad_l"], pad_w=land["pad_w"], case=case, manufacturer="Littelfuse")
        (fpdir / f"{name}.kicad_mod").write_text(chip_footprint(
            pkg, mdir, name=name,
            descr=f"Littelfuse {series} resettable PTC fuse, {m['text']} trip, {g.num(m['T'])} mm thick "
                  f"({', '.join(same)}), Littelfuse recommended land pattern",
            tags=f"resettable fuse PTC polyfuse Littelfuse {case} {m['text']}"))
    (gen / "models.json").write_text(json.dumps(manifest, indent=1, sort_keys=True))
    print(f"{len(parts)} fuses, {len(manifest)} footprints")


if __name__ == "__main__":
    main()
