"""TI leaded IC packages shared by parts/reference/ti, parts/opamp/ti and parts/clock/ti: land patterns, 3D
outlines, and the library writers. The footprint and model geometry is that of parts/ldo/ti."""
from __future__ import annotations

import csv
import importlib.util
import tomllib
from pathlib import Path

from common import kicad as g

REPO = Path(__file__).resolve().parent.parent
LDO = REPO / "parts" / "ldo" / "ti"
G = 2.54

# Lands: TI "EXAMPLE BOARD LAYOUT". key: (name, designator, drawing, pins, pitch, column
# centre distance, pad length, pad width, body x, body y, height max)
LANDS = {
    "D8": ("SOIC-8", "D", "D0008A 4214825/C", 8, 1.27, 5.4, 1.55, 0.6, 3.9, 4.9, 1.75),
    "D14": ("SOIC-14", "D", "D0014A 4220718/A", 14, 1.27, 5.4, 1.55, 0.6, 3.9, 8.65, 1.75),
    "DBQ16": ("SSOP-16", "DBQ", "DBQ0016A 4214846/A", 16, 0.635, 5.4, 1.6, 0.41, 3.9, 4.9, 1.75),
    "DGK8": ("VSSOP-8", "DGK", "DGK0008A 4214862/A", 8, 0.65, 4.4, 1.4, 0.45, 3.0, 3.0, 1.1),
    "DGS10": ("VSSOP-10", "DGS", "DGS0010A 4221984/A", 10, 0.5, 4.4, 1.45, 0.3, 3.0, 3.0, 1.1),
    "PW8": ("TSSOP-8", "PW", "PW0008A 4221848/A", 8, 0.65, 5.8, 1.5, 0.45, 4.4, 3.0, 1.2),
    "PW14": ("TSSOP-14", "PW", "PW0014A 4220202/B", 14, 0.65, 5.8, 1.5, 0.45, 4.4, 5.0, 1.2),
    "PW16": ("TSSOP-16", "PW", "PW0016A 4220204/B", 16, 0.65, 5.8, 1.5, 0.45, 4.4, 5.0, 1.2),
    "DCK5": ("SC70-5", "DCK", "DCK0005A 4214834/G", 5, 0.65, 2.2, 0.95, 0.4, 1.25, 2.0, 1.1),
    "DCK6": ("SC70-6", "DCK", "DCK0006A 4214835/D", 6, 0.65, 2.2, 0.9, 0.4, 1.25, 2.0, 1.1),
    "DDF8": ("SOT-23-8", "DDF", "DDF0008A 4222047/E", 8, 0.65, 2.6, 1.05, 0.45, 1.6, 2.9, 1.1),
    "DBV6": ("SOT-23-6", "DBV", "DBV0006A 4214840/G", 6, 0.95, 2.6, 1.1, 0.6, 1.6, 2.9, 1.45),
}
# 3D outlines, from TI's PACKAGE OUTLINE drawings (middle of min/max).
# drawing: (z0, z1, lead tip half span, foot, lead thickness, lead width, lead_z, draft)
OUTLINES = {
    "D0008A": (0.18, 1.65, 3.0, 0.84, 0.19, 0.41, 0.70, 6),
    "D0014A": (0.18, 1.65, 3.0, 0.84, 0.19, 0.41, 0.70, 6),
    "DBQ0016A": (0.18, 1.65, 3.0, 0.65, 0.19, 0.25, 0.70, 6),
    "DGK0008A": (0.10, 1.00, 2.45, 0.55, 0.18, 0.31, 0.50, 10),
    "DGS0010A": (0.10, 1.00, 2.45, 0.55, 0.18, 0.22, 0.50, 10),
    "PW0008A": (0.10, 1.10, 3.2, 0.62, 0.20, 0.245, 0.55, 10),
    "PW0014A": (0.10, 1.10, 3.2, 0.62, 0.20, 0.235, 0.55, 10),
    "PW0016A": (0.10, 1.10, 3.2, 0.62, 0.20, 0.235, 0.55, 10),
    "DCK0005A": (0.05, 1.00, 1.05, 0.36, 0.15, 0.24, 0.45, 8),
    "DCK0006A": (0.05, 1.00, 1.05, 0.36, 0.15, 0.22, 0.45, 8),
    "DDF0008A": (0.05, 1.05, 1.4, 0.45, 0.14, 0.30, 0.50, 8),
    "DBV0006A": (0.075, 1.30, 1.4, 0.45, 0.15, 0.375, 0.80, 8),
}


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


