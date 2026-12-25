#!/usr/bin/env python3
"""Generate the KiCad libraries for the AMD Spartan-6, Artix-7 and Kintex-7 FPGAs in every package KiCad has symbols for.

The symbols and footprints are KiCad's own (data/kicad/, from KiCad 10.0.9), copied as they are.
Only two things change: each symbol gets its Footprint field filled in, and each footprint takes
its package's name and a 3D model of this library.

    python parts/fpga/amd/generate.py
"""
from __future__ import annotations

import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
LIBS = ("AMD_Spartan6", "AMD_Artix7", "AMD_Kintex7")
FPLIB = "AMD_Packages"
MODELS = f"${{GIGALIB_DIR}}/parts/fpga/amd/3dmodels/{FPLIB}.3dshapes"
SYMBOL = re.compile(r'(\t\(symbol "XC[67]\w+-(\w+)"\n)(.*?)(?=\n\t\(symbol "|\n\)\n)', re.S)
LINE = re.compile(r"\t\(fp_line\s*\(start ([^)]*)\)\s*\(end ([^)]*)\).*?\n\t\)\n", re.S)
MODEL = re.compile(r"\t\(model .*?\n\t\)\n", re.S)


def symbols(lib: str) -> str:
    """The symbols with their Footprint field set from the package in their name."""
    text = (HERE / "data" / "kicad" / f"{lib}.kicad_sym").read_text(encoding="utf-8")

    def link(m: re.Match) -> str:
        body = m[3].replace('(property "Footprint" ""', f'(property "Footprint" "{FPLIB}:Xilinx_{m[2]}"', 1)
        return m[1] + body

    return SYMBOL.sub(link, text)


def chained(text: str) -> str:
    """text with the courtyard's lines in the order they join up: tools/check_footprints.py walks
    them in file order, and KiCad's TQFP has them sorted by position. No line changes."""
    lines = [m for m in LINE.finditer(text) if '(layer "F.CrtYd")' in m[0]]
    if not lines:
        return text
    rest, ring = [m for m in lines[1:]], [lines[0]]
    while rest:
        end = ring[-1][2]
        step = next((m for m in rest if end in (m[1], m[2])), None)
        if step is None:
            raise SystemExit("courtyard is not one closed outline")
        rest.remove(step)
        if step[2] == end:                                   # walked backwards: swap its ends
            swapped = step[0].replace(f"(start {step[1]})", "(start @)").replace(f"(end {step[2]})", f"(end {step[1]})")
            step = LINE.match(swapped.replace("(start @)", f"(start {step[2]})"))
        ring.append(step)
    blocks = iter(m[0] for m in ring)
    return LINE.sub(lambda m: next(blocks) if '(layer "F.CrtYd")' in m[0] else m[0], text)


def footprint(name: str) -> str:
    """KiCad's footprint with the model of this library."""
    text = (HERE / "data" / "kicad" / f"{name}.kicad_mod").read_text(encoding="utf-8")
    model = (f'\t(model "{MODELS}/{name}.step"\n'
             "\t\t(offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))\n")
    text = re.sub(r'\(footprint "[^"]*"', f'(footprint "{name}"', text, count=1)
    return MODEL.sub(lambda _: model, chained(text), count=1)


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
    sources = sorted((HERE / "data" / "kicad").glob("*.kicad_mod"))
    for source in sources:
        (out / source.name).write_text(footprint(source.stem), encoding="utf-8")
    print(f"{count} symbols, {len(sources)} footprints")


if __name__ == "__main__":
    main()
