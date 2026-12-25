# Diodes buck converters

| Part number | What it does | Package |
|---|---|---|
| AP63356DV-7 | Synchronous buck, 3.8 to 32 V in, 0.8 to 31 V out, 3.5 A, 450 kHz, PWM at any load | V-DFN3020-13 (Type A), 2x3 mm |
| AP63357DV-7 | The same, with PFM at light load | the same |

The template for both is `power/switching/AP63356DV-7` in
[kicad-template-tools](https://github.com/zbigos/kicad-template-tools).

## What a part looks like

`AP63356DV-7` and `AP63357DV-7` from `Diodes_Buck`, drawn alike: VIN, EN and COMP on the left; BST, SW, FB and PG on the right; GND below.
Pin 7 (NC) is hidden.

## Where the data comes from

| What | Source |
|---|---|
| Pins, limits, marking | `datasheets/ap63356.pdf`, DS41949 Rev. 3-2, August 2019: p. 3, 5, 6 and 27 |
| Land pattern, outline | the same file, p. 28 |
| Status | Future Electronics lists AP63356DV-7 as active (2026-12-25). AP63357DV-7 and diodes.com were not checked |

## How it is generated

```sh
python parts/buck/diodes/generate.py
python parts/buck/diodes/make_models.py    # needs cadquery-ocp
```

Shared with the USB parts and the EEPROMs: `common/ic.py`.

## Lettering

The library models are blank. `mark_models.py` makes copies with the chip's name and what it is on top, in Minecraft's font,
for the parts on a board (`--pcb board.kicad_pcb`) or the ones you name (`--mpn`). It is our own lettering, not the real marking.

## Check before use

- **The datasheet revision is from 2019.** Compare with the current one on diodes.com.
- **3D model drawn from the outline**, not Diodes' own. The pin 1 notch of the VIN pad is left out.
- **Stencil and vias:** the datasheet gives neither. The paste openings are the size of the pads, and there are
  no vias. Diodes asks for many vias at VIN and GND (p. 26).
