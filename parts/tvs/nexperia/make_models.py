#!/usr/bin/env python3
"""Make the library's TVS 3D models (pip install cadquery-ocp).

    python parts/tvs/nexperia/make_models.py            # missing models only
    python parts/tvs/nexperia/make_models.py --force

Nexperia's STEP files (vendor/) are used where they exist; the other packages are drawn from the
outline drawings. All get pad 1 to the left, the library's colours, NEXPERIA on top and, on
unidirectional two-pad parts, a band at the cathode.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
from OCP.gp import gp_Trsf, gp_Vec
from OCP.Message import Message, Message_Gravity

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
    solids = read_coloured(HERE / "vendor" / f"{package}.step")
    turn = gp_Trsf()
    if package == "SOT1061":                               # small pads towards the front of the board
        turn.SetValues(-1, 0, 0, 0, 0, 0, -1, 0, 0, -1, 0, 0)
    else:
        lo, hi = (bbox([s for s, _ in solids])[i] for i in (0, 3))
        z0, z1 = (bbox([s for s, _ in solids])[i] for i in (2, 5))
        sign = 1 if up == "+Y" else -1
        if hi - lo >= z1 - z0:                             # length along the file's x
            turn.SetValues(1, 0, 0, 0, 0, 0, -sign, 0, 0, sign, 0, 0)
        else:                                              # length along the file's z
            turn.SetValues(0, 0, 1, 0, sign, 0, 0, 0, 0, sign, 0, 0)
    if spin:                                               # the file has its cathode at the other end
        half = gp_Trsf()
        half.SetValues(-1, 0, 0, 0, 0, -1, 0, 0, 0, 0, 1, 0)
        turn = half.Multiplied(turn)
    turned = [BRepBuilderAPI_Transform(s, turn, True).Shape() for s, _ in solids]
    x0, y0, z0, x1, y1, _ = bbox(turned)
    move = gp_Trsf()
    move.SetTranslation(gp_Vec(-(x0 + x1) / 2, -(y0 + y1) / 2, -z0))
    out = []
    for shape, (_, colour) in zip(turned, solids):
        r, gr, _b = colour or (0, 0, 0)
        metal = (abs(r - 0.55) < 0.02 and abs(gr - 0.55) < 0.02) or (r > 0.4 and gr < 0.45)
        out.append((BRepBuilderAPI_Transform(shape, move, True).Shape(), TIN if metal else BODY))
    out.sort(key=lambda s: (s[1] == TIN, -(lambda b: (b[3] - b[0]) * (b[4] - b[1]) * (b[5] - b[2]))(bbox([s[0]]))))
    return out


def build(package: str, p: dict, bi: bool, mpn: str = "") -> list:
    out = vendor(package, p["model"]["up"], p["model"].get("spin", 0)) if p["model"].get("vendor") else drawn(p)
    bodies = [s for s, c in out if c == BODY]
    high = bbox(bodies)[5]
    w, h = p["body"]
    if not bi and not package.startswith("SOT"):           # cathode band
        x = -w / 2 + 0.2 * w
        out.append((box(x - 0.06 * w, -0.4 * h, high - 0.004, x + 0.06 * w, 0.4 * h, high + 0.004), INK))
    lines = ["NEXPERIA"] + ([mpn.upper()] if mpn else [])
    cx = 0.0 if bi or package.startswith("SOT") else 0.1 * w
    for i, text in enumerate(lines):
        up = (0.14 - 0.28 * i) * h if mpn else 0.0
        out.append((text_solid(text, cx, up, high, 0.6 * w, (0.2 if mpn else 0.3) * h), INK))
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description="Make the Nexperia TVS 3D models.")
    ap.add_argument("--force", action="store_true", help="rebuild models that already exist")
    args = ap.parse_args()
    for printer in Message.DefaultMessenger_s().Printers():
        printer.SetTraceLevel(Message_Gravity.Message_Fail)
    packages = json.loads((HERE / "data" / "packages.json").read_text(encoding="utf-8"))
    n = 0
    for package, bi in gen.variants(packages, gen.read_parts()):
        p = packages[package]
        dst = HERE / "3dmodels" / f"{gen.LIB}.3dshapes" / f"{gen.footprint_name(package, p, bi)}.step"
        if dst.exists() and not args.force:
            continue
        write(build(package, p, bi), dst, compact=True)
        n += 1
    print(f"{n} models written")


if __name__ == "__main__":
    main()
