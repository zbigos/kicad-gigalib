#!/usr/bin/env python3
"""Generate the Nexperia MOSFET footprints from data/packages.json.

    python parts/mosfets/nexperia/generate.py

The drawings have pin 1 at the lower left and y pointing up. Footprints have pin 1 at the upper
left and y pointing down, so a point (x, y) of a drawing becomes (y, x) here.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(REPO))
from common import kicad as g  # noqa: E402

LIB = "Nexperia_MOSFETs"
MODELS = f"${{GIGALIB_DIR}}/{HERE.relative_to(REPO).as_posix()}/3dmodels/{LIB}.3dshapes"
SW = 0.12            # silk width
BESIDE = 0.08        # silk to the body, so that no line runs under the part
Pt = tuple[float, float]


def points(shape: dict) -> list[Pt]:
    """A drawing's rect or poly as points in footprint coordinates."""
    if "rect" in shape:
        x0, y0, x1, y1 = shape["rect"]
        pts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    else:
        pts = shape["poly"]
    pts = [(round(y, 4), round(x, 4)) for x, y in pts]
    return pts[::-1] if area(pts) < 0 else pts


def area(pts: list[Pt]) -> float:
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1])) / 2


def bounds(pts: list[Pt]) -> tuple[float, float, float, float]:
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return min(xs), min(ys), max(xs), max(ys)


def is_rect(pts: list[Pt]) -> bool:
    x0, y0, x1, y1 = bounds(pts)
    return len(pts) == 4 and all(x in (x0, x1) and y in (y0, y1) for x, y in pts)


def slabs(pts: list[Pt]) -> list[tuple]:
    """Rectangles covering a polygon, one per step along x."""
    if is_rect(pts):
        return [bounds(pts)]
    xs, out = sorted({x for x, _ in pts}), []
    for a, b in zip(xs, xs[1:]):
        if b - a < 0.02:
            continue
        ys = []
        for t in (0.01, 0.5, 0.99):
            x = a + (b - a) * t
            for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
                if min(x0, x1) <= x < max(x0, x1):
                    ys.append(y0 + (y1 - y0) * (x - x0) / (x1 - x0))
        out.append((a, round(min(ys), 3), b, round(max(ys), 3)))
    return out


def inside(p: Pt, pts: list[Pt]) -> bool:
    hit = False
    for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
        if (y0 > p[1]) != (y1 > p[1]) and p[0] < (x1 - x0) * (p[1] - y0) / (y1 - y0) + x0:
            hit = not hit
    return hit


def footprint_name(package: str, p: dict) -> str:
    return f"{p['name']}_Nexperia_{package}"


def pad(number: str, pts: list, mask: float) -> str:
    margin = f" (solder_mask_margin {g.f(mask)})"
    x0, y0, x1, y1 = bounds(pts)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    if is_rect(pts):
        return (f"\t(pad {g.q(number)} smd rect (at {g.f(cx)} {g.f(cy)}) (size {g.f(x1 - x0)} {g.f(y1 - y0)})\n"
                f"\t\t(layers \"F.Cu\" \"F.Mask\"){margin} (uuid {g.q(g.uid())}))\n")
    # custom shape: its anchor has to lie inside; take the most central spot that does
    spots = [(cx + i * (x1 - x0) / 20, cy + j * (y1 - y0) / 20) for i in range(-9, 10) for j in range(-9, 10)]
    spots = [s for s in spots if all(inside((s[0] + a, s[1] + b), pts) for a in (-0.11, 0.11) for b in (-0.11, 0.11))]
    ax, ay = (round(v, 3) for v in min(spots, key=lambda s: abs(s[0] - cx) + abs(s[1] - cy)))
    xy = " ".join(f"(xy {g.f(x - ax)} {g.f(y - ay)})" for x, y in pts)
    return (f"\t(pad {g.q(number)} smd custom (at {g.f(ax)} {g.f(ay)}) (size 0.2 0.2)\n"
            f"\t\t(layers \"F.Cu\" \"F.Mask\"){margin}\n"
            f"\t\t(options (clearance outline) (anchor rect))\n"
            f"\t\t(primitives (gr_poly (pts {xy}) (width 0) (fill yes))) (uuid {g.q(g.uid())}))\n")


def paste(r: list) -> str:
    x0, y0, x1, y1 = bounds(points({"rect": r}))
    w, h = x1 - x0, y1 - y0
    return (f"\t(pad \"\" smd roundrect (at {g.f((x0 + x1) / 2)} {g.f((y0 + y1) / 2)}) (size {g.f(w)} {g.f(h)})\n"
            f"\t\t(layers \"F.Paste\") (roundrect_rratio {min(0.05 / min(w, h), 0.25):.4g}) (uuid {g.q(g.uid())}))\n")


