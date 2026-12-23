#!/usr/bin/env python3
"""Draw the models Wuerth doesn't provide, from data/generated/models.json
(cadquery-ocp). The rest come from fetch_models.py.

    python parts/spacers/wurth/make_models.py [--force]
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse  # noqa: E402
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder  # noqa: E402
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt  # noqa: E402

from common.step import write  # noqa: E402

TIN = (0.72, 0.73, 0.75)


def cylinder(d: float, z0: float, z1: float):
    return BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(0, 0, z0), gp_Dir(0, 0, 1)), d / 2, z1 - z0).Shape()


def spacer(m: dict):
    body = BRepAlgoAPI_Fuse(cylinder(m["od"], 0, m["L"]), cylinder(m["spigot"], -m["depth"], 0)).Shape()
    return BRepAlgoAPI_Cut(body, cylinder(m["bore"], -m["depth"] - 1, m["L"] + 1)).Shape()


def main() -> None:
    out = HERE / "3dmodels" / "Wurth_Spacers.3dshapes"
    n = 0
    for name, m in json.loads((HERE / "data" / "generated" / "models.json").read_text()).items():
        dst = out / f"{name}.step"
        if dst.exists() and "--force" not in sys.argv:
            continue
        write([(spacer(m), TIN)], dst)
        n += 1
    print(f"{n} models written")


if __name__ == "__main__":
    main()
