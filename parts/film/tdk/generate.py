#!/usr/bin/env python3
"""Generate the symbol and footprint of TDK's B32652 film capacitor from data/b32652.toml."""
import sys
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from common import ic, kicad as g, simple  # noqa: E402
from common.sfp import _pin  # noqa: E402

LIB, FPLIB = "TDK_Film_Capacitor", "TDK_Film_Capacitor_Packages"


def load() -> dict:
    """The part and package tables."""
    return tomllib.loads((HERE / "data" / "b32652.toml").read_text(encoding="utf-8"))


def footprint(p: dict) -> None:
    """Box capacitor. The silkscreen marks only the two ends, outside the pads: nothing runs between them."""
    name = p["name"]
    g.uid_scope(name)
    hl, hw, x, pad = p["length"] / 2, p["width"] / 2, p["pitch"] / 2, p["pad"]
    sx, sy = hl + 0.12, hw + 0.12
    silk = "".join(g.line(s * sx, -sy, s * sx, sy, "F.SilkS", 0.15) for s in (-1, 1))
    fab = simple.box_lines(-hl, -hw, hl, hw, "F.Fab", g.FAB_W)
    crt = simple.courtyard([(-hl, -hw, hl, hw)])
    text = "".join(f"\t(pad {g.q(n)} thru_hole circle (at {g.f(px)} 0) (size {g.f(pad)} {g.f(pad)}) "
                   f"(drill {g.f(p['drill'])}) (layers \"*.Cu\" \"*.Mask\") (uuid {g.q(g.uid())}))\n"
                   for n, px in (("1", -x), ("2", x)))
    simple.footprint(HERE, FPLIB, name, "Film capacitor box, 15 mm lead spacing, TDK B32652", "through_hole",
                     fab + silk + crt, text, (0, -sy - 1.2), sy + 1.2)


def drawing() -> str:
    """A vertical non-polarised capacitor."""
    plate = ("\t\t\t(polyline (pts (xy -2.032 {0}) (xy 2.032 {0}))\n"
             "\t\t\t\t(stroke (width 0.508) (type default)) (fill (type none)))\n")
    pins = _pin("passive", 0, 3.81, 270, "~", "1") + _pin("passive", 0, -3.81, 90, "~", "2")
    return plate.format(0.762) + plate.format(-0.762) + pins.replace("(length 2.54)", "(length 3.048)")


def main() -> None:
    """Write the library and the footprint."""
    d = load()
    footprint(d["package"])
    out = simple.symbols("C_Film_TDK_B32652", "C", d["part"], f"{FPLIB}:{d['package']['name']}", drawing(),
                         (2.54, 2.54), "\t\t(pin_numbers hide)\n\t\t(pin_names (offset 0.254))\n")
    ic.write_library(HERE / "symbols" / f"{LIB}.kicad_sym", out)
    print("1 part, 1 footprint")


if __name__ == "__main__":
    main()
