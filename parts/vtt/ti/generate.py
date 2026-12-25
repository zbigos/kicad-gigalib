#!/usr/bin/env python3
"""Generate the symbols and footprints of TI's DDR VTT regulators from data/vtt.toml (see common/ic.py)."""
import sys
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from common import ic  # noqa: E402

LIB, FPLIB = "TI_VTT", "TI_VTT_Packages"


def load() -> dict:
    """The data file."""
    return tomllib.loads((HERE / "data" / "vtt.toml").read_text(encoding="utf-8"))


def main() -> None:
    """Write the footprint and one symbol per orderable part."""
    d = load()
    ic.write_footprints(HERE, FPLIB, d["packages"], "TI")
    p = d["packages"]["DRC0010J"]
    base = "U_VTT_TPS51200"
    keywords = "DDR VTT termination regulator sink source"
    out, places = ic.base_symbol(base, d["pins"], 10.16, keywords, text_x=0)
    for r in d["parts"]:
        fields = [("Manufacturer", d["manufacturer"]), ("MPN", r["mpn"]), ("Function", d["function"]),
                  ("Pinout", ic.pinout(d["pins"])), ("Vin min", d["vin_min"]), ("Vin max", d["vin_max"]),
                  ("VLDOIN", d["vldoin"]), ("REFIN", d["refin"]), ("Current limit", d["current_limit"]),
                  ("Package", p["title"]), ("Operating temperature", r["temperature"]), ("Marking", r["marking"]),
                  ("Packing", r["packing"]), ("Series", r["series"])]
        out += ic.part_symbol(base, places, r["mpn"], f"{FPLIB}:{p['name']}", r["datasheet"], r["description"], r["spec"],
                              fields, f"{keywords} TI {r['series']}")
    ic.write_library(HERE / "symbols" / f"{LIB}.kicad_sym", out)
    print(f"{len(d['parts'])} parts, {len(d['packages'])} footprints")


if __name__ == "__main__":
    main()
