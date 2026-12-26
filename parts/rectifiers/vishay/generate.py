#!/usr/bin/env python3
"""Generate the symbol and footprint of Vishay's US1M rectifier from data/us1.toml."""
import sys
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from common import ic, kicad as g, simple  # noqa: E402
from common.sfp import _pin  # noqa: E402

LIB, FPLIB = "Vishay_Rectifier", "Vishay_Rectifier_Packages"


def load() -> dict:
    """The part and package tables."""
    return tomllib.loads((HERE / "data" / "us1.toml").read_text(encoding="utf-8"))


def footprint(part: dict, p: dict) -> None:
    """Pad 1 is the cathode; the silkscreen closes around it."""
    name = p["name"]
    g.uid_scope(name)
    (w, h), (bl, bw) = p["pad"], p["body"]
    x = (p["gap"] + w) / 2
    edge, sx, sy = x + w / 2, x + w / 2 + 0.3, bw / 2 + 0.12
    silk = "".join(g.line(*a, *b, "F.SilkS", 0.15) for a, b in
                   (((bl / 2, -sy), (-sx, -sy)), ((-sx, -sy), (-sx, sy)), ((-sx, sy), (bl / 2, sy))))
    fab = simple.box_lines(-bl / 2, -bw / 2, bl / 2, bw / 2, "F.Fab", g.FAB_W)
    fab += g.line(-bl / 4, -bw / 2, -bl / 4, bw / 2, "F.Fab", g.FAB_W)
    half = p["span"] / 2
    crt = simple.courtyard([(-bl / 2, -bw / 2, bl / 2, bw / 2), (-max(edge, half), -h / 2, max(edge, half), h / 2)])
    text = simple.smd_pad("1", -x, 0, w, h) + simple.smd_pad("2", x, 0, w, h)
    simple.footprint(HERE, FPLIB, name, "SMA (DO-214AC), Vishay mounting pad layout", "smd",
                     fab + silk + crt, text, (0, -sy - 1.2), sy + 1.2)


def drawing() -> str:
    """A horizontal diode, cathode on the left."""
    line = "\t\t\t(polyline (pts {})\n\t\t\t\t(stroke (width 0.254) (type default)) (fill (type none)))\n"
    body = line.format("(xy -1.27 1.27) (xy -1.27 -1.27)")
    body += line.format("(xy 1.27 1.27) (xy 1.27 -1.27) (xy -1.27 0) (xy 1.27 1.27)")
    body += line.format("(xy -1.27 0) (xy 1.27 0)")
    return body + _pin("passive", -3.81, 0, 0, "K", "1") + _pin("passive", 3.81, 0, 180, "A", "2")


def solder(name: str) -> None:
    """Add the solder model to the footprint and record it for make_models.py."""
    path = HERE / "footprints" / f"{FPLIB}.pretty" / f"{name}.kicad_mod"
    models = f"${{GIGALIB_DIR}}/{HERE.relative_to(simple.REPO).as_posix()}/3dmodels/{FPLIB}.3dshapes"
    path.write_text(g.with_solder(path.read_text(encoding="utf-8"), models, 0.4), encoding="utf-8")
    (HERE / "data" / "generated").mkdir(exist_ok=True)
    g.write_solder_manifest(HERE / "data" / "generated" / "solder.json", [name])


def main() -> None:
    """Write the library and the footprint."""
    d = load()
    footprint(d["part"], d["package"])
    solder(d["package"]["name"])
    out = simple.symbols("D_Rectifier_Vishay_US1", "D", d["part"], f"{FPLIB}:{d['package']['name']}", drawing(),
                         (-2.54, 7.62), "\t\t(pin_numbers hide)\n\t\t(pin_names (offset 1.016) hide)\n")
    ic.write_library(HERE / "symbols" / f"{LIB}.kicad_sym", out)
    print("1 part, 1 footprint")


if __name__ == "__main__":
    main()
