#!/usr/bin/env python3
"""Marked copies of the flash 3D models, on demand (--mpn or --pcb). Needs cadquery-ocp."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from common import flash  # noqa: E402

flash.mark_models(HERE)