ldo = _load(LDO / "generate.py", "ti_ldo_generate")


def package(key: str) -> dict:
    """A package in the form of parts/ldo/ti/data/packages.toml; DBV5 and DBZ3 come from there."""
    if key not in LANDS:
        return tomllib.loads((LDO / "data" / "packages.toml").read_text())["packages"][key]
    name, des, dwg, n, pitch, cc, length, width, bx, by, hmax = LANDS[key]
    # two columns: left top to bottom, then right bottom to top; 5-pin parts skip a middle pad
    rows = (n + 1) // 2
    ys = [round((i - (rows - 1) / 2) * pitch, 4) for i in range(rows)]
    right = list(reversed(ys))
    if n % 2:
        del right[rows // 2]
    xy = [(-cc / 2, y) for y in ys] + [(cc / 2, y) for y in right]
    return {"name": name, "ti_designator": des, "drawing_layout": dwg, "body_x": bx, "body_y": by,
            "height_max": hmax, "mask_style": "non-solder-mask-defined",
            "pads": [{"num": str(i), "x": x, "y": y, "w": length, "h": width} for i, (x, y) in enumerate(xy, 1)]}


def fp_name(key: str) -> str:
    return ldo.fp_name(key, {key: package(key)})


def read_parts(here: Path) -> list[dict]:
    with open(here / "data" / "parts.csv") as fh:
        return list(csv.DictReader(fh))


def footprints(here: Path, lib: str, keys: list, out: Path) -> dict:
    """Write one footprint per package; return the lead positions for the 3D models."""
    mdir = f"${{GIGALIB_DIR}}/{here.relative_to(REPO).as_posix()}/3dmodels/{lib}.3dshapes"
    fpdir = out / "footprints" / f"{lib}.pretty"
    fpdir.mkdir(parents=True, exist_ok=True)
    for old in fpdir.glob("*.kicad_mod"):
        old.unlink()
    specs = {}
    for key in keys:
        text, spec = ldo.footprint(key, package(key), mdir)
        (fpdir / f"{fp_name(key)}.kicad_mod").write_text(text)
        specs[fp_name(key)] = spec
    return specs


def models(here: Path, lib: str, force: bool) -> int:
    import json

    from common.step import write
    mm = _load(LDO / "make_models.py", "ti_ldo_models")
    lands = tomllib.loads((LDO / "data" / "outlines.toml").read_text())
    for dwg, (z0, z1, tip, foot, t, lw, lz, draft) in OUTLINES.items():
        key = next(k for k, v in LANDS.items() if v[2].split()[0] == dwg)
        bx, by = LANDS[key][8] / 2, LANDS[key][9] / 2
        lands[dwg] = {"body": [-bx, bx, -by, by], "z": [z0, z1], "span": [-tip, tip], "foot": foot,
                      "t": t, "lead_w": lw, "lead_z": lz, "draft": draft}
    n = 0
    for name, spec in json.loads((here / "data" / "generated" / "models.json").read_text()).items():
        dst = here / "3dmodels" / f"{lib}.3dshapes" / f"{name}.step"
        if force or not dst.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            write(mm.build(lands[name.split("_TI_")[1]], spec["leads"]), dst)
            n += 1
    return n


# --------------------------------------------------------------- symbols --
def poly(*pts, w: float = 0.254, fill: str = "background") -> str:
    xy = " ".join(f"(xy {g.f(x)} {g.f(y)})" for x, y in pts)
    return (f"\t\t\t(polyline (pts {xy})\n\t\t\t\t(stroke (width {g.f(w)}) (type default)) "
            f"(fill (type {fill})))\n")


def rect(x0: float, y0: float, x1: float, y1: float) -> str:
    return (f"\t\t\t(rectangle (start {g.f(x0)} {g.f(y0)}) (end {g.f(x1)} {g.f(y1)})\n"
            "\t\t\t\t(stroke (width 0.254) (type default)) (fill (type background)))\n")


def text(s: str, x: float, y: float) -> str:
    return f"\t\t\t(text {g.q(s)} (at {g.f(x)} {g.f(y)} 0)\n\t\t\t\t(effects (font (size 1.27 1.27))))\n"


def pin(num, name: str, typ: str, x: float, y: float, rot: int, length: float = G, hidden: bool = False) -> str:
    hide = " hide" if hidden or typ == "no_connect" else ""             # KLC S4.6; hidden: stacked
    return (f"\t\t\t(pin {typ} line (at {g.f(x)} {g.f(y)} {rot}) (length {g.f(length)}){hide}\n"
            f"\t\t\t\t(name {g.q(name)} (effects (font (size 1.27 1.27))))\n"
            f"\t\t\t\t(number {g.q(str(num))} (effects (font (size 1.27 1.27))))\n\t\t\t)\n")


def field(key: str, value: str, x: float, y: float) -> str:
    return (f"\t\t(property {g.q(key)} {g.q(value)}\n\t\t\t(at {g.f(x)} {g.f(y)} 0)\n"
            "\t\t\t(effects (font (size 1.27 1.27)) (justify left))\n\t\t)\n")


def base_symbol(name: str, units: list[str], at: tuple, desc: str, fp_filters: str) -> str:
    """units are the drawing and pins of unit 1, 2, ...; at is the Reference position."""
    g.uid_scope(name)
    out = [f"\t(symbol {g.q(name)}\n\t\t(pin_names (offset 0.508))\n\t\t(exclude_from_sim no) (in_bom yes) (on_board yes)\n",
           field("Reference", "U", at[0], at[1]), field("Value", name, at[0], at[1] - G),
           g.symbol_property("Footprint", "", 0, 0), g.symbol_property("Datasheet", "~", 0, 0),
           g.symbol_property("Description", desc, 0, 0), g.symbol_property("ki_fp_filters", fp_filters, 0, 0)]
    out += [f"\t\t(symbol {g.q(f'{name}_{u}_1')}\n{body}\t\t)\n" for u, body in enumerate(units, 1)]
    return "".join(out) + "\t)\n"


def part_symbol(mpn: str, base: str, at: tuple, lib: str, key: str, desc: str, spec: str,
                datasheet: str, keywords: str, fields: list) -> str:
    g.uid_scope(mpn)
    P = g.symbol_property
    return (f"\t(symbol {g.q(mpn)}\n\t\t(extends {g.q(base)})\n"
            + field("Reference", "U", at[0], at[1]) + field("Value", mpn, at[0], at[1] - G)
            + P("Footprint", f"{lib}:{fp_name(key)}", 0, 0) + P("Datasheet", datasheet, 0, 0)
            + P("Description", desc, 0, 0) + field("Spec", spec, at[0], at[1] - 2 * G)
            + "".join(P(k, v, 0, 0) for k, v in fields)
            + P("ki_keywords", keywords, 0, 0) + P("ki_fp_filters", f"{fp_name(key)}", 0, 0) + "\t)\n")


def write_library(out: Path, name: str, symbols: list[str], specs: dict, here: Path) -> None:
    import json
    (out / "symbols").mkdir(parents=True, exist_ok=True)
    (out / "symbols" / f"{name}.kicad_sym").write_text(
        f"(kicad_symbol_lib\n\t(version {g.SYM_VERSION})\n\t(generator {g.q(g.GENERATOR)})\n"
        '\t(generator_version "1.0")\n' + "".join(symbols) + ")\n")
    (out / "data" / "generated").mkdir(parents=True, exist_ok=True)
    (out / "data" / "generated" / "models.json").write_text(json.dumps(specs, indent=1))
