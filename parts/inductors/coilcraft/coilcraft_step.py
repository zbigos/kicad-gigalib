"""Coilcraft's own 3D models, out of their Altium library: read one, take the printing off, and print something else.

Solids keep a colour per face (pip install cadquery-ocp shapely olefile).
"""
from __future__ import annotations

import math
import re
import sys
import zlib
from pathlib import Path

from OCP.Bnd import Bnd_Box
from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepBuilderAPI import (BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon, BRepBuilderAPI_MakeSolid,
                                BRepBuilderAPI_Sewing, BRepBuilderAPI_Transform)
from OCP.BRepGProp import BRepGProp
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder, BRepPrimAPI_MakeRevol
from OCP.GeomAbs import GeomAbs_Cylinder, GeomAbs_Plane
from OCP.gp import gp_Ax1, gp_Ax2, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec
from OCP.GProp import GProp_GProps
from OCP.IFSelect import IFSelect_RetDone
from OCP.Interface import Interface_Static
from OCP.Quantity import Quantity_Color, Quantity_TOC_RGB
from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain
from OCP.STEPCAFControl import STEPCAFControl_Reader, STEPCAFControl_Writer
from OCP.STEPControl import STEPControl_AsIs
from OCP.TCollection import TCollection_ExtendedString
from OCP.TDF import TDF_ChildIterator, TDF_Label
from OCP.TDocStd import TDocStd_Document
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE, TopAbs_FORWARD, TopAbs_SHELL, TopAbs_SOLID
from OCP.TopExp import TopExp_Explorer
from OCP.TopLoc import TopLoc_Location
from OCP.TopoDS import TopoDS
from OCP.XCAFDoc import XCAFDoc_ColorGen, XCAFDoc_ColorSurf, XCAFDoc_DocumentTool
from shapely import affinity
from shapely.geometry import Polygon
from shapely.geometry import box as shapely_box
from shapely.ops import unary_union
from shapely.prepared import prep

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from common.marking import pixels, text_solid  # noqa: E402
from common.step import box  # noqa: E402

BODY, TIN = (0.19, 0.19, 0.19), (0.80, 0.80, 0.80)
COPPER, INK = (0.72, 0.45, 0.20), (0.90, 0.90, 0.90)
# COIL is a shade of its own, so that it can be found again
COIL, COVER = (0.73, 0.45, 0.20), (0.45, 0.42, 0.39)
SKIN = 0.16          # mm: printing is raised or cut by less than this
INNER = 0.73         # inner over outer radius of a coil, from a model of SER3018H with the wire drawn
RHO = 1.72e-5        # ohm mm, copper


def altium_models(lib: Path) -> dict[str, bytes]:
    """{name: STEP file} of every model inside an Altium .PcbLib."""
    import olefile
    ole = olefile.OleFileIO(str(lib))
    data, out, pos = ole.openstream("Library/Models/Data").read(), {}, 0
    for i in range(int.from_bytes(ole.openstream("Library/Models/Header").read()[:4], "little")):
        size = int.from_bytes(data[pos:pos + 4], "little")
        name = re.search(r"\|NAME=([^|\0]*)", data[pos + 4:pos + 4 + size].decode("latin-1"))[1].strip()
        out.setdefault(name.upper(), zlib.decompress(ole.openstream(f"Library/Models/{i}").read()))
        pos += 4 + size
    return out


def bbox(shapes) -> tuple:
    """(x0, y0, z0, x1, y1, z1), exact; the quick one is up to 0.5 mm too big round splines."""
    b = Bnd_Box()
    for s in shapes:
        BRepBndLib.AddOptimal_s(s, b, False, False)
    lo, hi = b.CornerMin(), b.CornerMax()
    return lo.X(), lo.Y(), lo.Z(), hi.X(), hi.Y(), hi.Z()


