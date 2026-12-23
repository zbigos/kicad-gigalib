#!/usr/bin/env python3
"""Generate the KiCad libraries for Panasonic ERJ chip resistors.

Reads data/erj_series.toml (part-number patterns, ratings, value ranges) and
data/erj_packages.toml (body sizes, land patterns) and writes, next to this file:

    symbols/Panasonic_ERJ_<case>.kicad_sym     one symbol per orderable part
    footprints/Panasonic_Resistors.pretty/     one footprint per case size
    data/generated/solder.json                 input for make_models.py

Python 3.11+, standard library only.

    python parts/resistors/panasonic/generate.py
"""
from __future__ import annotations

import argparse
import math
import re
import sys
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(REPO))
from common import kicad as g  # noqa: E402
from common.chip import ChipPackage, chip_footprint, size_text  # noqa: E402

MODEL_ROOT = f"${{GIGALIB_DIR}}/{HERE.relative_to(REPO).as_posix()}/3dmodels"
LIB_FP = "Panasonic_Resistors"
BASE = "R_Panasonic"

E24 = [1.0, 1.1, 1.2, 1.3, 1.5, 1.6, 1.8, 2.0, 2.2, 2.4, 2.7, 3.0, 3.3, 3.6, 3.9, 4.3, 4.7, 5.1,
       5.6, 6.2, 6.8, 7.5, 8.2, 9.1]
E96 = [1.00, 1.02, 1.05, 1.07, 1.10, 1.13, 1.15, 1.18, 1.21, 1.24, 1.27, 1.30, 1.33, 1.37, 1.40,
       1.43, 1.47, 1.50, 1.54, 1.58, 1.62, 1.65, 1.69, 1.74, 1.78, 1.82, 1.87, 1.91, 1.96, 2.00,
       2.05, 2.10, 2.15, 2.21, 2.26, 2.32, 2.37, 2.43, 2.49, 2.55, 2.61, 2.67, 2.74, 2.80, 2.87,
       2.94, 3.01, 3.09, 3.16, 3.24, 3.32, 3.40, 3.48, 3.57, 3.65, 3.74, 3.83, 3.92, 4.02, 4.12,
       4.22, 4.32, 4.42, 4.53, 4.64, 4.75, 4.87, 4.99, 5.11, 5.23, 5.36, 5.49, 5.62, 5.76, 5.90,
       6.04, 6.19, 6.34, 6.49, 6.65, 6.81, 6.98, 7.15, 7.32, 7.50, 7.68, 7.87, 8.06, 8.25, 8.45,
       8.66, 8.87, 9.09, 9.31, 9.53, 9.76]


# --------------------------------------------------------------- data model --


@dataclass
class Resistor:
    mpn: str
    ohms: float
    series: str
    s: dict
    pkg: ChipPackage


def e_values(series: str, r_min: float, r_max: float) -> list[float]:
    bases = {"E24": E24, "E96": E96, "E24+E96": sorted(set(E24) | set(E96))}[series]
    out = []
    decade = 10 ** math.floor(math.log10(r_min)) if r_min > 0 else 1.0
    while decade <= r_max * 1.0001:
        for b in bases:
            v = round(b * decade, 6)
            if r_min * 0.9999 <= v <= r_max * 1.0001:
                out.append(v)
        decade *= 10
    return sorted(set(out))


def ohm_text(r: float) -> str:
    """4700 -> 4.7k, 0.01 -> 10m, 0 -> 0."""
    if r == 0:
        return "0"
    for div, suf in ((1e6, "M"), (1e3, "k"), (1, ""), (1e-3, "m")):
        if r >= div * 0.9999:
            return g.num(round(r / div, 4)) + suf
    return g.num(r)


def r_code(r: float, digits: int) -> str:
    """Panasonic resistance code: 3 digits (5 %), 4 digits (1 %/0.5 %), R = decimal point.

    3-digit:  4.7 -> 4R7, 47 -> 470, 4700 -> 472
    4-digit:  4.7 -> 4R70, 47 -> 47R0, 4700 -> 4701, 100k -> 1003
    sub-ohm:  0.01 -> R010 (4) / R01 (3)
    """
    sig = digits - 1
    if r < 10 ** (sig - 1):                   # needs an R
        ip, fp = f"{r:.6f}".split(".")
        return (ip.lstrip("0") + "R" + fp)[:digits]
    exp = int(math.floor(math.log10(r))) - (sig - 1)
    mant = round(r / 10 ** exp)
    if mant >= 10 ** sig:                     # rounding overflow
        mant //= 10
        exp += 1
    return f"{mant:0{sig}d}{exp}"


