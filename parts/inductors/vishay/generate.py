#!/usr/bin/env python3
"""Generate the KiCad library for Vishay IHLP, IHLE and IHTH power inductors.

Reads data/packages.toml, data/series.toml and data/parts/<series>.csv and
writes, next to this file:

    symbols/Vishay_Inductors.kicad_sym       one symbol per part number
    footprints/Vishay_Inductors.pretty/      one footprint per package
    data/generated/solder.json               input for make_models.py

Python 3.11+, standard library only.

    python parts/inductors/vishay/generate.py
"""
from __future__ import annotations

import argparse
import csv
import math
import sys
import tomllib
from dataclasses import dataclass, replace
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(REPO))
from common import kicad as g  # noqa: E402
from common.inductor import amps, base_name, base_symbol, field_rows, inductance_text, wrap_graphics  # noqa: E402

MAKER = "Vishay"
LIB = "Vishay_Inductors"
MODEL_ROOT = f"${{GIGALIB_DIR}}/{HERE.relative_to(REPO).as_posix()}/3dmodels"
FIELDS = set(g.Package.__dataclass_fields__)
HOLE_CLEAR = 0.2      # hole over the largest lead, IPC-2221 level B
RING = 0.3            # annular ring


@dataclass(frozen=True)
class Part:
    series: str
    package: g.Package
    mpn: str
    s: dict            # entry of series.toml
    row: dict          # line of the series' csv

    @property
    def uh(self) -> float:
        return float(self.row["inductance_uH"])

    @property
    def shield(self) -> bool:
        return self.series.startswith("IHLE")


def inductance_code(uh: float) -> str:
    """0.047 -> 47N, 0.1 -> R10, 1.0 -> 1R0, 10 -> 100, 22 -> 220."""
    if uh < 0.1:
        return f"{round(uh * 1000)}N"
    if uh < 1:
        return "R" + f"{uh:.2f}"[2:]
    if uh < 10:
        return f"{uh:.1f}".replace(".", "R")
    exp = int(math.floor(math.log10(uh))) - 1
    return f"{round(uh / 10**exp):d}{exp}"


def make_package(name: str, p: dict) -> g.Package:
    kw = {k: v for k, v in p.items() if k in FIELDS}
    kw["model_scale"] = tuple(p.get("model_scale", (1, 1, 1)))
    if isinstance(p.get("outline"), list):
        kw["outline"] = tuple(p["outline"])
    pads = []
    for d in p.get("pads", []):
        d = dict(d)
        if "lead" in d:                                # through hole: from the lead diameter
            hole = math.ceil(round((d.pop("lead") + p["lead_tol"] + HOLE_CLEAR) / 0.05, 6)) * 0.05
            d.update(drill=round(hole, 2), w=round(hole + 2 * RING, 2), h=round(hole + 2 * RING, 2))
        pads.append(tuple(sorted(d.items())))
    return g.Package(name=name, manufacturer=MAKER, **{**kw, "pads": tuple(pads)})


def load() -> list[Part]:
    data = HERE / "data"
    raw = tomllib.loads((data / "packages.toml").read_text())["packages"]
    variants = {name: {float(v["l_uH"]): make_package(f"{name}_{g.num(v['l_uH'])}uH", {**p, **v})
                       for v in p["variants"]} for name, p in raw.items() if "variants" in p}
    packages = {name: make_package(name, p) for name, p in raw.items() if name not in variants}
    parts = []
    for series, s in tomllib.loads((data / "series.toml").read_text())["series"].items():
        rows = (data / "parts" / f"{series}.csv").read_text().splitlines()
        for row in csv.DictReader(r for r in rows if not r.startswith("#")):
            uh = float(row["inductance_uH"])
            name = s["package"]
            if uh <= s.get("low_l_max_uH", 0) + 1e-9:
                name = s["low_l_package"]
            pkg = variants[name].get(uh) if name in variants else packages[name]
            if pkg is None:
                raise SystemExit(f"{series}: no {name} lead positions for {uh} uH")
            parts.append(Part(series, pkg, s["mpn"].format(L=inductance_code(uh)), s, row))
    return parts


