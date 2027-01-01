#!/usr/bin/env python3
"""Geometry checks on generated footprints (needs shapely, numpy and cadquery-ocp).

    python tools/check_footprints.py                 # every parts/*/*/footprints/*.pretty
    python tools/check_footprints.py parts/mlcc/murata/footprints/Murata_MLCC.pretty

Per footprint:
  * courtyard is one closed outline, which may have holes, and holds every copper pad and the Fab body
  * silkscreen keeps >= 0.195 mm from copper (generators aim for 0.2)
  * the 3D model goes into the board only through drilled holes (or cutouts), and every
    plated hole has a lead in it (check_models.py)
  * the model's metal terminals sit on the SMD pads, and no quarter turn fits clearly
    better (check_terminals.py)
Exit code 1 if anything fails.
"""
from __future__ import annotations

import math
import multiprocessing
import re
import sys
from pathlib import Path

from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

from check_models import check_model, missing_models
from check_terminals import check_terminals

ROOT = Path(__file__).resolve().parent.parent
SILK_MIN = 0.195


def _pt(s: str) -> tuple[float, float]:
    a, b = s.split()[:2]
    return float(a), float(b)


def arc(s, m, e, n=24):
    (x1, y1), (x2, y2), (x3, y3) = s, m, e
    d = 2 * (x1 * (y2 - y3) + x2 * (y3 - y1) + x3 * (y1 - y2))
    if abs(d) < 1e-12:
        return [s, e]
    ux = ((x1 * x1 + y1 * y1) * (y2 - y3) + (x2 * x2 + y2 * y2) * (y3 - y1) + (x3 * x3 + y3 * y3) * (y1 - y2)) / d
    uy = ((x1 * x1 + y1 * y1) * (x3 - x2) + (x2 * x2 + y2 * y2) * (x1 - x3) + (x3 * x3 + y3 * y3) * (x2 - x1)) / d
    a1, a2, a3 = (math.atan2(y - uy, x - ux) for x, y in (s, m, e))
    r = math.hypot(x1 - ux, y1 - uy)
    tau = 2 * math.pi
    span = (a3 - a1) % tau if (a2 - a1) % tau < (a3 - a1) % tau else -((a1 - a3) % tau)
    return [(ux + r * math.cos(a1 + span * i / (n - 1)), uy + r * math.sin(a1 + span * i / (n - 1))) for i in range(n)]


def graphics(text: str):
    """(kind, layer, width, points) for fp_line / arc / rect / poly / circle."""
    out = []
    for m in re.finditer(r'\(fp_(line|arc|rect|poly|circle)(.*?)\(layer "([^"]+)"', text, re.S):
        kind, body, layer = m.groups()
        w = float(re.search(r"\(width ([\d.]+)", body)[1])
        g = lambda n: _pt(re.search(rf"\({n} ([^)]+)\)", body)[1])  # noqa: E731
        if kind == "poly":
            pts = []
            for mm in re.finditer(r"\(xy ([-\d.]+ [-\d.]+)\)|\(arc \(start ([^)]+)\) \(mid ([^)]+)\) \(end ([^)]+)\)\)", body):
                pts += [_pt(mm[1])] if mm[1] else arc(_pt(mm[2]), _pt(mm[3]), _pt(mm[4]))
        elif kind == "circle":
            (cx, cy), (ex, ey) = g("center"), g("end")
            r = math.hypot(ex - cx, ey - cy)
            pts = [(cx + r * math.cos(a * math.pi / 12), cy + r * math.sin(a * math.pi / 12)) for a in range(25)]
            kind = "poly"
        elif kind == "line":
            pts = [g("start"), g("end")]
        elif kind == "arc":
            pts = arc(g("start"), g("mid"), g("end"))
        else:
            (x1, y1), (x2, y2) = g("start"), g("end")
            pts = [(x1, y1), (x2, y1), (x2, y2), (x1, y2), (x1, y1)]
        out.append((kind, layer, w, pts))
    return out


