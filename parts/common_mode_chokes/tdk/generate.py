#!/usr/bin/env python3
"""Generate the KiCad library for TDK common mode chokes for power lines.

data/chokes.csv and data/packages.toml, read off the datasheets, become
symbols/TDK_Chokes.kicad_sym and footprints/TDK_Chokes.pretty/. The work is
done by common/choke.py.

    python parts/common_mode_chokes/tdk/generate.py
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from common.choke import generate  # noqa: E402

if __name__ == "__main__":
    generate(HERE, "TDK", "TDK", "TDK_Chokes")
