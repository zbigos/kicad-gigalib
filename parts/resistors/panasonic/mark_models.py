#!/usr/bin/env python3
"""Make copies of the Panasonic ERJ 3D models with the resistance printed on top.

Only for the parts you name or have on a board; the library models stay blank.
Which series carry no marking is in data/erj_series.toml (marking = false).

    pip install cadquery-ocp
    python parts/resistors/panasonic/mark_models.py --mpn ERJ6ENF1002V ERJ8BSFR10V
    python parts/resistors/panasonic/mark_models.py --pcb board.kicad_pcb
"""
from __future__ import annotations

import argparse
import re
import shutil
import sys
from pathlib import Path

from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon
from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
from OCP.gp import gp_Pnt, gp_Vec
from OCP.Message import Message, Message_Gravity
from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[2]), str(HERE)]
import generate  # noqa: E402
import make_models  # noqa: E402
from common.step import write  # noqa: E402

INK = (0.90, 0.90, 0.88)
THICK = 0.006                # lettering height, mm

# Minecraft's default font, the characters a marking needs, so no font file is needed.
# Taken from fonts/ascii.png in https://github.com/zbigos/mc2kicad. Seven pixel rows, top first.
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
    "R": "####. #...# ####. #...# #...# #...# #...#",
    "m": "..... ..... ##.#. #.#.# #.#.# #...# #...#",
}
MARKED = "${KIPRJMOD}/3dmodels/marked"


def marking(r: generate.Resistor) -> str:
    """The text on the part: the resistance code, but milliohms below 1 ohm (R015 -> 15mR)."""
    if r.ohms < 1:
        return f"{round(r.ohms * 1000)}mR"
    return generate.series_rules(r.s)[0](r.ohms)


def pixels(txt):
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


def text_solid(txt, z, max_h, max_w, rot90=False):
    """txt centred on the origin at height z, as large as max_h x max_w allows.
    rot90: reads along +Y instead of +X. Starts just below z so it isn't floating."""
    polys, width, height = pixels(txt)
    k = min(max_h / height, max_w / width)
    solid = None
    for poly in polys:
        outline = BRepBuilderAPI_MakePolygon()
        for px, py in poly:
            u, v = (px - width / 2) * k, (py - height / 2) * k
            outline.Add(gp_Pnt(-v if rot90 else u, u if rot90 else v, z - 0.002))
        outline.Close()
        face = BRepBuilderAPI_MakeFace(outline.Wire()).Face()
        prism = BRepPrimAPI_MakePrism(face, gp_Vec(0, 0, 0.002 + THICK)).Shape()
        solid = prism if solid is None else BRepAlgoAPI_Fuse(solid, prism).Shape()
    merged = ShapeUpgrade_UnifySameDomain(solid)                  # drop the seams between pixels
    merged.Build()
    return merged.Shape()


def unmarked(r: generate.Resistor) -> str:
    """Why this part gets no marked model, or "" if it does."""
    if not r.s.get("marking", True):
        return "no marking on the real part"
    if r.s.get("jumper"):
        return "jumper, its marking isn't documented, left blank"
    return ""


def mark(r: generate.Resistor, dst: Path) -> None:
    p = r.pkg
    wide = r.s["family"] == "wide_terminal"                   # text runs along the long side (Y)
    x, y = p.body_l - 2 * p.terminal_l, 0.94 * p.body_w       # the black coat, as build() draws it
    w, h = (y, x) if wide else (x, y)                         # along / across the text
    solid = text_solid(marking(r), p.height, 0.72 * h, 0.85 * w, rot90=wide)
    write(make_models.build(p) + [(solid, INK)], dst)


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


def patch_pcb(pcb: Path, parts: dict) -> None:
    """Point each placed, marked ERJ's 3D model at its marked copy. Safe to run again."""
    text = pcb.read_bytes().decode("utf-8")                   # bytes: keep line endings
    outdir = pcb.parent / "3dmodels" / "marked"
    out, pos, changed = [], 0, 0
    built, notes = set(), {}
    for start, end in footprint_blocks(text):
        block = text[start:end]
        props = dict(re.findall(r'\(property "(MPN|Value)" "([^"]*)"', block))
        r = parts.get(props.get("MPN")) or parts.get(props.get("Value"))
        if not r:
            continue
        fp = r.pkg.footprint
        own = re.compile(r'\(model "[^"]*/' + re.escape(fp) + r'\.step"')
        copy = re.compile(r'\(model "' + re.escape(MARKED) + r'/[^"/]+\.step"')
        name = re.match(r'\(footprint "([^"]*)"', block)[1].split(":")[-1]
        has_own = own.search(block)
        has_copy = copy.search(block) if name == fp else None
        why = unmarked(r)
        if why:
            notes[r.mpn] = why
            if not copy.search(block):
                continue
            # the part was changed after marking: the old text would now be wrong
            model = f"{generate.MODEL_ROOT}/{generate.LIB_FP}.3dshapes/{fp}.step"
            new = copy.sub(lambda _: f'(model "{model}"', block, count=1) if has_copy else block
            if new == block:
                notes[r.mpn] = f"{why}; still shows an old marked model, update its footprint from the library"
        elif has_own or has_copy:
            model = f"{MARKED}/{r.mpn}.step"
            new = (own if has_own else copy).sub(lambda _: f'(model "{model}"', block, count=1)
            if r.mpn not in built:
                if not (outdir / f"{r.mpn}.step").exists():
                    mark(r, outdir / f"{r.mpn}.step")
                built.add(r.mpn)
        else:
            notes[r.mpn] = (f"footprint on the board is not its library footprint ({fp}), "
                            "model left as it is")
            continue
        if new != block:
            out.append(text[pos:start] + new)
            pos = end
            changed += 1
    for mpn, note in notes.items():
        print(f"  {mpn}: {note}")
    if changed:
        shutil.copy(pcb, pcb.with_suffix(pcb.suffix + ".bak"))
        pcb.write_bytes(("".join(out) + text[pos:]).encode("utf-8"))
    print(f"{len(built)} marked models in {outdir}, {changed} footprints changed on {pcb.name}")


def main() -> None:
    ap = argparse.ArgumentParser(description="Make marked copies of the Panasonic ERJ 3D models.")
    what = ap.add_mutually_exclusive_group(required=True)
    what.add_argument("--mpn", nargs="+", help="part numbers to make a marked model of")
    what.add_argument("--pcb", type=Path, help="board to make models for and patch")
    ap.add_argument("--out", type=Path, help="folder for --mpn models (default: marked)")
    args = ap.parse_args()
    if args.pcb and args.out:
        ap.error("--out goes with --mpn; --pcb writes to <board folder>/3dmodels/marked")
    if args.pcb and not args.pcb.is_file():
        ap.error(f"no such board: {args.pcb}")
    for printer in Message.DefaultMessenger_s().Printers():    # no STEP writer statistics
        printer.SetTraceLevel(Message_Gravity.Message_Fail)

    parts = {r.mpn: r for r in generate.load(HERE / "data")[1]}
    if args.pcb:
        patch_pcb(args.pcb, parts)
        return
    unknown = False
    for mpn in args.mpn:
        r = parts.get(mpn)
        if not r:
            print(f"{mpn}: not a Panasonic ERJ part number in this library")
            unknown = True
        elif unmarked(r):
            print(f"{mpn}: {unmarked(r)}, nothing written")
        else:
            dst = (args.out or Path("marked")) / f"{mpn}.step"
            mark(r, dst)
            print(f"{mpn}: {dst}")
    if unknown:
        sys.exit(1)


if __name__ == "__main__":
    main()
