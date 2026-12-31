"""Footprints without pads for the straight-terminal (M2) switch, origin at its centre.

Panel_Hole: the bushing goes through a round hole and is bolted to the board.
Panel_Cutout: the whole body goes through a rounded rectangle cut in the board.
"""
from __future__ import annotations

from pathlib import Path

from common import kicad as g
from common.simple import REPO, box_lines

HERE = Path(__file__).resolve().parent
LIB = "Dailywell_Switches"


def rounded(hx: float, hy: float, r: float, layer: str, width: float) -> str:
    """A rounded rectangle about the origin; r = hx = hy gives a circle."""
    return g.draw(g.chain(*g.as_items(g.RRect(0, 0, hx, hy, r).prims())), layer, width)


def model(c: dict, kind: str, z: float) -> str:
    """The M2 model, moved from pin 1 to the centre of the body and to height z."""
    b = c["body"]
    cx = 0 if kind == "SPDT" else b["pole_pitch"] / 2
    path = f"${{GIGALIB_DIR}}/{HERE.relative_to(REPO).as_posix()}/3dmodels/{LIB}.3dshapes"
    return (f"\t(model {g.q(f'{path}/SW_Dailywell_1M_{kind}_M2.step')}\n"
            f"\t\t(offset (xyz {g.f(-cx)} {g.f(-b['pitch'])} {g.f(z)})) "
            "(scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))\n")


def write(c: dict, kind: str, style: str) -> None:
    """Write one footprint; style is Hole or Cutout."""
    b, p = c["body"], c["panel"]
    name = f"SW_Dailywell_1M_{kind}_Panel_{style}"
    g.uid_scope(name)
    hx, hy = b["width"][kind] / 2, b["length"] / 2
    m = g.CRT_MARGIN
    if style == "Hole":
        r, ring = p["hole"] / 2, p["ring_dia"] / 2
        art = box_lines(-hx, -hy, hx, hy, "B.Fab", g.FAB_W)
        art += box_lines(-hx - 0.11, -hy - 0.11, hx + 0.11, hy + 0.11, "B.SilkS", 0.12)
        art += box_lines(-hx - m, -hy - m, hx + m, hy + m, "B.CrtYd", g.CRT_W)
        art += rounded(ring, ring, ring, "F.Fab", g.FAB_W)
        art += rounded(ring + m, ring + m, ring + m, "F.CrtYd", g.CRT_W)
        hole = (f'\t(pad "" np_thru_hole circle (at 0 0) (size {g.f(2 * r)} {g.f(2 * r)}) '
                f'(drill {g.f(2 * r)}) (layers "*.Cu" "*.Mask") (uuid {g.q(g.uid())}))\n')
        top, z = max(hy, ring) + 1.3, -(p["board"] + b["depth"])
        text = f"{kind}, round hole in the board for the bushing, bolted, terminals wired"
    else:
        cx, cy, r = hx + p["cutout_gap"], hy + p["cutout_gap"], p["cutout_radius"]
        art = rounded(cx, cy, r, "Edge.Cuts", 0.05) + box_lines(-hx, -hy, hx, hy, "F.Fab", g.FAB_W)
        for side in ("F", "B"):
            art += rounded(cx + m, cy + m, r + m, f"{side}.CrtYd", g.CRT_W)
        hole, top, z = "", cy + 1.3, -p["board"]
        text = f"{kind}, rounded cutout in the board that the whole body goes through"
    out = (f"(footprint {g.q(name)}\n\t(version {g.FP_VERSION})\n\t(generator {g.q(g.GENERATOR)})\n"
           f"\t(generator_version \"1.0\")\n\t(layer \"F.Cu\")\n"
           f"\t(descr {g.q('Dailywell 1M toggle switch, ' + text)})\n\t(attr exclude_from_pos_files)\n"
           + g.fp_text("Reference", "REF**", -round(top, 3), "F.SilkS")
           + g.fp_text("Value", name, round(top, 3), "F.Fab") + art + hole + model(c, kind, z) + ")\n")
    (HERE / "footprints" / f"{LIB}.pretty" / f"{name}.kicad_mod").write_text(out, encoding="utf-8")
