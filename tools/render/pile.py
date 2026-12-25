#!/usr/bin/env python3
"""A big pile of the library's parts on a board, for the top of the README: docs/renders/pile.png.

Parts are drawn at random (many small ones, few big ones), stacked into a tower, dropped with pybullet
and drawn on a board that is sized to the heap. The same seed picks the same parts.

    pip install -r tools/render/requirements.txt
    python tools/render/pile.py                       # 4000 parts: simulate until settled, then draw
    python tools/render/pile.py -n 1000 --seed 3 --out /tmp/pile.png
    python tools/render/pile.py --simulate            # at most 120 s of physics; run again to go on
    python tools/render/pile.py --draw --size 800     # picture (small and quick) of the saved poses
    python tools/render/pile.py --check               # floor, floating and overlap figures of the poses

The meshes are render.py's. Parts and poses are kept in tools/render/marked; --restart drops the poses.
"""
from __future__ import annotations

import argparse
import hashlib
import math
import re
import time
from pathlib import Path

import numpy as np
import pybullet as pb
from numba import njit
from PIL import Image
from scipy.spatial import ConvexHull
from shapely.geometry import Point, box
from shapely.ops import unary_union

import render as R

CACHE = R.WORK / "pile"
# share of the pile per family (first folder under parts/); the others share what is left evenly
SHARE = {"mlcc": .28, "resistors": .19, "mosfets": .15}
RARE = {"connectors": .006, "memory_connectors": .003, "spacers": .005,      # a few pieces, at least one
        "adc": .004, "usb": .005}                       # big black squares, nearly all alike
INFINEON = 0.7              # of the MOSFETs
# eye-catching big parts that are always there, whatever their length: (family, footprint name, how many);
# "$" ends the name. Every memory connector is long, so this is also how one gets in.
FEATURE = (("connectors", "SFP_Cage_1x1_Amphenol", 1), ("inductors", "L_Vishay_IHTH-0750", 1),
           ("inductors", "L_Vishay_IHLP-7575", 1), ("memory_connectors", "Amphenol_SOCAMM2_Connector$", 1))
LONGEST = 24.0              # mm: the longer ones would hide half the pile
PLANK = 60.0                # mm: longer parts start flat on the ground, under the others
MIN_VOLUME = 2.0            # mm3: smaller parts count as this big, or the pile is all 01005
TINY, TINY_SHARE = 1.1, .06  # parts no longer than this (mm) are at most this share of their family

WIDTH, HEIGHT, AZIMUTH, ELEVATION = 2400, 1488, -66, 36
SUN = (-0.55, -0.35, 0.85)

BOARD_TURN = -12            # degrees between the board's front edge and the picture's
TEXT_SHARE = 0.10           # height of the text, as a share of the board's width
# "GigaLib" in Minecraft's font, like the parts' markings (common/marking.py). The last row is below the baseline.
TEXT = (
    ".####.#.............#.....#.#....",
    "#...................#.......#....",
    "#..##.#..####..###..#.....#.#.##.",
    "#...#.#.#...#.....#.#.....#.##..#",
    "#...#.#.#...#..####.#.....#.#...#",
    "#...#.#..####.#...#.#.....#.#...#",
    ".###..#.....#..####.#####.#.####.",
    "........####.....................",
)

# the simulation is in mm, so Bullet's 0.04 collision margin does not show
GRAVITY, STEP = 500.0, 1 / 360
TOWER = (1.2, 0.45)         # half axes of the tower per cube root of the parts' volume: across, in depth
BURST = 120.0               # s of wall time per --simulate
MIN_T, MAX_T, CALM = 3.0, 16.0, 4.0  # s simulated; settled when 99% are slower than CALM mm/s
THIN = 0.25                 # mm: thinner half sizes are padded towards this, by 0.15 at most


