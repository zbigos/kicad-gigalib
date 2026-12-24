"""3D models of SFP connectors and cages, from data/generated/models.json (pip install cadquery-ocp).

* from_vendor: the vendor's own model from vendor_step/, turned and moved to the footprint's origin
* cage: drawn where there is none. Plain shapes: overall size, port openings, pins and springs in the right place
"""
from __future__ import annotations

import json
from pathlib import Path

from OCP.BRep import BRep_Builder
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
from OCP.BRepGProp import BRepGProp
from OCP.GeomAbs import GeomAbs_Plane
from OCP.gp import gp_Trsf
from OCP.GProp import GProp_GProps
from OCP.TopAbs import TopAbs_FACE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS, TopoDS_Compound

from common.sfp import PORT_PITCH, WALLS
from common.step import box, write
from common.vendor_step import bbox, read_coloured

STEEL, SPRING, BLACK, GOLD = (0.72, 0.73, 0.75), (0.80, 0.81, 0.83), (0.09, 0.09, 0.10), (0.85, 0.68, 0.32)
WALL, FLOOR, TAIL = 0.25, 0.1, 2.05     # sheet, gap to the board, pins below the board (TE: 2.05)


def compound(shapes):
    out, b = TopoDS_Compound(), BRep_Builder()
    b.MakeCompound(out)
    for s in shapes:
        b.Add(out, s)
    return out


def cut(shape, *tools):
    for t in tools:
        shape = BRepAlgoAPI_Cut(shape, t).Shape()
    return shape


def cage(m: dict) -> list:
    """y is flipped: models have it pointing up."""
    x0, y0, x1, y1 = m["box"]
    h, pitch = m["height"], PORT_PITCH
    shell = box(x0, -y1, FLOOR, x1, -y0, h)
    for i in range(m["ports"]):
        a, b = y0 + WALLS / 2 + pitch * i + WALL, y0 + WALLS / 2 + pitch * (i + 1) - WALL
        # open in front, and at the bottom where the connector comes in
        shell = cut(shell, box(x0 - 1, -b, FLOOR + WALL, x1 - WALL, -a, h - WALL), box(-6, -b, -1, x1 - WALL, -a, 1))
    pins = [box(x - 0.3, -y - 0.13, -TAIL, x + 0.3, -y + 0.13, FLOOR + 0.6) for x, y, _ in m["pins"]]
    springs, s = [], m["spring"]
    near, far = m["edge"] - 5, m["edge"] - 1
    for k in range(3):                                      # on both sides
        z = 1.8 + 2.6 * k
        springs += [box(near, -y0, z, far, -y0 + s, z + 1.6), box(near, -y1 - s, z, far, -y1, z + 1.6)]
    for i in range(m["ports"]):                             # and on top
        for k in range(4):
            y = y0 + WALLS / 2 + pitch * i + 1.6 + 3.0 * k
            springs.append(box(near, -y - 2, h, far, -y, h + 0.6))
    return [(shell, STEEL), (compound(pins), STEEL), (compound(springs), SPRING)]


def from_vendor(path: Path, m: dict) -> list:
    """Amphenol's files have y pointing up, z towards the module and x to port n. They are one solid each."""
    solid = read_coloured(path)[0][0]
    x0, _, _, x1, y1, z1 = bbox([solid])
    if "ports" in m:                                        # front, top and middle are known
        shift = (m["box"][0] + z1, -PORT_PITCH * (m["ports"] - 1) / 2 + (x0 + x1) / 2, m["height"] - top(solid))
    else:                                                   # y = 0 is the board, the posts are at z = -3.71
        shift = (m["body_x"], 0, 0)
    t = gp_Trsf()
    t.SetValues(0, 0, -1, shift[0], -1, 0, 0, shift[1], 0, 1, 0, shift[2])
    solid = BRepBuilderAPI_Transform(solid, t, True).Shape()
    return [(solid, STEEL)] if "ports" in m else contacts(solid, m)


def top(solid) -> float:
    """Height of the biggest face that looks up: the outside of the cage's top, without the springs."""
    area: dict[float, float] = {}
    e = TopExp_Explorer(solid, TopAbs_FACE)
    while e.More():
        face = BRepAdaptor_Surface(TopoDS.Face(e.Current()))
        if face.GetType() == GeomAbs_Plane and abs(face.Plane().Axis().Direction().Y()) > 0.999:
            g = GProp_GProps()
            BRepGProp.SurfaceProperties_s(e.Current(), g)
            y = round(face.Plane().Location().Y(), 2)
            area[y] = area.get(y, 0) + g.Mass()
        e.Next()
    return max(sorted(area, key=lambda y: -area[y])[:2])    # inside and outside of the sheet


def contacts(solid, m: dict) -> list:
    """The faces of the contacts apart from the housing, to give them their colour: no wider than a contact, and in line
    with one."""
    rows = [-m[row] - 0.8 * i for row in ("pin1_y", "pin20_y") for i in range(10)]
    metal, plastic, e = [], [], TopExp_Explorer(solid, TopAbs_FACE)
    while e.More():
        _, y0, _, _, y1, _ = bbox([e.Current()])
        (metal if y1 - y0 < 0.32 and min(abs((y0 + y1) / 2 - r) for r in rows) < 0.16 else plastic).append(e.Current())
        e.Next()
    return [(compound(plastic), BLACK), (compound(metal), GOLD)]


def build_all(folder: Path, force: bool) -> None:
    lib = next((folder / "footprints").glob("*.pretty")).stem
    n = 0
    for name, m in json.loads((folder / "data" / "generated" / "models.json").read_text(encoding="utf-8")).items():
        dst = folder / "3dmodels" / f"{lib}.3dshapes" / f"{name}.step"
        if force or not dst.exists():
            write(from_vendor(folder / "vendor_step" / m["step"], m) if m["step"] else cage(m), dst, compact=True)
            n += 1
    print(f"{n} models written")
