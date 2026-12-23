#!/usr/bin/env python3
"""Draw the pictures in docs/renders: parts in rows on a board, transparent background.

What each picture shows is in scenes.toml next to this file. See docs/rendering.md.

    pip install cadquery-ocp shapely numpy pillow numba
    python tools/render/render.py ldos all        # these pictures
    python tools/render/render.py                 # every picture
    python tools/render/render.py --list
"""
from __future__ import annotations

import argparse
import importlib.util
import math
import re
import subprocess
import sys
import tomllib
from pathlib import Path

import numpy as np
from numba import njit
from OCP.BRep import BRep_Tool
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.IFSelect import IFSelect_RetDone
from OCP.Message import Message, Message_Gravity
from OCP.Quantity import Quantity_ColorRGBA
from OCP.STEPCAFControl import STEPCAFControl_Reader
from OCP.TCollection import TCollection_ExtendedString
from OCP.TDF import TDF_ChildIterator, TDF_Label
from OCP.TDocStd import TDocStd_Document
from OCP.TopAbs import TopAbs_FACE, TopAbs_REVERSED, TopAbs_SOLID
from OCP.TopExp import TopExp_Explorer
from OCP.TopLoc import TopLoc_Location
from OCP.TopoDS import TopoDS
from OCP.XCAFDoc import XCAFDoc_ColorGen, XCAFDoc_ColorSurf, XCAFDoc_DocumentTool
from PIL import Image
from shapely import constrained_delaunay_triangles
from shapely.affinity import scale, translate
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path[:0] = [str(REPO), str(REPO / "tools")]
import check_footprints as cf  # noqa: E402
from make_db import read_symbols  # noqa: E402

WORK = HERE / "marked"                                      # not in git: marked copies, drawn stand-ins
MASK, EDGE = (0.045, 0.23, 0.13), (0.42, 0.40, 0.26)
COPPER, SILK, HOLE = (0.85, 0.68, 0.32), (0.93, 0.93, 0.90), (0.03, 0.03, 0.03)
BOARD_T = 1.6
WIDTH, HEIGHT, AZIMUTH, ELEVATION = 1800, 1400, -66, 46     # picture before cropping, camera
SUN = (-0.5, -0.55, 1.15)
CLEAR_ALPHA = 0.45                                          # how much of a see-through part shows


# ---------------------------------------------------------------- models --
def step_triangles(path: Path):
    """((points, normals, colours) opaque, the same see-through) of a STEP file; either can be None."""
    doc = TDocStd_Document(TCollection_ExtendedString("XmlOcaf"))
    rd = STEPCAFControl_Reader()
    rd.SetColorMode(True)
    if rd.ReadFile(str(path)) != IFSelect_RetDone:
        raise SystemExit(f"cannot read {path}")
    rd.Transfer(doc)
    st, ct = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main()), XCAFDoc_DocumentTool.ColorTool_s(doc.Main())
    parts = {False: [], True: []}

    def colour(shape, default):
        c = Quantity_ColorRGBA()
        for kind in (XCAFDoc_ColorSurf, XCAFDoc_ColorGen):
            if ct.GetColor(shape, kind, c):
                q = c.GetRGB()
                return q.Red(), q.Green(), q.Blue(), c.Alpha()
        return default

    def solid(shape, loc, rgba):
        own = colour(shape, rgba)
        e = TopExp_Explorer(shape, TopAbs_FACE)
        while e.More():
            face = TopoDS.Face(e.Current())
            e.Next()
            here = TopLoc_Location()
            mesh = BRep_Tool.Triangulation_s(face, here)
            if mesh is None:
                continue
            r, g, b, a = colour(face, own) or (0.6, 0.6, 0.6, 1.0)
            tr = loc.Multiplied(here).Transformation()
            P = np.array([[q.X(), q.Y(), q.Z()] for q in
                          (mesh.Node(i).Transformed(tr) for i in range(1, mesh.NbNodes() + 1))])
            T = np.array([mesh.Triangle(i).Get() for i in range(1, mesh.NbTriangles() + 1)]) - 1
            if face.Orientation() == TopAbs_REVERSED:
                T = T[:, [0, 2, 1]]
            tn = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])
            vn = np.zeros_like(P)                           # smooth inside a face, sharp between faces
            for k in range(3):
                np.add.at(vn, T[:, k], tn)
            vn /= np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-12)
            parts[a < 0.99].append((P[T], vn[T], np.tile((r, g, b), (len(T), 1))))

    def walk(label, loc, rgba):
        shape = st.GetShape_s(label)
        rgba = colour(shape, rgba)
        if st.IsReference_s(label):
            ref = TDF_Label()
            st.GetReferredShape_s(label, ref)
            return walk(ref, loc.Multiplied(st.GetLocation_s(label)), rgba)
        if st.IsAssembly_s(label):
            it = TDF_ChildIterator(label, False)
            while it.More():
                walk(it.Value(), loc, rgba)
                it.Next()
            return
        BRepMesh_IncrementalMesh(shape, 0.01, False, 0.12, True)
        solids, e = [], TopExp_Explorer(shape, TopAbs_SOLID)
        while e.More():
            solids.append(e.Current())
            e.Next()
        for s in solids or [shape]:
            solid(s, loc, rgba)

    it = TDF_ChildIterator(st.Label(), False)
    while it.More():
        label = it.Value()
        it.Next()
        if st.IsFree_s(label) and st.IsTopLevel(label):
            walk(label, TopLoc_Location(), None)
    return tuple(join(parts[k]) if parts[k] else None for k in (False, True))


