#!/usr/bin/env python3
"""Generate the KiCad libraries for Abracon crystals.

Reads data/series.toml, data/packages.toml and data/parts/*.csv and writes,
next to this file:

    symbols/Abracon_Crystals.kicad_sym
    footprints/Abracon_Crystals.pretty/

Every rating is decoded from the part number with the datasheet's ordering
code. A part number that doesn't fit the code stops the script.
Python 3.11+, standard library only.

    python parts/crystals/abracon/generate.py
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
LIB = "Abracon_Crystals"
BASE = "Y_Abracon"
MODEL_ROOT = f"${{GIGALIB_DIR}}/{HERE.relative_to(REPO).as_posix()}/3dmodels"
POS = (1.905, 5.08), (1.905, 3.175), (1.905, -3.175)       # Reference, Value, Spec
PINOUT = "1:XTAL 2:GND 3:XTAL 4:GND"


def load_packages() -> dict:
    raw = tomllib.loads((DATA / "packages.toml").read_text())
    return {k: {**(raw[p["copy"]] if "copy" in p else {}), **p} for k, p in raw.items()}


def load():
    series = tomllib.loads((DATA / "series.toml").read_text())
    special = series.pop("special")
    rows = [r for f in sorted((DATA / "parts").glob("*.csv")) for r in csv.DictReader(f.read_text().splitlines())]
    if len(rows) != len({r["mpn"] for r in rows}):
        raise SystemExit("duplicate part numbers")
    parts = []
    for r in rows:
        m = r["mpn"]
        parts.append({**({"mpn": m, **special[m]} if m in special else decode(m, series)), "also": r["also"]})
    return load_packages(), sorted(parts, key=lambda p: (p["package"], p["freq"], p["mpn"]))


def decode(mpn: str, series: dict) -> dict:
    """ABM8-12.000MHZ-12-R40-B1U-T: series, frequency, load capacitance, ESR, temperature + tolerance +
    stability, packing. Everything behind the frequency is optional."""
    def bad(why):
        raise ValueError(f"{mpn}: {why}")
    m = re.fullmatch(r"(ABM\d+)-(\d+\.\d{3,6})MHZ((?:-[A-Z\d.]+)*)", mpn)
    if not m:
        bad("not in the ordering code")
    name = next((k for k, s in series.items() if m[1] in s["variants"]), None) or bad("unknown series")
    s, freq, opt = series[name], float(m[2]), m[3].split("-")[1:]
    if not s["freq"][0] <= freq <= s["freq"][1]:
        bad("frequency out of range")
    pack = opt.pop() if opt and opt[-1] in s["packing"] else ""
    cl, esr = s["cl"], None
    if opt and re.fullmatch(r"\d+(\.\d+)?", opt[0]) and float(opt[0]) >= s["cl_min"]:
        if len(opt) == 1 and opt[0] in s["tol"]:
            bad(f"{opt[0]} can be a load capacitance or a tolerance")
        cl = float(opt.pop(0))
    elif opt and opt[0] == "S":
        cl = "series"
        opt.pop(0)
    if opt and re.fullmatch(r"R\d+", opt[0]):
        esr = int(opt.pop(0)[1:])
    if name == "ABM10":
        o = re.fullmatch(r"([1734]?)(?:([A-Z])(\d+))?", "".join(opt))
        tol, temp, stab = (o[1], o[2] or "", o[3] or "") if o else bad("options")
    else:
        o = re.fullmatch(r"([A-Z]?)(\d?)([A-Z]?)", "".join(opt)) or bad("options")
        temp, tol, stab = o.groups()
        if temp and not tol and not stab and temp not in s["temp"]:       # only a stability letter
            temp, stab = "", temp
    for what, key in (("temp", temp), ("tol", tol), ("stab", stab)):
        if key not in s[what]:
            bad(f"{what} code {key}")
    if temp not in s["stab_only"].get(stab, [temp]) or stab not in s["temp_only"].get(temp, [stab]):
        bad("temperature and stability don't go together")
    return {"mpn": mpn, "package": m[1], "datasheet": s["datasheet"], "freq": freq, "cl": cl,
            "esr": esr or c.in_range(s["esr"], freq), "tol": s["tol"][tol], "stab": s["stab"][stab],
            "temp": s["temp"][temp], "c0": s["c0"], "drive": s["drive"], "aging": s["aging"],
            "overtone": freq >= s.get("overtone_from", 1e9), "packing": s["packing"][pack]}


def footprint_name(package: str, P: dict) -> str:
    return f"Crystal_Abracon_{package}_{g.num(P[package]['body_l'], 1)}x{g.num(P[package]['body_w'], 1)}"


def base_symbol() -> str:
    def poly(*pts, w=0):
        return (f"\t\t\t(polyline (pts {' '.join(f'(xy {g.f(x)} {g.f(y)})' for x, y in pts)})\n"
                f"\t\t\t\t(stroke (width {w}) (type default)) (fill (type none)))\n")
    # same drawing and pin positions as KiCad's Crystal_GND24_Small
    art = ("\t\t\t(rectangle (start -0.762 -1.524) (end 0.762 1.524)\n"
           "\t\t\t\t(stroke (width 0) (type default)) (fill (type none)))\n"
           + "".join(poly((s * 1.27, -0.762), (s * 1.27, 0.762), w=0.381) for s in (-1, 1))
           + "".join(poly((-1.27, s * 1.27), (-1.27, s * 1.905), (1.27, s * 1.905), (1.27, s * 1.27)) for s in (-1, 1)))
    P = g.symbol_property
    return (f"\t(symbol {g.q(BASE)}\n\t\t(pin_numbers hide) (pin_names (offset 1.016) hide)\n"
            "\t\t(exclude_from_sim no) (in_bom yes) (on_board yes)\n"
            + c.text_property("Reference", "Y", *POS[0]) + c.text_property("Value", BASE, *POS[1])
            + P("Footprint", "", 0, 0) + P("Datasheet", "~", 0, 0)
            + P("Description", "Abracon crystal, two pads grounded, generic", 0, 0)
            + c.text_property("Spec", "", *POS[2])
            + P("ki_keywords", "quartz crystal Abracon", 0, 0) + P("ki_fp_filters", "Crystal_Abracon_*", 0, 0)
            + f"\t\t(symbol {g.q(BASE + '_0_1')}\n{art}\t\t)\n\t\t(symbol {g.q(BASE + '_1_1')}\n"
            + "".join(c.pin(n, name, "passive", x, y, rot, length, num_size=0.762) for n, name, x, y, rot, length in (
                ("1", "1", -2.54, 0, 0, 1.27), ("2", "GND", 0, 2.54, 270, 0.635),
                ("3", "3", 2.54, 0, 180, 1.27), ("4", "GND", 0, -2.54, 90, 0.635)))
            + "\t\t)\n\t)\n")


def part_symbol(p: dict, P: dict) -> str:
    k = P[p["package"]]
    mhz = f"{g.f(p['freq']) if round(p['freq'], 3) == p['freq'] else repr(p['freq'])} MHz"
    cl = "series" if p["cl"] == "series" else f"{g.num(p['cl'])} pF"
    size = f"{g.num(k['body_l'], 1)}x{g.num(k['body_w'], 1)}x{g.num(k['height'], 1)} mm"
    mode = "3rd overtone" if p.get("overtone") else "fundamental"
    fields = [("Manufacturer", "Abracon"), ("MPN", p["mpn"]), ("Frequency", mhz), ("Load capacitance", cl),
              ("ESR max", f"{p['esr']} Ohm" if p["esr"] else ""), ("Tolerance", f"±{p['tol']} ppm at 25 C"),
              ("Stability", f"±{p['stab']} ppm over temperature"), ("Operating temperature", p["temp"]),
              ("Mode", mode), ("Shunt capacitance", f"{g.num(p['c0'])} pF max"),
              ("Drive level", f"{p['drive']} uW max"), ("Aging", f"±{p['aging']} ppm first year"), ("Size", size),
              ("Pinout", PINOUT), ("Packing", p["packing"]), ("Also written", p["also"]), ("Series", p["package"])]
    descr = (f"{mhz} crystal, {'series resonant' if cl == 'series' else 'CL ' + cl}, ±{p['tol']} ppm at 25 C, "
             f"±{p['stab']} ppm over {p['temp']}, {size} Abracon {p['package']}")
    return c.part_symbol(p["mpn"], BASE, "Y", POS, f"{LIB}:{footprint_name(p['package'], P)}", p["datasheet"], descr,
                         f"{mhz.replace(' ', '')} {cl.replace(' ', '')}", fields,
                         " ".join(x for x in (f"quartz crystal {mhz.replace(' ', '')} Abracon {p['package']}", p["also"]) if x))


def main() -> None:
    ap = argparse.ArgumentParser(description="Generate the Abracon crystal libraries.")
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
            f"Abracon {k} crystal, {g.num(P[k]['body_l'], 1)} x {g.num(P[k]['body_w'], 1)} mm, "
            f"{g.num(P[k]['height'], 1)} mm high max, Abracon recommended land pattern",
            f"crystal quartz SMD Abracon {k}"))
    (a.out / "symbols").mkdir(parents=True, exist_ok=True)
    (a.out / "symbols" / f"{LIB}.kicad_sym").write_text(
        c.library(base_symbol() + "".join(part_symbol(p, P) for p in parts)))
    print(f"{len(parts)} crystals, {len(used)} footprints")


if __name__ == "__main__":
    main()
