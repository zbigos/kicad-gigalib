#!/usr/bin/env python3
"""3D models of the Spartan-6, Artix-7 and Kintex-7 packages, from data/packages.toml. Balls sit where the footprint's pads are.

FBG484 is the model in data/ (XC7A200T bare die, taken from the klein-star-ein board). SBG484 and
FBG676 are its die, underfill and capacitors on another substrate. The wire bond packages have a
moulded cap with chamfered corners, the FFG packages have a metal lid, TQG144 has gull wing leads.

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

from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon, BRepBuilderAPI_Transform
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder, BRepPrimAPI_MakePrism
from OCP.BRepFilletAPI import BRepFilletAPI_MakeFillet
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec
from OCP.TopAbs import TopAbs_EDGE
from OCP.TopExp import TopExp_Explorer
from OCP.TopLoc import TopLoc_Location
from OCP.TopoDS import TopoDS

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


def rounded_edges(shape, radius: float, pick):
    """shape with the edges filleted whose bounding box (x0, y0, z0, x1, y1, z1) passes pick."""
    fillet = BRepFilletAPI_MakeFillet(shape)
    edges = TopExp_Explorer(shape, TopAbs_EDGE)
    seen = []
    while edges.More():
        edge = TopoDS.Edge_s(edges.Current()) if hasattr(TopoDS, "Edge_s") else TopoDS.Edge(edges.Current())
        if pick(bbox([edge])) and not any(edge.IsSame(other) for other in seen):
            fillet.Add(radius, edge)
            seen.append(edge)
        edges.Next()
    fillet.Build()
    if not fillet.IsDone():
        raise SystemExit("fillet failed")
    return fillet.Shape()


def stamped_lid(half: float, z0: float, height: float):
    """A smooth stamped lid: a thin brim and a raised top, round corners and soft edges."""
    def plate(side: float, low: float, high: float, corner: float):
        upright = lambda b: b[5] - b[2] > (high - low) / 2
        return rounded_edges(box(-side, -side, low, side, side, high), corner, upright)

    brim = plate(half, z0, z0 + 0.3 * height, 1.0)
    raised = plate(half - 1.5, z0, z0 + height, 1.5)
    lid = BRepAlgoAPI_Fuse(brim, raised).Shape()
    return rounded_edges(lid, 0.4, lambda b: b[5] - b[2] < 0.01 and b[2] > z0 + 0.1)


def capped(name: str, p: dict, dst: Path) -> None:
    """Substrate with a moulded cap (chamfered corners, pin 1 dimple) or a lid out to the edges, and the gold corner triangle."""
    body, lid = p["body"], p["kind"] == "lid"
    half, z0 = body / 2, p["standoff"]
    z1 = z0 + p["substrate"]
    z2 = z1 + p["top"]
    side = half - 0.1 if lid else round(body * 10 / 23, 2)
    k = body / 23                                                 # the marks grow with the package
    inset = 2.4 * k
    dimple = (-side + inset, side - inset)                        # pin 1 is at -X, +Y
    edge = half - 0.25 * k
    triangle = prism([(-edge, edge), (-edge, edge - 1.5 * k), (-edge + 1.5 * k, edge)], z1, z1 + 0.01)
    ball, places = balls(name, p)
    if lid:                                                       # no dimple in a stamped lid
        top = [(stamped_lid(side, z1, p["top"]), LID)]
    else:
        cap = BRepAlgoAPI_Cut(prism(square(side, body * 2.1 / 23), z1, z2),
                              disc(*dimple, z2 - 0.08, z2 + 0.1, 0.6 * k)).Shape()
        top = [(cap, MOULD), (disc(*dimple, z2 - 0.08, z2 - 0.07, 0.6 * k), DOT)]
    if lid:                                                       # the lid covers the substrate's corner
        flat, c = z1 + 0.3 * p["top"], side - 0.35
        triangle = prism([(-c, c), (-c, c - 1.3), (-c + 1.3, c)], flat, flat + 0.01)
    shapes = [(box(-half, -half, z0, half, half, z1), SUBSTRATE), *top, (triangle, GOLD), (ball, SOLDER)]
    write(shapes, dst, compact=True, places={len(shapes) - 1: places})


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


def quad(name: str, p: dict, dst: Path) -> None:
    """Moulded body with a gull wing lead on every pad of the footprint."""
    half, z0, z1 = p["body"] / 2, p["standoff"], p["standoff"] + p["top"]
    body = BRepAlgoAPI_Cut(prism(square(half, 0.5), z0, z1), disc(-half + 1.8, half - 1.8, z1 - 0.1, z1 + 0.1, 0.7)).Shape()
    mid, t, w, tip = (z0 + z1) / 2, p["lead"], p["width"] / 2, p["tip"] / 2
    steps = [(half, half + 0.35, mid - t / 2, mid + t / 2),           # out of the body, down, along the board
             (half + 0.35 - t, half + 0.35, 0, mid + t / 2),
             (half + 0.35, tip, 0, t)]
    shapes = [(body, MOULD), (disc(-half + 1.8, half - 1.8, z1 - 0.1, z1 - 0.09, 0.7), DOT)]
    text = (HERE / "data" / "kicad" / f"Xilinx_{name}.kicad_mod").read_text(encoding="utf-8")
    for x, y in re.findall(r'\(pad "\d+" smd \w+\s*\(at ([-\d.]+) ([-\d.]+)', text):
        x, y = float(x), -float(y)
        for near, far, low, high in steps:
            if abs(x) > abs(y):
                a, b = sorted((math.copysign(near, x), math.copysign(far, x)))
                shapes.append((box(a, y - w, low, b, y + w, high), SOLDER))
            else:
                a, b = sorted((math.copysign(near, y), math.copysign(far, y)))
                shapes.append((box(x - w, a, low, x + w, b, high), SOLDER))
    write(shapes, dst, compact=True)


def main() -> None:
    """Write the models that are missing, or all of them with --force."""
    packages = tomllib.loads((HERE / "data" / "packages.toml").read_text(encoding="utf-8"))
    out = HERE / "3dmodels" / "AMD_Packages.3dshapes"
    out.mkdir(parents=True, exist_ok=True)
    written = 0
    for name, p in packages.items():
        dst = out / f"Xilinx_{name}.step"
        if dst.exists() and "--force" not in sys.argv:
            continue
        if p["kind"] == "copy":
            shutil.copyfile(FBG, dst)
        else:
            {"die": bare_die, "qfp": quad}.get(p["kind"], capped)(name, p, dst)
        written += 1
    print(f"{written} models written")


if __name__ == "__main__":
    main()
