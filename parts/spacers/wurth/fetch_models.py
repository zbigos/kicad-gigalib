#!/usr/bin/env python3
"""Fetch Wuerth's own STEP models listed in data/wurth_models.json from their
KiCad library (needs git). They are not committed here: they stay Wuerth's,
under the licence terms in that repository, which using them accepts.

    python parts/spacers/wurth/fetch_models.py
"""
from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
URL = "https://github.com/WurthElektronik/KiCad-Library"
FOLDER = "3dmodels/Assembly_SMD_Wurth.3dshapes"


def main() -> None:
    out = HERE / "3dmodels" / "Wurth_Spacers.3dshapes" / "wurth"
    out.mkdir(parents=True, exist_ok=True)
    names = json.loads((HERE / "data" / "wurth_models.json").read_text()).values()
    with tempfile.TemporaryDirectory() as tmp:
        git = ["git", "-C", tmp]
        subprocess.run(["git", "clone", "-q", "--depth", "1", "--filter=blob:none", "--sparse", URL, tmp], check=True)
        subprocess.run([*git, "sparse-checkout", "set", FOLDER], check=True)
        for name in names:
            shutil.copyfile(Path(tmp) / FOLDER / name, out / name)
    print(f"{len(names)} models in {out}")


if __name__ == "__main__":
    main()
