#!/usr/bin/env python3
"""Generate the symbols and footprints of Micron's DDR3L SDRAM from data/ddr3.toml."""
import re
import sys
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from common import ic  # noqa: E402
from common import kicad as g  # noqa: E402
from common.sfp import _pin  # noqa: E402

LIB, FPLIB = "Micron_DDR3", "Micron_DDR3_Packages"
BASE = "U_SDRAM_DDR3_x8_FBGA78"
HALF = 12.7


def load() -> dict:
    """The parts, the package and the symbol's pins."""
    return tomllib.loads((HERE / "data" / "ddr3.toml").read_text(encoding="utf-8"))


def balls(p: dict) -> list[tuple[str, float, float]]:
    """(number, x, y) of every ball, seen from above, y down."""
    cols, rows, e = p["columns"], p["rows"], p["pitch"]
    mid = (cols[0] + cols[-1]) / 2
    return [(f"{r}{c}", round((c - mid) * e, 4), round((i - (len(rows) - 1) / 2) * e, 4))
            for i, r in enumerate(rows) for c in cols]


def base_symbol(s: dict) -> tuple[str, tuple]:
    """The symbol, with the texts above the body, and the places of reference, value and spec."""
    top, bottom = ic.GRID * s["top"], ic.GRID * s["bottom"]
    places = (0, top + 6.35, top + 3.81, top + 1.27)
    g.uid_scope(BASE)
    P, seen, pins = g.symbol_property, set(), ""
    for number, name, kind, side, y in s["pins"]:
        x, angle = (-HALF - ic.GRID, 0) if side == "L" else (HALF + ic.GRID, 180)
        pins += _pin(kind, x, ic.GRID * y, angle, name, number, (side, y) in seen)
        seen.add((side, y))
    head = (f"\t(symbol {g.q(BASE)}\n\t\t(pin_names (offset 1.016))\n\t\t(exclude_from_sim no) (in_bom yes) (on_board yes)\n"
            + P("Reference", "U", 0, places[1], hidden=False) + P("Value", BASE, 0, places[2], hidden=False)
            + P("Footprint", "", 0, 0) + P("Datasheet", "~", 0, 0) + P("Description", "", 0, 0)
            + P("Spec", "", 0, places[3], hidden=False) + P("ki_keywords", "DDR3 DDR3L SDRAM memory", 0, 0)
            + P("ki_fp_filters", "FBGA*78*8.0x10.5*", 0, 0))
    body = (f"\t\t(symbol {g.q(BASE + '_0_1')}\n"
            f"\t\t\t(rectangle (start {g.f(-HALF)} {g.f(top)}) (end {g.f(HALF)} {g.f(bottom)})\n"
            "\t\t\t\t(stroke (width 0.254) (type default)) (fill (type background)))\n"
            f"\t\t\t(text \"DDR3 x8\" (at 0 {g.f(s['title_y'])} 0)\n\t\t\t\t(effects (font (size 1.27 1.27))))\n\t\t)\n")
    return f"{head}{body}\t\t(symbol {g.q(BASE + '_1_1')}\n{pins}\t\t)\n\t)\n", places


def pin1_above(x: float, tip: float, h: float) -> str:
    """gigalib's pin-1 triangle, turned to point down: on a short side, as parts sit long side to long side."""
    def turn(m: re.Match) -> str:
        a, b = float(m[1]), float(m[2])
        return f"(xy {g.f(x - b)} {g.f(tip + a)})"
    return re.sub(r"\(xy (\S+) (\S+?)\)", turn, g.pin1_triangle(0, 0, h))


