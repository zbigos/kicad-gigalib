# kicad-parts MCP server

Lets an agent (Claude Code, Claude Desktop, or any MCP client) search this
repository's parts and find replacements. It reads the generated
symbols and footprints under `parts/` directly, so it always matches what is in the
repo. The index (`parts_index.sqlite` in the repo root, not in git) is built on
first use and rebuilt when a library changes.

## Tools

| Tool | What it does |
|---|---|
| `list_categories` | Categories, their parameters, units and replacement rules, part counts |
| `search_parts` | Text + parametric search, e.g. `{"Capacitance": "10uF", "Voltage": ">=25V", "Dielectric": "X7R", "package": "0805"}` |
| `get_part` | Every field of one part (part number, or part number without packaging letter) |
| `find_replacements` | Ranked replacements: `footprint="same_land"` (identical copper = drop-in), `"same_package"`, or `"any"` |
| `compare_parts` | Several parts side by side |
| `rebuild_index` | Force a re-read of the libraries |

Filter expressions: `10uF` (equal), `~10uF` (within 10 %), `>=25V`, `<=10mOhm`,
`>1A`, text (`X7R`). `package` matches case, can size or footprint name.

Results always include `symbol` (`Library:MPN`, ready to place in KiCad) and
`footprint`.

## Replacements

A replacement must be at least as good on every rated parameter of its
category (voltage, power, tolerance, dielectric stability, height...),
equal on the defining value (capacitance, resistance, inductance), and — by
default — sit on **identical copper**: footprints are compared by a hash of
their pads (shape, size, position, drill), not by name, so e.g. MLCC footprint
variants that differ only in 3D model colour count as the same land. Ranked by
a score (0 = equivalent; small = slightly over-specified; +2 = different land
pattern when `footprint="any"`), each with notes on what differs.

**Not compared:** AEC-Q200 qualification, temperature range, TCR, NRFND status and the
DC-bias derating of MLCCs. Check those yourself. A replacement for an automotive part can be a
non-automotive one.

## Adding categories (MOSFETs, ICs, ...)

Everything category-specific lives in `categories.toml`: which base symbols
belong to the category (`bases = ["Q_"]`), which fields matter, their units
and the replacement rule (`equal`/`min`/`max`/`rank`/`same`/`info`). Templates
for `mosfet` (Channel, Vds, Id, Rds(on), Vgs(th), Qg, Pinout) and `ic`
(Function, Pinout, Vin max, Iout) are already there: generate the symbols with
those fields (base symbol named `Q_<maker>` / `U_<maker>`) and they become
searchable and replaceable with no code change. For ICs, `Pinout` (e.g.
`"SOT-23-5 regulator EN/GND/VIN/VOUT/NC"`) is what makes two parts
pin-compatible; same land alone isn't enough.

## Running

```sh
pip install mcp                                  # 2.x
python tools/parts_mcp/server.py                 # stdio
python tools/parts_mcp/server.py --http 8765     # streamable HTTP
```

Claude Code:

```sh
claude mcp add kicad-parts -- python /path/to/kicad-gigalib/tools/parts_mcp/server.py
```

Claude Desktop (`claude_desktop_config.json`):

```json
{ "mcpServers": { "kicad-parts": {
    "command": "python", "args": ["/path/to/kicad-gigalib/tools/parts_mcp/server.py"] } } }
```

`partsdb.py` is standard-library only and can be used without MCP:

```python
from partsdb import PartsDB
db = PartsDB()
db.replacements("GRM21BR61E106KA73L")
```
