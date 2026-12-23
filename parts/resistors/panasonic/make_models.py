#!/usr/bin/env python3
"""Build the Panasonic ERJ chip-resistor 3D models and their solder models.

Not vendor models: drawn from the datasheet dimensions as a white alumina
substrate, a dark protective coat on top and tin wrap-around end caps.
Run generate.py first; it writes data/generated/solder.json.

    pip install cadquery-ocp
    python parts/resistors/panasonic/make_models.py            # missing models only
    python parts/resistors/panasonic/make_models.py --force
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from common.solder import build_all  # noqa: E402
from common.chip import ChipPackage  # noqa: E402
from common.step import box, write  # noqa: E402

sys.path.insert(0, str(HERE))
import generate  # noqa: E402

CERAMIC = (0.93, 0.93, 0.90)
COAT = (0.08, 0.08, 0.09)
TIN = (0.80, 0.80, 0.82)
CAP_T = 0.02          # end-cap metal thickness (mm), at least
COAT_T = 0.03         # protective coat thickness


def build(p: ChipPackage):
    L, W, H = p.body_l, p.body_w, p.height
    t = max(CAP_T, min(0.05, H * 0.08))
    tl = p.terminal_l or max(0.1, L * 0.2)
    coat_h = min(COAT_T * (2 if L > 2 else 1), H * 0.15)
    coat = box(-L / 2 + tl, -W / 2 + 0.03 * W, H - coat_h, L / 2 - tl, W / 2 - 0.03 * W, H)
    caps = []
    for s in (-1, 1):                    # five-sided cap: ends, top, bottom and both sides
        x0, x1 = sorted((s * L / 2, s * (L / 2 - tl)))
        outer = box(x0, -W / 2, 0, x1, W / 2, H)
        inner = box(x0 + (t if s < 0 else -1), -W / 2 + t, t,
                    x1 - (t if s > 0 else -1), W / 2 - t, H - t)
        caps.append(BRepAlgoAPI_Cut(outer, inner).Shape())
    sub_full = box(-L / 2 + t, -W / 2 + t, t, L / 2 - t, W / 2 - t, H - coat_h)
    return [(sub_full, CERAMIC), (coat, COAT)] + [(c, TIN) for c in caps]


def main() -> None:
    ap = argparse.ArgumentParser(description="Build the Panasonic ERJ 3D models.")
    ap.add_argument("--force", action="store_true", help="rebuild models that already exist")
    ap.add_argument("--out", type=Path, default=HERE / "3dmodels")
    args = ap.parse_args()
    _, parts = generate.load(HERE / "data")
    n = 0
    for p in {r.pkg.name: r.pkg for r in parts}.values():
        dst = args.out / f"{generate.LIB_FP}.3dshapes" / f"{p.footprint}.step"
        if dst.exists() and not args.force:
            continue
        write(build(p), dst)
        n += 1
    k = build_all(HERE / "data" / "generated" / "solder.json", args.out, args.force)
    print(f"{n} resistor models, {k} solder models written")


if __name__ == "__main__":
    main()
