#!/usr/bin/env python3
"""Generate the symbols and footprints of FTDI's USB bridges from data/usb.toml (see common/ic.py)."""
import sys
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from common import ic  # noqa: E402
from common import kicad as g  # noqa: E402
from common.flash import land  # noqa: E402  (IPC-7351B)

LIB, FPLIB = "FTDI_USB", "FTDI_USB_Packages"


HALF = 27.94                            # of the body


def shape(points: list, fill: str = "none") -> str:
    """A line through points, given as x in mm and y in pin rows from the top."""
    pts = " ".join(f"(xy {g.f(x)} {g.f(-2.54 * row)})" for x, row in points)
    return f"\t\t\t(polyline (pts {pts})\n\t\t\t\t(stroke (width 0.15) (type default)) (fill (type {fill})))\n"


def frame(x1: float, row1: float, x2: float, row2: float) -> str:
    return shape([(x1, row1), (x2, row1), (x2, row2), (x1, row2), (x1, row1)])


def text(s: str, x: float, row: float, size: float = 1.1, turn: int = 0) -> str:
    return (f"\t\t\t(text {g.q(s)} (at {g.f(x)} {g.f(-2.54 * row)} {10 * turn})\n"
            f"\t\t\t\t(effects (font (size {size} {size}))))\n")


def arrow(*points: tuple) -> str:
    """A line with a filled head at its last point. The last piece is horizontal or vertical."""
    (x0, r0), (x, r) = points[-2:]
    dx, dr = (x > x0) - (x < x0), (r > r0) - (r < r0)
    a, b = 0.8, 0.35                    # length and half width of the head, mm
    head = [(x, r), (x - a * dx + b * dr, r - (a * dr - b * dx) / 2.54), (x - a * dx - b * dr, r - (a * dr + b * dx) / 2.54), (x, r)]
    return shape(list(points)) + shape(head, "outline")


def both_ways(x1: float, x2: float, row: float) -> str:
    """A wide hollow arrow with two heads."""
    a, b, c = 1.1, 0.32, 0.62           # head length in mm, half heights in rows
    return shape([(x1, row), (x1 + a, row - c), (x1 + a, row - b), (x2 - a, row - b), (x2 - a, row - c), (x2, row),
                  (x2 - a, row + c), (x2 - a, row + b), (x1 + a, row + b), (x1 + a, row + c), (x1, row)])


def buffer(name: str, row: float, name_row: float, right: bool) -> str:
    """A FIFO between the PHY and the port, as five cells."""
    out = frame(3.9, row - 0.35, 8.4, row + 0.35) + "".join(shape([(x, row - 0.35), (x, row + 0.35)]) for x in (4.8, 5.7, 6.6, 7.5))
    ends = [((PHY[1], row), (3.9, row)), ((8.4, row), (PORT[0], row))]
    return out + "".join(arrow(*(e if right else e[::-1])) for e in ends) + text(name, 6.15, name_row, 0.9)


def differential(x: float, row1: float, row2: float) -> str:
    """D+ and D- run into the PHY and change sides with the bits."""
    upper, lower = [(x, row1)], [(x, row2)]
    for step in (2.6, 1.7, 1.7, 3.4, 1.7, 1.7):                     # mm between the crossings
        x += step
        upper += [(x - 0.4, upper[-1][1]), (x + 0.4, lower[-1][1])]
        lower += [(x - 0.4, lower[-1][1]), (x + 0.4, upper[-3][1])]
    return shape([*upper, (x + 1.6, upper[-1][1])]) + shape([*lower, (x + 1.6, lower[-1][1])])


def wave(x: float, row: float, bits: str, width: float) -> str:
    """A digital signal, 0.4 rows high."""
    points = [(x + i * width + k * width, row - 0.4 * int(b)) for i, b in enumerate(bits) for k in (0, 1)]
    return shape(points)


def valid(x1: float, x2: float, row: float) -> str:
    """Valid data on a bus, as in a timing diagram."""
    a, h = 0.4, 0.22
    return shape([(x1, row), (x1 + a, row - h), (x2 - a, row - h), (x2, row), (x2 - a, row + h), (x1 + a, row + h), (x1, row)])


PHY, PORT, BUS = (-15.5, 2), (10, 15.6), HALF - 9.5                 # left and right sides; left side of ADBUS and ACBUS


