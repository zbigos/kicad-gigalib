"""The polarized-capacitor base symbol and value texts, shared by the
electrolytic and polymer generators."""
from __future__ import annotations

from common import kicad as g

BASE = "CP_Panasonic"


def base_symbol() -> str:
    """KiCad's C_Polarized_Small (outline plate = +, filled plate = -),
    horizontal, + on the left (pin 1), with the same field layout as the
    other libraries."""
    P = g.symbol_property
    return (
        f"\t(symbol {g.q(BASE)}\n"
        "\t\t(pin_numbers hide)\n\t\t(pin_names (offset 0.254) hide)\n"
        "\t\t(exclude_from_sim no) (in_bom yes) (on_board yes)\n"
        + P("Reference", "C", 0, 4.445, hidden=False)
        + P("Value", BASE, 0, 2.54, hidden=False)
        + P("Footprint", "", 0, 0) + P("Datasheet", "~", 0, 0)
        + P("Description", "Panasonic SMD aluminium electrolytic capacitor, generic", 0, 0)
        + P("Spec", "", 0, -2.54, hidden=False)
        + P("ki_keywords", "cap capacitor electrolytic polarized aluminium Panasonic", 0, 0)
        + P("ki_fp_filters", "CP_Panasonic_*", 0, 0)
        + f"\t\t(symbol {g.q(BASE + '_0_1')}\n"
        "\t\t\t(rectangle (start -0.6858 1.524) (end -0.3048 -1.524)\n"
        "\t\t\t\t(stroke (width 0) (type default)) (fill (type none)))\n"
        "\t\t\t(rectangle (start 0.3048 1.524) (end 0.6858 -1.524)\n"
        "\t\t\t\t(stroke (width 0) (type default)) (fill (type outline)))\n"
        "\t\t\t(polyline (pts (xy -1.778 1.27) (xy -1.016 1.27))\n"
        "\t\t\t\t(stroke (width 0) (type default)) (fill (type none)))\n"
        "\t\t\t(polyline (pts (xy -1.397 1.651) (xy -1.397 0.889))\n"
        "\t\t\t\t(stroke (width 0) (type default)) (fill (type none)))\n"
        "\t\t)\n"
        f"\t\t(symbol {g.q(BASE + '_1_1')}\n"
        "\t\t\t(pin passive line (at -2.54 0 0) (length 1.8542)\n"
        '\t\t\t\t(name "~" (effects (font (size 1.27 1.27))))\n'
        '\t\t\t\t(number "1" (effects (font (size 1.27 1.27)))))\n'
        "\t\t\t(pin passive line (at 2.54 0 180) (length 1.8542)\n"
        '\t\t\t\t(name "~" (effects (font (size 1.27 1.27))))\n'
        '\t\t\t\t(number "2" (effects (font (size 1.27 1.27)))))\n'
        "\t\t)\n\t)\n"
    )


def uf_text(c: float) -> str:
    return g.num(c) + "uF"


def freq_text(hz: str) -> str:
    v = float(hz)
    return f"{g.num(v / 1000)} kHz" if v >= 1000 else f"{g.num(v)} Hz"

