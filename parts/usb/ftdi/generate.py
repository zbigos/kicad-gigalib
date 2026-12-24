#!/usr/bin/env python3
"""Generate the symbols and footprints of FTDI's USB bridges from data/usb.toml (see common/ic.py)."""
import sys
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from common import ic  # noqa: E402
from common.flash import land  # noqa: E402  (IPC-7351B)

LIB, FPLIB = "FTDI_USB", "FTDI_USB_Packages"


def load() -> dict:
    d = tomllib.loads((HERE / "data" / "usb.toml").read_text(encoding="utf-8"))
    for p in d["packages"].values():
        row, length, width = land(p["ipc"] | {"style": p["style"]})
        p.update(pad=[length, min(width, p["pitch"] - 0.2)], row=[row, row])        # at least 0.2 mm between pads
    return d


def main() -> None:
    d = load()
    ic.write_footprints(HERE, FPLIB, d["packages"], "FTDI")
    out, bases = "", {}
    for r in d["parts"]:
        p, base = d["packages"][r["package"]], f"U_USB_Bridge_FT232H_{r['package']}"
        pins = [[[*n, d["ep_pin"]] if name == "GND" and "ep" in p else n, name, *rest] for n, name, *rest in d["pins"]]
        if base not in bases:
            symbol, bases[base] = ic.base_symbol(base, pins, 17.78, "USB FIFO UART JTAG MPSSE bridge", text_x=20.32)
            out += symbol
        fields = [("Manufacturer", d["manufacturer"]), ("MPN", r["mpn"]), ("Function", d["function"]), ("Pinout", ic.pinout(pins)),
                  ("Vin min", d["vin_min"]), ("Vin max", d["vin_max"]), ("Vio", d["vio"]), ("Package", p["title"]),
                  ("Operating temperature", d["temperature"]), ("Packing", r["packing"]), ("Series", "FT232H")]
        out += ic.part_symbol(base, bases[base], r["mpn"], f"{FPLIB}:{p['name']}", d["datasheet_url"],
                              f"{d['description']}, {p['title'].split(',')[0]}", "USB 2.0 HS to FIFO", fields, "USB FIFO UART JTAG MPSSE FTDI FT232H")
    ic.write_library(HERE / "symbols" / f"{LIB}.kicad_sym", out)
    print(f"{len(d['parts'])} parts, {len(d['packages'])} footprints")


if __name__ == "__main__":
    main()
