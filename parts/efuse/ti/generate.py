#!/usr/bin/env python3
"""Generate the symbol and footprint of TI's eFuse from data/efuse.toml (see common/ic.py)."""
import sys
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from common import ic  # noqa: E402

LIB, FPLIB = "TI_eFuse", "TI_eFuse_Packages"


def load() -> dict:
    """The part and package tables."""
    return tomllib.loads((HERE / "data" / "efuse.toml").read_text(encoding="utf-8"))


def main() -> None:
    """Write the library and the footprint."""
    d = load()
    ic.write_footprints(HERE, FPLIB, d["packages"], "TI")
    out = ""
    for r in d["parts"]:
        p, base = d["packages"][r["package"]], f"U_eFuse_{r["mpn"][:9]}"
        symbol, places = ic.base_symbol(base, r["pins"], 7.62, "eFuse")
        fields = [("Manufacturer", d["manufacturer"]), ("MPN", r["mpn"]), ("Function", r["function"]),
                  ("Pinout", ic.pinout(r["pins"])), ("Vin min", r["vin_min"]), ("Vin max", r["vin_max"]),
                  ("Iout", r["iout"]), ("Current limit", r["current_limit"]), ("Package", p["title"]),
                  ("Operating temperature", r["temperature"]), ("Marking", r["marking"]),
                  ("Packing", r["packing"]), ("Series", r["series"])]
        out += symbol + ic.part_symbol(base, places, r["mpn"], f"{FPLIB}:{p['name']}", d["datasheet_url"],
                                       r["description"], r["spec"], fields, f"{r['function'].replace(',', '')} TI {r['series']}")
    ic.write_library(HERE / "symbols" / f"{LIB}.kicad_sym", out)
    print(f"{len(d['parts'])} parts, {len(d['packages'])} footprints")


if __name__ == "__main__":
    main()
