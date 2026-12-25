#!/usr/bin/env python3
"""Make copies of the 3D models with the die's name, specs and a QR code (data/qr.txt) on top. The library models stay blank,
because several dies share a package.

    pip install cadquery-ocp
    python parts/fpga/amd/mark_models.py --mpn XC7A100T-FGG484
    python parts/fpga/amd/mark_models.py --pcb board.kicad_pcb

A part number is the symbol's name. For --pcb, set the part's Value to it.
"""
from __future__ import annotations

import re
import sys
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
sys.path.insert(0, str(HERE))
from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse  # noqa: E402
from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain  # noqa: E402

from common.face_models import read, write  # noqa: E402
from common.marking import THICK, List_TopoDS_Shape, pixels, run, text_solid  # noqa: E402
from common.step import box  # noqa: E402
from common.vendor_step import bbox  # noqa: E402
from generate import footprint_name  # noqa: E402

INK = (0.86, 0.86, 0.84)
LID_INK = (0.10, 0.10, 0.11)                       # on the metal lid
DIES = tomllib.loads((HERE / "data" / "dies.toml").read_text(encoding="utf-8"))
PACKAGES = tomllib.loads((HERE / "data" / "packages.toml").read_text(encoding="utf-8"))
SYMBOLS = [block for path in sorted((HERE / "data" / "kicad").glob("*.kicad_sym"))
           for block in re.split(r'\n(?=\t\(symbol ")', path.read_text(encoding="utf-8"))[1:]]
QR = (HERE / "data" / "qr.txt").read_text(encoding="utf-8").split()
QUIET = 2                                          # light border round the code, in modules
PINS = {s.split('"')[1]: re.findall(r'\(name "([^"]*)"', s) for s in SYMBOLS}
PARTS = {name: footprint_name(name) for name in PINS}


def lines_of(mpn: str) -> list[str]:
    """The die name, then the specs."""
    die, package = mpn.split("-")
    d = DIES[die]
    kinds = [m[1] for n in PINS[mpn] if (m := re.match(r"MGT([PX]?)TXP", n))]   # one per transceiver
    io = sum(n.startswith("IO_") for n in PINS[mpn])
    return [die, f"{round(d['cells'] / 1000)}K CELLS  {d['dsp']} DSP", f"{d['bram']}K BRAM",
            f"{len(kinds)} {'GTX' if 'X' in kinds else 'GTP'}  {io} IO" if kinds else f"{io} IO", package]


def qr_solid(x: float, y: float, z: float, size: float, light: bool):
    """The code, size wide with its border, centred on (x, y). light: print the light modules and the
    border (on the black mould cap), else the dark modules: black on the lid, and white on bare silicon, which
    makes an inverted code that not every scanner reads."""
    n = len(QR) + 2 * QUIET
    blank = "." * QUIET
    rows = ["." * n] * QUIET + [blank + row + blank for row in QR] + ["." * n] * QUIET
    step = size / n
    pieces = []
    for i, row in enumerate(rows):
        for run_ in re.finditer(r"\.+" if light else "#+", row):
            left, high = x - size / 2 + run_.start() * step, y + size / 2 - i * step
            pieces.append(box(left, high - step, z - 0.002, x - size / 2 + run_.end() * step, high, z + THICK))
    first, rest = List_TopoDS_Shape(), List_TopoDS_Shape()
    first.Append(pieces[0])
    for piece in pieces[1:]:
        rest.Append(piece)
    fuse = BRepAlgoAPI_Fuse()
    fuse.SetArguments(first)
    fuse.SetTools(rest)
    fuse.Build()
    merged = ShapeUpgrade_UnifySameDomain(fuse.Shape())
    merged.Build()
    return merged.Shape()


def mark(mpn: str, dst: Path) -> None:
    """Lettering on the highest face: the mould cap, the lid or the bare die."""
    solids = read(HERE / "3dmodels" / "AMD_Packages.3dshapes" / f"{PARTS[mpn]}.step")
    x0, y0, _, x1, y1, top = max((bbox([s[0]]) for s in solids), key=lambda b: (round(b[5], 2), b[3] - b[0]))
    x, y, width = (x0 + x1) / 2, (y0 + y1) / 2, x1 - x0
    name, *specs = lines_of(mpn)
    big = 0.11 * width
    small = min(0.055 * width, 0.8 * width * 7 / max(pixels(t)[1] for t in specs))
    heights, gap = [big] + [small] * len(specs), 0.5 * small
    kind = PACKAGES[PARTS[mpn].removeprefix("Xilinx_")]["kind"]
    lid = kind == "lid"
    code, inset = 0.24 * width, (0.09 if lid else 0.06) * width      # clear of the chamfers or round corners
    at = y1 - 0.17 * width                             # below the pin 1 mark, above the code
    ink = LID_INK if lid else INK
    for line, height in zip([name, *specs], heights):
        solids.append((text_solid(line, x, at - height / 2, top, height, 0.8 * width), ink, {}))
        at -= height + gap
    solids.append((qr_solid(x0 + inset + code / 2, y0 + inset + code / 2, top, code, kind == "mould"), ink, {}))   # lower left
    write(solids, dst, mpn)


if __name__ == "__main__":
    run("AMD FPGA", PARTS, mark)