# ---------------------------------------------------------------- parts --
def cached(entry: str) -> Path:
    """The part alone (no copper, no board), centred on its bounding box, saved as float32."""
    models = list(R.models(entry))
    key = repr([(R.mesh_path(p).stem, *rest) for p, *rest in models])
    dst = CACHE / f"{hashlib.sha256(key.encode()).hexdigest()[:20]}.npz"
    if dst.exists():
        return dst
    sets = ([], [])
    for path, offset, size, turn in models:
        s = np.array([float(v) for v in size.split()])
        shift = np.array([float(v) for v in offset.split()])
        a = math.radians(-float(turn.split()[2]))
        M = np.array([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1]])
        for target, tris in zip(sets, R.step_triangles(path)):
            if tris:
                V, N, K = tris
                N = (N / s) @ M.T
                target.append(((V * s) @ M.T + shift,
                               N / np.maximum(np.linalg.norm(N, axis=2, keepdims=True), 1e-9), K))
    out = {"size": np.zeros(3)}                     # no model (bare board outlines): never picked
    if any(sets):
        every = np.concatenate([t[0] for part in sets for t in part]).reshape(-1, 3)
        centre = (every.min(0) + every.max(0)) / 2
        out["size"] = every.max(0) - every.min(0)
        for tag, part in zip(("o", "c"), sets):
            if part:
                V, N, K = R.join(part)
                out |= {f"V{tag}": (V - centre).astype(np.float32), f"N{tag}": N.astype(np.float32),
                        f"K{tag}": K.astype(np.float32)}
    np.savez(dst, **out)
    return dst


def load(entry: str) -> dict:
    m = dict(np.load(cached(entry)))
    if "Vo" not in m:                               # all see-through
        m["Vo"], m["No"], m["Ko"] = m["Vc"], m["Nc"], m["Kc"]
    return m


def where(entry: str) -> tuple[str, str]:
    """(family, vendor) folders of an entry."""
    name = entry.partition("@")[0].strip()
    return next(R.REPO.glob(f"parts/*/*/footprints/*/{name}.kicad_mod")).relative_to(R.REPO / "parts").parts[:2]


def choose(entries: list, sizes: list, n: int, rng) -> list[str]:
    """A fixed number of parts per family; inside it a part's chance is 1 / volume."""
    fam, vendor = (np.array(v) for v in zip(*map(where, entries)))
    real = np.array([s.max() > 0 for s in sizes])
    ok = real & np.array([s.max() <= LONGEST for s in sizes])
    present = sorted(set(fam[real]))
    share = {f: SHARE.get(f, RARE.get(f)) for f in present}
    others = [f for f in present if share[f] is None]
    left = max(0.0, 1 - sum(v for v in share.values() if v))
    share = {f: v if v else left / len(others) for f, v in share.items()}
    total = sum(share.values())
    count = {f: max(1, round(v / total * n)) for f, v in share.items()}
    biggest = max(count, key=count.get)
    count[biggest] += n - sum(count.values())

    p = np.array([1 / max(float(np.prod(s)), MIN_VOLUME) if o else 0.0 for s, o in zip(sizes, ok)])
    tiny = np.array([s.max() <= TINY for s in sizes])

    def pick(mask, k):
        q = np.where(mask, p, 0)
        small = q[tiny].sum() / q.sum()
        if TINY_SHARE < small < 1:
            q[tiny] *= TINY_SHARE / small
            q[~tiny] *= (1 - TINY_SHARE) / (1 - small)
        return list(rng.choice(len(entries), k, p=q / q.sum()))

    picks = []
    for f in present:
        k = count[f]
        for family, start, many in FEATURE:
            hits = [i for i, e in enumerate(entries)
                    if fam[i] == f == family and real[i] and (e.partition(" @")[0] + "$").startswith(start)]
            if hits:
                many = min(many, k)
                picks += list(rng.choice(hits, many))
                k -= many
        mine = (fam == f) & ok
        brand = mine & (vendor == "infineon")
        if not mine.any():
            continue
        if f == "mosfets" and brand.any() and (mine & ~brand).any():
            first = math.ceil(k * INFINEON)
            picks += pick(brand, first) + pick(mine & ~brand, k - first)
        else:
            picks += pick(mine, k)
    if len(picks) < n:                              # families with only long parts give up their places
        picks += pick(ok & (fam == biggest), n - len(picks))
    order = sorted(rng.permutation(picks), key=lambda i: sizes[i].max() <= PLANK)   # planks go in first
    return [entries[i] for i in order]


