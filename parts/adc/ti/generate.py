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
AW, DW = 31.75, 31.75            # half widths of the analog and the digital unit
AX1 = 48.26                        # right edge of the analog unit, wider for the digital bus
TOP = 66.04                      # units share the top edge, so the shared fields fit both
CH1, CH_PITCH = TOP - 15.24, 10.16                 # IN1P; INxN is two grid steps below INxP
THIN = 0.1524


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


def channel_y(ch: int) -> float:
    return CH1 - (ch - 1) * CH_PITCH


def row_y(r: float) -> float:
    """Pin rows of the digital unit."""
    return TOP - (4 + r) * G


def units(channels: int) -> list:
    """The two units as (left edge, right edge, bottom, pins); a pin is (number, name, type, x, y, rotation)."""
    a, d = [], []
    bottom = TOP - 129.54

    def left(out, hw, y, num, name, typ):
        out.append((num, name, typ, -hw - G, y, 0))

    def right(out, hw, y, num, name, typ):
        out.append((num, name, typ, hw + G, y, 180))

    def row(out, y, rot, first, pins):
        for i, p in enumerate(pins):
            if p:
                out.append((*p, round(first + i * G, 4), y, rot))

    for ch in range(1, 9):
        for pol, num, dy in (("P", 18 - 2 * ch, 0), ("N", 17 - 2 * ch, -2 * G)):
            used = ch <= channels
            left(a, AW, channel_y(ch) + dy, num, f"IN{ch}{pol}" if used else f"NA_IN{ch}{pol}", I if used else PV)
    y = channel_y(8) - 2 * G
    for dy, num, name, typ in ((-3, 17, "SRB1", B), (-4, 18, "SRB2", B), (-5, 62, "BIASIN", I),
                               (-8, 61, "BIASINV", B), (-10, 60, "BIASREF", I)):
        left(a, AW, y + dy * G, num, name, typ)
    right(a, AX1, y - 9 * G, 63, "BIASOUT", O)
    for i, (num, name) in enumerate(((28, "VCAP1"), (30, "VCAP2"), (55, "VCAP3"), (26, "VCAP4"))):
        right(a, AX1, CH1 - i * 10 * G, num, name, PV)
    row(a, TOP + G, 270, 6 * G, [(24, "VREFP", B), (25, "VREFN", I)])
    row(a, TOP + G, 270, -3 * G, [(19, "AVDD", PW), (21, "AVDD", PW), (22, "AVDD", PW), (56, "AVDD", PW),
                                  (59, "AVDD", PW), (54, "AVDD1", PW)])
    row(a, bottom - G, 90, -3 * G, [(20, "AVSS", PW), (23, "AVSS", PW), (32, "AVSS", PW), (57, "AVSS", PW),
                                    (58, "AVSS", PW), (53, "AVSS1", PW)])

    for r, num, name, typ in ((0, 39, "~{CS}", I), (1, 40, "SCLK", I), (2, 34, "DIN", I), (3, 41, "DAISY_IN", I),
                              (6, 38, "START", I), (7, 36, "~{RESET}", I), (8, 35, "~{PWDN}", I),
                              (12, 37, "CLK", I), (16, 52, "CLKSEL", I), (18, 31, "RESV1", PV)):
        left(d, DW, row_y(r), num, name, typ)
    for r, num, name, typ in ((0, 43, "DOUT", O), (5, 47, "~{DRDY}", O), (8, 42, "GPIO1", B), (9, 44, "GPIO2", B),
                              (10, 45, "GPIO3", B), (11, 46, "GPIO4", B), (14, 64, "RESERVED", NC),
                              (15, 27, "NC", NC), (16, 29, "NC", NC)):
        right(d, DW, row_y(r), num, name, typ)
    dbot = row_y(18) - 3 * G
    row(d, TOP + G, 270, -G, [(48, "DVDD", PW), (50, "DVDD", PW)])
    row(d, dbot - G, 90, -G, [(33, "DGND", PW), (49, "DGND", PW), (51, "DGND", PW)])
    return [(-AW, AX1, bottom, a), (-DW, DW, dbot, d)]


# ------------------------------------------------- drawing inside the analog unit
def poly(*pts, w: float = THIN, fill: str = "none") -> str:
    xy = " ".join(f"(xy {g.f(x)} {g.f(y)})" for x, y in pts)
    return (f"\t\t\t(polyline (pts {xy})\n\t\t\t\t(stroke (width {g.f(w)}) (type default)) "
            f"(fill (type {fill})))\n")


