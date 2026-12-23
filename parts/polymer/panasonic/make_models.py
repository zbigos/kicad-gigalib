#!/usr/bin/env python3
"""Build the POSCAP and SP-Cap 3D models from Panasonic's own STEP files, and
their solder models.

vendor_step/<family>/<case>.stp is turned to KiCad's axes with the anode at -X,
and coloured, because Panasonic's files are plain grey: dark molded body, tin
terminals, and a light bar at the anode end. Run generate.py first; it writes
data/generated/solder.json.

    pip install cadquery-ocp
    python parts/polymer/panasonic/make_models.py            # missing models only
    python parts/polymer/panasonic/make_models.py --force
"""
from __future__ import annotations

import argparse
import sys
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[2]), str(HERE)]
import generate  # noqa: E402
from common.solder import build_all  # noqa: E402
from common.step import box, write  # noqa: E402
from common.vendor_step import oriented_solids  # noqa: E402

BODY = (0.10, 0.10, 0.11)
TIN = (0.82, 0.82, 0.84)
MARK = (0.80, 0.80, 0.78)

# How each Panasonic file is oriented: (up axis, direction of the anode).
# The POSCAP bodies are symmetric except D15S (shorter anode foot at +Z), so
# for the others the anode end is our choice; the files carry no marking.
ORIENT = {
    "poscap": {"B1S": ("+Y", "+Z"), "B2": ("+Y", "+Z"), "D15S": ("+Y", "+Z"), "B2S": ("-Y", "+Z"),
               "D2E": ("-Y", "+Z"), "D3L": ("-Y", "+Z"), "D4": ("-Y", "+Z"), "D2": ("-Y", "+Z"),
               "D15": ("-Y", "+Z"), "D2S": ("+Y", "-X")},
    "spcap": {},                                     # all ("+Z", "-X")
}


def model_file(fam: str, pid: str) -> Path:
    lib = f"Panasonic_{generate.FAMILIES[fam]['name']}"
    return HERE / "3dmodels" / f"{lib}.3dshapes" / f"{generate.footprint_name(fam, pid)}.step"


def build(src: Path, up: str, anode: str, length: float, outline: float) -> list:
    solids = oriented_solids(src, up, anode, center_xy=True)
    body = max(solids, key=lambda sb: (sb[1][3] - sb[1][0]) * (sb[1][4] - sb[1][1]) * (sb[1][5] - sb[1][2]))
    top = max(b[5] for _, b in solids)
    x0, y0, _, x1, y1, _ = body[1]
    if abs((x1 - x0) - outline) > 0.02:
        raise SystemExit(f"{src.name}: body is {x1 - x0:.2f} mm long, the footprint draws {outline}")
    xb, w = x0 + 0.12 * (x1 - x0), y1 - y0
    bar = box(xb, y0 + 0.12 * w, top, xb + max(0.25, 0.08 * length), y1 - 0.12 * w, top + 0.012)
    return [(body[0], BODY)] + [(sb[0], TIN) for sb in solids if sb is not body] + [(bar, MARK)]


def main() -> None:
    ap = argparse.ArgumentParser(description="Build the POSCAP and SP-Cap 3D models.")
    ap.add_argument("--force", action="store_true", help="rebuild models that already exist")
    args = ap.parse_args()
    n = 0
    for fam, F in generate.FAMILIES.items():
        packages, rows = generate.load(fam)
        models = tomllib.loads((HERE / "data" / fam / "models.toml").read_text())["models"]
        for pid in sorted({r[F["pkg_col"]] for r, _ in rows}):
            dst = model_file(fam, pid)
            if dst.exists() and not args.force:
                continue
            src = models[pid]["src"]
            up, anode = ORIENT[fam].get(src, ("+Z", "-X"))
            d = generate.pkg_geom(packages[pid])
            write(build(HERE / "vendor_step" / fam / f"{src}.stp", up, anode, d["L"], d["outline"]), dst)
            n += 1
    k = build_all(HERE / "data" / "generated" / "solder.json", HERE / "3dmodels", args.force)
    print(f"{n} chip models, {k} solder models written")


if __name__ == "__main__":
    main()
