#!/usr/bin/env python3
"""Generate the symbols and footprints of the 3D-printed isolation parts from data/ (standard library only).

    python parts/isolation/printed/generate.py

Both parts cross an isolation barrier, so each symbol has two units that go on different sheets: unit A on one
side, unit B on the other. The footprint holds both, with the tube between them.
"""
from __future__ import annotations

import csv
import sys
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(REPO))
from common import kicad as g  # noqa: E402
from common.sfp import _text  # noqa: E402

LIB, MAKER = "Printed_Isolation", "3D printed"
MODELS = f"${{GIGALIB_DIR}}/{HERE.relative_to(REPO).as_posix()}/3dmodels/{LIB}.3dshapes"
SW, BODY = 0.12, "\t\t\t\t(stroke (width 0.254) (type default)) (fill (type {}))\n"


def _poly(pts: list[tuple[float, float]], fill: str = "none") -> str:
    xy = " ".join(f"(xy {g.f(x)} {g.f(y)})" for x, y in pts)
    return f"\t\t\t(polyline (pts {xy})\n" + BODY.format(fill) + "\t\t\t)\n"


def _arc(a: tuple[float, float], m: tuple[float, float], b: tuple[float, float]) -> str:
    return (f"\t\t\t(arc (start {g.f(a[0])} {g.f(a[1])}) (mid {g.f(m[0])} {g.f(m[1])}) (end {g.f(b[0])} {g.f(b[1])})\n"
            + BODY.format("none") + "\t\t\t)\n")


def _pin(x: float, y: float, angle: int, number: str) -> str:
    font = "(effects (font (size 1.27 1.27)))"
    return (f"\t\t\t(pin passive line (at {g.f(x)} {g.f(y)} {angle}) (length 1.27)\n"
            f"\t\t\t\t(name \"~\" {font})\n\t\t\t\t(number {g.q(number)} {font}))\n")


def _arrows(x0: float, y0: float, dx: float) -> str:
    """Two light arrows from (x0, y0) going dx to the side and down."""
    out = ""
    for dy in (0.0, -1.27):
        tip = (x0 + dx, y0 + dy - 1.0)
        out += _poly([(x0, y0 + dy), tip]) + _poly([(tip[0] - 0.5 * dx / abs(dx), tip[1] + 0.1), tip, (tip[0] - 0.15 * dx / abs(dx), tip[1] + 0.5)])
    return out


def led() -> str:
    """Anode (1) on top, cathode (2) below, light going right."""
    return (_poly([(-1.27, 1.016), (1.27, 1.016), (0, -1.016), (-1.27, 1.016)], "outline") + _poly([(-1.27, -1.016), (1.27, -1.016)])
            + _poly([(0, 2.54), (0, -2.54)]) + _arrows(1.016, 2.286, 1.016) + _pin(0, 3.81, 270, "1") + _pin(0, -3.81, 90, "2"))


def phototransistor() -> str:
    """Collector (3) on top, emitter (4) below, light coming from the left."""
    return (_poly([(-0.508, 1.27), (-0.508, -1.27)]) + _poly([(-0.508, 0.508), (0, 1.27), (0, 2.54)])
            + _poly([(-0.508, -0.508), (0, -1.27), (0, -2.54)]) + _poly([(-0.2, -1.2), (0, -1.27), (-0.08, -0.85)], "outline")
            + _arrows(-3.302, 1.778, 1.27) + _pin(0, 3.81, 270, "3") + _pin(0, -3.81, 90, "4"))


def coil(first: str) -> str:
    """Four turns and a ferrite core to the right; pins `first` on top and the next number below."""
    turns = "".join(_arc((0, 2.54 - 1.27 * i), (-0.635, 1.905 - 1.27 * i), (0, 1.27 - 1.27 * i)) for i in range(4))
    core = _poly([(1.016, 2.54), (1.016, -2.54)]) + _poly([(1.524, 2.54), (1.524, -2.54)])
    return turns + core + _pin(0, 3.81, 270, first) + _pin(0, -3.81, 90, str(int(first) + 1))


def _prop(key: str, value: str, y: float) -> str:
    """A visible field, justified left at x = 3.81, beside the drawing and its arrows."""
    return (f"\t\t(property {g.q(key)} {g.q(value)}\n\t\t\t(at 3.81 {g.f(y)} 0)\n"
            "\t\t\t(effects (font (size 1.27 1.27)) (justify left))\n\t\t)\n")


UNITS = {"U_OptoLink_Tube": ("U", led(), phototransistor()), "T_Rod_Transformer": ("T", coil("1"), coil("3"))}


def base_symbol(base: str, desc: str) -> str:
    g.uid_scope(base)
    P, (ref, a, b) = g.symbol_property, UNITS[base]
    return (f"\t(symbol {g.q(base)}\n\t\t(pin_numbers hide)\n\t\t(pin_names (offset 0) hide)\n"
            "\t\t(exclude_from_sim no) (in_bom yes) (on_board yes)\n"
            + _prop("Reference", ref, 1.27) + _prop("Value", base, -1.27)
            + P("Footprint", "", 0, 0) + P("Datasheet", "~", 0, 0) + P("Description", desc, 0, 0)
            + _prop("Spec", "", -3.81)
            + f"\t\t(symbol {g.q(base + '_1_1')}\n{a}\t\t)\n\t\t(symbol {g.q(base + '_2_1')}\n{b}\t\t)\n\t)\n")


