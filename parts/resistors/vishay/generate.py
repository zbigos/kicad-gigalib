#!/usr/bin/env python3
"""Generate the symbols and footprints of Vishay's high voltage resistors from data/resistors.toml.

No silkscreen between pads anywhere: the pads carry kilovolts.
"""
import sys
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from common import ic, kicad as g, simple  # noqa: E402
from common.sfp import _pin  # noqa: E402
from series import parts  # noqa: E402

LIB, FPLIB = "Vishay_HV_Resistor", "Vishay_HV_Resistor_Packages"


def load() -> dict:
    """The series and package tables, with one chip package per case size."""
    d = tomllib.loads((HERE / "data" / "resistors.toml").read_text(encoding="utf-8"))
    c = d["chip"]
    for size, s in d["chips"].items():
        (length, width), gap = s["body"], round(s["body"][0] - 2 * c["terminal"], 1)
        d["packages"][size] = {"name": f"R_{size}_Vishay_CRHV", "size": size, "body": [length, width],
                               "height": c["height"], "terminal": c["terminal"], "gap": gap,
                               "pad": [c["pad_length"], round(width + c["pad_extra"], 2)]}
    return d


def axial(p: dict) -> None:
    """Horizontal axial part."""
    name = p["name"]
    g.uid_scope(name)
    x, half, r, pad = p["pitch"] / 2, p["body_l2"] / 2, p["body_d"] / 2, p["pad"]
    fab = simple.box_lines(-half, -r, half, r, "F.Fab", g.FAB_W)
    fab += g.line(-x, 0, -half, 0, "F.Fab", g.FAB_W) + g.line(half, 0, x, 0, "F.Fab", g.FAB_W)
    crt = simple.courtyard([(-half, -r, half, r), (-x - pad / 2, -pad / 2, x + pad / 2, pad / 2)])
    text = "".join(f"\t(pad {g.q(n)} thru_hole circle (at {g.f(px)} 0) (size {g.f(pad)} {g.f(pad)}) "
                   f"(drill {g.f(p['drill'])}) (layers \"*.Cu\" \"*.Mask\") (uuid {g.q(g.uid())}))\n"
                   for n, px in (("1", -x), ("2", x)))
    simple.footprint(HERE, FPLIB, name, "Axial resistor, Vishay VR37 and HVR37, horizontal, 15.24 mm pitch",
                     "through_hole", fab + crt, text, (-x - 3.5, 0), r + 1.2)


def chip(p: dict) -> None:
    """2512 chip with the pads pushed as far apart as the terminals allow, and its solder model."""
    name = p["name"]
    g.uid_scope(name)
    (bl, bw), (w, h) = p["body"], p["pad"]
    x = (p["gap"] + w) / 2
    fab = simple.box_lines(-bl / 2, -bw / 2, bl / 2, bw / 2, "F.Fab", g.FAB_W)
    crt = simple.courtyard([(-bl / 2, -bw / 2, bl / 2, bw / 2), (-x - w / 2, -h / 2, x + w / 2, h / 2)])
    text = simple.smd_pad("1", -x, 0, w, h) + simple.smd_pad("2", x, 0, w, h)
    simple.footprint(HERE, FPLIB, name, f"{p['size']} high voltage chip resistor, Vishay CRHV", "smd",
                     fab + crt, text, (0, -h / 2 - 1.2), h / 2 + 1.2)
    path = HERE / "footprints" / f"{FPLIB}.pretty" / f"{name}.kicad_mod"
    models = f"${{GIGALIB_DIR}}/{HERE.relative_to(simple.REPO).as_posix()}/3dmodels/{FPLIB}.3dshapes"
    path.write_text(g.with_solder(path.read_text(encoding="utf-8"), models, 0.3), encoding="utf-8")


def drawing() -> str:
    """A vertical resistor."""
    body = ("\t\t\t(rectangle (start -1.016 2.54) (end 1.016 -2.54)\n"
            "\t\t\t\t(stroke (width 0.254) (type default)) (fill (type none)))\n")
    pins = _pin("passive", 0, 3.81, 270, "~", "1") + _pin("passive", 0, -3.81, 90, "~", "2")
    return body + pins.replace("(length 2.54)", "(length 1.27)")


def main() -> None:
    """Write the library and the footprints."""
    d = load()
    axial(d["packages"]["axial"])
    for size in d["chips"]:
        chip(d["packages"][size])
    (HERE / "data" / "generated").mkdir(exist_ok=True)
    g.write_solder_manifest(HERE / "data" / "generated" / "solder.json",
                            [d["packages"][size]["name"] for size in d["chips"]])
    at, flags = (2.54, 2.54), "\t\t(pin_numbers hide)\n\t\t(pin_names (offset 0))\n"
    out = "".join(simple.base_symbol(f"R_Vishay_{s}", "R", drawing(), at, flags) for s in d["series"])
    rows = parts(d)
    for series, package, part in rows:
        fp = f"{FPLIB}:{d['packages'][package]['name']}"
        out += simple.part_symbol(f"R_Vishay_{series}", "R", part, fp, at)
    ic.write_library(HERE / "symbols" / f"{LIB}.kicad_sym", out)
    print(f"{len(rows)} parts, {len(d['chips']) + 1} footprints")


if __name__ == "__main__":
    main()
