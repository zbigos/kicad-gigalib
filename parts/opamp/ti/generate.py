#!/usr/bin/env python3
"""Generate the KiCad libraries for TI op amps (OPAx350, OPAx376, TLV900x).

Reads data/parts.csv (orderable addenda of the datasheets) and writes symbols/ and footprints/.

    python parts/opamp/ti/generate.py
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from common import ti_ic as ic  # noqa: E402

G = ic.G
LIB, FPLIB = "TI_OpAmp", "TI_OpAmp_Packages"
I, O, PW = "input", "output", "power_in"
# series: (datasheet, GBW, noise, supply min, supply max, keywords)
SERIES = {
    "OPAx350": ("https://www.ti.com/lit/ds/symlink/opa350.pdf", "38 MHz", "5 nV/rtHz", "2.7", "5.5", "high speed ADC driver"),
    "OPAx376": ("https://www.ti.com/lit/ds/symlink/opa376.pdf", "5.5 MHz", "7.5 nV/rtHz", "2.2", "5.5", "precision low noise"),
    "TLV900x": ("https://www.ti.com/lit/ds/symlink/tlv9001.pdf", "1 MHz", "27 nV/rtHz", "1.8", "5.5", "general purpose"),
}
# pin-outs, from "Pin Configuration and Functions": amplifiers as (out, -in, +in[, shutdown]),
# then V+, V-, and unconnected pins
PINOUTS = {
    "SINGLE_8": ([(6, 2, 3)], 7, 4, [1, 5, 8]),
    "SINGLE_5": ([(1, 4, 3)], 5, 2, []),
    "SINGLE_5ALT": ([(4, 3, 1)], 5, 2, []),
    "SINGLE_SHDN_SOT": ([(1, 4, 3, 5)], 6, 2, []),
    "SINGLE_SHDN_SC70": ([(4, 3, 1, 5)], 6, 2, []),
    "DUAL": ([(1, 2, 3), (7, 6, 5)], 8, 4, []),
    "DUAL_SHDN": ([(1, 2, 3, 5), (9, 8, 7, 6)], 10, 4, []),
    "QUAD": ([(1, 2, 3), (7, 6, 5), (8, 9, 10), (14, 13, 12)], 4, 11, []),
    "QUAD_DBQ": ([(1, 2, 3), (7, 6, 5), (10, 11, 12), (16, 15, 14)], 4, 13, [8, 9]),
}
AT = (2.54, 4 * G)


def amplifier(out: int, minus: int, plus: int, shdn: int | None = None) -> str:
    h = 5.08                              # one triangle for all, the size of KiCad's own op amps
    body = ic.poly((-h, h), (h, 0), (-h, -h), (-h, h))
    body += ic.text("+", 1.27 - h, 2.54) + ic.text("-", 1.27 - h, -2.54)
    body += ic.pin(plus, "~", I, -h - G, 2.54, 0) + ic.pin(minus, "~", I, -h - G, -2.54, 0)
    body += ic.pin(out, "~", O, h + G, 0, 180)
    if shdn:                                               # low = off; the pin meets the lower edge
        body += ic.pin(shdn, "~{SHDN}", I, 0, -7.62, 90, 5.08).replace(   # smaller name: fits inside
            '"~{SHDN}" (effects (font (size 1.27 1.27))))', '"~{SHDN}" (effects (font (size 1 1))))')
    return body


def base_symbol(base: str) -> str:
    amps, vp, vn, nc = PINOUTS[base]
    units = [amplifier(*a) for a in amps]
    hidden = "".join(ic.pin(n, "NC", "no_connect", -5.08, 0, 0) for n in nc)
    if len(amps) == 1:                                     # power pins on the amplifier itself
        units[0] += (ic.pin(vp, "V+", PW, -2.54, 7.62, 270, 3.81)     # pins end on the triangle
                     + ic.pin(vn, "V-", PW, -2.54, -7.62, 90, 3.81) + hidden)
    else:                                                  # KLC S3.8: a unit for the shared supply
        units.append(ic.rect(-2.54, 5.08, 2.54, -5.08) + ic.pin(vp, "V+", PW, 0, 7.62, 270)
                     + ic.pin(vn, "V-", PW, 0, -7.62, 90) + hidden)
    return ic.base_symbol(f"U_OPA_{base}", units, AT, "Operational amplifier",
                          "SOIC* VSSOP* TSSOP* SSOP* SOT?23* SC70*")


def pinout(base: str) -> str:
    amps, vp, vn, nc = PINOUTS[base]
    pins = {vp: "V+", vn: "V-"} | {n: "NC" for n in nc}
    for i, a in enumerate(amps):
        s = "" if len(amps) == 1 else "ABCD"[i]
        pins |= dict(zip(a, (f"OUT{s}", f"IN{s}-", f"IN{s}+", f"SHDN{s}")))
    return " ".join(f"{n}:{pins[n]}" for n in sorted(pins))


def part_symbol(r: dict) -> str:
    ds, gbw, noise, vmin, vmax, words = SERIES[r["series"]]
    ch = int(r["channels"])
    kind = {1: "Single", 2: "Dual", 4: "Quad"}[ch]
    fields = [("Manufacturer", "Texas Instruments"), ("MPN", r["mpn"]), ("Function", "Operational amplifier"),
              ("Pinout", pinout(r["base"])), ("Channels", str(ch)), ("GBW", gbw), ("Noise", noise),
              ("Vin min", f"{vmin} V"), ("Vin max", f"{vmax} V"), ("Rail to rail", "Input and output"),
              ("Package", ic.package(r["package"])["name"]), ("Operating temperature", r["temp"]),
              ("Packing", r["packing"]), ("Series", r["series"])]
    return ic.part_symbol(r["mpn"], f"U_OPA_{r['base']}", AT, FPLIB, r["package"],
                          f"{kind} {gbw} rail-to-rail op amp, {words}, {vmin} to {vmax} V",
                          f"{kind} {gbw} RRIO op amp", ds, f"opamp op amp {words} {r['series']} TI", fields)


def main() -> None:
    ap = argparse.ArgumentParser(description="Generate the TI op amp libraries.")
    ap.add_argument("--out", type=Path, default=HERE)
    out = ap.parse_args().out
    rows = sorted(ic.read_parts(HERE), key=lambda r: (r["series"], int(r["channels"]), r["mpn"]))
    keys = sorted({r["package"] for r in rows})
    specs = ic.footprints(HERE, FPLIB, keys, out)
    bases = [base_symbol(b) for b in PINOUTS]
    ic.write_library(out, LIB, bases + [part_symbol(r) for r in rows], specs, HERE)
    print(f"{len(rows)} op amps, {len(bases)} base symbols, {len(keys)} footprints")


if __name__ == "__main__":
    main()
