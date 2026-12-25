#!/usr/bin/env python3
"""Generate the KiCad libraries for the AMD Artix-7 FPGAs in every package KiCad has.

The symbols and footprints are KiCad's own (data/kicad/, from KiCad 10.0.9), copied as they are.
Only two things change: each symbol gets its Footprint field filled in, and each footprint's 3D
model points at this library.

    python parts/fpga/amd/generate.py
"""
from __future__ import annotations

import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
LIB = "AMD_Artix7"
FPLIB = "AMD_Artix7_Packages"
MODELS = f"${{GIGALIB_DIR}}/parts/fpga/amd/3dmodels/{FPLIB}.3dshapes"
SYMBOL = re.compile(r'(\t\(symbol "XC7A\w+-(\w+)"\n)(.*?)(?=\n\t\(symbol "|\n\)\n)', re.S)
MODEL = re.compile(r"\t\(model .*?\n\t\)\n", re.S)


def symbols() -> str:
    """The symbols with their Footprint field set from the package in their name."""
    text = (HERE / "data" / "kicad" / "symbols.kicad_sym").read_text(encoding="utf-8")

    def link(m: re.Match) -> str:
        body = m[3].replace('(property "Footprint" ""', f'(property "Footprint" "{FPLIB}:Xilinx_{m[2]}"', 1)
        return m[1] + body

    return SYMBOL.sub(link, text)


def footprint(name: str) -> str:
    """KiCad's footprint with the model of this library."""
    text = (HERE / "data" / "kicad" / f"{name}.kicad_mod").read_text(encoding="utf-8")
    model = (f'\t(model "{MODELS}/{name}.step"\n'
             "\t\t(offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))\n")
    return MODEL.sub(lambda _: model, text, count=1)


def main() -> None:
    """Write the symbol library and a footprint per package."""
    (HERE / "symbols").mkdir(exist_ok=True)
    (HERE / "symbols" / f"{LIB}.kicad_sym").write_text(symbols(), encoding="utf-8")
    out = HERE / "footprints" / f"{FPLIB}.pretty"
    out.mkdir(parents=True, exist_ok=True)
    sources = sorted((HERE / "data" / "kicad").glob("*.kicad_mod"))
    for source in sources:
        (out / source.name).write_text(footprint(source.stem), encoding="utf-8")
    print(f"{len(SYMBOL.findall(symbols()))} symbols, {len(sources)} footprints")


if __name__ == "__main__":
    main()