def footprint(package: str, p: dict) -> str:
    name = footprint_name(package, p)
    g.uid_scope(name)
    pads = [(q["pin"], points(q)) for q in p["pads"]]
    metal = [r for _, pts in pads for r in slabs(pts)]
    bx0, by0, bx1, by1 = bounds(points({"rect": p["body"]}))
    extra = [points({"rect": r}) for r in p["leads"]]
    leads = [r for pts in extra for r in slabs(pts)]
    ox, oy = (bx0 + bx1) / 2, (by0 + by1) / 2

    # silk: the four corners of the body, beside it, clear of pads and leads
    d = SW / 2 + BESIDE
    x0, y0, x1, y1 = bx0 - d, by0 - d, bx1 + d, by1 + d

    def far(r, q):
        return max(r[0] - q[0], q[0] - r[2], r[1] - q[1], q[1] - r[3])

    def keep(q):
        return min([far(r, q) - g.SILK_CLEAR - SW / 2 for r in metal] + [far(r, q) - BESIDE - SW / 2 for r in leads])

    ax, ay = (min(1.6, max(0.35, 0.22 * v)) for v in (x1 - x0, y1 - y0))
    arms = [("L", (x, y), (x + s * ax, y)) for x, s in ((x0, 1), (x1, -1)) for y in (y0, y1)]
    arms += [("L", (x, y), (x, y + s * ay)) for y, s in ((y0, 1), (y1, -1)) for x in (x0, x1)]
    silk = "".join(g.draw(g.clip_path([a], keep, min_len=0.15), "F.SilkS", SW) for a in arms)

    # fab: body with the pin 1 corner cut off, plus the metal beside it
    c = min(1.0, 0.25 * min(bx1 - bx0, by1 - by0))
    ring = [(bx0 + c, by0), (bx1, by0), (bx1, by1), (bx0, by1), (bx0, by0 + c)]
    fab = "".join(g.line(*a, *b, "F.Fab", g.FAB_W) for a, b in zip(ring, ring[1:] + ring[:1]))
    for pts in extra:
        fab += "".join(g.line(*a, *b, "F.Fab", g.FAB_W) for a, b in zip(pts, pts[1:] + pts[:1]))

    # courtyard: hugs body, pads and leads; the space between the legs of a side belongs to the part
    rects = [(bx0, by0, bx1, by1)] + metal + leads
    sides: dict[str, list] = {}
    for r in metal + leads:
        for side, out in (("l", r[0] < bx0 - 0.01), ("r", r[2] > bx1 + 0.01),
                          ("t", r[1] < by0 - 0.01), ("b", r[3] > by1 + 0.01)):
            if out:
                sides.setdefault(side, []).append(r)
    for side, rs in sides.items():
        a, b, c1, d1 = min(r[0] for r in rs), min(r[1] for r in rs), max(r[2] for r in rs), max(r[3] for r in rs)
        rects.append({"l": (a, b, bx0, d1), "r": (bx1, b, c1, d1), "t": (a, b, c1, by0), "b": (a, by1, c1, d1)}[side])
    crt = g.draw(g.grown_outline(g.union_outline(tidy(rects)), g.CRT_MARGIN, g.CRT_FILLET), "F.CrtYd", g.CRT_W)
    left, top, bottom = min(r[0] for r in rects), min(r[1] for r in rects), max(r[3] for r in rects)

    # pin 1: triangle just outside the courtyard, pointing at the pad
    one = slabs(next(pts for n, pts in pads if n == "1"))
    first = min(one, key=lambda r: (r[0], r[1]))
    row = min(first[1] + 0.6, (first[1] + first[3]) / 2) if len(one) > 1 else (first[1] + first[3]) / 2
    silk += g.pin1_triangle(left - g.CRT_MARGIN - g.CRT_W, row, min(1.0, max(0.4, 0.15 * min(bx1 - bx0, by1 - by0))))

    size = 0.4 if min(bx1 - bx0, by1 - by0) < 2 else 0.8
    ref = g.fp_text("user", "${REFERENCE}", oy, "F.Fab").replace(
        "(at 0 ", f"(at {g.f(ox)} ").replace("(size 0.8 0.8) (thickness 0.12)",
                                               f"(size {size:g} {size:g}) (thickness {size * 0.15:g})")
    descr = f"Nexperia {package}, {p['name']}, Nexperia's recommended reflow footprint"
    return (f"(footprint {g.q(name)}\n\t(version {g.FP_VERSION})\n\t(generator {g.q(g.GENERATOR)})\n"
            f"\t(generator_version \"1.0\")\n\t(layer \"F.Cu\")\n\t(descr {g.q(descr)})\n"
            f"\t(tags {g.q('Nexperia MOSFET ' + p['name'])})\n\t(attr smd)\n"
            + g.fp_text("Reference", "REF**", top - 1.1, "F.SilkS") + g.fp_text("Value", name, bottom + 1.1, "F.Fab")
            + ref + fab + silk + crt
            + "".join(pad(n, pts, p["mask"]) for n, pts in pads) + "".join(paste(r) for r in p["paste"])
            + f"\t(model {g.q(f'{MODELS}/{name}.step')}\n"
              f"\t\t(offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))\n)\n")


def tidy(rects: list) -> list:
    """Pull edges that are almost in line onto one line, outwards, so the courtyard has no tiny steps."""
    out = [list(r) for r in rects]
    for i, sign in ((0, -1), (1, -1), (2, 1), (3, 1)):
        values = sorted({r[i] for r in out}, key=lambda v: -sign * v)
        level: dict[float, float] = {}
        for v in values:
            level[v] = next((w for w in level.values() if abs(w - v) < 0.12), v)
        for r in out:
            r[i] = level[r[i]]
    return [tuple(r) for r in out]


def main() -> None:
    packages = json.loads((HERE / "data" / "packages.json").read_text(encoding="utf-8"))
    folder = HERE / "footprints" / f"{LIB}.pretty"
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob("*.kicad_mod"):
        old.unlink()
    for package, p in packages.items():
        (folder / f"{footprint_name(package, p)}.kicad_mod").write_text(footprint(package, p), encoding="utf-8")
    print(f"{len(packages)} footprints")


if __name__ == "__main__":
    main()
