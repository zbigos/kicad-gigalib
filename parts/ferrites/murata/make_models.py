#!/usr/bin/env python3
"""Build the Murata ferrite bead 3D models and their solder models.

Not vendor models: a grey ferrite body with five-sided tin end terminations,
at the datasheet size. Run generate.py first; it writes the lists this reads
(data/generated/models.json, solder.json).

    pip install cadquery-ocp
    python parts/ferrites/murata/make_models.py            # missing models only
    python parts/ferrites/murata/make_models.py --force    # all
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from common.solder import build_all  # noqa: E402
from common.step import box, rounded, write  # noqa: E402

TIN = (0.80, 0.80, 0.82)
FERRITE = (0.52, 0.52, 0.54)       # mid grey, a free choice: Murata's documents give no colour


def build(L: float, W: float, T: float, e: float) -> list:
    """L along X (terminals at +-X), W along Y, T height; e = electrode length."""
    t = max(0.008, min(0.03, 0.04 * min(L, W, T)))       # cap metal thickness
    r = min(0.08 * min(W, T), 0.07)                      # rounded edges; over 2.3 t the corners would cut through the cap
    body = rounded(box(-L / 2 + t, -W / 2 + t, t, L / 2 - t, W / 2 - t, T - t), r * 0.5)
    caps = []
    for s in (-1, 1):
        x0, x1 = sorted((s * L / 2, s * (L / 2 - e)))
        outer = rounded(box(x0, -W / 2, 0, x1, W / 2, T), r)
        inner = box(x0 + (t if s < 0 else -1), -W / 2 + t, t, x1 - (t if s > 0 else -1), W / 2 - t, T - t)
        caps.append(BRepAlgoAPI_Cut(outer, inner).Shape())
        body = BRepAlgoAPI_Cut(body, outer).Shape()
    return [(body, FERRITE)] + [(c, TIN) for c in caps]


def main() -> None:
    ap = argparse.ArgumentParser(description="Build the Murata ferrite bead 3D models.")
    ap.add_argument("--force", action="store_true", help="rebuild models that already exist")
    ap.add_argument("--out", type=Path, default=HERE / "3dmodels")
    args = ap.parse_args()
    gen = HERE / "data" / "generated"
    n = 0
    for name, m in json.loads((gen / "models.json").read_text()).items():
        dst = args.out / "Murata_FerriteBeads.3dshapes" / f"{name}.step"
        if dst.exists() and not args.force:
            continue
        write(build(**m), dst)
        n += 1
    k = build_all(gen / "solder.json", args.out, args.force)
    print(f"{n} ferrite bead models, {k} solder models written")


if __name__ == "__main__":
    main()
