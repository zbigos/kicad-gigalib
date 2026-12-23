#!/usr/bin/env python3
"""Draw the 3D models of the Infineon packages from the outline drawings (data/outlines.json).

    pip install cadquery-ocp shapely numpy
    python parts/mosfets/infineon/make_models.py            # missing models only
    python parts/mosfets/infineon/make_models.py --force [PG-TDSON-8-7 ...]
"""
from __future__ import annotations

import argparse
import csv
import math
import sys
from pathlib import Path

import numpy as np
import shapely
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common, BRepAlgoAPI_Cut
from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
from OCP.gp import gp_Ax1, gp_Ax2, gp_Dir, gp_Pnt, gp_Trsf
from OCP.Message import Message, Message_Gravity

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[2]), str(HERE)]
import packages as pk  # noqa: E402
from common.marking import pixels, text_solid  # noqa: E402
from common.moulded import gull, moulded, plate  # noqa: E402
from common.step import box, write  # noqa: E402

LIB = "Infineon_MOSFETs"
BODY, TIN, DOT, INK = ((v,) * 3 for v in (0.09, 0.80, 0.32, 0.62))
SKIN = 0.004         # metal stands this far out of flat plastic, so that surfaces don't flicker


def block(r: tuple, z0: float, z1: float):
    """Box over a rectangle given in footprint coordinates (y down)."""
    return box(r[0], -r[3], z0, r[2], -r[1], z1)


def overlaps(a: tuple, b: tuple) -> bool:
    return a[0] < b[2] - 0.01 and b[0] < a[2] - 0.01 and a[1] < b[3] - 0.01 and b[1] < a[3] - 0.01


def lead_box(lead: dict, body: tuple) -> tuple:
    """Where a lead lies, from its tip to the body."""
    a, h, tip = lead["at"], lead["width"] / 2, lead["tip"]
    return {"bottom": (tip, a - h, body[0], a + h), "top": (body[2], a - h, tip, a + h),
            "left": (a - h, tip, a + h, body[1]), "right": (a - h, body[3], a + h, tip)}[lead["side"]]


def biggest_place(text: str, free, area: tuple, tallest: float) -> tuple:
    """(x, y, height) of the tallest letters that fit in free: central along the line, else towards the top."""
    x0, y0, x1, y1 = area
    ratio = pixels(text)[1] / 7
    gx, gy = (g.ravel() for g in np.meshgrid(np.linspace(x0, x1, 121), np.linspace(y0, y1, 121)))
    best = (0.0, 0.0, 0.0)
    lo, hi, t = 0.0, tallest, tallest
    for _ in range(9):
        a, b = t / 2, t * ratio / 2
        k = np.flatnonzero(shapely.contains_properly(free, shapely.box(gx - a, gy - b, gx + a, gy + b)))
        if len(k):
            k = k[np.argmin(np.abs(gy[k] - (y0 + y1) / 2) - 0.1 * gx[k])]
            best, lo = (float(gx[k]), float(gy[k]), t), t
            if t == tallest:
                break
        else:
            hi = t
        t = (lo + hi) / 2
    return best


def beside_metal(lines: list[str], area: tuple, metal: list) -> list[tuple]:
    """Where each line goes on the plastic around the metal, see biggest_place()."""
    small = min(area[2] - area[0], area[3] - area[1])
    free = shapely.box(*area).difference(shapely.Polygon(metal).buffer(0.02 * small, join_style="mitre"))
    best: list[tuple] = []
    for tallest in (0.1, 0.085, 0.07, 0.055):               # a smaller first line can leave room for the second
        out, left = [], free
        for text in lines:
            x, y, t = place = biggest_place(text, left, area, tallest * small)
            out.append(place)
            a, b = t / 2, t * pixels(text)[1] / 14
            left = left.difference(shapely.box(x - a - t / 2, y - b - t / 2, x + a + t / 2, y + b + t / 2))
        if not best or min(q[2] for q in out) > 1.1 * min(q[2] for q in best):
            best = out
    return best


