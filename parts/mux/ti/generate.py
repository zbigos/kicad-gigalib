#!/usr/bin/env python3
"""Generate the symbols and footprints of TI's analog multiplexers from data/mux.toml (see common/ic.py)."""
import sys
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from common import ic  # noqa: E402
from common.kicad import f  # noqa: E402

LIB, FPLIB = "TI_Mux", "TI_Mux_Packages"
HALF = 10.16


def load() -> dict:
    return tomllib.loads((HERE / "data" / "mux.toml").read_text(encoding="utf-8"))


def line(*points: tuple) -> str:
    xy = " ".join(f"(xy {f(x)} {f(-ic.GRID * row)})" for x, row in points)
    return f"\t\t\t(polyline (pts {xy})\n\t\t\t\t(stroke (width 0.1524) (type default)) (fill (type none)))\n"


def switches(pins: list) -> str:
    """Four switches to DA and four to DB, all open."""
    rows = {p[1]: p[4] for p in pins if p[3] in "LR"}
    out, bus = "", 1.27
    for side in "AB":
        ins = [rows[f"S{i}{side}"] for i in range(1, 5)]
        for r in ins:
            out += line((-4.572, r), (-3.048, r)) + line((-3.048, r), (-1.27, r - 0.5)) + line((-1.016, r), (bus, r))
        out += line((bus, ins[0]), (bus, ins[-1])) + line((bus, rows[f"D{side}"]), (6.096, rows[f"D{side}"]))
    return out


def main() -> None:
    d = load()
    ic.write_footprints(HERE, FPLIB, d["packages"], "TI")
    out = ""
    for r in d["parts"]:
        p, base = d["packages"][r["package"]], f"U_MUX_{r['series']}"
        symbol, places = ic.base_symbol(base, r["pins"], HALF, "analog multiplexer switch", "UQFN*1.8x2.6*", text_x=HALF + 2.54,
                                        art=switches(r["pins"]))
        fields = [("Manufacturer", d["manufacturer"]), ("MPN", r["mpn"]), ("Function", r["function"]), ("Pinout", ic.pinout(r["pins"])),
                  ("Configuration", r["configuration"]), ("Supply voltage", r["supply"]), ("VSS min", r["vss_min"]),
                  ("On-resistance", r["ron"]), ("Leakage max", r["leakage"]), ("On capacitance", r["con"]),
                  ("Charge injection", r["charge"]), ("Package", p["title"]), ("Operating temperature", r["temperature"]),
                  ("Marking", r["marking"]), ("Packing", r["packing"]), ("Series", r["series"])]
        out += symbol + ic.part_symbol(base, places, r["mpn"], f"{FPLIB}:{p['name']}", d["datasheet_url"], r["description"], r["spec"],
                                       fields, f"analog multiplexer switch differential 4:1 TI {r['series']}")
    ic.write_library(HERE / "symbols" / f"{LIB}.kicad_sym", out)
    print(f"{len(d['parts'])} parts, {len(d['packages'])} footprints")


if __name__ == "__main__":
    main()
