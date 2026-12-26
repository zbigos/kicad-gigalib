"""Footprint and symbol assembly for single parts drawn one by one (transformer, axial resistor, SMA rectifier)."""
from __future__ import annotations

from pathlib import Path

from common import kicad as g

REPO = Path(__file__).resolve().parents[1]


def field(key: str, value: str, x: float, y: float) -> str:
    """A visible, left-justified symbol field."""
    return (f"\t\t(property {g.q(key)} {g.q(value)}\n\t\t\t(at {g.f(x)} {g.f(y)} 0)\n"
            "\t\t\t(effects (font (size 1.27 1.27)) (justify left))\n\t\t)\n")


def symbols(base: str, ref: str, part: dict, footprint: str, body: str, at: tuple[float, float],
            flags: str = "") -> str:
    """The base symbol and the one part symbol extending it."""
    return base_symbol(base, ref, body, at, flags) + part_symbol(base, ref, part, footprint, at)


def base_symbol(base: str, ref: str, body: str, at: tuple[float, float], flags: str = "") -> str:
    """The base symbol: drawing and pins in body. at: place of the reference."""
    x, y = at
    P = g.symbol_property
    g.uid_scope(base)
    head = (f"\t(symbol {g.q(base)}\n{flags}\t\t(exclude_from_sim no) (in_bom yes) (on_board yes)\n"
            + field("Reference", ref, x, y) + field("Value", base, x, y - 2.54) + P("Footprint", "", 0, 0)
            + P("Datasheet", "~", 0, 0) + P("Description", "", 0, 0) + field("Spec", "", x, y - 5.08)
            + f"\t\t(symbol {g.q(base + '_1_1')}\n{body}\t\t)\n\t)\n")
    return head


def part_symbol(base: str, ref: str, part: dict, footprint: str, at: tuple[float, float]) -> str:
    """The symbol of one orderable part, extending base."""
    x, y = at
    P = g.symbol_property
    mpn = part["mpn"]
    g.uid_scope(mpn)
    child = (f"\t(symbol {g.q(mpn)}\n\t\t(extends {g.q(base)})\n" + field("Reference", ref, x, y)
             + field("Value", mpn, x, y - 2.54) + P("Footprint", footprint, 0, 0)
             + P("Datasheet", part["datasheet_url"], 0, 0) + P("Description", part["description"], 0, 0)
             + field("Spec", part["spec"], x, y - 5.08)
             + "".join(P(k, v, 0, 0) for k, v in part["fields"].items())
             + P("ki_keywords", part["keywords"], 0, 0) + "\t)\n")
    return child


def box_lines(x0: float, y0: float, x1: float, y1: float, layer: str, width: float) -> str:
    """A rectangle drawn as four lines."""
    pts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    return "".join(g.line(*pts[i], *pts[(i + 1) % 4], layer, width) for i in range(4))


def courtyard(rects: list[tuple]) -> str:
    """Courtyard 0.25 mm around the union of (x0, y0, x1, y1) boxes."""
    return g.draw(g.grown_outline(g.union_outline(rects), g.CRT_MARGIN, g.CRT_FILLET), "F.CrtYd", g.CRT_W)


def footprint(here: Path, lib: str, name: str, descr: str, attr: str, graphics: str, pads: str,
              ref: tuple[float, float], value_y: float) -> None:
    """Write one .kicad_mod. graphics and pads must be built after g.uid_scope(name)."""
    models = f"${{GIGALIB_DIR}}/{here.relative_to(REPO).as_posix()}/3dmodels/{lib}.3dshapes"
    reference = g.fp_text("Reference", "REF**", ref[1], "F.SilkS").replace(
        f"(at 0 {g.f(ref[1])}", f"(at {g.f(ref[0])} {g.f(ref[1])}")
    text = (f"(footprint {g.q(name)}\n\t(version {g.FP_VERSION})\n\t(generator {g.q(g.GENERATOR)})\n"
            f"\t(generator_version \"1.0\")\n\t(layer \"F.Cu\")\n\t(descr {g.q(descr)})\n\t(attr {attr})\n"
            + reference + g.fp_text("Value", name, value_y, "F.Fab") + graphics + pads
            + f"\t(model {g.q(models + '/' + name + '.step')}\n"
              "\t\t(offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))\n)\n")
    folder = here / "footprints" / f"{lib}.pretty"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{name}.kicad_mod").write_text(text, encoding="utf-8")


def smd_pad(num: str, x: float, y: float, w: float, h: float) -> str:
    """A rounded rectangular SMD pad."""
    return (f"\t(pad {g.q(num)} smd roundrect (at {g.f(x)} {g.f(y)}) (size {g.f(w)} {g.f(h)})\n"
            f"\t\t(layers \"F.Cu\" \"F.Paste\" \"F.Mask\") (roundrect_rratio 0.15) (uuid {g.q(g.uid())}))\n")
