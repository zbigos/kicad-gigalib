#!/usr/bin/env python3
"""Draw the 3D models from data/generated/models.json (cadquery-ocp). Existing files are kept.

    python parts/connectors/amphenol/make_models.py [--force]
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from common.sfp_step import build_all  # noqa: E402

if __name__ == "__main__":
    build_all(HERE, "--force" in sys.argv)
