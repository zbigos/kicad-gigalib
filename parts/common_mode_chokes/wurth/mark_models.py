#!/usr/bin/env python3
"""Make copies of the choke models with the part's marking on top, in the
Minecraft font of common/marking.py: the inductance or impedance code from
the datasheet, and on WE-SL2 "WE" and the dot that stands for a bifilar winding.

Only for the parts you name or have on a board; the library models stay blank.

    pip install cadquery-ocp
    python parts/common_mode_chokes/wurth/mark_models.py --mpn 744272121 744226S
    python parts/common_mode_chokes/wurth/mark_models.py --pcb board.kicad_pcb
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[2]), str(HERE)]
from common.face_models import dot, read, write  # noqa: E402
from common.marking import run, text_solid  # noqa: E402
from make_models import CREDIT, INK, PACKAGES, blank  # noqa: E402

with (HERE / "data" / "chokes.csv").open(encoding="utf-8") as fh:
    PARTS = {r["mpn"]: r for r in csv.DictReader(fh)}


def mark(mpn: str, dst: Path) -> None:
    r = PARTS[mpn]
    k = PACKAGES[r["package"]]
    parts = read(blank(r["package"]))
    if r["marking"]:
        x, y, height, width = k["code"]
        parts.append((text_solid(r["marking"], x, y, k["top"], height, width), INK, {}))
        if r["package"] == "WE-SL2":
            parts.append((text_solid("WE", -3.05, 1.95, k["top"], 0.9, 1.7), INK, {}))
            if r["winding"] == "bifilar":
                parts.append(dot(-2.9, -0.35, k["top"], 0.9, INK))
    write(parts, dst, f"{mpn}: {CREDIT}")


if __name__ == "__main__":
    run("Wuerth choke", {m: f"CMC_Wurth_{r['package']}" for m, r in PARTS.items() if r["marking"]}, mark)
