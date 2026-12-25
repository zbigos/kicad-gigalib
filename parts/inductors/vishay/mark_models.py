#!/usr/bin/env python3
"""Make copies of Vishay's 3D models with the series, inductance and current printed on top, in Minecraft's font.

Only for the parts you name or have on a board; the library models stay blank. The current is the lower
of Isat and Iheat, as in the symbol. This is our own lettering, not Vishay's.

    pip install cadquery-ocp
    python parts/inductors/vishay/mark_models.py --mpn IHLP2525CZEK150M5A
    python parts/inductors/vishay/mark_models.py --pcb board.kicad_pcb
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[2]), str(HERE)]
import generate  # noqa: E402
from OCP.TopAbs import TopAbs_FACE  # noqa: E402

from common.face_models import explore, read, write  # noqa: E402
from common.ic_mark import INK  # noqa: E402
from common.inductor import inductance_text  # noqa: E402
from common.kicad import num  # noqa: E402
from common.marking import run, text_solid  # noqa: E402
from common.vendor_step import bbox  # noqa: E402

DARK = (0.12, 0.12, 0.12)                # on the bare metal shield of IHLE
ROWS = ((0.29, 0.13), (0.0, 0.26), (-0.31, 0.17))         # middle and letter height, of the top's height


def top_of(solids: list[tuple]) -> tuple[float, float, float, float, float]:
    """The largest flat face on top, over the middle: on some sizes the terminals reach up beside it."""
    faces = [bbox([f]) for s in solids for f in explore(s[0], TopAbs_FACE)]
    z = max(b[5] for b in faces)
    x, y = (min(b[0] for b in faces) + max(b[3] for b in faces)) / 2, (min(b[1] for b in faces) + max(b[4] for b in faces)) / 2
    b = max((b for b in faces if b[2] > z - 0.05 and b[0] < x < b[3] and b[1] < y < b[4]), key=lambda b: (b[3] - b[0]) * (b[4] - b[1]))
    return b[0], b[1], b[3], b[4], b[5]


def main() -> None:
    parts = {p.mpn: p for p in generate.load()}
    # the library lists one reel of each part; ER instead of EK is the other one (IHLP-2525CZ-5A datasheet)
    parts |= {m.replace("EK", "ER", 1): p for m, p in parts.items() if m.startswith("IHLP") and m.replace("EK", "ER", 1) not in parts}

    def mark(mpn: str, dst: Path) -> None:
        p = parts[mpn]
        solids = read(HERE / "3dmodels" / f"{generate.LIB}.3dshapes" / p.package.model)
        x0, y0, x1, y1, z = top_of(solids)
        rated = [float(p.row[k]) for k in ("isat_A", "iheat_A") if p.row.get(k)]
        texts = [p.package.footprint.split("_")[2], inductance_text(p.uh), f"{num(min(rated))}A" if rated else ""]
        turned = y1 - y0 > 1.2 * (x1 - x0)
        long, side = (y1 - y0, x1 - x0) if turned else (x1 - x0, y1 - y0)
        x, y = (x0 + x1) / 2, (y0 + y1) / 2
        ink = [(text_solid(t, x + (at * side if turned else 0), y + (0 if turned else at * side), z, h * side, 0.84 * long,
                           rot90=-1 if turned else 0), DARK if p.shield else INK, {}) for t, (at, h) in zip(texts, ROWS) if t]
        write(solids + ink, dst, mpn)

    run("Vishay inductor", {m: p.package.footprint for m, p in parts.items()}, mark)


if __name__ == "__main__":
    main()
