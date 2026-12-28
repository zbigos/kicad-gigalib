#!/usr/bin/env python3
"""Generate the symbols and footprints of Molex Micro-Fit 3.0 surface mount headers (standard library only).

    python parts/connectors/molex/generate.py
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
from common.simple import base_symbol, courtyard, footprint, part_symbol, smd_pad  # noqa: E402

LIB = "Molex_MicroFit"
SW = 0.12


def geometry(c: dict, n: int) -> dict:
    """What the footprint and the 3D model need of a header with n circuits. y down, circuit 1 on the left."""
    land, body, y0 = c["land"], c["body"], c["land"]["nail_y"]
    xs = [(i - (n - 1) / 2) * land["pitch"] for i in range(n)]
    (n0, r0), (n1, r1) = sorted((int(k), v) for k, v in body["rib_x"].items())
    pw, ph = land["pin_pad"]
    nw, nh = land["nail_pad"]
    out = xs[-1] + land["nail_out"] - nw / 2
    pads = [(str(i), x, y0 + land["pin_gap"] + ph / 2, pw, ph) for i, x in enumerate(xs, 1)]
    pads += [("MP", s * out, y0, nw, nh) for s in (-1, 1)]
    return {"n": n, "xs": xs, "half_l": xs[-1] + body["end"], "height": body["height"], "nail_y": y0, "back": y0 + body["back"],
            "front": y0 + body["front"], "rib": body["rib"], "latch": body["latch"], "tail": y0 + body["tail"], "nail": body["nail"],
            "pin": body["pin"], "rib_x": round(r0 + (n - n0) * (r1 - r0) / (n1 - n0), 3), "pads": pads}


def draw_footprint(name: str, m: dict) -> None:
    """The land of the drawing, the housing's outline and a mark at circuit 1."""
    g.uid_scope(name)
    hl, rear, front, p = m["half_l"], m["back"] - m["rib"], m["front"], m["pin"] / 2
    lw, ld = m["latch"][0] / 2, m["latch"][1]
    nx, nw = hl + m["nail"][0], m["nail"][1] / 2
    fab = g.draw(g.chain((-hl, rear), (hl, rear), (hl, front), (-hl, front), (-hl, rear)), "F.Fab", g.FAB_W)
    shapes = [[(-lw, front), (-lw, front + ld), (lw, front + ld), (lw, front)]]
    shapes += [[(x - p, front), (x - p, m["tail"]), (x + p, m["tail"]), (x + p, front)] for x in m["xs"]]
    shapes += [[(s * hl, m["nail_y"] - nw), (s * nx, m["nail_y"] - nw), (s * nx, m["nail_y"] + nw), (s * hl, m["nail_y"] + nw)] for s in (-1, 1)]
    for pts in shapes:
        for a, b in zip(pts, pts[1:]):
            fab += g.line(*a, *b, "F.Fab", g.FAB_W)
    fab += g.fp_text("user", "${REFERENCE}", (rear + front) / 2, "F.Fab")
    grown = [g.RRect(x, y, w / 2, h / 2, 0.0).grow(g.SILK_CLEAR + SW / 2 + 0.005) for _, x, y, w, h in m["pads"]]
    o = 0.11
    ring = [(-hl - o, rear - o), (hl + o, rear - o), (hl + o, front + o), (-hl - o, front + o), (-hl - o, rear - o)]
    silk = g.draw(g.clip_path([("L", a, b) for a, b in zip(ring, ring[1:])], lambda q: min(k.sdf(q) for k in grown), 0.6), "F.SilkS", SW)
    _, x1, y1, w1, h1 = m["pads"][0]
    silk += g.pin1_triangle(x1 - w1 / 2 - 0.35, y1, 0.9)
    boxes = [(x - w / 2, y - h / 2, x + w / 2, y + h / 2) for _, x, y, w, h in m["pads"]]
    signal = [b for b, pad in zip(boxes, m["pads"]) if pad[0] != "MP"]
    rects = [(-hl, rear, hl, front), (signal[0][0], 0.0, signal[-1][2], signal[0][3]), (boxes[-2][0], boxes[-2][1], boxes[-1][2], boxes[-1][3])]
    bottom = signal[0][3]
    footprint(HERE, LIB, name, f"Molex Micro-Fit 3.0 header, {m['n']} circuits, 1 row, 3 mm pitch, vertical, surface mount with solder nails",
              "smd", fab + silk + courtyard([tuple(round(v, 4) for v in r) for r in rects]),
              "".join(smd_pad(*pad) for pad in m["pads"]), (0, rear - 1.3), bottom + 1.3)


