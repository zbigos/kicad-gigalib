#!/usr/bin/env python3
"""3D models of the Artix-7 and Kintex-7 packages, from data/packages.toml (AMD UG475's drawings) and
data/capacitors.toml. Balls sit where the footprint's pads are.

    pip install cadquery-ocp
    python parts/fpga/amd/make_models.py [--force]
"""
from __future__ import annotations

import math
import re
import sys
import tomllib
from pathlib import Path

from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon, BRepBuilderAPI_Transform
from OCP.BRepFilletAPI import BRepFilletAPI_MakeFillet
from OCP.BRepOffsetAPI import BRepOffsetAPI_ThruSections
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder, BRepPrimAPI_MakePrism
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

FBG = HERE / "data" / "XC7A200T-2FBG484.step"      # only its capacitors are used
CAPS = tomllib.loads((HERE / "data" / "capacitors.toml").read_text(encoding="utf-8"))
SUBSTRATE = (0.025, 0.127, 0.034)     # these four are the colours of the model in data/
MASK = (0.009, 0.030, 0.013)          # its solder mask, on both faces of the substrate
MOULD = (0.016, 0.016, 0.018)
SOLDER = (0.55, 0.56, 0.58)
GOLD = (0.59, 0.35, 0.06)
DOT = (0.12, 0.12, 0.12)
LID = (0.62, 0.63, 0.65)
DIE = (0.195, 0.178, 0.168)
UNDERFILL = (0.008, 0.006, 0.0056)
CERAMIC = (0.26, 0.15, 0.08)
PAD = re.compile(r'\(pad "?[A-Z]+\d+"? smd \w+\s*\(at ([-\d.]+) ([-\d.]+)\)')


def balls(name: str, p: dict) -> tuple[object, list]:
    """One ball and its place under every pad of the footprint."""
    r, height = p["b"] / 2, p["a1"]
    around = [(r * math.cos(i * math.pi / 6), r * math.sin(i * math.pi / 6)) for i in range(12)]
    ball = prism(around, 0, height)              # twelve sides: up to 1156 round balls are far too heavy
    places = []
    for x, y in PAD.findall((HERE / "data" / "kicad" / f"Xilinx_{p.get('pads', name)}.kicad_mod").read_text(encoding="utf-8")):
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


def loft(low: list, z0: float, high: list, z1: float):
    """A solid from one polygon at z0 to another at z1."""
    solid = BRepOffsetAPI_ThruSections(True, True)
    for points, z in ((low, z0), (high, z1)):
        outline = BRepBuilderAPI_MakePolygon()
        for x, y in points:
            outline.Add(gp_Pnt(x, y, z))
        outline.Close()
        solid.AddWire(outline.Wire())
    solid.Build()
    return solid.Shape()


def rectangle(w: float, h: float) -> list:
    """Corners of a w by h rectangle on the centre."""
    return [(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)]


def triangle(edge: float, size: float, z: float) -> tuple:
    """The gold pin 1 mark in the corner at -X, +Y."""
    return prism([(-edge, edge), (-edge, edge - size), (-edge + size, edge)], z, z + 0.01), GOLD


def mould(p: dict, z1: float) -> list:
    """A moulded cap. With "mould" given: 30 degree sides, chamfered corners and the middle dimple of
    the large packages; else straight sides. Chamfer size and pin 1 position are scaled off the drawing."""
    body, top = p["body"], p["a"]
    k = body / 23
    if "mould" in p:
        foot, chamfer = p["mould"] / 2, 0.09 * body
        head = foot - (top - z1) * math.tan(math.radians(30))
        cap = loft(square(foot, chamfer), z1, square(head, chamfer - (foot - head) * 0.6), top)
        dimples = [(0.0, 0.0, 0.5)]
    else:
        head = body / 2
        cap, dimples = box(-head, -head, z1, head, head, top), []
    inset = 0.13 * body
    dimples.append((-body / 2 + inset, body / 2 - inset, 0.55 * k))
    marks = []
    for x, y, r in dimples:
        cap = BRepAlgoAPI_Cut(cap, disc(x, y, top - 0.08, top + 0.1, r)).Shape()
        marks.append((disc(x, y, top - 0.08, top - 0.07, r), DOT))
    corner = [triangle(body / 2 - 0.25 * k, 1.5 * k, z1)] if "mould" in p else []
    return [(cap, MOULD), *marks, *corner]


