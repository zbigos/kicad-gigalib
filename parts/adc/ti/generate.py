#!/usr/bin/env python3
"""Generate the KiCad libraries for the TI ADS1299 EEG front ends.

Reads data/ads1299.toml and writes, next to this file:

    symbols/TI_ADC.kicad_sym           a base symbol per channel count, a derived
                                       one per orderable part number
    footprints/TI_ADC_Packages.pretty/

Python 3.11+, standard library only.

    python parts/adc/ti/generate.py
"""
from __future__ import annotations

import importlib.util
import sys
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(REPO))
from common import kicad as g  # noqa: E402

# footprint helpers of the TI LDO generator (courtyard, pin-1 mark)
_s = importlib.util.spec_from_file_location("ti", REPO / "parts/ldo/ti/generate.py")
ti = importlib.util.module_from_spec(_s)
_s.loader.exec_module(ti)

LIB = "TI_ADC"
FPLIB = "TI_ADC_Packages"
G = 2.54
HALF_W, TOP = 15.24, 27.94       # units share width and top edge, so the shared fields fit all four


def pads_of(p: dict) -> list:
    """Pins 1-16 left (top down), 17-32 bottom, 33-48 right (bottom up), 49-64 top."""
    c, e, L, W = p["pad_centres"] / 2, p["pitch"], p["pad_length"], p["pad_width"]
    off = [(i - 7.5) * e for i in range(16)]
    xy = ([(-c, o, L, W) for o in off] + [(o, c, W, L) for o in off]
          + [(c, -o, L, W) for o in off] + [(-o, -c, W, L) for o in off])
    return [{"num": str(n), "x": x, "y": y, "w": w, "h": h} for n, (x, y, w, h) in enumerate(xy, 1)]


def footprint(p: dict, model_dir: str) -> str:
    name = p["name"]
    g.uid_scope(name)
    h = p["body"] / 2
    pads = pads_of(p)
    boxes = [ti.pad_box(q) for q in pads]
    grown = [b.grow(ti.CLEAR + ti.SW / 2) for b in boxes]
    silk = g.draw(g.clip_path(g.RRect(0, 0, h, h, 0).prims(),
                              lambda pt: min(b.sdf(pt) for b in grown), min_len=0.1), "F.SilkS", ti.SW)
    pts = [(-h + 1, -h), (h, -h), (h, h), (-h, h), (-h, -h + 1)]
    fab = "".join(g.line(*pts[i], *pts[(i + 1) % 5], "F.Fab", g.FAB_W) for i in range(5))
    rects = ti.occupied((-h, h, -h, h), None, pads, boxes)
    crt = g.draw(g.grown_outline(g.union_outline(rects), g.CRT_MARGIN, g.CRT_FILLET), "F.CrtYd", g.CRT_W)
    edge = max(r[2] for r in rects) + g.CRT_MARGIN
    silk += g.pin1_triangle(-edge - g.CRT_W, boxes[0].cy, 1.0)
    return (f"(footprint {g.q(name)}\n\t(version {g.FP_VERSION})\n\t(generator {g.q(g.GENERATOR)})\n"
            f"\t(generator_version \"1.0\")\n\t(layer \"F.Cu\")\n"
            f"\t(descr {g.q('TI TQFP-64 (PAG), lands from TI example board layout PM0064A')})\n"
            f"\t(tags {g.q('TI PAG TQFP-64')})\n\t(attr smd)\n"
            + g.fp_text("Reference", "REF**", -edge - 0.8, "F.SilkS")
            + g.fp_text("Value", name, edge + 0.8, "F.Fab")
            + g.fp_text("user", "${REFERENCE}", 0, "F.Fab")
            + fab + silk + crt + "".join(ti.pad_text(q, {}) for q in pads)
            + f"\t(model {g.q(model_dir + '/' + name + '.step')}\n"
              f"\t\t(offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))\n)\n")


# --------------------------------------------------------------- symbols --
I, O, B, PW, PV, NC = "input", "output", "bidirectional", "power_in", "passive", "no_connect"


