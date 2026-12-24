#!/usr/bin/env python3
"""Fetch Wuerth's own STEP models named in data/packages.toml from their
KiCad library (needs git). These originals are not committed here: they stay Wuerth's,
under the licence terms in that repository, which using them accepts.

make_models.py runs this by itself when they are missing.

    python parts/common_mode_chokes/wurth/fetch_models.py
"""
from __future__ import annotations

import shutil
import subprocess
import tempfile
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
URL = "https://github.com/WurthElektronik/KiCad-Library"
FOLDER = "3dmodels/Inductor_SMD_Wurth.3dshapes"


def main() -> None:
    out = HERE / "3dmodels" / "Wurth_Chokes.3dshapes"
    packages = tomllib.loads((HERE / "data" / "packages.toml").read_text(encoding="utf-8"))["packages"]
    files = [out / k["source"] for k in packages.values()]
    with tempfile.TemporaryDirectory() as tmp:
        git = ["git", "-C", tmp]
        subprocess.run(["git", "clone", "-q", "--depth", "1", "--filter=blob:none", "--no-checkout", URL, tmp], check=True)
        subprocess.run([*git, "sparse-checkout", "set", "--no-cone", *(f"/{FOLDER}/{f.name}" for f in files)], check=True)
        subprocess.run([*git, "checkout", "-q"], check=True)
        for f in files:
            f.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(Path(tmp) / FOLDER / f.name, f)
    print(f"{len(files)} models in {out / 'wurth'}")


if __name__ == "__main__":
    main()
