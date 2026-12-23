"""8-pin SPI / QSPI NOR flash: symbols and footprints from parts/flash/<vendor>/data/flash.toml.

Lands are IPC-7351B nominal (density B): no land pattern was found in the datasheets used.
"""
from __future__ import annotations

import importlib.util
import math
import tomllib
from pathlib import Path

from common import kicad as g

REPO = Path(__file__).resolve().parents[1]
# footprint helpers of the TI generator (courtyard, pin-1 mark, thermal pad)
_s = importlib.util.spec_from_file_location("ti", REPO / "parts/ldo/ti/generate.py")
ti = importlib.util.module_from_spec(_s)
_s.loader.exec_module(ti)

F, P = 0.1, 0.05                                   # IPC fabrication and placement tolerance
J = {"gullwing": (0.35, 0.35, 0.03), "nolead": (0.3, 0.0, -0.04)}   # toe, heel, side
# The symbol layout: (number, name, type, x, y, angle)
PINS = [("1", "~{CS}", "input", -11.43, 0, 0), ("6", "CLK", "input", -11.43, -2.54, 0),
        ("5", "IO0", "bidirectional", -11.43, -5.08, 0), ("2", "IO1", "bidirectional", -11.43, -7.62, 0),
        ("3", "IO2", "bidirectional", -11.43, -10.16, 0), ("7", "IO3", "bidirectional", -11.43, -12.7, 0),
        ("8", "VCC", "power_in", 11.43, 0, 180), ("4", "GND", "power_in", 11.43, -12.7, 180)]
EP_PIN = ("9", "EP", "passive", 11.43, -10.16, 180)


def land(p: dict) -> tuple[float, float, float]:
    """IPC-7351B: (pad centre x, pad length, pad width)."""
    (l0, l1), (t0, t1), (w0, w1) = p["span"], p["foot"], p["b"]
    jt, jh, js = J[p["style"]]
    cl, ct, cw = l1 - l0, t1 - t0, w1 - w0
    s0, s1 = l0 - 2 * t1, l1 - 2 * t0
    srms = math.sqrt(cl**2 + 2 * ct**2)
    s1 -= ((s1 - s0) - srms) / 2
    r = lambda v: round(v / 0.05) * 0.05
    z = r(l0 + 2 * jt + math.sqrt(cl**2 + F**2 + P**2))
    gap = r(s1 - 2 * jh - math.sqrt(srms**2 + F**2 + P**2))
    x = r(w0 + 2 * js + math.sqrt(cw**2 + F**2 + P**2))
    return round((z + gap) / 4, 4), round((z - gap) / 2, 4), round(x, 4)


def pads_of(p: dict) -> list:
    cx, length, width = land(p)
    e = p["pitch"]
    out = [{"num": str(i + 1), "x": -cx, "y": (i - 1.5) * e, "w": length, "h": width} for i in range(4)]
    out += [{"num": str(i + 5), "x": cx, "y": (1.5 - i) * e, "w": length, "h": width} for i in range(4)]
    for x, y, w, h in p.get("ep", []):
        pad = {"num": "9", "x": x, "y": y, "w": w, "h": h}
        if min(w, h) > 1:                          # large pad: paste in windows
            pad["pad_type"] = "thermal"
        out.append(pad)
    return out


