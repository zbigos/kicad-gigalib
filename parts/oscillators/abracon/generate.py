#!/usr/bin/env python3
"""Generate the KiCad libraries for Abracon clock oscillators: quartz and MEMS
with CMOS output, ClearClock with differential outputs.

Reads data/series.toml, data/packages.toml and data/parts/*.csv and writes,
next to this file:

    symbols/Abracon_Oscillators.kicad_sym
    footprints/Abracon_Oscillators.pretty/

Every rating is decoded from the part number with the datasheet's ordering
code. A part number that doesn't fit the code stops the script.
Python 3.11+, standard library only.

    python parts/oscillators/abracon/generate.py
"""
from __future__ import annotations

import argparse
import csv
import re
import sys
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(REPO))
from common import ceramic as c  # noqa: E402
from common import kicad as g  # noqa: E402

DATA = HERE / "data"
LIB = "Abracon_Oscillators"
BASE = "X_Abracon"
MODEL_ROOT = f"${{GIGALIB_DIR}}/{HERE.relative_to(REPO).as_posix()}/3dmodels"


def load():
    series = tomllib.loads((DATA / "series.toml").read_text())
    packages = tomllib.loads((DATA / "packages.toml").read_text())
    rows = [r for f in sorted((DATA / "parts").glob("*.csv")) for r in csv.DictReader(f.read_text().splitlines())]
    if len(rows) != len({r["mpn"] for r in rows}):
        raise SystemExit("duplicate part numbers")
    marked = set((DATA / "marked.csv").read_text().split()[1:])      # parts that get a marked model of their own
    if marked - {r["mpn"] for r in rows}:
        raise SystemExit("data/marked.csv names a part that isn't listed")
    parts = [{**decode(r["mpn"], series), "also": r["also"], "marked": r["mpn"] in marked} for r in rows]
    return packages, sorted(parts, key=lambda p: (p["series"], p["freq"], p["mpn"]))


def decode(mpn: str, series: dict) -> dict:
    """Ratings of a part number, by the ordering code of its kind of oscillator."""
    def bad(why):
        raise ValueError(f"{mpn}: {why}")
    for name, s in series.items():
        if re.match(name + (r"[PDHM][A-D][A-Z]\d-" if s["kind"] == "diff" else r"\d?-" if s["kind"] == "cmos" else "-"), mpn):
            break
    else:
        bad("not in the ordering code")
    p = {"cmos": decode_cmos, "mems": decode_mems, "diff": decode_diff}[s["kind"]](mpn, name, s, bad)
    if not s["freq"][0] <= p["freq"] <= s["freq"][1]:
        bad("frequency out of range")
    return {"mpn": mpn, "kind": s["kind"], "technology": s["technology"], "package": s["package"],
            "datasheet": s["datasheet"], **p}


def split_code(mpn: str, s: dict, bad) -> tuple[str, float, list, str]:
    """Series, frequency, options and packing of an AS...-25.000MHZ-L-C-T part number."""
    m = re.fullmatch(r"([A-Z]+\d?)-(\d+\.\d{3,6})MHZ((?:-[A-Z\d]+)*)", mpn) or bad("not in the ordering code")
    opt = m[3].split("-")[1:]
    return m[1], float(m[2]), opt, opt.pop() if opt and opt[-1] in s["packing"] else ""


def options(code: str, *tables) -> re.Match | None:
    """One optional letter out of each table, in this order."""
    return re.fullmatch("".join(f"([{''.join(k for k in t if k)}]?)" for t in tables), code)


