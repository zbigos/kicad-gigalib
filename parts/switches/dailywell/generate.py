#!/usr/bin/env python3
"""Generate the Dailywell 1M toggle switch symbols and footprints (standard library only).

    python parts/switches/dailywell/generate.py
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
import panel  # noqa: E402

LIB, SW = "Dailywell_Switches", 0.12
FONT = "(effects (font (size 1.27 1.27)))"
LINE = "(stroke (width 0) (type default)) (fill (type none))"
DASH = "(stroke (width 0) (type dash)) (fill (type none))"
Pad = tuple[str, float, float]


def pin(number: str, x: float, y: float, angle: int) -> str:
    """One passive pin, named as its number."""
    return (f"\t\t\t(pin passive line (at {g.f(x)} {g.f(y)} {angle}) (length 2.54)\n"
            f"\t\t\t\t(name \"{number}\" {FONT})\n\t\t\t\t(number \"{number}\" {FONT}))\n")


def pole(dy: float, first: int) -> str:
    """One changeover pole around y = dy, drawn and numbered like KiCad's SW_DPDT."""
    out = "".join(f"\t\t\t(circle (center {x} {g.f(y + dy)}) (radius 0.508) {LINE})\n"
                  for x, y in ((-2.032, 0), (2.032, 2.54), (2.032, -2.54)))
    out += f"\t\t\t(polyline (pts (xy -1.524 {g.f(dy + 0.254)}) (xy 1.651 {g.f(dy + 2.286)})) {LINE})\n"
    return (out + pin(str(first), 5.08, dy + 2.54, 180) + pin(str(first + 1), -5.08, dy, 0)
            + pin(str(first + 2), 5.08, dy - 2.54, 180))


def symbol(poles: int) -> str:
    """Base symbol of the SPDT or DPDT switch; a dashed line couples the two levers."""
    if poles == 1:
        body, top = pole(0, 1), 10.16
    else:
        body, top = pole(5.08, 1) + pole(-5.08, 4), 15.24
        body += f"\t\t\t(polyline (pts (xy 0 6.35) (xy 0 -3.81)) {DASH})\n"
    name = f"SW_Dailywell_1M_{'SPDT' if poles == 1 else 'DPDT'}"
    return base_symbol(name, "SW", body, (-5.08, top), "\t\t(pin_names (offset 0) hide)\n")


def layout(c: dict, kind: str, term: str) -> tuple[list[Pad], tuple, list[tuple]]:
    """Signal and bracket pads, body box and bushing boxes, top view, pin 1 at 0, 0."""
    b, land = c["body"], c["land"]
    poles = 1 if kind == "SPDT" else 2
    w, p, pp, row = b["width"][kind], b["pitch"], b["pole_pitch"], land["row_pitch"]
    off, half = land["bracket_offset"], land["bracket_pitch"] / 2
    spots = [(n, i) for n in range(poles) for i in range(3)]
    extra: list[tuple] = []
    if term == "M2":
        cx = (poles - 1) * pp / 2
        pads = [(str(3 * n + i + 1), n * pp, -i * p) for n, i in spots]
        body = (cx - w / 2, -p - b["length"] / 2, cx + w / 2, -p + b["length"] / 2)
        return pads, body, extra
    if term == "M6":                                   # poles stacked, rows go back
        cx = -p
        pads = [(str(3 * n + i + 1), -i * p, -n * row) for n, i in spots]
        body = (cx - b["length"] / 2, off - b["depth"], cx + b["length"] / 2, off)
    else:                                              # M7: poles side by side, pins in depth
        cx = (poles - 1) * pp / 2
        pads = [(str(3 * n + i + 1), n * pp, -i * row) for n, i in spots]
        body = (cx - w / 2, off - b["depth"], cx + w / 2, off)
    pads += [("MP", cx + s * half, off) for s in (-1, 1)]
    r = c["lever"]["bushing_dia"] / 2
    extra.append((cx - r, off, cx + r, off + c["lever"]["bushing_face"]))
    return pads, body, extra


def triangle(tip: float, y: float, way: int) -> str:
    """Filled pin 1 triangle pointing right (way = 1) or left (way = -1)."""
    h, r = 0.9, 0.117
    base = tip - way * (0.85 * h - r)
    pts = " ".join(f"(xy {g.f(x)} {g.f(yy)})"
                   for x, yy in ((tip - way * r, y), (base, y - h / 2 + r), (base, y + h / 2 - r)))
    return (f"\t(fp_poly (pts {pts})\n\t\t(stroke (width {g.f(2 * r)}) (type solid)) (fill solid) "
            f"(layer \"F.SilkS\") (uuid {g.q(g.uid())}))\n")


def pad_text(num: str, x: float, y: float, size: float, drill: float) -> str:
    """A plated hole; pin 1 is square."""
    shape = "rect" if num == "1" else "circle"
    return (f'\t(pad "{num}" thru_hole {shape} (at {g.f(x)} {g.f(y)}) (size {g.f(size)} {g.f(size)}) '
            f'(drill {g.f(drill)}) (layers "*.Cu" "*.Mask") (uuid {g.q(g.uid())}))\n')


