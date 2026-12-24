"""3D models of SFP connectors and cages, drawn from data/generated/models.json (pip install cadquery-ocp).

Plain shapes: overall size, port openings, pins and springs in the right place. Not the vendors' models.
"""
from __future__ import annotations

import json
from pathlib import Path

from OCP.BRep import BRep_Builder
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.TopoDS import TopoDS_Compound

from common.step import box, write

STEEL, SPRING, BLACK, GOLD = (0.72, 0.73, 0.75), (0.80, 0.81, 0.83), (0.09, 0.09, 0.10), (0.85, 0.68, 0.32)
WALL, FLOOR, TAIL = 0.25, 0.1, 2.05     # sheet, gap to the board, pins below the board (TE: 2.05)


def compound(shapes):
    out, b = TopoDS_Compound(), BRep_Builder()
    b.MakeCompound(out)
    for s in shapes:
        b.Add(out, s)
    return out


def cut(shape, *tools):
    for t in tools:
        shape = BRepAlgoAPI_Cut(shape, t).Shape()
    return shape


def cage(m: dict) -> list:
    """y is flipped: models have it pointing up."""
    x0, y0, x1, y1 = m["box"]
    h, pitch = m["height"], (y1 - y0 - 0.25) / m["ports"]
    shell = box(x0, -y1, FLOOR, x1, -y0, h)
    for i in range(m["ports"]):
        a, b = y0 + 0.125 + pitch * i + WALL, y0 + 0.125 + pitch * (i + 1) - WALL
        # open in front, and at the bottom where the connector comes in
        shell = cut(shell, box(x0 - 1, -b, FLOOR + WALL, x1 - WALL, -a, h - WALL), box(-6, -b, -1, x1 - WALL, -a, 1))
    pins = [box(x - 0.3, -y - 0.13, -TAIL, x + 0.3, -y + 0.13, FLOOR + 0.6) for x, y, _ in m["pins"]]
    springs, s = [], m["spring"]
    near, far = m["edge"] - 5, m["edge"] - 1
    for k in range(3):                                      # on both sides
        z = 1.8 + 2.6 * k
        springs += [box(near, -y0, z, far, -y0 + s, z + 1.6), box(near, -y1 - s, z, far, -y1, z + 1.6)]
    for i in range(m["ports"]):                             # and on top
        for k in range(4):
            y = y0 + 0.125 + pitch * i + 1.6 + 3.0 * k
            springs.append(box(near, -y - 2, h, far, -y, h + 0.6))
    return [(shell, STEEL), (compound(pins), STEEL), (compound(springs), SPRING)]


def connector(m: dict) -> list:
    x, y, h = m["body_l"] / 2, m["body_w"] / 2, m["height"]
    body = cut(box(-x, -y, 0.15, x, y, h), box(-x - 1, -4.75, 2.2, x - 1.5, 4.75, 3.8))
    posts = [box(-0.65, s * m["post_y"] - 0.65, -1.2, 0.65, s * m["post_y"] + 0.65, 0.3) for s in (-1, 1)]
    feet = []
    for i in range(10):
        for s, py in ((-1, m["pin1_y"] + 0.8 * i), (1, m["pin20_y"] + 0.8 * i)):
            a, b = sorted((s * (x - 0.3), s * (m["pad_x"] + 0.7)))
            feet.append(box(a, -py - 0.15, 0.02, b, -py + 0.15, 0.24))
    return [(body, BLACK), (compound(posts), BLACK), (compound(feet), GOLD)]


def build_all(folder: Path, force: bool) -> None:
    lib = next((folder / "footprints").glob("*.pretty")).stem
    n = 0
    for name, m in json.loads((folder / "data" / "generated" / "models.json").read_text(encoding="utf-8")).items():
        dst = folder / "3dmodels" / f"{lib}.3dshapes" / f"{name}.step"
        if force or not dst.exists():
            write(cage(m) if "ports" in m else connector(m), dst, compact=True)
            n += 1
    print(f"{n} models written")