def decode_cmos(mpn, name, s, bad) -> dict:
    """ASD3-25.000MHZ-L-C-S-T: series and supply, frequency, temperature, stability, duty cycle, packing."""
    ser, freq, opt, pack = split_code(mpn, s, bad)
    v = s["supply"].get(ser) or bad("unknown supply voltage")
    code = "".join(opt)                                     # both "-L-C" and "-LC" are in use
    o = options(code, s["temp"], s["stab"], s["duty"] if len(s["duty"]) > 1 else "-") or bad(f"options {code}")
    temp, stab, duty = o.groups()
    if temp not in s["stab_only"].get(stab, [temp]):
        bad("temperature and stability don't go together")
    return {"series": ser, "freq": freq, "vdd": f"{g.num(v['vdd'], 1)} V", "range": v["range"], "output": "CMOS",
            "load": "15 pF max", "idd": f"{g.num(c.in_range(v['idd'], freq) or bad('no supply current'))} mA",
            "temp": s["temp"][temp], "stab": s["stab"][stab], "duty": c.in_range(s["duty"][duty], freq),
            "standby": s["standby"], "packing": s["packing"][pack], "base": "X_Abracon",
            "enable": "high or open: running; low: off, output high-Z"}


def decode_mems(mpn, name, s, bad) -> dict:
    """ASEMB-25.000MHZ-LY-40-T: frequency, temperature + stability, load, packing."""
    _, freq, opt, pack = split_code(mpn, s, bad)
    load = opt.pop() if opt and opt[-1] in s["load"] else ""
    if len(opt) > 1:
        bad("options")
    o = options("".join(opt), s["temp"], s["stab"]) or bad(f"options {''.join(opt)}")
    return {"series": name, "freq": freq, "vdd": "1.8 to 3.3 V", "range": "1.65-3.6 V", "output": "CMOS",
            "load": f"{s['load'][load]} pF", "idd": f"{s['idd'][str(s['load'][load])]} mA, no load", "temp": s["temp"][o[1]],
            "stab": s["stab"][o[2]], "duty": s["duty"], "standby": s["standby"], "packing": s["packing"][pack],
            "base": "X_Abracon", "enable": "high or open: running; low: off, output high-Z"}


def decode_diff(mpn, name, s, bad) -> dict:
    """AX3DAF1-156.2500T: output, supply, stability, enable pin, frequency, packing."""
    m = re.fullmatch(name + r"([A-Z])([A-Z])([A-Z])(\d)-(\d+\.\d{4,6})(T\d?)?", mpn) or bad("not in the ordering code")
    for key, code in (("output", m[1]), ("vdd", m[2]), ("stab", m[3]), ("oe", m[4]), ("packing", m[6] or "")):
        if code not in s[key]:
            bad(f"{key} code {code}")
    out, freq, (pin, level) = s["output"][m[1]], float(m[5]), s["oe"][m[4]]
    if out == "LVPECL" and m[2] in s["no_lvpecl"]:
        bad("no LVPECL at this supply voltage")
    lo, hi = s.get("freq_only", {}).get(out, s["freq"])
    if not lo <= freq <= hi:
        bad(f"frequency out of range for {out}")
    jit = next((r[1:] for r in s.get("jitter_" + m[2], {}).get(out, []) if r[0] == freq), None)
    if not jit and m[2] in s.get("jitter_range_supply", s["vdd"]):
        jit = next((r[2:] for r in s.get("jitter_range", []) if r[0] <= freq <= r[1]), None)
    run, off = ("high", "low") if level == "high" else ("low", "high")
    pads = 8 if name in ("AX5", "AX7") else 6
    return {"series": name, "freq": freq, "vdd": s["vdd"][m[2]][0], "range": s["vdd"][m[2]][1], "output": out,
            "idd": f"{s['idd'][out]} mA at {s['idd_at']}", "stab": s["stab"][m[3]][0], "temp": s["stab"][m[3]][1],
            "duty": s["duty"], "packing": s["packing"][m[6] or ""],
            "jitter": f"{g.num(jit[0])} fs typ, {g.num(jit[1])} fs max (12 kHz to 20 MHz)" if jit else "",
            "base": f"X_Abracon_Diff{pads}_OE{pin}{'' if level == 'high' else '_Low'}",
            "enable": f"pin {pin}, {run} or open: running; {off}: off, output high-Z"}


def footprint_name(package: str, P: dict) -> str:
    return f"Oscillator_Abracon_{package}_{g.num(P[package]['body_l'], 1)}x{g.num(P[package]['body_w'], 1)}"


