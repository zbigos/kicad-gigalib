#!/usr/bin/env python3
"""Draw the 1M toggles from the datasheet's dimensions (cadquery-ocp).

    python parts/switches/dailywell/make_models.py            # missing models only
    python parts/switches/dailywell/make_models.py --force
"""
from __future__ import annotations

import json
import math
import sys
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))

from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse  # noqa: E402
from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform  # noqa: E402
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCone, BRepPrimAPI_MakeCylinder, BRepPrimAPI_MakeSphere  # noqa: E402
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt, gp_Trsf  # noqa: E402

from common.step import box, write  # noqa: E402

# Colours as in the photos of the datasheet.
RED, STEEL = (0.62, 0.03, 0.05), (0.47, 0.48, 0.50)
NICKEL, CHROME, SILVER = (0.56, 0.54, 0.48), (0.61, 0.63, 0.67), (0.64, 0.63, 0.59)
# Not dimensioned: read off the drawings.
TILT = math.radians(12)            # lever throw from the middle
SHELL = 0.35                       # steel housing over the case
PIN_W, PIN_T = 1.27, 0.76          # page 8
BELOW = {"M2": 5.1, "M6": 3.18, "M7": 3.18}   # pin below the board face (pages 8, 9)


def fuse(first, *others):
    """Union of solids."""
    for other in others:
        first = BRepAlgoAPI_Fuse(first, other).Shape()
    return first


def head(c: dict, bushing: str, width: float) -> list:
    """Case, bushing and lever in the switch's own frame: terminal face at z = 0, lever along +z."""
    b, lever = c["body"], c["lever"]
    w, length, depth = width / 2, b["length"] / 2, b["depth"]
    front = depth + lever["bushing_length"][bushing]
    r = lever["bushing_dia"] / 2
    out = [(box(-w + SHELL, -length, 0, w - SHELL, length, depth - SHELL), RED),
           (fuse(box(-w, -length + 1.5, 2.0, -w + SHELL, length - 1.5, depth),
                 box(w - SHELL, -length + 1.5, 2.0, w, length - 1.5, depth),
                 box(-w, -length, depth - SHELL, w, length, depth)), STEEL)]
    core = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(0, 0, depth), gp_Dir(0, 0, 1)), r - 0.35, front - depth).Shape()
    rings, z, pitch = [], depth + 0.6, 0.635           # 40 threads per inch
    while bushing == "B1" and z + pitch <= front:
        for z0, r0, r1 in ((z, r - 0.35, r), (z + pitch / 2, r, r - 0.35)):
            axis = gp_Ax2(gp_Pnt(0, 0, z0), gp_Dir(0, 0, 1))
            rings.append(BRepPrimAPI_MakeCone(axis, r0, r1, pitch / 2).Shape())
        z += pitch
    if bushing != "B1":                                # B4 is plain
        core = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(0, 0, depth), gp_Dir(0, 0, 1)), r, front - depth).Shape()
    out.append((fuse(core, *rings) if rings else core, NICKEL))
    radius, height = lever["dia"] / 2, lever["height"][bushing]
    run = height / math.cos(TILT) - radius
    axis = gp_Ax2(gp_Pnt(0, 0, front - 1.0), gp_Dir(0, -math.sin(TILT), math.cos(TILT)))
    stem = BRepPrimAPI_MakeCylinder(axis, radius, run + 1.0).Shape()
    end = gp_Pnt(0, -run * math.sin(TILT), front + run * math.cos(TILT))
    out.append((fuse(stem, BRepPrimAPI_MakeSphere(end, radius).Shape()), CHROME))
    return out


def place(shape, rows: tuple):
    """shape turned and moved by a 3 x 4 matrix."""
    t = gp_Trsf()
    t.SetValues(*rows[0], *rows[1], *rows[2])
    return BRepBuilderAPI_Transform(shape, t, True).Shape()


def switch(c: dict, m: dict) -> list:
    """Every solid with its colour, board face at z = 0, pin 1 at 0, 0 (model y = -footprint y)."""
    b, land, term = c["body"], c["land"], m["term"]
    width = b["width"][m["kind"]]
    x0, y0, x1, y1 = m["box"]
    cx, cy, front = (x0 + x1) / 2, -(y0 + y1) / 2, -land["bracket_offset"]
    back = front + b["depth"]
    signal = [(n, x, -y) for n, x, y in m["pads"] if n != "MP"]
    if term == "M2":
        turn = ((1, 0, 0, cx), (0, 1, 0, cy), (0, 0, 1, 0))
        pins = [box(x - PIN_W / 2, y - PIN_T / 2, -BELOW[term], x + PIN_W / 2, y + PIN_T / 2, 0.1)
                for _, x, y in signal]
    else:
        if term == "M6":                               # poles stacked, throw sideways
            height = width / 2
            turn = ((0, -1, 0, cx), (0, 0, -1, back), (1, 0, 0, height))
            level = [height + (int(n) - 1) // 3 * b["pole_pitch"] - (m["poles"] - 1) * b["pole_pitch"] / 2
                     for n, _, _ in signal]
        else:                                          # M7: keyway side up
            height = b["length"] / 2
            turn = ((1, 0, 0, cx), (0, 0, -1, back), (0, 1, 0, height))
            level = [height + ((int(n) - 1) % 3 - 1) * b["pitch"] for n, _, _ in signal]
        pins = [fuse(box(x - PIN_W / 2, back - 0.1, z - PIN_T / 2, x + PIN_W / 2, y + PIN_T / 2, z + PIN_T / 2),
                     box(x - PIN_W / 2, y - PIN_T / 2, -BELOW[term], x + PIN_W / 2, y + PIN_T / 2, z))
                for (_, x, y), z in zip(signal, level)]
    out = [(place(s, turn), colour) for s, colour in head(c, m["bushing"], width)]
    out += [(s, SILVER) for s in pins]
    if term != "M2":                                   # bracket: plate behind the bushing, two legs
        half = land["bracket_pitch"] / 2
        for s in (-1, 1):
            x = cx + s * half
            out.append((box(x - PIN_W / 2, front - PIN_T / 2, -BELOW[term], x + PIN_W / 2, front + PIN_T / 2, 1.0),
                        STEEL))
        out.append((box(cx - half - 0.7, front - 0.4, 0, cx + half + 0.7, front, 2 * height - 0.4), STEEL))
    return out


def main() -> None:
    """Write the missing models (all with --force)."""
    c = tomllib.loads((HERE / "data" / "1m.toml").read_text(encoding="utf-8"))
    lib = next((HERE / "footprints").glob("*.pretty")).stem
    out = HERE / "3dmodels" / f"{lib}.3dshapes"
    out.mkdir(parents=True, exist_ok=True)
    for name, m in json.loads((HERE / "data" / "generated" / "models.json").read_text(encoding="utf-8")).items():
        if "--force" in sys.argv or not (out / f"{name}.step").exists():
            write(switch(c, m), out / f"{name}.step", compact=True)
            print(name)


if __name__ == "__main__":
    main()
