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
Wuerth's STEP models could not be downloaded either, so the models are drawn here.

## How it is generated

```sh
python parts/spacers/wurth/generate.py
python parts/spacers/wurth/make_models.py     # needs cadquery-ocp
```

**Footprints** are shared by size and length. Each has a non-plated hole for the
spigot, a ring pad (pin 1) and four paste segments. No solder model.

## Check before use

- **Read through a text extraction, not from the drawings.** Compare each size's
  land with its datasheet before ordering boards.
- **Paste segments**: the stencil's third value (0.6 / 0.65 / 0.8) is read as the
  gap between four segments, with the gaps on the X and Y axes.
- **M4** (`78614xxx482`): land and stencil are from the sibling WA-SMSI M4 sheets.
- **`78614xxx982`**: land and stencil are from the WA-SMST 4.5 sheet.
- **Spigot depth** 1.4 mm (3D model only) is the drawing label "1,4".
- **Thread** is modelled as a plain bore at the ISO minor diameter.
- **RX rows** on the product page have blank or odd diameters (for example
  9774027951RX has hole and ID swapped), so they take the geometry of their `R`
  size code.
