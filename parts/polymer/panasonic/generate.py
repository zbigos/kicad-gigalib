#!/usr/bin/env python3
"""Generate the KiCad libraries for Panasonic molded polymer capacitors:
POSCAP (conductive polymer tantalum) and SP-Cap (conductive polymer
aluminium), 2- and 3-terminal.

Reads data/<family>/series.toml, packages.toml and parts/*.csv and writes,
next to this file:

    symbols/Panasonic_<NAME>.kicad_sym     one symbol per orderable part number
    footprints/Panasonic_<NAME>.pretty/    one footprint per case
    data/generated/solder.json             input for make_models.py

Python 3.11+, standard library only.

    python parts/polymer/panasonic/generate.py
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
    "poscap": dict(name="POSCAP", kind="POSCAP conductive polymer tantalum", pkg_col="case"),
    "spcap": dict(name="SPCap", kind="SP-Cap conductive polymer aluminium", pkg_col="package"),
}


def pkg_geom(pk: dict) -> dict:
    """Normalise the two families' package keys."""
    L = pk.get("body_L_nom", pk.get("body_L"))
    W = pk.get("body_W_nom", pk.get("body_W"))
    H = pk.get("body_H_nom", pk.get("H_nom"))
    Hmax = pk.get("body_H_max", pk.get("H_max", H))
    term = pk.get("term_S", pk.get("term_L", 0.8))
    # L includes the terminals; outline is the molded body alone (drawn on silk and Fab)
    return dict(L=L, W=W, H=H, Hmax=Hmax, term=term, outline=pk.get("outline_L", L))


def pads_of(pk: dict) -> tuple:
    span = pk["pad_span"]
    la = pk["pad_l"]
    lc = pk.get("pad_l_cathode", la)
    pw = pk["pad_w"]
    pads = [{"num": "1", "x": -span / 2 + la / 2, "y": 0.0, "w": la, "h": pw},
            {"num": "2", "x": span / 2 - lc / 2, "y": 0.0, "w": lc, "h": pw}]
    for key in ("centre_pad_stem", "centre_pad_wide"):            # 3-terminal: second cathode land
        c = pk.get(key)
        if c:
            pads.append({"num": "2", "x": c["x"], "y": 0.0, "w": c["l"], "h": c["w"]})
    return tuple(pads)


def footprint_name(fam: str, pid: str) -> str:
    return f"CP_Panasonic_{FAMILIES[fam]['name']}_{pid}"