def code_lw(r: float) -> str:
    """ERJ*LW/BW/CW: R + three digits of milliohm (R047)."""
    return f"R{round(r * 1000):03d}"


def code_l(r: float) -> str:
    """ERJL low-TCR: M = milliohm (47M), 10C = 100 milliohm."""
    m = round(r * 1000)
    return "10C" if m == 100 else f"{m}M"


def code_wide(r: float) -> str:
    """ERJA/ERJB: three characters, four when three lose the value (R015)."""
    c = r_code(r, 3)
    return c if abs(code_value(c) - r) < 1e-9 else r_code(r, 4)


def code_value(c: str) -> float:
    if "R" in c:
        return float(c.replace("R", "."))
    return float(c[:-1]) * 10 ** int(c[-1])


def reg_letter(rule: str, r: float, standard: bool) -> str:
    if rule == "SQ":
        return "S" if r <= 0.2 + 1e-9 else "Q"
    if rule == "ABCD":
        return "A" if r >= 10 else "B" if r >= 0.22 else "C" if r >= 0.01 else "D"
    if rule == "KU":
        return "K" if standard else "U"
    raise ValueError(rule)


def series_rules(s: dict) -> tuple:
    """(resistance-code function, {REG} rule) from the MPN pattern."""
    pat = s["mpn_pattern"]
    if s.get("jumper"):
        return None, None
    if re.match(r"ERJ\d+(LW|BW|CW)", pat):
        return code_lw, None
    if pat.startswith("ERJL"):
        return code_l, "KU"
    if re.match(r"ERJ[AB]\d", pat):
        return code_wide, "ABCD"
    if "{REG}" in pat:                      # ERJ*B / *R / 6D / 12Z  (S/Q)
        return (lambda r: r_code(r, 3)), "SQ"
    if s["family"] == "precision":
        return (lambda r: r_code(r, 4)), None
    return (lambda r: r_code(r, 3)), None


def series_values(s: dict, tol: str) -> list[tuple[float, dict]]:
    """(value, region) pairs for one tolerance of a series."""
    regions = s.get("regions") or [{"r_min": s["r_min"], "r_max": s["r_max"]}]
    out: dict[float, dict] = {}
    for reg in regions:
        if "tolerances" in reg and tol not in reg["tolerances"]:
            continue
        if s.get("e_series") == "list":
            vals = [v for v in s["values"] if reg["r_min"] - 1e-12 <= v <= reg["r_max"] + 1e-12]
        else:
            vals = e_values(s["e_series"], float(reg["r_min"]), float(reg["r_max"]))
        vals += reg.get("extra_values", [])
        for v in vals:
            out.setdefault(round(v, 9), reg)      # first region listed wins
    return sorted(out.items())


def load(data_dir: Path) -> tuple[dict[str, ChipPackage], list[Resistor]]:
    pk = tomllib.loads((data_dir / "erj_packages.toml").read_text())["packages"]
    packages = {n: ChipPackage(name=n, case=p.get("case_inch", ""),
                               **{k: p[k] for k in ("body_l", "body_w", "height", "pad_span", "pad_l",
                                                     "pad_w", "terminal_l") if k in p})
                for n, p in pk.items()}
    series = tomllib.loads((data_dir / "erj_series.toml").read_text())["series"]
    parts: list[Resistor] = []
    for key, s in series.items():
        if s.get("nrfnd"):                        # not recommended for new design: left out
            continue
        pkg = packages[s["package"]]
        if s.get("jumper"):
            parts.append(Resistor(s["mpn_pattern"], 0.0, s.get("name", key), s, pkg))
            continue
        code, rule = series_rules(s)
        tols = s.get("tol_codes") or {s["tolerance"]: ""}
        for tol, letter in tols.items():
            for r, reg in series_values(s, tol):
                if code is not code_l and abs(code_value(code(r)) - r) > 1e-9 * max(r, 1):
                    continue                      # not orderable: the code can't hold the value
                standard = s.get("e_series") == "list" and any(abs(r - v) < 1e-12 for v in s.get("values", []))
                mpn = s["mpn_pattern"].format(R=code(r), TOL=letter,
                                              REG=reg_letter(rule, r, standard) if rule else "")
                sv = dict(s, tolerance=tol)
                for k in ("power_W", "tcr"):
                    if k in reg:
                        sv[k] = reg[k]
                if "rated_terminal_C" in reg:
                    sv["power_basis"] = f"terminal {reg['rated_terminal_C']} C"
                parts.append(Resistor(mpn, r, s.get("name", key), sv, pkg))
    return packages, parts