def explore(shape, kind) -> list:
    out, e = [], TopExp_Explorer(shape, kind)
    while e.More():
        out.append(e.Current())
        e.Next()
    return out


def as_solids(shape) -> tuple[list, list]:
    """Solids of a file that has only loose surfaces, and what each of its faces became."""
    sew = BRepBuilderAPI_Sewing(1e-3)
    faces = explore(shape, TopAbs_FACE)
    for f in faces:
        sew.Add(f)
    sew.Perform()
    solids = []
    for shell in explore(sew.SewedShape(), TopAbs_SHELL):
        mk = BRepBuilderAPI_MakeSolid(TopoDS.Shell(shell) if hasattr(TopoDS, "Shell") else TopoDS.Shell_s(shell))
        solid = mk.Solid()
        g = GProp_GProps()
        BRepGProp.VolumeProperties_s(solid, g)
        solids.append(solid.Reversed() if g.Mass() < 0 else solid)
    return solids, [(f, sew.Modified(f)) for f in faces]


def read(path: Path) -> list:
    """[(solid, [(face, (r, g, b) or None), ...]), ...]; a face without a colour gets its solid's."""
    doc = TDocStd_Document(TCollection_ExtendedString("XmlOcaf"))
    rd = STEPCAFControl_Reader()
    rd.SetColorMode(True)
    if rd.ReadFile(str(path)) != IFSelect_RetDone:
        raise SystemExit(f"cannot read {path}")
    rd.Transfer(doc)
    shapes, colours = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main()), XCAFDoc_DocumentTool.ColorTool_s(doc.Main())

    def colour(shape):
        c = Quantity_Color()
        for kind in (XCAFDoc_ColorSurf, XCAFDoc_ColorGen):
            if colours.GetColor(shape, kind, c):
                return round(c.Red(), 3), round(c.Green(), 3), round(c.Blue(), 3)
        return None

    def below(label):
        it = TDF_ChildIterator(label, False)
        while it.More():
            yield it.Value()
            it.Next()

    out = []

    def walk(label, place, rgb):
        shape = shapes.GetShape_s(label)
        rgb = colour(shape) or rgb
        if shapes.IsReference_s(label):
            real = TDF_Label()
            shapes.GetReferredShape_s(label, real)
            walk(real, place.Multiplied(shapes.GetLocation_s(label)), rgb)
        elif shapes.IsAssembly_s(label):
            for part in below(label):
                walk(part, place, rgb)
        else:
            solids, sewn = explore(shape, TopAbs_SOLID), []
            if not solids:
                solids, sewn = as_solids(shape)
            for s in solids:
                own = colour(s) or rgb
                mk = BRepBuilderAPI_Transform(s, place.Transformation(), True)
                out.append((mk.Shape(), [
                    (mk.ModifiedShape(f), colour(next((old for old, new in sewn if f.IsSame(new)), f)) or own)
                    for f in explore(s, TopAbs_FACE)]))

    for label in below(shapes.Label()):
        if shapes.IsFree_s(label) and shapes.IsTopLevel(label):
            walk(label, TopLoc_Location(), None)
    return out


def write(solids: list, dst: Path) -> None:
    """Write [(solid, [(face, colour), ...]), ...]."""
    doc = TDocStd_Document(TCollection_ExtendedString("XmlOcaf"))
    shapes, colours = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main()), XCAFDoc_DocumentTool.ColorTool_s(doc.Main())
    top = shapes.NewShape()
    for solid, faces in solids:
        cols = [c for _, c in faces]
        rgb = max(set(cols), key=cols.count)
        label = shapes.AddShape(solid, False)
        colours.SetColor(label, Quantity_Color(*rgb, Quantity_TOC_RGB), XCAFDoc_ColorSurf)
        for face, c in faces:
            if c != rgb:
                sub = shapes.AddSubShape(label, face)
                colours.SetColor(sub, Quantity_Color(*c, Quantity_TOC_RGB), XCAFDoc_ColorSurf)
        shapes.AddComponent(top, label, TopLoc_Location())
    shapes.UpdateAssemblies()
    Interface_Static.SetCVal_s("write.step.schema", "AP214IS")
    Interface_Static.SetIVal_s("write.surfacecurve.mode", 0)
    w = STEPCAFControl_Writer()
    w.SetColorMode(True)
    w.Transfer(doc, STEPControl_AsIs)
    dst.parent.mkdir(parents=True, exist_ok=True)
    w.Write(str(dst))


