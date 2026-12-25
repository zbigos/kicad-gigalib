"""Symbols, footprints and 3D models of ICs in standard packages, used by parts/usb/*, parts/eeprom/* and parts/buck/*.

A package is a table of data/*.toml: name, drawing, land (where its land pattern is from), body [x, y], pins, pitch, style
("gullwing", "nolead" or "dip"), pad [length, width], row [x, y] (pad centres of the left/right and the top/bottom row, from the
middle), pad1 the length of pin 1's pad if it differs,
sides [n, m] the pins on the left/right and on the top/bottom if they differ, top_first how many pins on top are
numbered before the left row, and for the model z, foot, lead_w and span, t, lead_z or side. ep [w, h] is the thermal pad, with vias and paste.
tabs = [[x, y, w, h]] is copper of the thermal pad that sticks out of it, tab_paste its stencil openings.
A symbol is a list of pins: [numbers, name, type, side "L" "R" "T" "B", place]. The first number is shown, the others are stacked
behind it. The place is a row on the left and right, and a distance from the middle in 2.54 mm on top and at the bottom.
The writers need the standard library only, build_model needs cadquery-ocp.
"""
from __future__ import annotations

from pathlib import Path

from common import kicad as g
from common.flash import ti                         # pads, courtyard and pin-1 mark of the TI generator
from common.sfp import _pin

GRID = 2.54


# ------------------------------------------------------------------ symbols --
def text(s: str, x: float, row: float, size: float = 1.1, turn: int = 0) -> str:
    """Text inside a symbol: x in mm, y in pin rows from the top, turn in degrees."""
    return (f"\t\t\t(text {g.q(s)} (at {g.f(x)} {g.f(-2.54 * row)} {10 * turn})\n"
            f"\t\t\t\t(effects (font (size {size} {size}))))\n")


def base_symbol(name: str, pins: list, half: float, keywords: str, filters: str = "", text_x: float | None = None,
                art: str = "", hide_nc: bool = False) -> tuple[str, tuple]:
    """The symbol and the places of its reference, value and spec. text_x: where they start, if pins on top are in the way.
    art: graphics inside the body. hide_nc: don't show the no-connect pins."""
    P = g.symbol_property
    rows = max(at for *_, side, at in pins if side in "LR")
    top, bottom = GRID, -GRID * (rows + (3 if any(p[3] == "B" for p in pins) else 1))
    x, texts = text_x or 0, (top + 6.35, top + 3.81, top + 1.27)
    g.uid_scope(name)
    out = ""
    for numbers, pin, kind, side, at in pins:
        px, py, angle = {"L": (-half - GRID, -GRID * at, 0), "R": (half + GRID, -GRID * at, 180),
                         "T": (GRID * at, top + GRID, 270), "B": (GRID * at, bottom - GRID, 90)}[side]
        out += "".join(_pin("passive" if i and kind != "no_connect" else kind, px, py, angle, pin, n, i > 0 or (hide_nc and kind == "no_connect"))
                       for i, n in enumerate(numbers))
    return (f"\t(symbol {g.q(name)}\n\t\t(pin_names (offset 1.016))\n\t\t(exclude_from_sim no) (in_bom yes) (on_board yes)\n"
            + P("Reference", "U", x, texts[0], hidden=False) + P("Value", name, x, texts[1], hidden=False)
            + P("Footprint", "", 0, 0) + P("Datasheet", "~", 0, 0) + P("Description", "", 0, 0)
            + P("Spec", "", x, texts[2], hidden=False) + P("ki_keywords", keywords, 0, 0) + P("ki_fp_filters", filters, 0, 0)
            + f"\t\t(symbol {g.q(name + '_0_1')}\n\t\t\t(rectangle (start {g.f(-half)} {g.f(top)}) (end {g.f(half)} {g.f(bottom)})\n"
            f"\t\t\t\t(stroke (width 0.254) (type default)) (fill (type background)))\n{art}\t\t)\n"
            f"\t\t(symbol {g.q(name + '_1_1')}\n{out}\t\t)\n\t)\n"), (x, *texts)