def units(channels: int) -> list:
    """The four units as (label, {side: pins}); a pin is (number, name, type), None leaves a gap."""
    inputs = []
    for ch in range(1, 9):
        for pol, num in (("P", 18 - 2 * ch), ("N", 17 - 2 * ch)):
            used = ch <= channels
            inputs.append((num, f"IN{ch}{pol}" if used else f"NA_IN{ch}{pol}", I if used else PV))
    a = {"L": inputs + [None, (17, "SRB1", B), (18, "SRB2", B)]}
    b = {"T": [(19, "AVDD", PW), (21, "AVDD", PW), (22, "AVDD", PW), (56, "AVDD", PW), (59, "AVDD", PW),
               (54, "AVDD1", PW), None, (48, "DVDD", PW), (50, "DVDD", PW)],
         "B": [(20, "AVSS", PW), (23, "AVSS", PW), (32, "AVSS", PW), (57, "AVSS", PW), (58, "AVSS", PW),
               (53, "AVSS1", PW), None, (33, "DGND", PW), (49, "DGND", PW), (51, "DGND", PW)]}
    c = {"L": [(60, "BIASREF", I), (62, "BIASIN", I), (61, "BIASINV", B), None,
               (24, "VREFP", B), (25, "VREFN", I)],
         "R": [(63, "BIASOUT", O), None, None, None,
               (28, "VCAP1", PV), (30, "VCAP2", PV), (55, "VCAP3", PV), (26, "VCAP4", PV)]}
    d = {"L": [(39, "~{CS}", I), (40, "SCLK", I), (34, "DIN", I), (41, "DAISY_IN", I), None,
               (38, "START", I), (36, "~{RESET}", I), (35, "~{PWDN}", I), None,
               (37, "CLK", I), (52, "CLKSEL", I), None, (31, "RESV1", PV)],
         "R": [(43, "DOUT", O), (47, "~{DRDY}", O), None,
               (42, "GPIO1", B), (44, "GPIO2", B), (45, "GPIO3", B), (46, "GPIO4", B), None,
               (64, "RESERVED", NC), (27, "NC", NC), (29, "NC", NC)]}
    return [("Analog inputs", a), ("Power", b), ("Bias and reference", c), ("Digital", d)]


def pin(num, name, typ, x, y, rot) -> str:
    hide = " hide" if typ == NC else ""           # KLC S4.6: not-connected pins are hidden
    return (f"\t\t\t(pin {typ} line (at {g.f(x)} {g.f(y)} {rot}) (length 2.54){hide}\n"
            f"\t\t\t\t(name {g.q(name)} (effects (font (size 1.27 1.27))))\n"
            f"\t\t\t\t(number {g.q(str(num))} (effects (font (size 1.27 1.27))))\n\t\t\t)\n")


def field(key: str, value: str, y: float) -> str:
    """Visible field above the box, clear of the top pins."""
    return (f"\t\t(property {g.q(key)} {g.q(value)}\n\t\t\t(at {g.f(-HALF_W)} {g.f(y)} 0)\n"
            "\t\t\t(effects (font (size 1.27 1.27)) (justify left))\n\t\t)\n")


