#!/usr/bin/env python3
"""Generate the KiCad libraries for Murata chip multilayer ceramic capacitors.

Reads data/parts/<SERIES>.csv (Murata product search export, see
fetch_parts.py), data/mlcc_land.toml (Murata's recommended reflow lands) and
writes, next to this file:

    symbols/Murata_<SERIES>_<size>.kicad_sym   one symbol per part number
    footprints/Murata_MLCC.pretty/             one footprint per size x thickness x
                                               dielectric (the 3D model shows the
                                               dielectric's colour) and land row
    data/generated/models.json, solder.json    input for make_models.py

Python 3.11+, standard library only.

    python parts/mlcc/murata/generate.py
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
from common.chip import ChipPackage, chip_footprint  # noqa: E402

MODEL_ROOT = f"${{GIGALIB_DIR}}/{HERE.relative_to(REPO).as_posix()}/3dmodels"
FP_LIB = "Murata_MLCC"
BASE = "C_Murata"
SERIES = ["GRM", "GRT", "GCM", "GJM", "GQM", "GCJ", "GRJ"]
HIGH_Q = {"GJM", "GQM"}
SERIES_TEXT = {
    "GRM": "general purpose", "GRT": "automotive infotainment/comfort", "GCM": "automotive (AEC-Q200)",
    "GJM": "high-Q", "GQM": "high-Q high-power", "GCJ": "automotive soft termination",
    "GRJ": "soft termination",
}


# --------------------------------------------------------------- parsing --
def num(text: str) -> float | None:
    m = re.match(r"\s*([\d.]+)", (text or "").replace(",", ""))     # "1,000Vdc" is 1000 V
    return float(m[1]) if m else None


def farads(text: str) -> float:
    m = re.match(r"\s*([\d.]+)\s*([pnuμµ]?)F", text.replace(",", ""))
    return float(m[1]) * {"p": 1e-12, "n": 1e-9, "u": 1e-6, "μ": 1e-6, "µ": 1e-6, "": 1.0}[m[2]]


def cap_text(f: float) -> str:
    for div, unit in ((1e-6, "uF"), (1e-9, "nF"), (1e-12, "pF")):
        if f >= div * 0.9999:
            return g.num(round(f / div, 4)) + unit
    return g.num(round(f / 1e-12, 4)) + "pF"


def packaging(size: str, t: float) -> str:
    """Last character of the part number (data/mlcc_land.toml [packaging])."""
    if size in ("01", "02"):
        return "L"
    if size in ("03", "15", "18", "MD"):
        return "D"
    if size in ("21", "31", "32"):
        return "D" if t <= 0.85 else "L"
    return "L"


def colour_key(row: dict) -> str:
    d = row["Temperature characteristics"]
    if row["Part Number"][:3] in HIGH_Q:
        return "HIGHQ_X8G" if d == "X8G" else "HIGHQ"
    return d


def size_name(code: str, land: dict) -> str:
    s = land[code]
    if s.get("metric") and s["eia"].isdigit():
        return f"{s['eia']}_{s['metric']}Metric"
    return f"{code}_{g.num(s['L'])}x{g.num(s['W'])}mm"


def tol_of(text: str) -> float:
    """'1mm ±0.2mm' -> 0.2; '+0.15mm/-0.05mm' -> 0.15."""
    vals = [float(x) for x in re.findall(r"[±+\-]\s*([\d.]+)\s*mm", text or "")]
    return max(vals) if vals else 0.0


def land_row(code: str, series: str, tol: float, land: dict) -> tuple[int, dict]:
    """Murata's reflow land row for this size, series and L/W tolerance
    (Notice > Land Dimensions > Table 2): looser tolerance, bigger lands."""
    rows = land[code].get("rows") or [land[code]]
    def pick(i):
        return i, rows[min(i, len(rows) - 1)]
    if code == "03":
        return pick(0 if tol <= 0.03 + 1e-9 else 1 if tol <= 0.05 + 1e-9 else 2)
    if code in ("15", "18"):
        return pick(0 if tol <= 0.10 + 1e-9 else 1)
    if code == "21":
        if series == "GQM":
            return pick(3)
        return pick(0 if tol <= 0.10 + 1e-9 else 1 if tol <= 0.15 + 1e-9 else 2)
    if code == "31":
        return pick(0 if tol <= 0.20 + 1e-9 else 1)
    return pick(0)


def pads_from_row(row: dict) -> dict:
    gap = (row["a_min"] + row["a_max"]) / 2
    pl = (row["b_min"] + row["b_max"]) / 2
    pw = (row["c_min"] + row["c_max"]) / 2
    return {"pad_gap": gap, "pad_l": pl, "pad_w": pw, "pad_span": gap + 2 * pl}


def footprint_name(code: str, t: float, key: str, land: dict, row: int = 0, tol: float = 0.0,
                   series: str = "") -> str:
    suffix = ""
    if row:
        suffix = "_GQM" if (code == "21" and series == "GQM") else f"_Tol{g.num(tol)}"
    return f"C_Murata_{size_name(code, land)}_T{g.num(t)}_{key}{suffix}"


# ------------------------------------------------------------------ symbols --
def base_symbol() -> str:
    """KiCad's C_Small, horizontal, same field layout as the other libraries."""
    P = g.symbol_property
    return (
        f"\t(symbol {g.q(BASE)}\n"
        "\t\t(pin_numbers hide)\n\t\t(pin_names (offset 0.254) hide)\n"
        "\t\t(exclude_from_sim no) (in_bom yes) (on_board yes)\n"
        + P("Reference", "C", 0, 3.81, hidden=False)
        + P("Value", BASE, 0, 1.905, hidden=False)
        + P("Footprint", "", 0, 0) + P("Datasheet", "~", 0, 0)
        + P("Description", "Murata chip multilayer ceramic capacitor, generic", 0, 0)
        + P("Spec", "", 0, -1.905, hidden=False)
        + P("ki_keywords", "cap capacitor ceramic MLCC Murata", 0, 0)
        + P("ki_fp_filters", "C_Murata_*", 0, 0)
        + f"\t\t(symbol {g.q(BASE + '_0_1')}\n"
        "\t\t\t(polyline (pts (xy -0.3048 1.016) (xy -0.3048 -1.016))\n"
        "\t\t\t\t(stroke (width 0.4064) (type default)) (fill (type none)))\n"
        "\t\t\t(polyline (pts (xy 0.3048 1.016) (xy 0.3048 -1.016))\n"
        "\t\t\t\t(stroke (width 0.4064) (type default)) (fill (type none)))\n"
        "\t\t)\n"
        f"\t\t(symbol {g.q(BASE + '_1_1')}\n"
        "\t\t\t(pin passive line (at -2.54 0 0) (length 2.032)\n"
        '\t\t\t\t(name "~" (effects (font (size 1.27 1.27))))\n'
        '\t\t\t\t(number "1" (effects (font (size 1.27 1.27)))))\n'
        "\t\t\t(pin passive line (at 2.54 0 180) (length 2.032)\n"
        '\t\t\t\t(name "~" (effects (font (size 1.27 1.27))))\n'
        '\t\t\t\t(number "2" (effects (font (size 1.27 1.27)))))\n'
        "\t\t)\n\t)\n"
    )


