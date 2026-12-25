# TI DDR VTT termination regulators

| Part number | Grade | Temperature | Marking |
|---|---|---|---|
| TPS51200DRCR, DRCT, DRCRG4, DRCTG4 | Commercial | -40 to 85 C ambient | 1200 |
| TPS51200QDRCRQ1 | Automotive | -40 to 125 C ambient | PSNQ |
| TPS51200AQDRCRQ1, AQDRCTQ1 | Automotive, AEC-Q100 | -40 to 125 C ambient | 512AQ |
| TPS51200MDRCTEP | Enhanced product | -55 to 125 C junction | 1200M |

All are VSON-10 (DRC), 3x3 mm, with one pinout. TI recommends the A-Q1 as the drop-in replacement for the -Q1.

## What a part looks like

VIN, VLDOIN, REFIN and EN on the left; VO, VOSNS, REFOUT and PGOOD on the right; PGND and GND below.
The thermal pad (11) is stacked on GND.

## Where the data comes from

| What | Source |
|---|---|
| Pins, limits, orderable parts, status | `datasheets/`, see `data/vtt.toml` |
| Land pattern, stencil, outline | DRC0010J pages of the same datasheets |

## How it is generated

```sh
python parts/vtt/ti/generate.py
python parts/vtt/ti/make_models.py    # needs cadquery-ocp
```

Shared with the USB parts, the EEPROMs and the buck converters: `common/ic.py`.

## Lettering

The library model is blank. `mark_models.py` makes copies with the chip's name and what it is on top, for the parts on a
board (`--pcb board.kicad_pcb`) or the ones you name (`--mpn`).

## Check before use

- **3D model drawn from the outline**, not TI's own.
- **V62/16610-01XE has no symbol of its own:** it is TPS51200MDRCTEP under its DLA drawing number.
