#!/usr/bin/env python3
"""Generate the symbol and footprint of Vishay's VR37 high voltage resistor from data/vr37.toml."""
import sys
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from common import ic, kicad as g, simple  # noqa: E402
from common.sfp import _pin  # noqa: E402

LIB, FPLIB = "Vishay_HV_Resistor", "Vishay_HV_Resistor_Packages"


def load() -> dict:
    """The part and package tables."""
    return tomllib.loads((HERE / "data" / "vr37.toml").read_text(encoding="utf-8"))


def footprint(part: dict, p: dict) -> None:
    """Horizontal axial part. No silkscreen at all: nothing may sit between pads that carry kilovolts."""
    name = p["name"]
    g.uid_scope(name)
    x, half, r, pad = p["pitch"] / 2, p["body_l2"] / 2, p["body_d"] / 2, p["pad"]
    fab = simple.box_lines(-half, -r, half, r, "F.Fab", g.FAB_W)
    fab += g.line(-x, 0, -half, 0, "F.Fab", g.FAB_W) + g.line(half, 0, x, 0, "F.Fab", g.FAB_W)
    crt = simple.courtyard([(-half, -r, half, r), (-x - pad / 2, -pad / 2, x + pad / 2, pad / 2)])
    text = "".join(f"\t(pad {g.q(n)} thru_hole circle (at {g.f(px)} 0) (size {g.f(pad)} {g.f(pad)}) "
                   f"(drill {g.f(p['drill'])}) (layers \"*.Cu\" \"*.Mask\") (uuid {g.q(g.uid())}))\n"
                   for n, px in (("1", -x), ("2", x)))
    simple.footprint(HERE, FPLIB, name, "Axial resistor, Vishay 0309 size, horizontal, 15.24 mm pitch",
                     "through_hole", fab + crt, text, (-x - 3.5, 0), r + 1.2)


def main() -> None:
    """Write the library and the footprint."""
    d = load()
    footprint(d["part"], d["package"])
    body = ("\t\t\t(rectangle (start -1.016 2.54) (end 1.016 -2.54)\n"
            "\t\t\t\t(stroke (width 0.254) (type default)) (fill (type none)))\n")
    body += _pin("passive", 0, 3.81, 270, "~", "1") + _pin("passive", 0, -3.81, 90, "~", "2")
    body = body.replace("(length 2.54)", "(length 1.27)")
    out = simple.symbols("R_Vishay_VR37", "R", d["part"], f"{FPLIB}:{d['package']['name']}", body, (2.54, 2.54),
                         "\t\t(pin_numbers hide)\n\t\t(pin_names (offset 0))\n")
    ic.write_library(HERE / "symbols" / f"{LIB}.kicad_sym", out)
    print("1 part, 1 footprint")


if __name__ == "__main__":
    main()
