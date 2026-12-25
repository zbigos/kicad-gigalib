#!/usr/bin/env python3
"""Make copies of the 3D models with the chip's name and what it is on top (see common/ic_mark.py).

Only for the parts you name or have on a board; the library models stay blank.

    pip install cadquery-ocp
    python parts/buck/diodes/mark_models.py --mpn AP63356DV-7
    python parts/buck/diodes/mark_models.py --pcb board.kicad_pcb
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from common import ic_mark  # noqa: E402

if __name__ == "__main__":
    ic_mark.main(HERE, "BUCK")