def part_symbol(p: Part) -> str:
    P, r, s = g.symbol_property, p.row, p.s
    L = inductance_text(p.uh)
    isat, iheat = amps(r["isat_A"]), amps(r["iheat_A"])
    dcr = f"DCR {r['dcr_typ_mOhm']} mOhm typ" if r["dcr_typ_mOhm"] else f"DCR {r['dcr_max_mOhm']} mOhm max"
    auto = s["grade"] == "Automotive"
    desc = ", ".join(x for x in (
        f"{L} 20% {p.series}", isat and f"Isat {isat} A", iheat and f"Iheat {iheat} A", dcr, f"{p.package.size_text} mm") if x)
    rated = [float(x) for x in (isat, iheat) if x]
    fields = [("Manufacturer", "Vishay Dale"), ("MPN", p.mpn), ("Inductance", L), ("Tolerance", "20%"),
              ("Isat", isat and f"{isat} A"), ("Iheat", iheat and f"{iheat} A"),
              ("DCR typ", r["dcr_typ_mOhm"] and f"{r['dcr_typ_mOhm']} mOhm"),
              ("DCR max", r["dcr_max_mOhm"] and f"{r['dcr_max_mOhm']} mOhm"),
              ("SRF", r["srf_MHz"] and f"{r['srf_MHz']} MHz"),
              ("Size", f"{p.package.size_text} mm"), ("Operating temperature", s["temp"]), ("Series", p.series),
              ("AEC-Q200", "yes" if auto else "")]
    ref, val, spec = field_rows(p.shield)
    return (
        f"\t(symbol {g.q(p.mpn)}\n\t\t(extends {g.q(base_name(MAKER, p.shield))})\n"
        + P("Reference", "L", 0, ref, hidden=False)
        + P("Value", p.mpn, 0, val, hidden=False)
        + P("Footprint", f"{LIB}:{p.package.footprint}", 0, 0)
        + P("Datasheet", s["datasheet"], 0, 0)
        + P("Description", desc, 0, 0)
        + P("Spec", f"{L} {g.num(min(rated))}A" if rated else L, 0, spec, hidden=False)
        + "".join(P(k, v, 0, 0) for k, v in fields if v)
        + P("ki_keywords", f"inductor choke Vishay {p.series} {s['grade']}" + (" AEC-Q200" if auto else ""), 0, 0)
        + "\t)\n"
    )


def pad_text(pkg: g.Package) -> str:
    out = ""
    for p in g.pad_list(pkg):
        head = f"\t(pad {g.q(p['num'])} "
        at = f"(at {g.f(p['x'])} {g.f(p['y'])}) (size {g.f(p['w'])} {g.f(p['h'])})"
        if "drill" in p:
            shape = "rect" if p["num"] == "1" else "circle"
            out += (f"{head}thru_hole {shape} {at} (drill {g.f(p['drill'])})\n"
                    f"\t\t(layers \"*.Cu\" \"*.Mask\") (uuid {g.q(g.uid())}))\n")
        else:
            ratio = g.pad_rrect(p, pkg).r / min(p["w"], p["h"])
            out += (f"{head}smd roundrect {at}\n"
                    f"\t\t(layers \"F.Cu\" \"F.Paste\" \"F.Mask\") (roundrect_rratio {ratio:.6g}) "
                    f"(uuid {g.q(g.uid())}))\n")
    return out