def mhz_text(freq: float) -> str:
    """The frequency as it is printed on a marked model."""
    return f"{freq:g}MHz" if freq == round(freq, 2) else f"{freq!r}MHz"


def part_footprint(p: dict, P: dict) -> str:
    """The package's footprint, or for a marked part its own, with the frequency on the 3D model."""
    return footprint_name(p["package"], P) + (f"_{mhz_text(p['freq'])}" if p["marked"] else "")


# Pins of every base symbol: number -> (name, type, place). Left side: VDD, enable, GND from top to bottom.
CMOS_PINS = {"1": ("EN", "input", "L"), "2": ("GND", "power_in", "GND"), "3": ("OUT", "output", "R"), "4": ("VDD", "power_in", "VDD")}
HX, HY = 7.62, 3.81     # half the box


def pins_of(base: str) -> dict:
    m = re.fullmatch(r"X_Abracon_Diff(\d)_OE(\d)(_Low)?", base)
    if not m:
        return CMOS_PINS
    oe, nc = ("OE" if not m[3] else "~{OE}", "input", "L"), ("NC", "no_connect", "NC")
    pins = {"1": oe if m[2] == "1" else nc, "2": oe if m[2] == "2" else nc, "3": ("GND", "power_in", "GND"),
            "4": ("OUT+", "output", "R"), "5": ("OUT-", "output", "R"), "6": ("VDD", "power_in", "VDD")}
    if m[1] == "8":
        pins |= {"7": nc, "8": nc}
    return pins


def pinout(base: str) -> str:
    return " ".join(f"{n}:{p[0]}" for n, p in pins_of(base).items())


TEXT_POS = (-HX, HY + 3.81), (-HX, HY + 1.905), (-HX, -HY - 1.27)       # Reference, Value, Spec


def base_symbol(base: str) -> str:
    P = g.symbol_property
    pos = TEXT_POS
    diff = base != BASE
    # square wave, drawn as in KiCad's ASE symbol
    wave = [(-1.27, -1), (-1.016, -1), (-1.016, 1), (-0.508, 1), (-0.508, -1), (0, -1), (0, 1), (0.508, 1), (0.508, -1), (0.762, -1)]
    left = {"VDD": 2.54, "L": 0.0, "GND": -2.54}
    out_y = iter((2.54, -2.54) if diff else (0.0,))
    nc_x = iter((-2.54, 0.0, 2.54))                         # hidden, on the bottom edge of the box
    pins = ""
    for n, (name, typ, side) in pins_of(base).items():
        if side == "NC":
            pins += c.pin(n, name, typ, next(nc_x), -HY, 90, 2.54, hidden=True)
        elif side == "R":
            pins += c.pin(n, name, typ, HX + 2.54, next(out_y), 180, 2.54)
        else:
            pins += c.pin(n, name, typ, -HX - 2.54, left[side], 0, 2.54)
    what = "differential clock oscillator" if diff else "CMOS clock oscillator"
    return (f"\t(symbol {g.q(base)}\n\t\t(pin_names (offset 0.508))\n"
            "\t\t(exclude_from_sim no) (in_bom yes) (on_board yes)\n"
            + c.text_property("Reference", "X", *pos[0]) + c.text_property("Value", base, *pos[1])
            + P("Footprint", "", 0, 0) + P("Datasheet", "~", 0, 0)
            + P("Description", f"Abracon {what}, generic", 0, 0)
            + c.text_property("Spec", "", *pos[2])
            + P("ki_keywords", "clock oscillator XO Abracon", 0, 0)
            + P("ki_fp_filters", "Oscillator_Abracon_*", 0, 0)
            + f"\t\t(symbol {g.q(base + '_0_1')}\n"
              f"\t\t\t(rectangle (start {g.f(-HX)} {g.f(HY)}) (end {g.f(HX)} {g.f(-HY)})\n"
              "\t\t\t\t(stroke (width 0.254) (type default)) (fill (type background)))\n"
              f"\t\t\t(polyline (pts {' '.join(f'(xy {g.f(x + 0.254)} {g.f(y * 0.762)})' for x, y in wave)})\n"
              "\t\t\t\t(stroke (width 0) (type default)) (fill (type none)))\n\t\t)\n"
            + f"\t\t(symbol {g.q(base + '_1_1')}\n{pins}\t\t)\n\t)\n")