def part_symbol(base: str, places: tuple, mpn: str, footprint: str, datasheet: str, description: str, spec: str,
                fields: list, keywords: str) -> str:
    P = g.symbol_property
    x, ref, value, line = places
    return (f"\t(symbol {g.q(mpn)}\n\t\t(extends {g.q(base)})\n"
            + P("Reference", "U", x, ref, hidden=False) + P("Value", mpn, x, value, hidden=False)
            + P("Footprint", footprint, 0, 0) + P("Datasheet", datasheet, 0, 0) + P("Description", description, 0, 0)
            + P("Spec", spec, x, line, hidden=False) + "".join(P(k, v, 0, 0) for k, v in fields if v)
            + P("ki_keywords", keywords, 0, 0) + "\t)\n")


def pinout(pins: list) -> str:
    return " ".join(f"{n}:{name.strip('~{}')}" for n, name in sorted(((n, p[1]) for p in pins for n in p[0]), key=lambda p: int(p[0])))


def write_library(path: Path, symbols: str) -> None:
    path.parent.mkdir(exist_ok=True)
    path.write_text(f"(kicad_symbol_lib\n\t(version {g.SYM_VERSION})\n\t(generator {g.q(g.GENERATOR)})\n\t(generator_version \"1.0\")\n"
                    + symbols + ")\n", encoding="utf-8")


