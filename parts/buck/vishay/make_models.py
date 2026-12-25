#!/usr/bin/env python3
"""Draw the 3D models of the PowerPAK packages (cadquery-ocp). Existing files are kept without --force.

The terminals are drawn where the land pattern is, cut back to the body: the underside copper of the part.
"""
import importlib.util
import sys

from generate import FPLIB, HERE, footprint_name, load, pads_of  # also puts the repository on the path

from common.step import write

spec = importlib.util.spec_from_file_location("tim", HERE.parents[1] / "ldo/ti/make_models.py")
tim = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tim)

H = 0.2             # terminal thickness, A2 of the package drawings
INSET = 0.02        # keeps terminal faces off the body's side faces


def main() -> None:
    """Write one STEP file per package."""
    n = 0
    for package, p in load("land").items():
        dst = HERE / "3dmodels" / f"{FPLIB}.3dshapes" / f"{footprint_name(package)}.step"
        if dst.exists() and "--force" not in sys.argv:
            continue
        bx, by = p["body"]
        body = [-bx / 2, bx / 2, -by / 2, by / 2]
        shapes = tim.build({"body": body, "z": [0.02, p["height"]], "lead_w": 0.25, "foot": 0.4, "side": H}, [])
        for _, rects in pads_of(p):
            for x0, y0, x1, y1 in rects:
                x0, x1 = max(x0, body[0] + INSET), min(x1, body[1] - INSET)
                y0, y1 = max(y0, body[2] + INSET), min(y1, body[3] - INSET)
                shapes.append((tim.box(x0, y0, 0.0, x1, y1, H), tim.TIN))
        write(shapes, dst)
        n += 1
    print(f"{n} models written")


if __name__ == "__main__":
    main()
