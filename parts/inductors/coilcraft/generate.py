#!/usr/bin/env python3
"""Generate the KiCad library for Coilcraft power inductors.

Reads data/packages.toml, data/series.toml and data/parts/<series>.csv and
writes, next to this file:

    symbols/Coilcraft_Inductors.kicad_sym    one symbol per part number
    footprints/Coilcraft_Inductors.pretty/   one footprint per package
    data/generated/solder.json               input for make_models.py

Python 3.11+, standard library only.

    python parts/inductors/coilcraft/generate.py
"""
from __future__ import annotations

import csv
import re
import sys
import tomllib
from dataclasses import dataclass, replace
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(REPO))
from common import kicad as g  # noqa: E402
from common.inductor import amps, base_name, base_symbol, field_rows, inductance_text, wrap_graphics  # noqa: E402

MAKER = "Coilcraft"
LIB = "Coilcraft_Inductors"
MODELS = f"${{GIGALIB_DIR}}/{HERE.relative_to(REPO).as_posix()}/3dmodels/{LIB}.3dshapes"
TOLERANCE = {"J": "5%", "K": "10%", "M": "20%", "N": "30%"}

POLY: dict[str, list] = {}      # package: outline of the right pad, where it isn't a rectangle


@dataclass(frozen=True)
class Part:
    series: str
    package: g.Package
    s: dict            # entry of series.toml
    row: dict          # line of the series' csv

    @property
    def mpn(self) -> str:
        return self.row["mpn"]

    @property
    def uh(self) -> float:
        return float(self.row["inductance_uH"])

    @property
    def tolerance(self) -> str:
        return TOLERANCE[re.search(r"-\d{3}([JKMN])", self.mpn)[1]]


def make_package(name: str, p: dict) -> g.Package:
    p = dict(p)
    pads = tuple(tuple(sorted(d.items())) for d in p.get("pads", []))
    if "pad_poly" in p:
        half = p.pop("pad_poly")
        POLY[name] = [tuple(q) for q in half] + [(x, -y) for x, y in reversed(half)]
        p["pad_radius"] = 1e-3                          # its corners are sharp
    scale = tuple(p.get("model_scale", (1, 1, 1)))
    pkg = g.Package(name=name, manufacturer=MAKER, **{**p, "pads": pads, "model_scale": scale})
    return replace(pkg, model=f"{pkg.footprint}.step")


def load() -> list[Part]:
    data = HERE / "data"
    packages = {name: make_package(name, p)
                for name, p in tomllib.loads((data / "packages.toml").read_text())["packages"].items()}
    parts = []
    for series, s in tomllib.loads((data / "series.toml").read_text())["series"].items():
        rows = (data / "parts" / f"{series}.csv").read_text().splitlines()
        for row in csv.DictReader(r for r in rows if not r.startswith("#")):
            name = s.get("package", series)
            if "packages" in s:
                name = next(p for top, p in s["packages"].items() if float(row["inductance_uH"]) <= float(top))
            parts.append(Part(series, packages[name], s, row))
    return parts


def part_symbol(p: Part) -> str:
    P, r, s = g.symbol_property, p.row, p.s
    L = inductance_text(p.uh)
    isat, iheat = amps(r["isat_A"]), amps(r["iheat_A"])
    drop = f"{s['isat_drop']}% drop" if isat and "isat_drop" in s else ""
    dcr = f"DCR {r['dcr_typ_mOhm']} mOhm typ" if r["dcr_typ_mOhm"] else f"DCR {r['dcr_max_mOhm']} mOhm max"
    desc = ", ".join(x for x in (
        f"{L} {p.tolerance} {p.series}", isat and f"Isat {isat} A" + (f" ({drop})" if drop else ""),
        iheat and f"Iheat {iheat} A", dcr, f"{p.package.size_text} mm") if x)
    rated = [float(x) for x in (isat, iheat) if x]
    fields = [("Manufacturer", MAKER), ("MPN", p.mpn), ("Inductance", L), ("Tolerance", p.tolerance),
              ("Isat", isat and f"{isat} A"), ("Isat at", drop), ("Iheat", iheat and f"{iheat} A"),
              ("DCR typ", r["dcr_typ_mOhm"] and f"{r['dcr_typ_mOhm']} mOhm"),
              ("DCR max", r["dcr_max_mOhm"] and f"{r['dcr_max_mOhm']} mOhm"),
              ("SRF", r["srf_MHz"] and f"{r['srf_MHz']} MHz"),
              ("Size", f"{p.package.size_text} mm"), ("Operating temperature", s.get("temp", "")),
              ("Series", p.series), ("AEC-Q200", "yes")]
    ref, val, spec = field_rows()
    return (
        f"\t(symbol {g.q(p.mpn)}\n\t\t(extends {g.q(base_name(MAKER))})\n"
        + P("Reference", "L", 0, ref, hidden=False)
        + P("Value", p.mpn, 0, val, hidden=False)
        + P("Footprint", f"{LIB}:{p.package.footprint}", 0, 0)
        + P("Datasheet", s["datasheet"], 0, 0)
        + P("Description", desc, 0, 0)
        + P("Spec", f"{L} {g.num(min(rated))}A" if rated else L, 0, spec, hidden=False)
        + "".join(P(k, v, 0, 0) for k, v in fields if v)
        + P("ki_keywords", f"inductor choke Coilcraft {p.series} Automotive AEC-Q200", 0, 0)
        + "\t)\n"
    )


