#!/usr/bin/env python3
"""Draw the 3D models (outlines in common/ti_ic.py). Run generate.py first.

    pip install cadquery-ocp
    python parts/reference/ti/make_models.py [--force]
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from common import ti_ic  # noqa: E402

print(ti_ic.models(HERE, "TI_Reference_Packages", "--force" in sys.argv), "models written")
