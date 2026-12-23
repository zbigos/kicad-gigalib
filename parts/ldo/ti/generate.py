#!/usr/bin/env python3
"""Generate the KiCad libraries for TI linear regulators (LDOs).

Reads data/series.toml, data/packages.toml and data/parts/*.csv and writes,
next to this file:

    symbols/TI_LDO.kicad_sym           a base symbol per series and pinout, a
                                       derived one per orderable part number
    footprints/TI_Packages.pretty/     from TI's own "EXAMPLE BOARD LAYOUT"
    data/generated/models.json         input for make_models.py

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
MASK_OVER = 0.05     # copper under the solder mask on mask-defined pads (TI: 0.05 min)

# Package body in footprint coordinates where TI's body_x/body_y don't map
# straight onto the footprint (leads along y, or a tab that offsets the body).
# (x0, x1, y0, y1, height, tab plate (x0, x1, half width) or None)
BODY = {
    "DCY4": (-1.75, 1.75, -3.25, 3.25, 1.6, None),                  # SOT-223: tab is a wide lead
    "NDP3": (-2.3, 3.8, -3.29, 3.29, 2.3, (-0.5, 4.8, 2.6)),        # DPAK
    "KVU3": (-2.4, 3.7, -3.3, 3.3, 2.3, (-0.5, 4.75, 2.6)),         # DPAK (KVU)
    "KTT3": (-2.9, 5.74, -5.08, 5.08, 4.4, (0.6, 7.17, 4.0)),       # D2PAK
}
BODY["KTT3A"] = BODY["KTT3"]
LEAD_W = {"DCY4": {"4": 3.0}}                                       # lead width overrides by pad
STUBS = {"NDP3": [(0.0, 0.76)], "KVU3": [(0.0, 0.76)]}             # pin 2 cut off, no pad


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


def side(name: str, typ: str) -> str:
    n = name.upper()
    if n.startswith("IN") or n.startswith("EN"):
        return "L"
    if n.startswith("OUT") or n in ("FB", "SNS", "SENSE/FB", "NR", "ADJ"):
        return "R" if n != "ADJ" else "B"
    if n in ("GND", "EP"):
        return "B"
    if typ == "no_connect" or n == "NC":
        return "NC"
    return "R"                                    # ANY-OUT bit pins etc.


def base_symbol(name: str, pins: list[dict]) -> str:
    G = 2.54
    groups = {"L": [], "R": [], "B": [], "NC": []}
    for p in pins:
        groups[side(p["name"], p["type"])].append(p)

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
    nc = groups["NC"]
    rows = max(len(L) + (len(nc) and len(nc) + 1), len(R), 2)
    lw = max([len(x[0]["name"]) for x in L] + [0])
    rw = max([len(x[0]["name"]) for x in R] + [0])
    half_w = max(math.ceil(((lw + rw) * 0.7 + 2.5) / 2 / G) * G, math.ceil(len(B) * G / 2 / G + 0.5) * G, 2 * G)
    top = math.ceil(rows / 2) * G
    bot = top - (rows + 1) * G
    POS[name] = (top + 1.27 + G * 0.5, bot - 2 * G)
    out = [f"\t(symbol {g.q(name)}\n\t\t(exclude_from_sim no) (in_bom yes) (on_board yes)\n",
           g.symbol_property("Reference", "U", 0, top + 1.27 + G * 0.5, hidden=False),
           g.symbol_property("Value", name, 0, bot - 2 * G, hidden=False),
           g.symbol_property("Footprint", "", 0, 0),
           g.symbol_property("Datasheet", "~", 0, 0),
           g.symbol_property("Description", "Linear regulator (LDO)", 0, 0),
           g.symbol_property("ki_keywords", "LDO regulator linear", 0, 0),
           f"\t\t(symbol {g.q(name + '_0_1')}\n"
           f"\t\t\t(rectangle (start {g.f(-half_w)} {g.f(top)}) (end {g.f(half_w)} {g.f(bot)})\n"
           f"\t\t\t\t(stroke (width 0.254) (type default)) (fill (type background)))\n\t\t)\n",
           f"\t\t(symbol {g.q(name + '_1_1')}\n"]

    def pin(p, x, y, rot, hide=False):
        typ = "passive" if hide else p["type"]          # KLC: stacked extras passive, invisible
        return (f"\t\t\t(pin {typ} line (at {g.f(x)} {g.f(y)} {rot}) (length 2.54){' hide' if hide else ''}\n"
                f"\t\t\t\t(name {g.q(p['name'])} (effects (font (size 1.27 1.27))))\n"
                f"\t\t\t\t(number {g.q(p['num'])} (effects (font (size 1.27 1.27))))\n\t\t\t)\n")

    y = top - G
    for grp in L:
        for i, p in enumerate(grp):
            out.append(pin(p, -half_w - G, y, 0, hide=i > 0))
        y -= G
    if nc:
        y -= G
        for p in nc:
            out.append(pin(p, -half_w - G, y, 0))
            y -= G
    y = top - G
    for grp in R:
        for i, p in enumerate(grp):
            out.append(pin(p, half_w + G, y, 180, hide=i > 0))
        y -= G
    xs = [(k - (len(B) - 1) / 2) * 2 * G for k in range(len(B))]
    if len(B) == 1:
        xs = [0.0]
    for x, grp in zip(xs, B):
        for i, p in enumerate(grp):
            out.append(pin(p, x, bot - G, 90, hide=i > 0))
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
    vmin = s.get("vin_min_fixed", {}).get(r["vout_V"], s.get("vin_min"))
    pk = P[r["package"]]
    spec = f"{('ANY-OUT' if r['vout_V'].upper() == 'ANY-OUT' else 'ADJ') if adj else g.num(float(r['vout_V'])) + 'V'} {g.num(iout * 1000) + 'mA' if iout < 1 else g.num(iout) + 'A'} LDO"
    desc = ", ".join(x for x in (
        f"{s['description']}", f"Vout {vout}", f"Vin {g.num(vmin) + '-' if vmin else 'up to '}{g.num(s['vin_max'])} V",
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
        + Pp("ki_keywords", f"LDO regulator linear TI {r['series']} {pk['name']}", 0, 0)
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
    if pk["name"].split("-")[0] in ("X2SON", "WSON", "VQFN"):
        return "nolead"
    return "gullwing"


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

    # pin-1 dot, clear of copper and silk
    p1 = next(b for b, p in zip(boxes, pads) if p["num"] in ("1", "A1"))
    if style == "bga":
        dot = (sb.cx - sb.hx - 0.2, sb.cy - sb.hy - 0.2)
    else:
        dx = min(p1.cx - p1.hx, sb.cx - sb.hx) - CLEAR - SW * 1.5
        dot = (dx, p1.cy)
    dr = SW * 0.8
    silk += (f"\t(fp_circle (center {g.f(dot[0])} {g.f(dot[1])}) (end {g.f(dot[0] + dr)} {g.f(dot[1])})\n"
             f"\t\t(stroke (width {g.f(SW)}) (type solid)) (fill yes) (layer \"F.SilkS\") (uuid {g.q(g.uid())}))\n")

    # fab: body with a chamfered pin-1 corner, tab outline beyond the body
    c = min(1.0, 0.25 * min(x1 - x0, y1 - y0))
    pts = [(x0 + c, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0 + c)]
    fab = "".join(g.line(*pts[i], *pts[(i + 1) % len(pts)], "F.Fab", g.FAB_W) for i in range(len(pts)))
    if tab and tab[1] > x1:
        fab += (g.line(x1, -tab[2], tab[1], -tab[2], "F.Fab", g.FAB_W) + g.line(tab[1], -tab[2], tab[1], tab[2], "F.Fab", g.FAB_W)
                + g.line(tab[1], tab[2], x1, tab[2], "F.Fab", g.FAB_W))

    # courtyard
    m = g.CRT_MARGIN
    xs = [x0, x1] + [b.cx - b.hx for b in boxes] + [b.cx + b.hx for b in boxes]
    ys = [y0, y1] + [b.cy - b.hy for b in boxes] + [b.cy + b.hy for b in boxes]
    if tab:
        xs.append(tab[1])
    cx0, cx1 = math.floor((min(xs) - m) * 100) / 100, math.ceil((max(xs) + m) * 100) / 100
    cy0, cy1 = math.floor((min(ys) - m) * 100) / 100, math.ceil((max(ys) + m) * 100) / 100
    crt = "".join(g.line(*a, *b, "F.CrtYd", g.CRT_W) for a, b in (
        ((cx0, cy0), (cx1, cy0)), ((cx1, cy0), (cx1, cy1)), ((cx1, cy1), (cx0, cy1)), ((cx0, cy1), (cx0, cy0))))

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

    # model spec
    leads, plates = [], []
    lwmax = pk.get("lead_width_max")
    for p, b in zip(pads, boxes):
        kind = p.get("pad_type", "smd")
        if (kind == "thermal") or (kind == "tab" and key in BODY and BODY[key][5]):
            if style == "nolead" or style == "gullwing" and kind == "thermal":
                hx = min(b.hx, (x1 - x0) / 2 - 0.15) * 0.9
                hy = min(b.hy, (y1 - y0) / 2 - 0.15) * 0.9
                if p.get("shape", "").startswith("diamond"):
                    hx = hy = p["w"] / 2 * 0.9
                plates.append((b.cx - hx, b.cx + hx, b.cy - hy, b.cy + hy, 0.04 if style == "nolead" else 0.08))
            continue
        lw = LEAD_W.get(key, {}).get(p["num"])
        if lw is None:
            along = p["h"] if abs(p["x"]) > abs(p["y"]) or style == "bga" else p["w"]
            lw = min(0.85 * along, (lwmax or along) * 0.92) if style != "bga" else p["w"] * 1.1
        leads.append((p["x"], p["y"], p["w"], p["h"], lw))
    if tab:
        plates.append((tab[0], tab[1], -tab[2], tab[2], 0.5 if H > 3 else 0.5))
    body = (x0, x1, y0, y1)
    rp = max(0.06, min(0.5, 0.08 * min(x1 - x0, y1 - y0)))
    pin1 = (x0 + 2.2 * rp + 0.05, (p1.cy if style != "bga" else y0 + 2.2 * rp + 0.05)) if style != "bga" else (x0 + 0.12, y0 + 0.12)
    if style == "gullwing" and abs(p1.cy) < (y1 - y0) / 2 - 2.2 * rp - 0.05:
        pin1 = (x0 + 2.2 * rp + 0.1, max(y0 + 2.2 * rp + 0.05, p1.cy))
    else:
        pin1 = (x0 + 2.2 * rp + 0.05, y0 + 2.2 * rp + 0.05) if style != "bga" else (x0 + 0.12, y0 + 0.12)
    so = {"bga": pk.get("ball_height_max", 0.13) * 0.8}.get(style, 0.1 if style == "gullwing" else 0.0)
    spec = {"style": style, "body": body, "H": H if style != "bga" else pk["height_max"] * 0.95,
            "standoff": so, "leads": leads, "plates": plates, "stubs": STUBS.get(key, []), "pin1": pin1}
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
        base = f"U_LDO_{r['series']}_{key.split('_')[0]}" + (("_ADJ" if adj else "_FIXED") if has_adjpin or "_" in key else "")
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
