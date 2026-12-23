"""Lettering on the lid of a four-pad ceramic package (pip install cadquery-ocp)."""
from __future__ import annotations

from common.ceramic_step import DOT, build
from common.marking import text_solid

GAP = 2 / 7               # between the lines, of the letter height


def marked(p: dict, lines: list[str]) -> list:
    """build(p) with lines of text on the lid, each as large as fits. Lines beside
    the pin 1 dot get narrower so that they stay clear of it."""
    hx, hy = p["body_l"] / 2, p["body_w"] / 2
    w, h = 2 * (hx - p["lid_inset_x"]), 2 * (hy - p["lid_inset_y"])
    n = len(lines)
    size = min(0.24 * h, 0.78 * h / (n + (n - 1) * GAP))
    r = p.get("dot_r", 0)
    shapes = build(p)
    for i, txt in enumerate(lines):
        y = ((n - 1) / 2 - i) * size * (1 + GAP)
        width = 0.88 * w
        if r and abs(y - (p["dot_y"] - hy)) < size / 2 + 1.5 * r:
            width = min(width, 2 * (hx - p["dot_x"] - 2 * r))
        shapes.append((text_solid(txt, 0, y, p["height"], size, width), DOT))
    return shapes
