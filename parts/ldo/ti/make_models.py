#!/usr/bin/env python3
"""Draw the 3D models of the TI packages from TI's outline drawings (data/outlines.toml).
Run generate.py first; it writes data/generated/models.json with the lead positions.

    pip install cadquery-ocp
    python parts/ldo/ti/make_models.py            # missing models only
    python parts/ldo/ti/make_models.py --force
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import tomllib
from pathlib import Path

from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder, BRepPrimAPI_MakeSphere
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from common.moulded import gull, moulded, plate  # noqa: E402
from common.step import box as _box, write  # noqa: E402

BODY = (0.09, 0.09, 0.09)
TIN = (0.80, 0.80, 0.80)
DOT = (0.32, 0.32, 0.32)
SAME = {"KTT0003A": "KTT0003B"}     # drawn from the other drawing, see README


def box(x0, y0, z0, x1, y1, z1):
    """Box given in footprint coordinates (y down)."""
    return _box(min(x0, x1), min(-y0, -y1), z0, max(x0, x1), max(-y0, -y1), z1)


def build(o: dict, leads: list) -> list:
    x0, x1, y0, y1 = o["body"]
    z0, z1 = o["z"]
    out = []
    if "lead_z" in o:                                       # moulded body with bent leads
        out.append((moulded(o), BODY))
        for i, (x, y) in enumerate(leads, 1):
            s = 1 if x > (x0 + x1) / 2 else -1
            w = o.get(f"lead_w_{i}", o["lead_w"])
            out.append((gull(s, x1 if s > 0 else x0, o["span"][s > 0], o["foot"], y, w, o["t"], o["lead_z"]), TIN))
        if "stub" in o:
            out.append((box(x0 + 0.1, -o["lead_w"] / 2, o["lead_z"] - o["t"] / 2,
                            x0 - o["stub"], o["lead_w"] / 2, o["lead_z"] + o["t"] / 2), TIN))
        if "pad" in o:
            low = 0.0 if "tab" in o else z0 - 0.005         # with a tab the pad stands on the board
            px0, px1, py0, py1 = o["pad"]
            out.append((box(px0, py0, low, px1, py1, z0 + 0.1), TIN))
        if "tab" in o:
            out.append((plate(o["tab"], 0.0, o["tab_t"]), TIN))
    elif "ball" in o:                                       # bare chip on solder balls
        out.append((box(x0, y0, z0, x1, y1, z1), BODY))
        for x, y in leads:
            out.append((BRepPrimAPI_MakeSphere(gp_Pnt(x, -y, o["ball"] / 2), o["ball"] / 2).Shape(), TIN))
    else:                                                   # sawn body, terminals underneath
        out.append((box(x0, y0, z0, x1, y1, z1), BODY))
        e, h, f, d = 0.004, o["lead_w"] / 2, o["foot"], o["side"]
        for x, y in leads:
            if abs(x) / (x1 - x0) >= abs(y) / (y1 - y0):
                s = 1 if x > 0 else -1
                xe = x1 if s > 0 else x0
                out.append((box(xe + s * e, y - h, 0.0, xe - s * f, y + h, z0 + 0.01), TIN))
                out.append((box(xe + s * e, y - h, 0.0, xe - s * 0.02, y + h, d), TIN))
            else:
                s = 1 if y > 0 else -1
                ye = y1 if s > 0 else y0
                out.append((box(x - h, ye + s * e, 0.0, x + h, ye - s * f, z0 + 0.01), TIN))
                out.append((box(x - h, ye + s * e, 0.0, x + h, ye - s * 0.02, d), TIN))
        if "pad" in o:
            px0, px1, py0, py1 = o["pad"]
            out.append((box(px0, py0, 0.0, px1, py1, z0 + 0.01), TIN))
        if "diamond" in o:
            q = o["diamond"] / math.sqrt(2)
            out.append((plate([(q, 0), (0, q), (-q, 0), (0, -q)], 0.0, z0 + 0.01), TIN))
    # pin 1 mark
    side = min(x1 - x0, y1 - y0)
    r = max(0.05, min(0.5, 0.075 * side))
    taper = math.tan(math.radians(o.get("draft", 0))) * (z1 - o.get("lead_z", z1))
    m = taper + 1.9 * r + 0.02 * side
    out.append((BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(x0 + m, -(y0 + m), z1 - 0.004), gp_Dir(0, 0, 1)),
                                         r, 0.008).Shape(), DOT))
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description="Build the TI package 3D models.")
    ap.add_argument("--force", action="store_true", help="rebuild models that already exist")
    args = ap.parse_args()
    outlines = tomllib.loads((HERE / "data" / "outlines.toml").read_text())
    n = 0
    for name, spec in json.loads((HERE / "data" / "generated" / "models.json").read_text()).items():
        dst = HERE / "3dmodels" / "TI_Packages.3dshapes" / f"{name}.step"
        if dst.exists() and not args.force:
            continue
        drawing = name.split("_TI_")[1]
        write(build(outlines[SAME.get(drawing, drawing)], spec["leads"]), dst)
        n += 1
    print(f"{n} models written")


if __name__ == "__main__":
    main()
