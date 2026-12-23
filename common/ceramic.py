"""Crystal and oscillator packages with 4, 6 or 8 pads: footprint and symbol helpers.

Pin 1 is bottom left seen from the top, then counter-clockwise, the way the
makers draw these parts. The 8-pad ones have pins 7 and 8 in the middle of the
short sides.
"""
from __future__ import annotations

import math

from common import kicad as g

SW = 0.12               # silk width
SILK_OFF = 0.05         # silk line outside the body edge
MIN_SILK = 0.2          # shorter pieces of outline are left out


def places(p: dict, kind: str) -> list[tuple[str, float, float, float, float]]:
    """(number, x, y, length, width) of the pads (kind "pad") or terminals ("term"), y down.
    Dimensions are the gaps between the rows and columns, or `pitch_x` where there are three columns."""
    l, w = p[kind + "_l"], p[kind + "_w"]
    y = (p[kind + "_gap_y"] + w) / 2
    if p.get("pads", 4) == 4:
        x = (p[kind + "_gap_x"] + l) / 2
        cols = [-x, x]
    else:
        cols = [-p[kind + "_pitch_x"], 0.0, p[kind + "_pitch_x"]]
    out = [(x, y) for x in cols] + [(x, -y) for x in reversed(cols)]
    pads = [(str(i), x, y_, l, w) for i, (x, y_) in enumerate(out, 1)]
    if p.get("pads") == 8:
        pads += [(n, s * p[kind + "_side_x"], 0.0, p[kind + "_side_l"], p[kind + "_side_w"]) for n, s in (("7", -1), ("8", 1))]
    return pads


def pads_of(p: dict) -> list[tuple[str, g.RRect]]:
    return [(n, g.RRect(x, y, l / 2, w / 2, round(0.126 * min(l, w), 3))) for n, x, y, l, w in places(p, "pad")]


def pin1_triangle(tip: float, y: float, h: float) -> str:
    """Filled triangle pointing right, corners rounded by its outline (same mark as on the LDOs)."""
    r = 0.13 * h
    x1, x0, hy = tip - r, tip - 0.85 * h + r, h / 2 - r
    pts = " ".join(f"(xy {g.f(a)} {g.f(b)})" for a, b in ((x1, y), (x0, y - hy), (x0, y + hy)))
    return (f"\t(fp_poly (pts {pts})\n\t\t(stroke (width {g.f(2 * r)}) (type solid)) (fill solid) "
            f"(layer \"F.SilkS\") (uuid {g.q(g.uid())}))\n")


