#!/usr/bin/env python3
"""Generate the symbols and footprints of Vishay's microBUCK regulators from data/*.toml.

The PowerPAK packages have irregular pads, so a pad is a list of rectangles here and becomes a custom pad
when there is more than one. Symbols, silk and courtyard are drawn as for the other ICs (common/ic.py).
"""
import sys
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from common import ic  # noqa: E402
from common import kicad as g  # noqa: E402
from common.flash import ti  # noqa: E402

LIB, FPLIB = "Vishay_Buck", "Vishay_Buck_Packages"
Rect = tuple[float, float, float, float]


def load(name: str) -> dict:
    """One of the data files."""
    return tomllib.loads((HERE / "data" / f"{name}.toml").read_text(encoding="utf-8"))


def footprint_name(package: str) -> str:
    """KiCad name of a package of data/land.toml."""
    return f"PowerPAK_{package.replace('L_BWL', 'L-BWL')}_Vishay"


def pads_of(p: dict) -> list[tuple[str, list[Rect]]]:
    """The pads with their rectangles moved to the KiCad origin, the middle of the body."""
    bx, by = p["body"]
    return [(n, [(a - bx / 2, b - by / 2, c - bx / 2, d - by / 2) for a, b, c, d in rects]) for n, *rects in p["pads"]]


def size(r: Rect) -> tuple[float, float, float, float]:
    """Centre and size of a rectangle."""
    return (r[0] + r[2]) / 2, (r[1] + r[3]) / 2, r[2] - r[0], r[3] - r[1]


def copper(num: str, rects: list[Rect]) -> str:
    """One pad. Several rectangles become the shapes of a custom pad, anchored in the largest."""
    if len(rects) == 1:
        x, y, w, h = size(rects[0])
        return (f"\t(pad {g.q(num)} smd rect (at {g.f(x)} {g.f(y)}) (size {g.f(w)} {g.f(h)})\n"
                f"\t\t(layers \"F.Cu\" \"F.Mask\") (uuid {g.q(g.uid())}))\n")
    ax, ay, _, _ = size(max(rects, key=lambda r: size(r)[2] * size(r)[3]))
    ax, ay = round(ax, 3), round(ay, 3)
    shapes = ""
    for x0, y0, x1, y1 in rects:
        pts = " ".join(f"(xy {g.f(x - ax)} {g.f(y - ay)})" for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)))
        shapes += f"(gr_poly (pts {pts}) (width 0) (fill yes)) "
    return (f"\t(pad {g.q(num)} smd custom (at {g.f(ax)} {g.f(ay)}) (size 0.2 0.2)\n"
            f"\t\t(layers \"F.Cu\" \"F.Mask\")\n\t\t(options (clearance outline) (anchor rect))\n"
            f"\t\t(primitives {shapes.strip()}) (uuid {g.q(g.uid())}))\n")


def paste(rects: list[Rect]) -> str:
    """Stencil openings: small pieces as they are, large ones in windows of about 1 mm covering 64 %."""
    out = ""
    for r in rects:
        x, y, w, h = size(r)
        nx, ny = (max(1, round(w / 1.1)), max(1, round(h / 1.1))) if min(w, h) > 0.6 else (1, 1)
        k = 0.8 if min(w, h) > 0.6 else 1.0
        for i in range(nx):
            for j in range(ny):
                cx, cy = r[0] + w * (i + 0.5) / nx, r[1] + h * (j + 0.5) / ny
                out += (f"\t(pad \"\" smd rect (at {g.f(cx)} {g.f(cy)}) (size {g.f(k * w / nx)} {g.f(k * h / ny)})\n"
                        f"\t\t(layers \"F.Paste\") (uuid {g.q(g.uid())}))\n")
    return out