# --------------------------------------------------------------- footprints --
def pads_of(p: dict) -> list[dict]:
    """Pins counter-clockwise from the top left. Packages with two rows have them on the left and right.
    Irregular packages list their pads instead: land = [[number, x, y, w, h], ...], pin 1 first."""
    if "lands" in p:
        return [{"num": str(n), "x": x, "y": y, "w": w, "h": h} for n, x, y, w, h in p["lands"]]
    n, e, (length, width) = p["pins"], p["pitch"], p["pad"]
    x, y = p["row"] if len(p["row"]) > 1 else (p["row"][0], None)
    side, end = p.get("sides", (n // (2 if y is None else 4),) * 2)
    at, across = ([round((i - (k - 1) / 2) * e, 4) for i in range(k)] for k in (side, end))
    rows = [(-x, a, length, width) for a in at]
    if y is not None:
        rows += [(a, y, width, length) for a in across]
    rows += [(x, -a, length, width) for a in at]
    if y is not None:
        rows += [(-a, -y, width, length) for a in across]
    shift = p.get("top_first", 0)                   # so many pins of the top row come before the left one
    rows = rows[n - shift:] + rows[:n - shift]
    pads = [{"num": str(i), "x": a, "y": b, "w": w, "h": h} for i, (a, b, w, h) in enumerate(rows, 1)]
    if "pad1" in p:                                 # same outer end, so it only grows towards the middle
        pads[0] |= {"x": round(pads[0]["x"] + (p["pad1"] - length) / 2, 4), "w": p["pad1"]}
    return pads


def thermal_text(p: dict, num: str) -> str:
    """Thermal pad in the middle with its vias. Paste as the vendor gives it, or a 2 x 2 grid over 64 %."""
    w, h = p["ep"]
    out = (f"\t(pad {g.q(num)} smd roundrect (at 0 0) (size {g.f(w)} {g.f(h)})\n"
           f"\t\t(layers \"F.Cu\" \"F.Mask\") (roundrect_rratio 0.02) (uuid {g.q(g.uid())}))\n")
    out += ti.via_text(g.q(num), {"thermal_vias": [{"x": x, "y": y, "drill": p.get("via", 0.2)} for x, y in p.get("vias", [])]})
    if "paste" not in p:
        return out + ti.paste_grid(0, 0, w, h, 3 if w > 4 else 2, 0.8)
    return out + "".join(f"\t(pad \"\" smd roundrect (at {g.f(x)} {g.f(y)}) (size {g.f(a)} {g.f(b)})\n"
                         f"\t\t(layers \"F.Paste\") (roundrect_rratio 0.04) (uuid {g.q(g.uid())}))\n" for x, y, a, b in p["paste"])


def footprint(p: dict, vendor: str, models: str) -> str:
    name, dip = p["name"], p["style"] == "dip"
    g.uid_scope(name)
    bx, by = p["body"]
    x0, x1, y0, y1 = -bx / 2, bx / 2, -by / 2, by / 2
    pads = pads_of(p)
    boxes = [g.RRect(q["x"], q["y"], q["w"] / 2, q["h"] / 2, q["h"] / 2 if dip and i else 0) if dip else ti.pad_box(q)
             for i, q in enumerate(pads)]
    tabs = p.get("tabs", [])
    grown = [b.grow(ti.CLEAR + ti.SW / 2 + 0.005) for b in boxes + [g.RRect(x, y, w / 2, h / 2, 0) for x, y, w, h in tabs]]
    off = ti.SW / 2 + 0.05 if p["style"] == "nolead" else 0.0
    silk = g.draw(g.clip_path(g.RRect(0, 0, bx / 2 + off, by / 2 + off, 0).prims(),
                              lambda pt: min(b.sdf(pt) for b in grown), min_len=0.2), "F.SilkS", ti.SW)
    c = min(1.0, 0.25 * min(bx, by))
    pts = [(x0 + c, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0 + c)]
    fab = "".join(g.line(*pts[i], *pts[(i + 1) % 5], "F.Fab", g.FAB_W) for i in range(5))
    rects = ti.occupied((x0, x1, y0, y1), None, pads, boxes)
    for side in (-1, 1):                             # one box per side, or the courtyard crosses itself between two tabs
        if t := [(x - w / 2, y - h / 2, x + w / 2, y + h / 2) for x, y, w, h in tabs if y * side > 0]:
            rects.append((min(r[0] for r in t), min(r[1] for r in t), max(r[2] for r in t), max(r[3] for r in t)))
    crt = g.draw(g.grown_outline(g.union_outline(rects), g.CRT_MARGIN, g.CRT_FILLET), "F.CrtYd", g.CRT_W)
    left = min(b.cx - b.hx for b in boxes) if p["style"] != "nolead" else min(r[0] for r in rects)
    cy0, cy1 = min(r[1] for r in rects) - g.CRT_MARGIN, max(r[3] for r in rects) + g.CRT_MARGIN
    silk += g.pin1_triangle(left - g.CRT_MARGIN - g.CRT_W, boxes[0].cy, min(1.0, max(0.4, 0.15 * min(bx, by))))
    fs = 0.5 if bx < 3 else 0.8
    ref = g.fp_text("user", "${REFERENCE}", 0, "F.Fab").replace("(size 0.8 0.8) (thickness 0.12)",
                                                                f"(size {fs:g} {fs:g}) (thickness {fs * 0.15:g})")
    if dip:
        pad_text = "".join(f"\t(pad {g.q(q['num'])} thru_hole {'oval' if i else 'rect'} (at {g.f(q['x'])} {g.f(q['y'])}) "
                           f"(size {g.f(q['w'])} {g.f(q['h'])}) (drill {g.f(p['drill'])}) (layers \"*.Cu\" \"*.Mask\") "
                           f"(uuid {g.q(g.uid())}))\n" for i, q in enumerate(pads))
    else:
        pad_text = "".join(ti.pad_text(q, {}) for q in pads)
    if "ep" in p:
        pad_text += thermal_text(p, str(p["pins"] + 1))
    for x, y, w, h in tabs:
        pad_text += (f"\t(pad {g.q(str(p['pins'] + 1))} smd rect (at {g.f(x)} {g.f(y)}) (size {g.f(w)} {g.f(h)})\n"
                     f"\t\t(layers \"F.Cu\" \"F.Mask\") (uuid {g.q(g.uid())}))\n")
    for x, y, w, h in p.get("tab_paste", []):
        pad_text += (f"\t(pad \"\" smd roundrect (at {g.f(x)} {g.f(y)}) (size {g.f(w)} {g.f(h)})\n"
                     f"\t\t(layers \"F.Paste\") (roundrect_rratio 0.2) (uuid {g.q(g.uid())}))\n")
    descr = f"{vendor} {p['title']}, drawing {p['drawing']}, {p['land']}"
    return (f"(footprint {g.q(name)}\n\t(version {g.FP_VERSION})\n\t(generator {g.q(g.GENERATOR)})\n"
            f"\t(generator_version \"1.0\")\n\t(layer \"F.Cu\")\n\t(descr {g.q(descr)})\n\t(tags {g.q(p['title'])})\n"
            f"\t(attr {'through_hole' if dip else 'smd'})\n"
            + g.fp_text("Reference", "REF**", cy0 - 0.8, "F.SilkS") + g.fp_text("Value", name, cy1 + 0.8, "F.Fab")
            + ref + fab + silk + crt + pad_text
            + f"\t(model {g.q(models + '/' + name + '.step')}\n"
              f"\t\t(offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))\n)\n")


def write_footprints(here: Path, lib: str, packages: dict, vendor: str) -> None:
    folder = here / "footprints" / f"{lib}.pretty"
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob("*.kicad_mod"):
        old.unlink()
    models = f"${{GIGALIB_DIR}}/{here.relative_to(Path(__file__).resolve().parents[1]).as_posix()}/3dmodels/{lib}.3dshapes"
    for p in packages.values():
        (folder / f"{p['name']}.kicad_mod").write_text(footprint(p, vendor, models), encoding="utf-8")


# ---------------------------------------------------------------- 3D models --
def build_model(p: dict) -> list:
    """Shapes of a package, drawn from its outline drawing with the TI builder. Leads on four sides are turned copies."""
    import importlib.util
    from math import pi

    from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
    from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt, gp_Trsf

    from common.moulded import gull
    spec = importlib.util.spec_from_file_location("tim", Path(__file__).resolve().parents[1] / "parts/ldo/ti/make_models.py")
    tim = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tim)
    bx, by = p["body"]
    o = {"body": [-bx / 2, bx / 2, -by / 2, by / 2], "z": p["z"], "lead_w": p["lead_w"], "foot": p["foot"]}
    pins = [(q["x"], q["y"]) for q in pads_of(p)]
    if p["style"] == "nolead":
        shapes = tim.build(o | {"side": p["side"]}, pins)
        if "ep" in p:
            w, h = p.get("ep_model", p["ep"])
            shapes.append((tim.box(-w / 2, -h / 2, 0.0, w / 2, h / 2, p["z"][0] + 0.01), tim.TIN))
        return shapes
    half = p["span"] / 2
    o |= {"t": p["t"], "lead_z": p["lead_z"], "span": [-half, half], "draft": 8}
    if p["style"] == "dip":
        shapes = tim.build(o, [])
        t, w, wide = p["t"], p["lead_w"], p["lead_wide"]
        for x, y in pins:
            s = 1 if x > 0 else -1
            shapes += [(tim.box(s * (bx / 2 - 0.3), y - wide / 2, o["lead_z"] - t / 2, s * (half + t / 2), y + wide / 2, o["lead_z"] + t / 2), tim.TIN),
                       (tim.box(s * (half - t / 2), y - wide / 2, p["seat"], s * (half + t / 2), y + wide / 2, o["lead_z"] + t / 2), tim.TIN),
                       (tim.box(s * (half - t / 2), y - w / 2, -p["tip"], s * (half + t / 2), y + w / 2, p["seat"]), tim.TIN)]
        return shapes
    if len(p["row"]) == 1:
        return tim.build(o, pins)
    n = p["pins"] // 4
    shapes = tim.build(o, pins[:n] + pins[2 * n:3 * n])
    turn = gp_Trsf()
    turn.SetRotation(gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1)), pi / 2)
    for x, y in pins[:n] + pins[2 * n:3 * n]:
        s = 1 if x > 0 else -1
        lead = gull(s, s * bx / 2, s * half, p["foot"], y, p["lead_w"], p["t"], p["lead_z"])
        shapes.append((BRepBuilderAPI_Transform(lead, turn, True).Shape(), tim.TIN))
    return shapes


INK = (0.86, 0.86, 0.84)                # as on the flash


def lettering(p: dict, lines: tuple) -> list:
    """Text on top, all lines in one size. It runs along the longer side, with pin 1 at the upper or lower left."""
    from common.marking import pixels, text_solid
    bx, by = p["body"]
    turned = by > 1.1 * bx
    long, short = (by, bx) if turned else (bx, by)
    size = min(0.15 * short, 0.72 * long * 7 / max(pixels(t)[1] for t in lines))
    out = []
    for i, line in enumerate(lines):
        up = ((len(lines) - 1) / 2 - i) * 1.55 * size
        out.append((text_solid(line, up if turned else 0, 0 if turned else up, p["z"][1], size, long, rot90=-1 if turned else 0), INK))
    return out


def write_models(here: Path, lib: str, packages: dict, force: bool, lines: tuple = ()) -> None:
    """lines: printed on every package."""
    from common.step import write
    n = 0
    for p in packages.values():
        dst = here / "3dmodels" / f"{lib}.3dshapes" / f"{p['name']}.step"
        if force or not dst.exists():
            write(build_model(p) + (lettering(p, lines) if lines else []), dst, compact=bool(lines))
            n += 1
    print(f"{n} models written")
