#!/usr/bin/env python3
"""Build the Coilcraft inductor 3D models, and the solder models. Run generate.py first; it writes
data/generated/solder.json.

Most start from Coilcraft's own models, which are not in the repository. Put these in one folder:
  CoilcraftPCB.PcbLib    "Models for Altium Designer" on https://www.coilcraft.com/en-us/models/mechanical/
  Coilcraft-*.step       the single models named in data/models.toml, from the same page
Their lettering is replaced with ours, and the windings that they draw as a plain cylinder become turns of flat wire,
as many as the DC resistance suggests. Moulded parts they have no model of are drawn from the datasheet's dimensions.
The library models say CoilCraft and the series; mark_models.py prints a part's number and ratings.

    pip install cadquery-ocp shapely olefile
    python parts/inductors/coilcraft/make_models.py <folder>            # missing models only
    python parts/inductors/coilcraft/make_models.py <folder> --force
"""
from __future__ import annotations

import argparse
import tempfile
import tomllib
from multiprocessing import Pool
from pathlib import Path

import coilcraft_step as cs
import generate
from common.kicad import pad_list
from common.solder import build_all
from common.step import box, rounded
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.Message import Message, Message_Gravity
from OCP.TopAbs import TopAbs_FACE, TopAbs_SOLID

HERE = Path(__file__).resolve().parent
MODELS = HERE / "3dmodels" / f"{generate.LIB}.3dshapes"
FOOT = 0.1           # the terminals stand this far below a moulded body, as in Coilcraft's XAL models

EDGE = 0.4           # a lead may stick out over its pad by this much


def dcr(part: generate.Part) -> float:
    return float(part.row["dcr_typ_mOhm"] or part.row["dcr_max_mOhm"])


def moulded(pkg) -> list:
    """A moulded block on two terminals. Coilcraft's models have the terminals 0.1 to 0.2 mm smaller than the pads."""
    x, y = pkg.body_l / 2, pkg.body_w / 2
    body = rounded(box(-x, -y, FOOT, x, y, pkg.height), 0.03 * min(pkg.body_l, pkg.body_w))
    feet = []
    for p in pad_list(pkg):
        px, w, h = min(p["w"] / 2 - 0.09, x), p["w"] / 2 - 0.09, min(p["h"] / 2 - 0.15, y - 0.05)
        lo, hi = max(p["x"] - w, 0.05 - x), min(p["x"] + w, x - 0.05)
        feet.append(box(lo, -h, 0, hi, h, 2 * FOOT if px else FOOT))
    for foot in feet:
        body = BRepAlgoAPI_Cut(body, foot).Shape()
    return [(cs.explore(s, TopAbs_SOLID)[0], [(f, c) for f in cs.explore(cs.explore(s, TopAbs_SOLID)[0], TopAbs_FACE)])
            for s, c in [(body, cs.BODY)] + [(foot, cs.TIN) for foot in feet]]


def load(step: bytes) -> list:
    with tempfile.NamedTemporaryFile(suffix=".step") as tmp:
        Path(tmp.name).write_bytes(step)
        return cs.read(Path(tmp.name))


def build(job: tuple) -> str:
    for printer in Message.DefaultMessenger_s().Printers():
        printer.SetTraceLevel(Message_Gravity.Message_Fail)
    pkg, series, resistance, m, step, like = job
    if m is None:
        solids = moulded(pkg)
    else:
        solids = load(step)
        if like:
            solids = cs.paint(solids, load(like))
        leads = tuple((p["x"] - p["w"] / 2 - EDGE, -p["y"] - p["h"] / 2 - EDGE, p["x"] + p["w"] / 2 + EDGE,
                       -p["y"] + p["h"] / 2 + EDGE) for p in pad_list(pkg)) if m.get("leads") else ()
        solids = cs.clean(solids, m.get("turn", 0), m.get("board", 0.0) if pkg.tht else None, m.get("drop", 0.0), leads)
        if m.get("coil"):
            coil = cs.find_coil(solids)
            solids = cs.make_room(solids, coil) + [cs.winding(coil, cs.turns(coil, resistance))]
    cs.write(solids + cs.printing(solids, ["CoilCraft"], [series], bool(m and m.get("side"))), MODELS / pkg.model)
    return pkg.name


def main() -> None:
    ap = argparse.ArgumentParser(description="Build the Coilcraft inductor 3D models.")
    ap.add_argument("folder", type=Path, help="folder with Coilcraft's files")
    ap.add_argument("--force", action="store_true", help="rebuild models that already exist")
    ap.add_argument("--only", nargs="+", help="only these packages")
    args = ap.parse_args()
    vendor = cs.altium_models(args.folder / "CoilcraftPCB.PcbLib")
    vendor |= {f.name.upper(): f.read_bytes() for f in args.folder.glob("Coilcraft-*") if f.is_file()}
    table = tomllib.loads((HERE / "data" / "models.toml").read_text())["models"]
    users: dict = {}
    for p in generate.load():
        users.setdefault(p.package, []).append(p)
    jobs = []
    for pkg, parts in users.items():
        if ((MODELS / pkg.model).exists() and not args.force) or (args.only and pkg.name not in args.only):
            continue
        m = table.get(pkg.name)
        middle = sorted(map(dcr, parts))[len(parts) // 2]
        step, like = (vendor[m[k].upper()] if m and k in m else None for k in ("file", "paint"))
        jobs.append((pkg, parts[0].series, middle, m, step, like))
    with Pool() as pool:
        for name in pool.imap_unordered(build, jobs):
            print(name, flush=True)
    n = build_all(HERE / "data" / "generated" / "solder.json", HERE / "3dmodels", args.force)
    print(f"{len(jobs)} part models, {n} solder models written")


if __name__ == "__main__":
    main()
