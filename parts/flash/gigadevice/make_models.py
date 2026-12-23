#!/usr/bin/env python3
"""3D models from data/flash.toml (see common/flash.py). Needs cadquery-ocp."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from common import flash  # noqa: E402

flash.build_models(HERE)
