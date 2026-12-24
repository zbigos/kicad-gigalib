#!/usr/bin/env python3
"""Generate the symbol and footprint of Same Sky's USB-C receptacle from data/ (standard library only).

    python parts/connectors/samesky/generate.py
"""
from __future__ import annotations

import csv
import json
import sys
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(REPO))
from common import kicad as g  # noqa: E402
from common.sfp import _base, _box, _pin, _rect, _text  # noqa: E402

LIB, BASE, MAKER = "SameSky_USB", "J_USB_C_Receptacle_USB2_14P", "Same Sky"
MODELS = f"${{GIGALIB_DIR}}/{HERE.relative_to(REPO).as_posix()}/3dmodels/{LIB}.3dshapes"
SW = 0.12
TEXTS = (20.32, 17.78, 15.24)                 # reference, value, spec
# (y, contacts, name, type); equal nets are stacked, D+ and D- of the two sides are not
RIGHT = [(10.16, ("A4", "A9", "B4", "B9"), "VBUS", "passive"),
         (5.08, ("A5",), "CC1", "bidirectional"), (2.54, ("B5",), "CC2", "bidirectional"),
         (-2.54, ("A6",), "D+", "bidirectional"), (-5.08, ("B6",), "D+", "bidirectional"),
         (-7.62, ("A7",), "D-", "bidirectional"), (-10.16, ("B7",), "D-", "bidirectional")]
BOTTOM = [(-2.54, ("SH",), "SHIELD", "passive"), (2.54, ("A1", "A12", "B1", "B12"), "GND", "passive")]


def base_symbol() -> str:
    g.uid_scope(BASE)
    pins = "".join(_pin(kind, 10.16, y, 180, name, n, i > 0) for y, nums, name, kind in RIGHT for i, n in enumerate(nums))
    pins += "".join(_pin(kind, x, -17.78, 90, name, n, i > 0) for x, nums, name, kind in BOTTOM for i, n in enumerate(nums))
    return _base(BASE, TEXTS, "USB-C receptacle, USB 2.0, 14 contacts, generic", "USB C type-C receptacle",
                 "USB_C_Receptacle_*", _rect(7.62, 12.7, -15.24), pins)


def part_symbol(r: dict) -> str:
    P = g.symbol_property
    ref, value, spec = TEXTS
    fields = [("Manufacturer", MAKER), ("MPN", r["mpn"]), ("Series", "UJ20"), ("Type", "USB-C receptacle, USB 2.0"),
              ("Contacts", "14"), ("Voltage", r["voltage"]), ("Current", r["current"]), ("Mating cycles", r["cycles"]),
              ("Contact plating", r["plating"]), ("Termination", r["termination"]), ("PCB thickness", r["pcb"]),
              ("Operating temperature", r["temperature"])]
    return (f"\t(symbol {g.q(r['mpn'])}\n\t\t(extends {g.q(BASE)})\n"
            + P("Reference", "J", 0, ref, hidden=False) + P("Value", r["mpn"], 0, value, hidden=False)
            + P("Footprint", f"{LIB}:{r['footprint']}", 0, 0) + P("Datasheet", r["datasheet"], 0, 0)
            + P("Description", r["description"], 0, 0) + P("Spec", r["spec"], 0, spec, hidden=False)
            + "".join(P(k, v, 0, 0) for k, v in fields)
            + P("ki_keywords", f"USB C type-C receptacle {MAKER} CUI {r['mpn'].replace('-', '')}", 0, 0) + "\t)\n")


def holes(c: dict) -> list[tuple[str, float, float]]:
    """(contact, x, y), the plug coming in from below, the origin in the middle of the shell pins."""
    mid = sum(c["shell_y"]) / 2
    x = c["columns"] / 2
    return ([(n, -x, mid - c["a_offset"] - c["pitch"] * i) for i, n in enumerate(c["a"])]
            + [(n, x, mid - c["pitch"] * i) for i, n in enumerate(c["b"])])


