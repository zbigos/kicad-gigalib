#!/usr/bin/env python3
"""Generate the symbols and footprints of Bourns PEC11R encoders with push switch (standard library only).

    python parts/encoders/bourns/generate.py
"""
from __future__ import annotations

import json
import sys
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from common import kicad as g  # noqa: E402
from common.ic import write_library  # noqa: E402
from common.simple import base_symbol, box_lines, courtyard, footprint, part_symbol  # noqa: E402

LIB, BASE = "Bourns_Encoders", "ENC_Bourns_PEC11R"
SW, AT = 0.12, (-5.08, 12.7)
FONT = "(effects (font (size 1.27 1.27)))"
THIN, THICK = ("(stroke (width %s) (type default)) (fill (type none))" % w for w in ("0", "0.254"))


def symbol_body() -> str:
    """Pins where KiCad's Device:RotaryEncoder_Switch has them, so that the two swap in place."""
    def lines(points: list[tuple], style: str) -> str:
        return f"\t\t\t(polyline (pts {' '.join(f'(xy {x} {y})' for x, y in points)}) {style})\n"
    out = "\t\t\t(rectangle (start -5.08 5.08) (end 5.08 -5.08)\n\t\t\t\t(stroke (width 0.254) (type default)) (fill (type background)))\n"
    out += f"\t\t\t(circle (center -0.381 0) (radius 1.905) {THICK})\n" + lines([(-0.381, 0), (-0.381, 1.905)], THICK)
    out += f"\t\t\t(arc (start -1.905 2.413) (mid -0.381 2.921) (end 1.143 2.413) {THICK})\n"
    out += lines([(-1.27, 3.175), (-1.905, 2.413), (-1.016, 2.159)], THICK) + lines([(0.508, 3.175), (1.143, 2.413), (0.254, 2.159)], THICK)
    out += lines([(-5.08, 2.54), (-3.81, 2.54), (-3.81, 1.778)], THIN) + lines([(-5.08, 0), (-3.81, 0), (-3.302, 1.778)], THIN)
    out += lines([(-3.81, 0), (-3.302, -1.778)], THIN) + lines([(-5.08, -2.54), (-3.81, -2.54), (-3.81, -1.778)], THIN)
    out += lines([(5.08, 2.54), (4.318, 2.54), (4.318, 1.016)], THIN) + lines([(5.08, -2.54), (4.318, -2.54), (4.318, -1.016)], THIN)
    out += lines([(3.556, 1.016), (3.556, -1.016)], THICK) + lines([(3.556, 0), (2.794, 0)], THIN)
    for name, x, y, angle in (("A", -7.62, 2.54, 0), ("C", -7.62, 0, 0), ("B", -7.62, -2.54, 0), ("S1", 7.62, 2.54, 180), ("S2", 7.62, -2.54, 180)):
        out += (f"\t\t\t(pin passive line (at {x} {y} {angle}) (length 2.54)\n\t\t\t\t(name \"{name}\" {FONT})\n"
                f"\t\t\t\t(number \"{name}\" {FONT}))\n")
    return out


def hole(num: str, x: float, y: float, size: tuple[float, float], drill: tuple[float, float], shape: str) -> str:
    """A plated hole or slot."""
    d = g.f(drill[0]) if drill[0] == drill[1] else f"oval {g.f(drill[0])} {g.f(drill[1])}"
    return (f'\t(pad "{num}" thru_hole {shape} (at {g.f(x)} {g.f(y)}) (size {g.f(size[0])} {g.f(size[1])}) (drill {d}) '
            f'(layers "*.Cu" "*.Mask") (uuid {g.q(g.uid())}))\n')