def footprint(name: str, p: dict, model_dir: str, descr: str, tags: str) -> str:
    """Silk: the body outline between the pads. Courtyard: one box round body and
    pads, nothing fits between the pads. Pin 1: triangle outside the courtyard."""
    g.uid_scope(name)
    hx, hy = p["body_l"] / 2, p["body_w"] / 2
    pads = pads_of(p)
    keep = [b.grow(g.SILK_CLEAR + SW / 2) for _, b in pads]
    off = SW / 2 + SILK_OFF
    segs = g.clip_path(g.RRect(0, 0, hx + off, hy + off, 0).prims(), lambda pt: min(k.sdf(pt) for k in keep))
    silk = g.draw([s for s in segs if math.dist(s[1], s[2]) >= MIN_SILK], "F.SilkS", SW)

    c = 0.25 * min(hx, hy)                                  # Fab: chamfer at pin 1
    pts = [(-hx, -hy), (hx, -hy), (hx, hy), (-hx + c, hy), (-hx, hy - c)]
    fab = "".join(g.line(*a, *b, "F.Fab", g.FAB_W) for a, b in zip(pts, pts[1:] + pts[:1]))

    ex = max([hx] + [abs(b.cx) + b.hx for _, b in pads])
    ey = max([hy] + [abs(b.cy) + b.hy for _, b in pads])
    crt = g.RRect(0, 0, ex, ey, pads[0][1].r).grow(g.CRT_MARGIN)
    silk += pin1_triangle(-crt.hx - g.CRT_W, pads[0][1].cy, 0.4)

    fs = 0.4 if p["body_l"] < 3 else 0.5 if p["body_l"] < 4 else 0.8
    return (f"(footprint {g.q(name)}\n\t(version {g.FP_VERSION})\n\t(generator {g.q(g.GENERATOR)})\n"
            f"\t(generator_version \"1.0\")\n\t(layer \"F.Cu\")\n\t(descr {g.q(descr)})\n\t(tags {g.q(tags)})\n\t(attr smd)\n"
            + g.fp_text("Reference", "REF**", -crt.hy - 0.8, "F.SilkS")
            + g.fp_text("Value", name, crt.hy + 0.8, "F.Fab")
            + g.fp_text("user", "${REFERENCE}", 0, "F.Fab").replace("(size 0.8 0.8) (thickness 0.12)",
                                                                   f"(size {fs:g} {fs:g}) (thickness {fs * 0.15:g})")
            + fab + silk + g.draw(g.chain(*g.as_items(crt.prims())), "F.CrtYd", g.CRT_W)
            + "".join(f"\t(pad \"{n}\" smd roundrect (at {g.f(b.cx)} {g.f(b.cy)}) (size {g.f(2 * b.hx)} {g.f(2 * b.hy)})\n"
                      f"\t\t(layers \"F.Cu\" \"F.Paste\" \"F.Mask\") (roundrect_rratio {b.r / (2 * min(b.hx, b.hy)):.6g}) (uuid {g.q(g.uid())}))\n"
                      for n, b in pads)
            + f"\t(model {g.q(model_dir.rstrip('/') + '/' + name + '.step')}\n"
              f"\t\t(offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))\n)\n")


def text_property(key: str, value: str, x: float, y: float) -> str:
    """Visible symbol text, left-aligned."""
    return (f"\t\t(property {g.q(key)} {g.q(value)}\n\t\t\t(at {g.f(x)} {g.f(y)} 0)\n"
            f"\t\t\t(effects (font (size 1.27 1.27)) (justify left))\n\t\t)\n")


def pin(num: str, name: str, typ: str, x: float, y: float, rot: int, length: float, shape: str = "line",
        hidden: bool = False, num_size: float = 1.27) -> str:
    return (f"\t\t\t(pin {typ} {shape} (at {g.f(x)} {g.f(y)} {rot}) (length {g.f(length)}){' hide' if hidden else ''}\n"
            f"\t\t\t\t(name {g.q(name)} (effects (font (size 1.27 1.27))))\n"
            f"\t\t\t\t(number {g.q(num)} (effects (font (size {num_size:g} {num_size:g})))))\n")


def part_symbol(mpn: str, base: str, ref: str, pos: tuple, footprint_ref: str, datasheet: str, descr: str,
                spec: str, fields: list, keywords: str) -> str:
    """Orderable part extending `base`; pos: (x, y) of Reference, Value and Spec."""
    P = g.symbol_property
    return (f"\t(symbol {g.q(mpn)}\n\t\t(extends {g.q(base)})\n"
            + text_property("Reference", ref, *pos[0]) + text_property("Value", mpn, *pos[1])
            + P("Footprint", footprint_ref, 0, 0) + P("Datasheet", datasheet, 0, 0) + P("Description", descr, 0, 0)
            + text_property("Spec", spec, *pos[2])
            + "".join(P(k, v, 0, 0) for k, v in fields if v)
            + P("ki_keywords", keywords, 0, 0) + "\t)\n")


def library(symbols: str) -> str:
    return (f"(kicad_symbol_lib\n\t(version {g.SYM_VERSION})\n\t(generator {g.q(g.GENERATOR)})\n"
            f"\t(generator_version \"1.0\")\n{symbols})\n")


def in_range(table: list, freq: float):
    """Value of the [low, high, value] row that covers freq, or None."""
    return next((v for lo, hi, v in table if lo <= freq <= hi), None)
