"""3D model terminals against surface-mount pads (needs cadquery-ocp, numpy, shapely).

Used by check_footprints.py. The metal parts of the model near the board are compared
with the copper: every numbered pad needs metal on it, and no other quarter turn of the
model may fit the pads clearly better. Metal is told from the body by its colour.

It cannot see a half turn of a symmetric part, and says nothing about a model that has
no metal near the board.
"""
from __future__ import annotations

import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
from OCP.BRep import BRep_Tool
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.TopAbs import TopAbs_FACE, TopAbs_REVERSED
from OCP.TopLoc import TopLoc_Location
from OCP.TopoDS import TopoDS
from shapely.affinity import rotate, scale
from shapely.geometry import MultiPoint, Polygon
from shapely.geometry.base import BaseGeometry
from shapely.ops import unary_union

from check_models import MODEL, PAD, ROOT, holes, model_path, placed

sys.path.insert(0, str(ROOT))
from common.face_models import explore, read  # noqa: E402

LOW, HIGH = -0.6, 0.12  # mm: a terminal's underside lies between these
BETTER = 0.15           # how much better another turn has to fit to be reported
# footprint name prefix -> why its pads are not compared with its model
SKIP = {
    "Amphenol_CAMM2_": "compression lands: the vendor file draws a few contacts only, a backplate none",
    "Amphenol_SOCAMM2_": "as CAMM2",
}


def is_metal(colour: tuple[float, float, float]) -> bool:
    """Tin, solder, lid grey or gold, as the models here are painted."""
    r, g, b = colour
    grey = max(colour) - min(colour) <= 0.065 and min(colour) >= 0.545 and max(colour) <= 0.86
    return grey or (r > 0.8 and 0.6 < g < 0.75 and b < 0.4)


@lru_cache(maxsize=64)
def metal_mesh(path: Path) -> np.ndarray:
    """Triangles (n, 3, 3) of the metal faces of a STEP file."""
    tris = [np.zeros((0, 3, 3))]
    for solid, colour, faces in read(path):
        BRepMesh_IncrementalMesh(solid, 0.01, False, 0.2)
        for number, shape in enumerate(explore(solid, TopAbs_FACE)):
            if not is_metal(faces.get(number, colour)):
                continue
            face = TopoDS.Face(shape)
            loc = TopLoc_Location()
            t = BRep_Tool.Triangulation_s(face, loc)
            if t is None:
                continue
            pts = [t.Node(i).Transformed(loc.Transformation()) for i in range(1, t.NbNodes() + 1)]
            xyz = np.array([(p.X(), p.Y(), p.Z()) for p in pts])
            idx = np.array([t.Triangle(i).Get() for i in range(1, t.NbTriangles() + 1)]) - 1
            tris.append(xyz[idx[:, ::-1] if face.Orientation() == TopAbs_REVERSED else idx])
    return np.concatenate(tris)


def surface_pads(text: str) -> list[tuple[str, BaseGeometry]]:
    """(number, copper) of every numbered top-side SMD pad, in board axes (Y up)."""
    from check_footprints import copper
    out = []
    for m in PAD.finditer(text):
        num, kind, x, y, angle = m.groups()[:5]
        if kind == "smd" and num and '"F.Cu"' in m[8]:
            shape = rotate(copper(m[0]), -float(angle or 0), origin=(float(x), float(y)))
            out.append((num, scale(shape, 1, -1, origin=(0, 0))))
    return out


def terminals(text: str) -> BaseGeometry:
    """Plan view of the metal the footprint's models have at board level."""
    shapes = []
    for name, *nums in MODEL.findall(text):
        path = model_path(name)
        if name.endswith("_solder.step") or not path.is_file():
            continue
        tris = placed(metal_mesh(path), *([float(v) for v in n.split()] for n in nums))
        z = tris[:, :, 2]
        for tri in tris[(z.min(axis=1) > LOW) & (z.max(axis=1) < HIGH)]:
            hull = MultiPoint(np.round(tri[:, :2], 3)).convex_hull
            if isinstance(hull, Polygon) and hull.area > 1e-7:
                shapes.append(hull.buffer(0.002, 1))
    return unary_union(shapes)


def check_terminals(text: str, name: str) -> list[str] | None:
    """Problems between SMD pads and the model's metal; None if it cannot be judged."""
    if name.startswith(tuple(SKIP)) or any(plated for _, plated, _ in holes(text)):
        return None
    pads = surface_pads(text)
    if not pads:
        return None
    metal = terminals(text)
    if metal.is_empty:
        return None
    copper_all = unary_union([p for _, p in pads])
    numbers = {n for n, _ in pads}
    fits, bare = {}, []
    for turn in (0, 90, 180, 270):
        turned = rotate(metal, turn, origin=(0, 0))
        hit = {n for n, p in pads if turned.intersection(p).area > 0.002}
        fits[turn] = turned.intersection(copper_all).area / turned.area + len(hit) / len(numbers)
        if turn == 0:
            bare = sorted(numbers - hit)
    probs = []
    if bare:
        probs.append(f"no model terminal on pad {', '.join(bare[:8])}")
    best = max(fits, key=fits.__getitem__)
    if fits[best] > fits[0] + BETTER:
        probs.append(f"model fits the pads better turned {best} degrees")
    return probs