def copper(text: str):
    """Shapely geometry of every pad that has copper (paste / mask apertures skipped)."""
    shapes = []
    for m in re.finditer(r'\(pad "[^"]*" (?:smd|thru_hole|np_thru_hole) (\w+)\s*\(at ([-\d.]+) ([-\d.]+)(?: [-\d.]+)?\)'
                         r'\s*\(size ([\d.]+) ([\d.]+)\)(.*?)\(uuid', text, re.S):
        shape, x, y, w, h, rest = m.groups()
        if not re.search(r'"(?:F\.Cu|B\.Cu|\*\.Cu)"', rest):
            continue
        x, y, w, h = map(float, (x, y, w, h))
        if shape == "circle":
            g = Point(x, y).buffer(w / 2, 32)
        elif shape == "oval":
            r = min(w, h) / 2
            g = box(x - w / 2 + r, y - h / 2 + r, x + w / 2 - r, y + h / 2 - r).buffer(r, 32)
        else:
            rr = re.search(r"roundrect_rratio ([\d.]+)", rest)
            r = float(rr[1]) * min(w, h) if rr and shape == "roundrect" else 0
            g = box(x - w / 2 + r, y - h / 2 + r, x + w / 2 - r, y + h / 2 - r).buffer(r, 32) if r > 0 else \
                box(x - w / 2, y - h / 2, x + w / 2, y + h / 2)
            if shape == "custom":
                for pm in re.finditer(r"gr_poly \(pts (.*?)\) \(width", rest, re.S):
                    pts = [(x + a, y + b) for a, b in (map(float, p) for p in re.findall(r"\(xy ([-\d.]+) ([-\d.]+)\)", pm[1]))]
                    g = g.union(Polygon(pts))
        shapes.append(g)
    return unary_union(shapes)


def check(path: Path) -> list[str]:
    text = path.read_text()
    items = graphics(text)
    rings: list[list] = [[]]
    for kind, layer, w, pts in items:
        if layer == "F.CrtYd":
            for p in pts:
                if not rings[-1] or math.dist(p, rings[-1][-1]) > 1e-6:
                    rings[-1].append(p)
            if len(rings[-1]) > 3 and math.dist(rings[-1][0], rings[-1][-1]) < 1e-6:
                rings.append([])                            # closed: what follows is a hole
    if not rings[-1]:
        rings.pop()
    probs = []
    if not rings or len(rings[0]) < 3:
        return ["no courtyard"]
    crt = Polygon(rings[0]).buffer(0)
    for hole in rings[1:]:
        crt = crt.difference(Polygon(hole).buffer(0) if len(hole) > 2 else Polygon())
    pads = copper(text)
    fab = unary_union([LineString(pp) for k, l, w, pp in items if l == "F.Fab" and len(pp) > 1])
    silk = unary_union([Polygon(pp).buffer(w / 2) if k == "poly" else LineString(pp).buffer(w / 2)
                        for k, l, w, pp in items if l == "F.SilkS" and len(pp) > 1])
    if fab.difference(crt).length > 1e-3:
        probs.append("Fab outside courtyard")
    if pads.difference(crt).area > 1e-4:
        probs.append("pads outside courtyard")
    if not silk.is_empty and silk.distance(pads) < SILK_MIN:
        probs.append(f"silk {silk.distance(pads):.3f} mm from copper")
    return probs + check_model(text) + (check_terminals(text, path.stem) or [])


def main() -> None:
    dirs = [Path(a) for a in sys.argv[1:]] or sorted(ROOT.glob("parts/*/*/footprints/*.pretty"))
    total = bad = unseen = 0
    with multiprocessing.Pool() as pool:
        for d in dirs:
            files = sorted(d.glob("*.kicad_mod"))
            results = pool.map(check, files)
            for f, probs in zip(files, results):
                if probs:
                    print(f"{d.name}/{f.name}: {'; '.join(probs)}")
            b = sum(map(bool, results))
            print(f"{d.name}: {len(files)} footprints, {b} with problems")
            total += len(files)
            bad += b
            unseen += sum(bool(missing_models(f.read_text())) for f in files)
    if unseen:
        print(f"{unseen} footprints have a model that is not on disk: not checked against it")
    print(f"{total} footprints, {bad} with problems")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
