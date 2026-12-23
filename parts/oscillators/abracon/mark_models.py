#!/usr/bin/env python3
"""Make copies of the Abracon oscillator 3D models with OSCILLATOR and the frequency on the lid.

Only for the parts you name or have on a board; the library models stay blank.
The text is there to tell the parts apart; it is not what Abracon prints.

    pip install cadquery-ocp
    python parts/oscillators/abracon/mark_models.py --mhz 12                    # every 12 MHz part
    python parts/oscillators/abracon/mark_models.py --mpn ASE-12.000MHZ-L-C-T
    python parts/oscillators/abracon/mark_models.py --mpn ASE-12.000MHZ-L-C-T --text "CPU CLK" 12MHz
    python parts/oscillators/abracon/mark_models.py --pcb board.kicad_pcb       # every one on a board
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[2]), str(HERE)]
import generate  # noqa: E402
from common.ceramic_mark import marked  # noqa: E402
from common.marking import run  # noqa: E402
from common.step import write  # noqa: E402

PACKAGES, _parts = generate.load()
PARTS = {p["mpn"]: p for p in _parts}


def mark(mpn: str, dst: Path, text: list[str] | None = None) -> None:
    p = PARTS[mpn]
    write(marked(PACKAGES[p["package"]], text or ["OSCILLATOR", f"{p['freq']:g}MHz" if p["freq"] == round(p["freq"], 2)
                                                  else f"{p['freq']!r}MHz"]), dst)


if __name__ == "__main__":
    run("Abracon oscillator", {m: generate.footprint_name(p["package"], PACKAGES) for m, p in PARTS.items()}, mark,
        {m: p["freq"] for m, p in PARTS.items()})