def part_symbol(p: dict, P: dict) -> str:
    k = P[p["package"]]
    mhz = f"{g.f(p['freq']) if round(p['freq'], 3) == p['freq'] else repr(p['freq'])} MHz"
    size = f"{g.num(k['body_l'], 1)}x{g.num(k['body_w'], 1)}x{g.num(k['height'], 1)} mm"
    fields = [("Manufacturer", "Abracon"), ("MPN", p["mpn"]), ("Frequency", mhz), ("Output", p["output"]),
              ("Output load", p.get("load")), ("Supply voltage", p["vdd"]), ("Supply voltage range", p["range"]),
              ("Supply current max", p["idd"]), ("Stability", f"±{p['stab']} ppm"), ("Operating temperature", p["temp"]),
              ("Phase jitter", p.get("jitter")), ("Duty cycle", p["duty"]),
              ("Standby current max", f"{p['standby']} uA" if "standby" in p else ""), ("Enable", p["enable"]),
              ("Technology", p["technology"]), ("Size", size), ("Pinout", pinout(p["base"])), ("Packing", p["packing"]),
              ("Also written", p["also"]), ("Series", p["series"])]
    descr = (f"{mhz} {p['output']} oscillator, {p['technology']}, {p['vdd']}, ±{p['stab']} ppm over {p['temp']}, "
             f"max {p['idd']}, {size} Abracon {p['series']}")
    kind = {"cmos": "", "mems": "", "diff": p["output"]}[p["kind"]]
    vdd = p["vdd"].replace(" to ", "-").replace(" ", "")
    return c.part_symbol(p["mpn"], p["base"], "X", TEXT_POS, f"{LIB}:{part_footprint(p, P)}",
                         p["datasheet"], descr, " ".join(x for x in (mhz.replace(" ", ""), vdd, kind) if x), fields,
                         " ".join(x for x in (f"clock oscillator XO {mhz.replace(' ', '')} {p['output']} Abracon {p['series']}",
                                              "MEMS" if p["kind"] == "mems" else "", p["also"]) if x))


def main() -> None:
    ap = argparse.ArgumentParser(description="Generate the Abracon oscillator libraries.")
    ap.add_argument("--out", type=Path, default=HERE, help="write symbols/ and footprints/ here instead")
    ap.add_argument("--3d-path", dest="model_root", default=MODEL_ROOT, help="model folder written into the footprints")
    a = ap.parse_args()
    P, parts = load()
    fpdir = a.out / "footprints" / f"{LIB}.pretty"
    fpdir.mkdir(parents=True, exist_ok=True)
    for old in fpdir.glob("*.kicad_mod"):
        old.unlink()
    used = sorted({(part_footprint(p, P), p["package"]) for p in parts})
    for name, k in used:
        (fpdir / f"{name}.kicad_mod").write_text(c.footprint(
            name, P[k], f"{a.model_root.rstrip('/')}/{LIB}.3dshapes",
            f"Abracon {k} oscillator, {g.num(P[k]['body_l'], 1)} x {g.num(P[k]['body_w'], 1)} mm, "
            f"{g.num(P[k]['height'], 1)} mm high max, Abracon recommended land pattern",
            f"clock oscillator XO SMD Abracon {k}"))
    (a.out / "symbols").mkdir(parents=True, exist_ok=True)
    (a.out / "symbols" / f"{LIB}.kicad_sym").write_text(
        c.library("".join(base_symbol(b) for b in sorted({p["base"] for p in parts})) + "".join(part_symbol(p, P) for p in parts)))
    print(f"{len(parts)} oscillators, {len(used)} footprints")


if __name__ == "__main__":
    main()
