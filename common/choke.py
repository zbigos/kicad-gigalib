"""Common mode chokes for power lines, shared by the vendor generate.py scripts:
the symbol (two coupled windings, 4 pins), the footprint, and the library files.

Python 3.11+, standard library only.
"""
from __future__ import annotations

import csv
import json
import tomllib
from pathlib import Path

from common import kicad as g
from common.inductor import inductance_text

FONT = "(effects (font (size 1.27 1.27)))"
X, Y = 5.08, 2.54                     # pin ends
REF_Y, VALUE_Y, SPEC_Y = 7.62, 5.715, -4.445         # clear of the pin numbers


def base_name(maker: str, windings: list) -> str:
    """FL_CMC_TDK_14_23: pin 1 through to pin 4, pin 2 through to pin 3."""
    return f"FL_CMC_{maker}_" + "_".join(a + b for a, b in windings)


def pinout(windings: list) -> str:
    return ", ".join(f"{a}-{b}" for a, b in windings)


def base_symbol(maker: str, windings: list) -> str:
    """Two windings one above the other, core between them, dots at the left.
    windings: [[left pin, right pin], ...], upper one first; the dots are at the left pins."""
    P, name, f = g.symbol_property, base_name(maker, windings), g.f
    art = pins = ""
    stroke = "(stroke (width 0) (type default)) (fill (type none))"
    for (left, right), s in zip(windings, (1, -1)):
        art += "".join(
            f"\t\t\t(arc (start {f(x)} {f(s * Y)}) (mid {f(x + 0.635)} {f(s * (Y - 0.635))}) (end {f(x + 1.27)} {f(s * Y)})\n"
            f"\t\t\t\t{stroke})\n" for x in (-2.54, -1.27, 0, 1.27))
        art += (f"\t\t\t(circle (center -3.048 {f(s * 1.524)}) (radius 0.254)\n"
                "\t\t\t\t(stroke (width 0) (type default)) (fill (type outline)))\n")
        art += "".join(f"\t\t\t(polyline (pts (xy {f(x)} {f(s * Y)}) (xy {f(x * 2 / 3)} {f(s * Y)}))\n\t\t\t\t{stroke})\n"
                       for x in (-3.81, 3.81))
        for num, x, a in ((left, -X, 0), (right, X, 180)):
            pins += (f"\t\t\t(pin passive line (at {f(x)} {f(s * Y)} {a}) (length 1.27)\n"
                     f'\t\t\t\t(name "~" {FONT})\n\t\t\t\t(number {g.q(num)} {FONT}))\n')
    art += "".join(f"\t\t\t(polyline (pts (xy -2.54 {f(y)}) (xy 2.54 {f(y)}))\n\t\t\t\t{stroke})\n" for y in (0.381, -0.381))
    return (
        f"\t(symbol {g.q(name)}\n"
        "\t\t(pin_names (offset 0.254) hide)\n"
        "\t\t(exclude_from_sim no) (in_bom yes) (on_board yes)\n"
        + P("Reference", "FL", 0, REF_Y, hidden=False) + P("Value", name, 0, VALUE_Y, hidden=False)
        + P("Footprint", "", 0, 0) + P("Datasheet", "~", 0, 0)
        + P("Description", f"{maker} common mode choke, generic, windings {pinout(windings)}", 0, 0)
        + P("Spec", "", 0, SPEC_Y, hidden=False)
        + P("ki_keywords", f"common mode choke filter EMI {maker}", 0, 0)
        + P("ki_fp_filters", f"CMC_{maker}_*", 0, 0)
        + f"\t\t(symbol {g.q(name + '_0_1')}\n{art}\t\t)\n"
        f"\t\t(symbol {g.q(name + '_1_1')}\n{pins}\t\t)\n\t)\n"
    )


def ohms(text: str) -> str:
    return text and f"{text}Ohm"