def footprint(name: str, c: dict) -> str:
    g.uid_scope(name)
    mid = sum(c["shell_y"]) / 2
    front, rear = mid + c["front"], mid + c["front"] - c["length"]
    edge, cover = mid + c["pcb_edge"], mid - c["cover_from"]
    w, wc = c["width"] / 2, c["cover_width"] / 2
    (sw, sl), (pw, pl) = c["slot"], c["slot_pad"]
    pins = holes(c)
    shell = [(sx * c["shell_x"] / 2, mid - y) for y in c["shell_y"] for sx in (-1, 1)]
    outline = [(-w, front), (-w, cover), (-wc, cover), (-wc, rear), (wc, rear), (wc, cover), (w, cover), (w, front)]
    keep = ([g.RRect(x, y, c["pad"] / 2, c["pad"] / 2, c["pad"] / 2) for _, x, y in pins]
            + [g.RRect(x, y, pw / 2, pl / 2, pw / 2) for x, y in shell])
    grown = [k.grow(g.SILK_CLEAR + SW / 2 + 0.005) for k in keep]
    rects = [(-w, cover, w, front), (-wc, rear, wc, cover)] + [(k.cx - k.hx, k.cy - k.hy, k.cx + k.hx, k.cy + k.hy) for k in keep]
    rects = [tuple(round(v, 4) for v in r) for r in rects]
    side = max(r[2] for r in rects) + g.CRT_MARGIN
    out = (f"(footprint {g.q(name)}\n\t(version {g.FP_VERSION})\n\t(generator {g.q(g.GENERATOR)})\n"
           f'\t(layer "F.Cu")\n\t(descr {g.q(c["descr"])})\n\t(tags "USB C type-C receptacle upright THT")\n'
           + g.fp_text("Reference", "REF**", rear - 1.25, "F.SilkS") + g.fp_text("Value", name, front + 1.25, "F.Fab")
           + "\t(attr through_hole)\n")
    out += g.draw(g.chain(*outline), "F.Fab", g.FAB_W) + _text("${REFERENCE}", 0, mid + 2.5, "F.Fab", 90)
    lines = [("L", a, b) for a, b in zip(outline, outline[1:] + outline[:1])]
    out += g.draw(g.clip_path(lines, lambda p: min(edge - 0.5 - p[1], *(k.sdf(p) for k in grown)), 0.3), "F.SilkS", SW)
    a1 = next(y for n, _, y in pins if n == "A1")
    out += g.pin1_triangle(-side - g.CRT_W, a1, 0.8)
    out += g.draw(g.grown_outline(g.union_outline(rects), g.CRT_MARGIN, g.CRT_FILLET), "F.CrtYd", g.CRT_W)
    out += g.line(-10.5, edge, 6, edge, "Dwgs.User", g.FAB_W) + _text("PCB edge", -6.8, edge - 0.9, "Dwgs.User")
    for n, x, y in pins:
        out += (f'\t(pad "{n}" thru_hole circle (at {g.f(x)} {g.f(y)}) (size {c["pad"]} {c["pad"]}) (drill {c["drill"]}) '
                f'(layers "*.Cu" "*.Mask") (uuid {g.q(g.uid())}))\n')
    for x, y in shell:
        out += (f'\t(pad "SH" thru_hole oval (at {g.f(x)} {g.f(y)}) (size {pw} {pl}) (drill oval {sw} {sl}) '
                f'(layers "*.Cu" "*.Mask") (uuid {g.q(g.uid())}))\n')
    return out + (f"\t(model {g.q(f'{MODELS}/{name}.step')}\n"
                  "\t\t(offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))\n)\n")


def main() -> None:
    shapes = tomllib.loads((HERE / "data" / "footprints.toml").read_text(encoding="utf-8"))
    rows = list(csv.DictReader((HERE / "data" / "parts.csv").open(encoding="utf-8")))
    fpdir, symdir, gen = HERE / "footprints" / f"{LIB}.pretty", HERE / "symbols", HERE / "data" / "generated"
    for d in (fpdir, symdir, gen):
        d.mkdir(parents=True, exist_ok=True)
    record = {}
    for name, c in shapes.items():
        (fpdir / f"{name}.kicad_mod").write_text(footprint(name, c), encoding="utf-8")
        mid = sum(c["shell_y"]) / 2
        record[name] = {"model": c["model"], "front": round(mid + c["front"], 4), "length": c["length"], "width": c["width"],
                        "height": c["height"], "contacts": [(round(x, 4), round(y, 4)) for _, x, y in holes(c)],
                        "shell": [(sx * c["shell_x"] / 2, round(mid - y, 4)) for y in c["shell_y"] for sx in (-1, 1)]}
    (symdir / f"{LIB}.kicad_sym").write_text(
        f"(kicad_symbol_lib\n\t(version {g.SYM_VERSION})\n\t(generator {g.q(g.GENERATOR)})\n\t(generator_version \"1.0\")\n"
        + base_symbol() + "".join(map(part_symbol, rows)) + ")\n", encoding="utf-8")
    (gen / "models.json").write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8")
    print(f"{len(rows)} parts, {len(shapes)} footprints")


if __name__ == "__main__":
    main()
