#!/usr/bin/env python3
"""Generate the KiCad libraries for the TI LMK1C110x LVCMOS clock buffers.

Reads data/parts.csv (orderable addendum of the datasheet) and writes symbols/ and footprints/.

    python parts/clock/ti/generate.py
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from common import ti_ic as ic  # noqa: E402

G = ic.G
LIB, FPLIB = "TI_Clock", "TI_Clock_Packages"
I, O, PW, PV = "input", "output", "power_in", "passive"
DATASHEET = "https://www.ti.com/lit/pdf/SNAS814"

# SNAS814A table 5-1: (CLKIN, 1G), Y0.., VDD, GND
PINS = {
    "1106": ((1, 2), (3, 14, 11, 13, 6, 9), (5, 8, 12), (4, 7, 10)),
    "1108": ((1, 2), (3, 16, 13, 15, 6, 11, 8, 9), (5, 10, 14), (4, 7, 12)),
}
HALF_W = 12.7
AT = (HALF_W / 2 + G, 4 * G)          # Reference, clear of the VDD pins; Value and Spec below it


def names(base: str) -> dict[int, str]:
    (clkin, oe), outs, vdd, gnd = PINS[base]
    return {clkin: "CLKIN", oe: "1G", **{n: f"Y{i}" for i, n in enumerate(outs)},
            **{n: "VDD" for n in vdd}, **{n: "GND" for n in gnd}}


def drawing(outputs: int) -> str:
    """What the part does (SNAS814A table 8-1): CLKIN and 1G gated, then one driver per output."""
    def line(*pts) -> str:
        return ic.poly(*pts, w=0.254, fill="none")

    def dot(x: float, y: float) -> str:
        return ic.poly((x - 0.3, y), (x, y + 0.3), (x + 0.3, y), (x, y - 0.3), (x - 0.3, y), w=0.254, fill="outline")

    mid, rows = -3 * G, [-(2 * i + 3) * G for i in range(outputs)]        # the gate sits on Y0's row
    # AND gate: flat back at x = -5.08, round nose
    r, cx = 1.5 * G, -5.08
    nose = [(cx + r * math.sin(math.radians(a)) * 0.8, mid + r * math.cos(math.radians(a))) for a in range(0, 181, 15)]
    out = ic.poly((cx, mid - r), (cx, mid + r), *nose, (cx, mid - r), w=0.254, fill="none")
    out += line((-6.096, -2 * G), (cx, -2 * G)) + line((-8.89, -4 * G), (cx, -4 * G))
    bus = G
    out += line((cx + 0.8 * r, mid), (bus, mid)) + line((bus, rows[0]), (bus, rows[-1]))
    for y in rows:
        out += line((bus, y), (4.318, y))
        out += line((4.318, y + 0.889), (6.604, y), (4.318, y - 0.889), (4.318, y + 0.889))
        out += line((6.604, y), (9.144, y))
    return out + "".join(dot(bus, y) for y in rows[:-1])


def base_symbol(base: str) -> str:
    (clkin, oe), outs, vdd, gnd = PINS[base]
    bot = -(2 * len(outs) + 2) * G                   # outputs two grid steps apart
    body = ic.rect(-HALF_W, 0, HALF_W, bot)
    body += ic.pin(clkin, "CLKIN", I, -HALF_W - G, -2 * G, 0) + ic.pin(oe, "1G", I, -HALF_W - G, -4 * G, 0)
    for i, num in enumerate(outs):
        body += ic.pin(num, f"Y{i}", O, HALF_W + G, -(2 * i + 3) * G, 180)
    body += drawing(len(outs))
    # the supply pins of one name are stacked: one is shown, the rest lie under it
    for i, (up, down) in enumerate(zip(vdd, gnd)):
        kind, under = (PW, False) if i == 0 else (PV, True)
        body += ic.pin(up, "VDD", kind, 0, G, 270, hidden=under) + ic.pin(down, "GND", kind, 0, bot - G, 90, hidden=under)
    return ic.base_symbol(f"U_CLK_LMK1C{base}", [body], AT, "LVCMOS clock fan-out buffer", "TSSOP*4.4x5*")


def part_symbol(r: dict) -> str:
    pinout = " ".join(f"{n}:{name}" for n, name in sorted(names(r["base"]).items()))
    fields = [("Manufacturer", "Texas Instruments"), ("MPN", r["mpn"]), ("Function", "Clock fan-out buffer"),
              ("Pinout", pinout), ("Outputs", r["outputs"]), ("Output type", "LVCMOS"),
              ("Supply voltage", "1.8 / 2.5 / 3.3 V"), ("Input max", "3.6 V"), ("Frequency max", f"{r['fmax']} MHz"),
              ("Output impedance", "50 Ohm at 3.3 V"), ("Package", ic.package(r["package"])["name"]),
              ("Operating temperature", r["temp"]), ("Packing", r["packing"]), ("Series", r["series"])]
    return ic.part_symbol(r["mpn"], f"U_CLK_LMK1C{r['base']}", AT, FPLIB, r["package"],
                          f"1:{r['outputs']} LVCMOS clock buffer, DC to {r['fmax']} MHz, 1.8 to 3.3 V",
                          f"1:{r['outputs']} CLK BUF", DATASHEET,
                          f"clock buffer fanout LVCMOS {r['series']} TI", fields)


def main() -> None:
    ap = argparse.ArgumentParser(description="Generate the TI clock buffer libraries.")
    ap.add_argument("--out", type=Path, default=HERE)
    out = ap.parse_args().out
    rows = ic.read_parts(HERE)
    keys = sorted({r["package"] for r in rows})
    specs = ic.footprints(HERE, FPLIB, keys, out)
    bases = [base_symbol(b) for b in PINS]
    ic.write_library(out, LIB, bases + [part_symbol(r) for r in rows], specs, HERE)
    print(f"{len(rows)} clock buffers, {len(bases)} base symbols, {len(keys)} footprints")


if __name__ == "__main__":
    main()