def build(package: str, p: dict, mpn: str = "") -> list:
    """The package; with the part number printed on it if one is given."""
    o = p["outline"]
    dx, dy = p["offset"]
    body = pk.bounds(pk.corners({"rect": o["body"]}))       # around 0, 0; moved at the end
    x0, y0, x1, y1 = body
    leads, tab, top_metal = o.get("leads") or [], o.get("tab"), o.get("top_metal")
    bent = any(lead["type"] == "gull" for lead in leads)
    low = max(o.get("standoff") or 0.0, 0.02)
    high = o["height"]
    thick = next((lead["t"] for lead in leads if lead.get("t")), None) or (tab or {}).get("t") or 0.2
    out = []

    def put(shape, colour):
        out.append((shape, colour))

    shift = lambda pts: pk.moved(pts, dx, dy)               # noqa: E731
    here = (x0 + dx, y0 + dy, x1 + dx, y1 + dy)
    exit_z = next((lead["z"] for lead in leads if lead["type"] == "gull" and lead.get("z")), None)
    if o.get("taper"):
        zl, t = (exit_z, thick) if bent and exit_z else (max(thick, low + 0.08), 0.1)
        put(moulded({"body": [here[0], here[2], here[1], here[3]], "z": [low, high], "lead_z": zl, "t": t, "draft": 7}), BODY)
    else:
        put(block(here, low, high), BODY)

    # metal beside the body
    done = []
    for lead in leads:
        r = lead_box(lead, body)
        done.append(r)
        if lead["type"] != "gull":
            continue
        if lead["side"] in ("bottom", "top"):
            s = -1 if lead["side"] == "bottom" else 1
            put(gull(s, (x0 if s < 0 else x1) + dx, lead["tip"] + dx, lead["foot"], lead["at"] + dy,
                     lead["width"], lead["t"], lead["z"]), TIN)
        else:
            s = -1 if lead["side"] == "left" else 1         # made lying along x, then turned
            turn = gp_Trsf()
            turn.SetRotation(gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1)), -math.pi / 2)
            put(BRepBuilderAPI_Transform(
                gull(s, (y0 if s < 0 else y1) + dy, lead["tip"] + dy, lead["foot"], -(lead["at"] + dx),
                     lead["width"], lead["t"], lead["z"]), turn, True).Shape(), TIN)
    if tab:
        put(plate(shift(pk.corners(tab)), 0.0, tab["t"]), TIN)
        done.append(pk.bounds(pk.corners(tab)))
    for shape in o["top"][1:]:
        if "circle" in shape:
            continue
        pts = pk.corners(shape)
        r = pk.bounds(pts)
        if overlaps(r, (x0 + 0.05, y0 + 0.05, x1 - 0.05, y1 - 0.05)):
            continue                                        # drawn on top of the body
        if bent:
            if any(overlaps(r, q) for q in done):
                continue
            z = exit_z or low + thick                       # a cut-off lead, still at the height it leaves the body
            put(plate(shift(pts), z - thick / 2, z + thick / 2), TIN)
        elif not (tab and overlaps(r, done[-1])):
            put(plate(shift(pts), 0.0, thick), TIN)
            q = list(r)                                     # carry it a little into the plastic
            for i, edge in ((0, x1), (1, y1), (2, x0), (3, y0)):
                if abs(r[i] - edge) < 0.02:
                    q[i] += 0.3 if i > 1 else -0.3
            put(block((q[0] + dx, q[1] + dy, q[2] + dx, q[3] + dy), 0.0, thick), TIN)

    # metal faces underneath, and on the side walls of sawn packages
    faces = [shift(pk.corners(s)) for s in o.get("bottom") or [] if "circle" not in s]
    for pts in faces:
        put(plate(pts, 0.0 if low <= 0.05 else low - SKIN, low + 0.02), TIN)
    if not o.get("taper") and o.get("side_metal"):
        frame = BRepAlgoAPI_Cut(block((here[0] - SKIN, here[1] - SKIN, here[2] + SKIN, here[3] + SKIN), 0.0, o["side_metal"]),
                                block((here[0] + 0.02, here[1] + 0.02, here[2] - 0.02, here[3] - 0.02), -1, 9)).Shape()
        for pts in faces:
            b = pk.bounds(pts)
            if b[0] < here[0] + 0.03 or b[1] < here[1] + 0.03 or b[2] > here[2] - 0.03 or b[3] > here[3] - 0.03:
                put(BRepAlgoAPI_Common(frame, plate(pk.grown(pts, 2 * SKIN), 0.0, o["side_metal"])).Shape(), TIN)

    # top: heatsink, pin 1 mark, lettering. All text reads with pin 1 at the lower left, as on the drawings.
    if top_metal and "circle" not in top_metal:
        put(plate(shift(pk.corners(top_metal)), high - 0.02, high + SKIN), TIN)
    small = min(x1 - x0, y1 - y0)
    r = max(0.05, min(0.5, 0.06 * small))
    slope = 0.123 * (high - thick) if o.get("taper") else 0.0
    m = slope + 1.8 * r + 0.02 * small
    lines = ["INFINEON"] + ([mpn.upper()] if mpn else [])
    if top_metal:
        edge = slope + 0.03 * small
        spots = beside_metal(lines, (x0 + edge, y0 + edge, x1 - edge, y1 - edge), pk.corners(top_metal))
        for text, (x, y, tall) in zip(lines, spots):
            put(text_solid(text, x + dx, -(y + dy), high, tall, 99, rot90=-1), INK)
        return out
    put(BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(here[0] + m, -(here[1] + m), high - SKIN), gp_Dir(0, 0, 1)),
                                 r, 0.008).Shape(), DOT)
    w, h = x1 - x0 - 2 * slope, y1 - y0 - 2 * slope
    for i, text in enumerate(lines):
        up = (0.14 - 0.28 * i) * w if mpn else 0.0          # the part number goes below the name
        put(text_solid(text, dx + up, -dy, high, 0.17 * w, (0.8 if i else 0.62) * h, rot90=-1), INK)
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description="Draw the 3D models of the Infineon packages.")
    ap.add_argument("packages", nargs="*", help="only these (default: all)")
    ap.add_argument("--force", action="store_true", help="rebuild models that already exist")
    args = ap.parse_args()
    for printer in Message.DefaultMessenger_s().Printers():        # no STEP writer statistics
        printer.SetTraceLevel(Message_Gravity.Message_Fail)
    n = 0
    with open(pk.DATA / "parts.csv", encoding="utf-8", newline="") as fh:
        used = {r["package"] for r in csv.DictReader(fh)}
    for package, p in pk.load().items():
        if package not in used:
            continue
        dst = HERE / "3dmodels" / f"{LIB}.3dshapes" / f"{pk.footprint_name(package, p['name'])}.step"
        if (args.packages and package not in args.packages) or (dst.exists() and not args.force):
            continue
        write(build(package, p), dst, compact=True)
        n += 1
    print(f"{n} models written")


if __name__ == "__main__":
    main()
