#!/usr/bin/env python3
"""Make copies of the POSCAP and SP-Cap 3D models with a marking on the body:
POSCAP the start of the part number (6TPE) and the capacitance (uF), SP-Cap
the series, capacitance and voltage.

Only for the parts you name or have on a board; the library models stay blank.
The layout is simplified, not a copy of Panasonic's print.

    pip install cadquery-ocp
    python parts/polymer/panasonic/mark_models.py --mpn 6TPE150MI EEFSX0D331E4
    python parts/polymer/panasonic/mark_models.py --pcb board.kicad_pcb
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

INK = (0.86, 0.86, 0.84)

PARTS = {row["mpn"]: (fam, row, s) for fam in generate.FAMILIES for row, s in generate.load(fam)[1]}


def package(mpn: str) -> str:
    fam, row, _ = PARTS[mpn]
    return row[generate.FAMILIES[fam]["pkg_col"]]


def mark(mpn: str, dst: Path) -> None:
    fam, row, s = PARTS[mpn]
    uf = num(float(row["capacitance_uF"]))
    if fam == "poscap":
        lines = [mpn[:mpn.index(s["name"]) + len(s["name"])], uf]
    else:
        lines = [s["name"], uf, num(float(row["voltage_V"])) + "V"]
    shapes = read_coloured(model_file(fam, package(mpn)))
    x0, y0, _, x1, y1, _ = bbox([shape for shape, _ in shapes])
    top = max(bbox([shape])[5] for shape, rgb in shapes if max(rgb) < 0.3)             # the dark body
    # centred on the body right of the anode bar
    height = (0.3 if len(lines) == 2 else 0.22) * (y1 - y0)
    pitch = 9 / 7 * height                                        # two font pixels between lines
    for i, txt in enumerate(lines):
        y = ((len(lines) - 1) / 2 - i) * pitch
        shapes.append((text_solid(txt, (x0 + x1) / 2 + 0.08 * (x1 - x0), y, top, height, 0.62 * (x1 - x0)), INK))
    write(shapes, dst)


if __name__ == "__main__":
    run("POSCAP / SP-Cap", {m: generate.footprint_name(PARTS[m][0], package(m)) for m in PARTS}, mark)
