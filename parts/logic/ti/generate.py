#!/usr/bin/env python3
"""Generate the symbols and footprints of TI's SN74LVC244A from data/logic.toml (see common/ic.py)."""
import sys
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from common import ic  # noqa: E402
from common.kicad import f  # noqa: E402

LIB, FPLIB = "TI_Logic", "TI_Logic_Packages"
HALF = 10.16
ROWS = {"~{1OE}": 0, "1A1": 2, "1A2": 3, "1A3": 4, "1A4": 5, "~{2OE}": 7, "2A1": 9, "2A2": 10, "2A3": 11, "2A4": 12}


def load() -> dict:
    return tomllib.loads((HERE / "data" / "logic.toml").read_text(encoding="utf-8"))


def shape(*points: tuple, width: float = 0.1524) -> str:
    xy = " ".join(f"(xy {f(x)} {f(-ic.GRID * row)})" for x, row in points)
    return f"\t\t\t(polyline (pts {xy})\n\t\t\t\t(stroke (width {width}) (type default)) (fill (type none)))\n"


def drivers() -> str:
    """A triangle for each buffer, and the enable that runs through its group."""
    out = ""
    for group in "12":
        rows = [ROWS[f"{group}A{i}"] for i in range(1, 5)]
        for r in rows:
            out += shape((-1.27, r - 0.36), (1.27, r), (-1.27, r + 0.36), (-1.27, r - 0.36))
            out += shape((-4.318, r), (-1.27, r)) + shape((1.27, r), (4.318, r))
        top = ROWS[f"~{{{group}OE}}"]
        out += shape((-3.302, top), (0, top), (0, rows[0] - 0.18))
        for r, below in zip(rows, rows[1:]):
            out += shape((0, r + 0.18), (0, below - 0.18))
    return out


def pins(d: dict, column: int, pad: bool) -> list:
    number = {name: str(n[column]) for name, n in d["pins"].items()}
    out = [[[number[name]], name, "input", "L", row] for name, row in ROWS.items()]
    out += [[[number[name.replace("A", "Y")]], name.replace("A", "Y"), "tri_state", "R", row] for name, row in ROWS.items() if "A" in name]
    out += [[[number["VCC"]], "VCC", "power_in", "T", 2], [[number["GND"]], "GND", "power_in", "B", 0]]
    return out + ([[["21"], "PAD", "passive", "B", 1]] if pad else [])


def main() -> None:
    d = load()
    ic.write_footprints(HERE, FPLIB, d["packages"], "TI")
    out, bases = "", {}
    for r in d["parts"]:
        p = d["packages"][r["package"]]
        kind = "RWP" if r["package"].startswith("RWP") else "PAD" if "ep" in p else ""
        if kind not in bases:
            table = pins(d, int(kind == "RWP"), "ep" in p)
            name = f"U_LOGIC_{d['series']}" + (f"_{kind}" if kind else "")
            symbol, places = ic.base_symbol(name, table, HALF, "buffer driver level shifter translator", text_x=HALF + 7.62, art=drivers())
            out += symbol
            bases[kind] = name, places, ic.pinout(table)
        name, places, pinout = bases[kind]
        fields = [("Manufacturer", d["manufacturer"]), ("MPN", r["mpn"]), ("Function", d["function"]), ("Pinout", pinout),
                  ("Channels", d["channels"]), ("Output type", d["output"]), ("Vin min", d["vin_min"]), ("Vin max", d["vin_max"]),
                  ("Input max", d["input_max"]), ("Package", p["title"]), ("Operating temperature", d["temperature"]),
                  ("Marking", r["marking"]), ("Packing", r["packing"]), ("Series", d["series"])]
        out += ic.part_symbol(name, places, r["mpn"], f"{FPLIB}:{p['name']}", d["datasheet_url"],
                              f"Octal buffer, 3-state, 1.65 to 3.6 V, inputs up to 5.5 V, {p['title'].split(' (')[0]}", "Octal buffer",
                              fields, f"buffer driver level shifter translator 74244 LVC TI {d['series']}")
    ic.write_library(HERE / "symbols" / f"{LIB}.kicad_sym", out)
    print(f"{len(d['parts'])} parts, {len(bases)} base symbols, {len(d['packages'])} footprints")


if __name__ == "__main__":
    main()
