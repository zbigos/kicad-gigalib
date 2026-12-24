#!/usr/bin/env python3
"""3D models of the CAMM connectors and backplates (pip install cadquery-ocp).

    python parts/memory_connectors/amphenol/make_models.py [--force]

Amphenol's STEP files, turned to KiCad's axes; plain blocks with holes for SOCAMM2. The backplates differ only in nut height,
so CMM5BP001's file serves for all: its nuts are cut and lengthened.
Connector: z = 0 is the top of the board. Backplate: z = 0 is the face against the board.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from OCP.Bnd import Bnd_Box  # noqa: E402
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common, BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse  # noqa: E402
from OCP.BRepBndLib import BRepBndLib  # noqa: E402
from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform  # noqa: E402
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder  # noqa: E402
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec  # noqa: E402

from common.step import box, write  # noqa: E402
from common.vendor_step import oriented_solids  # noqa: E402

COLOUR = {"connector": (0.10, 0.10, 0.11), "backplate": (0.72, 0.73, 0.75), "shim": (0.80, 0.74, 0.50)}
NUTS = (-36.36, 0.0, 36.36)


def up(shape, dz: float):
    t = gp_Trsf()
    t.SetTranslation(gp_Vec(0, 0, dz))
    return BRepBuilderAPI_Transform(shape, t, True).Shape()


def lowest(shape) -> float:
    """Exact: the plain bounding box is 0.06 mm off on the backplate's threads."""
    b = Bnd_Box()
    BRepBndLib.AddOptimal_s(shape, b, False, False)
    return b.CornerMin().Z()


def cylinder(x, d, z0, z1, y=0.0):
    return BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(x, y, z0), gp_Dir(0, 0, 1)), d / 2, z1 - z0).Shape()


def drawn(m: dict):
    """Plain block with its holes or nuts, for parts without a STEP file."""
    sx, sy, sz = m["size"]
    z0, z1 = (0, sz) if m["kind"] == "connector" else (-sz, 0)
    shape = box(-sx / 2, -sy / 2, z0, sx / 2, sy / 2, z1)
    for x, y, d in m["holes"]:                              # KiCad's y points down
        if m["kind"] == "backplate":
            od, d = m["nut"]
            z1 = m["H"]
            shape = BRepAlgoAPI_Fuse(shape, cylinder(x, od, z0, z1, -y)).Shape()
        elif "peg" in m:                                    # round the screw, above and below
            od, d, long = m["peg"]
            shape = BRepAlgoAPI_Fuse(shape, cylinder(x, od, -long, sz + long, -y)).Shape()
        shape = BRepAlgoAPI_Cut(shape, cylinder(x, d, z0 - 3, z1 + 3, -y)).Shape()
    return shape


def build(m: dict) -> list:
    if "size" in m:
        return [drawn(m)]
    shapes = [s for s, _ in oriented_solids(HERE / "vendor_step" / m["step"], up="+X", pin1="+Z", center_xy=True)]
    z0 = min(map(lowest, shapes))
    shapes = [up(s, -z0 - m["below"]) for s in shapes]
    extra = m.get("H", 0) - m.get("nut_height", 0)
    if extra > 0:
        z, (od, bore) = 0.8, m["nut"]                       # cut half way up the nuts
        plate, = shapes
        low = BRepAlgoAPI_Common(plate, box(-50, -20, -5, 50, 20, z)).Shape()
        high = up(BRepAlgoAPI_Common(plate, box(-50, -20, z, 50, 20, 5)).Shape(), extra)
        shape = BRepAlgoAPI_Fuse(low, high).Shape()
        for x in NUTS:
            ring = BRepAlgoAPI_Cut(cylinder(x, od, z, z + extra), cylinder(x, bore, z - 1, z + extra + 1)).Shape()
            shape = BRepAlgoAPI_Fuse(shape, ring).Shape()
        shapes = [shape]
    return shapes


def main() -> None:
    n = 0
    for name, m in json.loads((HERE / "data" / "generated" / "models.json").read_text()).items():
        dst = HERE / "3dmodels" / f"{name}.step"
        if dst.exists() and "--force" not in sys.argv:
            continue
        write([(s, COLOUR[m["kind"]]) for s in build(m)], dst, compact=True)
        n += 1
    print(f"{n} models written")


if __name__ == "__main__":
    main()
