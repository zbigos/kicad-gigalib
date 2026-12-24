#!/usr/bin/env python3
"""Generate the KiCad library for Murata LQH wire wound inductors.

Reads data/parts/LQH.csv (Murata product search export, see fetch_parts.py),
data/series.toml and data/packages.toml (read off the reference
specifications in datasheets/) and writes, next to this file:

    symbols/Murata_Inductors.kicad_sym       one symbol per part number
    footprints/Murata_Inductors.pretty/      one footprint per body and land
    data/generated/models.json               input for make_models.py

Python 3.11+, standard library only.

    python parts/inductors/murata/generate.py
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(REPO))
from common import kicad as g  # noqa: E402
from common.inductor import base_name, base_symbol, field_rows, inductance_text  # noqa: E402

MAKER = "Murata"
LIB = "Murata_Inductors"
MODEL_ROOT = f"${{GIGALIB_DIR}}/{HERE.relative_to(REPO).as_posix()}/3dmodels"
DOC_URL = "https://pim.murata.com/asset/pim4/inductor/JELF243A-{}_PDF_INDUCTOR"
I_HEAT = "Rated Current (Temperature Rise) / Max."
I_SAT = "Rated Current (L Change) / Max."
GRADES = {"CE": "consumer and industrial", "AIC,CE": "automotive infotainment/comfort",
          "AIC,APS": "automotive powertrain/safety"}
SHIELDS = {"Non-Shielded": "", "Shielded（Magnetic Resin）": "magnetic resin", "Shielded（Ferrite Core）": "ferrite core"}


# --------------------------------------------------------------- parsing --
def quantity(text: str, unit: str) -> float | None:
    """'1,800mA' -> 1.8, '0.44Ω' -> 0.44, '470nH' -> 4.7e-07; None when empty."""
    if not text:
        return None
    m = re.fullmatch(rf"([\d.]+)([munkM]?|μ){unit}", text.replace(",", ""))
    if not m:
        raise SystemExit(f"cannot read {text!r} as {unit}")
    scale = {"": 1, "m": 1e-3, "μ": 1e-6, "u": 1e-6, "n": 1e-9, "k": 1e3, "M": 1e6}[m[2]]
    return float(f"{float(m[1]) * scale:.9g}")


def code_uh(code: str) -> float:
    """Inductance code of the part number in uH: R47 -> 0.47, 4R7 -> 4.7, 101 -> 100."""
    return float(code.replace("R", ".")) if "R" in code else int(code[:2]) * 10 ** int(code[2])


def amp(v: float | None) -> str:
    return "" if v is None else f"{g.num(round(v, 4), 1)} A"


def mohm(v: float | None) -> str:
    return "" if v is None else f"{g.num(round(v * 1000, 4))} mOhm"


def footprint_name(key: str) -> str:
    return f"L_Murata_{key}"


def load(data: Path) -> tuple[dict, list[dict]]:
    packages = tomllib.loads((data / "packages.toml").read_text(encoding="utf-8"))["packages"]
    series = tomllib.loads((data / "series.toml").read_text(encoding="utf-8"))["series"]
    parts = []
    for r in csv.DictReader((data / "parts" / "LQH.csv").open(encoding="utf-8")):
        if r["Product Status"] != "In Production":
            continue
        pn = r["Part Number"]
        mpn = pn.replace("#", "L")                       # L = 180 mm reel
        s = series[r["Series"]]
        k = packages[s["package"]]
        m = re.fullmatch(r"LQH\w{4}(R\d\d|\dR\d|\d{3})([JKMNX])\w{2,3}", mpn if "X23" not in mpn else mpn[:-2])
        if not m:
            raise SystemExit(f"unexpected part number {pn}")
        size = [quantity(r[c].split(" ")[0], "m") * 1000 for c in ("Length", "Width", "Thickness")]
        if [round(x, 3) for x in size] != [k["L"], k["W"], k["T"]]:
            raise SystemExit(f"{pn}: size {size} does not fit package {s['package']}")
        value, _, tol = r["Inductance"].partition(" ")
        uh = quantity(value, "H") * 1e6
        if abs(uh - code_uh(m[1])) > 1e-6 * uh:
            raise SystemExit(f"{pn}: {value} does not match the part number")
        if m[2] == "X":                                  # JELF243A-9165: spread inside one lot, typical
            tol = {"05": "±0.5% typ within one lot", "10": "±1% typ within one lot"}[mpn[-2:]]
        elif tol != {"J": "±5%", "K": "±10%", "M": "±20%", "N": "±30%"}[m[2]]:
            raise SystemExit(f"{pn}: tolerance {tol} does not match the part number")
        iheat, isat = quantity(r[I_HEAT], "A"), quantity(r[I_SAT], "A")
        if bool(isat) != s["split"]:
            raise SystemExit(f"{pn}: 'split' in series.toml is wrong")
        if not s["split"] and "drop" in s:               # the one rated current meets both limits
            isat = iheat
        apps = [a.split("×") for a in re.split(r",(?=[A-Za-z]+×)", r["Specific Applications"])]
        codes = ",".join(a for a, _ in apps if a in ("CE", "AIC", "APS"))
        dcr, _, dcr_tol = r["DC Resistance"].partition(" ")
        parts.append({
            "mpn": mpn, "series": r["Series"], "grade": GRADES[codes], "key": s["package"], "pkg": k,
            "uh": uh, "tol": tol, "isat": isat, "iheat": iheat, "split": s["split"], "drop": s.get("drop"),
            "rise": s.get("rise_by_part", {}).get(mpn, s["rise"]),
            "i105": quantity(r["Rated Current (Temperature Rise) / Max.(at 105℃)"], "A"),
            "i125": quantity(r["Rated Current (Temperature Rise)  / Max.(at 125℃)"], "A"),
            "dcr": quantity(dcr, "Ω"), "dcr_tol": dcr_tol, "dcr_max": quantity(r["DC Resistance(max.)"], "Ω"),
            "srf": r["Self-resonant frequency(min.)"].replace("Hz", " Hz").replace("M Hz", " MHz").replace("k Hz", " kHz"),
            "q": f"{r['Q(min.)']} at {r['Q test frequency']}" if r["Q(min.)"] else "",
            "shield": SHIELDS[r["Type of magnetic shield"]],
            "case": r["Size code in mm(inch)"].split("/")[1],
            "temp": r["Operating Temperature"].replace("～", " to ").replace("℃", " C"),
            "aec": "AEC-Q200" in r["Characteristic"].split(","),
            "apps": ", ".join(a for _, a in apps),
            "datasheet": DOC_URL.format(s.get("doc_by_part", {}).get(mpn, s["doc"])),
        })
    return packages, parts


# ------------------------------------------------------------------ symbols --
def part_symbol(p: dict) -> str:
    P, k = g.symbol_property, p["pkg"]
    L = inductance_text(round(p["uh"], 6))
    size = f"{g.num(k['L'], 1)}x{g.num(k['W'], 1)}x{g.num(k['T'], 1)} mm"
    limits = " and ".join(x for x in (p["drop"] and f"{p['drop']}% inductance change", f"{p['rise']} C rise") if x)
    amps = [x for x in (p["isat"], p["iheat"]) if x]
    rated = (f"Isat {amp(p['isat'])}, Iheat {amp(p['iheat'])}" if p["split"] else f"rated {amp(p['iheat'])}")
    dcr = f"DCR {mohm(p['dcr'])} {p['dcr_tol']}" if p["dcr"] else f"DCR {mohm(p['dcr_max'])} max"
    fields = [("Manufacturer", MAKER), ("MPN", p["mpn"]), ("Inductance", L), ("Tolerance", p["tol"]),
              ("Isat", amp(p["isat"])), ("Iheat", amp(p["iheat"])),
              ("Iheat 105C", amp(p["i105"])), ("Iheat 125C", amp(p["i125"])), ("Current limits", limits),
              ("DCR typ", mohm(p["dcr"])), ("DCR max", mohm(p["dcr_max"])), ("SRF", p["srf"]), ("Q min", p["q"]),
              ("Shield", p["shield"] or "none"), ("Case", p["case"]), ("Size", size),
              ("Operating temperature", p["temp"]), ("Series", f"{p['series']} ({p['grade']})"),
              ("AEC-Q200", "yes" if p["aec"] else ""), ("Applications", p["apps"])]
    ref, val, spec = field_rows()
    return (
        f"\t(symbol {g.q(p['mpn'])}\n\t\t(extends {g.q(base_name(MAKER))})\n"
        + P("Reference", "L", 0, ref, hidden=False)
        + P("Value", p["mpn"], 0, val, hidden=False)
        + P("Footprint", f"{LIB}:{footprint_name(p['key'])}", 0, 0)
        + P("Datasheet", p["datasheet"], 0, 0)
        + P("Description", f"{L} {p['tol']} {p['series']}, {rated}, {dcr}, "
                           f"{'shielded (' + p['shield'] + ')' if p['shield'] else 'unshielded'}, {p['case']}, {size}", 0, 0)
        + P("Spec", f"{L} {g.num(min(amps))}A", 0, spec, hidden=False)
        + "".join(P(n, v, 0, 0) for n, v in fields if v)
        + P("ki_keywords", f"inductor choke Murata {p['series'].split('_')[0]} {p['case']}"
            + (" shielded" if p["shield"] else "") + (" AEC-Q200" if p["aec"] else ""), 0, 0)
        + "\t)\n"
    )


# --------------------------------------------------------------- footprints --
def land_shape(land: dict) -> tuple[list[tuple], list[tuple] | None]:
    """The right pad as rectangles (x, y, w, h) for silk and courtyard, and as
    a polygon where it isn't a rectangle."""
    x0, x1, c = land["a"] / 2, land["b"] / 2, land["c"]
    if "d" in land:                                      # T: head at the gap, neck outwards
        xh, he, hc = x0 + land["d"], land["e"] / 2, c / 2
        rects = [(x0 + land["d"] / 2, 0.0, land["d"], land["e"]), ((x0 + 0.2 + x1) / 2, 0.0, x1 - x0 - 0.2, c)]      # neck clear of the inner edge
        corner = [(xh - land["ch"], he), (xh, land["eo"] / 2)] if "ch" in land else [(xh, he)]
        half = [(x0, he), *corner, (xh, hc), (x1, hc)]
    elif "ci" in land:                                   # trapezoid
        rects = [((x0 + x1) / 2, 0.0, x1 - x0, max(c, land["ci"]))]
        half = [(x0, land["ci"] / 2), (x1, c / 2)]
    else:
        return [((x0 + x1) / 2, 0.0, x1 - x0, c)], None
    return rects, half + [(x, -y) for x, y in reversed(half)]


