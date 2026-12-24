"""SFP host connectors and cages: symbols and footprints, used by parts/connectors/*/generate.py.

The connector and the cage are separate parts, but only work together at one exact distance. So every
footprint has its origin in the same place: the middle of the 20-pin connector of port 1. Put a cage and
its first connector on the same point, and connector n at y = (n - 1) * 14.25 mm.

Seen from above the module comes in from the left; port 1 is the leftmost one seen from the front.
Standard library only.
"""
from __future__ import annotations

import csv
import json
import tomllib
from pathlib import Path

from common import kicad as g

REPO = Path(__file__).resolve().parents[1]
PORT_PITCH = 14.25
WALLS = 0.75              # by which a cage is wider than its ports
SILK_W = 0.12
# half sizes of the clear area round each connector inside the cage's courtyard, and of the connector's own
CLEAR_X, CLEAR_Y, CONN_X, CONN_Y = 5.36, 6.05, 5.35, 6.0

# ------------------------------------------------------------------ symbols --
CONNECTOR, CAGE = "J_SFP_Connector", "J_SFP_Cage"
TOP, ROW, HALF, PIN = 15.24, 2.54, 8.89, 2.54
# (row, number, name, type) on the right; names as in SFF-8431
SIGNALS = [(0, "2", "TX_FAULT", "open_collector"), (1, "8", "RX_LOS", "open_collector"), (2, "6", "MOD_ABS", "passive"),
           (3, "5", "SCL", "input"), (4, "4", "SDA", "bidirectional"), (5, "3", "TX_DISABLE", "input"),
           (6, "7", "RS0", "input"), (7, "9", "RS1", "input"), (9, "18", "TD+", "input"), (10, "19", "TD-", "input"),
           (11, "13", "RD+", "output"), (12, "12", "RD-", "output")]
SUPPLIES = [(0, "16", "VccT"), (6, "15", "VccR")]
GROUNDS = [(11, "VeeT", ("1", "17", "20")), (12, "VeeR", ("10", "11", "14"))]


def _pin(kind: str, x: float, y: float, angle: int, name: str, number: str, hidden: bool = False) -> str:
    hide = " hide" if hidden else ""
    font = "(effects (font (size 1.27 1.27)))"
    return (f"\t\t\t(pin {kind} line (at {g.f(x)} {g.f(y)} {angle}) (length {g.f(PIN)}){hide}\n"
            f"\t\t\t\t(name {g.q(name)} {font})\n\t\t\t\t(number {g.q(number)} {font}))\n")


def _rect(x: float, y0: float, y1: float) -> str:
    return (f"\t\t\t(rectangle (start {g.f(-x)} {g.f(y0)}) (end {g.f(x)} {g.f(y1)})\n"
            "\t\t\t\t(stroke (width 0.254) (type default)) (fill (type background)))\n")


def _base(name: str, texts: tuple[float, float, float], desc: str, keywords: str, filters: str, body: str, pins: str) -> str:
    P = g.symbol_property
    ref, value, spec = texts
    return (f"\t(symbol {g.q(name)}\n\t\t(pin_names (offset 1.016))\n"
            "\t\t(exclude_from_sim no) (in_bom yes) (on_board yes)\n"
            + P("Reference", "J", 0, ref, hidden=False) + P("Value", name, 0, value, hidden=False)
            + P("Footprint", "", 0, 0) + P("Datasheet", "~", 0, 0) + P("Description", desc, 0, 0)
            + P("Spec", "", 0, spec, hidden=False) + P("ki_keywords", keywords, 0, 0) + P("ki_fp_filters", filters, 0, 0)
            + f"\t\t(symbol {g.q(name + '_0_1')}\n{body}\t\t)\n\t\t(symbol {g.q(name + '_1_1')}\n{pins}\t\t)\n\t)\n")


CONNECTOR_TEXTS, CAGE_TEXTS = (24.13, 21.59, 19.05), (8.89, 6.35, 3.81)


