#!/usr/bin/env python3
"""Generate the KiCad libraries for the AMD Artix-7 and Kintex-7 FPGAs in every package KiCad has symbols for.

The symbols and footprints are KiCad's own (data/kicad/, from KiCad 10.0.9), copied as they are.
Only two things change: each symbol gets its Footprint field filled in, and each footprint takes
its package's name and a 3D model of this library.

    python parts/fpga/amd/generate.py
"""
from __future__ import annotations

import re
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
LIBS = ("AMD_Artix7", "AMD_Kintex7")
FPLIB = "AMD_Packages"
MODELS = f"${{GIGALIB_DIR}}/parts/fpga/amd/3dmodels/{FPLIB}.3dshapes"
SYMBOL = re.compile(r'(\t\(symbol "(XC7\w+-\w+)"\n)(.*?)(?=\n\t\(symbol "|\n\)\n)', re.S)
MODEL = re.compile(r"\t\(model .*?\n\t\)\n", re.S)


PACKAGES = tomllib.loads((HERE / "data" / "packages.toml").read_text(encoding="utf-8"))


def footprint_name(symbol: str) -> str:
    """The entry of packages.toml for a symbol: its package, or the one made for its die."""
    die, package = symbol.split("-")
    special = [n for n, p in PACKAGES.items() if p.get("pads") == package and die in p["dies"]]
    return f"Xilinx_{special[0] if special else package}"


def symbols(lib: str) -> str:
    """The symbols with their Footprint field set from the package in their name."""
    text = (HERE / "data" / "kicad" / f"{lib}.kicad_sym").read_text(encoding="utf-8")

    def link(m: re.Match) -> str:
        body = m[3].replace('(property "Footprint" ""', f'(property "Footprint" "{FPLIB}:{footprint_name(m[2])}"', 1)
        return m[1] + body

    return SYMBOL.sub(link, text)


def footprint(name: str) -> str:
    """KiCad's footprint for the package, under this entry's name and with its model."""
    pads = PACKAGES[name].get("pads", name)
    text = (HERE / "data" / "kicad" / f"Xilinx_{pads}.kicad_mod").read_text(encoding="utf-8")
    model = (f'\t(model "{MODELS}/Xilinx_{name}.step"\n'
             "\t\t(offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))\n")
    text = re.sub(r'\(footprint "[^"]*"', f'(footprint "Xilinx_{name}"', text, count=1)
    return MODEL.sub(lambda _: model, text, count=1)


def main() -> None:
    """Write the symbol library and a footprint per package."""
    (HERE / "symbols").mkdir(exist_ok=True)
    count = 0
    for lib in LIBS:
        text = symbols(lib)
        (HERE / "symbols" / f"{lib}.kicad_sym").write_text(text, encoding="utf-8")
        count += len(SYMBOL.findall(text))
    out = HERE / "footprints" / f"{FPLIB}.pretty"
    out.mkdir(parents=True, exist_ok=True)
    for name in PACKAGES:
        (out / f"Xilinx_{name}.kicad_mod").write_text(footprint(name), encoding="utf-8")
    print(f"{count} symbols, {len(PACKAGES)} footprints")


if __name__ == "__main__":
    main()