def base_symbol(name: str, channels: int) -> str:
    g.uid_scope(name)
    out = [f"\t(symbol {g.q(name)}\n\t\t(exclude_from_sim no) (in_bom yes) (on_board yes)\n",
           field("Reference", "U", TOP + 8.89),
           field("Value", name, TOP + 6.35),
           g.symbol_property("Footprint", "", 0, 0),
           g.symbol_property("Datasheet", "~", 0, 0),
           g.symbol_property("Description", "EEG / biopotential ADC", 0, 0),
           g.symbol_property("ki_fp_filters", "TQFP*64*PAG*", 0, 0)]
    for u, (label, col) in enumerate(units(channels), 1):
        power = "T" in col
        rows = 11 if power else max(len(v) for v in col.values())
        bot = TOP - (rows + 3) * G
        out.append(f"\t\t(symbol {g.q(f'{name}_{u}_1')}\n"
                   f"\t\t\t(rectangle (start {g.f(-HALF_W)} {g.f(TOP)}) (end {g.f(HALF_W)} {g.f(bot)})\n"
                   "\t\t\t\t(stroke (width 0.254) (type default)) (fill (type background)))\n")
        # the power unit has pins top and bottom, so its label sits in the middle
        ly = (TOP + bot) / 2 if power else TOP - G
        out.append(f"\t\t\t(text {g.q(label)} (at 0 {g.f(ly)} 0)\n"
                   "\t\t\t\t(effects (font (size 1.27 1.27))))\n")
        for side, x, rot in (("L", -HALF_W - G, 0), ("R", HALF_W + G, 180)):
            for i, p in enumerate(col.get(side, [])):
                if p:
                    out.append(pin(*p, x, TOP - (3 + i) * G, rot))
        for side, y, rot in (("T", TOP + G, 270), ("B", bot - G, 90)):
            row = col.get(side, [])
            for i, p in enumerate(row):
                if p:
                    out.append(pin(*p, round((i - len(row) // 2) * G, 4), y, rot))
        out.append("\t\t)\n")
    return "".join(out) + "\t)\n"


def part_symbol(mpn: str, channels: int, d: dict, fp: str) -> str:
    P = g.symbol_property
    pins = sorted((p for _, col in units(channels) for side in col.values() for p in side if p),
                  key=lambda p: p[0])
    reel = "PAGR" in mpn
    fields = [("Manufacturer", "Texas Instruments"), ("MPN", mpn), ("Function", "EEG / biopotential ADC"),
              ("Pinout", " ".join(f"{n}:{nm.strip('~{}')}" for n, nm, _ in pins)),
              ("Channels", str(channels)), ("Resolution", "24 bit"), ("Data rate", "250 SPS to 16 kSPS"),
              ("Input noise", "1 uVpp (70 Hz BW)"), ("AVDD", "4.75 to 5.25 V"), ("DVDD", "1.8 to 3.6 V"),
              ("Package", "TQFP-64 (PAG)"), ("Operating temperature", d["temp_range"]),
              ("Packing", "Tape and reel 1500" if reel else "Tray 160"),
              ("Series", "ADS1299")]
    desc = f"{channels}-channel 24-bit ADC for EEG and biopotential measurements, SPI, TQFP-64"
    return (f"\t(symbol {g.q(mpn)}\n\t\t(extends {g.q(f'U_ADC_ADS1299_{channels}CH')})\n"
            + field("Reference", "U", TOP + 8.89)
            + field("Value", mpn, TOP + 6.35)
            + P("Footprint", f"{FPLIB}:{fp}", 0, 0)
            + P("Datasheet", d["datasheet_url"], 0, 0)
            + P("Description", desc, 0, 0)
            + field("Spec", f"{channels}ch 24-bit EEG ADC", TOP + 3.81)
            + "".join(P(k, v, 0, 0) for k, v in fields)
            + P("ki_keywords", "ADC EEG ECG biopotential AFE TI ADS1299", 0, 0)
            + P("ki_fp_filters", "TQFP*64*PAG*", 0, 0)
            + "\t)\n")


def main() -> None:
    d = tomllib.loads((HERE / "data" / "ads1299.toml").read_text())
    p = d["package"]
    mdir = f"${{GIGALIB_DIR}}/{HERE.relative_to(REPO).as_posix()}/3dmodels/{FPLIB}.3dshapes"
    fpdir = HERE / "footprints" / f"{FPLIB}.pretty"
    fpdir.mkdir(parents=True, exist_ok=True)
    (fpdir / f"{p['name']}.kicad_mod").write_text(footprint(p, mdir))
    bases, parts = [], []
    for s in d["parts"]:
        n = s["channels"]
        bases.append(base_symbol(f"U_ADC_ADS1299_{n}CH", n))
        parts += [part_symbol(m, n, d, p["name"]) for m in s["mpns"]]
    (HERE / "symbols").mkdir(exist_ok=True)
    (HERE / "symbols" / f"{LIB}.kicad_sym").write_text(
        f"(kicad_symbol_lib\n\t(version {g.SYM_VERSION})\n\t(generator {g.q(g.GENERATOR)})\n"
        f'\t(generator_version "1.0")\n' + "".join(bases) + "".join(parts) + ")\n")
    print(f"{len(parts)} ADCs, {len(bases)} base symbols, 1 footprint")


if __name__ == "__main__":
    main()
