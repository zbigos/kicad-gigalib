#!/usr/bin/env python3
"""Generate the KiCad libraries for Panasonic SMD aluminium electrolytic
capacitors (V-chip cans): "alu" (FK, FN, TG) and "hybrid" (conductive
polymer hybrid, Z series).

Reads data/<family>/series.toml, packages.toml, models.toml and parts/*.csv
and writes, next to this file:

    symbols/<library>.kicad_sym       one symbol per orderable part number
    footprints/<library>.pretty/      one footprint per can size (+ anti-vibration)

Python 3.11+, standard library only.

    python parts/electrolytic/panasonic/generate.py
"""
from __future__ import annotations

import argparse
import csv
import sys
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(REPO))
from common import kicad as g  # noqa: E402
from common.polarized import BASE, base_symbol, freq_text, uf_text  # noqa: E402

MODEL_ROOT = f"${{GIGALIB_DIR}}/{HERE.relative_to(REPO).as_posix()}/3dmodels"
FAMILIES = {
    "alu": dict(sym="Panasonic_AluCaps", fp="Panasonic_Capacitors", fp_prefix="CP_Panasonic_",
                kind="aluminium electrolytic"),
    "hybrid": dict(sym="Panasonic_HybridCaps", fp="Panasonic_HybridCapacitors",
                   fp_prefix="CP_Panasonic_Hybrid_", kind="hybrid polymer aluminium electrolytic"),
}
PLATE_R = 0.1          # seat plate corner rounding (silk/fab), mm


def footprint_name(fam: str, pkg_id: str) -> str:
    return f"{FAMILIES[fam]['fp_prefix']}{pkg_id.replace('-AV', '_AntiVibration')}"


# ------------------------------------------------------------------ symbols --


def part_symbol(fam: str, row: dict, s: dict) -> str:
    P, F = g.symbol_property, FAMILIES[fam]
    c, v = float(row["capacitance_uF"]), float(row["voltage_V"])
    av = row["anti_vibration"] == "true"
    size = f"{g.num(float(row['dia_mm']))}x{g.num(float(row['len_mm']))}"
    temp = s.get("temp_C", 105)
    life = f"{temp}C {row['endurance_h']}h" if row.get("endurance_h") else f"{temp}C"
    z = ""
    if row.get("esr_ohm"):
        z = f"ESR {row['esr_ohm']} Ohm"
    elif row.get("impedance_ohm"):
        z = f"Z {row['impedance_ohm']} Ohm"
    ripple = f"ripple {row['ripple_mA']} mA ({freq_text(row['ripple_freq_Hz'])})" if row.get("ripple_mA") else ""
    desc = ", ".join(x for x in (
        f"{uf_text(c)} 20% {g.num(v)}V {s['name']} {F['kind']}",
        f"{size} mm", life, ripple, z, "anti-vibration 30G" if av else "") if x)
    fields = [
        ("Manufacturer", "Panasonic"), ("MPN", row["mpn"]),
        ("Capacitance", uf_text(c)), ("Tolerance", "20%"), ("Voltage", f"{g.num(v)} V"),
        ("Size", f"D{size} mm"), ("Height", f"{g.num(float(row['len_mm']))} mm"),
        ("Endurance", f"{row['endurance_h']} h at {temp} C" if row.get("endurance_h") else ""),
        ("Ripple current", f"{row['ripple_mA']} mA rms at {freq_text(row['ripple_freq_Hz'])}" if row.get("ripple_mA") else ""),
        ("ESR", f"{row['esr_ohm']} Ohm at {freq_text(row['impedance_freq_Hz'] or '100000')}" if row.get("esr_ohm") else ""),
        ("Impedance", f"{row['impedance_ohm']} Ohm at {freq_text(row['impedance_freq_Hz'] or '100000')}" if row.get("impedance_ohm") else ""),
        ("tan delta", row.get("tan_delta", "")),
        ("Leakage", f"{row['leakage_uA_or_rule']} uA" if row.get("leakage_uA_or_rule") else ""),
        ("Series", s["name"]), ("Reflow", s.get("reflow", "")), ("Anti-vibration", "yes (30 G)" if av else ""),
        ("AEC-Q200", "compliant" if s.get("grade") == "Automotive" else ""),
    ]
    return (
        f"\t(symbol {g.q(row['mpn'])}\n\t\t(extends {g.q(BASE)})\n"
        + P("Reference", "C", 0, 4.445, hidden=False)
        + P("Value", row["mpn"], 0, 2.54, hidden=False)
        + P("Footprint", f"{F['fp']}:{footprint_name(fam, row['package'])}", 0, 0)
        + P("Datasheet", s["datasheet"], 0, 0)
        + P("Description", desc, 0, 0)
        + P("Spec", f"{uf_text(c)} {g.num(v)}V", 0, -2.54, hidden=False)
        + "".join(P(k, val, 0, 0) for k, val in fields if val)
        + P("ki_keywords", f"cap capacitor electrolytic polarized aluminium Panasonic {s['name']}"
            + (" AEC-Q200" if s.get("grade") == "Automotive" else "") + (" anti-vibration" if av else ""), 0, 0)
        + "\t)\n"
    )


# --------------------------------------------------------------- footprints --
def plate_shape(pk: dict) -> g.RPoly:
    return g.chamfer_rect(pk["plate_B"] / 2, pk["plate_A"] / 2,
                          pk.get("seat_plate_chamfer_estimated", 1.0), side=-1, r=PLATE_R)


