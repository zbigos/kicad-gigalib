#!/usr/bin/env python3
"""Generate the KiCad libraries for Abracon crystal oscillators.

Reads data/series.toml, data/packages.toml and data/parts/*.csv and writes,
next to this file:

    symbols/Abracon_Oscillators.kicad_sym
    footprints/Abracon_Oscillators.pretty/

Every rating is decoded from the part number with the datasheet's ordering
code. A part number that doesn't fit the code stops the script.
Python 3.11+, standard library only.

    python parts/oscillators/abracon/generate.py
"""
from __future__ import annotations

import argparse
import csv
import re
import sys
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(REPO))
from common import ceramic as c  # noqa: E402
from common import kicad as g  # noqa: E402

DATA = HERE / "data"
LIB = "Abracon_Oscillators"
BASE = "X_Abracon"
MODEL_ROOT = f"${{GIGALIB_DIR}}/{HERE.relative_to(REPO).as_posix()}/3dmodels"
POS = ((1.27, 8.89), (1.27, 6.35), (1.27, -6.35))           # Reference, Value, Spec
PINOUT = "1:Tri-State 2:GND 3:OUT 4:VDD"


def load():
    series = tomllib.loads((DATA / "series.toml").read_text())
    packages = tomllib.loads((DATA / "packages.toml").read_text())
    rows = [r for f in sorted((DATA / "parts").glob("*.csv")) for r in csv.DictReader(f.read_text().splitlines())]
    if len(rows) != len({r["mpn"] for r in rows}):
        raise SystemExit("duplicate part numbers")
    parts = [{**decode(r["mpn"], series), "also": r["also"]} for r in rows]
    return packages, sorted(parts, key=lambda p: (p["series"], p["freq"], p["mpn"]))


def decode(mpn: str, series: dict) -> dict:
    """ASD3-25.000MHZ-L-C-S-T: series and supply, frequency, temperature, stability, duty cycle, packing."""
    def bad(why):
        raise ValueError(f"{mpn}: {why}")
    m = re.fullmatch(r"((AS[DE])\d?)-(\d+\.\d{3,6})MHZ((?:-[A-Z\d]+)*)", mpn)
    if not m or m[2] not in series or m[1] not in series[m[2]]["supply"]:
        bad("not in the ordering code")
    s, freq, opt = series[m[2]], float(m[3]), m[4].split("-")[1:]
    v = s["supply"][m[1]]
    if not s["freq"][0] <= freq <= s["freq"][1]:
        bad("frequency out of range")
    pack = opt.pop() if opt and opt[-1] in s["packing"] else ""
    code = "".join(opt)                                     # both "-L-C" and "-LC" are in use
    o = re.fullmatch("([{}]?)([{}]?)([{}]?)".format(*("".join(k for k in s[w] if k) or "-" for w in ("temp", "stab", "duty"))), code)
    if not o:
        bad(f"options {code}")
    temp, stab, duty = o.groups()
    if temp not in s["stab_only"].get(stab, [temp]):
        bad("temperature and stability don't go together")
    return {"mpn": mpn, "series": m[1], "package": s["package"], "datasheet": s["datasheet"], "freq": freq,
            "vdd": v["vdd"], "range": v["range"], "idd": c.in_range(v["idd"], freq) or bad("no supply current"),
            "temp": s["temp"][temp], "stab": s["stab"][stab], "duty": c.in_range(s["duty"][duty], freq),
            "standby": s["standby"], "packing": s["packing"][pack]}


def footprint_name(package: str, P: dict) -> str:
    return f"Oscillator_Abracon_{package}_{g.num(P[package]['body_l'], 1)}x{g.num(P[package]['body_w'], 1)}"


