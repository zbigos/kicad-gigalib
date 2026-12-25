#!/usr/bin/env python3
"""Make the blank choke models: Wuerth's own models without the sample lettering
("Marking", "Z-Code", "WE", dots) engraved in their tops, with a pin 1 dot on the
series that really have one, and with silver terminals where the original paints them
in the body colour. mark_models.py prints a part's real marking on them.

The results are modified models, provided originally by Wuerth Elektronik eiSos; their
licence allows sharing those if it is said, so the file names end in _modified, the STEP
products are named accordingly and NOTICE.md lies next to them. The originals aren't committed.

    pip install cadquery-ocp
    python parts/common_mode_chokes/wurth/make_models.py            # missing models only
    python parts/common_mode_chokes/wurth/make_models.py --force    # all
"""
from __future__ import annotations

import argparse
import sys
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[2]), str(HERE)]
import fetch_models  # noqa: E402
from common.face_models import dot, explore, fill_top, read, write  # noqa: E402
from common.vendor_step import bbox  # noqa: E402
from OCP.BRepAdaptor import BRepAdaptor_Surface  # noqa: E402
from OCP.GeomAbs import GeomAbs_Cylinder, GeomAbs_Plane  # noqa: E402
from OCP.TopAbs import TopAbs_FACE  # noqa: E402
from OCP.TopoDS import TopoDS  # noqa: E402

MODELS = HERE / "3dmodels" / "Wurth_Chokes.3dshapes"
PACKAGES = tomllib.loads((HERE / "data" / "packages.toml").read_text(encoding="utf-8"))["packages"]
INK = (0.86, 0.86, 0.84)
SILVER = (0.75, 0.75, 0.75)      # as the pads of WE-CNSW-1812
CREDIT = "modified by gigalib, original by Wuerth Elektronik eiSos"


def silver_terminals(part: tuple, pads: list) -> tuple:
    """Paint the terminals at the pads silver: a solid centred on a pad as a whole, else the
    upright round pins of a solid there (their walls and the flat ends on the board)."""
    shape, own, colours = part
    spots = [(x, -y) for _, x, y in pads]        # pads have y down, the model y up

    def at_pad(x: float, y: float) -> bool:
        return any(abs(x - px) < 0.2 and abs(y - py) < 0.2 for px, py in spots)

    b = bbox([shape])
    if at_pad((b[0] + b[3]) / 2, (b[1] + b[4]) / 2):
        return shape, SILVER, {}
    painted = dict(colours)
    for i, f in enumerate(explore(shape, TopAbs_FACE)):
        surface = BRepAdaptor_Surface(TopoDS.Face(f))
        b = bbox([f])
        upright = surface.GetType() == GeomAbs_Cylinder and abs(surface.Cylinder().Axis().Direction().Z()) > 0.99
        end = surface.GetType() == GeomAbs_Plane and abs(b[2]) < 0.01 and abs(b[5]) < 0.01
        if (upright or end) and at_pad((b[0] + b[3]) / 2, (b[1] + b[4]) / 2):
            painted[i] = SILVER
    return shape, own, painted


def blank(package: str) -> Path:
    """The blank model of a package, made if it isn't there."""
    k = PACKAGES[package]
    dst = MODELS / k["model"]
    if not dst.exists():
        src = MODELS / k["source"]
        if not src.exists():
            fetch_models.main()
        parts = read(src)
        if "top" in k:
            parts = [fill_top(p, k["top"], k["lettering"]) for p in parts]
        if k.get("silver_terminals"):
            parts = [silver_terminals(p, k["pads"]) for p in parts]
        if "dot" in k:
            x, y, d = k["dot"]
            parts.append(dot(x, y, k["top"], d, INK))
        write(parts, dst, f"{dst.stem}: {CREDIT}")
    return dst


def main() -> None:
    ap = argparse.ArgumentParser(description="Make the blank Wuerth choke models.")
    ap.add_argument("--force", action="store_true", help="rebuild models that already exist")
    if ap.parse_args().force:
        for k in PACKAGES.values():
            (MODELS / k["model"]).unlink(missing_ok=True)
    for name in PACKAGES:
        print(blank(name).name)


if __name__ == "__main__":
    main()
