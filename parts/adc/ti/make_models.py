#!/usr/bin/env python3
"""3D model of the TQFP-64 (PAG), drawn from the dimensions in data/ads1299.toml
with the TI LDO model builder.

    pip install cadquery-ocp
    python parts/adc/ti/make_models.py [--force]
"""
from __future__ import annotations

import importlib.util
import sys
import tomllib
from pathlib import Path

from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt, gp_Trsf

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(REPO))
from common.step import write  # noqa: E402

_s = importlib.util.spec_from_file_location("tim", REPO / "parts/ldo/ti/make_models.py")
tim = importlib.util.module_from_spec(_s)
_s.loader.exec_module(tim)


def main() -> None:
    p = tomllib.loads((HERE / "data" / "ads1299.toml").read_text())["package"]
    dst = HERE / "3dmodels" / "TI_ADC_Packages.3dshapes" / f"{p['name']}.step"
    if dst.exists() and "--force" not in sys.argv:
        return print("0 models written")
    h, half = p["body"] / 2, p["span"] / 2
    z0, z1 = p["z"]
    o = {"body": [-h, h, -h, h], "z": p["z"], "lead_z": (z0 + z1) / 2, "t": p["lead_t"],
         "lead_w": p["lead_w"], "foot": p["foot"], "span": [-half, half], "draft": 8}
    offs = [(i - 7.5) * p["pitch"] for i in range(16)]
    # body, left and right leads and the pin-1 dot; the other two rows are turned copies
    shapes = tim.build(o, [(s * half, y) for s in (-1, 1) for y in offs])
    turn = gp_Trsf()
    turn.SetRotation(gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1)), 1.5707963267948966)
    shapes += [(BRepBuilderAPI_Transform(s, turn, True).Shape(), c) for s, c in shapes if c == tim.TIN]
    write(shapes, dst)
    print("1 models written")


if __name__ == "__main__":
    main()
