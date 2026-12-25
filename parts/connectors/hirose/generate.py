#!/usr/bin/env python3
"""Generate the symbols and footprints of Hirose's BM28 and DF40C board-to-board connectors (standard library only).

    python parts/connectors/hirose/generate.py

Neither drawing numbers the contacts and the connectors have no polarity, so the numbering here is the library's own:
receptacle and plug are mirrored across the long axis, and pin n of one mates with pin n of the other.
"""
from __future__ import annotations

import csv
import json
import sys
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(REPO))
from common import kicad as g  # noqa: E402
from common.ic import write_library  # noqa: E402
from common.sfp import _pin, _rect  # noqa: E402

LIB, MAKER = "Hirose_B2B", "Hirose"
MODELS = f"${{GIGALIB_DIR}}/{HERE.relative_to(REPO).as_posix()}/3dmodels/{LIB}.3dshapes"
SW = 0.12
KINDS = {"DS": "Receptacle", "DP": "Plug"}


def footprint_name(series: str, kind: str, n: int) -> str:
    stem = f"BM28B0.6-{n}{kind}-2-0.35V" if series == "BM28" else f"DF40C-{n}{kind}-0.4V"
    return f"{series.replace('C', '') if series == 'BM28' else 'DF40C'}_Hirose_{stem}"


def mpn(series: str, kind: str, n: int, packing: str) -> str:
    if series == "BM28":
        return f"BM28B0.6-{n}{kind}/2-0.35V({packing})"
    return f"DF40C-{n}{kind}-0.4V({packing})"


def base_name(series: str, n: int) -> str:
    return f"J_Hirose_{series}_{n}" + ("_2P" if series == "BM28" else "")