def connector_base() -> str:
    end = HALF + PIN
    pins = "".join(_pin("power_in", -end, TOP - ROW * r, 0, name, num) for r, num, name in SUPPLIES)
    pins += "".join(_pin(kind, end, TOP - ROW * r, 180, name, num) for r, num, name, kind in SIGNALS)
    for r, name, numbers in GROUNDS:                       # equal names are stacked
        pins += "".join(_pin("passive" if i else "power_in", -end, TOP - ROW * r, 0, name, n, bool(i)) for i, n in enumerate(numbers))
    return _base(CONNECTOR, CONNECTOR_TEXTS, "SFP host connector, 20 contacts, generic", "SFP SFP+ connector transceiver",
                 "SFP_*", _rect(HALF, 17.78, -17.78), pins)


def cage_base() -> str:
    """One pin for the whole cage; every pad has its number."""
    return _base(CAGE, CAGE_TEXTS, "SFP cage, generic", "SFP SFP+ cage shield", "SFP_Cage_*",
                 _rect(6.35, 2.54, -2.54), _pin("passive", 8.89, 0, 180, "SHIELD", "SH"))


def part_symbol(row: dict, lib: str, maker: str) -> str:
    P = g.symbol_property
    cage = row["kind"] == "cage"
    ref, value, spec = CAGE_TEXTS if cage else CONNECTOR_TEXTS
    fields = [("Manufacturer", maker), ("MPN", row["mpn"]), ("Series", row["series"]), ("Type", row["type"]),
              ("Ports", row["ports"]), ("Contact plating", row["plating"]), ("Contact current", row["current"]),
              ("Termination", row["termination"]), ("PCB thickness", row["pcb"]),
              ("Operating temperature", row["temperature"])]
    return (f"\t(symbol {g.q(row['mpn'])}\n\t\t(extends {g.q(CAGE if cage else CONNECTOR)})\n"
            + P("Reference", "J", 0, ref, hidden=False) + P("Value", row["mpn"], 0, value, hidden=False)
            + P("Footprint", f"{lib}:{row['footprint']}", 0, 0) + P("Datasheet", row["datasheet"], 0, 0)
            + P("Description", row["description"], 0, 0) + P("Spec", row["spec"], 0, spec, hidden=False)
            + "".join(P(k, v, 0, 0) for k, v in fields if v)
            + P("ki_keywords", f"SFP {row['kind']} {maker} {row['mpn'].replace('-', '')}", 0, 0) + "\t)\n")


# --------------------------------------------------------------- footprints --
def _box(x0: float, y0: float, x1: float, y1: float, layer: str, width: float) -> str:
    return g.draw(g.chain((x0, y0), (x1, y0), (x1, y1), (x0, y1)), layer, width)


def _text(value: str, x: float, y: float, layer: str, turn: int = 0) -> str:
    return (f"\t(fp_text user {g.q(value)} (at {g.f(x)} {g.f(y)} {turn}) (layer {g.q(layer)}) (uuid {g.q(g.uid())})\n"
            "\t\t(effects (font (size 1 1) (thickness 0.15))))\n")


def _head(name: str, desc: str, attr: str, y_ref: float, y_value: float) -> str:
    return (f"(footprint {g.q(name)}\n\t(version {g.FP_VERSION})\n\t(generator {g.q(g.GENERATOR)})\n"
            f'\t(layer "F.Cu")\n\t(descr {g.q(desc)})\n\t(tags "SFP SFP+ transceiver")\n'
            + g.fp_text("Reference", "REF**", y_ref, "F.SilkS") + g.fp_text("Value", name, y_value, "F.Fab")
            + f"\t(attr {attr})\n")


def _model(folder: str, name: str) -> str:
    return (f"\t(model {g.q(f'{folder}/{name}.step')}\n"
            "\t\t(offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))\n)\n")


