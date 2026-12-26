#!/usr/bin/env python3
"""Generate the KiCad library for Laird's BMI-S two-piece board level shields.

Reads data/shields.toml and writes, next to this file:

    symbols/Laird_Shields.kicad_sym       one symbol per frame and per cover
    footprints/Laird_Shields.pretty/      one footprint per frame size

Python 3.11+, standard library only.

    python parts/shields/laird/generate.py
"""
from __future__ import annotations

import argparse
import sys
import tomllib
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(REPO))
from common import kicad as g  # noqa: E402

MODEL_ROOT = f"${{GIGALIB_DIR}}/{HERE.relative_to(REPO).as_posix()}/3dmodels"
LIB = "Laird_Shields"
FRAME_BASE, COVER_BASE = "SH_Laird_Frame", "SH_Laird_Cover"
SILK_W = 0.12
CRT_OUT = 0.35        # courtyard beyond the pads: enough to hold the silkscreen
FONT = "(effects (font (size 1.27 1.27)))"
STROKE = "(stroke (width 0.254) (type default)) (fill (type none))"

Shield = dict[str, Any]


def footprint_name(s: Shield) -> str:
    """Name of the footprint that the frame of this size solders to."""
    return f"Laird_BMI-S-{s['number']}-F"


def base_symbol(name: str, frame: bool) -> str:
    """The frame's symbol has one ground pin; the cover's has none and stays off the board."""
    P = g.symbol_property
    body = f"\t\t\t(rectangle (start -3.81 3.81) (end 3.81 -3.81) {STROKE})\n"
    if not frame:
        body += f"\t\t\t(polyline (pts (xy -3.81 3.81) (xy 3.81 -3.81)) {STROKE})\n"
    pin = (f"\t\t\t(pin passive line (at 0 -6.35 90) (length 2.54)\n"
           f'\t\t\t\t(name "Shield" {FONT})\n\t\t\t\t(number "1" {FONT}))\n') if frame else ""
    out = (
        f"\t(symbol {g.q(name)}\n\t\t(pin_numbers hide)\n\t\t(pin_names (offset 1.016) hide)\n"
        f"\t\t(exclude_from_sim yes) (in_bom yes) (on_board {'yes' if frame else 'no'})\n"
        + P("Reference", "SH", 0, 5.715, hidden=False)
        + P("Value", name, 0, -8.89, hidden=False)
        + P("Footprint", "", 0, 0) + P("Datasheet", "~", 0, 0)
        + P("Description", "Laird board level shield, generic", 0, 0)
        + P("Spec", "", 0, -10.795, hidden=False)
        + P("ki_keywords", "RF EMI shield can Laird", 0, 0)
        + (P("ki_fp_filters", "Laird_BMI*", 0, 0) if frame else "")
        + f"\t\t(symbol {g.q(name + '_0_1')}\n{body}\t\t)\n"
    )
    if pin:
        out += f"\t\t(symbol {g.q(name + '_1_1')}\n{pin}\t\t)\n"
    return out + "\t)\n"


