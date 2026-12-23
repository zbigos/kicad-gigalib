#!/usr/bin/env python3
"""MCP server: search this repository's KiCad parts and find replacements.

Tools:
    list_categories    categories, their parameters and replacement rules
    search_parts       text + parametric search ("10uF", ">=25V", "<=10mOhm", "X7R", "0805")
    get_part           every field of one part
    find_replacements  drop-in (same copper) or close replacements, ranked
    compare_parts      several parts side by side
    rebuild_index      re-read the libraries (also done automatically when they change)

Run:   python tools/parts_mcp/server.py               (stdio)
       python tools/parts_mcp/server.py --http 8765   (streamable HTTP)
Needs: pip install mcp   (2.x)
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from partsdb import REPO, PartsDB  # noqa: E402

from mcp.server.mcpserver import MCPServer  # noqa: E402

INSTRUCTIONS = """\
Parts in this KiCad library (MLCCs and chip resistors now, more types as they
are added). Every result names the KiCad symbol ("Library:MPN") to place and
its footprint.

- Start with list_categories to see each category's parameter names.
- search_parts filters take a parameter name and an expression: "10uF" (equal),
  "~10uF" (within 10 %), ">=25V", "<=10mOhm", text such as "X7R", and
  "package": "0805" (also matches can sizes like "D8x10.2" or footprint names).
- find_replacements footprint="same_land" (default) only returns parts on
  identical copper, i.e. true drop-ins; "same_package" allows the same case or
  can size; "any" also returns parts with a different footprint (marked
  "different land pattern"). Replacements are never worse on any rated
  parameter (voltage, power, tolerance, dielectric stability, height...);
  lower score = closer to the original. Not checked: AEC-Q200 qualification,
  temperature range, TCR, NRFND status and MLCC DC-bias derating. Compare those
  yourself with get_part / compare_parts and the datasheet.
"""

db = PartsDB(Path(REPO))
mcp = MCPServer(name="kicad-parts", instructions=INSTRUCTIONS)


@mcp.tool(description="List part categories with their parameters, units and replacement rules, and part counts.")
def list_categories() -> dict:
    return db.categories()


@mcp.tool(description=(
    "Search parts. query: words matched in part number, description, keywords or footprint. "
    "category: e.g. 'capacitor', 'resistor', 'inductor', 'polarized_capacitor'. "
    "filters: {parameter: expression}, e.g. {'Capacitance': '10uF', 'Voltage': '>=25V', "
    "'Dielectric': 'X7R', 'package': '0805'}. manufacturer: substring. Returns total and up to `limit` parts."))
def search_parts(query: str = "", category: str = "", filters: dict[str, str] | None = None,
                 manufacturer: str = "", limit: int = 20) -> dict:
    return db.search(query, category, filters or {}, manufacturer, max(1, min(limit, 200)))


@mcp.tool(description="All fields of one part (exact part number, or a prefix such as a part number without its packaging letter).")
def get_part(mpn: str) -> dict:
    return db.get(mpn) or {"error": f"{mpn} not found"}


@mcp.tool(description=(
    "Replacements for a part, ranked (lower score = closer). footprint: 'same_land' (identical copper, "
    "drop-in), 'same_package' (same case/can size) or 'any'. ignore: parameter names not to match on, "
    "e.g. ['Height']. manufacturer: restrict to one manufacturer."))
def find_replacements(mpn: str, footprint: str = "same_land", limit: int = 10,
                      ignore: list[str] | None = None, manufacturer: str = "") -> dict:
    if footprint not in ("same_land", "same_package", "any"):
        return {"error": "footprint must be same_land, same_package or any"}
    return db.replacements(mpn, footprint, max(1, min(limit, 100)), ignore or [], manufacturer)


@mcp.tool(description="Several parts side by side (part numbers).")
def compare_parts(mpns: list[str]) -> dict:
    return {m: (db.get(m) or {"error": "not found"}) for m in mpns[:20]}


@mcp.tool(description="Re-read all symbol and footprint libraries (normally automatic when they change). Returns the part count.")
def rebuild_index() -> dict:
    return {"parts": db.rebuild()}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="KiCad parts MCP server")
    ap.add_argument("--http", type=int, metavar="PORT", help="serve streamable HTTP on this port instead of stdio")
    a = ap.parse_args()
    if a.http:
        mcp.run("streamable-http", port=a.http)
    else:
        mcp.run("stdio")