def pad(num: str, sign: int, rects: list[tuple], poly: list[tuple] | None) -> str:
    x, _, w, h = rects[0]
    tail = f"(uuid {g.q(g.uid())}))\n"
    if poly is None:
        r = round(0.126 * min(w, h), 3)
        return (f"\t(pad \"{num}\" smd roundrect (at {g.f(sign * x)} 0) (size {g.f(w)} {g.f(h)})\n"
                f"\t\t(layers \"F.Cu\" \"F.Paste\" \"F.Mask\") (roundrect_rratio {r / min(w, h):.6g}) {tail}")
    pts = " ".join(f"(xy {g.f(sign * (px - x))} {g.f(py)})" for px, py in poly)
    return (f"\t(pad \"{num}\" smd custom (at {g.f(sign * x)} 0) (size 0.5 0.5)\n"
            f"\t\t(layers \"F.Cu\" \"F.Paste\" \"F.Mask\")\n"
            f"\t\t(options (clearance outline) (anchor rect))\n"
            f"\t\t(primitives (gr_poly (pts {pts}) (width 0) (fill yes))) {tail}")


def footprint(key: str, k: dict, series: list[str], model_dir: str) -> str:
    """Silk on the body outline between the pads, no pin 1 mark (Murata: no
    polarity); courtyard round body and pads; Fab = body and electrodes."""
    name = footprint_name(key)
    g.uid_scope(name)
    rects, poly = land_shape(k["land"])
    # the wide part of the land first, one numbered pad per side
    plist = tuple({"num": str(n), "x": s * x, "y": y, "w": w, "h": h}
                  for x, y, w, h in rects for n, s in ((1, -1), (2, 1)))
    gp = g.Package(name=key, manufacturer=MAKER, body_l=k["L"], body_w=k["W"], height=k["T"], pads=plist,
                   pad_radius=1e-3 if poly else 0.0)     # polygons have sharp corners
    graphics, cy = g.multi_wrap_graphics(gp, pin1=False)
    sw, hx, hy = g.silk_width(gp), k["L"] / 2, k["W"] / 2
    if hy < max(r[3] for r in rects) / 2 + g.SILK_CLEAR + sw / 2 and k["land"]["a"] - 2 * g.SILK_CLEAR - sw < 2 * sw:
        graphics += g.line(0, -hy, 0, hy, "F.SilkS", sw)          # too narrow for an open box: a bar
    xt = hx - k["e"]
    graphics += g.line(-xt, -hy, -xt, hy, "F.Fab", g.FAB_W) + g.line(xt, -hy, xt, hy, "F.Fab", g.FAB_W)
    case, size = key.split("_")[1], "x".join(g.num(k[x], 1) for x in "LWT")
    return (
        f"(footprint {g.q(name)}\n\t(version {g.FP_VERSION})\n\t(generator {g.q(g.GENERATOR)})\n"
        f"\t(generator_version \"1.0\")\n\t(layer \"F.Cu\")\n"
        + f"\t(descr {g.q(f'Murata wire wound inductor {case}, {size} mm ({chr(44).join(series)}), Murata recommended reflow land')})\n"
        + f"\t(tags {g.q('inductor Murata ' + case + ' ' + ' '.join(series))})\n\t(attr smd)\n"
        + g.fp_text("Reference", "REF**", -(cy + 1.0), "F.SilkS")
        + g.fp_text("Value", name, cy + 1.0, "F.Fab")
        + g.fp_text("user", "${REFERENCE}", 0, "F.Fab")
        + graphics + pad("1", -1, rects, poly) + pad("2", 1, rects, poly)
        + f"\t(model {g.q(f'{model_dir}/{name}.step')}\n"
          f"\t\t(offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))\n)\n"
    )


