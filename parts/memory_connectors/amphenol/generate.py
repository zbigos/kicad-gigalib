#!/usr/bin/env python3
"""Generate the KiCad libraries for Amphenol compression-attached memory connectors.

Reads every data/*.toml (one connector family each) and writes symbols/, footprints/
and data/generated/models.json.

    python parts/memory_connectors/amphenol/generate.py
"""
from __future__ import annotations

import json
import math
import sys
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(REPO))
from common import kicad as g  # noqa: E402

SILK_W = 0.12
PIN = 2.54


def suffix(d: dict) -> str:
    return "_DRAFT" if d.get("draft") else ""


def lib_name(d: dict) -> str:
    return f"Amphenol_{d['name']}"


def variants(d: dict) -> list[dict]:
    """The four builds; those with a backplate once per board."""
    out = [{"key": "Bare", "conn": False, "board": None}, {"key": "Connector", "conn": True, "board": None}]
    for key, conn in (("Backplate", False), ("Connector_Backplate", True)):
        out += [{"key": f"{key}_PCB{g.num(b['thickness'], 1)}", "conn": conn, "board": b} for b in d["boards"]]
    return out


def fp_name(d: dict, var: dict) -> str:
    return f"{lib_name(d)}_{var['key']}{suffix(d)}"


def axis(n: int, pitch: float, gap: float) -> list[float]:
    """n positions around 0, with `gap` instead of `pitch` in the middle: between the two middle ones, or on both sides
    of the one at 0 if n is odd."""
    if n % 2:
        half = [gap + i * pitch for i in range(n // 2)]
        return [-v for v in reversed(half)] + [0.0] + half
    half = [gap / 2 + i * pitch for i in range(n // 2)]
    return [-v for v in reversed(half)] + half


def sites(d: dict) -> list[tuple[str, float, float]]:
    """(name, x, y) of every contact."""
    land = d["land"]
    xs = axis(land["columns"], land["pitch"][0], land["gap"][0])
    ys = axis(len(land["rows"]), land["pitch"][1], land["gap"][1])
    out = [(f"{r}{c}", x, y) for r, y in zip(land["rows"], ys) for c, x in enumerate(xs, 1)
           if f"{r}{c}" not in land.get("empty", [])]
    if len(out) != d["connector"]["positions"]:
        raise SystemExit(f"{d['name']}: {len(out)} contacts, expected {d['connector']['positions']}")
    return out


def rect(w: float, h: float) -> list:
    return [(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)]


def grown(pts: list, m: float) -> list:
    """Clockwise (y down) polygon with every side moved out by m."""
    out = []
    for (ax, ay), (bx, by), (cx, cy) in zip(pts[-1:] + pts[:-1], pts, pts[1:] + pts[:1]):
        l1, l2 = math.hypot(bx - ax, by - ay), math.hypot(cx - bx, cy - by)
        n1, n2 = ((by - ay) / l1, (ax - bx) / l1), ((cy - by) / l2, (bx - cx) / l2)
        k = m / (1 + n1[0] * n2[0] + n1[1] * n2[1])
        out.append((bx + k * (n1[0] + n2[0]), by + k * (n1[1] + n2[1])))
    return out


def loop(pts: list, layer: str, width: float) -> str:
    return "".join(g.line(*a, *b, layer, width) for a, b in zip(pts, pts[1:] + pts[:1]))


def model(d: dict, file: str, z: float) -> str:
    path = f"${{GIGALIB_DIR}}/{HERE.relative_to(REPO).as_posix()}/3dmodels/{lib_name(d)}.3dshapes/{file}{suffix(d)}.step"
    return (f"\t(model {g.q(path)}\n\t\t(offset (xyz 0 0 {g.f(z)})) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))\n")


def board_text(d: dict, b: dict) -> str:
    text = f"{b['plate']} backplate, {g.num(b['thickness'], 1)} mm board"
    if b.get("shim"):
        text += f", {g.num(b['shim'])} mm shim"
    longer = round(b["thickness"] + b.get("shim", 0) - d["backplate"]["made_for"][b["plate"]], 3)
    return text + (f", screws {g.num(longer)} mm longer" if longer else "")


def footprint(d: dict, var: dict) -> str:
    name = fp_name(d, var)
    g.uid_scope(name)
    con, land, b = d["connector"], d["land"], var["board"]
    body, over = rect(*con["body"]), d["module"]["outline"] if "module" in d else rect(*con["body"])
    top, bottom = min(y for _, y in over), max(y for _, y in over)
    what = [f"{con['mpn']} fitted" if var["conn"] else "no connector"] + ([board_text(d, b)] if b else [])
    warn = "DRAFT, pads and holes are placeholders. " if d.get("draft") else ""
    # nothing is soldered: the connector is clamped between board and module
    attr = "smd exclude_from_pos_files" + (" allow_soldermask_bridges" if land.get("open_mask") else "") + ("" if var["conn"] or b else " exclude_from_bom")
    out = (f"(footprint {g.q(name)}\n\t(version {g.FP_VERSION})\n\t(generator {g.q(g.GENERATOR)})\n"
           f'\t(layer "F.Cu")\n'
           f"\t(descr {g.q(f'{warn}{d['memory']} compression connector, {con['positions']} contacts, {d['standard']}, ' + '; '.join(what))})\n"
           f"\t(tags {g.q(f'{d['name']} CAMM LPDDR5 compression memory Amphenol')})\n"
           + g.fp_text("Reference", "REF**", top - 1.5, "F.SilkS")
           + g.fp_text("Value", name, bottom + (3.2 if d.get("draft") else 1.5), "F.Fab")
           + f"\t(attr {attr})\n")
    if d.get("draft"):
        out += (f'\t(fp_text user "DRAFT LAND - DO NOT FABRICATE" (at 0 {g.f(bottom + 1.5)} 0) (layer "F.SilkS") '
                f"(uuid {g.q(g.uid())})\n\t\t(effects (font (size 1 1) (thickness 0.15))))\n")
    pads = sites(d)
    out += (loop(body, "F.Fab", g.FAB_W) + loop(grown(body, 0.17), "F.SilkS", SILK_W)
            + g.pin1_triangle(body[0][0] - 0.4, pads[0][2], 0.8)
            + loop(grown(over, g.CRT_MARGIN), "F.CrtYd", g.CRT_W))
    if "module" in d:
        out += loop(over, "Dwgs.User", g.FAB_W)
    if b:
        plate = rect(*d["backplate"]["size"])
        out += loop(plate, "B.Fab", g.FAB_W) + loop(grown(plate, g.CRT_MARGIN), "B.CrtYd", g.CRT_W)
    pad = g.f(land["pad"])
    if land.get("open_mask"):
        w, h = land["open_mask"]
        out += (f"\t(fp_rect (start {g.f(-w / 2)} {g.f(-h / 2)}) (end {g.f(w / 2)} {g.f(h / 2)}) "
                f'(stroke (width 0) (type solid)) (fill solid) (layer "F.Mask") (uuid {g.q(g.uid())}))\n')
    long = land.get("long", {})
    for site, x, y in pads:
        if int(site[1:]) == long.get("column"):
            w, h = map(g.f, long["size"])
            out += (f"\t(pad {g.q(site)} smd oval (at {g.f(x)} {g.f(y)}) (size {w} {h}) "
                    f'(layers "F.Cu" "F.Mask") (uuid {g.q(g.uid())}))\n')
            continue
        out += (f"\t(pad {g.q(site)} smd circle (at {g.f(x)} {g.f(y)}) (size {pad} {pad}) "
                f'(layers "F.Cu" "F.Mask") (uuid {g.q(g.uid())}))\n')
    for x, y, dia in land["holes"]:
        dia = g.f(dia)
        out += (f'\t(pad "" np_thru_hole circle (at {g.f(x)} {g.f(y)}) (size {dia} {dia}) (drill {dia}) '
                f'(layers "*.Cu" "*.Mask") (uuid {g.q(g.uid())}))\n')
    if var["conn"]:
        out += model(d, con["mpn"], 0)
    if b:
        shim = b.get("shim", 0)
        if shim:
            out += model(d, f"Shim_{g.num(shim)}mm", -b["thickness"])
        out += model(d, b["plate"], -b["thickness"] - shim)
    return out + ")\n"


def symbols(d: dict) -> str:
    """The connector, one unit per contact row (unnamed pins: no pinout has been read), and the backplates."""
    P, con, name = g.symbol_property, d["connector"], f"J_{d['name']}"
    # parts whose base doesn't start with J_ stay out of the database library and the parts search
    base, plate_base = (("DRAFT_" if d.get("draft") else "") + n for n in (name, f"{name}_Backplate"))
    cols = d["land"]["columns"]
    half, top = -(-cols // 2), PIN * -(-cols // 4)
    keys = f"{d['name']} CAMM LPDDR5 compression memory connector Amphenol"

    def head(ref_y: float, value: str, fp: str, desc: str, flt: str) -> str:
        return (P("Reference", "J", 0, ref_y + PIN, hidden=False) + P("Value", value, 0, ref_y, hidden=False)
                + P("Footprint", fp, 0, 0) + P("Datasheet", con["datasheet"], 0, 0) + P("Description", desc, 0, 0)
                + P("ki_keywords", keys, 0, 0) + (P("ki_fp_filters", flt, 0, 0) if flt else ""))

    flt = f"{lib_name(d)}_*"
    out = (f"\t(symbol {g.q(base)}\n\t\t(pin_names (offset 1.016))\n"
           "\t\t(exclude_from_sim yes) (in_bom yes) (on_board yes)\n"
           + head(top + PIN, base, "", f"{d['memory']} compression connector, generic", flt))
    rows: dict[str, dict[int, str]] = {}
    for site, _, _ in sites(d):
        rows.setdefault(site[0], {})[int(site[1:])] = site
    for unit, (row, names) in enumerate(rows.items(), 1):
        out += (f"\t\t(symbol {g.q(f'{base}_{unit}_1')}\n\t\t\t(unit_name {g.q(f'Row {row}')})\n"
                f"\t\t\t(rectangle (start -7.62 {g.f(top)}) (end 7.62 {g.f(top - PIN * (half + 1))})\n"
                "\t\t\t\t(stroke (width 0.254) (type default)) (fill (type background)))\n")
        for col, site in names.items():
            left = col <= half
            y = top - PIN * (col if left else col - half)
            out += (f"\t\t\t(pin passive line (at {-12.7 if left else 12.7} {g.f(y)} {0 if left else 180}) (length 5.08)\n"
                    '\t\t\t\t(name "~" (effects (font (size 1.27 1.27))))\n'
                    f"\t\t\t\t(number {g.q(site)} (effects (font (size 1.27 1.27)))))\n")
        out += "\t\t)\n"
    out += "\t)\n"

    draft = "DRAFT: land, holes and pin numbers not from a drawing"
    fields = [("Manufacturer", "Amphenol"), ("MPN", con["mpn"]), ("Type", d["memory"]),
              ("Contacts", str(con["positions"])),
              ("Pitch", " x ".join(g.num(v, 2) for v in d["land"]["pitch"]) + " mm"),
              ("Height", f"{g.num(con['height'], 1)} mm"), ("Contact plating", con["plating"]),
              ("Status", draft if d.get("draft") else con["status"])]
    fitted = next(v for v in variants(d) if v["conn"] and not v["board"])
    value = con["mpn"] + suffix(d)
    out += (f"\t(symbol {g.q(value)}\n\t\t(extends {g.q(base)})\n"
            + head(top + PIN, value, f"{lib_name(d)}:{fp_name(d, fitted)}",
                   f"{d['memory']} compression connector, {con['positions']} contacts, {g.num(con['height'], 1)} mm high", flt)
            + "".join(P(k, v, 0, 0) for k, v in fields) + "\t)\n")

    out += (f"\t(symbol {g.q(plate_base)}\n\t\t(exclude_from_sim yes) (in_bom yes) (on_board no)\n"
            + head(3.81, plate_base, "", f"Backplate for {d['memory']} connectors, generic", "")
            + f"\t\t(symbol {g.q(plate_base + '_0_1')}\n\t\t\t(rectangle (start -7.62 1.27) (end 7.62 -1.27)\n"
            "\t\t\t\t(stroke (width 0.254) (type default)) (fill (type background)))\n\t\t)\n\t)\n")
    for mpn, pcb in d["backplate"]["made_for"].items():
        value = mpn + suffix(d)
        fields = [("Manufacturer", "Amphenol"), ("MPN", mpn), ("Type", f"{d['memory']} backplate"),
                  ("PCB thickness", f"{g.num(pcb, 1)} mm")] + ([("Status", draft)] if d.get("draft") else [])
        out += (f"\t(symbol {g.q(value)}\n\t\t(extends {g.q(plate_base)})\n"
                + head(3.81, value, "", f"Backplate for {con['mpn']}, made for {g.num(pcb, 1)} mm boards, BOM only", "")
                + "".join(P(k, v, 0, 0) for k, v in fields) + "\t)\n")
    return out


def models(d: dict) -> dict:
    con, bp = d["connector"], d["backplate"]
    where, out = f"{lib_name(d)}.3dshapes/", {}
    drawn = {} if "step" in con["model"] else {"holes": d["land"]["holes"]}
    out[f"{where}{con['mpn']}{suffix(d)}"] = {"kind": "connector", **con["model"], **drawn}
    if "contact" in con["model"]:                           # where the tips are, and the side they point to
        tip = {int(k): x for k, x in con["model"]["tip"].items()}
        at = [(tip.get(int(s[1:]), x), y) for s, x, y in sites(d)]
        out[f"{where}{con['mpn']}{suffix(d)}"]["contacts"] = [[x, y, 1 if x > 0 else -1] for x, y in at]
    for mpn, h in bp["nut_height"].items():
        out[f"{where}{mpn}{suffix(d)}"] = {"kind": "backplate", **bp["model"], "H": h, **drawn}
    for b in d["boards"]:
        if b.get("shim"):
            out[f"{where}Shim_{g.num(b['shim'])}mm{suffix(d)}"] = {
                "kind": "shim", "size": [*bp["size"], b["shim"]], "holes": d["land"]["holes"]}
    return out


def main() -> None:
    symdir, gen = HERE / "symbols", HERE / "data" / "generated"
    for p in (symdir, gen):
        p.mkdir(parents=True, exist_ok=True)
    for old in [*symdir.glob("*.kicad_sym"), *(HERE / "footprints").glob("*.pretty/*.kicad_mod")]:
        old.unlink()
    manifest = {}
    for src in sorted((HERE / "data").glob("*.toml")):
        d = tomllib.loads(src.read_text(encoding="utf-8"))
        fpdir = HERE / "footprints" / f"{lib_name(d)}.pretty"
        fpdir.mkdir(parents=True, exist_ok=True)
        for var in variants(d):
            (fpdir / f"{fp_name(d, var)}.kicad_mod").write_text(footprint(d, var), encoding="utf-8")
        (symdir / f"{lib_name(d)}.kicad_sym").write_text(
            f"(kicad_symbol_lib\n\t(version {g.SYM_VERSION})\n\t(generator {g.q(g.GENERATOR)})\n"
            f'\t(generator_version "1.0")\n{symbols(d)})\n', encoding="utf-8")
        manifest |= models(d)
        print(f"{d['name']}: {1 + len(d['backplate']['made_for'])} symbols, {len(variants(d))} footprints"
              + (" (DRAFT)" if d.get("draft") else ""))
    (gen / "models.json").write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