def part_symbol(maker: str, lib: str, r: dict, k: dict, series: dict) -> str:
    """r: a row of data/chokes.csv; empty cells leave their field out."""
    P = g.symbol_property
    L = inductance_text(float(r["l_uH"])) if r["l_uH"] else ""
    amp = {c: r[c] and f"{g.num(float(r[c]), 1)} A" for c in ("i_A", "i85_A", "i105_A", "i125_A")}
    size = "x".join(g.num(k[x], 1) for x in "LWT") + " mm"
    z100 = r["z100_Ohm"] and f"{ohms(r['z100_Ohm'])} at 100 MHz"
    peak = r["zpeak_Ohm"] and ohms(r["zpeak_Ohm"]) + (f" at {r['zpeak_MHz']} MHz" if r["zpeak_MHz"] else "")
    leak = r["leak_nH"] and f"{r['leak_nH']} nH"
    fields = [("Manufacturer", series["manufacturer"]), ("MPN", r["mpn"]),
              ("Impedance", z100), ("Impedance tolerance", r["z100_tol"]), ("Impedance min", r["z100_min_Ohm"] and
                                                                          f"{ohms(r['z100_min_Ohm'])} at 100 MHz"),
              ("Peak impedance", peak), ("Impedance 10MHz", r["z10_Ohm"] and f"{ohms(r['z10_Ohm'])} at 10 MHz"),
              ("Inductance", L), ("Inductance tolerance", r["l_tol"]), ("Leakage inductance", leak),
              ("Rated current", amp["i_A"]), ("Rated current at", r["i_cond"]), ("Rated current 85C", amp["i85_A"]),
              ("Rated current 105C", amp["i105_A"]), ("Rated current 125C", amp["i125_A"]),
              ("DCR max", f"{r['dcr_mOhm']} mOhm"), ("Voltage", f"{r['v_V']} V"), ("Test voltage", r["vtest"]),
              ("Winding", r["winding"]), ("Pinout", pinout(k["windings"])), ("Size", size),
              ("Operating temperature", r["temp"]), ("Series", r["series"]), ("AEC-Q200", r["aec"])]
    lead = z100 or f"{L}, {peak} peak"
    desc = ", ".join(x for x in (f"{r['series']} common mode choke, {lead}", amp["i_A"], f"{r['dcr_mOhm']} mOhm max per line",
                                 leak and f"leakage {leak}", f"{r['v_V']} V", size) if x)
    spec = f"{ohms(r['z100_Ohm']) or L} {amp['i_A'].replace(' ', '').replace('.0A', 'A')}"
    return (
        f"\t(symbol {g.q(r['mpn'])}\n\t\t(extends {g.q(base_name(maker, k['windings']))})\n"
        + P("Reference", "FL", 0, REF_Y, hidden=False) + P("Value", r["mpn"], 0, VALUE_Y, hidden=False)
        + P("Footprint", f"{lib}:{k['name']}", 0, 0) + P("Datasheet", r["datasheet"], 0, 0)
        + P("Description", desc, 0, 0) + P("Spec", spec, 0, SPEC_Y, hidden=False)
        + "".join(P(n, v, 0, 0) for n, v in fields if v)
        + P("ki_keywords", f"common mode choke filter EMI power line {maker} {r['series']}"
            + (" AEC-Q200" if r["aec"] else ""), 0, 0)
        + "\t)\n"
    )


