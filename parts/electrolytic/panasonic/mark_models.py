#!/usr/bin/env python3
"""Make copies of the Panasonic can capacitor 3D models with the series,
capacitance (uF) and voltage printed on the can top.

Only for the parts you name or have on a board; the library models stay blank.
The layout is simplified, not a copy of Panasonic's print.

    pip install cadquery-ocp
    python parts/electrolytic/panasonic/mark_models.py --mpn EEEFK1V101P EEHZA1E101XP
    python parts/electrolytic/panasonic/mark_models.py --pcb board.kicad_pcb
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[2]), str(HERE)]
import generate  # noqa: E402
from common.kicad import num  # noqa: E402
from common.marking import run, text_solid  # noqa: E402
from common.step import write  # noqa: E402
from common.vendor_step import bbox, read_coloured  # noqa: E402
from make_models import model_file  # noqa: E402

INK = (0.08, 0.08, 0.09)

PARTS = {row["mpn"]: (fam, row, s) for fam in generate.FAMILIES for row, s in generate.load(fam)[1]}


def mark(mpn: str, dst: Path) -> None:
    fam, row, s = PARTS[mpn]
    lines = [s["name"].split("-")[0], num(float(row["capacitance_uF"])), num(float(row["voltage_V"])) + "V"]
    shapes = read_coloured(model_file(fam, row["package"]))
    can = max((bbox([shape]) for shape, _ in shapes), key=lambda b: b[5] - b[2])       # the tallest part
    r = min(can[3] - can[0], can[4] - can[1]) / 2
    # three lines on the bare half of the can, along the straight edge of the half-moon
    height = 0.26 * r
    pitch = 9 / 7 * height                                        # two font pixels between lines
    for i, txt in enumerate(lines):
        x = -0.3 * r + (i - 1) * pitch
        shapes.append((text_solid(txt, x, 0, can[5], height, 1.2 * r, rot90=True), INK))
    write(shapes, dst)


if __name__ == "__main__":
    run("Panasonic can capacitor",
        {m: generate.footprint_name(fam, row["package"]) for m, (fam, row, _) in PARTS.items()}, mark)