def footprint(name: str, p: dict, vendor: str, model_dir: str) -> str:
    g.uid_scope(name)
    bx, by = p["body"]
    x0, x1, y0, y1 = -bx / 2, bx / 2, -by / 2, by / 2
    pads = pads_of(p)
    boxes = [ti.pad_box(q) for q in pads]
    grown = [b.grow(ti.CLEAR + ti.SW / 2) for b in boxes]
    off = ti.SW / 2 + 0.05 if p["style"] == "nolead" else 0.0
    silk = g.draw(g.clip_path(g.RRect(0, 0, bx / 2 + off, by / 2 + off, 0).prims(),
                              lambda pt: min(b.sdf(pt) for b in grown), min_len=0.1), "F.SilkS", ti.SW)
    c = min(1.0, 0.25 * min(bx, by))
    pts = [(x0 + c, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0 + c)]
    fab = "".join(g.line(*pts[i], *pts[(i + 1) % 5], "F.Fab", g.FAB_W) for i in range(5))
    rects = ti.occupied((x0, x1, y0, y1), None, pads, boxes)
    crt = g.draw(ti.grown_outline(ti.union_outline(rects), g.CRT_MARGIN, ti.CRT_FILLET), "F.CrtYd", g.CRT_W)
    cx0 = min(r[0] for r in rects) - g.CRT_MARGIN
    cy0, cy1 = min(r[1] for r in rects) - g.CRT_MARGIN, max(r[3] for r in rects) + g.CRT_MARGIN
    silk += ti.pin1_triangle(cx0 - g.CRT_W, boxes[0].cy, min(0.6, max(0.4, 0.15 * min(bx, by))))
    fs = 0.5 if bx <= 3 else 0.8
    ref = g.fp_text("user", "${REFERENCE}", 0, "F.Fab").replace(
        "(size 0.8 0.8) (thickness 0.12)", f"(size {fs:g} {fs:g}) (thickness {fs * 0.15:g})")
    return (f"(footprint {g.q(name)}\n\t(version {g.FP_VERSION})\n\t(generator {g.q(g.GENERATOR)})\n"
            f"\t(generator_version \"1.0\")\n\t(layer \"F.Cu\")\n"
            f"\t(descr {g.q(vendor + ' ' + p['drawing'] + ', IPC-7351B nominal land')})\n\t(attr smd)\n"
            + g.fp_text("Reference", "REF**", cy0 - 0.8, "F.SilkS")
            + g.fp_text("Value", name, cy1 + 0.8, "F.Fab")
            + ref + fab + silk + crt + "".join(ti.pad_text(q, {}) for q in pads)
            + f"\t(model {g.q(model_dir + '/' + name + '.step')}\n"
              f"\t\t(offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))\n)\n")


def base_symbol(name: str, pins: list) -> str:
    g.uid_scope(name)
    out = (f"\t(symbol {g.q(name)}\n\t\t(exclude_from_sim no) (in_bom yes) (on_board yes)\n"
           + g.symbol_property("Reference", "U", 0, 5.08, hidden=False)
           + g.symbol_property("Value", name, 0, -17.78, hidden=False)
           + g.symbol_property("Footprint", "", 0, 0)
           + g.symbol_property("Datasheet", "~", 0, 0)
           + g.symbol_property("Description", "QSPI NOR flash", 0, 0)
           + f"\t\t(symbol {g.q(name + '_1_1')}\n"
             "\t\t\t(rectangle (start -8.89 2.54) (end 8.89 -15.24)\n"
             "\t\t\t\t(stroke (width 0.254) (type default)) (fill (type background)))\n")
    for num, nm, typ, x, y, rot in pins:
        out += (f"\t\t\t(pin {typ} line (at {g.f(x)} {g.f(y)} {rot}) (length 2.54)\n"
                f"\t\t\t\t(name {g.q(nm)} (effects (font (size 1.27 1.27))))\n"
                f"\t\t\t\t(number {g.q(num)} (effects (font (size 1.27 1.27))))\n\t\t\t)\n")
    return out + "\t\t)\n\t)\n"