def part_symbol(p: dict) -> str:
    P = g.symbol_property
    fields = [("Manufacturer", "Murata"), ("MPN", p["mpn"]), ("Capacitance", p["cap"]),
              ("Tolerance", p["tol"]), ("Voltage", p["volt"]), ("Dielectric", p["diel"]),
              ("Size", f"{p['eia']} ({p['L']}x{p['W']}x{p['T']} mm)"), ("Operating temperature", p["temp"]),
              ("Series", f"{p['series']} ({SERIES_TEXT[p['series']]})"),
              ("AEC-Q200", "yes" if p["aec"] else ""), ("Applications", p["apps"])]
    return (
        f"\t(symbol {g.q(p['mpn'])}\n\t\t(extends {g.q(BASE)})\n"
        + P("Reference", "C", 0, 3.81, hidden=False)
        + P("Value", p["mpn"], 0, 1.905, hidden=False)
        + P("Footprint", f"{FP_LIB}:{p['fp']}", 0, 0)
        + P("Datasheet", p["datasheet"], 0, 0)
        + P("Description", p["desc"], 0, 0)
        + P("Spec", f"{p['cap']} {p['volt'].replace(' ', '')} {p['diel']}", 0, -1.905, hidden=False)
        + "".join(P(k, v, 0, 0) for k, v in fields if v)
        + P("ki_keywords", f"cap capacitor ceramic MLCC Murata {p['series']} {p['diel']}"
            + (" AEC-Q200" if p["aec"] else ""), 0, 0)
        + "\t)\n"
    )