def circle(x: float, y: float, r: float, fill: str = "none") -> str:
    return (f"\t\t\t(circle (center {g.f(x)} {g.f(y)}) (radius {g.f(r)})\n"
            f"\t\t\t\t(stroke (width {g.f(THIN)}) (type default)) (fill (type {fill})))\n")


def text(s: str, x: float, y: float, size: float = 1.27) -> str:
    return (f"\t\t\t(text {g.q(s)} (at {g.f(x)} {g.f(y)} 0)\n"
            f"\t\t\t\t(effects (font (size {g.f(size)} {g.f(size)}))))\n")


def dot(x: float, y: float) -> str:
    return circle(x, y, 0.3, "outline")


def switch(a: tuple, b: tuple) -> str:
    """An open switch from a to b, both on one horizontal or vertical line."""
    L = abs(b[0] - a[0]) + abs(b[1] - a[1])
    u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
    n = (abs(u[1]), abs(u[0]))                        # the blade opens up or to the right
    r, gap = 0.25, 1.8
    at = lambda s, o=0.0: (a[0] + u[0] * s + n[0] * o, a[1] + u[1] * s + n[1] * o)
    s0, s1 = (L - gap) / 2, (L + gap) / 2
    return (poly(a, at(s0 - r)) + circle(*at(s0), r) + poly(at(s0 + r), at(s1 - 0.1, 0.85))
            + circle(*at(s1), r) + poly(at(s1 + r), b))