def capacitors(name: str, z1: float, body: float) -> list:
    """From the drawing where it has them (Kintex-7), else the ones on the Artix-7 model in data/."""
    sizes = {"L": (0.85, 1.0), "T": (1.0, 0.85), "S": (0.8, 0.35), "A": (1.6, 1.1)}
    if name in CAPS:
        out = []
        for entry in CAPS[name].split(";"):
            kind, x, y = entry.split()
            x, y, (w, h) = float(x), float(y), sizes[kind]
            end = 0.22 * w
            out.append((box(x - w / 2 + end, y - h / 2, z1, x + w / 2 - end, y + h / 2, z1 + 0.5), CERAMIC))
            for left in (x - w / 2, x + w / 2 - end):
                out.append((box(left, y - h / 2, z1, left + end, y + h / 2, z1 + 0.5), SOLDER))
        return out
    move = gp_Trsf()
    move.SetTranslation(gp_Vec(0, 0, z1 - 1.5 - 0.07))       # its substrate top is at 1.5, parts 0.62 high
    out = []
    for solid, rgb, faces in read(FBG):
        x0, y0, z0, x1, y1, _ = bbox([solid])
        inside = max(map(abs, (x0, y0, x1, y1))) < body / 2 - 0.2
        off_centre = max(abs(x0 + x1), abs(y0 + y1)) > 1
        if z0 >= 1.46 and inside and off_centre and max(x1 - x0, y1 - y0) < 3:
            colours = list(faces.values())
            colour = rgb or (max(colours, key=colours.count) if colours else CERAMIC)
            out.append((BRepBuilderAPI_Transform(solid, move, True).Shape(), colour))
    return out


def octagon(w: float, h: float, c: float) -> list:
    """Corners of a w by h rectangle on the centre with chamfers c."""
    x, y = w / 2, h / 2
    return [(-x + c, -y), (x - c, -y), (x, -y + c), (x, y - c), (x - c, y), (-x + c, y), (-x, y - c), (-x, -y + c)]


def bare_die(name: str, p: dict, z1: float) -> list:
    """The die to the drawing's size and height, underfill shaped as on the model in data/, and capacitors."""
    (w, h), top, body = p["die"], p["a"], p["body"]
    die = box(-w / 2, -h / 2, z1 + 0.08, w / 2, h / 2, top)
    fill = loft(octagon(w + 1.5, h + 1.5, 0.8), z1, octagon(w + 0.7, h + 0.7, 0.4), z1 + 0.42)
    fill = BRepAlgoAPI_Cut(fill, die).Shape()
    return [(die, DIE), (fill, UNDERFILL), triangle(body / 2 - 0.4, 0.8, z1), *capacitors(name, z1, body)]


def substrate(half: float, z0: float, z1: float) -> list:
    """The laminate with a solder mask skin on both faces."""
    skin = 0.03
    inner = half - 0.05
    return [(box(-half, -half, z0 + skin, half, half, z1 - skin), SUBSTRATE),
            (box(-inner, -inner, z0, inner, inner, z0 + skin), MASK),
            (box(-inner, -inner, z1 - skin, inner, inner, z1), MASK)]


def lid(p: dict, z1: float) -> list:
    """A stamped lid of the drawing's width, or a flat one out to the edges."""
    half, top, k = p["body"] / 2, p["a"], p["body"] / 23
    if "lid" in p:
        side = p["lid"] / 2
        return [(stamped_lid(side, z1, top - z1), LID), triangle(half - 0.25 * k, 1.2 * k, z1)]
    upright = lambda b: b[5] - b[2] > (top - z1) / 2
    plate = rounded_edges(box(-half, -half, z1, half, half, top), 0.5, upright)
    corner = half - 1.2
    plate = BRepAlgoAPI_Cut(plate, disc(-corner, corner, top - 0.08, top + 0.1, 0.4)).Shape()   # not raised: the
    return [(plate, LID), (disc(-corner, corner, top - 0.08, top - 0.07, 0.4), DOT)]           # top stays the highest


def model(name: str, p: dict, dst: Path) -> None:
    """Balls, substrate and whatever sits on it."""
    half, z0 = p["body"] / 2, p["a1"]
    z1 = z0 + p["substrate"]
    top = {"mould": lambda: mould(p, z1), "die": lambda: bare_die(name, p, z1), "lid": lambda: lid(p, z1)}[p["kind"]]()
    ball, places = balls(name, p)
    shapes = [*substrate(half, z0, z1), *top, (ball, SOLDER)]
    write(shapes, dst, compact=True, places={len(shapes) - 1: places})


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
        model(name, p, dst)
        written += 1
    print(f"{written} models written")


if __name__ == "__main__":
    main()
