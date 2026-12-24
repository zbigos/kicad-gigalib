#!/usr/bin/env python3
"""Make the library's Zener diode 3D models (pip install cadquery-ocp).

    python parts/zener/nexperia/make_models.py            # missing models only
    python parts/zener/nexperia/make_models.py --force

Nexperia's STEP files (vendor/) are used. All get pad 1 to the left, the library's colours, NEXPERIA on top and, on
two-pad parts, a band at the cathode.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from OCP.BRep import BRep_Tool
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec
from OCP.Message import Message, Message_Gravity
from OCP.TopAbs import TopAbs_VERTEX
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[2]), str(HERE)]
import generate as gen  # noqa: E402
from common.marking import text_solid  # noqa: E402
from common.step import box, write  # noqa: E402
from common.vendor_step import bbox, read_coloured  # noqa: E402

BODY, TIN, INK = ((v,) * 3 for v in (0.09, 0.80, 0.62))


def drawn(p: dict) -> list:
    """(shape, colour) of a package without a vendor file; the first is the body."""
    kind, d = next(iter(p["model"].items()))
    bx, by = (v / 2 for v in p["body"])
    if kind == "leadless":
        out = [(box(-bx, -by, 0.008, bx, by, d["height"]), BODY)]
        for x0, y0, x1, y1 in d["terminals"]:                       # footprint y is down, model y up
            out.append((box(x0, -y1, 0, x1, -y0, 0.008), TIN))
        return out
    tip, half = d["overall"] / 2, d["b"] / 2
    if kind == "gull":                                              # three leads a side
        low, t, top = d["standoff"], d["t"], d["height"]
        mid = (low + top) / 2
        out = [(box(-bx, -by, low, bx, by, top), BODY)]
        for s in (-1, 1):
            for y in (-d["pitch"], 0, d["pitch"]):
                for x0, x1, z0, z1 in ((tip - d["foot"], tip, 0, t), (tip - d["foot"], tip - d["foot"] + t, 0, mid),
                                       (bx, tip - d["foot"] + t, mid - t, mid)):
                    a, b = sorted((s * x0, s * x1))
                    out.append((box(a, y - half, z0, b, y + half, z1), TIN))
        return out
    if kind == "flat":                                              # flat leads out of the bottom of the body
        out = [(box(-bx, -by, 0.02, bx, by, d["height"]), BODY)]
        for s in (-1, 1):
            a, b = sorted((s * tip, s * (tip - d["foot"])))
            out.append((box(a, -half, 0, b, half, d["c"]), TIN))
        return out
    low, t = d["standoff"], d["t"]                                  # J lead: out of the side, down and back under
    mid = (low + d["height"]) / 2
    out = [(box(-bx, -by, low, bx, by, d["height"]), BODY)]
    for s in (-1, 1):
        for x0, x1, z0, z1 in ((tip - d["foot"], tip, 0, t), (tip - t, tip, t, mid), (bx, tip - t, mid - t, mid)):
            a, b = sorted((s * x0, s * x1))
            if b - a > 0.01:
                out.append((box(a, -half, z0, b, half, z1), TIN))
    return out


def vendor(package: str, up: str, spin: int = 0) -> list:
    """Nexperia's file turned to Z up and pad 1 left, centred, on the board; the body first."""
    solids = read_coloured(HERE / "vendor" / f"{package.removesuffix('-BI')}.step")
    x0, _, z0, x1, _, z1 = bbox([s for s, _ in solids])
    along_x = x1 - x0 >= z1 - z0
    turn = gp_Trsf()
    if up != "+Z":
        sign = 1 if up == "+Y" else -1
        if along_x:
            turn.SetValues(1, 0, 0, 0, 0, 0, -sign, 0, 0, sign, 0, 0)
        else:
            turn.SetValues(0, 0, 1, 0, sign, 0, 0, 0, 0, sign, 0, 0)
    if spin:
        half = gp_Trsf()
        half.SetValues(-1, 0, 0, 0, 0, -1, 0, 0, 0, 0, 1, 0)
        turn = half.Multiplied(turn)
    turned = [BRepBuilderAPI_Transform(s, turn, True).Shape() for s, _ in solids]
    x0, y0, z0, x1, y1, z1 = bbox(turned)
    move = gp_Trsf()
    move.SetTranslation(gp_Vec(-(x0 + x1) / 2, -(y0 + y1) / 2, -z0))
    out = []
    for shape in turned:
        b = bbox([shape])                                    # terminals: short and low
        metal = len(turned) > 1 and b[3] - b[0] < 0.6 * (x1 - x0) and b[5] - z0 < 0.7 * (z1 - z0)
        out.append((BRepBuilderAPI_Transform(shape, move, True).Shape(), TIN if metal else BODY))
    out.sort(key=lambda s: s[1] == TIN)
    return out


def turns():
    """The 24 right-angle rotations."""
    from itertools import permutations, product
    for perm in permutations(range(3)):
        for signs in product((1, -1), repeat=3):
            m = [[signs[r] if c == perm[r] else 0 for c in range(3)] for r in range(3)]
            det = sum(m[0][i] * (m[1][(i + 1) % 3] * m[2][(i + 2) % 3] - m[1][(i + 2) % 3] * m[2][(i + 1) % 3])
                      for i in range(3))
            if det == 1:
                yield m


def points(shape) -> list:
    it, out = TopExp_Explorer(shape, TopAbs_VERTEX), []
    while it.More():
        v = BRep_Tool.Pnt_s(TopoDS.Vertex(it.Current()))
        out.append((v.X(), v.Y(), v.Z()))
        it.Next()
    return out


