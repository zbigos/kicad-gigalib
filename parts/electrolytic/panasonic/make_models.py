#!/usr/bin/env python3
"""Build the Panasonic can capacitor 3D models from Panasonic's own STEP files.

vendor_step/<size code>.stp (which file for which can: data/<family>/models.toml)
is turned to KiCad's axes with + at -X, and coloured, because Panasonic's files
are plain grey: aluminium can, black seat plate, tin terminals, and the black
print that marks the cathode on the can top.

    pip install cadquery-ocp
    python parts/electrolytic/panasonic/make_models.py            # missing models only
    python parts/electrolytic/panasonic/make_models.py --force
"""
from __future__ import annotations

import argparse
import sys
import tomllib
from pathlib import Path

from OCP.BRep import BRep_Tool
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common, BRepAlgoAPI_Cut
from OCP.BRepFilletAPI import BRepFilletAPI_MakeFillet
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE, TopAbs_VERTEX
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[2]), str(HERE)]
import generate  # noqa: E402
from common.step import box, write  # noqa: E402
from common.vendor_step import bbox, oriented_solids  # noqa: E402

CAN = (0.80, 0.81, 0.83)
PLASTIC = (0.07, 0.07, 0.08)
TIN = (0.82, 0.82, 0.84)
CATHODE_MARK = (0.05, 0.05, 0.06)
INLAY = 0.03                 # depth of the cathode print, mm


def model_file(fam: str, pid: str) -> Path:
    F = generate.FAMILIES[fam]
    return HERE / "3dmodels" / f"{F['fp']}.3dshapes" / f"{generate.footprint_name(fam, pid)}.step"


def flat_faces(can, top: float) -> list:
    """Bounding boxes of the horizontal faces at the can's top."""
    out, e = [], TopExp_Explorer(can, TopAbs_FACE)
    while e.More():
        b = bbox([e.Current()])
        if b[2] > top - 0.01 and b[5] - b[2] < 5e-4 and b[3] - b[0] > 0.1:
            out.append(b)
        e.Next()
    return out


def cathode_mark(r: float, z: float):
    """The black print on the cathode (+X) side of the can top, as on the photos in
    Panasonic's datasheets: a circle segment with a bright rim left around it. r, z: radius
    and height of the flat top. It is inlaid flush, so it neither stands proud nor flickers."""
    r *= 0.94
    disc = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(0, 0, z - INLAY), gp_Dir(0, 0, 1)), r, INLAY).Shape()
    segment = BRepAlgoAPI_Common(disc, box(0.42 * r, -2 * r, z - 1, 2 * r, 2 * r, z + 1)).Shape()
    fil, e = BRepFilletAPI_MakeFillet(segment), TopExp_Explorer(segment, TopAbs_EDGE)
    while e.More():                                  # soften the two points
        x0, y0, z0, x1, y1, z1 = bbox([e.Current()])
        if z1 - z0 > 0.9 * INLAY and x1 - x0 < 1e-3 and y1 - y0 < 1e-3:
            fil.Add(0.05 * r, TopoDS.Edge(e.Current()))
        e.Next()
    return fil.Shape()


def build(src: Path, pk: dict, pin1: str = "+X") -> list:
    solids = oriented_solids(src, up="+Y", pin1=pin1)
    top = max(b[5] for _, b in solids)
    can, cb = max(solids, key=lambda sb: (sb[1][5] >= top - 1e-3, sb[1][2] > 0.2))
    rest = [sb for sb in solids if sb[0] is not can]
    # the seat plate (or anti-vibration cage) is the widest of the others
    plate = max(rest, key=lambda sb: (sb[1][3] - sb[1][0]) * (sb[1][4] - sb[1][1]))

    # the seat plate must have the shape the footprint draws
    e, reach = TopExp_Explorer(plate[0], TopAbs_VERTEX), 0.0
    while e.More():
        v = BRep_Tool.Pnt_s(TopoDS.Vertex(e.Current()))
        reach = max(reach, abs(v.Y()) - v.X())
        e.Next()
    chamfer = (pk["plate_A"] + pk["plate_B"]) / 2 - reach
    if abs(chamfer - pk["seat_plate_chamfer"]) > 0.05:
        raise SystemExit(f"{src.name}: chamfer is {chamfer:.2f} mm, packages.toml has {pk['seat_plate_chamfer']}")

    # Panasonic's files have the cathode print as a patch 1 um proud of the top: use it to
    # check the polarity, then level the top and inlay a print that can be seen
    faces = flat_faces(can, top)
    patch = max(faces, key=lambda b: b[2])
    if patch[0] + patch[3] <= 0:
        raise SystemExit(f"{src.name}: cathode print on the + side, check pin1 in models.toml")
    flat = min(b[2] for b in faces)
    r = max(max(-b[0], b[3], b[4]) for b in faces)
    ink = cathode_mark(r, flat)
    level = box(cb[0] - 1, cb[1] - 1, flat, cb[3] + 1, cb[4] + 1, top + 1)
    whole = ShapeUpgrade_UnifySameDomain(BRepAlgoAPI_Cut(can, level).Shape())      # no seam left by the patch
    whole.Build()
    can = BRepAlgoAPI_Cut(whole.Shape(), ink).Shape()
    return [(can, CAN)] + [(sb[0], PLASTIC if sb is plate else TIN) for sb in rest] + [(ink, CATHODE_MARK)]


def main() -> None:
    ap = argparse.ArgumentParser(description="Build the Panasonic can capacitor 3D models.")
    ap.add_argument("--force", action="store_true", help="rebuild models that already exist")
    args = ap.parse_args()
    n = 0
    for fam in generate.FAMILIES:
        packages, rows = generate.load(fam)
        models = tomllib.loads((HERE / "data" / fam / "models.toml").read_text())["models"]
        for pid in sorted({r["package"] for r, _ in rows}):
            dst = model_file(fam, pid)
            if dst.exists() and not args.force:
                continue
            m = models[pid]
            write(build(HERE / "vendor_step" / f"{m['src']}.stp", packages[pid], m.get("pin1", "+X")), dst)
            n += 1
    print(f"{n} can models written")


if __name__ == "__main__":
    main()