def port() -> str:
    """The three things it can be, each with its signals."""
    x1, x2 = PORT
    middle, left = (x1 + x2) / 2, x1 + 0.7
    out = frame(x1, 2, x2, 21.5) + shape([(x1, 8.5), (x2, 8.5)]) + shape([(x1, 13), (x2, 13)])
    out += text("FIFO", middle, 3.4) + wave(left, 5.4, "01010101", 0.525) + valid(left, middle, 6.5) + valid(middle, x2 - 0.7, 6.5)
    out += text("UART", middle, 9.8) + wave(left, 11.6, "10110100", 0.525)
    out += text("MPSSE", middle, 15.5, 1) + wave(left, 17.4, "01010101", 0.525) + wave(left, 18.6, "00110011", 0.525) + wave(left, 19.8, "11001100", 0.525)
    return out + both_ways(x2, BUS, 3.5) + both_ways(x2, BUS, 14.5)


def art() -> str:
    """What is inside, after figure 2.1 and chapter 4.2 of the datasheet."""
    out = frame(BUS, -0.6, HALF, 7.6) + frame(BUS, 9.4, HALF, 19.6) + port()
    out += frame(PHY[0], 10.5, PHY[1], 21.5) + text("USB 2.0 PHY", sum(PHY) / 2, 11.8, 1.27) + text("480 Mb/s", sum(PHY) / 2, 13.1, 0.9)
    out += "".join(shape([(-24, row), (PHY[0], row)]) for row in (15, 16)) + differential(PHY[0], 15, 16)
    out += arrow((-12.7, 1.4), (-12.7, 10.5)) + arrow((0, 1.4), (0, 10.5))                          # VPHY, VPLL
    out += frame(-11.5, 18.2, -3.8, 20.2) + text("PLL", -7.62, 19.2, 1.27) + arrow((-7.62, 18.2), (-7.62, 16.4))
    out += shape([(-10.16, 25.2), (-10.16, 20.2)]) + shape([(-5.08, 25.2), (-5.08, 20.2)]) + shape([(0, 25.6), (0, 21.5)])
    out += buffer("TX 1 KB", 14.5, 13.75, True) + buffer("RX 1 KB", 16.5, 17.25, False)
    out += frame(-19.8, 2.2, -14.2, 4) + text("LDO", -17, 3.1, 1.27) + arrow((-19.6, 0), (-17, 0), (-17, 2.2)) + arrow((-17, 4), (-17, 6), (-21.8, 6))
    out += frame(-18.6, 22.6, -11.8, 25.4) + text("CONFIG", -15.2, 24, 1)
    return out + "".join(shape([(-x, row), (-18.6, row)]) for x, row in ((21.6, 23), (20.5, 24), (19.7, 25)))


def load() -> dict:
    d = tomllib.loads((HERE / "data" / "usb.toml").read_text(encoding="utf-8"))
    for p in d["packages"].values():
        row, length, width = land(p["ipc"] | {"style": p["style"]})
        p.update(pad=[length, min(width, p["pitch"] - 0.2)], row=[row, row])        # at least 0.2 mm between pads
    return d


def main() -> None:
    d = load()
    ic.write_footprints(HERE, FPLIB, d["packages"], "FTDI")
    out, bases = "", {}
    for r in d["parts"]:
        p, base = d["packages"][r["package"]], f"U_USB_Bridge_FT232H_{r['package']}"
        pins = [[[*n, d["ep_pin"]] if name == "GND" and "ep" in p else n, name, *rest] for n, name, *rest in d["pins"]]
        if base not in bases:
            symbol, bases[base] = ic.base_symbol(base, pins, HALF, "USB FIFO UART JTAG MPSSE bridge", text_x=17.78, art=art())
            out += symbol
        fields = [("Manufacturer", d["manufacturer"]), ("MPN", r["mpn"]), ("Function", d["function"]), ("Pinout", ic.pinout(pins)),
                  ("Vin min", d["vin_min"]), ("Vin max", d["vin_max"]), ("Vio", d["vio"]), ("Package", p["title"]),
                  ("Operating temperature", d["temperature"]), ("Packing", r["packing"]), ("Series", "FT232H")]
        out += ic.part_symbol(base, bases[base], r["mpn"], f"{FPLIB}:{p['name']}", d["datasheet_url"],
                              f"{d['description']}, {p['title'].split(',')[0]}", "USB 2.0 HS to FIFO", fields, "USB FIFO UART JTAG MPSSE FTDI FT232H")
    ic.write_library(HERE / "symbols" / f"{LIB}.kicad_sym", out)
    print(f"{len(d['parts'])} parts, {len(d['packages'])} footprints")


if __name__ == "__main__":
    main()
