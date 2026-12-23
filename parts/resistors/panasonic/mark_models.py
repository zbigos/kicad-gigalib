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
import os
import re
import shutil
import sys
from pathlib import Path

from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
from OCP.gp import gp_Ax1, gp_Ax3, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec
from OCP.Graphic3d import Graphic3d_HTA_CENTER, Graphic3d_VTA_CENTER
from OCP.Message import Message, Message_Gravity
from OCP.NCollection import NCollection_String
from OCP.StdPrs import StdPrs_BRepFont, StdPrs_BRepTextBuilder

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[2]), str(HERE)]
import generate  # noqa: E402
import make_models  # noqa: E402
from common.step import write  # noqa: E402

INK = (0.90, 0.90, 0.88)
THICK = 0.006                # lettering height, mm
FONTS = [                    # the first one that exists is used
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/dejavu-sans-fonts/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "/Library/Fonts/Arial Bold.ttf",
    os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts", "arialbd.ttf"),
]
MARKED = "${KIPRJMOD}/3dmodels/marked"


def find_font() -> str:
    for f in FONTS:
        if os.path.isfile(f):
            return f
    sys.exit("no font found (DejaVu Sans Bold or Arial Bold), looked for:\n  " + "\n  ".join(FONTS))


def text_solid(txt, z, max_h, max_w, rot90=False):
    """txt centred on the origin at height z, as large as max_h x max_w allows.
    rot90: reads along +Y instead of +X. Starts just below z so it isn't floating."""
    font = StdPrs_BRepFont(NCollection_String(find_font()), 1.0, 0)
    face = StdPrs_BRepTextBuilder().Perform(
        font, NCollection_String(txt), gp_Ax3(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1)),
        Graphic3d_HTA_CENTER, Graphic3d_VTA_CENTER)
    b = Bnd_Box()
    BRepBndLib.Add_s(face, b)                                     # the real ink box, not the font's
    lo, hi = b.CornerMin(), b.CornerMax()
    k = min(max_h / (hi.Y() - lo.Y()), max_w / (hi.X() - lo.X()))
    centre, scale, rot, move = gp_Trsf(), gp_Trsf(), gp_Trsf(), gp_Trsf()
    centre.SetTranslation(gp_Vec(-(lo.X() + hi.X()) / 2, -(lo.Y() + hi.Y()) / 2, 0))
    scale.SetScale(gp_Pnt(0, 0, 0), k)
    if rot90:
        rot.SetRotation(gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1)), 1.5707963267948966)
    move.SetTranslation(gp_Vec(0, 0, z - 0.002))
    trsf = move.Multiplied(rot).Multiplied(scale).Multiplied(centre)
    face = BRepBuilderAPI_Transform(face, trsf, True).Shape()
    return BRepPrimAPI_MakePrism(face, gp_Vec(0, 0, 0.002 + THICK)).Shape()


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
    solid = text_solid(code, p.height, 0.6 * h, 0.8 * w, rot90=wide)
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
    find_font()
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
