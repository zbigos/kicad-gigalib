# TI LVCMOS clock buffers

LMK1C1106 (1:6, TSSOP-14) and LMK1C1108 (1:8, TSSOP-16).
2 orderable part numbers, 2 base symbols, 2 footprints.

```sh
python parts/clock/ti/generate.py
python parts/clock/ti/make_models.py
```

| Part | Outputs | Supply | Input | Datasheet |
|---|---|---|---|---|
| LMK1C1106PWR | 6 | 1.8, 2.5 or 3.3 V | DC to 250 MHz (200 MHz below 3.3 V), 3.3 V tolerant | `lmk1c1106.pdf` (SNAS814A) |
| LMK1C1108PWR | 8 | same | same | same |

`data/parts.csv` holds the Active orderables from the datasheet's addendum. Land patterns and
outlines are TI's; `common/ti_ic.py` has them with their drawing numbers.

## Symbols

The three VDD pins are stacked on one pin, and so are the three GND pins. The drawing shows the gate and the drivers.

## Left out

- **LMK1C1102, 1103, 1104** (1:2 to 1:4, another datasheet), the **A** and **-Q1** variants.

## Lettering

The library models are blank. `mark_models.py` makes copies with the chip's name and what it is on top, in Minecraft's font,
for the parts on a board (`--pcb board.kicad_pcb`) or the ones you name (`--mpn`). It is our own lettering, not the real marking.

## Check before use

- **1G has an internal pulldown.** Left open, the outputs stay low.
- **3D models** are drawn from the outline drawings, not TI files. No solder models.
