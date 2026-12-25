"""STEP helpers for the 3D model builders (pip install cadquery-ocp)."""
from __future__ import annotations

from pathlib import Path

from OCP.BRepFilletAPI import BRepFilletAPI_MakeFillet
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.gp import gp_Pnt
from OCP.Interface import Interface_Static
from OCP.Quantity import Quantity_Color, Quantity_ColorRGBA, Quantity_TOC_RGB
from OCP.STEPCAFControl import STEPCAFControl_Writer
from OCP.STEPControl import STEPControl_AsIs
from OCP.TCollection import TCollection_ExtendedString
from OCP.TDocStd import TDocStd_Document
from OCP.TopAbs import TopAbs_EDGE
from OCP.TopExp import TopExp_Explorer
from OCP.TopLoc import TopLoc_Location
from OCP.TopoDS import TopoDS
from OCP.XCAFDoc import XCAFDoc_ColorSurf, XCAFDoc_DocumentTool


def box(x0, y0, z0, x1, y1, z1):
    return BRepPrimAPI_MakeBox(gp_Pnt(x0, y0, z0), gp_Pnt(x1, y1, z1)).Shape()


def rounded(shape, r):
    """shape with every edge filleted by r (unchanged if that fails)."""
    if r <= 1e-4:
        return shape
    try:
        fil = BRepFilletAPI_MakeFillet(shape)
        e = TopExp_Explorer(shape, TopAbs_EDGE)
        while e.More():
            fil.Add(r, TopoDS.Edge_s(e.Current()) if hasattr(TopoDS, "Edge_s") else TopoDS.Edge(e.Current()))
            e.Next()
        fil.Build()
        return fil.Shape() if fil.IsDone() else shape
    except Exception:
        return shape


def write(shapes, dst: Path, compact: bool = False, places: dict | None = None) -> None:
    """Write [(shape, (r, g, b)), ...] as one coloured STEP assembly.

    compact leaves out the curves repeated in surface coordinates: same shape, half the size.

    A fourth value is an opacity (alpha), for see-through parts.
    places: {index of a shape: [TopLoc_Location, ...]} repeats that shape without storing it again.
    """
    doc = TDocStd_Document(TCollection_ExtendedString("XmlOcaf"))
    st = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main())
    ct = XCAFDoc_DocumentTool.ColorTool_s(doc.Main())
    asm = st.NewShape()
    for i, (shp, rgb) in enumerate(shapes):
        lab = st.AddShape(shp, False)
        col = Quantity_Color(*rgb[:3], Quantity_TOC_RGB)
        if len(rgb) == 4:
            col = Quantity_ColorRGBA(col, rgb[3])
        ct.SetColor(lab, col, XCAFDoc_ColorSurf)
        for place in (places or {}).get(i, [TopLoc_Location()]):
            st.AddComponent(asm, lab, place)
    st.UpdateAssemblies()
    w = STEPCAFControl_Writer()                             # the first one resets the settings below
    Interface_Static.SetCVal_s("write.step.schema", "AP214IS")
    Interface_Static.SetIVal_s("write.surfacecurve.mode", 0 if compact else 1)
    w.SetColorMode(True)
    w.Transfer(doc, STEPControl_AsIs)
    dst.parent.mkdir(parents=True, exist_ok=True)
    w.Write(str(dst))
