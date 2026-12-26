#!/usr/bin/env python3
"""Generate the symbols and footprints of TDK's B32652 film capacitors from data/b32652.{toml,csv}."""
import csv
import sys
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from common import ic, kicad as g, simple  # noqa: E402
from common.sfp import _pin  # noqa: E402

LIB, FPLIB, BASE = "TDK_Film_Capacitor", "TDK_Film_Capacitor_Packages", "C_Film_TDK_B32652"


def load() -> dict:
    """The series data, the rows of the ordering table and one package per box width."""
    d = tomllib.loads((HERE / "data" / "b32652.toml").read_text(encoding="utf-8"))
    with open(HERE / "data" / "b32652.csv", encoding="utf-8", newline="") as f:
        d["rows"] = list(csv.DictReader(f))
    sizes = sorted({(float(r["width"]), float(r["height"])) for r in d["rows"]})
    d["packages"] = {w: dict(d["package"], width=w, height=h,
                             name=f"C_Film_TDK_B32652_L18.0mm_W{w:.1f}mm_P15.00mm") for w, h in sizes}
    assert len(d["packages"]) == len(sizes), "one width has two heights"
    return d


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


def part(d: dict, row: dict, tol: str) -> dict:
    """The fields of one orderable part: a table row in one tolerance, untaped (packaging code 000)."""
    mpn = f"{row['code']}{tol}000"
    pct, vdc, vac = d["tolerances"][tol], int(row["v_dc"]), int(row["v_ac"])
    nf = f"{float(row['cap_nf']):g}"
    cap = f"{nf}nF" if float(nf) < 1000 else f"{float(nf) / 1000:g}uF"
    volts = f"{vdc / 1000:g}kV" if vdc >= 1000 else f"{vdc}V"
    fields = {"Manufacturer": "TDK", "MPN": mpn, "Capacitance": cap, "Tolerance": pct, "Voltage": f"{vdc} V",
              "AC voltage": f"{vac} V", "Dielectric": "PP",
              "Size": f"18 x {float(row['width']):g} x {float(row['height']):g} mm",
              "dV/dt max": f"{d['dvdt'][f'{vdc}/{vac}']} V/us", "Operating temperature": d["temperature"],
              "Series": "B32652"}
    return {"mpn": mpn, "datasheet_url": d["datasheet_url"], "spec": f"{cap} {volts} PP", "fields": fields,
            "description": f"Metallized polypropylene film capacitor, {cap} {pct}, {vdc} V DC / {vac} V AC, "
                           "15 mm lead spacing",
            "keywords": "capacitor film MKP polypropylene high voltage TDK EPCOS B32652"}


def main() -> None:
    """Write the library and the footprints."""
    d = load()
    for p in d["packages"].values():
        footprint(p)
    at = (2.54, 2.54)
    out = simple.base_symbol(BASE, "C", drawing(), at, "\t\t(pin_numbers hide)\n\t\t(pin_names (offset 0.254))\n")
    count = 0
    for row in d["rows"]:
        fp = f"{FPLIB}:{d['packages'][float(row['width'])]['name']}"
        for tol in d["tolerances"]:
            out += simple.part_symbol(BASE, "C", part(d, row, tol), fp, at)
            count += 1
    ic.write_library(HERE / "symbols" / f"{LIB}.kicad_sym", out)
    print(f"{count} parts, {len(d['packages'])} footprints")


if __name__ == "__main__":
    main()
