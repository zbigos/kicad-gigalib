"""3D model against drilled holes (needs cadquery-ocp, numpy, shapely).

Used by check_footprints.py. The model is placed as KiCad places it, and every part of
it below the board's top surface has to be inside a drilled hole. Every plated hole has
to have a lead in it. Solder models are not looked at.
"""
from __future__ import annotations

import math
import re
from functools import lru_cache
from pathlib import Path

import numpy as np
from OCP.BRep import BRep_Tool
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.IFSelect import IFSelect_RetDone
from OCP.STEPControl import STEPControl_Reader
from OCP.TopAbs import TopAbs_FACE, TopAbs_REVERSED
from OCP.TopExp import TopExp_Explorer
from OCP.TopLoc import TopLoc_Location
from OCP.TopoDS import TopoDS
from shapely.affinity import rotate
from shapely.geometry import LineString, MultiPoint, Point, Polygon, box
from shapely.geometry.base import BaseGeometry
from shapely.ops import polygonize, unary_union

ROOT = Path(__file__).resolve().parent.parent
TOP = -0.2         # mm: lower than this is inside the board (vendor models dip up to 0.15)
BOARD = 1.6        # mm board thickness; a model moved down on purpose (backplate) says its own
PLAY = 0.05        # mm a lead may overlap the hole wall (meshing and rounding)
EDGE = 0.01        # mm width given to upright faces, so a lead's walls count like its end
AREA_MIN = 0.01    # mm2 of model outside the holes that counts as a problem

# Overlaps that are meant to be there: footprint name prefix -> (most mm2 accepted, why).
# A larger overlap still fails, and so does a hole without a lead.
KNOWN = {
    "SFP_Cage_1x1": (50, "press-fit pins; EMI fingers past the board edge"),
    "SFP_Cage_1x2": (95, "press-fit pins; EMI fingers past the board edge"),
    "SFP_Cage_1x4": (190, "press-fit pins; EMI fingers past the board edge"),
    "Amphenol_CAMM2_Connector": (1.5, "spring contacts drawn uncompressed"),
    "USB_C_Receptacle_SameSky_UJ20": (0.15, "snap-in legs bulge past the slots"),
}

PAD = re.compile(r'\(pad "([^"]*)" (smd|thru_hole|np_thru_hole) \w+\s*\(at ([-\d.]+) ([-\d.]+)(?: ([-\d.]+))?\)'
                 r'\s*\(size ([\d.]+) ([\d.]+)\)(.*?)\(uuid', re.S)
MODEL = re.compile(r'\(model "([^"]+)"\s*\(offset \(xyz ([^)]+)\)\) \(scale \(xyz ([^)]+)\)\) '
                   r'\(rotate \(xyz ([^)]+)\)\)')


def holes(text: str) -> list[tuple[str, bool, BaseGeometry]]:
    """(pad number, plated, outline) of every drilled hole, in board axes (Y up)."""
    out, smd, drilled = [], [], []
    for num, kind, x, y, angle, w, h, rest in PAD.findall(text):
        at = (float(x), -float(y))
        if kind == "smd":
            turn = float(angle or 0)
            half_w, half_h = float(w) / 2, float(h) / 2
            smd.append((num, rotate(box(at[0] - half_w, at[1] - half_h, at[0] + half_w, at[1] + half_h), turn, origin=at)))
            continue
        d = re.search(r"\(drill (oval )?([\d.]+)(?: ([\d.]+))?", rest)
        dx = float(d[2])
        dy = float(d[3]) if d[1] and d[3] else dx
        r, half = min(dx, dy) / 2, abs(dx - dy) / 2
        ends = [(-half, 0), (half, 0)] if dx >= dy else [(0, -half), (0, half)]
        ends = [(at[0] + a, at[1] + b) for a, b in ends]
        line = LineString(ends) if half else Point(at)
        drilled.append((num, kind == "thru_hole", rotate(line.buffer(r, 32), float(angle or 0), origin=at)))
    for num, plated, shape in drilled:
        via = any(n == num and pad.intersects(shape) for n, pad in smd)     # thermal via in an SMD pad
        out.append((num, plated and not via and bool(num), shape))
    return out