def poly_pads(poly: list) -> str:
    """Two pads of this outline, the left one mirrored."""
    outer, inner, out = poly[0][0], poly[len(poly) // 2 - 1][0], ""
    mid = (outer + inner) / 2
    for num, side in (("1", -1), ("2", 1)):
        pts = " ".join(f"(xy {g.f(side * (x - mid))} {g.f(y)})" for x, y in poly)
        out += (f"\t(pad \"{num}\" smd custom (at {g.f(side * mid)} 0) (size 0.5 0.5)\n"
                f"\t\t(layers \"F.Cu\" \"F.Paste\" \"F.Mask\")\n\t\t(options (clearance outline) (anchor rect))\n"
                f"\t\t(primitives (gr_poly (pts {pts}) (width 0) (fill yes))) (uuid {g.q(g.uid())}))\n")
    return out


def pad_text(pkg: g.Package) -> str:
    if pkg.name in POLY:
        return poly_pads(POLY[pkg.name])
    out = ""
    for p in g.pad_list(pkg):
        head = f"\t(pad {g.q(p['num'])} "
        at = f"(at {g.f(p['x'])} {g.f(p['y'])}) (size {g.f(p['w'])} {g.f(p['h'])})"
        if "drill" in p:
            drill = f"oval {g.f(p['slot_w'])} {g.f(p['slot_h'])}" if "slot_w" in p else g.f(p["drill"])
            shape = "rect" if p["num"] == "1" else "oval" if "slot_w" in p else "circle"
            out += (f"{head}thru_hole {shape} {at} (drill {drill})\n"
                    f"\t\t(layers \"*.Cu\" \"*.Mask\") (uuid {g.q(g.uid())}))\n")
        else:
            ratio = g.pad_rrect(p, pkg).r / min(p["w"], p["h"])
            out += (f"{head}smd roundrect {at}\n"
                    f"\t\t(layers \"F.Cu\" \"F.Paste\" \"F.Mask\") (roundrect_rratio {ratio:.6g}) "
                    f"(uuid {g.q(g.uid())}))\n")
    return out


def footprint(pkg: g.Package, series: list[str]) -> str:
    g.uid_scope(pkg.footprint)
    if pkg.pads:
        graphics, cy = g.multi_wrap_graphics(pkg)
    else:
        ox, oy, r = g.outline_of(pkg)
        graphics, cy = wrap_graphics(replace(pkg, outline=(ox, oy), outline_radius=r))
    mounting = any(p["num"] == "MP" for p in g.pad_list(pkg))
    descr = (f"Coilcraft {pkg.name} power inductor, {g.num(pkg.body_w)}x{g.num(pkg.body_l)} mm body, "
             f"{g.num(pkg.height, 1)} mm max height ({', '.join(series)}), Coilcraft recommended land pattern"
             + (", pad MP is for mounting only" if mounting else ""))
    text = (
        f"(footprint {g.q(pkg.footprint)}\n\t(version {g.FP_VERSION})\n\t(generator {g.q(g.GENERATOR)})\n"
        f"\t(generator_version \"1.0\")\n\t(layer \"F.Cu\")\n"
        f"\t(descr {g.q(descr)})\n"
        f"\t(tags {g.q(f'inductor Coilcraft {pkg.name}')})\n"
        f"\t(attr {'through_hole' if pkg.tht else 'smd'})\n"
        + g.fp_text("Reference", "REF**", -(cy + 1.0), "F.SilkS")
        + g.fp_text("Value", pkg.footprint, cy + 1.0, "F.Fab")
        + g.fp_text("user", "${REFERENCE}", 0, "F.Fab")
        + graphics + pad_text(pkg)
        + f"\t(model {g.q(f'{MODELS}/{pkg.model}')}\n"
          f"\t\t(offset (xyz 0 0 0)) (scale (xyz {' '.join(map(g.f, pkg.model_scale))})) (rotate (xyz 0 0 0)))\n"
        + ")\n"
    )
    # no solder model for the C-shaped pads: it is made from rectangles
    if pkg.tht or pkg.name in POLY:
        return text
    return g.split_paste(g.with_solder(text, MODELS, min(0.2 * pkg.height, 0.5)))


def main() -> None:
    parts = load()
    mpns = [p.mpn for p in parts]
    if len(mpns) != len(set(mpns)):
        raise SystemExit(f"duplicate part numbers: {sorted({m for m in mpns if mpns.count(m) > 1})}")
    symdir, fpdir, gen = HERE / "symbols", HERE / "footprints" / f"{LIB}.pretty", HERE / "data" / "generated"
    for d in (symdir, fpdir, gen):
        d.mkdir(parents=True, exist_ok=True)
    (symdir / f"{LIB}.kicad_sym").write_text(
        f"(kicad_symbol_lib\n\t(version {g.SYM_VERSION})\n\t(generator {g.q(g.GENERATOR)})\n"
        f'\t(generator_version "1.0")\n{base_symbol(MAKER)}' + "".join(map(part_symbol, parts)) + ")\n")
    for old in fpdir.glob("*.kicad_mod"):
        old.unlink()
    by_pkg: dict[g.Package, list[Part]] = {}
    for p in parts:
        by_pkg.setdefault(p.package, []).append(p)
    for pkg, ps in by_pkg.items():
        (fpdir / f"{pkg.footprint}.kicad_mod").write_text(footprint(pkg, sorted({p.series for p in ps})))
    g.write_solder_manifest(gen / "solder.json", [pkg.footprint for pkg in by_pkg])
    print(f"{LIB}: {len(parts)} inductors in {len({p.series for p in parts})} series, {len(by_pkg)} footprints")


if __name__ == "__main__":
    main()
