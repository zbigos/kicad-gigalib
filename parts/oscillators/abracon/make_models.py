#!/usr/bin/env python3
"""Draw the 3D models of the Abracon oscillators from the datasheet dimensions (data/packages.toml).

    pip install cadquery-ocp
    python parts/oscillators/abracon/make_models.py            # missing models only
    python parts/oscillators/abracon/make_models.py --force
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[2])]
import generate  # noqa: E402
from common.ceramic_mark import marked  # noqa: E402
from common.ceramic_step import build  # noqa: E402
from common.step import write  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser(description="Build the Abracon oscillator 3D models.")
    ap.add_argument("--force", action="store_true", help="rebuild models that already exist")
    args = ap.parse_args()
    packages = generate.load()[0]
    n = 0
    for f in sorted((HERE / "footprints" / f"{generate.LIB}.pretty").glob("*.kicad_mod")):
        dst = HERE / "3dmodels" / f"{generate.LIB}.3dshapes" / f"{f.stem}.step"
        if dst.exists() and not args.force:
            continue
        _, _, k, _, *mhz = f.stem.split("_")          # a marked part's name ends in its frequency
        write(marked(packages[k], ["OSCILLATOR", *mhz]) if mhz else build(packages[k]), dst)
        n += 1
    print(f"{n} models written")


if __name__ == "__main__":
    main()
