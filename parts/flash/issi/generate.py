#!/usr/bin/env python3
"""Generate the symbols and footprints from data/flash.toml (see common/flash.py)."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from common import flash  # noqa: E402

flash.build(HERE)
