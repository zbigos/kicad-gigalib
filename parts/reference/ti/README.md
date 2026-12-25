# TI series voltage references

REF30 (SOT-23-3), REF34 (SOT-23-6) and REF50 (SOIC-8, VSSOP-8).
100 orderable part numbers, 5 base symbols, 4 footprints.

```sh
python parts/reference/ti/generate.py
python parts/reference/ti/make_models.py
```

| Series | Parts | Outputs | Datasheet |
|---|---|---|---|
| REF30, REF30E | 21 | 1.25 to 5 V | `ref30.pdf` (SBVS032) |
| REF34, REF34xxT | 11 | 2.5 to 5 V | `ref34.pdf` (SBAS804) |
| REF50, REF50E | 68 | 2.048 to 10 V | `ref50.pdf` (SBOS410) |

`data/parts.csv` holds the Active orderables from each datasheet's addendum. Land patterns and
outlines are TI's; `common/ti_ic.py` has them with their drawing numbers.

## Lettering

The library models are blank. `mark_models.py` makes copies with the chip's name and what it is on top, in Minecraft's font,
for the parts on a board (`--pcb board.kicad_pcb`) or the ones you name (`--mpn`). It is our own lettering, not the real marking.

## Check before use

- **REF34 and REF34xxT, REF50 and REF50E have different pin-outs.** Each has its own base symbol.
- **3D models** are drawn from the outline drawings, not TI files. No solder models.