def geometry(c: dict, series: str, kind: str, n: int, length: float) -> dict:
    """Everything the footprint and the 3D model need, in mm, y down. The receptacle has pin 1 bottom left."""
    span = (n // 2 - 1) * c["pitch"]
    outer, inner = c["pad_y"]
    y, pl = (outer + inner) / 4, (outer - inner) / 2
    side = 1 if kind == "DS" else -1                # which row has the odd numbers
    pads = [(str(2 * i + 1 + k), -span / 2 + i * c["pitch"], side * y * (1 - 2 * k), c["pad_w"], pl)
            for i in range(n // 2) for k in (0, 1)]
    out = {"series": series, "kind": kind, "n": n, "span": span, "pitch": c["pitch"], "body_w": c["body_w"],
           "height": c["height"], "pads": pads, "power": [], "corner": []}
    if series == "BM28":
        out["length"] = length
        outer, inner = c["power_y"]
        cx = (span + c["power_c"]) / 2
        out["power"] = [(name, sx * cx, sy * (outer + inner) / 4, c["power_w"], (outer - inner) / 2)
                        for name, sx in (("P1", -1), ("P2", 1)) for sy in (-1, 1)]
    else:
        out["length"] = round(span + c["body_l"], 3)
        if kind == "DP":
            x = span / 2 + c["corner_x"]
            out["corner"] = [("MP", sx * x, sy * y, c["corner_w"], pl) for sx in (-1, 1) for sy in (-1, 1)]
    return out


def mated_box(shapes: dict, series: str, n: int, lengths: dict) -> tuple[float, float]:
    """Half size of the receptacle's body, which hangs over the plug once mated."""
    c = shapes[series]["DS"]
    if series == "BM28":
        return lengths[(series, "DS", n)] / 2, c["body_w"] / 2
    return ((n // 2 - 1) * c["pitch"] + c["body_l"]) / 2, c["body_w"] / 2


def paste_pad(x: float, y: float, w: float, h: float) -> str:
    return (f'\t(pad "" smd rect (at {g.f(x)} {g.f(y)}) (size {g.f(w)} {g.f(h)}) '
            f'(layers "F.Paste") (uuid {g.q(g.uid())}))\n')


def keepout(x: float, y: float) -> str:
    pts = " ".join(f"(xy {g.f(a)} {g.f(b)})" for a, b in ((-x, -y), (x, -y), (x, y), (-x, y)))
    return (f'\t(zone (net 0) (net_name "") (layers "F.Cu") (uuid {g.q(g.uid())}) (name "no trace under connector") (hatch edge 0.2)\n'
            "\t\t(connect_pads (clearance 0)) (min_thickness 0.1) (filled_areas_thickness no)\n"
            "\t\t(keepout (tracks not_allowed) (vias not_allowed) (pads allowed) (copperpour not_allowed) (footprints allowed))\n"
            "\t\t(fill (thermal_gap 0.2) (thermal_bridge_width 0.2))\n"
            f"\t\t(polygon (pts {pts})))\n")


def footprint(name: str, p: dict, c: dict, mate: tuple[float, float]) -> str:
    g.uid_scope(name)
    series, kind = p["series"], p["kind"]
    hx, hy = p["length"] / 2, p["body_w"] / 2
    every = p["pads"] + p["power"] + p["corner"]
    keep = [g.RRect(x, y, w / 2, h / 2, 0.0) for _, x, y, w, h in every]
    grown = [k.grow(g.SILK_CLEAR + SW / 2 + 0.005) for k in keep]

    def field(pads):                                        # one rectangle round a set of pads
        return (-max(abs(x) + w / 2 for _, x, _, w, _ in pads), -max(abs(y) + h / 2 for _, _, y, _, h in pads),
                max(abs(x) + w / 2 for _, x, _, w, _ in pads), max(abs(y) + h / 2 for _, _, y, _, h in pads))

    rects = [(-hx, -hy, hx, hy), field(p["pads"])]
    if series == "BM28" and kind == "DS":
        rects = [(-hx, -hy, hx, hy), field(p["pads"] + p["power"])]
    elif p["power"] or p["corner"]:
        rects.append(field(p["power"] + p["corner"]))
    if kind == "DP":
        rects.append((-mate[0], -mate[1], mate[0], mate[1]))
    rects = [tuple(round(v, 4) for v in r) for r in rects]
    top = max(r[3] for r in rects) + g.CRT_MARGIN
    what = f"Hirose {series} {KINDS[kind].lower()}, {p['n']} contacts" + (" + 2 power" if series == "BM28" else "")
    descr = f"{what}, {p['pitch']} mm pitch, " + ("0.6 mm mated height" if series == "BM28" else
                                                  "1.5 mm mated height" if kind == "DS" else "1.5 to 4.0 mm mated height")
    out = (f"(footprint {g.q(name)}\n\t(version {g.FP_VERSION})\n\t(generator {g.q(g.GENERATOR)})\n"
           f'\t(layer "F.Cu")\n\t(descr {g.q(descr)})\n\t(tags "Hirose {series} board to board FPC connector")\n'
           + g.fp_text("Reference", "REF**", -top - 0.8, "F.SilkS") + g.fp_text("Value", name, top + 0.8, "F.Fab")
           + "\t(attr smd)\n")
    outline = [(-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy)]
    out += g.draw(g.chain(*outline), "F.Fab", g.FAB_W)
    out += g.fp_text("user", "${REFERENCE}", 0, "F.Fab")
    lines = [("L", a, b) for a, b in zip(outline, outline[1:] + outline[:1])]
    out += g.draw(g.clip_path(lines, lambda q: min(k.sdf(q) for k in grown), 0.2), "F.SilkS", SW)
    pin1 = next(pad for pad in p["pads"] if pad[0] == "1")
    left = max(hx, mate[0] if kind == "DP" else 0.0)
    out += g.pin1_triangle(round(-left - 0.2, 4), round(pin1[2], 4), 0.5)
    out += g.draw(g.grown_outline(g.union_outline(rects), g.CRT_MARGIN, g.CRT_FILLET), "F.CrtYd", g.CRT_W)
    if series == "BM28" and kind == "DS":
        w, inner = c["no_trace"]
        out += keepout(round((p["span"] + w - 1.4) / 2, 4), inner / 2)
    for num, x, y, w, h in every:
        ph = h
        if "paste" in c:
            ph = round(h * c["paste"], 4)
        elif num.startswith("P") and "power_paste_y" in c:
            outer, inner = c["power_paste_y"]
            ph = round((outer - inner) / 2, 4)
        own = ph != h
        layers = '"F.Cu" "F.Mask"' if own else '"F.Cu" "F.Paste" "F.Mask"'
        out += (f'\t(pad "{num}" smd rect (at {g.f(x)} {g.f(y)}) (size {g.f(w)} {g.f(h)}) (layers {layers}) '
                f'(uuid {g.q(g.uid())}))\n')
        if own:
            out += paste_pad(x, y, w, ph)
    return out + (f"\t(model {g.q(f'{MODELS}/{name}.step')}\n"
                  "\t\t(offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))\n)\n")


def base_symbol(series: str, n: int) -> str:
    name, P = base_name(series, n), g.symbol_property
    g.uid_scope(name)
    rows = n // 2
    top = (rows - 1) // 2 * 2.54
    bottom = top - (rows - 1) * 2.54
    low = bottom - (5.08 if series == "BM28" else 2.54)
    pins = "".join(_pin("passive", -7.62 if k == 0 else 7.62, top - 2.54 * i, 0 if k == 0 else 180,
                        f"Pin_{2 * i + 1 + k}", str(2 * i + 1 + k)) for i in range(rows) for k in (0, 1))
    if series == "BM28":
        pins += _pin("passive", -7.62, bottom - 2.54, 0, "PWR1", "P1") + _pin("passive", 7.62, bottom - 2.54, 180, "PWR2", "P2")
    extra = " and 2 power contacts" if series == "BM28" else ""
    return (f"\t(symbol {g.q(name)}\n\t\t(pin_names (offset 1.016) hide)\n"
            "\t\t(exclude_from_sim no) (in_bom yes) (on_board yes)\n"
            + P("Reference", "J", 0, top + 7.62, hidden=False) + P("Value", name, 0, top + 5.08, hidden=False)
            + P("Footprint", "", 0, 0) + P("Datasheet", "~", 0, 0)
            + P("Description", f"Hirose {series} board-to-board connector, {n} signal contacts{extra}, generic", 0, 0)
            + P("Spec", "", 0, low - 2.54, hidden=False) + P("ki_keywords", "Hirose board to board FPC connector", 0, 0)
            + P("ki_fp_filters", f"{series}*_Hirose_*-{n}D*", 0, 0)
            + f"\t\t(symbol {g.q(name + '_0_1')}\n{_rect(5.08, top + 2.54, low)}\t\t)\n"
            + f"\t\t(symbol {g.q(name + '_1_1')}\n{pins}\t\t)\n\t)\n")


def part_symbol(series: str, kind: str, n: int, packing: str, code: str) -> str:
    P = g.symbol_property
    name, part = base_name(series, n), mpn(series, kind, n, packing)
    rows = n // 2
    top = (rows - 1) // 2 * 2.54
    low = top - (rows - 1) * 2.54 - (5.08 if series == "BM28" else 2.54)
    bm = series == "BM28"
    reel = {("BM28", "51"): "20000", ("BM28", "53"): "1000", ("DF40C", "51"): "5000", ("DF40C", "58"): "1000"}[(series, packing)]
    height = "0.6 mm" if bm else "1.5 mm" if kind == "DS" else "1.5 to 4.0 mm, set by the receptacle"
    other = mpn(series, "DP" if kind == "DS" else "DS", n, packing)
    if not bm and kind == "DP":
        other = f"DF40C-{n}DS (1.5 mm) and the taller DF40 receptacles"
    spec = f"{KINDS[kind]} {n}{'+2' if bm else ''}p {0.35 if bm else 0.4}mm" + ("" if not bm and kind == "DP" else f" H{height.split()[0]}")
    fields = [("Manufacturer", MAKER), ("MPN", part), ("Series", series), ("Type", KINDS[kind]),
              ("Contacts", f"{n} + 2 power" if bm else str(n)), ("Pitch", "0.35 mm" if bm else "0.4 mm"),
              ("Mated height", height), ("Contact current", "0.3 A" if bm or n < 120 else "0.25 A"),
              ("Voltage", "50 V"), ("Mating cycles", "10" if bm else "30"), ("Operating temperature", "-55 to +85 °C"),
              ("Mates with", other), ("Packing", f"tape and reel, {reel}"), ("HRS No.", f"{code}-{packing}")]
    if bm:
        fields.insert(8, ("Power current", "5 A"))
    return (f"\t(symbol {g.q(part)}\n\t\t(extends {g.q(name)})\n"
            + P("Reference", "J", 0, top + 7.62, hidden=False) + P("Value", part, 0, top + 5.08, hidden=False)
            + P("Footprint", f"{LIB}:{footprint_name(series, kind, n)}", 0, 0)
            + P("Datasheet", f"https://www.hirose.com/en/product/p/{code}-{packing}", 0, 0)
            + P("Description", f"Hirose {series} {KINDS[kind].lower()}, {n} signal contacts" + (" + 2 power" if bm else ""), 0, 0)
            + P("Spec", spec, 0, low - 2.54, hidden=False) + "".join(P(k, v, 0, 0) for k, v in fields)
            + P("ki_keywords", f"{MAKER} board to board FPC {part.replace('-', '')}", 0, 0) + "\t)\n")


def main() -> None:
    shapes = tomllib.loads((HERE / "data" / "series.toml").read_text(encoding="utf-8"))
    rows = list(csv.DictReader((HERE / "data" / "parts.csv").open(encoding="utf-8")))
    lengths = {(r["series"], r["type"], int(r["contacts"])): float(r["length"]) for r in rows}
    fpdir, gen = HERE / "footprints" / f"{LIB}.pretty", HERE / "data" / "generated"
    for d in (fpdir, gen):
        d.mkdir(parents=True, exist_ok=True)
    record, symbols, bases = {}, [], {}
    for r in rows:
        series, kind, n = r["series"], r["type"], int(r["contacts"])
        c = shapes[series][kind]
        name = footprint_name(series, kind, n)
        p = geometry(c, series, kind, n, lengths[(series, kind, n)])
        (fpdir / f"{name}.kicad_mod").write_text(footprint(name, p, c, mated_box(shapes, series, n, lengths)), encoding="utf-8")
        record[name] = p
        bases.setdefault((series, n), base_symbol(series, n))
        symbols += [part_symbol(series, kind, n, packing, r["hrs_no"]) for packing in r["packing"].split()]
    write_library(HERE / "symbols" / f"{LIB}.kicad_sym", "".join(bases.values()) + "".join(symbols))
    (gen / "models.json").write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8")
    print(f"{len(symbols)} parts, {len(record)} footprints, {len(bases)} base symbols")


if __name__ == "__main__":
    main()