# --------------------------------------------------------------------- main --
def load(data: Path):
    land = tomllib.loads((data / "mlcc_land.toml").read_text())["sizes"]
    parts = []
    for s in SERIES:
        f = data / "parts" / f"{s}.csv"
        if not f.exists():
            continue
        for r in csv.DictReader(f.open(encoding="utf-8")):
            if r["Product Status"] != "In Production":
                continue
            base = r["Part Number"].rstrip("#")
            code = base[3:5]
            L, W, T = num(r["Length"]), num(r["Width"]), num(r["Thickness"])
            f_ = farads(r["Capacitance"])
            volt = g.num(num(r["Rated Voltage DC"])) + " V"
            diel = r["Temperature characteristics"]
            key = colour_key(r)
            tol = max(tol_of(r["Length"]), tol_of(r["Width"]))
            ri, row = land_row(code, s, tol, land)
            fp = footprint_name(code, T, key, land, ri, tol, s)
            aec = "AEC-Q200" in r["Characteristic"]
            eia = land[code]["eia"].split(" ")[0]
            parts.append({
                "mpn": base + packaging(code, T), "series": s, "code": code, "L": g.num(L), "W": g.num(W),
                "lw": (L, W), "land": pads_from_row(row), "land_row": row.get("tolerance", ""),
                "T": g.num(T), "t": T, "cap": cap_text(f_), "f": f_, "tol": r["Tolerance of capacitance"],
                "volt": volt, "diel": diel, "key": key, "fp": fp, "aec": aec, "eia": eia,
                "temp": r["Operating Temperature"].replace("～", " to ").replace("℃", " C"),
                "apps": ", ".join(a.split("×")[-1] for a in r["Specific Applications"].split(",") if a),
                "datasheet": f"https://pim.murata.com/en-global/pim/details/?partNum={base}",
                "desc": f"{cap_text(f_)} {r['Tolerance of capacitance']} {volt} {diel} {eia} "
                        f"Murata {s} MLCC ({SERIES_TEXT[s]}), {g.num(L)}x{g.num(W)}x{g.num(T)} mm",
            })
    return land, parts


def main() -> None:
    ap = argparse.ArgumentParser(description="Generate the Murata MLCC libraries.")
    ap.add_argument("--out", type=Path, default=HERE, help="write symbols/ and footprints/ here instead")
    ap.add_argument("--3d-path", dest="model_root", default=MODEL_ROOT,
                    help="model folder written into the footprints")
    args = ap.parse_args()
    land, parts = load(HERE / "data")
    gen = args.out / "data" / "generated"
    for d in (args.out / "symbols", gen):
        d.mkdir(parents=True, exist_ok=True)
    seen = {}
    for p in parts:
        if p["mpn"] in seen:
            raise SystemExit(f"duplicate part number {p['mpn']}")
        seen[p["mpn"]] = p
    # symbols: one library per series and size
    libs: dict[str, list] = {}
    for p in parts:
        libs.setdefault(f"Murata_{p['series']}_{size_name(p['code'], land).split('_')[0]}", []).append(p)
    for old in (args.out / "symbols").glob("Murata_*.kicad_sym"):
        old.unlink()
    for lib, ps in sorted(libs.items()):
        ps.sort(key=lambda p: (p["f"], p["volt"], p["diel"], p["mpn"]))
        (args.out / "symbols" / f"{lib}.kicad_sym").write_text(
            f"(kicad_symbol_lib\n\t(version {g.SYM_VERSION})\n\t(generator {g.q(g.GENERATOR)})\n"
            f'\t(generator_version "1.0")\n{base_symbol()}{"".join(part_symbol(p) for p in ps)})\n')
    # footprints: size x thickness x dielectric
    fpdir = args.out / "footprints" / f"{FP_LIB}.pretty"
    fpdir.mkdir(parents=True, exist_ok=True)
    for old in fpdir.glob("*.kicad_mod"):
        old.unlink()
    mdir = f"{args.model_root.rstrip('/')}/{FP_LIB}.3dshapes"
    manifest = {}
    for p in parts:
        if p["fp"] in manifest:
            continue
        s = land[p["code"]]
        L, W = p["lw"]
        T = p["t"]
        e = round(min(0.25 * L, 0.6), 3)
        ld = p["land"]
        pkg = ChipPackage(name=p["fp"], body_l=L, body_w=W, height=T, pad_span=ld["pad_span"],
                             pad_l=ld["pad_l"], pad_w=ld["pad_w"], terminal_l=e, case=p["eia"])
        descr = (f"Murata MLCC {s['eia']} ({g.num(L)}x{g.num(W)} mm), thickness {g.num(T)} mm, "
                 f"{p['diel']}{' high-Q' if p['key'].startswith('HIGHQ') else ''} body colour, "
                 f"Murata recommended reflow land ({p['land_row'] or 'standard'})")
        (fpdir / f"{p['fp']}.kicad_mod").write_text(g.with_solder(
            chip_footprint(pkg, mdir, name=p["fp"], descr=descr,
                              tags=f"capacitor ceramic MLCC Murata {s['eia']} {p['diel']}"), mdir, 0.45 * T))
        manifest[p["fp"]] = {"L": L, "W": W, "T": T, "e": e, "colour": p["key"]}
    (gen / "models.json").write_text(json.dumps(manifest, indent=1, sort_keys=True))
    g.write_solder_manifest(gen / "solder.json", manifest)
    print(f"{len(parts)} capacitors in {len(libs)} symbol libraries, {len(manifest)} footprints")


if __name__ == "__main__":
    main()