def polymer_footprint(fam: str, pid: str, pk: dict, model_dir: str) -> str:
    name = footprint_name(fam, pid)
    g.uid_scope(name)
    d = pkg_geom(pk)
    pads = pads_of(pk)
    body = g.RRect(0, 0, d["outline"] / 2, d["W"] / 2, min(0.15, 0.04 * d["W"]))
    gp = g.Package(name=pid, body_l=d["outline"], body_w=d["W"], height=d["H"], manufacturer="Panasonic", pads=pads)
    sw = g.silk_width(gp)
    prr = [g.pad_rrect(p, gp) for p in pads]
    plus, _ = g.plus_mark(body, prr, sw)
    graphics, cy = g.multi_wrap_graphics(gp, pin1=False, body=body)
    graphics += plus
    graphics += g.draw(g.chain(*g.as_items(body.prims())), "F.Fab", g.FAB_W)
    xa = -d["L"] / 2 + d["term"]                                 # anode end of the body on Fab
    graphics += g.line(xa, -d["W"] / 2, xa, d["W"] / 2, "F.Fab", g.FAB_W)
    graphics += g.fp_text("user", "+", 0, "F.Fab").replace("(at 0 0 0)", f"(at {g.f(-d['L'] / 2 - 0.6)} 0 0)")
    pad_txt = ""
    for p, rr in zip(pads, prr):
        ratio = rr.r / min(p["w"], p["h"])
        pad_txt += (f"\t(pad {g.q(p['num'])} smd roundrect (at {g.f(p['x'])} {g.f(p['y'])}) "
                    f"(size {g.f(p['w'])} {g.f(p['h'])})\n"
                    f"\t\t(layers \"F.Cu\" \"F.Paste\" \"F.Mask\") (roundrect_rratio {ratio:.6g}) (uuid {g.q(g.uid())}))\n")
    three = len(pads) > 2
    descr = (f"Panasonic {FAMILIES[fam]['kind']}, {pid}, {g.num(d['L'])}x{g.num(d['W'])}x{g.num(d['H'])} mm"
             + (", 3-terminal (centre cathode land)" if three else "") + ", Panasonic recommended land pattern")
    md = model_dir.rstrip("/")
    text = (
        f"(footprint {g.q(name)}\n\t(version {g.FP_VERSION})\n\t(generator {g.q(g.GENERATOR)})\n"
        f"\t(generator_version \"1.0\")\n\t(layer \"F.Cu\")\n"
        f"\t(descr {g.q(descr)})\n"
        f"\t(tags {g.q('capacitor polarized polymer Panasonic ' + FAMILIES[fam]['name'])})\n"
        f"\t(attr smd)\n"
        + g.fp_text("Reference", "REF**", -(cy + 1.0), "F.SilkS")
        + g.fp_text("Value", name, cy + 1.0, "F.Fab")
        + g.fp_text("user", "${REFERENCE}", 0, "F.Fab")
        + graphics + pad_txt
        + f"\t(model {g.q(md + '/' + name + '.step')}\n"
          f"\t\t(offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))\n"
        + ")\n"
    )
    text = g.with_solder(text, model_dir, min(0.35 * d["H"], 0.6))
    g.SOLDER[name]["body"] = [-d["L"] / 2, -d["W"] / 2, d["L"] / 2, d["W"] / 2]     # fillets start at the terminals
    return text


def part_symbol(fam: str, row: dict, s: dict, pk: dict, pid: str) -> str:
    P = g.symbol_property
    c, v = float(row["capacitance_uF"]), float(row["voltage_V"])
    d = pkg_geom(pk)
    tol = (row.get("tolerance") or "20%").replace("+/-", "").replace("±", "")
    tol = tol if tol.endswith("%") else tol + "%"
    esr = f"{g.num(float(row['esr_mohm']))} mOhm at {freq_text(row['esr_freq_Hz'] or '100000')}" if row.get("esr_mohm") else ""
    rip = (f"{row['ripple_mA']} mA rms at {freq_text(row['ripple_freq_Hz'] or '100000')}"
           + (f", {row['ripple_temp_C']} C" if row.get("ripple_temp_C") else "")) if row.get("ripple_mA") else ""
    etemp = row.get("endurance_temp_C") or s.get("temp_C") or s.get("temp_max_C") or ""
    endur = f"{row['endurance_h']} h at {etemp} C" if row.get("endurance_h") else ""
    three = len(pads_of(pk)) > 2
    size = f"{g.num(d['L'])}x{g.num(d['W'])}x{g.num(d['H'])} mm ({pid})"
    desc = ", ".join(x for x in (
        f"{uf_text(c)} {tol} {g.num(v)}V {s['name']} {FAMILIES[fam]['kind']}",
        size, esr and f"ESR {esr}", rip and f"ripple {rip}", endur, "3-terminal" if three else "") if x)
    auto = s.get("grade") == "Automotive"
    fields = [("Manufacturer", "Panasonic"), ("MPN", row["mpn"]), ("Capacitance", uf_text(c)), ("Tolerance", tol),
              ("Voltage", f"{g.num(v)} V"), ("Size", size), ("Height", f"{g.num(d['H'])} mm"), ("ESR", esr),
              ("Ripple current", rip), ("Endurance", endur),
              ("Leakage", f"{row['leakage_uA']} uA" if row.get("leakage_uA") else ""),
              ("tan delta", row.get("tan_delta", "")), ("Operating temperature", row.get("temp_range", "")),
              ("Series", s["name"]), ("Terminals", "3" if three else "2"), ("AEC-Q200", "yes" if auto else "")]
    return (
        f"\t(symbol {g.q(row['mpn'])}\n\t\t(extends {g.q(BASE)})\n"
        + P("Reference", "C", 0, 4.445, hidden=False)
        + P("Value", row["mpn"], 0, 2.54, hidden=False)
        + P("Footprint", f"Panasonic_{FAMILIES[fam]['name']}:{footprint_name(fam, pid)}", 0, 0)
        + P("Datasheet", s.get("datasheet", "~"), 0, 0)
        + P("Description", desc, 0, 0)
        + P("Spec", f"{uf_text(c)} {g.num(v)}V" + (f" {g.num(float(row['esr_mohm']))}mR" if row.get("esr_mohm") else ""),
            0, -2.54, hidden=False)
        + "".join(P(k, val, 0, 0) for k, val in fields if val)
        + P("ki_keywords", f"cap capacitor polarized polymer Panasonic {FAMILIES[fam]['name']} {s['name']}"
            + (" AEC-Q200" if auto else ""), 0, 0)
        + "\t)\n"
    )


