"""Read vendor STEP models (pip install cadquery-ocp).

* oriented_solids: a vendor file's solids turned to KiCad's axes, ready to be
  coloured and written with common.step.write
* read_coloured: a model of this library as [(shape, rgb), ...]
"""
from __future__ import annotations

from pathlib import Path

from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
from OCP.gp import gp_Trsf, gp_Vec
from OCP.IFSelect import IFSelect_RetDone
from OCP.Quantity import Quantity_Color
from OCP.STEPCAFControl import STEPCAFControl_Reader
from OCP.STEPControl import STEPControl_Reader
from OCP.TCollection import TCollection_ExtendedString
from OCP.TDF import TDF_ChildIterator, TDF_Label
from OCP.TDocStd import TDocStd_Document
from OCP.TopAbs import TopAbs_SHELL, TopAbs_SOLID
from OCP.TopExp import TopExp_Explorer
from OCP.TopLoc import TopLoc_Location
from OCP.XCAFDoc import XCAFDoc_ColorGen, XCAFDoc_ColorSurf, XCAFDoc_DocumentTool

AXES = {"+X": (1, 0, 0), "-X": (-1, 0, 0), "+Y": (0, 1, 0), "-Y": (0, -1, 0), "+Z": (0, 0, 1), "-Z": (0, 0, -1)}


def bbox(shapes) -> tuple:
    """(x0, y0, z0, x1, y1, z1) of a list of shapes."""
    b = Bnd_Box()
    for s in shapes:
        BRepBndLib.Add_s(s, b)
    lo, hi = b.CornerMin(), b.CornerMax()
    return lo.X(), lo.Y(), lo.Z(), hi.X(), hi.Y(), hi.Z()


def _moved(shape, trsf: gp_Trsf):
    return BRepBuilderAPI_Transform(shape, trsf, True).Shape()


def oriented_solids(path: Path, up: str, pin1: str, center_xy: bool = False) -> list:
    """[(solid, bbox), ...] with the file's `up` axis turned to +Z, its `pin1`
    direction to -X and the lowest point at Z = 0. Placements are baked into
    the geometry, so colours attach to plain shapes."""
    rd = STEPControl_Reader()
    if rd.ReadFile(str(path)) != IFSelect_RetDone:
        raise SystemExit(f"cannot read {path}")
    rd.TransferRoots()
    root = rd.OneShape()
    # some vendor files are surface models without solids: take their shells
    kind = TopAbs_SOLID if TopExp_Explorer(root, TopAbs_SOLID).More() else TopAbs_SHELL

    z = AXES[up]                                     # rows of the rotation matrix
    x = tuple(-c for c in AXES[pin1])
    y = (z[1] * x[2] - z[2] * x[1], z[2] * x[0] - z[0] * x[2], z[0] * x[1] - z[1] * x[0])
    rot = gp_Trsf()
    rot.SetValues(*x, 0, *y, 0, *z, 0)

    shapes, e = [], TopExp_Explorer(root, kind)
    while e.More():
        s = e.Current()
        shapes.append(_moved(s.Located(TopLoc_Location()), rot.Multiplied(s.Location().Transformation())))
        e.Next()
    x0, y0, z0, x1, y1, _ = bbox(shapes)
    lift = gp_Trsf()
    lift.SetTranslation(gp_Vec(-(x0 + x1) / 2 if center_xy else 0, -(y0 + y1) / 2 if center_xy else 0, -z0))
    shapes = [_moved(s, lift) for s in shapes]
    return [(s, bbox([s])) for s in shapes]


def read_coloured(path: Path) -> list:
    """[(shape, (r, g, b)), ...] for every part of a coloured STEP file."""
    doc = TDocStd_Document(TCollection_ExtendedString("XmlOcaf"))
    rd = STEPCAFControl_Reader()
    rd.SetColorMode(True)
    if rd.ReadFile(str(path)) != IFSelect_RetDone:
        raise SystemExit(f"cannot read {path}")
    rd.Transfer(doc)
    st = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main())
    ct = XCAFDoc_DocumentTool.ColorTool_s(doc.Main())
    out = []

    def colour(shape, inherited):
        c = Quantity_Color()
        for k in (XCAFDoc_ColorSurf, XCAFDoc_ColorGen):
            if ct.GetColor(shape, k, c):
                return c.Red(), c.Green(), c.Blue()
        return inherited

    def children(label):
        it = TDF_ChildIterator(label, False)
        while it.More():
            yield it.Value()
            it.Next()

    def walk(label, loc, col):
        shape = st.GetShape_s(label)
        col = colour(shape, col)
        if st.IsReference_s(label):
            ref = TDF_Label()
            st.GetReferredShape_s(label, ref)
            walk(ref, loc.Multiplied(st.GetLocation_s(label)), col)
        elif st.IsAssembly_s(label):
            for c in children(label):
                walk(c, loc, col)
        else:
            # a compound (lettering) carries its colour on the solids inside it
            solids, e = [], TopExp_Explorer(shape, TopAbs_SOLID)
            while e.More():
                solids.append(e.Current())
                e.Next()
            for part in solids or [shape]:
                out.append((_moved(part, loc.Transformation()), colour(part, col) or (0.6, 0.6, 0.6)))

    for label in children(st.Label()):
        if st.IsFree_s(label) and st.IsTopLevel(label):
            walk(label, TopLoc_Location(), None)
    return out