def cap_footprint(fam: str, pid: str, pk: dict, model_dir: str) -> str:
    name = footprint_name(fam, pid)
    g.uid_scope(name)
    pads = tuple({"num": p["num"], "x": float(p["x"]), "y": float(p["y"]),
                  "w": float(p["w"]), "h": float(p["h"])} for p in pk["pads"])
    plate = plate_shape(pk)
    gp = g.Package(name=pid, body_l=pk["plate_B"], body_w=pk["plate_A"], height=pk["length_nom"],
                   manufacturer="Panasonic", pads=pads)
    sw = g.silk_width(gp)
    prr = [g.pad_rrect(p, gp) for p in pads]
    plus, _ = g.plus_mark(plate, prr, sw)
    graphics, cy = g.multi_wrap_graphics(gp, pin1=False, body=plate)
    graphics += plus
    # Fab: seat plate, can circle, + sign
    graphics += g.draw(g.chain(*g.as_items(plate.prims())), "F.Fab", g.FAB_W)
    r = pk["dia"] / 2
    graphics += (f"\t(fp_circle (center 0 0) (end {g.f(r)} 0)\n"
                 f"\t\t(stroke (width {g.f(g.FAB_W)}) (type solid)) (fill none) (layer \"F.Fab\") (uuid {g.q(g.uid())}))\n")
    graphics += g.fp_text("user", "+", 0, "F.Fab").replace("(at 0 0 0)", f"(at {g.f(-r * 0.55)} 0 0)")
    pad_txt = ""
    for p, rr in zip(pads, prr):
        ratio = rr.r / min(p["w"], p["h"])
        pad_txt += (f"\t(pad {g.q(p['num'])} smd roundrect (at {g.f(p['x'])} {g.f(p['y'])}) "
                    f"(size {g.f(p['w'])} {g.f(p['h'])})\n"
                    f"\t\t(layers \"F.Cu\" \"F.Paste\" \"F.Mask\") (roundrect_rratio {ratio:.6g}) (uuid {g.q(g.uid())}))\n")
    av = pid.endswith("-AV")
    descr = (f"Panasonic SMD {FAMILIES[fam]['kind']}, can D{pk['dia']}x{pk['length_nom']} mm"
             + (" anti-vibration (30 G, cross-shaped lands under the support terminals)" if av else "")
             + ", Panasonic recommended land pattern")
    txt_y = cy + 1.0
    return (
        f"(footprint {g.q(name)}\n\t(version {g.FP_VERSION})\n\t(generator {g.q(g.GENERATOR)})\n"
        f"\t(generator_version \"1.0\")\n\t(layer \"F.Cu\")\n"
        f"\t(descr {g.q(descr)})\n"
        f"\t(tags {g.q('capacitor electrolytic aluminium polarized Panasonic V-chip' + (' anti-vibration' if av else ''))})\n"
        f"\t(attr smd)\n"
        + g.fp_text("Reference", "REF**", -txt_y, "F.SilkS")
        + g.fp_text("Value", name, txt_y, "F.Fab")
        + g.fp_text("user", "${REFERENCE}", -r * 0.45 if r > 2.5 else 0, "F.Fab")
        + graphics + pad_txt
        + f"\t(model {g.q(model_dir.rstrip('/') + '/' + name + '.step')}\n"
          f"\t\t(offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))\n"
        + ")\n"
    )


# --------------------------------------------------------------------- main --
def load(fam: str):
    """(packages, [(csv row, series), ...]) of one family."""
    data = HERE / "data" / fam
    series = tomllib.loads((data / "series.toml").read_text())["series"]
    packages = tomllib.loads((data / "packages.toml").read_text())["packages"]
    rows = []
    for key, s in series.items():
        lines = [ln for ln in (data / s.get("parts_csv", f"parts/{key}.csv")).read_text().splitlines()
                 if not ln.startswith("#")]
        rows += [(row, s) for row in csv.DictReader(lines)]
    rows.sort(key=lambda rs: (rs[1]["name"], float(rs[0]["voltage_V"]), float(rs[0]["capacitance_uF"]), rs[0]["mpn"]))
    return packages, rows


def main() -> None:
    ap = argparse.ArgumentParser(description="Generate the Panasonic aluminium and hybrid capacitor libraries.")
    ap.add_argument("--out", type=Path, default=HERE, help="write symbols/ and footprints/ here instead")
    ap.add_argument("--3d-path", dest="model_root", default=MODEL_ROOT,
                    help="model folder written into the footprints")
    args = ap.parse_args()
    seen = set()
    for fam, F in FAMILIES.items():
        packages, rows = load(fam)
        mpns = [r["mpn"] for r, _ in rows]
        if len(mpns) != len(set(mpns)) or seen & set(mpns):
            raise SystemExit(f"{fam}: duplicate part numbers")
        seen |= set(mpns)
        symdir, fpdir = args.out / "symbols", args.out / "footprints" / f"{F['fp']}.pretty"
        symdir.mkdir(parents=True, exist_ok=True)
        fpdir.mkdir(parents=True, exist_ok=True)
        (symdir / f"{F['sym']}.kicad_sym").write_text(
            f"(kicad_symbol_lib\n\t(version {g.SYM_VERSION})\n\t(generator {g.q(g.GENERATOR)})\n"
            f'\t(generator_version "1.0")\n{base_symbol()}'
            + "".join(part_symbol(fam, r, s) for r, s in rows) + ")\n")
        for old in fpdir.glob("*.kicad_mod"):
            old.unlink()
        used = sorted({r["package"] for r, _ in rows})
        mdir = f"{args.model_root.rstrip('/')}/{F['fp']}.3dshapes"
        for pid in used:
            (fpdir / f"{footprint_name(fam, pid)}.kicad_mod").write_text(
                cap_footprint(fam, pid, packages[pid], mdir))
        print(f"{F['sym']}: {len(rows)} capacitors, {len(used)} footprints")


if __name__ == "__main__":
    main()
