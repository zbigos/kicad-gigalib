#!/usr/bin/env python3
"""Generate the KiCad libraries for TI series voltage references (REF30, REF34, REF50).

Reads data/parts.csv (orderable addenda of the datasheets) and writes symbols/ and footprints/.

    python parts/reference/ti/generate.py
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from common import ti_ic as ic  # noqa: E402

G = ic.G
LIB, FPLIB = "TI_Reference", "TI_Reference_Packages"
I, O, PW, PV, NC = "input", "output", "power_in", "passive", "no_connect"
DATASHEET = {"REF30": "https://www.ti.com/lit/pdf/SBVS032",
             "REF34": "https://www.ti.com/lit/pdf/SBAS804", "REF50": "https://www.ti.com/lit/pdf/SBOS410"}

# pin-outs, from "Pin Configuration and Functions": left, right, bottom (number, name, type), hidden NC
PINOUTS = {
    "REF30": ([(1, "IN", PW)], [(2, "OUT", O)], [(3, "GND", PW)], []),
    "REF34": ([(4, "IN", PW), (3, "EN", I)], [(6, "OUT_F", O), (5, "OUT_S", I)],
              [(1, "GND_F", PW), (2, "GND_S", PW)], []),
    "REF34T": ([(4, "IN", PW)], [(6, "VOUT", O)], [(2, "GND", PW)], [(1, "NC"), (3, "NC"), (5, "NC")]),
    "REF50": ([(2, "VIN", PW)], [(6, "VOUT", O), (3, "TEMP", O), (5, "TRIM/NR", PV)], [(4, "GND", PW)],
              [(1, "DNC"), (8, "DNC"), (7, "NC")]),
    "REF50E": ([(2, "VIN", PW), (1, "EN", I)], [(6, "VOUT", O), (3, "TEMP", O), (5, "NR", PV)],
               [(4, "GND", PW)], [(8, "DNC"), (7, "NC")]),
}
HALF_W = 10.16
AT = (-HALF_W, 4 * G)             # Reference; Value and Spec go below it, all above the box


def base_symbol(base: str) -> str:
    left, right, bottom, nc = PINOUTS[base]
    bot = -(max(len(left), len(right)) + 4) * G          # room for the names of the bottom pins
    body = ic.rect(-HALF_W, 0, HALF_W, bot)
    for i, p in enumerate(left):
        body += ic.pin(*p, -HALF_W - G, -(i + 1) * G, 0)
    for i, p in enumerate(right):
        body += ic.pin(*p, HALF_W + G, -(i + 1) * G, 180)
    xs = [0.0] if len(bottom) == 1 else [-2 * G, 2 * G]
    for x, p in zip(xs, bottom):
        body += ic.pin(*p, x, bot - G, 90)
    for num, name in nc:
        body += ic.pin(num, name, NC, -HALF_W, bot, 0)
    return ic.base_symbol(f"U_REF_{base}", [body], AT, "Series voltage reference", "SOT?23* SOIC*3.9x4.9* VSSOP*")


def part_symbol(r: dict) -> str:
    left, right, bottom, nc = PINOUTS[r["base"]]
    pins = sorted([p[:2] for p in left + right + bottom] + nc)
    pinout = " ".join(f"{n}:{name}" for n, name in pins)
    fields = [("Manufacturer", "Texas Instruments"), ("MPN", r["mpn"]), ("Function", "Series voltage reference"),
              ("Pinout", pinout), ("Vout", f"{r['vout']} V"), ("Accuracy", f"{r['accuracy']} %"),
              ("Temperature coefficient", f"{r['tempco']} ppm/C"), ("Vin max", f"{r['vin_max']} V"),
              ("Iout", f"{r['iout_ma']} mA"), ("Package", ic.package(r["package"])["name"]),
              ("Operating temperature", r["temp"]), ("Packing", r["packing"]), ("Series", r["series"])]
    return ic.part_symbol(r["mpn"], f"U_REF_{r['base']}", AT, FPLIB, r["package"],
                          f"{r['vout']} V series voltage reference, {r['accuracy']} %, {r['tempco']} ppm/C",
                          f"{r['vout']}V {r['accuracy']}% VREF", DATASHEET[r["series"]],
                          f"voltage reference vref {r['series']} TI", fields)


def main() -> None:
    ap = argparse.ArgumentParser(description="Generate the TI voltage reference libraries.")
    ap.add_argument("--out", type=Path, default=HERE)
    out = ap.parse_args().out
    rows = sorted(ic.read_parts(HERE), key=lambda r: (r["series"], float(r["vout"]), r["mpn"]))
    keys = sorted({r["package"] for r in rows})
    specs = ic.footprints(HERE, FPLIB, keys, out)
    bases = [base_symbol(b) for b in PINOUTS]
    ic.write_library(out, LIB, bases + [part_symbol(r) for r in rows], specs, HERE)
    print(f"{len(rows)} references, {len(bases)} base symbols, {len(keys)} footprints")


if __name__ == "__main__":
    main()