def graphics(c: dict, term: str, pads: list[Pad], body: tuple, extra: list[tuple]) -> str:
    """Fab outline, silkscreen clear of the pads, pin 1 mark and courtyard."""
    size = c["land"]["pad"]
    x0, y0, x1, y1 = body
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    fab = box_lines(*body, "F.Fab", g.FAB_W) + "".join(box_lines(*e, "F.Fab", g.FAB_W) for e in extra)
    if term == "M2":
        r = c["lever"]["bushing_dia"] / 2
        fab += (f"\t(fp_circle (center {g.f(cx)} {g.f(cy)}) (end {g.f(cx + r)} {g.f(cy)})\n"
                f"\t\t(stroke (width {g.FAB_W}) (type solid)) (fill none) (layer \"F.Fab\") "
                f"(uuid {g.q(g.uid())}))\n")
    fab += g.fp_text("user", "${REFERENCE}", 0, "F.Fab").replace("(at 0 0", f"(at {g.f(cx)} {g.f(cy)}")
    grown = [g.RRect(x, y, size / 2, size / 2, 0.0).grow(g.SILK_CLEAR + SW / 2 + 0.005) for _, x, y in pads]
    o = 0.11
    ring = [(x0 - o, y0 - o), (x1 + o, y0 - o), (x1 + o, y1 + o), (x0 - o, y1 + o), (x0 - o, y0 - o)]
    silk = g.draw(g.clip_path([("L", a, b) for a, b in zip(ring, ring[1:])],
                              lambda q: min(k.sdf(q) for k in grown), 0.6), "F.SilkS", SW)
    if term == "M6":                                   # pin 1 is the right-most one
        silk += triangle(max(x1, size / 2) + 0.4, 0, -1)
    else:
        silk += triangle(min(x0, -size / 2) - 0.4, 0, 1)
    rects = [(x - size / 2, y - size / 2, x + size / 2, y + size / 2) for _, x, y in pads]
    return fab + silk + courtyard(merged(rects, body, extra))


def merged(pads: list[tuple], body: tuple, extra: list[tuple]) -> list[tuple]:
    """Body, bushing and pads as overlapping boxes, so the courtyard is one outline."""
    boxes = [body, *extra]
    hull = (min(r[0] for r in pads), min(r[1] for r in pads),
            max(r[2] for r in pads), max(r[3] for r in pads))
    return [*boxes, hull]


def draw_footprint(c: dict, kind: str, term: str, bushing: str) -> str:
    """Write one footprint and return its name."""
    name = f"SW_Dailywell_1M_{kind}_{term}"
    if bushing != c["terminations"][term]["bushings"][0]:
        name += f"_{bushing}"                          # same copper, another 3D model
    g.uid_scope(name)
    pads, body, extra = layout(c, kind, term)
    land = c["land"]
    art = graphics(c, term, pads, body, extra)
    copper = "".join(pad_text(n, x, y, land["pad"], land["drill"]) for n, x, y in pads)
    top = min(body[1], min(y for _, _, y in pads) - land["pad"] / 2)
    bottom = max([body[3], *(e[3] for e in extra), max(y for _, _, y in pads) + land["pad"] / 2])
    cx = (body[0] + body[2]) / 2
    text = c["terminations"][term]["text"]
    footprint(HERE, LIB, name, f"Dailywell 1M miniature toggle switch, {kind}, {text}, {bushing} bushing", "through_hole",
              art, copper, (cx, top - 1.3), bottom + 1.3)
    return name


def part(c: dict, model: str, term: str, bushing: str, plating: str) -> dict:
    """Fields of one orderable part: model, T1 lever, bushing, termination, plating, epoxy, RoHS."""
    t, p, function = c["terminations"][term], c["platings"][plating], c["functions"][model]
    kind = "SPDT" if model[2] == "S" else "DPDT"
    mpn = f"{model}T1{bushing}{term}{plating}ES"
    return {"mpn": mpn, "datasheet_url": c["datasheet"], "spec": f"{function} {p['spec']}",
            "description": f"Toggle switch, {kind}, {function}, {p['text']} contacts, {t['text']}",
            "keywords": f"toggle switch miniature {kind} Dailywell 1M {mpn}",
            "fields": {"Manufacturer": "Dailywell", "MPN": mpn, "Series": "1M", "Contacts": kind,
                       "Function": function, "Contact plating": p["text"], "Mounting": t["mounting"],
                       "Lever": "T1", "Bushing": bushing, **p["fields"], **c["common"]["fields"]}}


def main() -> None:
    """Write the symbol library, the fourteen footprints and the list of 3D models."""
    c = tomllib.loads((HERE / "data" / "1m.toml").read_text(encoding="utf-8"))
    models, parts = {}, []
    for poles, kind in ((1, "SPDT"), (2, "DPDT")):
        mounts = [(term, b) for term, t in c["terminations"].items() for b in t["bushings"]]
        for term, bushing in mounts:
            name = draw_footprint(c, kind, term, bushing)
            pads, body, _ = layout(c, kind, term)
            models[name] = {"term": term, "poles": poles, "kind": kind, "bushing": bushing,
                            "pads": pads, "box": body}
            for model in (m for m in c["functions"] if (m[2] == "S") == (poles == 1)):
                for plating in c["platings"]:
                    base = f"SW_Dailywell_1M_{kind}"
                    at = (-5.08, 10.16 if poles == 1 else 15.24)
                    fields = part(c, model, term, bushing, plating)
                    parts.append(part_symbol(base, "SW", fields, f"{LIB}:{name}", at))
    for kind in ("SPDT", "DPDT"):
        for style in ("Hole", "Cutout"):
            panel.write(c, kind, style)
    (HERE / "symbols").mkdir(exist_ok=True)
    write_library(HERE / "symbols" / f"{LIB}.kicad_sym", symbol(1) + symbol(2) + "".join(parts))
    gen = HERE / "data" / "generated"
    gen.mkdir(exist_ok=True)
    (gen / "models.json").write_text(json.dumps(models, indent=1) + "\n", encoding="utf-8")
    print(f"{len(parts)} parts, {len(models) + 4} footprints")


if __name__ == "__main__":
    main()