def surface(face) -> BRepAdaptor_Surface:
    return BRepAdaptor_Surface(TopoDS.Face(face) if hasattr(TopoDS, "Face") else TopoDS.Face_s(face))


def area(face) -> float:
    g = GProp_GProps()
    BRepGProp.SurfaceProperties_s(face, g)
    return g.Mass()


def material(rgb) -> tuple:
    """The library's colour for one of Coilcraft's."""
    if rgb is None or rgb == (0.591, 0.638, 0.855):             # SolidWorks' default: not painted
        return COPPER
    if min(rgb) > 0.9:
        return BODY                                             # white printing
    if min(rgb) > 0.5:
        return TIN
    if min(rgb) > 0.25:
        return COVER
    return COPPER if rgb[0] > 2 * rgb[2] else BODY


def level(face, axis: int) -> float | None:
    """Where a flat face square to this axis sits on it. Some files have splines for flat faces."""
    b = bbox([face])
    return (b[axis] + b[axis + 3]) / 2 if b[axis + 3] - b[axis] < 4e-3 else None


def cut_off(solid, faces: list, tool, fresh) -> tuple:
    """solid less tool; faces that the cut makes get the colour `fresh`."""
    cut = BRepAlgoAPI_Cut(solid, tool)
    left = []
    for f, rgb in faces:
        if not cut.IsDeleted(f):
            left += [(n, rgb) for n in cut.Modified(f)] or [(f, rgb)]
    return cut.Shape(), [(f, next((c for g, c in left if f.IsSame(g)), fresh))
                         for f in explore(cut.Shape(), TopAbs_FACE)]


def erase(solid, faces: list, whole: tuple) -> tuple:
    """Take the printing off the top and the sides. It is many small faces in one plane, or raised or cut by a
    few hundredths: the skin that holds it is sliced off, which leaves one clean face."""
    for axis, sign in ((2, 1), (1, -1), (1, 1), (0, -1), (0, 1)):
        limit = sign * whole[axis + (3 if sign > 0 else 0)]
        near = [(sign * at, f, rgb) for f, rgb in faces
                if (at := level(f, axis)) is not None and sign * at > limit - SKIN]
        if len(near) < (5 if axis == 2 else 12):                # no printing
            continue
        size = {}
        for _, f, rgb in near:
            size[rgb] = size.get(rgb, 0) + area(f)
        ground = max(size, key=size.get)
        lo, hi = [v - 5 for v in whole[:3]], [v + 5 for v in whole[3:]]
        (lo if sign > 0 else hi)[axis] = sign * (min(n[0] for n in near) - 0.002)
        solid, faces = cut_off(solid, faces, box(*lo, *hi), ground)
    return solid, faces


def merge(solid, faces: list) -> tuple:
    """Join faces of one plane and one colour."""
    seen, keep = {}, []
    for f, rgb in faces:
        for e in explore(f, TopAbs_EDGE):
            met = seen.setdefault(hash(e), [])
            keep += [e for other, c in met if c != rgb and other.IsSame(e)]
            met.append((e, rgb))
    mk = ShapeUpgrade_UnifySameDomain(solid, True, True, False)
    for e in keep:
        mk.KeepShape(e)
    mk.Build()
    new, colour = explore(mk.Shape(), TopAbs_FACE), {}
    for f, rgb in faces:
        for n in list(mk.History().Modified(f)) or [f]:
            for i, g in enumerate(new):
                if g.IsSame(n):
                    colour.setdefault(i, rgb)
    if len(colour) != len(new):
        raise SystemExit(f"{len(new) - len(colour)} faces lost their colour")
    return mk.Shape(), [(f, colour[i]) for i, f in enumerate(new)]