# --------------------------------------------------------------------- main --
def main() -> None:
    ap = argparse.ArgumentParser(description="Generate the Murata LQH inductor library.")
    ap.add_argument("--out", type=Path, default=HERE, help="write symbols/ and footprints/ here instead")
    ap.add_argument("--3d-path", dest="model_root", default=MODEL_ROOT,
                    help="model folder written into the footprints")
    args = ap.parse_args()
    packages, parts = load(HERE / "data")
    if len({p["mpn"] for p in parts}) != len(parts):
        raise SystemExit("duplicate part numbers")
    symdir, fpdir, gen = args.out / "symbols", args.out / "footprints" / f"{LIB}.pretty", args.out / "data" / "generated"
    for d in (symdir, fpdir, gen):
        d.mkdir(parents=True, exist_ok=True)
    order = list(packages)
    parts.sort(key=lambda p: (order.index(p["key"]), p["series"], p["uh"], p["mpn"]))
    (symdir / f"{LIB}.kicad_sym").write_text(
        f"(kicad_symbol_lib\n\t(version {g.SYM_VERSION})\n\t(generator {g.q(g.GENERATOR)})\n"
        f'\t(generator_version "1.0")\n{base_symbol(MAKER)}{"".join(part_symbol(p) for p in parts)})\n', encoding="utf-8")
    for old in fpdir.glob("*.kicad_mod"):
        old.unlink()
    models = {}
    for key, k in packages.items():
        series = sorted({p["series"].split("_")[0] for p in parts if p["key"] == key})
        if not series:
            raise SystemExit(f"package {key} has no parts")
        name = footprint_name(key)
        (fpdir / f"{name}.kicad_mod").write_text(footprint(key, k, series, f"{args.model_root.rstrip('/')}/{LIB}.3dshapes"))
        models[name] = {x: k[x] for x in ("L", "W", "T", "e", "ew", "top", "foot", "coil") if x in k}
    (gen / "models.json").write_text(json.dumps(models, indent=1, sort_keys=True) + "\n")
    print(f"{LIB}: {len(parts)} inductors, {len(models)} footprints")


if __name__ == "__main__":
    main()
