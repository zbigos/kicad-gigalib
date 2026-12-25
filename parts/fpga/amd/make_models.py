#!/usr/bin/env python3
"""3D models of the Artix-7 484-ball packages.

FBG484 is the model in data/ (XC7A200T bare die, taken from the klein-star-ein board). SBG484 is the
same die, underfill and capacitors on a 19 mm substrate. FGG484 is drawn: a moulded cap with
chamfered corners.

    pip install cadquery-ocp
    python parts/fpga/amd/make_models.py [--force]
"""
from __future__ import annotations

import shutil
import sys
import tomllib
from pathlib import Path

from OCP.BRepAlgoAPI import BRepAlgoAPI_Common, BRepAlgoAPI_Cut
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon, BRepBuilderAPI_Transform
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder, BRepPrimAPI_MakePrism, BRepPrimAPI_MakeSphere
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


def balls(p: dict) -> tuple[object, list]:
    """One ball, cut flat at top and bottom, and the places of all 484."""
    r, height = p["ball"] / 2, p["standoff"]
    sphere = BRepPrimAPI_MakeSphere(gp_Pnt(0, 0, height / 2), r).Shape()
    ball = BRepAlgoAPI_Common(sphere, box(-r, -r, 0, r, r, height)).Shape()
    places = []
    for i in range(22):
        for j in range(22):
            move = gp_Trsf()
            move.SetTranslation(gp_Vec((i - 10.5) * p["pitch"], (j - 10.5) * p["pitch"], 0))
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


def moulded(p: dict, dst: Path) -> None:
    """FGG484: substrate, mould cap with chamfered corners, pin 1 dimple and gold corner triangle."""
    half, side, c = p["body"] / 2, p["mould_side"] / 2, p["chamfer"]
    z0 = p["standoff"]
    z1 = z0 + p["substrate"]
    z2 = z1 + p["mould"]
    corners = [(-side + c, -side), (side - c, -side), (side, -side + c), (side, side - c),
               (side - c, side), (-side + c, side), (-side, side - c), (-side, -side + c)]
    dimple = (-side + 2.4, side - 2.4)          # pin 1 is at -X, +Y
    cap = BRepAlgoAPI_Cut(prism(corners, z1, z2), disc(*dimple, z2 - 0.08, z2 + 0.1, 0.6)).Shape()
    edge = half - 0.25
    triangle = prism([(-edge, edge), (-edge, edge - 1.5), (-edge + 1.5, edge)], z1, z1 + 0.01)
    ball, places = balls(p)
    write([(box(-half, -half, z0, half, half, z1), SUBSTRATE), (cap, MOULD),
           (disc(*dimple, z2 - 0.08, z2 - 0.07, 0.6), DOT), (triangle, GOLD), (ball, SOLDER)],
          dst, compact=True, places={4: places})


def bare_die(p: dict, dst: Path) -> None:
    """SBG484: what sits on the FBG484's substrate, on a smaller one with a finer ball grid."""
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
    ball, places = balls(p)
    shapes = [(box(-half, -half, z0, half, half, top + z0 - bottom), SUBSTRATE), *mounted, (marker, GOLD), (ball, SOLDER)]
    write(shapes, dst, compact=True, places={len(shapes) - 1: places})


def main() -> None:
    """Write the models that are missing, or all of them with --force."""
    packages = tomllib.loads((HERE / "data" / "packages.toml").read_text(encoding="utf-8"))
    out = HERE / "3dmodels" / "AMD_Artix7_Packages.3dshapes"
    out.mkdir(parents=True, exist_ok=True)
    makers = {"Xilinx_FGG484": lambda dst: moulded(packages["FGG484"], dst),
              "Xilinx_FBG484": lambda dst: shutil.copyfile(FBG, dst),
              "Xilinx_SBG484": lambda dst: bare_die(packages["SBG484"], dst)}
    written = 0
    for name, make in makers.items():
        dst = out / f"{name}.step"
        if not dst.exists() or "--force" in sys.argv:
            make(dst)
            written += 1
    print(f"{written} models written")


if __name__ == "__main__":
    main()
