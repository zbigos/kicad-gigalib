"""Lettering on top of ICs, in Minecraft's font: which chip it is and what it does, such as TMUX1109 and MUX.
Used by the mark_models.py scripts of the IC families (pip install cadquery-ocp). The library models stay blank.

This is our own lettering, made to be read on a board. The real parts carry a short code instead.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from make_db import read_symbols  # noqa: E402

from common.face_models import read, write  # noqa: E402
from common.marking import pixels, run, text_solid  # noqa: E402
from common.vendor_step import bbox  # noqa: E402

INK = (0.86, 0.86, 0.84)                # as on the flash
DOT = (0.32, 0.32, 0.32)                # the pin 1 dot of our IC models
LENGTH, HEIGHT = 0.86, 0.72             # share of the top that the lettering may take
SMALL = 0.62                            # second line, of the first one's letter height at most
FULL = re.compile(r"OPA\d+|TLV900\d|LMK1C\d{4}|REF\d{4}")      # the series alone doesn't say which one it is


def lines_of(what: str, lib: str, part: dict[str, str]) -> list[str]:
    """The two lines for one part of a symbol library, from its fields. what: the family's second line, unless
    it depends on the part (LDOs, op amps, references)."""
    name, spec = part["Series"], part["Spec"].split()
    if m := FULL.match(part["MPN"]):
        name = m[0]
    if lib == "TI_LDO":
        what = "NEG LDO" if "neg" in spec else f"{spec[0]} LDO"
    elif lib == "TI_OpAmp":
        what = "OP AMP" if spec[0] == "Single" else f"{spec[0].upper()} OP AMP"
    elif lib == "TI_Reference":
        what = f"{spec[0]} REF"
    elif not what:
        raise ValueError(f"{lib}: its mark_models.py must pass what the chip is to ic_mark.main")
    return [name, what]


def lettering(solids: list[tuple], lines: list[str]) -> list[tuple]:
    """The lines on the body's top, along its longer side and clear of the pin 1 dot."""
    size = {i: (b[3] - b[0]) * (b[4] - b[1]) * (b[5] - b[2]) for i, b in enumerate(bbox([s[0]]) for s in solids)}
    x0, y0, _, x1, y1, z = bbox([solids[max(size, key=lambda i: size[i])][0]])
    dots = [bbox([s[0]]) for s in solids if all(abs(a - b) < 0.02 for a, b in zip(s[1], DOT))]
    turned = y1 - y0 > 1.1 * (x1 - x0)
    long, short = (y1 - y0, x1 - x0) if turned else (x1 - x0, y1 - y0)
    wide = [pixels(t)[1] for t in lines]
    first = min(HEIGHT * short / (1 + 0.45 + SMALL), LENGTH * long * 7 / wide[0])
    for _ in range(40):
        heights = [first, min(SMALL * first, LENGTH * long * 7 / wide[1])]
        gap = 0.45 * first
        up = (heights[0] + gap + heights[1]) / 2
        boxes = []
        for h, w in zip(heights, wide):
            v, half = up - h / 2, w * h / 14
            boxes.append((v - h / 2, -half, v + h / 2, half) if turned else (-half, v - h / 2, half, v + h / 2))
            up -= h + gap
        clear = 0.4 * first / 7 * 2
        if not any(b[0] - clear < d[3] - cx and b[2] + clear > d[0] - cx and b[1] - clear < d[4] - cy and b[3] + clear > d[1] - cy
                   for cx, cy in [((x0 + x1) / 2, (y0 + y1) / 2)] for b in boxes for d in dots):
            break
        first *= 0.95
    out = []
    for text, h, b in zip(lines, heights, boxes):
        x, y = (x0 + x1) / 2 + (b[0] + b[2]) / 2, (y0 + y1) / 2 + (b[1] + b[3]) / 2
        out.append((text_solid(text, x, y, z, h, 10 * long, rot90=-1 if turned else 0), INK, {}))
    return out


def main(here: Path, what: str = "") -> None:
    """The command line of a family's mark_models.py. what: the second line, such as "MUX"."""
    parts, models = {}, {p.stem: p for p in here.glob("3dmodels/*/*.step") if not p.stem.endswith("_solder")}
    for lib in sorted(here.glob("symbols/*.kicad_sym")):
        for part in read_symbols(lib)[1]:
            parts[part["MPN"]] = (lib.stem, part)
    footprints = {m: p["Footprint"].partition(":")[2] for m, (_, p) in parts.items()}

    def mark(mpn: str, dst: Path) -> None:
        solids = read(models[footprints[mpn]])
        write(solids + lettering(solids, lines_of(what, *parts[mpn])), dst, mpn)

    run("IC", footprints, mark)
