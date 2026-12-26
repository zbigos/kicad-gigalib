#!/usr/bin/env python3
"""Generate the symbols and footprint of Coilcraft's FL2015 CCFL transformers from data/fl2015.toml."""
import sys
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from common import ic, kicad as g, simple  # noqa: E402
from common.sfp import _pin  # noqa: E402

LIB, FPLIB = "Coilcraft_Transformer", "Coilcraft_Transformer_Packages"


def load() -> dict:
    """The part and package tables."""
    return tomllib.loads((HERE / "data" / "fl2015.toml").read_text(encoding="utf-8"))


def pads(p: dict) -> list[tuple[str, float, float]]:
    """(number, x, y): 1 to 6 up the right side, 7 to 10 down the left side (land pattern, p. 2)."""
    x, e = p["pad_x"], p["pitch"]
    right = [(str(n), x, e * (3.5 - n)) for n in range(1, 7)]
    left = [(str(n), -x, y) for n, y in zip(range(7, 11), (-2.5 * e, -1.5 * e, 1.5 * e, 2.5 * e))]
    return right + left


def winding(x: float, y0: float, y1: float, side: int) -> str:
    """Half circles from y0 down to y1, bulging towards side (+1 right, -1 left)."""
    n = round((y0 - y1) / 1.27)
    out = ""
    for i in range(n):
        a, b = y0 - 1.27 * i, y0 - 1.27 * (i + 1)
        out += (f"\t\t\t(arc (start {g.f(x)} {g.f(a)}) (mid {g.f(x + side * 0.635)} {g.f((a + b) / 2)}) "
                f"(end {g.f(x)} {g.f(b)})\n\t\t\t\t(stroke (width 0.254) (type default)) (fill (type none)))\n")
    return out


def wire(*pts: tuple[float, float]) -> str:
    """A thin line inside the symbol."""
    xy = " ".join(f"(xy {g.f(x)} {g.f(y)})" for x, y in pts)
    return f"\t\t\t(polyline (pts {xy})\n\t\t\t\t(stroke (width 0.254) (type default)) (fill (type none)))\n"


def drawing(schematic: str) -> str:
    """Primary 1-3-5 and feedback 2-4 on the left, secondary on the right.

    Schematic A: secondary 8-9. Schematic B: the top of the secondary is joined to pin 3 inside, 9 comes out.
    """
    art = winding(-2.54, 10.16, 5.08, 1) + winding(-2.54, 5.08, 0, 1) + winding(-2.54, -5.08, -10.16, 1)
    art += winding(2.54, 10.16, -10.16, -1)
    art += wire((-0.508, 10.16), (-0.508, -10.16)) + wire((0.508, 10.16), (0.508, -10.16))
    art += wire((-2.54, 10.16), (-5.08, 10.16)) + wire((-2.54, 5.08), (-5.08, 5.08)) + wire((-2.54, 0), (-5.08, 0))
    art += wire((-2.54, -5.08), (-5.08, -5.08)) + wire((-2.54, -10.16), (-5.08, -10.16))
    art += wire((2.54, -10.16), (5.08, -10.16))
    if schematic == "A":
        art += wire((2.54, 10.16), (5.08, 10.16))
    else:
        art += wire((2.54, 10.16), (2.54, 12.7), (-4.064, 12.7), (-4.064, 5.08))
    left = [("1", "PRI", 10.16), ("3", "CT", 5.08), ("5", "PRI", 0), ("2", "FB", -5.08), ("4", "FB", -10.16)]
    art += "".join(_pin("passive", -7.62, y, 0, name, num) for num, name, y in left)
    sec = (("8", 10.16), ("9", -10.16)) if schematic == "A" else (("9", -10.16),)
    art += "".join(_pin("passive", 7.62, y, 180, "SEC", num) for num, y in sec)
    nc = ("6", "7", "10") if schematic == "A" else ("6", "7", "8", "10")
    art += "".join(_pin("no_connect", 0, -12.7, 90, "NC", num, True) for num in nc)
    for text, x, y in (("PRI", -5.08, 2.54), ("FB", -5.08, -7.62), ("SEC", 5.08, 0)):
        art += (f"\t\t\t(text {g.q(text)} (at {g.f(x)} {g.f(y)} 0)\n"
                "\t\t\t\t(effects (font (size 1.27 1.27))))\n")
    return art


