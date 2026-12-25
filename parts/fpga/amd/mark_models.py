#!/usr/bin/env python3
"""Make copies of the 3D models with the chip's name on top. The library models stay blank.

    pip install cadquery-ocp
    python parts/fpga/amd/mark_models.py --mpn XC7A100T-FGG484
    python parts/fpga/amd/mark_models.py --pcb board.kicad_pcb

A part number is the symbol's name. On a board, a Value that starts with the die and names the
package also works: set it to the symbol's name.
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from common.face_models import read, write  # noqa: E402
from common.marking import run, text_solid  # noqa: E402
from common.vendor_step import bbox  # noqa: E402

INK = (0.86, 0.86, 0.84)
PARTS = {f"XC7A{die}T-FGG484": "Xilinx_FGG484" for die in (15, 35, 50, 75, 100)}
PARTS |= {"XC7A200T-FBG484": "Xilinx_FBG484", "XC7A200T-SBG484": "Xilinx_SBG484"}


def mark(mpn: str, dst: Path) -> None:
    """Die name and "FPGA" on the highest face: the mould cap, or the bare die."""
    solids = read(HERE / "3dmodels" / "AMD_Artix7_Packages.3dshapes" / f"{PARTS[mpn]}.step")
    x0, y0, _, x1, y1, top = max((bbox([s[0]]) for s in solids), key=lambda b: (round(b[5], 2), b[3] - b[0]))
    x, y, width = (x0 + x1) / 2, (y0 + y1) / 2, 0.8 * (x1 - x0)
    height = 0.12 * (y1 - y0)
    lines = [(mpn.split("-")[0], y + 0.7 * height), ("FPGA", y - 0.7 * height)]
    write(solids + [(text_solid(t, x, v, top, height, width), INK, {}) for t, v in lines], dst, mpn)


if __name__ == "__main__":
    run("Artix-7", PARTS, mark)