def footprint(package: str, p: dict) -> str:
    """One .kicad_mod."""
    name = footprint_name(package)
    g.uid_scope(name)
    bx, by = p["body"]
    x0, x1, y0, y1 = -bx / 2, bx / 2, -by / 2, by / 2
    pads = pads_of(p)
    flat = [dict(zip("xywh", size(r)), num=n) for n, rects in pads for r in rects]
    boxes = [g.RRect(q["x"], q["y"], q["w"] / 2, q["h"] / 2, 0) for q in flat]
    grown = [b.grow(ti.CLEAR + ti.SW / 2 + 0.005) for b in boxes]
    silk = g.draw(g.clip_path(g.RRect(0, 0, bx / 2 + ti.SW / 2 + 0.05, by / 2 + ti.SW / 2 + 0.05, 0).prims(),
                              lambda pt: min(b.sdf(pt) for b in grown), min_len=0.2), "F.SilkS", ti.SW)
    pts = [(x0 + 1, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0 + 1)]
    fab = "".join(g.line(*pts[i], *pts[(i + 1) % 5], "F.Fab", g.FAB_W) for i in range(5))
    rects = ti.occupied((x0, x1, y0, y1), None, flat, boxes)
    crt = g.draw(g.grown_outline(g.union_outline(rects), g.CRT_MARGIN, g.CRT_FILLET), "F.CrtYd", g.CRT_W)
    left, top, bottom = (f(r[i] for r in rects) for f, i in ((min, 0), (min, 1), (max, 3)))
    silk += g.pin1_triangle(left - g.CRT_MARGIN - g.CRT_W, boxes[0].cy, 0.6)
    models = f"${{GIGALIB_DIR}}/{HERE.relative_to(HERE.parents[2]).as_posix()}/3dmodels/{FPLIB}.3dshapes"
    title = f"PowerPAK {package.replace('_', ' ')}"
    return (f"(footprint {g.q(name)}\n\t(version {g.FP_VERSION})\n\t(generator {g.q(g.GENERATOR)})\n"
            f"\t(generator_version \"1.0\")\n\t(layer \"F.Cu\")\n"
            f"\t(descr {g.q(f'Vishay {title}, Vishay recommended land pattern')})\n\t(tags {g.q(title)})\n\t(attr smd)\n"
            + g.fp_text("Reference", "REF**", top - g.CRT_MARGIN - 0.8, "F.SilkS")
            + g.fp_text("Value", name, bottom + g.CRT_MARGIN + 0.8, "F.Fab")
            + g.fp_text("user", "${REFERENCE}", 0, "F.Fab") + fab + silk + crt
            + "".join(copper(n, r) + paste(r) for n, r in pads)
            + f"\t(model {g.q(models + '/' + name + '.step')}\n"
              f"\t\t(offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))\n)\n")


def symbols() -> tuple[str, int]:
    """The base symbols and one symbol per order code, and how many of those there are."""
    data, pinmap = load("series"), load("pins")
    maker, bases, out, count = data["manufacturer"], {}, "", 0
    for name, sym in pinmap.items():
        base = f"U_BUCK_{name}"
        text, places = ic.base_symbol(base, sym["pins"], sym["half"], "buck step-down regulator microBUCK", hide_nc=True)
        bases[name] = (base, places, sym["pins"])
        out += text
    for s in data["series"]:
        base, places, pins = bases[s["base"]]
        for part, iout, vin_min, note in s["parts"]:
            mpn, series = f"{part}ED-T1-GE3", part.rstrip("ABCD")
            vin = f"{vin_min:g} to {s['vin_max']:g} V"
            fields = [("Manufacturer", maker), ("MPN", mpn), ("Function", "Synchronous buck regulator"),
                      ("Pinout", ic.pinout(pins)), ("Vin min", f"{vin_min:g} V"), ("Vin max", f"{s['vin_max']:g} V"),
                      ("Iout", f"{iout:g} A"), ("Frequency", s["frequency"]), ("Vref", s["vref"]),
                      ("Package", f"PowerPAK {s['package'].replace('_', ' ')}"),
                      ("Operating temperature", "-40 to 125 C (junction)"), ("Marking", part), ("Series", series)]
            text = f"Synchronous buck regulator, {vin} in, {s['vout']} out, {iout:g} A, {s['frequency']}, {note}"
            out += ic.part_symbol(base, places, mpn, f"{FPLIB}:{footprint_name(s['package'])}",
                                  f"https://www.vishay.com/doc?{s['doc']}", text, f"Buck {vin_min:g}-{s['vin_max']:g}V {iout:g}A",
                                  fields, f"buck step-down regulator microBUCK Vishay {series}")
            count += 1
    return out, count


def main() -> None:
    """Write the footprint library and the symbol library."""
    land = load("land")
    folder = HERE / "footprints" / f"{FPLIB}.pretty"
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob("*.kicad_mod"):
        old.unlink()
    for package, p in land.items():
        (folder / f"{footprint_name(package)}.kicad_mod").write_text(footprint(package, p), encoding="utf-8")
    text, count = symbols()
    ic.write_library(HERE / "symbols" / f"{LIB}.kicad_sym", text)
    print(f"{count} parts, {len(land)} footprints")


if __name__ == "__main__":
    main()
