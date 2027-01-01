"""Marked copies of 3D models: raised lettering, and pointing the parts on a
board at their copies. Used by the mark_models.py scripts of the capacitors,
crystals, oscillators and MOSFETs (pip install cadquery-ocp).
"""
from __future__ import annotations

import argparse
import re
import shutil
import sys
from pathlib import Path
from typing import Callable

from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon
from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
from OCP.gp import gp_Pnt, gp_Vec
from OCP.Message import Message, Message_Gravity
from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain

try:
    from OCP.collections import List_TopoDS_Shape                              # OCP 8
except ImportError:
    from OCP.TopTools import TopTools_ListOfShape as List_TopoDS_Shape         # OCP 7

THICK = 0.006                # lettering height, mm

# Minecraft's default font, so no font file is needed: capitals, some small letters, digits, ".", "-" and space, from
# fonts/ascii.png in https://github.com/zbigos/mc2kicad. Seven pixel rows, top first. The
# resistors' mark_models.py has the same glyphs for its characters.
GLYPHS = {
    "0": ".###. #...# #..## #.#.# ##..# #...# .###.",
    "1": "..#.. .##.. ..#.. ..#.. ..#.. ..#.. #####",
    "2": ".###. #...# ....# ..##. .#... #...# #####",
    "3": ".###. #...# ....# ..##. ....# #...# .###.",
    "4": "...## ..#.# .#..# #...# ##### ....# ....#",
    "5": "##### #.... ####. ....# ....# #...# .###.",
    "6": "..##. .#... #.... ####. #...# #...# .###.",
    "7": "##### #...# ....# ...#. ..#.. ..#.. ..#..",
    "8": ".###. #...# #...# .###. #...# #...# .###.",
    "9": ".###. #...# #...# .#### ....# ...#. .##..",
    "A": ".###. #...# ##### #...# #...# #...# #...#",
    "B": "####. #...# ####. #...# #...# #...# ####.",
    "C": ".###. #...# #.... #.... #.... #...# .###.",
    "D": "####. #...# #...# #...# #...# #...# ####.",
    "E": "##### #.... ###.. #.... #.... #.... #####",
    "F": "##### #.... ###.. #.... #.... #.... #....",
    "G": ".#### #.... #..## #...# #...# #...# .###.",
    "H": "#...# #...# ##### #...# #...# #...# #...#",
    "I": "### .#. .#. .#. .#. .#. ###",
    "J": "....# ....# ....# ....# ....# #...# .###.",
    "K": "#...# #..#. ###.. #..#. #...# #...# #...#",
    "L": "#.... #.... #.... #.... #.... #.... #####",
    "M": "#...# ##.## #.#.# #...# #...# #...# #...#",
    "N": "#...# ##..# #.#.# #..## #...# #...# #...#",
    "O": ".###. #...# #...# #...# #...# #...# .###.",
    "P": "####. #...# ####. #.... #.... #.... #....",
    "Q": ".###. #...# #...# #...# #...# #..#. .##.#",
    "R": "####. #...# ####. #...# #...# #...# #...#",
    "S": ".#### #.... .###. ....# ....# #...# .###.",
    "T": "##### ..#.. ..#.. ..#.. ..#.. ..#.. ..#..",
    "U": "#...# #...# #...# #...# #...# #...# .###.",
    "V": "#...# #...# #...# #...# .#.#. .#.#. ..#..",
    "W": "#...# #...# #...# #...# #.#.# ##.## #...#",
    "X": "#...# .#.#. ..#.. .#.#. #...# #...# #...#",
    "Y": "#...# .#.#. ..#.. ..#.. ..#.. ..#.. ..#..",
    "Z": "##### ....# ...#. ..#.. .#... #.... #####",
    "a": "..... ..... .###. ....# .#### #...# .####",
    "f": "..## .#.. #### .#.. .#.. .#.. .#..",
    "i": "# . # # # # #",
    "l": "#. #. #. #. #. #. .#",
    "o": "..... ..... .###. #...# #...# #...# .###.",
    "r": "..... ..... #.##. ##..# #.... #.... #....",
    "t": ".#. .#. ### .#. .#. .#. ..#",
    "u": "..... ..... #...# #...# #...# #...# .####",
    "z": "..... ..... ##### ...#. ..#.. .#... #####",
    " ": "... ... ... ... ... ... ...",
    ".": ". . . . . . #",
    "-": "..... ..... ..... ##### ..... ..... .....",
}
MARKED = "${KIPRJMOD}/3dmodels/marked"


def pixels(txt: str):
    """txt as rectangles (one per run of lit pixels) and its ink size, in font pixels."""
    rects, x = [], 0
    for ch in txt:
        rows = GLYPHS[ch].split()
        for y, row in enumerate(reversed(rows)):
            for run in re.finditer("#+", row):
                a, b = x + run.start(), x + run.end()
                rects.append([(a, y), (b, y), (b, y + 1), (a, y + 1)])
        x += len(rows[0]) + 1                                     # one pixel between characters
    return rects, x - 1, 7


