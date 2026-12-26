#!/usr/bin/env python3
"""Generate the two TO-220 footprints (upright, and lying in a board cut-out) from data/to220.toml."""
import sys
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from common import kicad as g, simple  # noqa: E402

FPLIB = "Infineon_TO-220"


def load() -> dict:
    """The outline, pad and variant tables."""
    return tomllib.loads((HERE / "data" / "to220.toml").read_text(encoding="utf-8"))


def pads(d: dict) -> str:
    """Three oval through holes, pin 1 (gate) on the left; pin 1 is rectangular."""
    (w, h), drill = d["pads"]["size"], d["pads"]["drill"]
    return "".join(
        f"\t(pad \"{n}\" thru_hole {'rect' if n == 1 else 'oval'} (at {g.f((n - 2) * d['outline']['e'])} 0) "
        f"(size {g.f(w)} {g.f(h)}) (drill {g.f(drill)}) (layers \"*.Cu\" \"*.Mask\") (uuid {g.q(g.uid())}))\n"
        for n in (1, 2, 3))


def upright(d: dict) -> None:
    """Standing part, tab towards -y. The courtyard leaves room for a clip-on heatsink."""
    o, v = d["outline"], d["upright"]
    name = v["name"]
    g.uid_scope(name)
    hx, back, front = o["E"] / 2, -o["A2"], o["A"] - o["A2"]
    fab = simple.box_lines(-hx, back, hx, front, "F.Fab", g.FAB_W)
    fab += g.line(-hx, back + o["A1"], hx, back + o["A1"], "F.Fab", g.FAB_W)
    silk = simple.box_lines(-hx - 0.12, back - 0.12, hx + 0.12, front + 0.12, "F.SilkS", 0.15)
    silk += g.line(-hx, back + o["A1"], hx, back + o["A1"], "F.SilkS", 0.15) if back + o["A1"] < -1.6 else ""
    side, behind = v["clip"]
    crt = simple.courtyard([(-hx - side, back - behind, hx + side, front)])
    simple.footprint(HERE, FPLIB, name, "TO-220-3 upright, room for a clip-on heatsink behind the tab",
                     "through_hole", fab + silk + crt, pads(d), (0, back - 7.2), front + 1.4)


def cutout(d: dict) -> None:
    """Lying flat in a cut-out, metal face down on a heatsink under the board, leads bent into the holes."""
    o, v = d["outline"], d["cutout"]
    name = v["name"]
    g.uid_scope(name)
    hx, near = o["E"] / 2, -v["bend"]
    far = near - o["D"]
    cx, y0, y1 = o["E_max"] / 2 + v["clearance"], near - o["D_max"] - v["clearance"], near + v["clearance"]
    fab = simple.box_lines(-hx, far, hx, near, "F.Fab", g.FAB_W)
    fab += g.line(-hx, near - o["D1"], hx, near - o["D1"], "F.Fab", g.FAB_W)
    fab += "".join(g.line(x, near, x, 0, "F.Fab", g.FAB_W) for x in (-o["e"], 0, o["e"]))
    edge = simple.box_lines(-cx, y0, cx, y1, "Edge.Cuts", 0.05)
    s = 0.3
    silk = "".join(g.line(*a, *b, "F.SilkS", 0.15) for a, b in
                   (((-cx - s, y1), (-cx - s, y0 - s)), ((-cx - s, y0 - s), (cx + s, y0 - s)),
                    ((cx + s, y0 - s), (cx + s, y1))))
    w, h = d["pads"]["size"]
    crt = simple.courtyard([(-cx - s, y0 - s, cx + s, y1), (-o["e"] - w / 2, y1 - 0.5, o["e"] + w / 2, h / 2)])
    simple.footprint(HERE, FPLIB, name,
                     f"TO-220-3 flat in a board cut-out, heatsink face {v['heatsink']} mm below the board top",
                     "through_hole", fab + edge + silk + crt, pads(d), (0, h / 2 + 1.2), h / 2 + 2.8)


def main() -> None:
    """Write both footprints."""
    d = load()
    upright(d)
    cutout(d)
    print("2 footprints")


if __name__ == "__main__":
    main()