def symbol_body(n: int) -> tuple[str, float]:
    """KiCad's Conn_01xNN, so that the two swap in place. Returns the drawing and the height of pin 1."""
    top = (n - 1) // 2 * 2.54
    low = top - (n - 1) * 2.54

    def rect(x0: float, y0: float, x1: float, y1: float, width: float, fill: str) -> str:
        return (f"\t\t\t(rectangle (start {g.f(x0)} {g.f(y0)}) (end {g.f(x1)} {g.f(y1)})\n"
                f"\t\t\t\t(stroke (width {width}) (type default)) (fill (type {fill})))\n")

    body, font = rect(-1.27, top + 1.27, 1.27, low - 1.27, 0.254, "background"), "(effects (font (size 1.27 1.27)))"
    for i in range(n):
        y = top - 2.54 * i
        body += rect(-1.27, y + 0.127, 0, y - 0.127, 0.1524, "none")
        body += (f"\t\t\t(pin passive line (at -5.08 {g.f(y)} 0) (length 3.81)\n"
                 f"\t\t\t\t(name \"Pin_{i + 1}\" {font})\n\t\t\t\t(number \"{i + 1}\" {font}))\n")
    return body, top


def part(c: dict, n: int, finish: dict) -> dict:
    """Fields of one orderable part."""
    r = c["ratings"]
    amps = min((int(k), v) for k, v in r["current"].items() if int(k) >= n)[1]
    mpn = f"43650-{n:02d}{finish['code']}"
    return {"mpn": mpn, "datasheet_url": c["datasheet"], "spec": f"{n}p 3mm {amps:g}A {finish['short']}",
            "description": f"Molex Micro-Fit 3.0 header, {n} circuits, vertical, surface mount, {finish['short']}",
            "keywords": f"Molex Micro-Fit 3.0 power header connector SMT {mpn.replace('-', '')} 0{mpn.replace('-', '')}",
            "fields": {"Manufacturer": "Molex", "MPN": mpn, "Series": "Micro-Fit 3.0", "Contacts": str(n), "Pitch": "3 mm",
                       "Voltage": r["voltage"], "Contact current": f"{amps:g} A", "Current note": "all contacts loaded, 18 AWG, 30 °C rise",
                       "Contact plating": finish["plating"], "Operating temperature": finish["temperature"], "Mating cycles": r["cycles"],
                       "Mates with": "43645 receptacle", "Packing": "tape and reel"}}


def main() -> None:
    c = tomllib.loads((HERE / "data" / "micro_fit.toml").read_text(encoding="utf-8"))
    models, bases, parts = {}, [], []
    for n in c["circuits"]:
        name, base = f"Molex_MicroFit_43650-{n:02d}xx_1x{n:02d}_P3.00mm_SMD", f"J_Molex_MicroFit_1x{n:02d}"
        models[name] = geometry(c, n)
        draw_footprint(name, models[name])
        body, top = symbol_body(n)
        at = (2.54, top if n > 2 else 1.27)
        bases.append(base_symbol(base, "J", body, at, "\t\t(pin_names (offset 1.016) hide)\n"))
        parts += [part_symbol(base, "J", part(c, n, f), f"{LIB}:{name}", at) for f in c["finish"]]
    write_library(HERE / "symbols" / f"{LIB}.kicad_sym", "".join(bases + parts))
    gen = HERE / "data" / "generated"
    gen.mkdir(exist_ok=True)
    (gen / "models.json").write_text(json.dumps(models, indent=1) + "\n", encoding="utf-8")
    print(f"{len(parts)} parts, {len(models)} footprints")


if __name__ == "__main__":
    main()
