#!/usr/bin/env python3
"""Draw the straight wires (cadquery-ocp). z = 0 is the top of the board that carries the footprint.

    python parts/wires/silver/make_models.py            # missing models only
    python parts/wires/silver/make_models.py --force
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))

from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder  # noqa: E402
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt  # noqa: E402

from common.step import write  # noqa: E402

SILVER = (0.88, 0.88, 0.86)


def main() -> None:
    lib = next((HERE / "footprints").glob("*.pretty")).stem
    out = HERE / "3dmodels" / f"{lib}.3dshapes"
    out.mkdir(parents=True, exist_ok=True)
    for name, m in json.loads((HERE / "data" / "generated" / "models.json").read_text(encoding="utf-8")).items():
        if "--force" in sys.argv or not (out / f"{name}.step").exists():
            wire = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(0, 0, m["z0"]), gp_Dir(0, 0, 1)), m["d"] / 2, m["z1"] - m["z0"]).Shape()
            write([(wire, SILVER)], out / f"{name}.step", compact=True)
            print(name)


if __name__ == "__main__":
    main()
