#!/usr/bin/env python3
"""Build the Murata MLCC 3D models and their solder models.

Not vendor models: a ceramic body in the dielectric's colour
(data/mlcc_colors.toml) with five-sided Ni/Sn end terminations, at the
datasheet size. Run generate.py first; it writes the lists this reads
(data/generated/models.json, solder.json).

    pip install cadquery-ocp
    python parts/mlcc/murata/make_models.py            # missing models only
    python parts/mlcc/murata/make_models.py --force    # all (e.g. after a colour change)
"""
from __future__ import annotations

import argparse
import json
import sys
import tomllib
from pathlib import Path

from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from common.solder import build_all  # noqa: E402
from common.step import box, rounded, write  # noqa: E402

TIN = (0.80, 0.80, 0.82)


def build(L, W, T, e, rgb):
    """L along X (terminals at +-X), W along Y, T height; e = termination band."""
    t = max(0.008, min(0.03, 0.04 * min(L, W, T)))       # cap metal thickness
    r = min(0.04 * min(W, T), 0.06)                      # soft edges
    body = rounded(box(-L / 2 + t, -W / 2 + t, t, L / 2 - t, W / 2 - t, T - t), r * 0.5)
    caps = []
    for s in (-1, 1):
        x0, x1 = sorted((s * L / 2, s * (L / 2 - e)))
        outer = rounded(box(x0, -W / 2, 0, x1, W / 2, T), r)
        inner = box(x0 + (t if s < 0 else -1), -W / 2 + t, t, x1 - (t if s > 0 else -1), W / 2 - t, T - t)
        cap = BRepAlgoAPI_Cut(outer, inner).Shape()
        caps.append(cap)
        body = BRepAlgoAPI_Cut(body, outer).Shape()
    return [(body, tuple(rgb))] + [(c, TIN) for c in caps]


def main() -> None:
    ap = argparse.ArgumentParser(description="Build the Murata MLCC 3D models.")
    ap.add_argument("--force", action="store_true", help="rebuild models that already exist")
    ap.add_argument("--out", type=Path, default=HERE / "3dmodels")
    args = ap.parse_args()
    colours = tomllib.loads((HERE / "data" / "mlcc_colors.toml").read_text())
    flat = {k: v for grp in colours.values() if isinstance(grp, dict) for k, v in grp.items()}
    gen = HERE / "data" / "generated"
    n = 0
    for name, m in json.loads((gen / "models.json").read_text()).items():
        dst = args.out / "Murata_MLCC.3dshapes" / f"{name}.step"
        if dst.exists() and not args.force:
            continue
        write(build(m["L"], m["W"], m["T"], m["e"], flat[m["colour"]]), dst)
        n += 1
    k = build_all(gen / "solder.json", args.out, args.force)
    print(f"{n} MLCC models, {k} solder models written")


if __name__ == "__main__":
    main()