def load(fam: str):
    """(packages, [(csv row, series), ...]) of one family, parts in production only."""
    data = HERE / "data" / fam
    series = tomllib.loads((data / "series.toml").read_text())["series"]
    packages = tomllib.loads((data / "packages.toml").read_text())["packages"]
    rows = []
    for key, s in series.items():
        lines = [ln for ln in (data / s.get("parts_csv", f"parts/{key}.csv")).read_text().splitlines()
                 if not ln.startswith("#")]
        rows += [(row, s) for row in csv.DictReader(lines)
                 if (row.get("status") or "active").lower() in ("active", "new")]
    rows.sort(key=lambda rs: (rs[1]["name"], float(rs[0]["voltage_V"]), float(rs[0]["capacitance_uF"]), rs[0]["mpn"]))
    return packages, rows


def main() -> None:
    ap = argparse.ArgumentParser(description="Generate the Panasonic POSCAP and SP-Cap libraries.")
    ap.add_argument("--out", type=Path, default=HERE, help="write symbols/ and footprints/ here instead")
    ap.add_argument("--3d-path", dest="model_root", default=MODEL_ROOT,
                    help="model folder written into the footprints")
    args = ap.parse_args()
    names = []
    for fam, F in FAMILIES.items():
        packages, rows = load(fam)
        mpns = [r["mpn"] for r, _ in rows]
        if len(mpns) != len(set(mpns)):
            raise SystemExit(f"{fam}: duplicate part numbers")
        lib = f"Panasonic_{F['name']}"
        symdir, fpdir = args.out / "symbols", args.out / "footprints" / f"{lib}.pretty"
        symdir.mkdir(parents=True, exist_ok=True)
        fpdir.mkdir(parents=True, exist_ok=True)
        (symdir / f"{lib}.kicad_sym").write_text(
            f"(kicad_symbol_lib\n\t(version {g.SYM_VERSION})\n\t(generator {g.q(g.GENERATOR)})\n"
            f'\t(generator_version "1.0")\n{base_symbol()}'
            + "".join(part_symbol(fam, r, s, packages[r[F["pkg_col"]]], r[F["pkg_col"]]) for r, s in rows) + ")\n")
        for old in fpdir.glob("*.kicad_mod"):
            old.unlink()
        used = sorted({r[F["pkg_col"]] for r, _ in rows})
        mdir = f"{args.model_root.rstrip('/')}/{lib}.3dshapes"
        for pid in used:
            name = footprint_name(fam, pid)
            (fpdir / f"{name}.kicad_mod").write_text(polymer_footprint(fam, pid, packages[pid], mdir))
            names.append(name)
        print(f"{lib}: {len(rows)} capacitors, {len(used)} footprints")
    gen = args.out / "data" / "generated"
    gen.mkdir(parents=True, exist_ok=True)
    g.write_solder_manifest(gen / "solder.json", names)


if __name__ == "__main__":
    main()