def paint(solids: list, like: list) -> list:
    """Give every face the colour of the face in the same place of another model."""
    known = [(bbox([f]), c) for _, faces in like for f, c in faces]

    def colour(face):
        b = bbox([face])
        d, c = min((max(abs(p - q) for p, q in zip(a, b)), i) for i, (a, _) in enumerate(known))
        return known[c][1] if d < 0.3 else None
    return [(s, [(f, colour(f)) for f, _ in faces]) for s, faces in solids]


def clean(solids: list, turn: int, board: float | None = None, drop: float = 0.0,
          leads: tuple = ()) -> list:
    """Coilcraft's model upright (their files are Y-up), turned by `turn` degrees about Z, centred and on the board
    (through hole: `board` is its height in the file), in the library's colours and without the printing.
    leads: rectangles (x0, y0, x1, y1), what lies over them is a lead."""
    rot = {0: ((1, 0, 0), (0, 0, -1)), 90: ((0, 0, 1), (1, 0, 0)), 180: ((-1, 0, 0), (0, 0, 1)),
           270: ((0, 0, -1), (-1, 0, 0))}[turn]
    move = gp_Trsf()
    move.SetValues(*rot[0], 0, *rot[1], 0, 0, 1, 0, 0)
    x0, y0, z0, x1, y1, z1 = bbox([BRepBuilderAPI_Transform(s, move, True).Shape() for s, _ in solids])
    lift = -z0 - drop if board is None else -board
    shift = gp_Trsf()
    shift.SetTranslation(gp_Vec(-(x0 + x1) / 2, -(y0 + y1) / 2, lift))
    move = shift.Multiplied(move)
    top = z1 + lift
    whole = ((x0 - x1) / 2, (y0 - y1) / 2, z0 + lift, (x1 - x0) / 2, (y1 - y0) / 2, z1 + lift)
    out = []
    for solid, faces in solids:
        mk = BRepBuilderAPI_Transform(solid, move, True)
        painted = [(mk.ModifiedShape(f), material(rgb)) for f, rgb in faces]
        if board is not None:                                           # pins, not painted in every file
            painted = [(f, TIN if bbox([f])[5] < 0.05 and bbox([f])[2] < -0.5 else rgb) for f, rgb in painted]
        for i, (f, _) in enumerate(painted if leads else []):
            b = bbox([f])
            over = any(b[0] > x0 and b[1] > y0 and b[3] < x1 and b[4] < y1 for x0, y0, x1, y1 in leads)
            if over and b[5] < top - 1:
                painted[i] = f, TIN
        out.append(merge(*erase(mk.Shape(), painted, whole)))
    return out


# ------------------------------------------------------------------ coil --
def find_coil(solids: list) -> tuple:
    """(centre of its bottom, axis, radius, length) of the plain cylinder Coilcraft draws for the winding."""
    found = {}
    for _, faces in solids:
        for f, _ in faces:
            s = surface(f)
            if s.GetType() == GeomAbs_Cylinder and f.Orientation() == TopAbs_FORWARD:
                c = s.Cylinder()
                d = c.Axis().Direction()
                axis = max(range(3), key=lambda i: abs((d.X(), d.Y(), d.Z())[i]))
                p = c.Axis().Location()
                found.setdefault((round(c.Radius(), 2), axis), []).append(((p.X(), p.Y(), p.Z()), bbox([f])))
    (radius, axis), faces = max(found.items())
    lo, hi = min(b[axis] for _, b in faces), max(b[axis + 3] for _, b in faces)
    centre = list(faces[0][0])
    centre[axis] = lo
    return tuple(centre), axis, radius, hi - lo