def analog_drawing(channels: int) -> str:
    x0 = -AW
    mux0, mux1 = x0 + 8.89, x0 + 22.86                 # the input multiplexer
    srb2, srb1, tap = x0 + 11.43, x0 + 13.97, x0 + 20.32
    pga = x0 + 25.4
    res, bus, adc = x0 + 35.56, x0 + 40.64, x0 + 43.18
    yb = channel_y(8) - 2 * G                          # IN8N
    srb1_y, srb2_y, biasin_y = yb - 3 * G, yb - 4 * G, yb - 5 * G
    inv_y, ref_y = yb - 8 * G, yb - 10 * G
    mux_top, mux_bot = CH1 + G, yb - 2 * G
    out = [poly((mux0, mux_top), (mux1, mux_top), (mux1, mux_bot), (mux0, mux_bot), (mux0, mux_top), w=0.254),
           text("MUX", (mux0 + mux1) / 2, mux_top + 1.27)]
    for ch in range(1, channels + 1):
        yp = channel_y(ch)
        yn, ym = yp - 2 * G, yp - G
        for y, rail in ((yp, srb2), (yn, srb1)):
            # pin, series switch, on to the PGA; a second switch to the SRB rail
            out += [poly((x0 + 7.62, y), (x0 + 15.24, y)), switch((x0 + 15.24, y), (x0 + 19.05, y)),
                    poly((x0 + 19.05, y), (pga, y)), dot(tap, y),
                    switch((tap, y), (tap, y - G)), poly((tap, y - G), (rail, y - G))]
        # one box per differential pair
        bx0, bx1, by0, by1 = x0 + 0.508, x0 + 7.62, yp + 1.524, yn - 1.524
        out += [poly((bx0, by0), (bx1, by0), (bx1, by1), (bx0, by1), (bx0, by0), w=0.254),
                text(f"CH{ch}", x0 + 3.556, ym)]
        out += [dot(srb2, yp - G), dot(srb1, yn - G),
                poly((pga, ym + 3.81), (pga + 7.62, ym), (pga, ym - 3.81), (pga, ym + 3.81), w=0.254),
                text(f"PGA{ch}", pga + 2.54, ym, 1.016)]
        for s in (1, -1):                              # both outputs: to the ADC and to the bias sense
            line_y, sw_y = ym + s * 1.27, ym + s * 2.54
            r0, r1 = ym + s * 1.55, ym + s * 2.26
            out += [poly((pga + 5.08, line_y), (adc + 0.847, line_y)), dot(res, line_y),
                    poly((res, line_y), (res, r0)), poly((res, r1), (res, sw_y)),
                    poly((res - 0.3, r0), (res + 0.3, r0), (res + 0.3, r1), (res - 0.3, r1), (res - 0.3, r0)),
                    switch((res, sw_y), (bus, sw_y)), dot(bus, sw_y)]
        out += [poly((adc, ym), (adc + 2.54, ym + 3.81), (adc + 10.16, ym + 3.81), (adc + 10.16, ym - 3.81),
                     (adc + 2.54, ym - 3.81), (adc, ym), w=0.254),
                text(f"ADC{ch}", adc + 5.842, ym)]
    # every ADC puts its 24-bit result on a bus to the digital unit
    mids = [channel_y(ch) - G for ch in range(1, channels + 1)]
    out_x, bus_x, box_x = adc + 10.16, adc + 13.97, adc + 17.78
    mid = round((mids[0] + mids[-1]) / 2, 4)
    for ym in mids:
        out += [poly((out_x, ym), (bus_x, ym), w=0.508), dot(bus_x, ym),
                poly((out_x + 1.4, ym - 0.6), (out_x + 2.4, ym + 0.6)), text("24", out_x + 1.9, ym + 1.4, 0.9)]
    out += [poly((bus_x, mids[0]), (bus_x, mids[-1]), w=0.508),
            poly((bus_x, mid), (box_x, mid), w=0.508), arrow((box_x, mid), "r"),
            block(box_x, mid - 12.7, box_x + 8.89, mid + 12.7, "Digital")]
    # VREFP and VREFN come in from the top and run down through the ADC stack
    for x in (6 * G, 7 * G):
        above = TOP - 8.89                             # just below the pin names
        for ym in mids:
            out += [poly((x, above), (x, ym + 3.81)), arrow((x, ym + 3.81), "d")]
            above = ym - 3.81
    # SRB1, SRB2 and BIASIN enter the multiplexer from below
    out += [poly((x0 + 6.35, srb1_y), (srb1, srb1_y), (srb1, channel_y(1) - 3 * G)),
            poly((x0 + 6.35, srb2_y), (srb2, srb2_y), (srb2, channel_y(1) - G)),
            poly((x0 + 8.89, biasin_y), (tap, biasin_y), (tap, mux_bot))]
    # bias amplifier: the sense rail and BIASINV on the inverting input, BIASREF on the other
    amp, ay = x0 + 30.48, (inv_y + ref_y) / 2
    node, join_y = x0 + 25.4, inv_y + 2 * G
    out += [poly((bus, channel_y(1) - G + 2.54), (bus, join_y), (node, join_y), (node, inv_y)), dot(node, inv_y),
            poly((x0 + 10.16, inv_y), (amp, inv_y)), poly((x0 + 10.16, ref_y), (amp, ref_y)),
            poly((amp, ay + 3.81), (amp + 7.62, ay), (amp, ay - 3.81), (amp, ay + 3.81), w=0.254),
            poly((amp + 7.62, ay), (AX1 - 11.43, ay)),
            text("-", amp + 1.27, inv_y), text("+", amp + 1.27, ref_y), text("BIAS", amp + 3.81, ay, 1.016)]
    return "".join(out)


def pin(num, name, typ, x, y, rot) -> str:
    hide = " hide" if typ == NC else ""           # KLC S4.6: not-connected pins are hidden
    return (f"\t\t\t(pin {typ} line (at {g.f(x)} {g.f(y)} {rot}) (length 2.54){hide}\n"
            f"\t\t\t\t(name {g.q(name)} (effects (font (size 1.27 1.27))))\n"
            f"\t\t\t\t(number {g.q(str(num))} (effects (font (size 1.27 1.27))))\n\t\t\t)\n")


def field(key: str, value: str, y: float) -> str:
    """Visible field above the box, clear of the top pins."""
    return (f"\t\t(property {g.q(key)} {g.q(value)}\n\t\t\t(at {g.f(-DW)} {g.f(y)} 0)\n"
            "\t\t\t(effects (font (size 1.27 1.27)) (justify left))\n\t\t)\n")


def arrow(tip: tuple, d: str) -> str:
    """Filled arrow head pointing l, r, u or d."""
    ux, uy = {"l": (-1, 0), "r": (1, 0), "u": (0, 1), "d": (0, -1)}[d]
    bx, by = tip[0] - 1.016 * ux, tip[1] - 1.016 * uy
    a, b = (bx - 0.45 * uy, by + 0.45 * ux), (bx + 0.45 * uy, by - 0.45 * ux)
    return poly(tip, a, b, tip, fill="outline")