def connector_footprint(name: str, c: dict, desc: str, models: str) -> str:
    g.uid_scope(name)
    x0, y, r = c["body_x"], c["body_w"] / 2, c["post_y"]
    pw, ph, px = c["pad_l"], c["pad_w"], c["pad_x"]
    out = _head(name, desc, "smd", 0, 7.2) + _box(x0, -y, x0 + c["body_l"], y, "F.Fab", g.FAB_W)
    out += _box(-CONN_X, -CONN_Y, CONN_X, CONN_Y, "F.CrtYd", g.CRT_W)
    edge, side = CONN_Y - 0.1, min(c["pin1_y"], c["pin20_y"]) - ph / 2 - g.SILK_CLEAR - SILK_W / 2 - 0.05
    for s in (-1, 1):                                      # past the posts, down to the pads
        for a in (-px, px):
            out += g.line(a, s * edge, a, -s * side, "F.SilkS", SILK_W)
        out += g.line(-px, s * edge, px, s * edge, "F.SilkS", SILK_W)
    out += g.line(-px, side, -px - pw / 2, side, "F.SilkS", SILK_W)               # over pin 1
    out += _text("${REFERENCE}", 0, 2, "F.Fab")
    out += (f'\t(fp_poly (pts (xy {g.f(x0)} {g.f(c["pin1_y"] - 0.5)}) (xy {g.f(x0 + 0.8)} {g.f(c["pin1_y"])}) '
            f'(xy {g.f(x0)} {g.f(c["pin1_y"] + 0.5)}))\n\t\t(stroke (width {g.FAB_W}) (type solid)) (fill none) '
            f'(layer "F.Fab") (uuid {g.q(g.uid())}))\n')
    for s in (-1, 1):
        out += (f'\t(pad "" np_thru_hole circle (at 0 {g.f(s * r)}) (size {c["post"]} {c["post"]}) (drill {c["post"]}) '
                f'(layers "*.Cu" "*.Mask") (uuid {g.q(g.uid())}))\n')
    for i in range(10):
        for num, sx, yy in ((i + 1, -1, c["pin1_y"] + 0.8 * i), (20 - i, 1, c["pin20_y"] + 0.8 * i)):
            out += (f'\t(pad "{num}" smd rect (at {g.f(sx * px)} {g.f(yy)}) (size {g.f(pw)} {g.f(ph)})\n'
                    f'\t\t(layers "F.Cu" "F.Paste" "F.Mask") (uuid {g.q(g.uid())}))\n')
    return out + _model(models, name)


def cage_box(c: dict) -> tuple[float, float, float, float]:
    """x0, y0, x1, y1 of the body without its springs."""
    y0 = -(PORT_PITCH + WALLS) / 2
    return c["front"], y0, c["front"] + c["length"], y0 + PORT_PITCH * c["ports"] + WALLS


def cage_holes(c: dict, patterns: dict) -> list[tuple[float, float, float, float]]:
    """(x, y, drill, pad) of every pin."""
    out = []
    for letter, y in zip(c["walls"], (PORT_PITCH * (i - 0.5) for i in range(c["ports"] + 1))):
        out += [(x, y, *rest) for x, *rest in patterns["wall"][letter]]
    for port in range(c["ports"]):
        out += [(x, y + PORT_PITCH * port, *rest) for x, y, *rest in patterns["port"][c["port"]]]
    return out


