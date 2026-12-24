#!/usr/bin/env python3
"""Generate the symbols and footprints of Diodes' buck converters from data/buck.toml (see common/ic.py)."""
import sys
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from common import ic  # noqa: E402

LIB, FPLIB = "Diodes_Buck", "Diodes_Buck_Packages"


def load() -> dict:
    return tomllib.loads((HERE / "data" / "buck.toml").read_text(encoding="utf-8"))


def main() -> None:
    d = load()
    ic.write_footprints(HERE, FPLIB, d["packages"], "Diodes")
    out = ""
    for r in d["parts"]:
        p, base = d["packages"][r["package"]], f"U_BUCK_{r['series']}"
        symbol, places = ic.base_symbol(base, r["pins"], 10.16, "buck step-down regulator", text_x=0, hide_nc=True)
        fields = [("Manufacturer", d["manufacturer"]), ("MPN", r["mpn"]), ("Function", r["function"]), ("Pinout", ic.pinout(r["pins"])),
                  ("Vin min", r["vin_min"]), ("Vin max", r["vin_max"]), ("Iout", r["iout"]), ("Frequency", r["frequency"]),
                  ("Vref", r["vref"]), ("Package", p["title"]), ("Operating temperature", r["temperature"]),
                  ("Marking", r["marking"]), ("Packing", r["packing"]), ("Series", r["series"])]
        out += symbol + ic.part_symbol(base, places, r["mpn"], f"{FPLIB}:{p['name']}", d["datasheet_url"], r["description"], r["spec"],
                                       fields, f"buck step-down regulator Diodes {r['series']}")
    ic.write_library(HERE / "symbols" / f"{LIB}.kicad_sym", out)
    print(f"{len(d['parts'])} parts, {len(d['packages'])} footprints")


if __name__ == "__main__":
    main()