def frame(coil: tuple) -> gp_Ax2:
    centre, axis, _, _ = coil
    return gp_Ax2(gp_Pnt(*centre), gp_Dir(*[int(i == axis) for i in range(3)]))


def make_room(solids: list, coil: tuple) -> list:
    """Cut out the ring where the winding goes."""
    _, _, r, length = coil
    ring = BRepAlgoAPI_Cut(BRepPrimAPI_MakeCylinder(frame(coil), r + 0.01, length).Shape(),
                           BRepPrimAPI_MakeCylinder(frame(coil), INNER * r - 0.05, length).Shape()).Shape()
    out = []
    for solid, faces in solids:
        rest, faces = cut_off(solid, faces, ring, BODY)
        for part in explore(rest, TopAbs_SOLID):
            own = explore(part, TopAbs_FACE)
            out.append((part, [(f, c) for f, c in faces if any(f.IsSame(g) for g in own)]))
    return out


def turns(coil: tuple, dcr: float) -> int:
    """How many turns of flat wire, wound on edge and filling the space, have this resistance (mOhm)."""
    _, _, r, length = coil
    return max(2, round(math.sqrt(dcr / 1000 * (1 - INNER) * r * length / (RHO * math.pi * (1 + INNER) * r))))


def winding(coil: tuple, n: int) -> tuple:
    """n turns of flat wire on edge, as one body with a groove between the turns."""
    _, _, r, length = coil
    ax = frame(coil)
    o, x, z = ax.Location(), gp_Vec(ax.XDirection()), gp_Vec(ax.Direction())
    pitch, inner, groove = length / n, INNER * r, r - 0.3 * (1 - INNER) * r
    gap = 0.16 * pitch
    outline = [(inner, 0), (r, 0)]
    for i in range(1, n):
        h = i * pitch
        outline += [(r, h - gap / 2), (groove, h - gap / 2), (groove, h + gap / 2), (r, h + gap / 2)]
    outline += [(r, length), (inner, length)]
    poly = BRepBuilderAPI_MakePolygon()
    for u, v in outline:
        poly.Add(o.Translated(x.Multiplied(u).Added(z.Multiplied(v))))
    poly.Close()
    solid = BRepPrimAPI_MakeRevol(BRepBuilderAPI_MakeFace(poly.Wire()).Face(), gp_Ax1(o, ax.Direction())).Shape()
    solid = explore(solid, TopAbs_SOLID)[0]
    return solid, [(f, COIL) for f in explore(solid, TopAbs_FACE)]


def coil_of(solids: list) -> tuple | None:
    """The winding of one of our own models, as find_coil() gives it."""
    for solid, faces in solids:
        if faces[0][1] == COIL:
            return find_coil([(solid, faces)])
    return None


# -------------------------------------------------------------- printing --
def width(text: str) -> int:
    return pixels(text)[1]


def label_face(solids: list) -> tuple:
    """(outline, height) of everything flat on top."""
    flat = [(at, f) for _, fs in solids for f, c in fs if c in (BODY, COVER) and (at := level(f, 2)) is not None]
    top, shapes = max(at for at, _ in flat), []
    for face in (f for at, f in flat if at > top - 0.02):
        BRepMesh_IncrementalMesh(face, 0.02, False, 0.2, False)
        loc = TopLoc_Location()
        mesh = BRep_Tool.Triangulation_s(TopoDS.Face(face) if hasattr(TopoDS, "Face") else TopoDS.Face_s(face), loc)
        pts = [mesh.Node(i).Transformed(loc.Transformation()) for i in range(1, mesh.NbNodes() + 1)]
        pts = [(p.X(), p.Y()) for p in pts]
        shapes += [Polygon([pts[i - 1] for i in mesh.Triangle(t).Get()]) for t in range(1, mesh.NbTriangles() + 1)]
    return unary_union(shapes).buffer(1e-4), top