# --------------------------------------------------------------- physics --
def axes() -> np.ndarray:
    """The board's directions: along its front edge, and away from the viewer."""
    a = math.radians(AZIMUTH + 90 + BOARD_TURN)
    return np.array([[math.cos(a), math.sin(a)], [-math.sin(a), math.cos(a)]])


def random_turn(rng):
    q = rng.normal(size=4)
    return q / np.linalg.norm(q)


def shape(m: dict) -> int:
    """A box, or a convex hull for parts that fill little of their box (round ones)."""
    size = m["size"].astype(float)
    half = size / 2
    padded = np.maximum(half, np.minimum(half + 0.15, THIN))
    dirs = np.random.default_rng(0).normal(size=(128, 3))
    dirs = np.vstack([dirs, np.array([d for d in np.ndindex(3, 3, 3) if d != (1, 1, 1)]) - 1.0])   # corners too
    dirs /= np.linalg.norm(dirs, axis=1, keepdims=True)
    P = m["Vo"].reshape(-1, 3)
    P = P[np.unique([(P @ d).argmax() for d in dirs])].astype(float)
    if ConvexHull(P, qhull_options="QJ").volume > 0.82 * np.prod(size):
        return pb.createCollisionShape(pb.GEOM_BOX, halfExtents=padded.tolist())
    return pb.createCollisionShape(pb.GEOM_MESH, vertices=(P * (padded / half)).tolist())


def build(names: list, meshes: dict, seed: int) -> list[int]:
    """The world with the parts stacked in a tower."""
    rng = np.random.default_rng(seed + 1)
    pb.connect(pb.DIRECT)
    pb.setGravity(0, 0, -GRAVITY)
    pb.setPhysicsEngineParameter(fixedTimeStep=STEP, numSolverIterations=30, contactBreakingThreshold=0.02,
                                 deterministicOverlappingPairs=1)
    ground = pb.createMultiBody(0, pb.createCollisionShape(pb.GEOM_PLANE))
    pb.changeDynamics(ground, -1, lateralFriction=1.0, rollingFriction=0.005, spinningFriction=0.005)

    across, deep = axes()
    scale = sum(float(np.prod(meshes[e]["size"])) for e in names) ** (1 / 3)
    tower = (TOWER[0] * scale, TOWER[1] * scale)

    # each part goes to the lowest of a few random places on a height map of those below it
    shapes, ids, cell = {}, [], 1.0
    half = int(max(tower)) + 40
    top = np.zeros((2 * half, 2 * half))
    gy, gx = np.mgrid[-30:31, -30:31] * cell
    for e in names:
        size = meshes[e]["size"]
        r = float(np.linalg.norm(size)) / 2
        dy, dx = np.nonzero(np.hypot(gx, gy) <= max(r * 0.85, 1))
        best, tries = None, 0
        while tries < 12:
            u, v = rng.uniform(-1, 1, 2)
            if u * u + v * v > 1:
                continue
            xy = u * tower[0] * across + v * tower[1] * deep
            i, j = (xy / cell).astype(int) + half
            iy, ix = np.clip(j + dy - 30, 0, 2 * half - 1), np.clip(i + dx - 30, 0, 2 * half - 1)
            h = top[iy, ix].max()
            tries += 1
            if best is None or h < best[0]:
                best = h, xy, iy, ix
        z, xy, iy, ix = best
        turn = random_turn(rng)
        if size.max() > PLANK:                      # laid flat at the bottom, or it sticks out of the heap
            z, xy, yaw = 0.0, -0.25 * tower[1] * deep, math.atan2(across[1], across[0])
            turn = np.array([0, 0, math.sin(yaw / 2), math.cos(yaw / 2)])
            i, j = (xy / cell).astype(int) + half
            iy, ix = np.clip(j + dy - 30, 0, 2 * half - 1), np.clip(i + dx - 30, 0, 2 * half - 1)
        z += 0.3
        top[iy, ix] = z + 1.4 * r
        if e not in shapes:
            shapes[e] = shape(meshes[e])
        mass = float(np.clip(np.prod(size) ** 0.5 / 3, 0.5, 8))     # a narrow range: less sinking
        body = pb.createMultiBody(mass, shapes[e], basePosition=[*xy, z + 0.7 * r],
                                  baseOrientation=turn.tolist(),
                                  useMaximalCoordinates=1)            # far faster for loose bodies
        pb.changeDynamics(body, -1, lateralFriction=0.9, rollingFriction=0.005, spinningFriction=0.005,
                          restitution=0.0, linearDamping=0.02, angularDamping=0.2,
                          activationState=pb.ACTIVATION_STATE_ENABLE_SLEEPING)
        ids.append(body)
    print(f"tower {top.max():.0f} mm high, {2 * tower[0]:.0f} x {2 * tower[1]:.0f} mm", flush=True)
    return ids