def text_solid(txt: str, x: float, y: float, z: float, max_h: float, max_w: float, rot90: int = 0,
               thick: float = THICK):
    """txt centred on (x, y) at height z, as large as max_h x max_w allows.
    rot90: 1 reads along +Y instead of +X, -1 along -Y. Starts just below z so it isn't floating.
    thick: how far it stands above z (more than usual to cut lettering for a curved face out of it)."""
    rects, width, height = pixels(txt)
    k = min(max_h / height, max_w / width)
    prisms = []
    for rect in rects:
        outline = BRepBuilderAPI_MakePolygon()
        for px, py in rect:
            u, v = (px - width / 2) * k, (py - height / 2) * k
            outline.Add(gp_Pnt(x - rot90 * v if rot90 else x + u, y + rot90 * u if rot90 else y + v, z - 0.002))
        outline.Close()
        face = BRepBuilderAPI_MakeFace(outline.Wire()).Face()
        prisms.append(BRepPrimAPI_MakePrism(face, gp_Vec(0, 0, 0.002 + thick)).Shape())
    first, rest = List_TopoDS_Shape(), List_TopoDS_Shape()
    first.Append(prisms[0])
    for prism in prisms[1:]:
        rest.Append(prism)
    fuse = BRepAlgoAPI_Fuse()                                     # all at once: one by one is far slower
    fuse.SetArguments(first)
    fuse.SetTools(rest)
    fuse.Build()
    merged = ShapeUpgrade_UnifySameDomain(fuse.Shape())                  # drop the seams between pixels
    merged.Build()
    return merged.Shape()


def footprint_blocks(text: str):
    """(start, end) of every (footprint ...) block: count brackets, skip strings."""
    token = re.compile(r'"(?:\\.|[^"\\])*"|[()]', re.S)
    for m in re.finditer(r'\(footprint "', text):
        depth = 0
        for t in token.finditer(text, m.start()):
            if t[0] == "(":
                depth += 1
            elif t[0] == ")":
                depth -= 1
                if depth == 0:
                    yield m.start(), t.end()
                    break


def patch_pcb(pcb: Path, footprints: dict[str, str], mark: Callable[[str, Path], None]) -> None:
    """Point the 3D model of every part in footprints ({part number: footprint
    name}) placed on the board at its marked copy. Safe to run again."""
    text = pcb.read_bytes().decode("utf-8")                       # bytes: keep line endings
    outdir = pcb.parent / "3dmodels" / "marked"
    out, pos, changed = [], 0, 0
    built, wrong = set(), {}
    for start, end in footprint_blocks(text):
        block = text[start:end]
        props = dict(re.findall(r'\(property "(MPN|Value)" "([^"]*)"', block))
        mpn = next((p for p in (props.get("MPN"), props.get("Value")) if p in footprints), None)
        if not mpn:
            continue
        fp = footprints[mpn]
        if re.match(r'\(footprint "([^"]*)"', block)[1].split(":")[-1] != fp:
            wrong[mpn] = fp
            continue
        # the library model, or the copy from an earlier run (maybe of another part number);
        # never the solder model
        model = re.compile(r'\(model "(?:[^"]*/' + re.escape(fp) + "|" + re.escape(MARKED) + r'/[^"/]+)\.step"')
        if not model.search(block):
            wrong[mpn] = fp
            continue
        if mpn not in built:
            mark(mpn, outdir / f"{mpn}.step")
            built.add(mpn)
        new = model.sub(lambda _: f'(model "{MARKED}/{mpn}.step"', block, count=1)
        if new != block:
            out.append(text[pos:start] + new)
            pos = end
            changed += 1
    for mpn, fp in wrong.items():
        print(f"  {mpn}: not on its library footprint and model ({fp}), left as it is")
    if changed:
        shutil.copy(pcb, pcb.with_suffix(pcb.suffix + ".bak"))
        pcb.write_bytes(("".join(out) + text[pos:]).encode("utf-8"))
    print(f"{len(built)} marked models in {outdir}, {changed} footprints changed on {pcb.name}")


def run(what: str, footprints: dict[str, str], mark: Callable[..., None], mhz: dict[str, float] | None = None) -> None:
    """The command line shared by the mark_models.py scripts.
    mhz ({part number: frequency}) adds --mhz, to pick parts by frequency, and --text, to print
    something else; mark then takes the lines of text as a third argument (None: the usual marking)."""
    ap = argparse.ArgumentParser(description=f"Make marked copies of the {what} 3D models.")
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--mpn", nargs="+", help="part numbers to make a marked model of")
    mode.add_argument("--pcb", type=Path, help="board to make models for and patch")
    if mhz:
        mode.add_argument("--mhz", nargs="+", type=float, help="make a marked model of every part with these frequencies")
        ap.add_argument("--text", nargs="+", metavar="LINE", help="print these lines instead of the usual marking")
    ap.add_argument("--out", type=Path, help="folder for --mpn models (default: marked)")
    args = ap.parse_args()
    if mhz:
        bad = sorted({c for ln in args.text or [] for c in ln if c not in GLYPHS})
        if bad or not all(ln.strip() for ln in args.text or []):
            ap.error(f"--text can't print {' '.join(bad)}" if bad else "--text has an empty line")
        make = mark
        mark = lambda mpn, dst: make(mpn, dst, args.text)  # noqa: E731
        if args.mhz:
            args.mpn = [m for m, v in mhz.items() if v in args.mhz]
            if not args.mpn:
                ap.error("no part with that frequency")
    if args.pcb and args.out:
        ap.error("--out goes with --mpn; --pcb writes to <board folder>/3dmodels/marked")
    if args.pcb and not args.pcb.is_file():
        ap.error(f"no such board: {args.pcb}")
    for printer in Message.DefaultMessenger_s().Printers():        # no STEP writer statistics
        printer.SetTraceLevel(Message_Gravity.Message_Fail)
    if args.pcb:
        patch_pcb(args.pcb, footprints, mark)
        return
    unknown = [m for m in args.mpn if m not in footprints]
    for mpn in args.mpn:
        if mpn in unknown:
            print(f"{mpn}: not a {what} part number in this library")
            continue
        dst = (args.out or Path("marked")) / f"{mpn}.step"
        mark(mpn, dst)
        print(f"{mpn}: {dst}")
    if unknown:
        sys.exit(1)