def footprint(p: dict) -> str:
    """Round NSMD pads, body outline on F.Fab and silk, courtyard 0.25 mm around the body."""
    name, (bx, by) = p["name"], p["body"]
    g.uid_scope(name)
    x0, x1, y0, y1 = -bx / 2, bx / 2, -by / 2, by / 2
    pts = [(x0 + 1, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0 + 1)]
    fab = "".join(g.line(*pts[i], *pts[(i + 1) % 5], "F.Fab", g.FAB_W) for i in range(5))
    off = 0.12 / 2 + 0.05                                   # silk just outside the body
    silk = g.draw(g.clip_path(g.RRect(0, 0, x1 + off, y1 + off, 0).prims(), lambda _: 1.0), "F.SilkS", 0.12)
    body = (x0, y0, x1, y1)
    crt = g.draw(g.grown_outline(g.union_outline([body]), g.CRT_MARGIN, g.CRT_FILLET), "F.CrtYd", g.CRT_W)
    all_balls = balls(p)
    silk += pin1_above(all_balls[0][1], y0 - g.CRT_MARGIN - g.CRT_W, 1.0)
    pads = "".join(f"\t(pad {g.q(n)} smd circle (at {g.f(x)} {g.f(y)}) (size {g.f(p['pad'])} {g.f(p['pad'])})\n"
                   f"\t\t(property pad_prop_bga) (layers \"F.Cu\" \"F.Mask\" \"F.Paste\")\n"
                   f"\t\t(solder_mask_margin {g.f(p['mask_margin'])}) (uuid {g.q(g.uid())}))\n" for n, x, y in all_balls)
    models = f"${{GIGALIB_DIR}}/{HERE.relative_to(ROOT).as_posix()}/3dmodels/{FPLIB}.3dshapes"
    descr = f"Micron {p['title']}, {p['pad']} mm NSMD pads for two 0.09 mm traces between balls"
    return (f"(footprint {g.q(name)}\n\t(version {g.FP_VERSION})\n\t(generator {g.q(g.GENERATOR)})\n"
            f"\t(generator_version \"1.0\")\n\t(layer \"F.Cu\")\n\t(descr {g.q(descr)})\n\t(tags {g.q(p['title'])})\n"
            "\t(attr smd)\n" + g.fp_text("Reference", "REF**", y0 - 1.05, "F.SilkS")
            + g.fp_text("Value", name, y1 + 1.05, "F.Fab") + g.fp_text("user", "${REFERENCE}", 0, "F.Fab")
            + fab + silk + crt + pads
            + f"\t(model {g.q(models + '/' + name + '.step')}\n"
              "\t\t(offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))\n)\n")


def main() -> None:
    """Write the footprints and the symbol library."""
    d = load()
    folder = HERE / "footprints" / f"{FPLIB}.pretty"
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob("*.kicad_mod"):
        old.unlink()
    for p in d["packages"].values():
        (folder / f"{p['name']}.kicad_mod").write_text(footprint(p), encoding="utf-8")
    out, places = base_symbol(d["symbol"])
    for r in d["parts"]:
        p = d["packages"][r["package"]]
        pinout = " ".join(f"{n}:{name}" for n, name, *_ in sorted(d["symbol"]["pins"]))
        fields = [("Manufacturer", d["manufacturer"]), ("MPN", r["mpn"]), ("Function", r["function"]), ("Pinout", pinout),
                  ("Capacity", r["capacity"]), ("Organization", r["organization"]), ("Speed", r["speed"]),
                  ("Vin min", r["vin_min"]), ("Vin max", r["vin_max"]), ("Package", p["title"]),
                  ("Operating temperature", r["temperature"]), ("Series", r["series"])]
        out += ic.part_symbol(BASE, places, r["mpn"], f"{FPLIB}:{p['name']}", r.get("datasheet_url", "~"), r["description"],
                              r["spec"], fields, f"DDR3 DDR3L SDRAM memory x8 Micron {r['series']}")
    ic.write_library(HERE / "symbols" / f"{LIB}.kicad_sym", out)
    print(f"{len(d['parts'])} parts, {len(d['packages'])} footprints")


if __name__ == "__main__":
    main()