def state_file(args) -> Path:
    return CACHE / f"state-{args.n}-{args.seed}.npz"


def simulate(args) -> bool:
    """One burst of physics from the saved state, or from the tower. True when settled."""
    began = time.time()
    CACHE.mkdir(parents=True, exist_ok=True)
    path = state_file(args)
    saved = dict(np.load(path)) if path.exists() and not args.restart else None
    args.restart = False
    if saved and saved["done"]:
        print("already settled")
        return True
    if saved:
        names, step = [str(e) for e in saved["names"]], int(saved["step"])
    else:
        entries = R.everything({})
        R.prepare(entries)
        sizes = [np.load(cached(e))["size"] for e in entries]
        names, step = choose(entries, sizes, args.n, np.random.default_rng(args.seed)), 0
    meshes = {e: load(e) for e in sorted(set(names))}
    ids = build(names, meshes, args.seed)
    for i, body in enumerate(ids if saved else []):
        pb.resetBasePositionAndOrientation(body, saved["pos"][i], saved["quat"][i])
        pb.resetBaseVelocity(body, saved["lin"][i], saved["ang"][i])
    done = False
    while not done and time.time() - began < BURST:
        pb.stepSimulation()
        step += 1
        if step % 45:
            continue
        lin = np.array([pb.getBaseVelocity(i)[0] for i in ids])
        speed = np.linalg.norm(lin, axis=1)
        for i in np.where(speed > 500)[0]:                  # flung out of an overlap: slow it down
            pb.resetBaseVelocity(ids[i], (lin[i] * 500 / speed[i]).tolist())
        t, p99 = step * STEP, np.percentile(speed, 99)
        done = t >= MAX_T or (t >= MIN_T and p99 < CALM)
        if done or step % 180 == 0:
            print(f"  t {t:4.1f} s  speed 99% {p99:6.1f}  max {speed.max():6.0f} mm/s  ({time.time() - began:.0f} s)",
                  flush=True)
    pose = [pb.getBasePositionAndOrientation(i) for i in ids]
    vel = [pb.getBaseVelocity(i) for i in ids]
    pb.disconnect()
    spent = time.time() - began + (float(saved["wall"]) if saved else 0)
    np.savez(path, names=names, step=step, done=done, wall=spent, pos=[p for p, _ in pose],
             quat=[q for _, q in pose], lin=[v for v, _ in vel], ang=[w for _, w in vel])
    print(f"{'settled' if done else 'not settled yet'}: {step * STEP:.1f} s simulated in {spent:.0f} s of wall time")
    return done


def saved_poses(args):
    s = np.load(state_file(args))
    names = [str(e) for e in s["names"]]
    turns = [np.array(pb.getMatrixFromQuaternion(q)).reshape(3, 3) for q in s["quat"]]
    return names, {e: load(e) for e in sorted(set(names))}, list(s["pos"]), turns, s