def leaded(package: str, p: dict) -> list:
    """Nexperia's file turned so that its leads stand on the footprint's pads; the body first."""
    solids = read_coloured(HERE / "vendor" / f"{package.removesuffix('-BI')}.step")
    size = [max(b[3] - b[0], b[4] - b[1], b[5] - b[2]) for b in (bbox([s]) for s, _ in solids)]
    part = 0.6 if p.get("leaded") else 0.99                  # a leadless package's middle pad is nearly as big
    lead = [n < part * max(size) for n in size]              # leads and pads: all but the body
    pts = [points(s) for s, _ in solids]
    pads = [gen.bounds(gen.corners(q)) for q in p["pads"]]
    best = None
    for m in turns():
        t = [[tuple(sum(m[r][c] * v[c] for c in range(3)) for r in range(3)) for v in part] for part in pts]
        every = [v for part in t for v in part]
        lo, hi = [min(a) for a in zip(*every)], [max(a) for a in zip(*every)]
        cx, cy, z0 = (lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]
        legs = [v for part, is_lead in zip(t, lead) if is_lead for v in part]
        body = [v for part, is_lead in zip(t, lead) if not is_lead for v in part]
        upright = sum(v[2] for v in body) / len(body) > sum(v[2] for v in legs) / len(legs)
        foot = [(x - cx, -(y - cy)) for x, y, z in legs if z - z0 < 0.02]     # footprint y is down
        hit, inside = set(), 0
        for x, y in foot:
            for i, (ax, ay, bx, by) in enumerate(pads):
                if ax - 0.02 <= x <= bx + 0.02 and ay - 0.02 <= y <= by + 0.02:
                    hit.add(i)
                    inside += 1
        score = (upright, len(hit), inside / max(1, len(foot)), -(hi[2] - lo[2]))
        if best is None or score > best[0]:
            best = score, m, (cx, cy, z0)
    (_, hit, share, _), m, (cx, cy, z0) = best
    # the leads run on under the body, so only their tips are expected on the pads
    assert hit == len(pads), f"{package}: leads on {hit} of {len(pads)} pads"
    turn = gp_Trsf()
    turn.SetValues(m[0][0], m[0][1], m[0][2], -cx, m[1][0], m[1][1], m[1][2], -cy, m[2][0], m[2][1], m[2][2], -z0)
    moved = [BRepBuilderAPI_Transform(s, turn, True).Shape() for s, _ in solids]
    out = [(shape, TIN if is_lead else BODY) for shape, is_lead in zip(moved, lead)]
    out.sort(key=lambda s: s[1] == TIN)
    return out


def build(package: str, p: dict, mpn: str = "") -> list:
    bi = gen.multi(p) or p.get("bi", False)                  # no cathode band
    if package == "SOT89":                               # the middle lead is one piece with the tab: placed by hand
        quarter = gp_Trsf()
        quarter.SetValues(0, -1, 0, 0, 1, 0, 0, 0, 0, 0, 1, 0)
        out = [(BRepBuilderAPI_Transform(s, quarter, True).Shape(), c) for s, c in vendor(package, "-Y")]
    elif gen.multi(p) and p["model"].get("vendor"):
        out = leaded(package, p)
        if p["model"].get("spin"):                           # CFP15: the best fit of the vertices is back to front
            half = gp_Trsf()
            half.SetValues(-1, 0, 0, 0, 0, -1, 0, 0, 0, 0, 1, 0)
            out = [(BRepBuilderAPI_Transform(s, half, True).Shape(), c) for s, c in out]
    else:
        out = vendor(package, p["model"]["up"], p["model"].get("spin", 0)) if p["model"].get("vendor") else drawn(p)
    bodies = [s for s, c in out if c == BODY]
    high = bbox(bodies)[5]
    w, h = p["body"]
    if package == "SOD80C":                              # a glass tube: the band goes round it
        r, x = high / 2, -w / 2 + 0.2 * w
        axis = gp_Ax2(gp_Pnt(x - 0.06 * w, 0, r), gp_Dir(1, 0, 0))
        ring = BRepAlgoAPI_Cut(BRepPrimAPI_MakeCylinder(axis, r + 0.008, 0.12 * w).Shape(),
                               BRepPrimAPI_MakeCylinder(axis, r - 0.004, 0.12 * w).Shape()).Shape()
        out.append((ring, INK))
    elif not bi:         # cathode band
        x = -w / 2 + 0.2 * w
        out.append((box(x - 0.06 * w, -0.4 * h, high - 0.004, x + 0.06 * w, 0.4 * h, high + 0.004), INK))
    lines = ["NEXPERIA"] + ([mpn.upper()] if mpn else [])
    cx = p.get("body_at", 0) + (0.0 if bi else 0.1 * w)
    for i, text in enumerate(lines):
        up = (0.14 - 0.28 * i) * h if mpn else 0.0
        out.append((text_solid(text, cx, up, high, 0.6 * w, (0.2 if mpn else 0.3) * h), INK))
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description="Make the Nexperia Zener diode 3D models.")
    ap.add_argument("--force", action="store_true", help="rebuild models that already exist")
    args = ap.parse_args()
    for printer in Message.DefaultMessenger_s().Printers():
        printer.SetTraceLevel(Message_Gravity.Message_Fail)
    packages = json.loads((HERE / "data" / "packages.json").read_text(encoding="utf-8"))
    n = 0
    for package in gen.variants(packages, gen.read_parts()):
        p = packages[package]
        dst = HERE / "3dmodels" / f"{gen.LIB}.3dshapes" / f"{gen.footprint_name(package, p)}.step"
        if dst.exists() and not args.force:
            continue
        write(build(package, p), dst, compact=True)
        n += 1
    print(f"{n} models written")


if __name__ == "__main__":
    main()
