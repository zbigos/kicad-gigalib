#!/usr/bin/env python3
"""Turn Labfacility's 3D model to the footprint's axes, keeping its colours (cadquery-ocp).

    python parts/connectors/labfacility/make_models.py [--force]

The file has the plug face at x = 0, the body towards -x, the pins at x = -pin_from_face, y = +-pitch / 2 (+ on +y)
and the board at z = -4. The footprint wants the pins on its x axis, + on the right, the plug face towards -y in 3D
(towards +y in the footprint) and the board at z = 0.

The two contact springs are dense B-splines, 7 MB each. They are refitted to 0.002 mm (slim), which keeps their
volume and leaves the model at about 1 MB; a part whose volume would change by more than 0.1 % is kept as it is.
"""
from __future__ import annotations

import sys
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))

from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform  # noqa: E402
from OCP.BRepCheck import BRepCheck_Analyzer  # noqa: E402
from OCP.BRepGProp import BRepGProp  # noqa: E402
from OCP.GeomAbs import GeomAbs_C0  # noqa: E402
from OCP.GProp import GProp_GProps  # noqa: E402
from OCP.gp import gp_Trsf  # noqa: E402
from OCP.ShapeCustom import ShapeCustom, ShapeCustom_RestrictionParameters  # noqa: E402
from OCP.ShapeFix import ShapeFix_Shape  # noqa: E402

from common.step import write  # noqa: E402
from common.vendor_step import read_coloured  # noqa: E402

BOARD_Z = -4.0                                  # the board under the file's body
FIT = 0.002                                     # mm


def volume(shape) -> float:
    p = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, p)
    return p.Mass()


def slim(shape):
    """The shape with its B-splines refitted to FIT, or the shape itself if that changes it."""
    r = ShapeCustom.BSplineRestriction_s(shape, FIT, FIT, 6, 60, GeomAbs_C0, GeomAbs_C0, True, False,
                                         ShapeCustom_RestrictionParameters())
    fix = ShapeFix_Shape(r)
    fix.Perform()
    r = fix.Shape()
    ok = BRepCheck_Analyzer(r).IsValid() and abs(volume(r) - volume(shape)) <= 1e-3 * volume(shape)
    return r if ok else shape


def placed(shape, c: dict):
    """x' = y, y' = -(x + pin_from_face), z' = z - BOARD_Z: a quarter turn about z and a shift."""
    t = gp_Trsf()
    t.SetValues(0, 1, 0, 0, -1, 0, 0, -c["pin_from_face"], 0, 0, 1, -BOARD_Z)
    return BRepBuilderAPI_Transform(shape, t, True).Shape()


if __name__ == "__main__":
    lib = next((HERE / "footprints").glob("*.pretty")).stem
    for name, c in tomllib.loads((HERE / "data" / "footprints.toml").read_text(encoding="utf-8")).items():
        dst = HERE / "3dmodels" / f"{lib}.3dshapes" / f"{name}.step"
        if dst.exists() and "--force" not in sys.argv:
            continue
        parts = read_coloured(HERE / "vendor_step" / c["model"])
        write([(placed(slim(s), c), col) for s, col in parts], dst, compact=True)
        print(name)