def check(args) -> None:
    """Numbers about the rest state."""
    names, meshes, pos, turns, s = saved_poses(args)
    low = np.array([(meshes[e]["Vo"].reshape(-1, 3) @ T[2].astype(np.float32)).min() + p[2]
                    for e, p, T in zip(names, pos, turns)])
    keep, _ = lay_board(names, meshes, pos)
    ids = build(names, meshes, args.seed)
    for i, body in enumerate(ids):
        pb.resetBasePositionAndOrientation(body, s["pos"][i], s["quat"][i])
    pb.performCollisionDetection()
    contacts = pb.getContactPoints()
    held = {b for c in contacts if c[8] < 0.15 for b in (c[1], c[2])}
    for b in (b for b in ids if b not in held):     # a fresh world has not made every contact yet
        if any(o != b and pb.getClosestPoints(b, o, 0.15) for o in
               [0] + [o for o, _ in pb.getOverlappingObjects(*pb.getAABB(b))]):
            held.add(b)
    pb.disconnect()
    deep = np.maximum(0, -np.array([c[8] for c in contacts]))
    P = np.array(pos)[keep]
    u, v = (P[:, :2] @ axes().T).T
    print(f"below the floor by > 0.1 mm: {np.mean(low < -0.1):.2%} (lowest {low.min():.2f} mm)")
    print(f"strays left out: {(~keep).sum()}   floating: {sum(b not in held for b in ids)}")
    print(f"penetration over {len(deep)} contacts: worst {deep.max():.2f}, 99% {np.percentile(deep, 99):.2f} mm")
    print(f"heap (98%): {np.ptp(np.percentile(u, [1, 99])):.0f} across, {np.ptp(np.percentile(v, [1, 99])):.0f} deep, "
          f"{np.percentile(P[:, 2], 99):.0f} high (mm)")


def lay_board(names: list, meshes: dict, pos: list) -> tuple[np.ndarray, dict]:
    """Which parts are in the picture, and the board under them. Parts that rolled off it or onto the text are left out."""
    q = np.array(pos)[:, :2] @ axes().T
    r = np.array([0.4 * float(np.linalg.norm(meshes[e]["size"])) for e in names])
    (x0, y0), (x1, y1) = np.percentile(q, [1.5, 98.5], axis=0)
    width = (x1 - x0) * 1.12
    high = TEXT_SHARE * width
    unit, mid = high / 7, (x0 + x1) / 2
    x0, x1, y1 = mid - width / 2, mid + width / 2, y1 + 0.03 * width
    text_y = y0 - 1.25 * high                               # baseline
    y0 = text_y - 0.75 * high
    edge = r + 0.6
    on = (q[:, 0] > x0 + edge) & (q[:, 0] < x1 - edge) & (q[:, 1] > y0 + edge) & (q[:, 1] < y1 - edge)
    half = len(TEXT[0]) * unit / 2 + 1
    on &= ~((abs(q[:, 0] - mid) < half + r) & (q[:, 1] - r < text_y + 1.1 * high))

    outline = box(x0, y0, x1, y1).buffer(-3).buffer(3)
    corners = [Point(x, y) for x in (x0 + 5, x1 - 5) for y in (y0 + 5, y1 - 5)]
    drill, ring = (unary_union([c.buffer(d) for c in corners]) for d in (1.6, 2.8))
    left = mid - len(TEXT[0]) * unit / 2
    letters = unary_union([box(left + m.start() * unit, text_y + (6 - row) * unit,
                               left + m.end() * unit, text_y + (7 - row) * unit)
                           for row, line in enumerate(TEXT) for m in re.finditer("#+", line)])
    sets = [R.flat(outline, 0.0, R.MASK), R.flat(ring.difference(drill), 0.03, R.COPPER),
            R.flat(drill, 0.03, R.HOLE), R.flat(letters, 0.03, R.SILK)]
    rim = np.array(outline.exterior.coords)[::1 if outline.exterior.is_ccw else -1]
    for (ax, ay), (bx, by) in zip(rim, rim[1:]):
        n = np.array([by - ay, ax - bx, 0]) / math.hypot(bx - ax, by - ay)
        lo, hi = -R.BOARD_T, 0
        V = np.array([[(ax, ay, lo), (bx, by, lo), (bx, by, hi)], [(ax, ay, lo), (bx, by, hi), (ax, ay, hi)]])
        sets.append((V, np.broadcast_to(n, V.shape), np.tile(R.EDGE, (2, 1))))
    M = np.eye(3)
    M[:2, :2] = axes()
    V, N, K = (np.concatenate([t[i] for t in sets]) for i in range(3))
    return on, {"Vo": (V @ M).astype(np.float32), "No": (N @ M).astype(np.float32), "Ko": K.astype(np.float32)}