def draw_footprint(name: str, c: dict, length: int) -> None:
    """Pin A is at 0, 0, as in KiCad's encoder footprints; the shaft is at cx, cy."""
    g.uid_scope(name)
    land, (bw, bh) = c["land"], c["body"]["size"]
    cx, cy = -land["signal_x"], land["pitch"]
    sx, sy, round_pad, drill = cx + land["switch_x"], land["slot_out"] / 2 - land["slot"][1] / 2, (land["pad"],) * 2, (land["drill"],) * 2
    pads = [("A", 0, 0, round_pad, drill, "rect"), ("C", 0, cy, round_pad, drill, "circle"), ("B", 0, 2 * cy, round_pad, drill, "circle"),
            ("S1", sx, 2 * cy, round_pad, drill, "circle"), ("S2", sx, 0, round_pad, drill, "circle")]
    pads += [("MP", cx, cy + s * sy, land["slot_pad"], land["slot_drill"], "roundrect") for s in (-1, 1)]
    x0, y0, x1, y1 = cx - bw / 2, cy - bh / 2, cx + bw / 2, cy + bh / 2
    fab = box_lines(x0, y0, x1, y1, "F.Fab", g.FAB_W)
    for r in (c["body"]["bushing"] / 2, c["body"]["shaft"] / 2):
        fab += (f"\t(fp_circle (center {g.f(cx)} {g.f(cy)}) (end {g.f(cx + r)} {g.f(cy)})\n\t\t(stroke (width {g.FAB_W}) (type solid)) "
                f"(fill none) (layer \"F.Fab\") (uuid {g.q(g.uid())}))\n")
    fab += g.fp_text("user", "${REFERENCE}", 0, "F.Fab").replace("(at 0 0", f"(at {g.f(cx)} {g.f(cy)}")
    grown = [g.RRect(x, y, w / 2, h / 2, 0.0).grow(g.SILK_CLEAR + SW / 2 + 0.005) for _, x, y, (w, h), _, _ in pads]
    o = 0.11
    ring = [(x0 - o, y0 - o), (x1 + o, y0 - o), (x1 + o, y1 + o), (x0 - o, y1 + o), (x0 - o, y0 - o)]
    silk = g.draw(g.clip_path([("L", a, b) for a, b in zip(ring, ring[1:])], lambda q: min(k.sdf(q) for k in grown), 0.6), "F.SilkS", SW)
    silk += g.pin1_triangle(-land["pad"] / 2 - 0.35, 0, 0.9)
    boxes = [(x - w / 2, y - h / 2, x + w / 2, y + h / 2) for _, x, y, (w, h), _, _ in pads]
    rects = [(boxes[0][0], boxes[0][1], boxes[4][2], boxes[2][3]), (x0, y0, x1, y1), (boxes[5][0], boxes[5][1], boxes[6][2], boxes[6][3])]
    copper = "".join(hole(*p) if p[5] != "roundrect" else hole(*p).replace("(uuid", "(roundrect_rratio 0.15) (uuid") for p in pads)
    footprint(HERE, LIB, name, f"Bourns PEC11R-4x{length}F-Sxxxx encoder with push switch, vertical, {length} mm shaft", "through_hole",
              fab + silk + courtyard(rects), copper, (cx, boxes[5][1] - 1.3), boxes[6][3] + 1.3)


def part(c: dict, digit: str, length: str, pulses: int) -> dict:
    """Fields of one orderable part."""
    detents, (thread, flat) = c["detents"][digit][0], c["shafts"][length]
    mpn = f"PEC11R-4{digit}{length}F-S{pulses:04d}"
    words = f"{detents} detents" if detents else "no detents"
    return {"mpn": mpn, "datasheet_url": c["datasheet"], "spec": f"{pulses}ppr {detents or 'no '}det {length}mm",
            "description": f"Rotary encoder with push switch, {pulses} pulses per turn, {words}, {length} mm shaft with a flat, vertical",
            "keywords": f"rotary encoder incremental quadrature push switch Bourns PEC11R {mpn}",
            "fields": {"Manufacturer": "Bourns", "MPN": mpn, "Series": "PEC11R", "Pulses per turn": str(pulses), "Detents": str(detents),
                       "Shaft length": f"{length} mm", "Shaft": "6 mm, flat to 4.5 mm", "Flat length": f"{flat} mm",
                       "Bushing": f"M7 x 0.75, {thread} mm long", **c["ratings"]["fields"]}}


def main() -> None:
    c = tomllib.loads((HERE / "data" / "pec11r.toml").read_text(encoding="utf-8"))
    models, parts = {}, []
    for length, (thread, flat) in c["shafts"].items():
        name = f"Encoder_Bourns_PEC11R-4x{length}F-Sxxxx"
        draw_footprint(name, c, int(length))
        models[name] = {"length": int(length), "thread": thread, "flat_length": flat, "land": c["land"], "body": c["body"]}
        parts += [part_symbol(BASE, "SW", part(c, d, length, p), f"{LIB}:{name}", AT) for d, (_, ps) in c["detents"].items() for p in ps]
    base = base_symbol(BASE, "SW", symbol_body(), AT, "\t\t(pin_numbers hide)\n\t\t(pin_names (offset 0.254) hide)\n")
    write_library(HERE / "symbols" / f"{LIB}.kicad_sym", base + "".join(parts))
    gen = HERE / "data" / "generated"
    gen.mkdir(exist_ok=True)
    (gen / "models.json").write_text(json.dumps(models, indent=1) + "\n", encoding="utf-8")
    print(f"{len(parts)} parts, {len(models)} footprints")


if __name__ == "__main__":
    main()