def join(tris):
    return tuple(np.concatenate([t[i] for t in tris]) for i in range(3))


def marked_model(library_model: Path, mpn: str) -> Path:
    """Copy of a model with the part's marking, made by the vendor folder's mark_models.py."""
    dst = WORK / f"{mpn}.step"
    if not dst.exists():
        script = next(p for p in library_model.parents if (p / "generate.py").exists()) / "mark_models.py"
        subprocess.run([sys.executable, script, "--mpn", mpn, "--out", WORK], check=True)
        if not dst.exists():
            raise SystemExit(f"{script} made no model for {mpn}")
    return dst


def everything(skip: dict) -> list[str]:
    """Every footprint in the repository as an entry, with a part number where the vendor's models can be marked.
    skip = {library: share to leave out}."""
    entries = []
    for lib in sorted(REPO.glob("parts/*/*/footprints/*.pretty")):
        folder, names = lib.parents[1], sorted((p.stem for p in lib.glob("*.kicad_mod")), key=natural)
        keep = max(1, round(len(names) * (1 - skip.get(lib.stem, 0))))
        names = [names[i * len(names) // keep] for i in range(keep)]
        marks: dict[str, list[str]] = {}
        if (folder / "mark_models.py").exists():
            users: dict[str, list[str]] = {}
            for sym in sorted(folder.glob("symbols/*.kicad_sym")):
                for part in read_symbols(sym)[1]:
                    users.setdefault(part["Footprint"].partition(":")[2], []).append(part["MPN"])
            for n in names:                                 # a few to choose from: some parts carry no marking
                u = users.get(n, [])
                marks[n] = list(dict.fromkeys(u[i * (len(u) - 1) // 2] for i in (1, 0, 2))) if u else []
            made = lambda m: (WORK / f"{m}.step").exists()  # noqa: E731
            for turn in range(3):
                todo = [ms[turn] for ms in marks.values() if turn < len(ms) and not any(map(made, ms))]
                if todo:
                    subprocess.run([sys.executable, folder / "mark_models.py", "--out", WORK, "--mpn", *todo],
                                   stdout=subprocess.DEVNULL)
        for n in names:
            mpn = next((m for m in marks.get(n, []) if (WORK / f"{m}.step").exists()), "")
            entries.append(f"{n} @ {mpn}" if mpn else n)
    return entries


def natural(name: str) -> list:
    """Sort key that puts D8 before D10."""
    return [float(t) if i % 2 else t for i, t in enumerate(re.split(r"(\d+(?:\.\d+)?)", name))]


def into_rows(parts: list, count: int, gap: float) -> list[list]:
    """Parts as (entry, bounds, triangles), tall and big ones first, in rows that are about equally full."""
    def rank(p):
        tall = max((V[:, :, 2].max() for sets in p[2] for V, _, _ in sets if len(V)), default=0)
        return -round(max(p[1][3] - p[1][1], 1.5 * tall), 1), -round(p[1][2] - p[1][0], 1), natural(p[0])

    parts = sorted(parts, key=rank)
    size = lambda p: p[1][2] - p[1][0] + gap                # noqa: E731

    def fill(width):
        rows, used = [[]], 0.0
        for p in parts:
            if used + size(p) > width and rows[-1]:
                rows.append([])
                used = 0.0
            rows[-1].append(p)
            used += size(p)
        return rows

    lo, hi = max(map(size, parts)), sum(map(size, parts))
    while hi - lo > 0.1:                                    # narrowest board that needs no more rows
        mid = (lo + hi) / 2
        lo, hi = (lo, mid) if len(fill(mid)) <= count else (mid, hi)
    return fill(hi)


def stand_in(name: str) -> Path:
    """The Wuerth spacers' own models aren't in the repository: draw one from its dimensions."""
    m = re.match(r"Spacer_Wurth_(D[\d.]+|M\d)_L([\d.]+)$", name)
    if not m:
        raise SystemExit(f"{name}: its 3D model is missing, run the folder's make_models.py")
    dst = WORK / f"{name}.step"
    if not dst.exists():
        folder = REPO / "parts" / "spacers" / "wurth"
        spec = importlib.util.spec_from_file_location("spacer_models", folder / "make_models.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        geo = tomllib.loads((folder / "data" / "geometry.toml").read_text(encoding="utf-8"))
        g = geo[{"D2.25": "g943", "D2.7": "g951", "D3.3": "g960", "D4.5": "g982", "M3": "g360", "M4": "g482"}[m[1]]]
        bore = {"M3": 2.5, "M4": 3.3}.get(m[1]) or g["hole"]
        mod.write([(mod.spacer({"od": g["od"], "L": float(m[2]), "spigot": g["spigot"],
                                "depth": geo["spigot_depth"], "bore": bore}), mod.TIN)], dst)
    return dst


# ------------------------------------------------------------ footprints --
MODEL = re.compile(r'\(model "\$\{GIGALIB_DIR\}/([^"]+)"\s*\(offset \(xyz ([^)]*)\)\)\s*'
                   r'\(scale \(xyz ([^)]+)\)\)\s*\(rotate \(xyz ([^)]+)\)\)')
DRILL = re.compile(r"\(at ([-\d.]+) ([-\d.]+)\) \(size [^)]+\) \(drill ([\d.]+)\)")


def find(name: str) -> str:
    hits = sorted(REPO.glob(f"parts/*/*/footprints/*/{name}.kicad_mod"))
    if not hits:
        raise SystemExit(f"no footprint called {name}")
    return hits[0].read_text(encoding="utf-8")


def flip(geom):                                             # KiCad's y points down
    return scale(geom, 1, -1, origin=(0, 0))


def flat(geom, z, rgb):
    """Triangles of a flat shape at height z."""
    tris = [t for g in getattr(geom, "geoms", [geom]) if g.geom_type == "Polygon" and not g.is_empty
            for t in constrained_delaunay_triangles(g).geoms]
    if not tris:
        return np.zeros((0, 3, 3)), np.zeros((0, 3, 3)), np.zeros((0, 3))
    V = np.array([[(x, y, z) for x, y in t.exterior.coords[:3]] for t in tris])
    N = np.zeros_like(V)
    N[:, :, 2] = 1
    return V, N, np.tile(rgb, (len(V), 1))


def outline(text: str):
    """Bounds of the courtyard."""
    lines = [LineString(p) for _, layer, _, p in cf.graphics(text) if layer == "F.CrtYd" and len(p) > 1]
    return flip(unary_union(lines)).bounds


def place(entry: str, x: float, y: float):
    """(opaque, see-through) triangle sets of a footprint with its part at x, y."""
    name, _, mpn = (s.strip() for s in entry.partition("@"))
    text = find(name)
    put = lambda g: translate(flip(g), x, y)                # noqa: E731
    holes = unary_union([Point(float(a), float(b)).buffer(float(d) / 2, 32) for a, b, d in DRILL.findall(text)])
    silk = unary_union([Polygon(p).buffer(w / 2) if kind == "poly" else LineString(p).buffer(w / 2)
                        for kind, layer, w, p in cf.graphics(text) if layer == "F.SilkS" and len(p) > 1])
    opaque = [flat(put(cf.copper(text).difference(holes)), 0.030, COPPER),
              flat(put(silk), 0.032, SILK), flat(put(holes), 0.031, HOLE)]
    clear = []
    for file, offset, size, turn in MODEL.findall(text):
        if file.endswith("_solder.step"):
            continue
        path = REPO / file
        if mpn:
            path = marked_model(path, mpn)
        elif not path.exists():
            path = stand_in(name)
        s = np.array([float(v) for v in size.split()])
        ox, oy, oz = (float(v) for v in offset.split())
        a = math.radians(-float(turn.split()[2]))
        M = np.array([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1]])
        for target, tris in zip((opaque, clear), step_triangles(path)):
            if tris:
                V, N, K = tris
                N = (N / s) @ M.T
                target.append(((V * s) @ M.T + np.array([x + ox, y + oy, oz]),
                               N / np.maximum(np.linalg.norm(N, axis=2, keepdims=True), 1e-9), K))
    return [[tuple(q.astype(np.float32) for q in t) for t in sets] for sets in (opaque, clear)]


# --------------------------------------------------------------- picture --
@njit(cache=True)
def raster(P, A, W, H, normals):
    """Nearest triangle per pixel. P: screen x, y, depth (bigger is closer); A: corner normals."""
    Z = np.full(W * H, -1e9, np.float32)
    ID = np.full(W * H, -1, np.int32)
    N = np.zeros((W * H if normals else 1, 3), np.float32)
    for t in range(len(P)):
        (ax, ay, az), (bx, by, bz), (cx, cy, cz) = P[t, 0], P[t, 1], P[t, 2]
        d = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
        if abs(d) < 1e-12:
            continue
        for j in range(max(0, int(min(ay, by, cy))), min(H - 1, int(max(ay, by, cy))) + 1):
            for i in range(max(0, int(min(ax, bx, cx))), min(W - 1, int(max(ax, bx, cx))) + 1):
                X, Y = i + 0.5, j + 0.5
                u = ((by - cy) * (X - cx) + (cx - bx) * (Y - cy)) / d
                v = ((cy - ay) * (X - cx) + (ax - cx) * (Y - cy)) / d
                w = 1 - u - v
                if u < -1e-5 or v < -1e-5 or w < -1e-5:
                    continue
                z = u * az + v * bz + w * cz
                k = j * W + i
                if z > Z[k]:
                    Z[k] = z
                    ID[k] = t
                    if normals:
                        for c in range(3):
                            N[k, c] = u * A[t, 0, c] + v * A[t, 1, c] + w * A[t, 2, c]
    return Z, ID, N


def picture(tris, board, ss: int = 2) -> np.ndarray:
    """RGBA picture (floats 0..1) of the triangle sets on a rectangular board."""
    ring = list(board.exterior.coords)
    sign = 1 if board.exterior.is_ccw else -1
    side = []
    for (ax, ay), (bx, by) in zip(ring, ring[1:]):
        n = np.array([by - ay, ax - bx, 0.0]) * sign / math.hypot(bx - ax, by - ay)
        for t in ([(ax, ay, -BOARD_T), (bx, by, -BOARD_T), (bx, by, 0)],
                  [(ax, ay, -BOARD_T), (bx, by, 0), (ax, ay, 0)]):
            side.append((np.array(t), np.array([n] * 3)))
    V, N, K = join([flat(board, 0.0, MASK),
                    (np.array([s[0] for s in side]), np.array([s[1] for s in side]), np.tile(EDGE, (len(side), 1))),
                    *tris])
    V, N, K = (q.astype(np.float32) for q in (V, N, K))

    a, e = math.radians(AZIMUTH), math.radians(ELEVATION)
    look = np.array([-math.cos(e) * math.cos(a), -math.cos(e) * math.sin(a), -math.sin(e)])
    right = np.cross(look, [0, 0, 1])
    right /= np.linalg.norm(right)
    M = np.stack([right, np.cross(right, look), -look])
    Q = V @ M.T
    W, H = WIDTH * ss, HEIGHT * ss
    lo, hi = Q.reshape(-1, 3).min(0), Q.reshape(-1, 3).max(0)
    cen = (lo + hi) / 2
    s = min(W / (hi[0] - lo[0]), H / (hi[1] - lo[1])) * 0.94
    P = np.stack([(Q[..., 0] - cen[0]) * s + W / 2, H / 2 - (Q[..., 1] - cen[1]) * s, Q[..., 2]], -1)
    Z, ID, Nn = raster(P.astype(np.float32), N, W, H, True)
    del P, Q

    # shadows: how far the sun sees
    L = np.array(SUN) / np.linalg.norm(SUN)
    lr = np.cross(L, [0, 1, 0])
    lr /= np.linalg.norm(lr)
    LM = np.stack([lr, np.cross(L, lr), L])
    QL = V @ LM.T
    S = 3000
    lo, hi = QL.reshape(-1, 3).min(0), QL.reshape(-1, 3).max(0)
    ks = S * 0.98 / max(hi[0] - lo[0], hi[1] - lo[1])
    PL = np.stack([(QL[..., 0] - lo[0]) * ks + 10, (QL[..., 1] - lo[1]) * ks + 10, QL[..., 2]], -1)
    ZL = raster(PL.astype(np.float32), N, S, S, False)[0].reshape(S, S)

    half = L - look
    half /= np.linalg.norm(half)
    img = np.zeros((H * W, 4), np.float32)
    seen = np.where(ID >= 0)[0]
    for hit in np.array_split(seen, len(seen) // 1_000_000 + 1):            # in pieces, to save memory
        px, py = hit % W + 0.5, hit // W + 0.5
        world = np.stack([(px - W / 2) / s + cen[0], (H / 2 - py) / s + cen[1], Z[hit]], -1) @ M
        n = Nn[hit]
        n = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
        n[(n @ -look) < 0] *= -1
        q = (world + n * 0.02) @ LM.T
        lx, ly = (q[:, 0] - lo[0]) * ks + 10, (q[:, 1] - lo[1]) * ks + 10
        lit, spread = np.zeros(len(hit)), max(2, 0.12 * ks)
        for t in range(24):                                     # soft edge
            r, g = spread * math.sqrt((t + 0.5) / 24), t * 2.39996
            ix = np.clip((lx + r * math.cos(g)).astype(int), 0, S - 1)
            iy = np.clip((ly + r * math.sin(g)).astype(int), 0, S - 1)
            lit += ZL[iy, ix] < q[:, 2] + 0.05
        lit /= 24

        k = K[ID[hit]]
        shine = np.where(k.min(1) > 0.6, 0.35, 0.10) * np.clip(n @ half, 0, 1) ** 40 * lit
        light = 0.30 + 0.24 * (0.5 + 0.5 * n[:, 2]) + 0.62 * np.clip(n @ L, 0, 1) * lit
        img[hit, :3] = np.clip(k * light[:, None] + shine[:, None], 0, 1)
        img[hit, 3] = 1
    img = img.reshape(H // ss, ss, W // ss, ss, 4).mean((1, 3))
    img[..., :3] /= np.maximum(img[..., 3:], 1e-6)
    return img.clip(0, 1)


def render(scene: dict, dst: Path) -> None:
    """Rows from back to front; each is centred on a line and spread over the same width."""
    global WIDTH, HEIGHT
    gap, margin = scene.get("gap", 1.0), scene.get("margin", 1.0)
    WIDTH, HEIGHT = scene.get("size", (1800, 1400))
    sized = lambda e: (e, outline(find(e.partition("@")[0].strip())), place(e, 0, 0))   # noqa: E731
    if scene.get("every"):
        rows = into_rows([sized(e) for e in everything(scene.get("skip", {}))], scene["every"], gap)
    else:
        rows = [[sized(e) for e in row] for row in scene["rows"]]
    widths = [sum(b[2] - b[0] for _, b, _ in row) for row in rows]
    width = max(w + gap * (len(r) - 1) for w, r in zip(widths, rows))
    opaque, clear, y = [], [], 0.0
    for row, w in zip(rows, widths):
        h = max(b[3] - b[1] for _, b, _ in row)
        y -= h / 2
        step = (width - w) / max(1, len(row) - 1)
        x = 0.0
        for _, b, sets in row:
            shift = np.array([x - b[0], y - (b[1] + b[3]) / 2, 0], np.float32)
            for target, tris in zip((opaque, clear), sets):
                target += [(V + shift, N, K) for V, N, K in tris]
            x += b[2] - b[0] + step
        y -= h / 2 + gap
    board = box(-margin, y + gap - margin, width + margin, margin)
    img = picture(opaque, board)
    if clear:
        img = img * (1 - CLEAR_ALPHA) + picture(opaque + clear, board) * CLEAR_ALPHA
    im = Image.fromarray((img * 255).round().astype(np.uint8), "RGBA")
    x0, y0, x1, y1 = im.getbbox()
    im = im.crop((max(0, x0 - 12), max(0, y0 - 12), min(im.width, x1 + 12), min(im.height, y1 + 12)))
    dst.parent.mkdir(parents=True, exist_ok=True)
    im.save(dst)
    print(f"{dst}  {im.width} x {im.height}")


def main() -> None:
    scenes = tomllib.loads((HERE / "scenes.toml").read_text(encoding="utf-8"))
    ap = argparse.ArgumentParser(description="Draw the pictures in docs/renders.")
    ap.add_argument("names", nargs="*", help="pictures to draw (default: all of them)")
    ap.add_argument("--out", type=Path, default=REPO / "docs" / "renders")
    ap.add_argument("--list", action="store_true", help="list the pictures and stop")
    args = ap.parse_args()
    if args.list:
        print("\n".join(scenes))
        return
    for name in args.names:
        if name not in scenes:
            ap.error(f"no [{name}] in scenes.toml; there are: {', '.join(scenes)}")
    WORK.mkdir(exist_ok=True)
    for printer in Message.DefaultMessenger_s().Printers():        # no STEP writer statistics
        printer.SetTraceLevel(Message_Gravity.Message_Fail)
    for name in args.names or scenes:
        render(scenes[name], args.out / f"{name}.png")


if __name__ == "__main__":
    main()
