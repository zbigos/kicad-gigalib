# Wurth SMT spacers

158 surface-mount steel spacers: WA-SMST with through hole (100) and WA-SMSA
automotive, with through hole or M3 / M4 thread (58). Lengths 1 to 15 mm.

| Size | Body / spigot | Hole in PCB / pad | Parts |
|---|---|---|---|
| D2.25 | 4.35 / 2.8 | 3.0 / 5.3 | WA-SMST `943` |
| D2.7 | 5.1 / 3.5 | 3.7 / 6.0 | WA-SMST `951` |
| D3.3 | 6.0 / 4.2 | 4.4 / 7.4 | WA-SMST and WA-SMSA `960` |
| D4.5 | 8.2 / 5.2 | 5.4 / 9.4 | WA-SMST and WA-SMSA `982` |
| M3 | 6.0 / 4.2 | 4.4 / 7.4 | WA-SMSA `360` |
| M4 | 8.2 / 5.2 | 5.4 / 9.4 | WA-SMSA `482` |

## What a part looks like

`9774050960R` from `Wurth_WA_SMST`: Spec `D3.3 L5`, with `Length`, `Hole` or
`Thread`, `Outer diameter`, `Packaging`, `Status` and the datasheet link as
fields. Order codes ending `R` have a polyimide tape flap on top, `RX` have none;
both use the same footprint.

## Where the data comes from

| File | Source |
|---|---|
| `data/spacers.csv` | Order codes, lengths and status from the two product pages (WA-SMST through hole, WA-SMSA), 2026-12-23. |
| `data/geometry.toml` | Diameters, lands and stencil from one datasheet per size, named there. |

`datasheets/` is missing: the PDFs could not be downloaded where this was built.

**3D models** are Wuerth's own, from
[their KiCad library](https://github.com/WurthElektronik/KiCad-Library). They are
not committed (see its licence terms); `fetch_models.py` downloads them, and
`data/wurth_models.json` says which file each footprint uses. Some show the tape
flap, including on `RX` parts, which have none. The one footprint Wuerth has no
model for (`D2.7_L2.7`) uses a drawn one.

## How it is generated

```sh
python parts/spacers/wurth/generate.py
python parts/spacers/wurth/fetch_models.py    # Wuerth's models, needed once
python parts/spacers/wurth/make_models.py     # the drawn one (needs cadquery-ocp)
```

**Footprints** are shared by size and length. Each has a non-plated hole for the
spigot, a ring pad (pin 1) and four paste segments. No solder model.

## Check before use

- **Read through a text extraction, not from the drawings.** Lands, hole sizes and
  the four-segment paste were then compared with Wuerth's KiCad footprints for
  the parts they cover (all `R` codes except 9774027951R, and SMSA): they agree
  within 0.01 mm, except the next point.
- **D2.25 paste** outer diameter is 5.2 (datasheet text); Wuerth's footprint has 5.1.
- **RX rows** on the product page have blank or odd diameters (for example
  9774027951RX has hole and ID swapped), so they take the geometry of their `R`
  size code.
