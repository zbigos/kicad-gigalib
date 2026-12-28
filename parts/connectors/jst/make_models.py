#!/usr/bin/env python3
"""Draw the upright XH headers from their dimensions (cadquery-ocp).

    python parts/connectors/jst/make_models.py            # missing models only
    python parts/connectors/jst/make_models.py --force
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))

from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse  # noqa: E402
from OCP.BRepPrimAPI import BRepPrimAPI_MakeWedge  # noqa: E402
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt  # noqa: E402

from common.step import box, write  # noqa: E402

NYLON, TIN = (0.86, 0.84, 0.77), (0.78, 0.78, 0.78)


def tip(x: float, y: float, z: float, w: float, direction: gp_Dir, across: gp_Dir):
    """The tapered end of a square pin of width w, grown from one corner of its base."""
    length, inset = 0.4, 0.17 * w
    axis = gp_Ax2(gp_Pnt(x, y, z), across.Crossed(direction), across)          # the wedge grows along the frame's y, `direction`
    return BRepPrimAPI_MakeWedge(axis, w, length, w, inset, inset, w - inset, w - inset).Solid()


def header(m: dict) -> list:
    """Housing and pins, y up, with the bottom of the pins on the board."""
    p, hl, hd, w = m["pin"], m["half_l"], m["depth"] / 2, m["wall"]
    base, top = p, p + m["height"]
    body = BRepAlgoAPI_Cut(box(-hl, -hd, base, hl, hd, top), box(-hl + w, -hd + w, base + w, hl - w, hd - w, top + 1)).Shape()
    for a, b in m["slots"]:                                                    # the slots are at y > 0 here
        body = BRepAlgoAPI_Cut(body, box(a, hd - w - 0.01, base + m["slot_from"], b, hd + 1, top + 1)).Shape()
    a, b = m["side_slot"]
    body = BRepAlgoAPI_Cut(body, box(-hl - 1, -b, base + m["slot_from"], hl + 1, -a, top + 1)).Shape()
    parts = [(body, NYLON)]
    up, back = gp_Dir(0, 0, 1), gp_Dir(0, -1, 0)
    for x in m["xs"]:
        py, x0, x1 = -m["post_y"], x - p / 2, x + p / 2
        post = box(x0, py - p / 2, 0, x1, py + p / 2, base + m["post_top"] - 0.4)
        tail = box(x0, -m["tail_y"] + 0.4, 0, x1, py + p / 2, p)
        pin = BRepAlgoAPI_Fuse(post, tail).Shape()
        ends = [tip(x0, py + p / 2, base + m["post_top"] - 0.4, p, up, gp_Dir(1, 0, 0)), tip(x0, -m["tail_y"] + 0.4, p, p, back, gp_Dir(1, 0, 0))]
        for e in ends:
            pin = BRepAlgoAPI_Fuse(pin, e).Shape()
        parts.append((pin, TIN))
    return parts


def main() -> None:
    lib = next((HERE / "footprints").glob("*.pretty")).stem
    out = HERE / "3dmodels" / f"{lib}.3dshapes"
    out.mkdir(parents=True, exist_ok=True)
    for name, m in json.loads((HERE / "data" / "generated" / "models.json").read_text(encoding="utf-8")).items():
        if "--force" in sys.argv or not (out / f"{name}.step").exists():
            write(header(m), out / f"{name}.step", compact=True)
            print(name)


if __name__ == "__main__":
    main()
