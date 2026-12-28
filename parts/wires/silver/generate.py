#!/usr/bin/env python3
"""Generate the footprints for straight silver wires between two stacked boards (standard library only).

    python parts/wires/silver/generate.py
"""
from __future__ import annotations

import json
import math
import sys
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(REPO))
from common import kicad as g  # noqa: E402

LIB = "Silver_Wire"
MODELS = f"${{GIGALIB_DIR}}/{HERE.relative_to(REPO).as_posix()}/3dmodels/{LIB}.3dshapes"
SW = 0.12


def ring(r: float, layer: str, width: float) -> str:
    """A full circle as four arcs."""
    out = ""
    for k in range(4):
        s, m, e = (f"{g.f(r * math.cos(math.radians(a)))} {g.f(r * math.sin(math.radians(a)))}" for a in (90 * k, 90 * k + 45, 90 * k + 90))
        out += (f"\t(fp_arc (start {s}) (mid {m}) (end {e})\n\t\t(stroke (width {g.f(width)}) (type solid)) "
                f"(layer {g.q(layer)}) (uuid {g.q(g.uid())}))\n")
    return out


def footprint(name: str, wire: dict, gap: float | None) -> str:
    """One plated hole. With a gap it carries the 3D model of the wire, without one it is the pad at the wire's far end."""
    g.uid_scope(name)
    silk = wire["pad"] / 2 + g.SILK_CLEAR + SW / 2
    crt = silk + SW / 2 + 0.01
    size = f"{g.num(wire['d'], 1)} mm"
    descr = (f"Straight silver wire, {size} thick, between two boards {g.num(gap)} mm apart" if gap
             else f"Far end of a straight silver wire, {size} thick: the pad on the second board, without a 3D model")
    out = (f"(footprint {g.q(name)}\n\t(version {g.FP_VERSION})\n\t(generator {g.q(g.GENERATOR)})\n\t(layer \"F.Cu\")\n"
           f"\t(descr {g.q(descr)})\n\t(tags \"silver wire board to board stack\")\n"
           + g.fp_text("Reference", "REF**", -crt - 1, "F.SilkS") + g.fp_text("Value", name, crt + 1, "F.Fab") + "\t(attr through_hole)\n"
           + ring(wire["d"] / 2, "F.Fab", g.FAB_W) + ring(silk, "F.SilkS", SW) + ring(crt, "F.CrtYd", g.CRT_W))
    pad = g.f(wire["pad"])
    out += f'\t(pad "1" thru_hole circle (at 0 0) (size {pad} {pad}) (drill {g.f(wire["hole"])}) (layers "*.Cu" "*.Mask") (uuid {g.q(g.uid())}))\n'
    if gap:
        out += f"\t(model {g.q(f'{MODELS}/{name}.step')}\n\t\t(offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))\n"
    return out + ")\n"


def main() -> None:
    c = tomllib.loads((HERE / "data" / "wires.toml").read_text(encoding="utf-8"))
    fpdir, gen = HERE / "footprints" / f"{LIB}.pretty", HERE / "data" / "generated"
    for d in (fpdir, gen):
        d.mkdir(parents=True, exist_ok=True)
    models, past = {}, c["board"] + c["stub"]
    for wire in c["wire"]:
        stem = f"Wire_Silver_D{g.num(wire['d'], 1)}mm"
        (fpdir / f"{stem}_FarEnd.kicad_mod").write_text(footprint(f"{stem}_FarEnd", wire, None), encoding="utf-8")
        for gap in c["gaps"]:
            name = f"{stem}_L{gap:02d}mm"
            (fpdir / f"{name}.kicad_mod").write_text(footprint(name, wire, gap), encoding="utf-8")
            models[name] = {"d": wire["d"], "z0": round(-past, 3), "z1": round(gap + past, 3)}
    (gen / "models.json").write_text(json.dumps(models, indent=1) + "\n", encoding="utf-8")
    print(f"{len(models) + len(c['wire'])} footprints, {len(models)} with a wire")


if __name__ == "__main__":
    main()