def part_symbol(s: Shield, meta: dict[str, Any], kind: str) -> str:
    """One orderable part: kind is "F" (frame), "C" (cover) or "CNH" (cover, no holes)."""
    P = g.symbol_property
    frame = kind == "F"
    name = f"BMI-S-{s['number']}-{kind}"
    x, y, h = s["frame"] if frame else s["cover"]
    size = f"{g.num(y, 2)}x{g.num(x, 2)}x{g.num(h, 2)} mm"
    part = "frame" if frame else ("cover without holes" if kind == "CNH" else "cover")
    fields = [("Manufacturer", "Laird"), ("MPN", name), ("Type", f"Two-piece shield {part}"),
              ("Series", "BMI-S"), ("Size", size), ("Height", f"{g.num(h, 2)} mm"),
              ("Material", "Cold rolled steel 1008/1010, matte tin"),
              ("Mates with", f"BMI-S-{s['number']}-{'C' if frame else 'F'}")]
    if "assembled" in s:
        fields.append(("Assembled height", f"{g.num(s['assembled'], 2)} mm"))
    return (
        f"\t(symbol {g.q(name)}\n\t\t(extends {g.q(FRAME_BASE if frame else COVER_BASE)})\n"
        + P("Reference", "SH", 0, 5.715, hidden=False)
        + P("Value", name, 0, -8.89, hidden=False)
        + P("Footprint", f"{LIB}:{footprint_name(s)}" if frame else "", 0, 0)
        + P("Datasheet", meta["common"]["catalogue"], 0, 0)
        + P("Description", f"Laird BMI-S-{s['number']} board level shield {part}, {size}", 0, 0)
        + P("Spec", size, 0, -10.795, hidden=False)
        + "".join(P(n, v, 0, 0) for n, v in fields)
        + P("ki_keywords", f"RF EMI shield can {part} Laird BMI-S {name}", 0, 0)
        + "\t)\n"
    )


def pads(s: Shield, width: float) -> list[str]:
    """The drawing's land: an L in each corner and a bar for every run between them, all pad 1."""
    xs = s["xs"]
    ys = [round(s["ys"][-1] - v, 2) for v in reversed(s["ys"])]     # drawings count up, KiCad's Y points down
    hx, hy = xs[-1] / 2, ys[-1] / 2
    out: list[str] = []

    def bar(x0: float, y0: float, x1: float, y1: float) -> None:
        w, h = x1 - x0, y1 - y0
        out.append(f'\t(pad "1" smd roundrect (at {g.f((x0 + x1) / 2)} {g.f((y0 + y1) / 2)}) '
                   f"(size {g.f(w)} {g.f(h)})\n"
                   f'\t\t(layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio {0.1 / min(w, h):.6g}) '
                   f"(uuid {g.q(g.uid())}))\n")

    for side in (-1, 1):
        for a, b in zip(xs[2:-2:2], xs[3:-2:2]):
            bar(a - hx, side * hy - (width if side > 0 else 0), b - hx, side * hy + (width if side < 0 else 0))
        for a, b in zip(ys[2:-2:2], ys[3:-2:2]):
            bar(side * hx - (width if side > 0 else 0), a - hy, side * hx + (width if side < 0 else 0), b - hy)
    for sx in (-1, 1):
        for sy in (-1, 1):
            leg_x = xs[1] if sx < 0 else xs[-1] - xs[-2]
            leg_y = ys[1] if sy < 0 else ys[-1] - ys[-2]
            ax, ay = sx * (hx - leg_x / 2), sy * (hy - width / 2)   # anchor: the leg along X
            pts = [(sx * hx, sy * hy), (sx * (hx - leg_x), sy * hy), (sx * (hx - leg_x), sy * (hy - width)),
                   (sx * (hx - width), sy * (hy - width)), (sx * (hx - width), sy * (hy - leg_y)),
                   (sx * hx, sy * (hy - leg_y))]
            poly = " ".join(f"(xy {g.f(px - ax)} {g.f(py - ay)})" for px, py in pts)
            out.append(f'\t(pad "1" smd custom (at {g.f(ax)} {g.f(ay)}) (size {g.f(leg_x)} {g.f(width)})\n'
                       f'\t\t(layers "F.Cu" "F.Paste" "F.Mask")\n'
                       f"\t\t(options (clearance outline) (anchor rect))\n"
                       f"\t\t(primitives (gr_poly (pts {poly}) (width 0) (fill yes)))\n"
                       f"\t\t(uuid {g.q(g.uid())}))\n")
    return out


def outline(hx: float, hy: float, r: float, layer: str, width: float) -> str:
    """A rounded rectangle about the origin."""
    return g.draw(g.chain(*g.as_items(g.RRect(0, 0, hx, hy, r).prims())), layer, width)