@lru_cache(maxsize=64)
def mesh(path: Path) -> np.ndarray:
    """Triangles (n, 3, 3) of a STEP file, in the model's own axes."""
    rd = STEPControl_Reader()
    if rd.ReadFile(str(path)) != IFSelect_RetDone:
        raise ValueError(f"cannot read {path}")
    rd.TransferRoots()
    shape = rd.OneShape()
    BRepMesh_IncrementalMesh(shape, 0.01, False, 0.2)
    tris: list = []
    faces = TopExp_Explorer(shape, TopAbs_FACE)
    while faces.More():
        face = TopoDS.Face(faces.Current())
        loc = TopLoc_Location()
        t = BRep_Tool.Triangulation_s(face, loc)
        faces.Next()
        if t is None:
            continue
        trsf = loc.Transformation()
        pts = [t.Node(i).Transformed(trsf) for i in range(1, t.NbNodes() + 1)]
        xyz = np.array([(p.X(), p.Y(), p.Z()) for p in pts])
        idx = np.array([t.Triangle(i).Get() for i in range(1, t.NbTriangles() + 1)]) - 1
        if face.Orientation() == TopAbs_REVERSED:
            idx = idx[:, ::-1]
        tris.append(xyz[idx])
    return np.concatenate(tris)


def placed(tris: np.ndarray, offset: list[float], scale: list[float], angles: list[float]) -> np.ndarray:
    """Scale, rotate (KiCad turns clockwise, X then Y then Z) and offset the triangles."""
    out = tris * np.array(scale)
    for axis, deg in enumerate(angles):
        a = math.radians(-deg)
        i, j = (axis + 1) % 3, (axis + 2) % 3
        m = np.eye(3)
        m[i, i] = m[j, j] = math.cos(a)
        m[j, i], m[i, j] = math.sin(a), -math.sin(a)
        out = out @ m.T
    return out + np.array(offset)


def clip(poly: list[np.ndarray], z: float, keep_below: bool) -> list[np.ndarray]:
    """The part of a flat polygon on one side of the plane at height z."""
    out = []
    for p, q in zip(poly, poly[1:] + poly[:1]):
        p_in, q_in = (p[2] <= z) == keep_below, (q[2] <= z) == keep_below
        if p_in:
            out.append(p)
        if p_in != q_in:
            out.append(p + (q - p) * (z - p[2]) / (q[2] - p[2]))
    return out


def in_board(tris: np.ndarray, thickness: float) -> BaseGeometry:
    """Plan view of everything a model has inside the board."""
    deep = PLAY - thickness
    hit = (tris[:, :, 2].min(axis=1) < TOP) & (tris[:, :, 2].max(axis=1) > deep)
    shapes = []
    for tri in tris[hit]:
        poly = clip(clip(list(tri), TOP, True), deep, False)
        if poly:
            hull = MultiPoint(np.round([p[:2] for p in poly], 4)).convex_hull
            shapes.append(hull.buffer(EDGE, 1))
    return unary_union(shapes)


def cutouts(text: str) -> list[Polygon]:
    """Areas the footprint itself cuts out of the board (closed Edge.Cuts outlines)."""
    from check_footprints import graphics
    lines = [LineString([(round(x, 3), -round(y, 3)) for x, y in pts])
             for _, layer, _, pts in graphics(text) if layer == "Edge.Cuts" and len(pts) > 1]
    return list(polygonize(unary_union(lines))) if lines else []


def model_path(name: str) -> Path:
    """The file a footprint's model line points at."""
    return Path(name.replace("${GIGALIB_DIR}", str(ROOT)))


def missing_models(text: str) -> list[str]:
    """Models that are not on disk, so could not be checked (vendor files that are only fetched)."""
    return [name for name, *_ in MODEL.findall(text) if not model_path(name).is_file()]


def check_model(text: str) -> list[str]:
    """Problems between a footprint's holes and its 3D model."""
    drilled = holes(text)
    models = [m for m in MODEL.findall(text) if not m[0].endswith("_solder.step")]
    under = []
    for name, *nums in models:
        path = model_path(name)
        if not path.is_file():
            continue                        # vendor models that are fetched, not committed
        offset, scale, angles = ([float(v) for v in n.split()] for n in nums)
        tris = placed(mesh(path), offset, scale, angles)
        under.append(in_board(tris, -offset[2] if offset[2] < 0 else BOARD))
    if not under:
        return []
    low = unary_union(under)
    probs = []
    out = low.difference(unary_union([s.buffer(PLAY) for _, _, s in drilled] + [c.buffer(PLAY) for c in cutouts(text)]))
    footprint = re.match(r'\(footprint "([^"]+)"', text)
    accepted = max((mm2 for prefix, (mm2, _) in KNOWN.items() if footprint and footprint[1].startswith(prefix)),
                   default=AREA_MIN)
    if out.area > accepted:
        x0, y0, x1, y1 = out.bounds
        probs.append(f"model goes into the board outside the holes: {out.area:.2f} mm2 "
                     f"within x {x0:.2f}..{x1:.2f}, y {-y1:.2f}..{-y0:.2f}")
    empty = sorted({n for n, plated, s in drilled if plated and not low.intersects(s)})
    if empty:
        probs.append(f"no lead in the hole of pad {', '.join(empty)}")
    return probs
