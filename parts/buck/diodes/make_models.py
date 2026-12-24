#!/usr/bin/env python3
"""Draw the 3D model of V-DFN3020-13 (Type A) from its outline drawing (cadquery-ocp). Its terminals differ
in size, so they are listed here. Existing files are kept without --force."""
import importlib.util
import sys

from generate import FPLIB, HERE, load  # also puts the repository on the path

from common.step import write

spec = importlib.util.spec_from_file_location("tim", HERE.parents[1] / "ldo/ti/make_models.py")
tim = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tim)

H = 0.203                                   # A3, terminal height
# footprint coordinates (x0, y0, x1, y1), outline drawing on p. 28 of the datasheet
TERMINALS = [(s * 0.6, y - 0.1, s * 1.0, y + 0.1) for s in (-1, 1) for y in (0.375, 0.825, 1.275)]   # b x L
TERMINALS.append((-0.15, -1.5, 0.15, 0.025))                                                          # SW, b3 x Lb
for s in (-1, 1):                                    # VIN and GND: La = 0.6 wide, three b2 = 0.25 tabs reach the edge
    TERMINALS.append((s * 0.4, -1.375, s * 0.9, 0.025))
    TERMINALS += [(s * 0.9, y - 0.125, s * 1.0, y + 0.125) for y in (-1.25, -0.675, -0.1)]


def main() -> None:
    p = load()["packages"]["V-DFN3020-13_A"]
    dst = HERE / "3dmodels" / f"{FPLIB}.3dshapes" / f"{p['name']}.step"
    if dst.exists() and "--force" not in sys.argv:
        return
    shapes = tim.build({"body": [-1.0, 1.0, -1.5, 1.5], "z": p["z"], "lead_w": 0.2, "foot": 0.4, "side": H}, [])
    for x0, y0, x1, y1 in TERMINALS:
        shapes.append((tim.box(x0, y0, 0.0, x1, y1, H), tim.TIN))
    write(shapes, dst)
    print("1 model written")


if __name__ == "__main__":
    main()
