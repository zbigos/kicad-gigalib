#!/usr/bin/env python3
"""Copy the PTS810 3D model out of KiCad's own library (packages3D, KiCad 10).

C&K's model is not used. The file is taken unchanged.

    python parts/switches/ck/make_models.py --kicad-3d /usr/share/kicad/3dmodels [--force]
"""
from __future__ import annotations

import argparse
import os
import shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = "Button_Switch_SMD.3dshapes/SW_SPST_PTS810.step"


def main() -> None:
    ap = argparse.ArgumentParser(description="Copy KiCad's PTS810 model.")
    ap.add_argument("--kicad-3d", type=Path,
                    default=Path(os.environ.get("KICAD10_3DMODEL_DIR", "/usr/share/kicad/3dmodels")))
    ap.add_argument("--force", action="store_true", help="copy even if the model exists")
    args = ap.parse_args()
    dst = HERE / "3dmodels" / "CK_Switches.3dshapes" / "SW_CK_PTS810.step"
    if dst.exists() and not args.force:
        print("0 switch models written")
        return
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(args.kicad_3d / SOURCE, dst)
    print("1 switch models written")


if __name__ == "__main__":
    main()