def footprint(pkg: g.Package, series: list[str], model_dir: str) -> str:
    g.uid_scope(pkg.footprint)
    if pkg.pads:
        graphics, cy = g.multi_wrap_graphics(pkg)
    else:
        ox, oy, r = g.outline_of(pkg)
        graphics, cy = wrap_graphics(replace(pkg, outline=(ox, oy), outline_radius=r))
    descr = (f"Vishay {pkg.name} power inductor, {g.num(pkg.body_w)}x{g.num(pkg.body_l)} mm body, "
             f"{g.num(pkg.height, 1)} mm max height ({', '.join(series)})"
             + ("" if pkg.tht else ", Vishay recommended land pattern")
             + (", pads 3 and 4 are the e-field shield, connect to ground" if series[0].startswith("IHLE") else "")
             + (", pads 3 and up are support leads, leave unconnected" if pkg.tht and len(pkg.pads) > 2 else ""))
    sx, sy, sz = pkg.model_scale
    text = (
        f"(footprint {g.q(pkg.footprint)}\n\t(version {g.FP_VERSION})\n\t(generator {g.q(g.GENERATOR)})\n"
        f"\t(generator_version \"1.0\")\n\t(layer \"F.Cu\")\n"
        f"\t(descr {g.q(descr)})\n"
        f"\t(tags {g.q(f'inductor Vishay {pkg.name}')})\n"
        f"\t(attr {'through_hole' if pkg.tht else 'smd'})\n"
        + g.fp_text("Reference", "REF**", -(cy + 1.0), "F.SilkS")
        + g.fp_text("Value", pkg.footprint, cy + 1.0, "F.Fab")
        + g.fp_text("user", "${REFERENCE}", 0, "F.Fab")
        + graphics + pad_text(pkg)
        + f"\t(model {g.q(model_dir.rstrip('/') + '/' + pkg.model)}\n"
          f"\t\t(offset (xyz 0 0 0)) (scale (xyz {g.f(sx)} {g.f(sy)} {g.f(sz)})) "
          f"(rotate (xyz 0 0 {g.f(pkg.model_rotate)})))\n"
        + ")\n"
    )
    # leadframe terminals: a low solder fillet
    return text if pkg.tht else g.split_paste(g.with_solder(text, model_dir, min(0.2 * pkg.height, 0.5)))


def main() -> None:
    ap = argparse.ArgumentParser(description="Generate the Vishay power inductor library.")
    ap.add_argument("--out", type=Path, default=HERE, help="write symbols/ and footprints/ here instead")
    ap.add_argument("--3d-path", dest="model_root", default=MODEL_ROOT,
                    help="model folder written into the footprints")
    args = ap.parse_args()
    parts = load()
    mpns = [p.mpn for p in parts]
    if len(mpns) != len(set(mpns)):
        raise SystemExit(f"duplicate part numbers: {sorted({m for m in mpns if mpns.count(m) > 1})}")
    symdir, fpdir, gen = args.out / "symbols", args.out / "footprints" / f"{LIB}.pretty", args.out / "data" / "generated"
    for d in (symdir, fpdir, gen):
        d.mkdir(parents=True, exist_ok=True)
    (symdir / f"{LIB}.kicad_sym").write_text(
        f"(kicad_symbol_lib\n\t(version {g.SYM_VERSION})\n\t(generator {g.q(g.GENERATOR)})\n"
        f'\t(generator_version "1.0")\n{base_symbol(MAKER)}{base_symbol(MAKER, shield=True)}'
        + "".join(map(part_symbol, parts)) + ")\n")
    for old in fpdir.glob("*.kicad_mod"):
        old.unlink()
    by_pkg: dict[str, list[Part]] = {}
    for p in parts:
        by_pkg.setdefault(p.package.name, []).append(p)
    for ps in by_pkg.values():
        pkg = ps[0].package
        (fpdir / f"{pkg.footprint}.kicad_mod").write_text(
            footprint(pkg, sorted({p.series for p in ps}), f"{args.model_root.rstrip('/')}/{LIB}.3dshapes"))
    g.write_solder_manifest(gen / "solder.json", [ps[0].package.footprint for ps in by_pkg.values()])
    print(f"{LIB}: {len(parts)} inductors in {len({p.series for p in parts})} series, {len(by_pkg)} footprints")


if __name__ == "__main__":
    main()
