#!/usr/bin/env python3
"""Generate the KiCad library for Wurth common mode chokes for power lines.

data/chokes.csv and data/packages.toml, read off the datasheets, become
symbols/Wurth_Chokes.kicad_sym and footprints/Wurth_Chokes.pretty/. The work is
done by common/choke.py.

    python parts/common_mode_chokes/wurth/generate.py
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from common.choke import generate  # noqa: E402

if __name__ == "__main__":
    generate(HERE, "Wurth", "Wurth Elektronik", "Wurth_Chokes")