def build(here: Path) -> None:
    d = tomllib.loads((here / "data" / "flash.toml").read_text())
    vendor, fplib, P_ = d["manufacturer"], d["footprint_lib"], d["packages"]
    fpdir = here / "footprints" / f"{fplib}.pretty"
    fpdir.mkdir(parents=True, exist_ok=True)
    mdir = f"${{GIGALIB_DIR}}/{here.relative_to(REPO).as_posix()}/3dmodels/{fplib}.3dshapes"
    for p in P_.values():
        (fpdir / f"{p['name']}.kicad_mod").write_text(footprint(p["name"], p, vendor, mdir))
    bases, parts = {}, []
    for s in d["series"]:
        for mpn, key in s["parts"].items():
            p = P_[key]
            ep = bool(p.get("ep"))
            base = f"U_Flash_{d['prefix']}_QSPI_8" + ("_EP" if ep else "")
            pins = PINS + ([EP_PIN] if ep else [])
            bases[base] = base_symbol(base, pins)
            size = f"{s['mbit']} Mbit"
            vmin, vmax = s.get("vmin", "2.7 V"), s.get("vmax", "3.6 V")
            quad = s.get("quad", d.get("quad"))
            volts = f"{vmin.split()[0]}-{vmax}"
            fields = [("Manufacturer", vendor), ("MPN", mpn), ("Function", "QSPI NOR flash"),
                      ("Pinout", " ".join(f"{n}:{nm.strip('~{}')}" for n, nm, *_ in sorted(pins))),
                      ("Capacity", f"{size} ({s['mbit'] // 8} MB)"), ("Vin min", vmin), ("Vin max", vmax),
                      ("Package", p["package"]), ("Quad enable", quad),
                      ("Operating temperature", s.get("temp", "-40 to +85 C")), ("Series", s["name"])]
            parts.append(
                f"\t(symbol {g.q(mpn)}\n\t\t(extends {g.q(base)})\n"
                + g.symbol_property("Reference", "U", 0, 5.08, hidden=False)
                + g.symbol_property("Value", mpn, 0, -17.78, hidden=False)
                + g.symbol_property("Footprint", f"{fplib}:{p['name']}", 0, 0)
                + g.symbol_property("Datasheet", s["datasheet_url"], 0, 0)
                + g.symbol_property("Description", f"{size} QSPI NOR flash, {volts}, {p['package']}, "
                                    f"{quad}", 0, 0)
                + g.symbol_property("Spec", f"{size} {'1.8V' if float(vmax.split()[0]) < 2.5 else '3.3V'} {p['package']}", 0, -20.32, hidden=False)
                + "".join(g.symbol_property(k, v, 0, 0) for k, v in fields)
                + "\t)\n")
    (here / "symbols").mkdir(exist_ok=True)
    (here / "symbols" / f"{d['symbol_lib']}.kicad_sym").write_text(
        f"(kicad_symbol_lib\n\t(version {g.SYM_VERSION})\n\t(generator {g.q(g.GENERATOR)})\n"
        f'\t(generator_version "1.0")\n' + "".join(bases.values()) + "".join(parts) + ")\n")
    print(f"{vendor}: {len(parts)} parts, {len(P_)} footprints")
    for p in P_.values():
        cx, length, width = land(p)
        print(f"  {p['name']}: pad {length:g} x {width:g}, centres +/-{cx:g}")


def build_models(here: Path) -> None:
    """3D models drawn from the datasheet dimensions, with the TI LDO model builder."""
    from common.step import write
    sp = importlib.util.spec_from_file_location("tim", REPO / "parts/ldo/ti/make_models.py")
    tim = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(tim)
    d = tomllib.loads((here / "data" / "flash.toml").read_text())
    mean = lambda v: sum(v) / 2
    for p in d["packages"].values():
        bx, by = p["body"]
        o = {"body": [-bx / 2, bx / 2, -by / 2, by / 2], "z": p["z"], "t": p["t"],
             "lead_w": mean(p["b"]), "foot": mean(p["foot"])}
        if p["style"] == "gullwing":
            half = mean(p["span"]) / 2
            o.update(span=[-half, half], lead_z=p["lead_z"], draft=8)
        else:
            o["side"] = p["t"]
        shapes = tim.build(o, [(q["x"], q["y"]) for q in pads_of(p)[:8]])
        for x, y, w, h in p.get("ep", []):
            shapes.append((tim.box(x - w / 2, y - h / 2, 0.0, x + w / 2, y + h / 2, p["z"][0] + 0.01), tim.TIN))
        write(shapes, here / "3dmodels" / f"{d['footprint_lib']}.3dshapes" / f"{p['name']}.step")
    print(f"{len(d['packages'])} models written to {here.name}")


def mark_models(here: Path) -> None:
    """Marked copies of the 3D models: manufacturer, capacity and voltage (see common/marking.py)."""
    from common.marking import run, text_solid
    from common.step import write
    from common.vendor_step import read_coloured
    d = tomllib.loads((here / "data" / "flash.toml").read_text())
    parts = {m: (s["mbit"], d["packages"][k]) for s in d["series"] for m, k in s["parts"].items()}
    vmax = {m: s.get("vmax", "3.6 V") for s in d["series"] for m in s["parts"]}
    mdir = here / "3dmodels" / f"{d['footprint_lib']}.3dshapes"

    def mark(mpn: str, dst: Path) -> None:
        mbit, p = parts[mpn]
        bx, by = p["body"]
        shapes = read_coloured(mdir / f"{p['name']}.step")
        volts = "1.8V" if float(vmax[mpn].split()[0]) < 2.5 else "3.3V"
        for txt, y in ((d["manufacturer"].upper(), 0.2 * by), (f"{mbit}MBIT", 0.0), (volts, -0.2 * by)):
            shapes.append((text_solid(txt, 0.0, y, p["z"][1], 0.13 * by, 0.78 * bx), (0.86, 0.86, 0.84)))
        write(shapes, dst)

    run("flash", {m: p["name"] for m, (_, p) in parts.items()}, mark)