# --------------------------------------------------------------- picture --
@njit(cache=True)
def draw(P, A, K, Z, N, C, W, H):
    """Add triangles to the buffers. P: screen x, y, depth (bigger is closer)."""
    colour = C.shape[0] > 1
    for t in range(len(P)):
        ax, ay, az = P[t, 0, 0], P[t, 0, 1], P[t, 0, 2]
        bx, by, bz = P[t, 1, 0], P[t, 1, 1], P[t, 1, 2]
        cx, cy, cz = P[t, 2, 0], P[t, 2, 1], P[t, 2, 2]
        d = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
        if abs(d) < 1e-12:
            continue
        for j in range(max(0, int(min(ay, by, cy))), min(H - 1, int(max(ay, by, cy))) + 1):
            for i in range(max(0, int(min(ax, bx, cx))), min(W - 1, int(max(ax, bx, cx))) + 1):
                X, Y = i + 0.5, j + 0.5
                u = ((by - cy) * (X - cx) + (cx - bx) * (Y - cy)) / d
                v = ((cy - ay) * (X - cx) + (ax - cx) * (Y - cy)) / d
                w = 1 - u - v
                if u < -1e-4 or v < -1e-4 or w < -1e-4:
                    continue
                z = u * az + v * bz + w * cz
                k = j * W + i
                if z > Z[k]:
                    Z[k] = z
                    if colour:
                        for c in range(3):
                            N[k, c] = u * A[t, 0, c] + v * A[t, 1, c] + w * A[t, 2, c]
                            C[k, c] = K[t, c]


@njit(cache=True)
def occlusion(Z, W, H, radius, s):
    """Share of the light from the sky that reaches each pixel, judged from the depths around it."""
    out = np.ones(W * H, np.float32)
    for j in range(H):
        for i in range(W):
            z = Z[j * W + i]
            if z < -1e8:
                continue
            total = 0.0
            turn = ((i * 7 + j * 13) % 16) * 0.39
            for t in range(20):
                r = radius * math.sqrt((t + 0.5) / 20)
                g = t * 2.39996 + turn
                x, y = int(i + r * math.cos(g)), int(j + r * math.sin(g))
                if 0 <= x < W and 0 <= y < H:
                    rise = (Z[y * W + x] - z) - 0.3 * r / s
                    if 0 < rise < 14:
                        total += min(1.0, rise / (r / s + 0.3))
            out[j * W + i] = max(0.0, 1 - total / 20 * 1.3)
    return out