def block(x0: float, y0: float, x1: float, y1: float, name: str) -> str:
    return (poly((x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0), w=0.254)
            + text(name, (x0 + x1) / 2, (y0 + y1) / 2))


def digital_drawing(channels: int) -> str:
    y = row_y
    spi0, spi1 = -16.51, -3.81                        # block edges
    c0, c1 = 3.81, 16.51
    out = [text("Digital", 17.78, TOP - 5.08),
           block(spi0, y(-1), spi1, y(4), "SPI"), block(c0, y(4), c1, y(12), "Control")]
    # serial port
    for r, x in ((0, -24.13), (1, -22.86), (2, -24.13), (3, -19.05)):
        out += [poly((x, y(r)), (spi0, y(r))), arrow((spi0, y(r)), "r")]
    out += [poly((spi1, y(0)), (22.86, y(0))), arrow((22.86, y(0)), "r")]
    out += [poly((-10.16, y(4)), (-10.16, y(5)), (c0, y(5))), arrow((-10.16, y(4)), "u"), arrow((c0, y(5)), "r")]
    # control inputs, data ready, GPIO
    for r, x in ((6, -21.59), (7, -21.59), (8, -22.86)):
        out += [poly((x, y(r)), (c0, y(r))), arrow((c0, y(r)), "r")]
    out += [poly((c1, y(5)), (22.86, y(5))), arrow((22.86, y(5)), "r")]
    for r in (8, 9, 10, 11):
        out += [poly((c1, y(r)), (22.86, y(r))), arrow((c1, y(r)), "l"), arrow((22.86, y(r)), "r")]
    out += [text(f"ADC1..{channels}", 10.16, y(1.4)), poly((10.16, y(2.2)), (10.16, y(4))), arrow((10.16, y(4)), "d")]
    # clock: CLKSEL picks the CLK pin or the internal oscillator
    m0, m1 = -5.08, -2.54
    out += [block(-20.32, y(13), -8.89, y(15), "Oscillator"),
            poly((m0, y(10.8)), (m1, y(11.6)), (m1, y(14.4)), (m0, y(15.2)), (m0, y(10.8)), w=0.254),
            poly((-24.13, y(12)), (m0, y(12))), arrow((m0, y(12)), "r"),
            poly((-8.89, y(14)), (m0, y(14))), arrow((m0, y(14)), "r"),
            poly((-22.86, y(16)), (-3.81, y(16)), (-3.81, y(14.8))), arrow((-3.81, y(14.8)), "u"),
            poly((m1, y(13)), (10.16, y(13)), (10.16, y(12))), arrow((10.16, y(12)), "u")]
    return "".join(out)


def base_symbol(name: str, channels: int) -> str:
    g.uid_scope(name)
    out = [f"\t(symbol {g.q(name)}\n\t\t(exclude_from_sim no) (in_bom yes) (on_board yes)\n",
           field("Reference", "U", TOP + 8.89),
           field("Value", name, TOP + 6.35),
           g.symbol_property("Footprint", "", 0, 0),
           g.symbol_property("Datasheet", "~", 0, 0),
           g.symbol_property("Description", "EEG / biopotential ADC", 0, 0),
           g.symbol_property("ki_fp_filters", "TQFP*64*PAG*", 0, 0)]
    for u, (x0, x1, bot, pins) in enumerate(units(channels), 1):
        out.append(f"\t\t(symbol {g.q(f'{name}_{u}_1')}\n"
                   f"\t\t\t(rectangle (start {g.f(x0)} {g.f(TOP)}) (end {g.f(x1)} {g.f(bot)})\n"
                   "\t\t\t\t(stroke (width 0.254) (type default)) (fill (type background)))\n")
        if u == 1:
            out += [text("Analog", 0, TOP - 11.43), analog_drawing(channels)]
        else:
            out.append(digital_drawing(channels))
        out += [pin(*p) for p in pins]
        out.append("\t\t)\n")
    return "".join(out) + "\t)\n"


def part_symbol(mpn: str, channels: int, d: dict, fp: str) -> str:
    P = g.symbol_property
    pins = sorted((p[:3] for *_, unit in units(channels) for p in unit), key=lambda p: p[0])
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
