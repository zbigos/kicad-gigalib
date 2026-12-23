"""Two-terminal chip parts (resistors, MLCCs): package data and footprint."""
from __future__ import annotations

import re
from dataclasses import dataclass

from common import kicad as g

_SILK_RE = re.compile(r'\t\(fp_(?:line|arc|poly|circle) [^\n]*\n[^\n]*\(layer "F\.SilkS"\)[^\n]*\n')
SMALL = 1.7            # body size up to 0603, mm
SMALL_CRT_R = 0.1      # courtyard corner radius of those


@dataclass(frozen=True)
class ChipPackage:
    name: str
    body_l: float            # along the terminal axis (X)
    body_w: float
    height: float
    pad_span: float
    pad_l: float
    pad_w: float
    terminal_l: float = 0.0  # end-cap length seen from the top
    case: str = ""           # "0603"
    manufacturer: str = "Panasonic"

    @property
    def footprint(self) -> str:
        return f"R_Panasonic_{self.name}"

    @property
    def pad_x(self) -> float:
        return self.pad_span / 2 - self.pad_l / 2


def size_text(p: ChipPackage) -> str:
    return f"{g.num(p.body_l, 1)}x{g.num(p.body_w, 1)}x{g.num(p.height, 1)}"


def chip_footprint(p: ChipPackage, model_dir: str, name: str = "", descr: str = "", tags: str = "") -> str:
    """Two-terminal chip: silk box between the pads, 0.2 mm from copper, never
    outside them (none when it doesn't fit); Fab = body with the end caps;
    courtyard = body and pads + 0.25 mm, corners concentric; up to 0603
    a plain box with 0.1 mm corners; no pin-1 mark."""
    name = name or p.footprint
    g.uid_scope(name)
    hx, hy = p.body_l / 2, p.body_w / 2
    rp = round(0.126 * min(p.pad_l, p.pad_w), 3)
    pads = [g.RRect(-p.pad_x, 0, p.pad_l / 2, p.pad_w / 2, rp), g.RRect(p.pad_x, 0, p.pad_l / 2, p.pad_w / 2, rp)]
    # silk and courtyard: the inductor "wrap" style without the pin-1 mark
    gp = g.Package(name=p.name, body_l=p.body_l, body_w=p.body_w, height=p.height,
                   pad_span=p.pad_span, pad_l=p.pad_l, pad_w=p.pad_w, manufacturer="Panasonic",
                   pads=tuple({"num": str(n), "x": x, "y": 0.0, "w": p.pad_l, "h": p.pad_w}
                              for n, x in ((1, -p.pad_x), (2, p.pad_x))))
    # silk: the inductor "wrap" style, only between the pads; where the gap is
    # too narrow for an open box it becomes a solid bar, then nothing
    sw = g.silk_width(gp)
    clr = g.SILK_CLEAR + sw / 2
    edge = 2 * (p.pad_x - p.pad_l / 2 - clr) if p.pad_w / 2 + clr > hy else p.body_l
    if max(p.body_l, p.body_w) <= SMALL:      # corners that suit bigger parts would make these look oval
        body = g.RRect(0, 0, hx, hy, round(max(0.02, 0.05 * p.body_w), 3))
        graphics, cy = g.multi_wrap_graphics(gp, pin1=False, body=body, crt_r=SMALL_CRT_R)
    else:
        graphics, cy = g.multi_wrap_graphics(gp, pin1=False)
    if edge < 0.5 * sw:
        graphics = _SILK_RE.sub("", graphics)
    elif edge < 2 * sw:
        graphics += g.line(0, -hy, 0, hy, "F.SilkS", sw)
    if p.terminal_l and p.terminal_l < hx:            # end caps on Fab
        xt = hx - p.terminal_l
        graphics += g.line(-xt, -hy, -xt, hy, "F.Fab", g.FAB_W) + g.line(xt, -hy, xt, hy, "F.Fab", g.FAB_W)

    ratio = rp / min(p.pad_l, p.pad_w)
    pad_txt = "".join(
        f"\t(pad \"{n}\" smd roundrect (at {g.f(x)} 0) (size {g.f(p.pad_l)} {g.f(p.pad_w)})\n"
        f"\t\t(layers \"F.Cu\" \"F.Paste\" \"F.Mask\") (roundrect_rratio {ratio:.6g}) (uuid {g.q(g.uid())}))\n"
        for n, x in ((1, -p.pad_x), (2, p.pad_x)))
    txt_y = cy + (0.8 if cy < 1.5 else 1.0)
    return (
        f"(footprint {g.q(name)}\n"
        f"\t(version {g.FP_VERSION})\n\t(generator {g.q(g.GENERATOR)})\n\t(generator_version \"1.0\")\n"
        f"\t(layer \"F.Cu\")\n"
        f"\t(descr {g.q(descr or f'Panasonic ERJ chip resistor {p.case or p.name}, {size_text(p)} mm body, Panasonic recommended land pattern (reflow)')})\n"
        f"\t(tags {g.q(tags or f'resistor chip Panasonic ERJ {p.case}')})\n"
        f"\t(attr smd)\n"
        + g.fp_text("Reference", "REF**", -txt_y, "F.SilkS")
        + g.fp_text("Value", name, txt_y, "F.Fab")
        + (g.fp_text("user", "${REFERENCE}", 0, "F.Fab") if p.body_l >= 1.5 else "")
        + graphics + pad_txt
        + f"\t(model {g.q(model_dir.rstrip('/') + '/' + name + '.step')}\n"
          f"\t\t(offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))\n"
        + ")\n"
    )
