#!/usr/bin/env python3
"""Generate the footprints for JST XH right-angle headers soldered standing up, as surface mount parts (standard library only).

    python parts/connectors/jst/generate.py
"""
from __future__ import annotations

import json
import sys
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(REPO))
from common import kicad as g  # noqa: E402

LIB = "JST_XH_Upright"
MODELS = f"${{GIGALIB_DIR}}/{HERE.relative_to(REPO).as_posix()}/3dmodels/{LIB}.3dshapes"
SW = 0.12


def geometry(c: dict, n: int) -> dict:
    """What the footprint and the 3D model need of a header with n circuits. y down."""
    xs = [(i - (n - 1) / 2) * c["pitch"] for i in range(n)]
    half = c["slot"] / 2
    slots = [(xs[0] - half, xs[-1] + half)] if n == 2 else [(xs[0] - half, xs[0] + half), (xs[-1] - half, xs[-1] + half)]
    return {**{k: v for k, v in c.items() if k != "circuits"}, "n": n, "xs": xs, "half_l": xs[-1] + c["end"], "slots": slots}


def footprint(name: str, m: dict) -> str:
    """Pads under and beside the housing, silkscreen with gaps at the key slots and a mark at circuit 1."""
    g.uid_scope(name)
    hl, hd, n = m["half_l"], m["depth"] / 2, m["n"]
    y0, y1 = m["pad_y"]
    pads = [g.RRect(x, (y0 + y1) / 2, m["pad_w"] / 2, (y1 - y0) / 2, 0.25) for x in m["xs"]]
    descr = (f"JST XH right-angle header, {n} circuits, {m['pitch']} mm pitch, stood on its back and soldered flat as a surface mount part. "
             f"For headers without side walls, or JST S{n}B-XH-A" + ("-1" if n < 16 else "") + " with the side walls cut off")
    out = (f"(footprint {g.q(name)}\n\t(version {g.FP_VERSION})\n\t(generator {g.q(g.GENERATOR)})\n\t(layer \"F.Cu\")\n"
           f"\t(descr {g.q(descr)})\n\t(tags \"JST XH 2.5mm header upright vertical SMD\")\n"
           + g.fp_text("Reference", "REF**", -hd - 1.3, "F.SilkS") + g.fp_text("Value", name, y1 + 1.3, "F.Fab") + "\t(attr smd)\n")
    corners = [(-hl, -hd), (hl, -hd), (hl, hd), (-hl, hd), (-hl, -hd)]
    out += g.draw(g.chain(*corners), "F.Fab", g.FAB_W) + g.fp_text("user", "${REFERENCE}", 0, "F.Fab")
    for x in m["xs"]:
        for a, b in (((x - m["pin"] / 2, hd), (x - m["pin"] / 2, m["tail_y"])), ((x - m["pin"] / 2, m["tail_y"]), (x + m["pin"] / 2, m["tail_y"])),
                     ((x + m["pin"] / 2, m["tail_y"]), (x + m["pin"] / 2, hd))):
            out += g.line(*a, *b, "F.Fab", g.FAB_W)
    o = 0.11
    ring = [(-hl - o, -hd - o), (hl + o, -hd - o), (hl + o, hd + o), (-hl - o, hd + o), (-hl - o, -hd - o)]
    grown = [p.grow(g.SILK_CLEAR + SW / 2 + 0.005) for p in pads]

    def keep(p: tuple[float, float]) -> float:
        """Positive where silkscreen may go: clear of the pads and outside the key slots."""
        in_slot = p[1] < 0 and abs(p[1] + hd + o) < 0.01 and any(a < p[0] < b for a, b in m["slots"])
        return -1.0 if in_slot else min(k.sdf(p) for k in grown)

    out += g.draw(g.clip_path([("L", a, b) for a, b in zip(ring, ring[1:])], keep, 0.6), "F.SilkS", SW)
    out += g.pin1_triangle(m["xs"][0] - m["pad_w"] / 2 - 0.35, (hd + y1) / 2, 0.9)
    rects = [(-hl, -hd, hl, hd), (m["xs"][0] - m["pad_w"] / 2, 0.0, m["xs"][-1] + m["pad_w"] / 2, y1)]
    out += g.draw(g.grown_outline(g.union_outline([tuple(round(v, 4) for v in r) for r in rects]), g.CRT_MARGIN, g.CRT_FILLET), "F.CrtYd", g.CRT_W)
    for i, p in enumerate(pads, 1):
        out += (f'\t(pad "{i}" smd roundrect (at {g.f(p.cx)} {g.f(p.cy)}) (size {g.f(2 * p.hx)} {g.f(2 * p.hy)}) '
                f'(layers "F.Cu" "F.Mask" "F.Paste") (roundrect_rratio {g.f(p.r / (2 * p.hx))}) (uuid {g.q(g.uid())}))\n')
        for y in m["via_y"]:
            for s in (-1, 1):
                out += (f'\t(pad "{i}" thru_hole circle (at {g.f(p.cx + s * m["via_x"])} {g.f(y)}) (size {m["via_pad"]} {m["via_pad"]}) '
                        f'(drill {m["via_drill"]}) (layers "*.Cu") (uuid {g.q(g.uid())}))\n')
    return out + (f"\t(model {g.q(f'{MODELS}/{name}.step')}\n"
                  "\t\t(offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))\n)\n")


def main() -> None:
    c = tomllib.loads((HERE / "data" / "xh_upright.toml").read_text(encoding="utf-8"))
    fpdir, gen = HERE / "footprints" / f"{LIB}.pretty", HERE / "data" / "generated"
    for d in (fpdir, gen):
        d.mkdir(parents=True, exist_ok=True)
    shapes = {f"JST_XH_Upright_1x{n:02d}_P2.50mm_SMD": geometry(c, n) for n in c["circuits"]}
    for name, m in shapes.items():
        (fpdir / f"{name}.kicad_mod").write_text(footprint(name, m), encoding="utf-8")
    (gen / "models.json").write_text(json.dumps(shapes, indent=1) + "\n", encoding="utf-8")
    print(f"{len(shapes)} footprints")


if __name__ == "__main__":
    main()
