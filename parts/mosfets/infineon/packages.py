"""Infineon package data: pads and outlines as transcribed from the drawings, turned to KiCad's axes.

The drawings have pin 1 at the lower left and y pointing up. Footprints have pin 1 at the upper
left and y pointing down, so a point (x, y) of a drawing becomes (y, x) here.
"""
from __future__ import annotations

import csv
import json
import math
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data"
Pt = tuple[float, float]


def corners(shape: dict) -> list[Pt]:
    """A drawing's rect or poly as points in footprint coordinates."""
    if "rect" in shape:
        x0, y0, x1, y1 = shape["rect"]
        pts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    else:
        pts = [tuple(p) for p in shape["poly"]]
    pts = [(round(y, 4), round(x, 4)) for x, y in pts]
    out = [p for i, p in enumerate(pts) if p != pts[i - 1]]
    return out[::-1] if area(out) < 0 else out


def area(pts: list[Pt]) -> float:
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1])) / 2


def bounds(pts: list[Pt]) -> tuple[float, float, float, float]:
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return min(xs), min(ys), max(xs), max(ys)


def is_rect(pts: list[Pt]) -> bool:
    x0, y0, x1, y1 = bounds(pts)
    return len(pts) == 4 and all(x in (x0, x1) and y in (y0, y1) for x, y in pts)


def moved(pts: list[Pt], dx: float, dy: float) -> list[Pt]:
    return [(round(x + dx, 4), round(y + dy, 4)) for x, y in pts]


def grown(pts: list[Pt], d: float) -> list[Pt]:
    """Polygon grown by d on every side, corners kept sharp."""
    out = []
    for i, (x, y) in enumerate(pts):
        (ax, ay), (bx, by) = pts[i - 1], pts[(i + 1) % len(pts)]
        u, v = math.dist((ax, ay), (x, y)), math.dist((x, y), (bx, by))
        n1, n2 = ((y - ay) / u, -(x - ax) / u), ((by - y) / v, -(bx - x) / v)
        k = d / (1 + n1[0] * n2[0] + n1[1] * n2[1])
        out.append((round(x + k * (n1[0] + n2[0]), 4), round(y + k * (n1[1] + n2[1]), 4)))
    return out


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


def load() -> dict[str, dict]:
    """{package: {"land", "outline", "name", "offset", "package", "also"}}. offset = middle of the body on the footprint.

    Infineon has several names for some shapes. Packages with the same pads share one footprint: they all get the
    entry of the one in the "footprint" column, whose "package" is that one and whose "also" lists the others."""
    lands = json.loads((DATA / "lands.json").read_text(encoding="utf-8"))
    outlines = json.loads((DATA / "outlines.json").read_text(encoding="utf-8"))
    out, shared = {}, {}
    with open(DATA / "packages.csv", encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            shared[row["package"]] = row["footprint"]
            if row["footprint"] != row["package"]:
                continue
            land, outline = lands[row["land"]], outlines[row["outline"]]
            if row["tab"]:                                  # the tab has a pad number of its own in this package
                big = max(land["pads"], key=lambda q: area(corners(q)))
                land = land | {"pads": [q | {"pins": [row["tab"]]} if q is big else q for q in land["pads"]]}
            x0, y0, x1, y1 = land["body"] if land.get("body") else outline["body"]
            out[row["package"]] = {"land": land, "outline": outline, "name": row["name"],
                                   "offset": (round((y0 + y1) / 2, 4), round((x0 + x1) / 2, 4)),
                                   "package": row["package"], "also": []}
    for k, v in shared.items():
        if k != v:
            out[v]["also"].append(k)
    return {k: out[v] for k, v in shared.items()}


def footprint_name(p: dict) -> str:
    return f"{p['name']}_Infineon_{p['package']}"
