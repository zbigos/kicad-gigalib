#!/usr/bin/env python3
"""Make copies of the Infineon 3D models with the part number printed on top.

Only for the parts you name or have on a board; the library models just say INFINEON.

    pip install cadquery-ocp shapely numpy
    python parts/mosfets/infineon/mark_models.py --mpn BSC009NE2LS5 IPTC017N12NM6
    python parts/mosfets/infineon/mark_models.py --pcb board.kicad_pcb
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[2]), str(HERE)]
import make_models  # noqa: E402
import packages as pk  # noqa: E402
from common import marking  # noqa: E402
from common.step import write  # noqa: E402


def main() -> None:
    packages = pk.load()
    with open(pk.DATA / "parts.csv", encoding="utf-8", newline="") as fh:
        parts = {r["mpn"]: r["package"] for r in csv.DictReader(fh)}

    def mark(mpn: str, dst: Path) -> None:
        write(make_models.build(parts[mpn], packages[parts[mpn]], mpn), dst, compact=True)

    marking.run("Infineon MOSFET", {m: pk.footprint_name(k, packages[k]["name"]) for m, k in parts.items()}, mark)


if __name__ == "__main__":
    main()
