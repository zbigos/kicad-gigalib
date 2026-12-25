#!/usr/bin/env python3
"""Rebuild the table in README.md from each parts/<type>/<vendor>/row.toml.

    python tools/readme_table.py

The text comes from row.toml; the counts are read from the generated libraries. GitHub Actions runs
this after a merge, so pull requests don't edit the table.
"""
from __future__ import annotations

import re
import tomllib
from pathlib import Path

from make_db import ROOT, read_symbols

START, END = "<!-- table: written by tools/readme_table.py -->\n", "<!-- end of table -->\n"


def row(folder: Path) -> str:
    text = tomllib.loads((folder / "row.toml").read_text())
    libs = [read_symbols(f) for f in (folder / "symbols").glob("*.kicad_sym")]
    parts = sum(len(p) or len(bases) for bases, p in libs)           # KiCad's own symbols have no derived parts
    footprints = len(list(folder.glob("footprints/*.pretty/*.kicad_mod")))
    path = folder.relative_to(ROOT).as_posix()
    return f"| [{text['type']}]({path}/) | {text['vendor']} | {text['contents']} | {parts:,} | {footprints:,} |\n"


def main() -> None:
    folders = sorted({p.parent for p in ROOT.glob("parts/*/*/generate.py")})
    table = "| Part type | Vendor | Contents | Parts | Footprints |\n|---|---|---|---|---|\n"
    table += "".join(map(row, folders))
    readme = ROOT / "README.md"
    before, rest = readme.read_text().split(START)
    readme.write_text(before + START + table + END + rest.split(END)[1])


if __name__ == "__main__":
    main()
