#!/usr/bin/env python3
"""Generate the KiCad libraries for TE Connectivity SFP+ cages.

Reads data/parts.csv, data/footprints.toml and common/sfp_layout.toml; writes symbols/, footprints/
and data/generated/models.json.

    python parts/connectors/te/generate.py
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from common import sfp  # noqa: E402

if __name__ == "__main__":
    sfp.generate(HERE, "TE_SFP", "TE Connectivity")