def picture(meshes: list, pos: list, turns: list, ss: int = 2) -> np.ndarray:
    """RGBA picture (uint8) of the placed meshes; under the board only its shadow shows."""
    a, e = math.radians(AZIMUTH), math.radians(ELEVATION)
    look = np.array([-math.cos(e) * math.cos(a), -math.cos(e) * math.sin(a), -math.sin(e)])
    right = np.cross(look, [0, 0, 1])
    right /= np.linalg.norm(right)
    M = np.stack([right, np.cross(right, look), -look]).astype(np.float32)
    L = (np.array(SUN) / np.linalg.norm(SUN)).astype(np.float32)
    lr = np.cross(L, [0, 1, 0])
    lr /= np.linalg.norm(lr)
    LM = np.stack([lr, np.cross(L, lr), L]).astype(np.float32)

    def world(tag):
        for m, p, T in zip(meshes, pos, turns):
            if f"V{tag}" in m:
                T = T.astype(np.float32)
                yield m[f"V{tag}"] @ T.T + p.astype(np.float32), m[f"N{tag}"] @ T.T, m[f"K{tag}"]

    lo, hi, llo, lhi = (np.full(3, v) for v in (1e9, -1e9, 1e9, -1e9))
    for V, _, _ in world("o"):
        Q, QL = V.reshape(-1, 3) @ M.T, V.reshape(-1, 3) @ LM.T
        lo, hi = np.minimum(lo, Q.min(0)), np.maximum(hi, Q.max(0))
        llo, lhi = np.minimum(llo, QL.min(0)), np.maximum(lhi, QL.max(0))
    W, H = WIDTH * ss, HEIGHT * ss
    cen = (lo + hi) / 2
    s = min(W / (hi[0] - lo[0]), H / (hi[1] - lo[1])) * 0.97
    S = 5000
    llo[:2] -= 6
    lhi[:2] += 6
    ks = S * 0.98 / max(lhi[0] - llo[0], lhi[1] - llo[1])

    Z, N, C = np.full(W * H, -1e9, np.float32), np.zeros((W * H, 3), np.float32), np.zeros((W * H, 3), np.float32)
    ZL, none = np.full(S * S, -1e9, np.float32), np.zeros((1, 3), np.float32)

    def add(tag):
        for V, A, K in world(tag):
            Q = V @ M.T
            P = np.stack([(Q[..., 0] - cen[0]) * s + W / 2, H / 2 - (Q[..., 1] - cen[1]) * s, Q[..., 2]], -1)
            draw(P.astype(np.float32), A, K, Z, N, C, W, H)
            QL = V @ LM.T
            PL = np.stack([(QL[..., 0] - llo[0]) * ks + 10, (QL[..., 1] - llo[1]) * ks + 10, QL[..., 2]], -1)
            draw(PL.astype(np.float32), A, K, ZL, none, none, S, S)

    def shadow(q, spread, taps=16):
        """Share of the sun each point sees."""
        lx, ly = (q[:, 0] - llo[0]) * ks + 10, (q[:, 1] - llo[1]) * ks + 10
        lit = np.zeros(len(q), np.float32)
        for t in range(taps):
            r, g = spread * ks * math.sqrt((t + 0.5) / taps), t * 2.39996
            ix = np.clip((lx + r * math.cos(g)).astype(np.int32), 0, S - 1)
            iy = np.clip((ly + r * math.sin(g)).astype(np.int32), 0, S - 1)
            lit += ZL[iy * S + ix] < q[:, 2] + 0.25
        return lit / taps

    half = (L - look) / np.linalg.norm(L - look)
    fill = M[0] * 0.8 + M[2] * 0.6                              # a weak second light from the right
    fill = fill / np.linalg.norm(fill)

    def shade():
        img = np.zeros((H * W, 4), np.uint8)
        sky = occlusion(Z, W, H, 2.2 * s, s)
        for start in range(0, W * H, 600_000):
            hit = start + np.where(Z[start:start + 600_000] > -1e8)[0]
            if not len(hit):
                continue
            px, py = (hit % W + 0.5).astype(np.float32), (hit // W + 0.5).astype(np.float32)
            at = np.stack([(px - W / 2) / s + cen[0], (H / 2 - py) / s + cen[1], Z[hit]], -1).astype(np.float32) @ M
            n = N[hit]
            n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
            n[(n @ -look.astype(np.float32)) < 0] *= -1
            lit = shadow((at + n * 0.08) @ LM.T, 0.45)
            k, ao = C[hit], sky[hit]
            metal = k.min(1) > 0.45
            h = np.clip(n @ half.astype(np.float32), 0, 1)
            shine = np.where(metal, 0.40 * h ** 30, 0.13 * h ** 24) * lit
            light = ((0.34 + 0.30 * (0.5 + 0.5 * n[:, 2])) * (0.35 + 0.65 * ao)
                     + 0.68 * np.clip(n @ L, 0, 1) * lit
                     + 0.14 * np.clip(n @ fill.astype(np.float32), 0, 1) * ao)
            rgb = k * (light * np.where(metal, 0.88, 1.0))[:, None] + shine[:, None]
            img[hit, :3] = (np.clip(rgb, 0, 1) * 255 + 0.5).astype(np.uint8)
            img[hit, 3] = 255
        # the ground: black, as opaque as it is shaded
        look32 = look.astype(np.float32)
        for start in range(0, W * H, 600_000):
            miss = start + np.where(Z[start:start + 600_000] <= -1e8)[0]
            if not len(miss):
                continue
            px, py = (miss % W + 0.5).astype(np.float32), (miss // W + 0.5).astype(np.float32)
            at = np.stack([(px - W / 2) / s + cen[0], (H / 2 - py) / s + cen[1],
                           np.zeros_like(px)], -1).astype(np.float32) @ M
            at += look32 * ((-R.BOARD_T - at[:, 2]) / look32[2])[:, None]
            dark = 1 - shadow(at @ LM.T, 2.5, 24)
            img[miss, 3] = (dark * 0.34 * 255 + 0.5).astype(np.uint8)
        return Image.fromarray(img.reshape(H, W, 4), "RGBA")

    add("o")
    img = shade()
    if any("Vc" in m for m in meshes):
        add("c")
        img = Image.blend(img, shade(), R.CLEAR_ALPHA)
    return np.asarray(img.convert("RGBa").resize((WIDTH, HEIGHT), Image.BOX).convert("RGBA"))


def draw_pile(args) -> None:
    global WIDTH, HEIGHT
    WIDTH, HEIGHT = args.size, round(args.size * 0.62)
    names, meshes, pos, turns, s = saved_poses(args)
    if not s["done"]:
        print("the pile has not settled yet")
    on, board = lay_board(names, meshes, pos)
    keep = np.where(on)[0]
    counts, infineon = {}, 0
    for i in keep:
        f, vendor = where(names[i])
        counts[f] = counts.get(f, 0) + 1
        infineon += f == "mosfets" and vendor == "infineon"
    print(f"{len(keep)} of {len(names)} parts in the picture, {infineon} Infineon MOSFETs: "
          + ", ".join(f"{f} {c}" for f, c in sorted(counts.items(), key=lambda x: -x[1])))
    t = time.time()
    img = picture([board] + [meshes[names[i]] for i in keep], [np.zeros(3)] + [pos[i] for i in keep],
                  [np.eye(3)] + [turns[i] for i in keep])
    im = Image.fromarray(img, "RGBA")
    x0, y0, x1, y1 = im.getchannel("A").point(lambda v: 255 if v > 8 else 0).getbbox()
    im = im.crop((max(0, x0 - 8), max(0, y0 - 8), min(im.width, x1 + 8), min(im.height, y1 + 8)))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    im.save(args.out)
    tris = sum(len(meshes[names[i]]["Vo"]) for i in keep)
    print(f"{args.out}  {im.width} x {im.height}, {tris / 1e6:.1f} M triangles, drawn in {time.time() - t:.0f} s")


def main() -> None:
    ap = argparse.ArgumentParser(description="Draw a pile of the library's parts.")
    ap.add_argument("-n", type=int, default=4000, help="number of parts")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--out", type=Path, default=R.REPO / "docs" / "renders" / "pile.png")
    ap.add_argument("--size", type=int, default=WIDTH, help="picture width")
    ap.add_argument("--restart", action="store_true", help="forget the saved poses")
    only = ap.add_mutually_exclusive_group()
    for flag in ("simulate", "draw", "check"):
        only.add_argument(f"--{flag}", action="store_true")
    args = ap.parse_args()
    R.quiet()
    if args.draw:
        draw_pile(args)
    elif args.check:
        check(args)
    elif args.simulate:
        simulate(args)
    else:
        while not simulate(args):
            pass
        check(args)
        draw_pile(args)


if __name__ == "__main__":
    main()
