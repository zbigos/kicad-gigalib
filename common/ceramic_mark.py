"""Lettering on top of a crystal or oscillator (pip install cadquery-ocp)."""
from __future__ import annotations

from common.ceramic_step import build, ink
from common.marking import pixels, text_solid

GAP = 2 / 7               # between the lines, of the letter height


def marked(p: dict, lines: list[str]) -> list:
    """build(p) with lines of text on the lid, each as large as fits. A line that
    would run into the pin 1 dot moves to the right of it."""
    hx, hy = p["body_l"] / 2, p["body_w"] / 2
    w, h = 2 * (hx - p.get("lid_inset_x", 0.1)), 2 * (hy - p.get("lid_inset_y", 0.1))
    n = len(lines)
    size = min(0.24 * h, 0.78 * h / (n + (n - 1) * GAP))
    r = p.get("dot_r", 0)
    shapes = build(p)
    for i, txt in enumerate(lines):
        y = ((n - 1) / 2 - i) * size * (1 + GAP)
        x, width = 0.0, 0.88 * w
        ink_w = min(width, size * pixels(txt)[1] / 7)
        left = p.get("dot_x", 0) - hx + 1.8 * r
        if r and abs(y - (p["dot_y"] - hy)) < size / 2 + 1.5 * r and -ink_w / 2 < left:
            x, width = (left + 0.44 * w) / 2, 0.44 * w - left
        shapes.append((text_solid(txt, x, y, p["height"], size, width), ink(p)))
    return shapes
