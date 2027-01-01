#!/usr/bin/env python3
"""Generate the symbol and footprint of Labfacility's miniature type K socket from data/ (standard library only).

    python parts/connectors/labfacility/generate.py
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
from common.sfp import _base, _pin, _rect, _text  # noqa: E402

LIB, BASE, MAKER = "Labfacility_Thermocouple", "J_Thermocouple_Socket", "Labfacility"
MODELS = f"${{GIGALIB_DIR}}/{HERE.relative_to(REPO).as_posix()}/3dmodels/{LIB}.3dshapes"
SW = 0.12
TEXTS = (5.08, 2.54, -6.35)                   # reference, value, spec
PINS = [(0.0, "1", "+"), (-2.54, "2", "-")]   # (y, number, name)


def base_symbol() -> str:
    """Two pins on the left at the places of Conn_01x02."""
    g.uid_scope(BASE)
    pins = "".join(_pin("passive", -5.08, y, 0, name, n) for y, n, name in PINS)
    return _base(BASE, TEXTS, "Thermocouple socket, 2 contacts, generic", "thermocouple socket connector",
                 "TC_Socket_*", _rect(2.54, 1.27, -3.81), pins)


def part_symbol(r: dict) -> str:
    """One part, extending the base."""
    P = g.symbol_property
    ref, value, spec = TEXTS
    fields = [("Manufacturer", MAKER), ("MPN", r["mpn"]), ("Type", "Miniature thermocouple socket"),
              ("Thermocouple type", r["type"]), ("Contacts", "2"), ("Termination", "through hole")]
    return (f"\t(symbol {g.q(r['mpn'])}\n\t\t(extends {g.q(BASE)})\n"
            + P("Reference", "J", 0, ref, hidden=False) + P("Value", r["mpn"], 0, value, hidden=False)
            + P("Footprint", f"{LIB}:{r['footprint']}", 0, 0) + P("Datasheet", "~", 0, 0)
            + P("Description", r["description"], 0, 0) + P("Spec", r["spec"], 0, spec, hidden=False)
            + "".join(P(k, v, 0, 0) for k, v in fields)
            + P("ki_keywords", f"thermocouple type {r['type']} miniature socket {MAKER} {r['mpn']}", 0, 0) + "\t)\n")


def footprint(name: str, c: dict) -> str:
    """Pins on y = 0, pin 1 (+) on the right, plug face towards +y (the board edge)."""
    g.uid_scope(name)
    w, back, face = c["width"] / 2, c["pin_from_face"] - c["length"], c["pin_from_face"]
    pins = [("1", c["pitch"] / 2), ("2", -c["pitch"] / 2)]
    box = [(-w, back), (w, back), (w, face), (-w, face)]
    m = g.CRT_MARGIN
    out = (f"(footprint {g.q(name)}\n\t(version {g.FP_VERSION})\n\t(generator {g.q(g.GENERATOR)})\n"
           f'\t(layer "F.Cu")\n\t(descr {g.q(c["descr"])})\n\t(tags "thermocouple type K miniature socket THT")\n'
           + g.fp_text("Reference", "REF**", back - 1.5, "F.SilkS") + g.fp_text("Value", name, face + 1.5, "F.Fab")
           + "\t(attr through_hole)\n")
    out += g.draw(g.chain(*box), "F.Fab", g.FAB_W) + _text("${REFERENCE}", 0, face / 2 + 2, "F.Fab")
    out += g.line(-w + 1, face - 1, w - 1, face - 1, "F.Fab", g.FAB_W) + _text("plug", 0, face - 2.2, "F.Fab")
    out += g.draw(g.chain(*box), "F.SilkS", SW)        # the body is far from the pads: no clipping needed
    out += _text("+", pins[0][1], -2.6, "F.SilkS") + _text("-", pins[1][1], -2.6, "F.SilkS")
    out += g.draw(g.chain((-w - m, back - m), (w + m, back - m), (w + m, face + m), (-w - m, face + m)),
                  "F.CrtYd", g.CRT_W)
    for n, x in pins:
        shape = "rect" if n == "1" else "circle"
        out += (f'\t(pad "{n}" thru_hole {shape} (at {g.f(x)} 0) (size {c["pad"]} {c["pad"]}) (drill {c["drill"]}) '
                f'(layers "*.Cu" "*.Mask") (uuid {g.q(g.uid())}))\n')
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
    (symdir / f"{LIB}.kicad_sym").write_text(
        f"(kicad_symbol_lib\n\t(version {g.SYM_VERSION})\n\t(generator {g.q(g.GENERATOR)})\n\t(generator_version \"1.0\")\n"
        + base_symbol() + "".join(map(part_symbol, rows)) + ")\n", encoding="utf-8")
    print(f"{len(rows)} parts, {len(shapes)} footprints")


if __name__ == "__main__":
    main()