def base_symbol() -> str:
    P = g.symbol_property
    wave = [(3.81, 1.905), (4.445, 1.905), (4.445, 3.175), (5.08, 3.175), (5.08, 1.905), (5.715, 1.905),
            (5.715, 3.175), (6.35, 3.175)]
    return (f"\t(symbol {g.q(BASE)}\n\t\t(pin_names (offset 0.508))\n"
            "\t\t(exclude_from_sim no) (in_bom yes) (on_board yes)\n"
            + c.text_property("Reference", "X", *POS[0]) + c.text_property("Value", BASE, *POS[1])
            + P("Footprint", "", 0, 0) + P("Datasheet", "~", 0, 0)
            + P("Description", "Abracon CMOS crystal oscillator, generic", 0, 0)
            + c.text_property("Spec", "", *POS[2])
            + P("ki_keywords", "crystal clock oscillator XO Abracon", 0, 0)
            + P("ki_fp_filters", "Oscillator_Abracon_*", 0, 0)
            + f"\t\t(symbol {g.q(BASE + '_0_1')}\n"
              "\t\t\t(rectangle (start -7.62 5.08) (end 7.62 -5.08)\n"
              "\t\t\t\t(stroke (width 0.254) (type default)) (fill (type background)))\n"
              f"\t\t\t(polyline (pts {' '.join(f'(xy {g.f(x)} {g.f(y)})' for x, y in wave)})\n"
              "\t\t\t\t(stroke (width 0) (type default)) (fill (type none)))\n\t\t)\n"
            + f"\t\t(symbol {g.q(BASE + '_1_1')}\n"
            + c.pin("1", "Tri-State", "input", -10.16, 0, 0, 2.54) + c.pin("2", "GND", "power_in", 0, -7.62, 90, 2.54)
            + c.pin("3", "OUT", "output", 10.16, 0, 180, 2.54) + c.pin("4", "VDD", "power_in", 0, 7.62, 270, 2.54)
            + "\t\t)\n\t)\n")


def part_symbol(p: dict, P: dict) -> str:
    k = P[p["package"]]
    mhz = f"{g.f(p['freq']) if round(p['freq'], 3) == p['freq'] else repr(p['freq'])} MHz"
    vdd = f"{g.num(p['vdd'], 1)} V"
    size = f"{g.num(k['body_l'], 1)}x{g.num(k['body_w'], 1)}x{g.num(k['height'], 1)} mm"
    fields = [("Manufacturer", "Abracon"), ("MPN", p["mpn"]), ("Frequency", mhz), ("Supply voltage", vdd),
              ("Supply voltage range", p["range"]), ("Supply current max", f"{g.num(p['idd'])} mA"),
              ("Stability", f"±{p['stab']} ppm overall"), ("Operating temperature", p["temp"]),
              ("Output", "CMOS, 15 pF max"), ("Duty cycle", p["duty"]),
              ("Standby current max", f"{p['standby']} uA"), ("Enable", "high or open: running; low: off, output high-Z"),
              ("Size", size), ("Pinout", PINOUT), ("Packing", p["packing"]), ("Also written", p["also"]),
              ("Series", p["series"])]
    descr = (f"{mhz} CMOS oscillator, {vdd}, ±{p['stab']} ppm over {p['temp']}, {g.num(p['idd'])} mA max, "
             f"tri-state, {size} Abracon {p['series']}")
    return c.part_symbol(p["mpn"], BASE, "X", POS, f"{LIB}:{footprint_name(p['package'], P)}", p["datasheet"], descr,
                         f"{mhz.replace(' ', '')} {vdd.replace(' ', '')}", fields,
                         " ".join(x for x in (f"crystal clock oscillator XO {mhz.replace(' ', '')} Abracon {p['series']}",
                                              p["also"]) if x))


def main() -> None:
    ap = argparse.ArgumentParser(description="Generate the Abracon oscillator libraries.")
    ap.add_argument("--out", type=Path, default=HERE, help="write symbols/ and footprints/ here instead")
    ap.add_argument("--3d-path", dest="model_root", default=MODEL_ROOT, help="model folder written into the footprints")
    a = ap.parse_args()
    P, parts = load()
    fpdir = a.out / "footprints" / f"{LIB}.pretty"
    fpdir.mkdir(parents=True, exist_ok=True)
    for old in fpdir.glob("*.kicad_mod"):
        old.unlink()
    used = sorted({p["package"] for p in parts})
    for k in used:
        name = footprint_name(k, P)
        (fpdir / f"{name}.kicad_mod").write_text(c.footprint(
            name, P[k], f"{a.model_root.rstrip('/')}/{LIB}.3dshapes",
            f"Abracon {k} oscillator, {g.num(P[k]['body_l'], 1)} x {g.num(P[k]['body_w'], 1)} mm, "
            f"{g.num(P[k]['height'], 1)} mm high, Abracon recommended land pattern",
            f"crystal oscillator XO SMD Abracon {k}"))
    (a.out / "symbols").mkdir(parents=True, exist_ok=True)
    (a.out / "symbols" / f"{LIB}.kicad_sym").write_text(
        c.library(base_symbol() + "".join(part_symbol(p, P) for p in parts)))
    print(f"{len(parts)} oscillators, {len(used)} footprints")


if __name__ == "__main__":
    main()