# ------------------------------------------------------------------ symbols --
def base_symbol() -> str:
    """KiCad's EU R_Small (a rectangle), turned horizontal, fields like the inductors."""
    P = g.symbol_property
    return (
        f"\t(symbol {g.q(BASE)}\n"
        "\t\t(pin_numbers hide)\n\t\t(pin_names (offset 0.254) hide)\n"
        "\t\t(exclude_from_sim no) (in_bom yes) (on_board yes)\n"
        + P("Reference", "R", 0, 3.81, hidden=False)
        + P("Value", BASE, 0, 1.905, hidden=False)
        + P("Footprint", "", 0, 0) + P("Datasheet", "~", 0, 0)
        + P("Description", "Panasonic chip resistor, generic", 0, 0)
        + P("Spec", "", 0, -1.905, hidden=False)
        + P("ki_keywords", "R res resistor Panasonic ERJ", 0, 0)
        + P("ki_fp_filters", "R_Panasonic_*", 0, 0)
        + f"\t\t(symbol {g.q(BASE + '_0_1')}\n"
        "\t\t\t(rectangle (start -1.778 -0.762) (end 1.778 0.762)\n"
        "\t\t\t\t(stroke (width 0.2032) (type default)) (fill (type none)))\n\t\t)\n"
        f"\t\t(symbol {g.q(BASE + '_1_1')}\n"
        "\t\t\t(pin passive line (at -2.54 0 0) (length 0.762)\n"
        '\t\t\t\t(name "~" (effects (font (size 1.27 1.27))))\n'
        '\t\t\t\t(number "1" (effects (font (size 1.27 1.27)))))\n'
        "\t\t\t(pin passive line (at 2.54 0 180) (length 0.762)\n"
        '\t\t\t\t(name "~" (effects (font (size 1.27 1.27))))\n'
        '\t\t\t\t(number "2" (effects (font (size 1.27 1.27)))))\n'
        "\t\t)\n\t)\n"
    )


def tcr_text(t) -> str:
    """'+-200' -> '±200 ppm/K'; longer datasheet text kept, with ppm/K added."""
    if not t or str(t).strip().lower() in ("n/a", "-"):
        return ""
    t = str(t).replace("+-", "±")
    return t + " ppm/K"


