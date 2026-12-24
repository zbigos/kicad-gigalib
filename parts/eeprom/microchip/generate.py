#!/usr/bin/env python3
"""Generate the symbols and footprints of Microchip's serial EEPROMs from data/eeprom.toml (see common/ic.py)."""
import sys
import tomllib
from collections.abc import Iterator
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from common import ic  # noqa: E402

LIB, FPLIB = "Microchip_EEPROM", "Microchip_EEPROM_Packages"
HALF = 10.16                            # of the body
SIDES = [("CS", "input", "L", 0), ("CLK", "input", "L", 1), ("DI", "input", "L", 2), ("DO", "tri_state", "L", 3),
         ("VCC", "power_in", "R", 0), ("ORG", "input", "R", 1), ("NC", "no_connect", "R", 2), ("VSS", "power_in", "R", 3)]


def load() -> dict:
    return tomllib.loads((HERE / "data" / "eeprom.toml").read_text(encoding="utf-8"))


def part_numbers(d: dict) -> Iterator[tuple[str, str, str, str, str, str]]:
    """(part number, series, version, package, temperature, pinout) from the ordering code."""
    for series, s in d["series"].items():
        for version in d["versions"]:
            for key, p in d["packages"].items():
                if version not in p.get("versions", d["versions"]):
                    continue
                for temp in s["temps"]:
                    if temp == "E" and series + version not in p.get("extended", [series + version]):
                        continue
                    for x, pinout in (("", p["pinout"]), ("X", "rotated")) if key == "SN" else (("", p["pinout"]),):
                        for reel in p["reel"]:
                            yield f"{series}{version}{x}{reel}-{temp}/{key}", series, version, key, temp, pinout


def pins(d: dict, pinout: str, version: str, thermal: bool) -> list:
    """The pins of the 8-pin packages without a function on the A and B versions, and the thermal pad, are not connected inside."""
    numbers, out, free = d["pinouts"][pinout], [], []
    for name, kind, side, row in SIDES:
        if name not in numbers:
            continue
        if name == "NC" or (name == "ORG" and version != "C"):
            free.append(numbers[name])
        else:
            out.append([[numbers[name]], name, kind, side, row])
    if thermal:
        out.append([["9"], "EP", "passive", "R", 2])
    return out, free


def main() -> None:
    d = load()
    label = ("EEPROM", d["manufacturer"], "2 kbit")         # in the symbols and on the board
    ic.write_footprints(HERE, FPLIB, d["packages"], "Microchip", label)
    bases, bodies, parts = {}, "", ""
    rows = list(part_numbers(d))
    art = "".join(ic.text(s, 0, 0.5 + i, 1) for i, s in enumerate(label))
    for mpn, series, version, key, temp, pinout in rows:
        p, v, s = d["packages"][key], d["versions"][version], d["series"][series]
        shown, free = pins(d, pinout, version, "ep" in p)
        base = f"U_EEPROM_93xx{'AB' if v['fixed'] else 'C'}_{pinout}" + ("_EP" if "ep" in p else "")
        if base not in bases:
            symbol, bases[base] = ic.base_symbol(base, shown, HALF, "EEPROM Microwire serial", art=art)
            # the free pins stay on the symbol, hidden, so that no pad is unknown to it
            hidden = "".join(ic._pin("no_connect", HALF, -2.54 * (4 + 0 * i), 180, "NC", n, True) for i, n in enumerate(free))
            bodies += symbol.replace("\t\t)\n\t)\n", hidden + "\t\t)\n\t)\n") if hidden else symbol
        full = shown + [[free, "NC", "", "R", 0]] if free else shown
        vmax = "5.5 V"
        fields = [("Manufacturer", d["manufacturer"]), ("MPN", mpn), ("Function", "Microwire EEPROM"), ("Pinout", ic.pinout(full)),
                  ("Capacity", "2 kbit"), ("Organization", v["org"]), ("Vin min", s["vmin"]), ("Vin max", vmax), ("Package", p["title"]),
                  ("Operating temperature", d["temperature"][temp]), ("Packing", "T&R" if mpn.split("-")[0].endswith("T") else "standard"),
                  ("Series", series)]
        parts += ic.part_symbol(base, bases[base], mpn, f"{FPLIB}:{p['name']}", d["datasheet_url"],
                                f"2 kbit Microwire EEPROM, {v['org']}, {s['vmin'].split()[0]}-{vmax}, {p['title']}"
                                + (", rotated pinout" if pinout == "rotated" else ""),
                                f"2 kbit {'x8' if version == 'A' else 'x16' if version == 'B' else 'x8/x16'}", fields, f"EEPROM Microwire serial {series}{version}")
    if len({r[0] for r in rows}) != len(rows):
        raise SystemExit("duplicate part numbers")
    ic.write_library(HERE / "symbols" / f"{LIB}.kicad_sym", bodies + parts)
    print(f"{len(rows)} parts, {len(bases)} base symbols, {len(d['packages'])} footprints")


if __name__ == "__main__":
    main()