def footprint(maker: str, k: dict, series: list[str], model_dir: str) -> str:
    """Pads from the vendor's land; silk on the body outline and round the pads."""
    name = k["name"]
    g.uid_scope(name)
    pads = tuple({"num": n, "x": x, "y": y, "w": k["pad"][0], "h": k["pad"][1]} for n, x, y in k["pads"])
    pkg = g.Package(name=name, body_l=k["L"], body_w=k["W"], height=k["T"], manufacturer=maker, pads=pads)
    graphics, cy = g.multi_wrap_graphics(pkg, pin1=k["pin1_mark"])
    w, h = k["pad"]
    ratio = round(0.126 * min(w, h), 3) / min(w, h)
    pad_text = "".join(
        f"\t(pad {g.q(p['num'])} smd roundrect (at {g.f(p['x'])} {g.f(p['y'])}) (size {g.f(w)} {g.f(h)})\n"
        f"\t\t(layers \"F.Cu\" \"F.Paste\" \"F.Mask\") (roundrect_rratio {ratio:.6g}) (uuid {g.q(g.uid())}))\n" for p in pads)
    size = "x".join(g.num(k[x], 1) for x in "LWT")
    return (
        f"(footprint {g.q(name)}\n\t(version {g.FP_VERSION})\n\t(generator {g.q(g.GENERATOR)})\n"
        f"\t(generator_version \"1.0\")\n\t(layer \"F.Cu\")\n"
        + f"\t(descr {g.q(f'{maker} common mode choke {size} mm (' + ', '.join(series) + f'), {maker} recommended land pattern')})\n"
        + f"\t(tags {g.q(f'common mode choke {maker} ' + ' '.join(series))})\n\t(attr smd)\n"
        + g.fp_text("Reference", "REF**", -(cy + 1.0), "F.SilkS") + g.fp_text("Value", name, cy + 1.0, "F.Fab")
        + g.fp_text("user", "${REFERENCE}", 0, "F.Fab")
        + graphics + pad_text
        + f"\t(model {g.q(model_dir + '/' + k.get('model', name + '.step'))}\n"
          f"\t\t(offset (xyz 0 0 {g.f(k.get('model_z', 0))})) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))\n)\n"
    )


def generate(here: Path, maker: str, manufacturer: str, lib: str) -> None:
    """data/packages.toml and data/chokes.csv -> symbols/, footprints/, data/generated/models.json."""
    repo = here.parents[2]
    packages = tomllib.loads((here / "data" / "packages.toml").read_text(encoding="utf-8"))["packages"]
    for key, k in packages.items():
        k["name"] = f"CMC_{maker}_{key}"
    rows = list(csv.DictReader((here / "data" / "chokes.csv").open(encoding="utf-8")))
    if len({r["mpn"] for r in rows}) != len(rows) or {r["package"] for r in rows} != set(packages):
        raise SystemExit("duplicate part numbers, or packages without parts")
    symdir, fpdir, gen = here / "symbols", here / "footprints" / f"{lib}.pretty", here / "data" / "generated"
    for d in (symdir, fpdir, gen):
        d.mkdir(parents=True, exist_ok=True)
    bases = {base_name(maker, k["windings"]): base_symbol(maker, k["windings"]) for k in packages.values()}
    (symdir / f"{lib}.kicad_sym").write_text(
        f"(kicad_symbol_lib\n\t(version {g.SYM_VERSION})\n\t(generator {g.q(g.GENERATOR)})\n"
        f'\t(generator_version "1.0")\n{"".join(bases.values())}'
        + "".join(part_symbol(maker, lib, r, packages[r["package"]], {"manufacturer": manufacturer}) for r in rows)
        + ")\n", encoding="utf-8")
    for old in fpdir.glob("*.kicad_mod"):
        old.unlink()
    model_dir = f"${{GIGALIB_DIR}}/{here.relative_to(repo).as_posix()}/3dmodels/{lib}.3dshapes"
    for key, k in packages.items():
        series = sorted({r["series"] for r in rows if r["package"] == key})
        (fpdir / f"{k['name']}.kicad_mod").write_text(footprint(maker, k, series, model_dir), encoding="utf-8")
    (gen / "models.json").write_text(json.dumps(
        {k["name"]: {x: k[x] for x in ("L", "W", "T", "e", "ew", "gap", "style") if x in k} | ({"model": k["model"]} if "model" in k else {})
         for k in packages.values()}, indent=1, sort_keys=True) + "\n")
    print(f"{lib}: {len(rows)} chokes, {len(packages)} footprints")
