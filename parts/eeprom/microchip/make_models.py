#!/usr/bin/env python3
"""Draw the 3D models from the outline drawings in data/eeprom.toml (cadquery-ocp). Existing files are kept without --force."""
import sys

from generate import FPLIB, HERE, load  # also puts the repository on the path

from common.ic import write_models

if __name__ == "__main__":
    d = load()
    write_models(HERE, FPLIB, d["packages"], "--force" in sys.argv, ("EEPROM", d["manufacturer"].upper(), "2 KBIT"))
