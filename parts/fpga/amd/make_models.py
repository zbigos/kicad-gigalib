#!/usr/bin/env python3
"""3D models of the Artix-7 packages, from data/packages.toml. Balls sit where the footprint's pads are.

FBG484 is the model in data/ (XC7A200T bare die, taken from the klein-star-ein board). SBG484 and
FBG676 are its die, underfill and capacitors on another substrate. The wire bond packages have a
moulded cap with chamfered corners, FFG1156 has a metal lid.

    pip install cadquery-ocp
    python parts/fpga/amd/make_models.py [--force]
"""
from __future__ import annotations

import math
import re
import shutil
import sys
import tomllib
from pathlib import Path

from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon, BRepBuilderAPI_Transform
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder, BRepPrimAPI_MakePrism
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec
from OCP.TopLoc import TopLoc_Location

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from common.face_models import read  # noqa: E402
from common.step import box, write  # noqa: E402
from common.vendor_step import bbox  # noqa: E402

FBG = HERE / "data" / "XC7A200T-2FBG484.step"
SUBSTRATE = (0.03, 0.13, 0.03)
MOULD = (0.016, 0.016, 0.018)
SOLDER = (0.55, 0.56, 0.58)
GOLD = (0.59, 0.35, 0.06)
DOT = (0.12, 0.12, 0.12)
LID = (0.62, 0.63, 0.65)
PAD = re.compile(r'\(pad "?[A-Z]+\d+"? smd \w+\s*\(at ([-\d.]+) ([-\d.]+)\)')


def balls(name: str, p: dict) -> tuple[object, list]:
    """One ball and its place under every pad of the footprint."""
    r, height = p["ball"] / 2, p["standoff"]
    around = [(r * math.cos(i * math.pi / 6), r * math.sin(i * math.pi / 6)) for i in range(12)]
    ball = prism(around, 0, height)              # twelve sides: up to 1156 round balls are far too heavy
    places = []
    for x, y in PAD.findall((HERE / "data" / "kicad" / f"Xilinx_{name}.kicad_mod").read_text(encoding="utf-8")):
        move = gp_Trsf()
        move.SetTranslation(gp_Vec(float(x), -float(y), 0))      # KiCad's y points down
        places.append(TopLoc_Location(move))
    return ball, places


def prism(points: list, z0: float, z1: float):
    """A polygon in XY pulled from z0 to z1."""
    outline = BRepBuilderAPI_MakePolygon()
    for x, y in points:
        outline.Add(gp_Pnt(x, y, z0))
    outline.Close()
    face = BRepBuilderAPI_MakeFace(outline.Wire()).Face()
    return BRepPrimAPI_MakePrism(face, gp_Vec(0, 0, z1 - z0)).Shape()


def disc(x: float, y: float, z0: float, z1: float, r: float):
    """A flat cylinder."""
    return BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(x, y, z0), gp_Dir(0, 0, 1)), r, z1 - z0).Shape()


def common(faces: dict) -> tuple | None:
    """The colour that most of a solid's faces have."""
    colours = list(faces.values())
    return max(colours, key=colours.count) if colours else None


def square(side: float, c: float) -> list:
    """Corners of a square with chamfers c, side = half width."""
    return [(-side + c, -side), (side - c, -side), (side, -side + c), (side, side - c),
            (side - c, side), (-side + c, side), (-side, side - c), (-side, -side + c)]


def capped(name: str, p: dict, dst: Path) -> None:
    """Substrate with a moulded cap or a lid, chamfered corners, pin 1 mark and gold corner triangle."""
    body, lid = p["body"], p["kind"] == "lid"
    half, z0 = body / 2, p["standoff"]
    z1 = z0 + p["substrate"]
    z2 = z1 + p["top"]
    side = half - 1.0 if lid else round(body * 10 / 23, 2)
    k = body / 23                                                 # the marks grow with the package
    inset = (1.7 if lid else 2.4) * k                             # further into the lid's corner
    dimple = (-side + inset, side - inset)                        # pin 1 is at -X, +Y
    cap = BRepAlgoAPI_Cut(prism(square(side, body * 2.1 / 23), z1, z2),
                          disc(*dimple, z2 - 0.08, z2 + 0.1, 0.6 * k)).Shape()
    edge = half - 0.25 * k
    triangle = prism([(-edge, edge), (-edge, edge - 1.5 * k), (-edge + 1.5 * k, edge)], z1, z1 + 0.01)
    ball, places = balls(name, p)
    write([(box(-half, -half, z0, half, half, z1), SUBSTRATE), (cap, LID if lid else MOULD),
           (disc(*dimple, z2 - 0.08, z2 - 0.07, 0.6 * k), DOT), (triangle, GOLD), (ball, SOLDER)],
          dst, compact=True, places={4: places})


def bare_die(name: str, p: dict, dst: Path) -> None:
    """What sits on the FBG484's substrate, on another one with its own ball grid."""
    half, z0 = p["body"] / 2, p["standoff"]
    solids = [(s, common(faces) or rgb, bbox([s])) for s, rgb, faces in read(FBG)]
    plates = [b for _, _, b in solids if b[3] - b[0] > 22]        # the FBG substrate and its two masks
    bottom, top = min(b[2] for b in plates), max(b[5] for b in plates)
    down = gp_Trsf()
    down.SetTranslation(gp_Vec(0, 0, z0 - bottom))
    mounted = [(BRepBuilderAPI_Transform(s, down, True).Shape(), rgb) for s, rgb, b in solids
               if b[2] >= top - 0.001 and max(map(abs, (b[0], b[1], b[3], b[4]))) < half - 0.2]
    corner = half - 0.4
    marker = disc(-corner, corner, top + z0 - bottom, top + z0 - bottom + 0.01, 0.17)
    ball, places = balls(name, p)
    shapes = [(box(-half, -half, z0, half, half, top + z0 - bottom), SUBSTRATE), *mounted, (marker, GOLD), (ball, SOLDER)]
    write(shapes, dst, compact=True, places={len(shapes) - 1: places})


def main() -> None:
    """Write the models that are missing, or all of them with --force."""
    packages = tomllib.loads((HERE / "data" / "packages.toml").read_text(encoding="utf-8"))
    out = HERE / "3dmodels" / "AMD_Artix7_Packages.3dshapes"
    out.mkdir(parents=True, exist_ok=True)
    written = 0
    for name, p in packages.items():
        dst = out / f"Xilinx_{name}.step"
        if dst.exists() and "--force" not in sys.argv:
            continue
        if p["kind"] == "copy":
            shutil.copyfile(FBG, dst)
        else:
            (bare_die if p["kind"] == "die" else capped)(name, p, dst)
        written += 1
    print(f"{written} models written")


if __name__ == "__main__":
    main()