def cage_footprint(name: str, c: dict, patterns: dict, desc: str, models: str) -> str:
    g.uid_scope(name)
    x0, y0, x1, y1 = cage_box(c)
    edge, spring = c["board_edge"], c["spring"]
    holes = cage_holes(c, patterns)
    rear = max(x1, max(x + p / 2 for x, _, _, p in holes)) + g.CRT_MARGIN
    side = max(spring, max(y0 + (p / 2 - y) for _, y, _, p in holes)) + g.CRT_MARGIN
    out = _head(name, desc, "through_hole", y0 - side - 1.2, y1 + side + 1.2)
    out += _box(x0, y0, x1, y1, "F.Fab", g.FAB_W)
    for i in range(1, c["ports"]):                         # walls between the ports
        out += g.line(x0, PORT_PITCH * (i - 0.5), -CLEAR_X - 0.5, PORT_PITCH * (i - 0.5), "F.Fab", g.FAB_W)
    for i in range(c["ports"]):
        out += _text(f"PORT {i + 1}", x0 + 4, PORT_PITCH * i, "F.Fab", 90)
        out += _box(-CONN_X, PORT_PITCH * i - CONN_Y, CONN_X, PORT_PITCH * i + CONN_Y, "Cmts.User", g.FAB_W)
        out += _text("connector", 0, PORT_PITCH * i, "Cmts.User")
    out += g.line(edge, y0 - side, edge, y1 + side, "Dwgs.User", g.FAB_W)
    out += _text("PCB edge", edge + 1.2, (y0 + y1) / 2, "Dwgs.User", 90)
    out += _text("keep out: chassis net only", -23, (y0 + y1) / 2 + (PORT_PITCH / 2 - 1.5) * (c["ports"] % 2 == 0), "Cmts.User")
    # courtyard with a hole where each connector goes, as the connector has its own
    out += _box(x0 - g.CRT_MARGIN, y0 - side, rear, y1 + side, "F.CrtYd", g.CRT_W)
    for i in range(c["ports"]):
        out += _box(-CLEAR_X, PORT_PITCH * i - CLEAR_Y, CLEAR_X, PORT_PITCH * i + CLEAR_Y, "F.CrtYd", g.CRT_W)
    body = g.RRect((x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2, 0)
    keep = [g.RRect(x, y, p / 2, p / 2, p / 2).grow(g.SILK_CLEAR + SILK_W / 2 + 0.005) for x, y, _, p in holes]
    out += g.draw(g.clip_path(body.prims(), lambda pt: min(pt[0] - edge - 0.5, *(k.sdf(pt) for k in keep)), 0.3), "F.SilkS", SILK_W)
    for x, y, drill, pad in holes:
        out += (f'\t(pad "SH" thru_hole circle (at {g.f(x)} {g.f(y)}) (size {g.f(pad)} {g.f(pad)}) (drill {g.f(drill)}) '
                f'(layers "*.Cu" "*.Mask") (uuid {g.q(g.uid())}))\n')
    return out + _model(models, name)


# ---------------------------------------------------------------- library --
def generate(folder: Path, lib: str, maker: str) -> None:
    """symbols/, footprints/ and data/generated/models.json of a vendor folder, from its data/."""
    patterns = tomllib.loads((REPO / "common" / "sfp_layout.toml").read_text(encoding="utf-8"))
    shapes = tomllib.loads((folder / "data" / "footprints.toml").read_text(encoding="utf-8"))
    rows = list(csv.DictReader((folder / "data" / "parts.csv").open(encoding="utf-8")))
    if len({r["mpn"] for r in rows}) != len(rows):
        raise SystemExit("duplicate part numbers")
    symdir, fpdir, gen = folder / "symbols", folder / "footprints" / f"{lib}.pretty", folder / "data" / "generated"
    for d in (symdir, fpdir, gen):
        d.mkdir(parents=True, exist_ok=True)
    for old in fpdir.glob("*.kicad_mod"):
        old.unlink()
    models = f"${{GIGALIB_DIR}}/{folder.relative_to(REPO).as_posix()}/3dmodels/{lib}.3dshapes"
    record = {}
    for name, shape in shapes.items():
        if "ports" in shape:
            text = cage_footprint(name, shape, patterns, shape["descr"], models)
            record[name] = {"box": cage_box(shape), "height": shape["height"], "ports": shape["ports"],
                            "edge": shape["board_edge"], "spring": shape["spring"],
                            "step": shape.get("step", ""),
                            "pins": [(round(x, 4), round(y, 4), d) for x, y, d, _ in cage_holes(shape, patterns)]}
        else:
            shape = {**patterns["connector"], **shape}
            text = connector_footprint(name, shape, shape["descr"], models)
            record[name] = {k: v for k, v in shape.items() if k != "descr"}
        (fpdir / f"{name}.kicad_mod").write_text(text, encoding="utf-8")
    used = {r["kind"] for r in rows}
    bases = (connector_base() if "connector" in used else "") + (cage_base() if "cage" in used else "")
    (symdir / f"{lib}.kicad_sym").write_text(
        f"(kicad_symbol_lib\n\t(version {g.SYM_VERSION})\n\t(generator {g.q(g.GENERATOR)})\n\t(generator_version \"1.0\")\n"
        + bases + "".join(part_symbol(r, lib, maker) for r in rows) + ")\n", encoding="utf-8")
    (gen / "models.json").write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8")
    print(f"{len(rows)} parts, {len(shapes)} footprints")
