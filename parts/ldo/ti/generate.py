#!/usr/bin/env python3
"""Generate the KiCad libraries for TI linear regulators (LDOs).

Reads data/series.toml, data/packages.toml and data/parts/*.csv and writes,
next to this file:

    symbols/TI_LDO.kicad_sym           a base symbol per series and pinout, a
                                       derived one per orderable part number
    footprints/TI_Packages.pretty/     from TI's own "EXAMPLE BOARD LAYOUT"
    data/generated/models.json         lead positions for make_models.py

Python 3.11+, standard library only.

    python parts/ldo/ti/generate.py
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import sys
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(REPO))
from common import kicad as g  # noqa: E402

DATA = HERE / "data"
MODEL_ROOT = f"${{GIGALIB_DIR}}/{HERE.relative_to(REPO).as_posix()}/3dmodels"
LIB = "TI_LDO"
FPLIB = "TI_Packages"
SW = 0.12            # silk width
CLEAR = 0.2          # silk to copper, as in the passives
CRT_FILLET = 0.1     # radius of the inner courtyard corners, as on the inductors
MASK_OVER = 0.05     # copper under the solder mask on mask-defined pads (TI: 0.05 min)

# Package body in footprint coordinates where TI's body_x/body_y don't map
# straight onto the footprint (leads along y, or a tab that offsets the body).
# (x0, x1, y0, y1, height, tab (end x, half width) or None)
BODY = {
    "DCY4": (-1.75, 1.75, -3.25, 3.25, 1.6, None),                  # SOT-223: tab is a wide lead
    "NDP3": (-2.345, 3.75, -3.27, 3.27, 2.4, (4.825, 2.605)),       # DPAK
    "KVU3": (-2.4, 3.695, -3.26, 3.26, 2.4, (4.775, 2.605)),        # DPAK (KVU)
    "KTT3": (-2.9, 5.74, -5.08, 5.08, 4.55, (7.0, 5.08)),           # D2PAK
}
BODY["KTT3A"] = BODY["KTT3"]
BODY["KTT5"] = BODY["KTT3"]


# ------------------------------------------------------------------ data --
def load():
    series = tomllib.loads((DATA / "series.toml").read_text())["series"]
    packages = tomllib.loads((DATA / "packages.toml").read_text())["packages"]
    rows = []
    for key in series:
        f = DATA / "parts" / f"{key}.csv"
        for r in csv.DictReader(f.read_text().splitlines()):
            if r["status"].upper() == "ACTIVE":
                rows.append(r)
    return series, packages, rows


def is_adj(r) -> bool:
    return not _is_num(r["vout_V"])


def _is_num(s) -> bool:
    try:
        float(s)
        return True
    except ValueError:
        return False


def pinout_key(s: dict, r: dict) -> str:
    po = s["pinout"]
    pk = r["package"]
    for k in (pk + ("_adj" if is_adj(r) else "_fixed"), pk):
        if k in po:
            return k
    raise KeyError(f"{r['mpn']}: no pinout for {pk}")


def fp_name(pk: str, P: dict) -> str:
    p = P[pk]
    nm = p["name"].split(" (")[0].replace(" ", "-")
    dwg = p["drawing_layout"].split()[0]
    return f"{nm}_TI_{dwg}"


# --------------------------------------------------------------- symbols --
def pins_for(s, key, adj, pads) -> list[dict]:
    """Pin list with fixed/adj naming; pins the footprint has no pad for are dropped."""
    out = []
    for p in s["pinout"][key]["pins"]:
        if p["num"] not in pads:
            continue
        n = p["name"]
        if n == "ADJ/GND":
            n = "ADJ" if adj else "GND"
            t = "input" if adj else "power_in"
        else:
            t = p["type"]
        if n in ("VIN",):
            n = "IN"
        if n in ("VOUT",):
            n = "OUT"
        if n == "DNC":
            t = "no_connect"
        out.append({"num": p["num"], "name": n, "type": t})
    return out


def side(name: str, typ: str, neg: bool) -> str:
    n = name.upper()
    if n.startswith(("IN", "EN", "~{ON}")):
        return "L"
    if n in ("GND", "EP") or (n == "ADJ" and not neg):
        return "B"                                # a negative regulator's ADJ is its feedback pin
    if typ == "no_connect" or n == "NC":
        return "NC"
    return "R"                                    # OUT, FB, NR, ANY-OUT bit pins etc.


# pin-name boxes, used to size the body so that no two names meet (mm)
CHAR_W, TEXT_H, INSET = 1.2, 1.3, 0.5
SIDE_GAP, GAP, CORNER_GAP = 1.0, 0.7, 0.3    # side by side (reads as one word), stacked, corner to corner


def text_len(name: str) -> float:
    return len(name.replace("~{", "").replace("}", "")) * CHAR_W


def meet(a: tuple, b: tuple) -> bool:
    dx = max(a[0] - b[2], b[0] - a[2])            # free space between the boxes, < 0 if they overlap
    dy = max(a[1] - b[3], b[1] - a[3])
    if dy <= 0:
        return dx < SIDE_GAP
    if dx <= 0:
        return dy < GAP
    return math.hypot(dx, dy) < CORNER_GAP


def side_box(name: str, y: float, edge: float, inward: int) -> tuple:
    x0, x1 = sorted((edge + inward * INSET, edge + inward * (INSET + text_len(name))))
    return (x0, y - TEXT_H / 2, x1, y + TEXT_H / 2)


def fit_body(half_w: float, min_rows: int, left: list, right: list, bottom: list) -> tuple[float, float, list, list]:
    """Lowest body of the given half width where no two pin names meet; a body is never widened
    for the bottom names. left is (name, row), right is names top to bottom, bottom is names.
    Returns top, bottom edge, the row of each right pin and the x of each bottom pin."""
    G = 2.54
    n = len(bottom)
    # a right name that would meet the left name in its row moves one row down
    taken = {row: name for name, row in left}
    right_rows, row = [], 0
    for name in right:
        row += 1
        while row in taken and meet(side_box(taken[row], 0, -half_w, 1), side_box(name, 0, half_w, -1)):
            row += 1
        right_rows.append(row)
    rows = max([r for _, r in left] + right_rows + [min_rows])
    xs = [(i - (n - 1) / 2) * 2 * G for i in range(n)]       # centred, 5.08 mm apart
    for total in range(rows, rows + 8):
        top = math.ceil(total / 2) * G
        bot = top - (total + 1) * G
        # the NR pin goes to the bottom row, or stays in its own if a bottom name is in the way
        lowest = [total if t.startswith("NR") else r for t, r in zip(right, right_rows)]
        for at in (lowest, right_rows):
            sides = ([side_box(t, top - r * G, -half_w, 1) for t, r in left]
                     + [side_box(t, top - r * G, half_w, -1) for t, r in zip(right, at)])
            boxes = [(x - TEXT_H / 2, bot + INSET, x + TEXT_H / 2, bot + INSET + text_len(t))
                     for x, t in zip(xs, bottom)]
            if not any(meet(a, b) for a in boxes for b in sides):
                return top, bot, at, xs
    raise ValueError("pin names do not fit")


def base_symbol(name: str, pins: list[dict]) -> str:
    G = 2.54
    neg = "_NEG_" in name
    groups = {"L": [], "R": [], "B": [], "NC": []}
    for p in pins:
        groups[side(p["name"], p["type"], neg)].append(p)
    groups["L"].sort(key=lambda p: not p["name"].startswith("IN"))          # IN above EN
    # right side: OUT, then feedback; the noise reduction capacitor goes to the bottom right
    groups["R"].sort(key=lambda p: (0 if p["name"].startswith("OUT") else
                                    1 if p["name"] in ("FB", "SNS", "SENSE/FB", "ADJ") else
                                    3 if p["name"].startswith("NR") else 2))

    def stack(lst):
        """Same-name pins stack on one position (first visible)."""
        order, seen = [], {}
        for p in lst:
            if p["name"] in seen and p["name"] not in ("NC",):
                seen[p["name"]].append(p)
            else:
                seen[p["name"]] = [p]
                order.append(seen[p["name"]])
        return order

    L, R, B = stack(groups["L"]), stack(groups["R"]), stack(groups["B"])
    # negative regulators keep their unconnected pins hidden (TPS7A33 has 12)
    nc = [] if neg else groups["NC"]
    hidden_nc = groups["NC"] if neg else []
    plain = lambda grps: max([len(x[0]["name"].replace("~{", "").replace("}", "")) for x in grps] + [0])
    if neg:
        half_w = max(math.ceil(((plain(L) + plain(R[:2])) * 1.1 + 2.0) / 2 / G) * G, 2 * G)
    else:
        lw = max([len(x[0]["name"]) for x in L] + [0])
        rw = max([len(x[0]["name"]) for x in R] + [0])
        half_w = max(math.ceil(((lw + rw) * 0.7 + 2.5) / 2 / G) * G, math.ceil(len(B) * G / 2 / G + 0.5) * G, 2 * G)
    # height cannot help a single name that is longer than the body (SENSE/FB)
    longest = max(text_len(x[0]["name"]) for x in L + R)
    half_w = max(half_w, math.ceil((longest + 2 * INSET) / 2 / G) * G)
    left = [(x[0]["name"], i + 1) for i, x in enumerate(L)] + [(p["name"], len(L) + 2 + i) for i, p in enumerate(nc)]
    min_rows = 3 if neg or any(x[0]["name"].startswith("NR") for x in R) else 2
    top, bot, right_rows, xs = fit_body(half_w, min_rows, left, [x[0]["name"] for x in R], [x[0]["name"] for x in B])
    left_at = [top - G * (i + 1) for i in range(len(L))]
    nc_at = [top - G * (len(L) + 2 + i) for i in range(len(nc))]
    right_at = [top - G * r for r in right_rows]
    POS[name] = (top + 1.27 + G * 0.5, bot - 2 * G)
    out = [f"\t(symbol {g.q(name)}\n\t\t(exclude_from_sim no) (in_bom yes) (on_board yes)\n",
           g.symbol_property("Reference", "U", 0, top + 1.27 + G * 0.5, hidden=False),
           g.symbol_property("Value", name, 0, bot - 2 * G, hidden=False),
           g.symbol_property("Footprint", "", 0, 0),
           g.symbol_property("Datasheet", "~", 0, 0),
           g.symbol_property("Description", "Negative linear regulator (LDO)" if neg else "Linear regulator (LDO)", 0, 0),
           g.symbol_property("ki_keywords", "LDO regulator linear" + (" negative" if neg else ""), 0, 0),
           f"\t\t(symbol {g.q(name + '_0_1')}\n"
           f"\t\t\t(rectangle (start {g.f(-half_w)} {g.f(top)}) (end {g.f(half_w)} {g.f(bot)})\n"
           f"\t\t\t\t(stroke (width 0.254) (type default)) (fill (type background)))\n\t\t)\n",
           f"\t\t(symbol {g.q(name + '_1_1')}\n"]

    def pin(p, x, y, rot, hide=False):
        typ = "passive" if hide else p["type"]          # KLC: stacked extras passive, invisible
        return (f"\t\t\t(pin {typ} line (at {g.f(x)} {g.f(y)} {rot}) (length 2.54){' hide' if hide else ''}\n"
                f"\t\t\t\t(name {g.q(p['name'])} (effects (font (size 1.27 1.27))))\n"
                f"\t\t\t\t(number {g.q(p['num'])} (effects (font (size 1.27 1.27))))\n\t\t\t)\n")

    for grp, y in zip(L, left_at):
        for i, p in enumerate(grp):
            out.append(pin(p, -half_w - G, y, 0, hide=i > 0))
    for p, y in zip(nc, nc_at):
        out.append(pin(p, -half_w - G, y, 0))
    for grp, y in zip(R, right_at):
        for i, p in enumerate(grp):
            out.append(pin(p, half_w + G, y, 180, hide=i > 0))
    for x, grp in zip(xs, B):
        for i, p in enumerate(grp):
            out.append(pin(p, x, bot - G, 90, hide=i > 0))
    for p in hidden_nc:
        out.append(pin(p | {"type": "no_connect"}, -half_w, bot + G, 0, hide=False).replace(" (length 2.54)", " (length 2.54) hide"))
    out.append("\t\t)\n\t)\n")
    return "".join(out)


def fmt_v(v: float) -> str:
    return f"{g.num(v)} V"


def part_symbol(r, s, base, P) -> str:
    Pp = g.symbol_property
    adj = is_adj(r)
    if adj:
        rng = r["vout_range"]
        if r["vout_V"].upper() == "ANY-OUT":
            vout = f"ANY-OUT {rng} V"
        elif "(" in rng:
            vout = f"adj {rng}".replace(" (", " V (", 1)
        else:
            vout = f"adj {rng} V" if rng else "adj"
    else:
        vout = fmt_v(float(r["vout_V"]))
    iout = s["iout_max_A"]
    neg = s["vin_max"] < 0
    vmin = s.get("vin_min_fixed", {}).get(r["vout_V"], s.get("vin_min"))
    pk = P[r["package"]]
    spec = f"{('ANY-OUT' if r['vout_V'].upper() == 'ANY-OUT' else 'ADJ') if adj else g.num(float(r['vout_V'])) + 'V'} {g.num(iout * 1000) + 'mA' if iout < 1 else g.num(iout) + 'A'}{' neg' if neg and adj else ''} LDO"
    desc = ", ".join(x for x in (
        f"{s['description']}", f"Vout {vout}", (f"Vin {'' if vmin else 'up to '}{g.num(s['vin_max'])}{' to ' + g.num(vmin) if vmin else ''} V" if neg
         else f"Vin {g.num(vmin) + '-' if vmin else 'up to '}{g.num(s['vin_max'])} V"),
        f"{pk['name']}", r["notes"]) if x)
    fields = [("Manufacturer", "Texas Instruments"), ("MPN", r["mpn"]), ("Function", "LDO"),
              ("Pinout", PINOUT_TXT[base]), ("Vout", vout), ("Vin min", fmt_v(vmin) if vmin else ""),
              ("Vin max", fmt_v(s["vin_max"])), ("Iout", f"{g.num(iout)} A"),
              ("Accuracy", r["accuracy"]),
              ("Dropout", f"{g.num(s['dropout_typ_mV'])} mV typ" if s.get("dropout_typ_mV")
                          else f"{g.num(s['dropout_max_mV'])} mV max" if s.get("dropout_max_mV") else ""),
              ("Iq", f"{g.num(s['iq_typ_uA'])} uA typ" if s.get("iq_typ_uA") else ""),
              ("Noise", f"{g.num(s['noise_uVrms'])} uVrms" if s.get("noise_uVrms") else s.get("noise_text", "")),
              ("PSRR", f"{g.num(s['psrr_dB'])} dB" if s.get("psrr_dB") else ""),
              ("Package", f"{pk['name']} ({pk['ti_designator']})"),
              ("Operating temperature", r["temp_range"]), ("Marking", r["device_marking"]),
              ("Packing", f"{r['carrier']} {r['reel_qty']}"), ("Series", r["series"])]
    return (
        f"\t(symbol {g.q(r['mpn'])}\n\t\t(extends {g.q(base)})\n"
        + Pp("Reference", "U", 0, POS[base][0], hidden=False)
        + Pp("Value", r["mpn"], 0, POS[base][1], hidden=False)
        + Pp("Footprint", f"{FPLIB}:{fp_name(r['package'], P)}", 0, 0)
        + Pp("Datasheet", s["datasheet_url"], 0, 0)
        + Pp("Description", desc, 0, 0)
        + Pp("Spec", spec, 0, POS[base][1] - 2.54, hidden=False)
        + "".join(Pp(k, v, 0, 0) for k, v in fields if v)
        + Pp("ki_keywords", f"LDO regulator linear {'negative ' if neg else ''}TI {r['series']} {pk['name']}", 0, 0)
        + "\t)\n")


PINOUT_TXT: dict[str, str] = {}
POS: dict[str, tuple] = {}


# ------------------------------------------------------------- footprints --
def pad_box(p) -> g.RRect:
    if p.get("polygon"):
        xs = [a for a, _ in p["polygon"]]
        ys = [b for _, b in p["polygon"]]
        return g.RRect((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2,
                       (max(xs) - min(xs)) / 2, (max(ys) - min(ys)) / 2, 0)
    if p.get("shape", "").startswith("diamond"):
        d = p["w"] / math.sqrt(2) + MASK_OVER * math.sqrt(2)
        return g.RRect(p["x"], p["y"], d, d, 0)
    if p.get("shape") == "rect_chamfered_inner":
        return g.RRect(p["x"], p["y"], p["w"] / 2 + MASK_OVER, p["h"] / 2 + MASK_OVER, 0)
    r = p["w"] / 2 if p.get("shape") == "circle" else pad_r(p)
    return g.RRect(p["x"], p["y"], p["w"] / 2, p["h"] / 2, r)


def pad_r(p) -> float:
    m = min(p["w"], p["h"])
    return round(min(0.25 * m, max(0.05, 0.08 * m)), 3)


def via_text(num: str, pk: dict) -> str:
    return "".join(f"\t(pad {num} thru_hole circle (at {g.f(v['x'])} {g.f(v['y'])}) "
                   f"(size {g.f(v['drill'] + 0.2)} {g.f(v['drill'] + 0.2)}) (drill {g.f(v['drill'])})\n"
                   f"\t\t(layers \"*.Cu\") (remove_unused_layers no) (uuid {g.q(g.uid())}))\n"
                   for v in pk.get("thermal_vias") or [])


def paste_grid(x, y, w, h, n, lin=0.8) -> str:
    """n x n paste windows covering lin^2 of the pad."""
    out = ""
    gap = (1 - lin) / n
    cw, ch = w * lin / n, h * lin / n
    for i in range(n):
        for j in range(n):
            cx = x - w / 2 + w * (gap / 2 + i / n) + cw / 2
            cy = y - h / 2 + h * (gap / 2 + j / n) + ch / 2
            out += (f"\t(pad \"\" smd roundrect (at {g.f(cx)} {g.f(cy)}) (size {g.f(cw)} {g.f(ch)})\n"
                    f"\t\t(layers \"F.Paste\") (roundrect_rratio 0.15) (uuid {g.q(g.uid())}))\n")
    return out


def pad_text(p, pk) -> str:
    x, y, w, h = p["x"], p["y"], p["w"], p["h"]
    num = g.q(p["num"])
    U = lambda: g.q(g.uid())
    kind = p.get("pad_type", "smd")
    if p.get("shape") == "circle":
        return (f"\t(pad {num} smd circle (at {g.f(x)} {g.f(y)}) (size {g.f(w)} {g.f(h)})\n"
                f"\t\t(layers \"F.Cu\" \"F.Paste\" \"F.Mask\") (uuid {U()}))\n")
    if p.get("shape") == "rect_chamfered_inner":
        # solder mask defined: TI dimensions the opening, copper runs MASK_OVER under the mask
        sx, sy = (1 if x > 0 else -1), (1 if y > 0 else -1)

        def outline(e):
            """Opening grown by e, relative to the pad centre; the corner facing the thermal pad is cut at 45 deg."""
            a, b = w / 2 + e, h / 2 + e
            k = -w / 2 + (h / 2 - 0.03) - e * math.sqrt(2)                # line u + v = k through the chamfer
            pts = [(-a, b), (a, b), (a, -b), (k + b, -b), (-a, k + a)]
            return " ".join(f"(xy {g.f(sx * u)} {g.f(sy * v)})" for u, v in pts)
        prim = lambda e: (f"\t\t(options (clearance outline) (anchor circle))\n"
                          f"\t\t(primitives (gr_poly (pts {outline(e)}) (width 0) (fill yes)))\n\t\t(uuid {U()}))\n")
        return (f"\t(pad {num} smd custom (at {g.f(x)} {g.f(y)}) (size 0.15 0.15)\n"
                f"\t\t(layers \"F.Cu\")\n{prim(MASK_OVER)}"
                f"\t(pad \"\" smd custom (at {g.f(x)} {g.f(y)}) (size 0.15 0.15)\n"
                f"\t\t(layers \"F.Mask\" \"F.Paste\") (solder_mask_margin 0)\n{prim(0.0)}")
    if p.get("shape", "").startswith("diamond"):
        poly = lambda d: (f"\t\t(options (clearance outline) (anchor circle))\n"
                          f"\t\t(primitives (gr_poly (pts (xy 0 {g.f(-d)}) (xy {g.f(d)} 0) (xy 0 {g.f(d)}) (xy {g.f(-d)} 0))"
                          f" (width 0) (fill yes)))\n\t\t(uuid {U()}))\n")
        d = w / math.sqrt(2)
        return (f"\t(pad {num} smd custom (at {g.f(x)} {g.f(y)}) (size 0.3 0.3)\n"
                f"\t\t(layers \"F.Cu\")\n{poly(d + MASK_OVER * math.sqrt(2))}"
                f"\t(pad \"\" smd custom (at {g.f(x)} {g.f(y)}) (size 0.3 0.3)\n"
                f"\t\t(layers \"F.Mask\") (solder_mask_margin 0)\n{poly(d)}"
                f"\t(pad \"\" smd custom (at {g.f(x)} {g.f(y)}) (size 0.3 0.3)\n"
                f"\t\t(layers \"F.Paste\")\n{poly(d * math.sqrt(0.88))}")
    if p.get("polygon"):
        pts = " ".join(f"(xy {g.f(a - x)} {g.f(b - y)})" for a, b in p["polygon"])
        return (f"\t(pad {num} smd custom (at {g.f(x)} {g.f(y)}) (size 1 1)\n"
                f"\t\t(layers \"F.Cu\" \"F.Mask\")\n"
                f"\t\t(options (clearance outline) (anchor rect))\n"
                f"\t\t(primitives (gr_poly (pts {pts}) (width 0) (fill yes)))\n\t\t(uuid {U()}))\n"
                + paste_grid(x, y, 6.99, 8.33, 3))
    rr = pad_r(p) / min(w, h)
    if kind == "stub":      # bare copper past the thermal pad; its paste is listed with that pad
        return (f"\t(pad {num} smd roundrect (at {g.f(x)} {g.f(y)}) (size {g.f(w)} {g.f(h)})\n"
                f"\t\t(layers \"F.Cu\" \"F.Mask\") (roundrect_rratio {rr:.4g}) (uuid {U()}))\n")
    big = w * h > 6
    if kind == "thermal" and p.get("mask_opening_w"):
        mw, mh = p["mask_opening_w"], p["mask_opening_h"]
        return (f"\t(pad {num} smd roundrect (at {g.f(x)} {g.f(y)}) (size {g.f(w)} {g.f(h)})\n"
                f"\t\t(layers \"F.Cu\") (roundrect_rratio {rr:.4g}) (uuid {U()}))\n"
                f"\t(pad \"\" smd roundrect (at {g.f(x)} {g.f(y)}) (size {g.f(mw)} {g.f(mh)})\n"
                f"\t\t(layers \"F.Mask\") (roundrect_rratio 0.05) (uuid {U()}))\n"
                + paste_grid(x, y, mw, mh, 2) + via_text(num, pk))
    if kind == "thermal" or (kind == "tab" and big):
        n = 2 if max(w, h) > 1.2 else 1
        stencil = pk.get("stencil_ep_openings")
        paste = ("".join(f"\t(pad \"\" smd roundrect (at {g.f(o['x'])} {g.f(o['y'])}) (size {g.f(o['w'])} {g.f(o['h'])})\n"
                         f"\t\t(layers \"F.Paste\") (roundrect_rratio 0.15) (uuid {U()}))\n" for o in stencil)
                 if stencil and kind == "thermal" else paste_grid(x, y, w, h, n, 0.8))
        out = (f"\t(pad {num} smd roundrect (at {g.f(x)} {g.f(y)}) (size {g.f(w)} {g.f(h)})\n"
               f"\t\t(layers \"F.Cu\" \"F.Mask\") (roundrect_rratio {rr:.4g}) (uuid {U()}))\n" + paste)
        return out + (via_text(num, pk) if kind == "thermal" else "")
    return (f"\t(pad {num} smd roundrect (at {g.f(x)} {g.f(y)}) (size {g.f(w)} {g.f(h)})\n"
            f"\t\t(layers \"F.Cu\" \"F.Paste\" \"F.Mask\") (roundrect_rratio {rr:.4g}) (uuid {U()}))\n")


def body_of(key, pk):
    if key in BODY:
        x0, x1, y0, y1, H, tab = BODY[key]
        return (x0, x1, y0, y1), H, tab
    bx, by = pk["body_x"], pk["body_y"]
    H = pk.get("height_nom") or pk["height_max"] * 0.92
    return (-bx / 2, bx / 2, -by / 2, by / 2), H, None


def style_of(key, pk) -> str:
    if any(p.get("shape") == "circle" for p in pk["pads"]):
        return "bga"
    if pk["name"].split("-")[0] in ("X2SON", "WSON", "VSON", "VQFN"):
        return "nolead"
    return "gullwing"


def occupied(body: tuple, tab, pads: list, boxes: list) -> list:
    """Rectangles (x0, y0, x1, y1) the part takes up: body, tab, single pads, and for each side
    of the body one rectangle from its outermost pads back to the body, legs and gaps included."""
    x0, x1, y0, y1 = body
    rects = [(x0, y0, x1, y1)]
    if tab:
        rects.append((x1, -tab[1], tab[0], tab[1]))
    sides = {}
    for p, b in zip(pads, boxes):
        poly = p.get("polygon")
        if poly:                                            # stepped tab pad: one rectangle per step
            xs = sorted({x for x, _ in poly})
            for a, c in zip(xs, xs[1:]):
                ys = [y for (xa, y), (xb, yb) in zip(poly, poly[1:] + poly[:1])
                      if y == yb and min(xa, xb) <= a and max(xa, xb) >= c]
                rects.append((a, min(ys), c, max(ys)))
            continue
        box = (b.cx - b.hx, b.cy - b.hy, b.cx + b.hx, b.cy + b.hy)
        rects.append(box)
        for side, out in (("l", box[0] < x0), ("r", box[2] > x1), ("t", box[1] < y0), ("b", box[3] > y1)):
            if out:
                sides.setdefault(side, []).append(box)
    for side, bs in sides.items():
        a, b, c, d = min(q[0] for q in bs), min(q[1] for q in bs), max(q[2] for q in bs), max(q[3] for q in bs)
        rects.append({"l": (a, b, max(c, x0), d), "r": (min(a, x1), b, c, d),
                      "t": (a, b, c, max(d, y0)), "b": (a, min(b, y1), c, d)}[side])
    return [tuple(round(v, 4) for v in r) for r in rects]


def union_outline(rects: list) -> list:
    """Corners of the union of rects, as one closed loop with the inside on the left (y up)."""
    xs, ys = sorted({v for r in rects for v in (r[0], r[2])}), sorted({v for r in rects for v in (r[1], r[3])})

    def full(i, j):
        if not (0 <= i < len(xs) - 1 and 0 <= j < len(ys) - 1):
            return False
        x, y = (xs[i] + xs[i + 1]) / 2, (ys[j] + ys[j + 1]) / 2
        return any(r[0] < x < r[2] and r[1] < y < r[3] for r in rects)

    step = {}
    for i in range(len(xs) - 1):
        for j in range(len(ys) - 1):
            if full(i, j):
                a, b, c, d = (xs[i], ys[j]), (xs[i + 1], ys[j]), (xs[i + 1], ys[j + 1]), (xs[i], ys[j + 1])
                for free, u, v in ((not full(i, j - 1), a, b), (not full(i + 1, j), b, c),
                                   (not full(i, j + 1), c, d), (not full(i - 1, j), d, a)):
                    if free:
                        assert u not in step, "courtyard outline touches itself"
                        step[u] = v
    start = min(step)
    loop, q = [start], step.pop(start)
    while q != start:
        loop.append(q)
        q = step.pop(q)
    assert not step, "courtyard is not one closed outline"
    n = len(loop)
    return [loop[k] for k in range(n)
            if not (loop[k - 1][0] == loop[k][0] == loop[(k + 1) % n][0]
                    or loop[k - 1][1] == loop[k][1] == loop[(k + 1) % n][1])]


def grown_outline(poly: list, m: float, r: float) -> list:
    """Outline m outside a right-angled polygon; outer corners have radius m, inner ones r."""
    n, big = len(poly), m + r
    d = [((poly[(i + 1) % n][0] - x) / math.dist(poly[i], poly[(i + 1) % n]),
          (poly[(i + 1) % n][1] - y) / math.dist(poly[i], poly[(i + 1) % n])) for i, (x, y) in enumerate(poly)]
    nor = [(uy, -ux) for ux, uy in d]                       # pointing out
    size = [math.dist(poly[i], poly[(i + 1) % n]) for i in range(n)]
    convex = [d[i - 1][0] * d[i][1] - d[i - 1][1] * d[i][0] > 0 for i in range(n)]

    # Grow by m + r first. Every inner corner then is a point: the fillet centre.
    centre = {}
    for i in range(n):
        if convex[i]:
            continue
        e, k = (i - 1) % n, i                               # edges before and after the corner
        x, y = poly[i]
        se, sk = size[e] < big, size[k] < big               # too short: the next corner's arc is there
        if se and sk:                                       # the arcs of both neighbours meet
            a, b = poly[e], poly[(i + 1) % n]
            w = math.dist(a, b)
            h = math.sqrt(big ** 2 - w ** 2 / 4)
            u = ((b[1] - a[1]) / w, -(b[0] - a[0]) / w)
            c = ((a[0] + b[0]) / 2 + h * u[0], (a[1] + b[1]) / 2 + h * u[1])
        elif se:                                            # arc round the start of e, line of k
            a = math.sqrt(big ** 2 - (big - size[e]) ** 2)
            c = (x + nor[k][0] * big + nor[e][0] * a, y + nor[k][1] * big + nor[e][1] * a)
        elif sk:
            a = math.sqrt(big ** 2 - (big - size[k]) ** 2)
            c = (x + nor[e][0] * big + nor[k][0] * a, y + nor[e][1] * big + nor[k][1] * a)
        else:
            c = (x + big * (nor[e][0] + nor[k][0]), y + big * (nor[e][1] + nor[k][1]))
        centre[i] = (c, se, sk)

    def toward(a, b, dist):
        s = dist / math.dist(a, b)
        return (a[0] + (b[0] - a[0]) * s, a[1] + (b[1] - a[1]) * s)

    segs = []
    for i in range(n):
        e, k = (i - 1) % n, i
        x, y = poly[i]
        if convex[i]:
            a = (x + m * nor[e][0], y + m * nor[e][1])
            b = (x + m * nor[k][0], y + m * nor[k][1])
            if e in centre and centre[e][2]:                # starts at the fillet of a short edge
                a = toward(poly[i], centre[e][0], m)
            nxt = (i + 1) % n
            if nxt in centre and centre[nxt][1]:
                b = toward(poly[i], centre[nxt][0], m)
            mid = ((a[0] + b[0]) / 2 - x, (a[1] + b[1]) / 2 - y)
            q = m / math.hypot(*mid)
            segs.append(("arc", a, (x + mid[0] * q, y + mid[1] * q), b))
        else:
            c, se, sk = centre[i]
            a = toward(c, poly[e], r) if se else (c[0] - r * nor[e][0], c[1] - r * nor[e][1])
            b = toward(c, poly[(i + 1) % n], r) if sk else (c[0] - r * nor[k][0], c[1] - r * nor[k][1])
            mid = ((a[0] + b[0]) / 2 - c[0], (a[1] + b[1]) / 2 - c[1])
            q = r / math.hypot(*mid)
            segs.append(("arc", a, (c[0] + mid[0] * q, c[1] + mid[1] * q), b))
    out = []
    for sg, nx in zip(segs, segs[1:] + segs[:1]):
        out.append(sg)
        if math.dist(sg[3], nx[1]) > 1e-6:
            out.append(("line", sg[3], nx[1]))
    return out


def pin1_triangle(tip: float, y: float, h: float) -> str:
    """Filled triangle of height h pointing right; the round outline rounds its corners."""
    r = 0.13 * h
    x1, x0, hy = tip - r, tip - 0.85 * h + r, h / 2 - r
    pts = " ".join(f"(xy {g.f(a)} {g.f(b)})" for a, b in ((x1, y), (x0, y - hy), (x0, y + hy)))
    return (f"\t(fp_poly (pts {pts})\n\t\t(stroke (width {g.f(2 * r)}) (type solid)) (fill solid) "
            f"(layer \"F.SilkS\") (uuid {g.q(g.uid())}))\n")


def footprint(key: str, pk: dict, model_dir: str) -> tuple[str, dict]:
    name = fp_name(key, {key: pk})
    g.uid_scope(name)
    (x0, x1, y0, y1), H, tab = body_of(key, pk)
    style = style_of(key, pk)
    pads = pk["pads"]
    boxes = [pad_box(p) for p in pads]
    grown = [b.grow(CLEAR + SW / 2) for b in boxes]

    def keep(pt):
        return min(b.sdf(pt) for b in grown)

    # silk: body outline (pushed out a little on no-lead / BGA parts), broken at the pads
    off = 0.0 if style == "gullwing" else SW / 2 + 0.05
    sb = g.RRect((x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2 + off, (y1 - y0) / 2 + off, 0)
    silk = g.draw(g.clip_path(sb.prims(), keep, min_len=0.1), "F.SilkS", SW)

    # fab: body with a chamfered pin-1 corner, tab outline beyond the body
    c = min(1.0, 0.25 * min(x1 - x0, y1 - y0))
    pts = [(x0 + c, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0 + c)]
    fab = "".join(g.line(*pts[i], *pts[(i + 1) % len(pts)], "F.Fab", g.FAB_W) for i in range(len(pts)))
    if tab:
        tx, ty = tab
        fab += (g.line(x1, -ty, tx, -ty, "F.Fab", g.FAB_W) + g.line(tx, -ty, tx, ty, "F.Fab", g.FAB_W)
                + g.line(tx, ty, x1, ty, "F.Fab", g.FAB_W))

    # courtyard: hugs the part; only the space between the legs is filled in
    m = g.CRT_MARGIN
    rects = occupied((x0, x1, y0, y1), tab, pads, boxes)
    crt = g.draw(grown_outline(union_outline(rects), m, CRT_FILLET), "F.CrtYd", g.CRT_W)
    cx0 = min(r[0] for r in rects) - m
    cy0, cy1 = min(r[1] for r in rects) - m, max(r[3] for r in rects) + m

    # pin 1: rounded triangle just outside the courtyard, pointing at the pad
    p1 = next(b for b, p in zip(boxes, pads) if p["num"] in ("1", "A1"))
    silk += pin1_triangle(cx0 - g.CRT_W, p1.cy, min(1.0, max(0.4, 0.15 * min(x1 - x0, y1 - y0))))

    padtxt = "".join(pad_text(p, pk) for p in pads)
    descr = (f"TI {pk['name']} ({pk['ti_designator']}), drawing {pk['drawing_layout']}, "
             f"TI example board layout{' of ' + pk['land_drawing'].split()[0] if 'land_drawing' in pk else ''}, {pk.get('mask_style', '').split(';')[0]}")
    md = model_dir.rstrip("/")
    fs = 0.5 if (x1 - x0) < 2 else 1.0
    text = (f"(footprint {g.q(name)}\n\t(version {g.FP_VERSION})\n\t(generator {g.q(g.GENERATOR)})\n"
            f"\t(generator_version \"1.0\")\n\t(layer \"F.Cu\")\n\t(descr {g.q(descr)})\n"
            f"\t(tags {g.q('TI ' + pk['ti_designator'] + ' ' + pk['name'])})\n\t(attr smd)\n"
            + g.fp_text("Reference", "REF**", cy0 - 0.8, "F.SilkS")
            + g.fp_text("Value", name, cy1 + 0.8, "F.Fab")
            + g.fp_text("user", "${REFERENCE}", 0, "F.Fab").replace("(size 0.8 0.8) (thickness 0.12)",
                                                                       f"(size {fs * 0.8:g} {fs * 0.8:g}) (thickness {fs * 0.12:g})")
            + fab + silk + crt + padtxt
            + f"\t(model {g.q(md + '/' + name + '.step')}\n"
              f"\t\t(offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))\n)\n")

    # lead positions for make_models.py; everything else is in data/outlines.toml
    spec = {"leads": [(p["x"], p["y"]) for p in pads
                      if p.get("pad_type", "smd") not in ("thermal", "stub")
                      and not (p.get("pad_type") == "tab" and key in BODY and BODY[key][5])]}
    return text, spec


# ------------------------------------------------------------------ main --
def main() -> None:
    ap = argparse.ArgumentParser(description="Generate the TI LDO libraries.")
    ap.add_argument("--out", type=Path, default=HERE, help="write symbols/ and footprints/ here instead")
    ap.add_argument("--3d-path", dest="model_root", default=MODEL_ROOT,
                    help="model folder written into the footprints")
    a = ap.parse_args()
    series, P, rows = load()
    mdir = f"{a.model_root.rstrip('/')}/{FPLIB}.3dshapes"

    # footprints for every package any active part uses
    used = sorted({r["package"] for r in rows})
    fpdir = a.out / "footprints" / f"{FPLIB}.pretty"
    fpdir.mkdir(parents=True, exist_ok=True)
    for old in fpdir.glob("*.kicad_mod"):
        old.unlink()
    specs = {}
    for key in used:
        text, spec = footprint(key, P[key], mdir)
        name = fp_name(key, P)
        (fpdir / f"{name}.kicad_mod").write_text(text)
        specs[name] = spec

    # symbols: base per (series, pinout, fixed/adj), derived per MPN
    bases, parts = {}, []
    rows.sort(key=lambda r: (r["series"], r["package"], is_adj(r), float(r["vout_V"]) if _is_num(r["vout_V"]) else 0, r["mpn"]))
    for r in rows:
        s = series[r["series"]]
        key = pinout_key(s, r)
        adj = is_adj(r)
        has_adjpin = any(p["name"] == "ADJ/GND" for p in s["pinout"][key]["pins"])
        base = f"U_LDO_{'NEG_' if s['vin_max'] < 0 else ''}{r['series']}_{key.split('_')[0]}" + (("_ADJ" if adj else "_FIXED") if has_adjpin or "_" in key else "")
        if base not in bases:
            padnums = {p["num"] for p in P[r["package"]]["pads"]}
            pins = pins_for(s, key, adj, padnums)
            bases[base] = base_symbol(base, pins)
            PINOUT_TXT[base] = " ".join(f"{p['num']}:{p['name']}" for p in sorted(
                pins, key=lambda p: (len(p["num"]), p["num"])))
        parts.append(part_symbol(r, s, base, P))
    mpns = [r["mpn"] for r in rows]
    if len(mpns) != len(set(mpns)):
        raise SystemExit("duplicate MPNs")
    (a.out / "symbols").mkdir(parents=True, exist_ok=True)
    (a.out / "symbols" / f"{LIB}.kicad_sym").write_text(
        f"(kicad_symbol_lib\n\t(version {g.SYM_VERSION})\n\t(generator {g.q(g.GENERATOR)})\n"
        f'\t(generator_version "1.0")\n' + "".join(bases.values()) + "".join(parts) + ")\n")
    gen = a.out / "data" / "generated"
    gen.mkdir(parents=True, exist_ok=True)
    (gen / "models.json").write_text(json.dumps(specs, indent=1))
    print(f"{len(rows)} LDOs in {len(series)} series, {len(bases)} base symbols, {len(used)} footprints")


if __name__ == "__main__":
    main()