def footprint(p: dict) -> None:
    """Land pattern of p. 2, silkscreen round the body, pin-1 mark right of pad 1."""
    name = p["name"]
    g.uid_scope(name)
    bx, by = p["body"][0] / 2, p["body"][1] / 2
    w, h = p["pad"]
    boxes = [g.RRect(x, y, w / 2, h / 2, 0) for _, x, y in pads(p)]
    grown = [b.grow(g.SILK_CLEAR + 0.08) for b in boxes]
    silk = g.draw(g.clip_path(g.RRect(0, 0, bx + 0.12, by + 0.12, 0).prims(),
                              lambda pt: min(b.sdf(pt) for b in grown), min_len=0.3), "F.SilkS", 0.15)
    tip, y = p["pad_x"] + w / 2 + 0.3, pads(p)[0][2]
    silk += (f"\t(fp_poly (pts (xy {g.f(tip)} {g.f(y)}) (xy {g.f(tip + 0.8)} {g.f(y - 0.5)}) "
             f"(xy {g.f(tip + 0.8)} {g.f(y + 0.5)}))\n\t\t(stroke (width 0.15) (type solid)) (fill solid) "
             f"(layer \"F.SilkS\") (uuid {g.q(g.uid())}))\n")
    fab = simple.box_lines(-bx, -by, bx, by, "F.Fab", g.FAB_W) + g.line(bx - 1.5, by, bx, by - 1.5, "F.Fab", g.FAB_W)
    edge = p["pad_x"] + w / 2
    crt = simple.courtyard([(-bx, -by, bx, by), (-edge, -6.25 - h / 2, edge, 6.25 + h / 2)])
    text = "".join(simple.smd_pad(n, x, y, w, h) for n, x, y in pads(p))
    simple.footprint(HERE, FPLIB, name, f"Coilcraft FL series package 1, recommended land pattern, FL2015",
                     "smd", fab + silk + crt, text, (0, -by - 1.2), by + 1.2)


def solder(name: str) -> None:
    """Add the solder model to the footprint and record it for make_models.py."""
    path = HERE / "footprints" / f"{FPLIB}.pretty" / f"{name}.kicad_mod"
    models = f"${{GIGALIB_DIR}}/{HERE.relative_to(simple.REPO).as_posix()}/3dmodels/{FPLIB}.3dshapes"
    path.write_text(g.with_solder(path.read_text(encoding="utf-8"), models, 0.5), encoding="utf-8")
    (HERE / "data" / "generated").mkdir(exist_ok=True)
    g.write_solder_manifest(HERE / "data" / "generated" / "solder.json", [name])


def part(d: dict, r: dict) -> dict:
    """The symbol fields of one row of the table."""
    n, b = r["mpn"], r["schematic"] == "B"
    ratio, fb = f"1:{r['ratio']}", f"1:{r['fb']}"
    isolation = "none pri to sec (joined at pin 3)" if b else "1500 Vrms"
    pinout = "1:PRI 2:FB 3:PRI_CT+SEC 4:FB 5:PRI 6:NC 7:NC 8:NC 9:SEC 10:NC" if b else \
        "1:PRI 2:FB 3:PRI_CT 4:FB 5:PRI 6:NC 7:NC 8:SEC 9:SEC 10:NC"
    fields = {"Manufacturer": "Coilcraft", "MPN": n, "Turns ratio": ratio, "Feedback ratio": fb,
              "Power": f"{r['power']} W", "Inductance": f"{r['inductance']} uH",
              "Secondary current max": f"{r['isec']} mA", "Primary voltage max":
              f"{r['vrms_pri']} Vrms, {r['vinst_pri']} V at start-up",
              "Secondary voltage": "1600 Vrms, 2000 V at start-up", "Isolation": isolation,
              "DCR max": f"{r['dcr_pri']} Ohm pri, {r['dcr_sec']} Ohm sec", "Operating temperature": "-40 to 85 C",
              "Package": "FL package 1", "Pinout": pinout, "Ordering": f"{n}D (13 in. reel code)"}
    secondary = "secondary joined to primary" if b else "secondary isolated"
    return {"mpn": n, "datasheet_url": d["datasheet_url"], "spec": f"CCFL {ratio} {r['power']}W", "fields": fields,
            "description": f"CCFL transformer for Royer converters, {ratio}, feedback {fb}, {r['power']} W, "
                           f"{r['inductance']} uH primary, {secondary}, SMT package 1",
            "keywords": "transformer CCFL royer high voltage Coilcraft FL2015"}


def main() -> None:
    """Write the library and the footprint."""
    d = load()
    footprint(d["package"])
    solder(d["package"]["name"])
    at, flags = (-5.08, 19.05), "\t\t(pin_names (offset 0.508) hide)\n"
    out = "".join(simple.base_symbol(f"T_Coilcraft_FL2015_{s}", "T", drawing(s), at, flags) for s in "AB")
    for r in d["parts"]:
        out += simple.part_symbol(f"T_Coilcraft_FL2015_{r['schematic']}", "T", part(d, r),
                                  f"{FPLIB}:{d['package']['name']}", at)
    ic.write_library(HERE / "symbols" / f"{LIB}.kicad_sym", out)
    print(f"{len(d['parts'])} parts, 1 footprint")


if __name__ == "__main__":
    main()