def fit(face, aspect: float) -> tuple:
    """(width, centre) of the widest rectangle that lies in the face, `aspect` times as wide as high."""
    x0, y0, x1, y1 = face.bounds
    ready, cx, cy, best = prep(face), (x0 + x1) / 2, (y0 + y1) / 2, (0, 0, 0)
    spots = sorted(((cx + i * (x1 - x0) / 60, cy + j * (y1 - y0) / 60) for i in range(-24, 25) for j in range(-24, 25)),
                   key=lambda p: math.hypot(p[0] - cx, p[1] - cy))
    for x, y in spots:
        lo, hi = best[0] * 1.02, min(x1 - x0, (y1 - y0) * aspect)
        while hi - lo > 0.01 * hi:
            w = (lo + hi) / 2
            h = w / aspect
            lo, hi = (w, hi) if ready.contains(shapely_box(x - w / 2, y - h / 2, x + w / 2, y + h / 2)) else (lo, w)
        if lo > best[0] * 1.03:
            best = lo, x, y
    return best


def block(rows: list) -> tuple:
    """Rows of (text, pixel size) with their gaps, and the height of them all."""
    rows = [(t, p, (3.5 if p < rows[-1][1] else 2.1) * p) for t, p in rows]
    return rows, sum(7 * p + gap for _, p, gap in rows) - rows[-1][2]


def printing(solids: list, small: list[str], big: list[str]) -> list:
    """The lines of text, `small` ones and `big` ones, as large as the flat top takes them. They stand together, or on
    either side of the middle where the winding takes that up. They read along +X, or along +Y where that is larger."""
    face, z = label_face(solids)
    x0, y0, x1, y1 = face.bounds
    if y1 - y0 > x1 - x0:
        first, second = shapely_box(x0, (y0 + y1) / 2, x1, y1), shapely_box(x0, y0, x1, (y0 + y1) / 2)
    else:
        first, second = shapely_box(x0, y0, (x0 + x1) / 2, y1), shapely_box((x0 + x1) / 2, y0, x1, y1)
    plain = face.area > 0.95 * (x1 - x0) * (y1 - y0)            # a plain rectangle keeps its label together
    apart = 0.85 if plain else 1.05
    options = []
    for turned in (False, True):
        def place(part, rows):                                  # -> pixel size of the last row, and all it takes to draw
            rows, high = block(rows)
            w, x, y = fit(affinity.rotate(part, -90, origin=(0, 0)) if turned else part, 1 / high)
            return 0.86 * w * rows[-1][1], (0.86 * w, x, y, rows, high)
        for lines in ([" ".join(big)], big):                    # the values on one line, or on two
            k = 1 / max(width(t) for t in lines)                # pixel size for a block one wide
            s = min(0.5 * k, 1 / max(width(t) for t in small))
            size, one = place(face, [(t, s) for t in small] + [(t, k) for t in lines])
            options.append((size * (0.75 if turned else 1), turned, [one]))
            size, values = place(face.intersection(second), [(t, k) for t in lines])
            each, names = place(face.intersection(first), [(t, 1 / max(width(t) for t in small)) for t in small])
            shrink = min(1, 0.7 * size / each) if each else 0
            if shrink:
                names = (names[0] * shrink, *names[1:])
                options.append((size * (0.75 if turned else 1) * apart, turned, [names, values]))
    _, turned, blocks = max(options, key=lambda o: o[0])
    out = []
    for w, x, y, rows, high in blocks:
        top = high * w / 2
        for t, p, gap in rows:
            at = x, y + top - 3.5 * p * w
            if turned:
                at = -at[1], at[0]
            shape = text_solid(t, *at, z, 7 * p * w, width(t) * p * w * 1.001, int(turned))
            out.append((shape, [(f, INK) for f in explore(shape, TopAbs_FACE)]))
            top -= (7 * p + gap) * w
    return out
