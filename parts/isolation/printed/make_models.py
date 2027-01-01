#!/usr/bin/env python3
"""Copy the assemblies from vendor_step/ into the library, one per footprint (cadquery-ocp).

    python parts/isolation/printed/make_models.py [--force]

The assemblies come from zbigos/isotherm (hw/mech/optical_link.py and transformer.py), which export them already in
the footprint's axes with the board at z = 0, so nothing is moved: the colours are kept and the file is compacted.
"""
from __future__ import annotations

import sys
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))

from common.step import write  # noqa: E402
from common.vendor_step import read_coloured  # noqa: E402

if __name__ == "__main__":
    lib = next((HERE / "footprints").glob("*.pretty")).stem
    for name, c in tomllib.loads((HERE / "data" / "footprints.toml").read_text(encoding="utf-8")).items():
        dst = HERE / "3dmodels" / f"{lib}.3dshapes" / f"{name}.step"
        if dst.exists() and "--force" not in sys.argv:
            continue
        write(read_coloured(HERE / "vendor_step" / c["model"]), dst, compact=True)
        print(name)