def part_symbol(r: dict) -> str:
    P = g.symbol_property
    fields = [("Manufacturer", MAKER), ("Function", r["function"]), ("Pinout", r["base"]), ("Contents", r["contents"])]
    if r["ratio"]:
        fields.append(("Turns ratio", r["ratio"]))
    return (f"\t(symbol {g.q(r['name'])}\n\t\t(extends {g.q(r['base'])})\n"
            + _prop("Reference", UNITS[r["base"]][0], 1.27) + _prop("Value", r["name"], -1.27)
            + P("Footprint", f"{LIB}:{r['footprint']}", 0, 0) + P("Datasheet", "~", 0, 0)
            + P("Description", r["description"], 0, 0) + _prop("Spec", r["spec"], -3.81)
            + "".join(P(k, v, 0, 0) for k, v in fields)
            + P("ki_keywords", f"isolation barrier high voltage {r['function'].lower()} tube", 0, 0) + "\t)\n")


def _rect(x0: float, y0: float, x1: float, y1: float, layer: str, w: float) -> str:
    return g.draw(g.chain((x0, y0), (x1, y0), (x1, y1), (x0, y1)), layer, w)


def footprint(name: str, c: dict) -> str:
    """Tube along x, centred on the origin; a holder at each end with two M3 screw holes in its feet."""
    g.uid_scope(name)
    face, thick, half = c["face"], c["thick"], c["foot_y"] + c["foot_w"] / 2
    reach = max(max(abs(x) for _, x, _ in c["pads"]) + c["pad"] / 2 + 0.6, face + thick)
    m = g.CRT_MARGIN
    out = (f"(footprint {g.q(name)}\n\t(version {g.FP_VERSION})\n\t(generator {g.q(g.GENERATOR)})\n"
           f'\t(layer "F.Cu")\n\t(descr {g.q(c["descr"])})\n\t(tags "isolation barrier high voltage tube THT")\n'
           + g.fp_text("Reference", "REF**", -half - 1.5, "F.SilkS") + g.fp_text("Value", name, half + 1.5, "F.Fab")
           + "\t(attr through_hole)\n")
    r = c["tube_od"] / 2
    out += _rect(-face, -r, face, r, "F.Fab", g.FAB_W) + _text("${REFERENCE}", 0, 0, "F.Fab")
    for x0, x1 in c.get("coils", []):
        for s in (-1, 1):
            out += _rect(s * x0, -c["flange_d"] / 2, s * x1, c["flange_d"] / 2, "F.Fab", g.FAB_W)
    for s in (-1, 1):                                   # holders: far from every pad, so no clipping
        a, b = sorted((s * face, s * (face + thick)))
        out += _rect(a, -half, b, half, "F.Fab", g.FAB_W) + _rect(a, -half, b, half, "F.SilkS", SW)
        for y in (-c["foot_y"], c["foot_y"]):
            out += (f'\t(pad "" np_thru_hole circle (at {g.f(s * (face + thick / 2))} {g.f(y)}) (size 3.2 3.2) '
                    f'(drill 3.2) (layers "*.Cu" "*.Mask") (uuid {g.q(g.uid())}))\n')
    n1 = c["pads"][0]
    out += (f"\t(fp_circle (center {g.f(n1[1] - c['pad'] / 2 - 0.7)} {g.f(n1[2])}) (end {g.f(n1[1] - c['pad'] / 2 - 0.45)} "
            f"{g.f(n1[2])})\n\t\t(stroke (width {g.f(SW)}) (type solid)) (fill solid) (layer \"F.SilkS\") (uuid {g.q(g.uid())}))\n")
    out += _rect(-reach - m, -half - m, reach + m, half + m, "F.CrtYd", g.CRT_W)
    for n, x, y in c["pads"]:
        shape = "rect" if n in ("1", "3") else "circle"
        out += (f'\t(pad {g.q(n)} thru_hole {shape} (at {g.f(x)} {g.f(y)}) (size {c["pad"]} {c["pad"]}) '
                f'(drill {c["drill"]}) (layers "*.Cu" "*.Mask") (uuid {g.q(g.uid())}))\n')
    return out + (f"\t(model {g.q(f'{MODELS}/{name}.step')}\n"
                  "\t\t(offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))\n)\n")


def main() -> None:
    shapes = tomllib.loads((HERE / "data" / "footprints.toml").read_text(encoding="utf-8"))
    rows = list(csv.DictReader((HERE / "data" / "parts.csv").open(encoding="utf-8")))
    fpdir, symdir = HERE / "footprints" / f"{LIB}.pretty", HERE / "symbols"
    for d in (fpdir, symdir):
        d.mkdir(parents=True, exist_ok=True)
    for name, c in shapes.items():
        (fpdir / f"{name}.kicad_mod").write_text(footprint(name, c), encoding="utf-8")
    bases = {r["base"]: r["function"] + ", two units across a barrier, generic" for r in rows}
    (symdir / f"{LIB}.kicad_sym").write_text(
        f"(kicad_symbol_lib\n\t(version {g.SYM_VERSION})\n\t(generator {g.q(g.GENERATOR)})\n\t(generator_version \"1.0\")\n"
        + "".join(base_symbol(b, d) for b, d in bases.items()) + "".join(map(part_symbol, rows)) + ")\n", encoding="utf-8")
    print(f"{len(rows)} parts, {len(shapes)} footprints")


if __name__ == "__main__":
    main()