def footprint(s: Shield, meta: dict[str, Any], model_dir: str) -> str:
    """The frame's footprint. The courtyard is a ring, so that parts can sit inside the shield."""
    name, width = footprint_name(s), meta["common"]["pad"]
    g.uid_scope(name)
    x, y, h = s["frame"]
    hx, hy = s["xs"][-1] / 2, s["ys"][-1] / 2
    inner = width + g.CRT_MARGIN
    silk = g.SILK_CLEAR + SILK_W / 2
    wall = meta["common"]["wall"]
    graphics = (
        outline(x / 2, y / 2, 0.3, "F.Fab", g.FAB_W) + outline(x / 2 - wall, y / 2 - wall, 0.1, "F.Fab", g.FAB_W)
        + outline(hx + silk, hy + silk, silk, "F.SilkS", SILK_W)
        + outline(hx + CRT_OUT, hy + CRT_OUT, CRT_OUT, "F.CrtYd", g.CRT_W)
        + outline(hx - inner, hy - inner, g.CRT_FILLET, "F.CrtYd", g.CRT_W)
    )
    descr = f"Laird BMI-S-{s['number']}-F shield frame, {g.num(y, 2)} x {g.num(x, 2)} mm, land from {s['source']}"
    model = f"{model_dir}/Laird_BMI-S-{s['number']}"
    place = "(offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0))"
    return (
        f"(footprint {g.q(name)}\n\t(version {g.FP_VERSION})\n\t(generator {g.q(g.GENERATOR)})\n"
        f'\t(layer "F.Cu")\n\t(descr {g.q(descr)})\n'
        f"\t(tags {g.q('RF EMI shield can Laird BMI-S')})\n\t(attr smd)\n"
        + g.fp_text("Reference", "REF**", -round(hy + 1.3, 2), "F.SilkS")
        + g.fp_text("Value", name, round(hy + 1.3, 2), "F.Fab")
        + graphics
        + g.fp_text("user", "${REFERENCE}", 0, "F.Fab")
        + "".join(pads(s, width))
        + f"\t(model {g.q(model + '-F.step')}\n\t\t{place})\n"
        + f"\t(model {g.q(model + '-C.step')}\n\t\t(hide yes)\n\t\t{place})\n)\n"
    )


def main() -> None:
    """Write the symbol library and the footprints."""
    ap = argparse.ArgumentParser(description="Generate the Laird shield library.")
    ap.add_argument("--out", type=Path, default=HERE, help="write symbols/ and footprints/ here instead")
    ap.add_argument("--3d-path", dest="model_root", default=MODEL_ROOT,
                    help="model folder written into the footprints")
    args = ap.parse_args()
    meta = tomllib.loads((HERE / "data" / "shields.toml").read_text(encoding="utf-8"))
    fpdir = args.out / "footprints" / f"{LIB}.pretty"
    for d in (args.out / "symbols", fpdir):
        d.mkdir(parents=True, exist_ok=True)
    symbols = []
    for s in meta["shield"]:
        kinds = ["F", "C"] + ([s["extra_cover"]] if "extra_cover" in s else [])
        symbols += [part_symbol(s, meta, k) for k in kinds]
        mdir = f"{args.model_root.rstrip('/')}/{LIB}.3dshapes"
        (fpdir / f"{footprint_name(s)}.kicad_mod").write_text(footprint(s, meta, mdir))
    (args.out / "symbols" / f"{LIB}.kicad_sym").write_text(
        f"(kicad_symbol_lib\n\t(version {g.SYM_VERSION})\n\t(generator {g.q(g.GENERATOR)})\n"
        f'\t(generator_version "1.0")\n{base_symbol(FRAME_BASE, True)}{base_symbol(COVER_BASE, False)}'
        f'{"".join(symbols)})\n')
    print(f"{len(symbols)} parts, {len(meta['shield'])} footprints")


if __name__ == "__main__":
    main()
