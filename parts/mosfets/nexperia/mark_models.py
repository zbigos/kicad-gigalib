#!/usr/bin/env python3
"""Make copies of the Nexperia 3D models with the part number printed on top.

Only for the parts you name or have on a board; the library models just say NEXPERIA.

    pip install cadquery-ocp
    python parts/mosfets/nexperia/mark_models.py --mpn PSMN1R0-30YLD PSMN1R2-55SLH
    python parts/mosfets/nexperia/mark_models.py --pcb board.kicad_pcb
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[2]), str(HERE)]
import generate as gen  # noqa: E402
import make_models  # noqa: E402
from common import marking  # noqa: E402
from common.step import write  # noqa: E402


def main() -> None:
    packages = json.loads((HERE / "data" / "packages.json").read_text(encoding="utf-8"))
    with open(HERE / "data" / "parts.csv", encoding="utf-8", newline="") as fh:
        parts = {r["mpn"]: r["package"] for r in csv.DictReader(fh)}

    def mark(mpn: str, dst: Path) -> None:
        land = gen.ALIAS.get(parts[mpn], parts[mpn])
        write(make_models.build(land, packages[land], mpn), dst, compact=True)

    marking.run("Nexperia MOSFET", {m: gen.footprint_name(gen.ALIAS.get(k, k), packages[gen.ALIAS.get(k, k)]) for m, k in parts.items()}, mark)


if __name__ == "__main__":
    main()
