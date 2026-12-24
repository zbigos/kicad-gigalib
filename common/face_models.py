"""Models whose faces have colours of their own, as many vendor STEP files have: read
them, fill in engraved lettering, write them back (pip install cadquery-ocp).

A part is (solid, (r, g, b), {number of the face in the solid: (r, g, b)}).
"""
from __future__ import annotations

from pathlib import Path

from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse
from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
from OCP.IFSelect import IFSelect_RetDone
from OCP.Interface import Interface_Static
from OCP.Quantity import Quantity_Color, Quantity_TOC_RGB
from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain
from OCP.STEPCAFControl import STEPCAFControl_Reader, STEPCAFControl_Writer
from OCP.STEPControl import STEPControl_AsIs
from OCP.TCollection import TCollection_ExtendedString
from OCP.TDataStd import TDataStd_Name
from OCP.TDF import TDF_ChildIterator, TDF_Label
from OCP.TDocStd import TDocStd_Document
from OCP.TopAbs import TopAbs_FACE, TopAbs_SOLID
from OCP.TopExp import TopExp_Explorer
from OCP.TopLoc import TopLoc_Location
from OCP.XCAFDoc import XCAFDoc_ColorGen, XCAFDoc_ColorSurf, XCAFDoc_DocumentTool

from common.marking import THICK
from common.vendor_step import bbox

GREY = (0.6, 0.6, 0.6)


def explore(shape, kind) -> list:
    out, e = [], TopExp_Explorer(shape, kind)
    while e.More():
        out.append(e.Current())
        e.Next()
    return out


def read(path: Path) -> list[tuple]:
    """The solids of a STEP file with their colours, placed as in the file."""
    doc = TDocStd_Document(TCollection_ExtendedString("XmlOcaf"))
    rd = STEPCAFControl_Reader()
    rd.SetColorMode(True)
    if rd.ReadFile(str(path)) != IFSelect_RetDone:
        raise SystemExit(f"cannot read {path}")
    rd.Transfer(doc)
    st, ct = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main()), XCAFDoc_DocumentTool.ColorTool_s(doc.Main())
    out = []

    def colour(shape, inherited):
        c = Quantity_Color()
        for kind in (XCAFDoc_ColorSurf, XCAFDoc_ColorGen):
            if ct.GetColor(shape, kind, c):
                return c.Red(), c.Green(), c.Blue()
        return inherited

    def children(label):
        it = TDF_ChildIterator(label, False)
        while it.More():
            yield it.Value()
            it.Next()

    def walk(label, loc, rgb):
        shape = st.GetShape_s(label)
        rgb = colour(shape, rgb)
        if st.IsReference_s(label):
            ref = TDF_Label()
            st.GetReferredShape_s(label, ref)
            walk(ref, loc.Multiplied(st.GetLocation_s(label)), rgb)
        elif st.IsAssembly_s(label):
            for c in children(label):
                walk(c, loc, rgb)
        else:
            for solid in explore(shape, TopAbs_SOLID) or [shape]:
                own = colour(solid, rgb) or GREY
                faces = {i: colour(f, own) for i, f in enumerate(explore(solid, TopAbs_FACE))}
                moved = BRepBuilderAPI_Transform(solid, loc.Transformation(), True).Shape()      # keeps the order of the faces
                out.append((moved, own, {i: c for i, c in faces.items() if c != own}))

    for label in children(st.Label()):
        if st.IsFree_s(label) and st.IsTopLevel(label):
            walk(label, TopLoc_Location(), None)
    return out


def fill_top(part: tuple, top: float, area: list, depth: float = 0.02) -> tuple:
    """Fill the pockets less than `depth` deep in the flat top at height `top`, inside area (x0, y0, x1, y1).
    Colours follow the faces; what was filled takes the colour of the top around it."""
    shape, own, colours = part
    x0, y0, x1, y1 = area
    b = bbox([shape])
    if b[5] < top - 0.02 or b[0] > x0 or b[1] > y0 or b[3] < x1 or b[4] < y1:      # not the part with the lettering
        return part
    old = explore(shape, TopAbs_FACE)
    plug = BRepPrimAPI_MakeBox(gp_Pnt(x0, y0, top - depth), gp_Pnt(x1, y1, top)).Shape()
    fuse = BRepAlgoAPI_Fuse(shape, plug)
    unify = ShapeUpgrade_UnifySameDomain(fuse.Shape(), True, True, False)
    unify.Build()
    solids = explore(unify.Shape(), TopAbs_SOLID)
    if len(solids) != 1:
        raise SystemExit(f"filling the lettering gave {len(solids)} solids")

    def is_pocket(f) -> bool:
        b = bbox([f])
        return b[2] > top - depth and b[5] < top + 0.002 and x0 <= b[0] and b[3] <= x1 and y0 <= b[1] and b[4] <= y1

    follow = {}
    for i, f in enumerate(old):
        if is_pocket(f):
            continue
        for g in list(fuse.Modified(f)) or ([] if fuse.IsDeleted(f) else [f]):
            for h in list(unify.History().Modified(g)) or [g]:
                follow.setdefault(h, colours.get(i, own))
    # the lettering sat in one of the top's fields: the smallest one around it
    around = []
    for i, f in enumerate(old):
        b = bbox([f])
        if abs(b[5] - top) < 0.008 and b[2] > top - 0.008 and b[0] < x0 and b[1] < y0 and b[3] > x1 and b[4] > y1:
            around.append(((b[3] - b[0]) * (b[4] - b[1]), colours.get(i, own)))
    field = min(around, default=(0, own))[1]
    result = {}
    for i, f in enumerate(explore(solids[0], TopAbs_FACE)):
        c = field if is_pocket(f) else next((c for g, c in follow.items() if g.IsSame(f)), field)
        if c != own:
            result[i] = c
    return solids[0], own, result


def dot(x: float, y: float, z: float, d: float, rgb: tuple) -> tuple:
    """A printed dot of diameter d on a top at height z."""
    ax = gp_Ax2(gp_Pnt(x, y, z - 0.002), gp_Dir(0, 0, 1))
    return BRepPrimAPI_MakeCylinder(ax, d / 2, THICK + 0.002).Shape(), rgb, {}


def write(parts: list[tuple], dst: Path, name: str) -> None:
    """Write the parts as one STEP assembly called `name`."""
    doc = TDocStd_Document(TCollection_ExtendedString("XmlOcaf"))
    st, ct = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main()), XCAFDoc_DocumentTool.ColorTool_s(doc.Main())
    colour = lambda rgb: Quantity_Color(*rgb, Quantity_TOC_RGB)      # noqa: E731
    asm = st.NewShape()
    for solid, own, faces in parts:
        label = st.AddShape(solid, False)
        ct.SetColor(label, colour(own), XCAFDoc_ColorSurf)
        for i, f in enumerate(explore(solid, TopAbs_FACE)):
            if i in faces:
                ct.SetColor(st.AddSubShape(label, f), colour(faces[i]), XCAFDoc_ColorSurf)
        st.AddComponent(asm, label, TopLoc_Location())
    st.UpdateAssemblies()
    TDataStd_Name.Set_s(asm, TCollection_ExtendedString(name))
    Interface_Static.SetCVal_s("write.step.schema", "AP214IS")
    Interface_Static.SetIVal_s("write.surfacecurve.mode", 0)
    w = STEPCAFControl_Writer()
    w.SetColorMode(True)
    w.SetNameMode(True)
    w.Transfer(doc, STEPControl_AsIs)
    dst.parent.mkdir(parents=True, exist_ok=True)
    w.Write(str(dst))
