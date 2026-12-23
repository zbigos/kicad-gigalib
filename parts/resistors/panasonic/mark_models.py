#!/usr/bin/env python3
"""Make copies of the Panasonic ERJ 3D models with the resistance code printed on top.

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

# Our own lettering, after the blocky digits in Panasonic's product photos, so no font is needed.
# Each character is a list of stroke centre lines on a 3 x 5 grid (M is 4 wide).
STROKE = 1.0                 # stroke width, grid units
GAP = 0.6                    # between characters, grid units
GLYPHS = {
    "0": ["10 20 31 34 25 15 04 01 10"],
    "1": ["04 15 10", "00 30"],
    "2": ["04 15 25 34 33 00 30"],
    "3": ["05 2.4,5 3,4.4 3,3.1 2.4,2.5 1,2.5", "2.4,2.5 3,1.9 3,0.6 2.4,0 00"],
    "4": ["05 02 32", "35 30"],
    "5": ["35 05 0,2.8 2.2,2.8 32 31 20 00"],
    "6": ["35 15 04 01 10 20 31 32 2.2,2.8 0,2.8"],
    "7": ["05 35 34 10"],
    "8": ["0.5,0 2.5,0 3,0.5 3,4.5 2.5,5 0.5,5 0,4.5 0,0.5 0.5,0", "0,2.5 3,2.5"],
    "9": ["00 20 31 34 25 15 04 03 0.8,2.2 3,2.2"],
    "R": ["00 05 25 34 33 2,2.5 0,2.5", "1.5,2.5 30"],
    "M": ["00 05 2,2.5 45 40"],
    "C": ["34 25 15 04 01 10 20 31"],
}
MARKED = "${KIPRJMOD}/3dmodels/marked"


def hull(points):
    """Convex hull, counterclockwise."""
    def half(pts):
        out = []
        for p in pts:
            while len(out) > 1 and ((out[-1][0] - out[-2][0]) * (p[1] - out[-2][1])
                                    <= (out[-1][1] - out[-2][1]) * (p[0] - out[-2][0])):
                out.pop()
            out.append(p)
        return out[:-1]
    pts = sorted(set(points))
    return half(pts) + half(pts[::-1])


def strokes(txt):
    """txt as convex polygons (one per stroke segment) and its ink size, in grid units."""
    polys, x = [], 0.0
    for ch in txt:
        lines = [[tuple(map(float, q.split(",") if "," in q else q)) for q in line.split()]
                 for line in GLYPHS[ch]]
        for line in lines:
            for a, b in zip(line, line[1:]):
                polys.append(hull([(x + px + dx, py + dy) for px, py in (a, b)
                                   for dx in (0, STROKE) for dy in (0, STROKE)]))
        x += max(px for line in lines for px, _ in line) + STROKE + GAP
    return polys, x - GAP, 5 + STROKE


def text_solid(txt, z, max_h, max_w, rot90=False):
    """txt centred on the origin at height z, as large as max_h x max_w allows.
    rot90: reads along +Y instead of +X. Starts just below z so it isn't floating."""
    polys, width, height = strokes(txt)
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
    merged = ShapeUpgrade_UnifySameDomain(solid)                  # drop the seams between strokes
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
    code = generate.series_rules(r.s)[0](r.ohms)
    x, y = p.body_l - 2 * p.terminal_l, 0.94 * p.body_w       # the black coat, as build() draws it
    w, h = (y, x) if wide else (x, y)                         # along / across the text
    solid = text_solid(code, p.height, 0.72 * h, 0.85 * w, rot90=wide)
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