def part_symbol(r: Resistor) -> str:
    s, p = r.s, r.pkg
    P = g.symbol_property
    val = ohm_text(r.ohms)
    tol = "" if r.ohms == 0 else s.get("tolerance", "")
    pw = s.get("power_W")
    pw_t = f"{g.num(float(pw))}W" if pw not in (None, "") else ""
    if r.ohms == 0:                               # jumper: current, not power, is the rating
        cur = s.get("rated_current_A")
        spec = f"0R jumper {g.num(float(cur))}A" if cur else "0R jumper"
        pw_t = ""
    else:
        spec = " ".join(x for x in (val, tol, pw_t) if x)
    kind = {"general": "thick film", "precision": "precision thick film",
            "current_sense": "current sensing thick film", "wide_terminal": "wide terminal thick film"}
    desc = ", ".join(x for x in (
        (f"0 Ohm {s.get('case_inch', '')} jumper" if r.ohms == 0 else
         f"{val}Ohm {tol} {s.get('case_inch', '')} {kind.get(s.get('family', ''), 'thick film')} resistor").replace("  ", " "),
        r.ohms == 0 and s.get("rated_current_A") and f"max {g.num(float(s['rated_current_A']))} A",
        pw_t and f"{pw_t}",
        tcr_text(s.get("tcr")) and len(tcr_text(s.get("tcr"))) < 20 and f"TCR {tcr_text(s['tcr'])}",
        r.series, f"{size_text(p)} mm") if x)
    anti = bool(s.get("anti_sulfur"))
    if anti:
        desc = desc.replace("thick film resistor", "anti-sulfur thick film resistor").replace(" jumper,", " anti-sulfur jumper,")
    fields = [("Manufacturer", "Panasonic"), ("MPN", r.mpn), ("Resistance", val + ("Ohm" if r.ohms else " (jumper)")),
              ("Tolerance", tol), ("Power", pw_t + (f" ({s['power_basis']})" if s.get("power_basis") else "")),
              ("TCR", tcr_text(s.get("tcr"))),
              ("Voltage", str(s.get("limiting_voltage_V", "")) and f"{s.get('limiting_voltage_V')} V"),
              ("Case", f"{s.get('case_inch', '')} ({s.get('case_metric', '')})")]
    if s.get("rated_current_A"):
        fields.append(("Max current", f"{s['rated_current_A']} A"))
    if s.get("aec_q200") and str(s["aec_q200"]).lower() not in ("none", "n/a"):
        fields.append(("AEC-Q200", s["aec_q200"]))
    return (
        f"\t(symbol {g.q(r.mpn)}\n\t\t(extends {g.q(BASE)})\n"
        + P("Reference", "R", 0, 3.81, hidden=False)
        + P("Value", r.mpn, 0, 1.905, hidden=False)
        + P("Footprint", f"{LIB_FP}:{p.footprint}", 0, 0)
        + P("Datasheet", s.get("datasheet", "~"), 0, 0)
        + P("Description", desc, 0, 0)
        + P("Spec", spec, 0, -1.905, hidden=False)
        + "".join(P(k, v, 0, 0) for k, v in fields if v and v.strip() not in ("V", "()", "( )"))
        + P("ki_keywords", f"R res resistor Panasonic {r.series} {s.get('grade', '')}"
            + (" AEC-Q200" if s.get("grade") == "Automotive" else "")
            + (" anti-sulfur" if anti else ""), 0, 0)
        + "\t)\n"
    )


def write_symbols(parts: list[Resistor], out: Path) -> dict[str, int]:
    by_case: dict[str, list[Resistor]] = {}
    for r in parts:
        by_case.setdefault(r.s.get("case_inch") or r.pkg.case or r.pkg.name, []).append(r)
    counts = {}
    for case, rs in sorted(by_case.items()):
        rs.sort(key=lambda r: (r.series, r.ohms))
        body = base_symbol() + "".join(part_symbol(r) for r in rs)
        (out / f"Panasonic_ERJ_{case}.kicad_sym").write_text(
            f"(kicad_symbol_lib\n\t(version {g.SYM_VERSION})\n\t(generator {g.q(g.GENERATOR)})\n"
            f'\t(generator_version "1.0")\n{body})\n')
        counts[case] = len(rs)
    return counts


# --------------------------------------------------------------------- main --
def main() -> None:
    ap = argparse.ArgumentParser(description="Generate the Panasonic ERJ KiCad libraries.")
    ap.add_argument("--out", type=Path, default=HERE, help="write symbols/ and footprints/ here instead")
    ap.add_argument("--3d-path", dest="model_root", default=MODEL_ROOT,
                    help="model folder written into the footprints")
    args = ap.parse_args()

    packages, parts = load(HERE / "data")
    mpns = [r.mpn for r in parts]
    dupes = sorted({m for m in mpns if mpns.count(m) > 1}) if len(set(mpns)) != len(mpns) else []
    if dupes:
        raise SystemExit(f"duplicate part numbers: {dupes[:10]}")

    symdir = args.out / "symbols"
    fpdir = args.out / "footprints" / f"{LIB_FP}.pretty"
    gen = args.out / "data" / "generated"
    for d in (symdir, fpdir, gen):
        d.mkdir(parents=True, exist_ok=True)
    for old in [*symdir.glob("*.kicad_sym"), *fpdir.glob("*.kicad_mod")]:
        old.unlink()
    counts = write_symbols(parts, symdir)
    used = {r.pkg.name: r.pkg for r in parts}
    mdir = f"{args.model_root.rstrip('/')}/{LIB_FP}.3dshapes"
    for p in used.values():
        (fpdir / f"{p.footprint}.kicad_mod").write_text(
            g.with_solder(chip_footprint(p, mdir), mdir, 0.45 * p.height))
    g.write_solder_manifest(gen / "solder.json", [p.footprint for p in used.values()])
    print(f"{len(parts)} resistors in {len(counts)} symbol libraries "
          f"({', '.join(f'{k}: {v}' for k, v in counts.items())}), {len(used)} footprints")


if __name__ == "__main__":
    main()
