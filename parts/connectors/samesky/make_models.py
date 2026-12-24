#!/usr/bin/env python3
"""Turn Same Sky's 3D model to the footprint's axes and colour it (cadquery-ocp).

    python parts/connectors/samesky/make_models.py

The file is one solid with y up, the board at y = -4.57 and z along the plug. Its faces are sorted by where they are: the parts of
the contacts that no housing hides get gold, what is inside the shell gets black, the rest is steel.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))

from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform  # noqa: E402
from OCP.gp import gp_Trsf  # noqa: E402
from OCP.TopAbs import TopAbs_FACE  # noqa: E402
from OCP.TopExp import TopExp_Explorer  # noqa: E402

from common.sfp_step import BLACK, GOLD, STEEL, compound  # noqa: E402
from common.step import write  # noqa: E402
from common.vendor_step import bbox, read_coloured  # noqa: E402

AXIS = 4.57                                     # the middle of the receptacle above the board, datasheet p. 2


def placed(path: Path, m: dict):
    solid = read_coloured(path)[0][0]
    _, _, _, _, _, z1 = bbox([solid])
    t = gp_Trsf()                               # x stays, y -> up, z -> towards the plug, which comes from -y
    t.SetValues(1, 0, 0, 0, 0, 0, -1, z1 - m["front"], 0, 1, 0, AXIS)
    return BRepBuilderAPI_Transform(solid, t, True).Shape()


def faces(shape) -> list:
    out, e = [], TopExp_Explorer(shape, TopAbs_FACE)
    while e.More():
        out.append((e.Current(), bbox([e.Current()])))
        e.Next()
    return out


def coloured(shape, m: dict) -> list:
    groups: dict[str, list] = {"steel": [], "black": [], "gold": []}
    for face, (x0, y0, z0, x1, y1, z1) in faces(shape):
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        pin = any(abs(cx - x) < 0.2 and abs(-cy - y) < 0.2 for x, y in m["contacts"])
        if pin and z0 < 0 and x1 - x0 < 0.4 and y1 - y0 < 0.4:
            groups["gold"].append(face)
        elif max(abs(x0), abs(x1)) < 1.25 and 0.5 < (z0 + z1) / 2 < m["height"] - 0.5:         # not the shell's top and bottom
            groups["black"].append(face)
        else:
            groups["steel"].append(face)
    return [(compound(groups[k]), c) for k, c in (("steel", STEEL), ("black", BLACK), ("gold", GOLD)) if groups[k]]


if __name__ == "__main__":
    lib = next((HERE / "footprints").glob("*.pretty")).stem
    for name, m in json.loads((HERE / "data" / "generated" / "models.json").read_text(encoding="utf-8")).items():
        path = next((HERE / "vendor_step").glob(f"*{m['model'].upper()}*"))
        write(coloured(placed(path, m), m), HERE / "3dmodels" / f"{lib}.3dshapes" / f"{name}.step", compact=True)
        print(name)
