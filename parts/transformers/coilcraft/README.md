# Coilcraft CCFL transformer

10 parts: FL2015-1L to -10L, Royer inverter transformers, 1:50 to 1:125, 4.5 to 6 W, one SMT footprint (FL package 1).

| Schematic | Parts | Isolation, primary to secondary |
|---|---|---|
| A | -2L to -5L, -7L to -10L | 1500 Vrms |
| B | -1L, -6L | **none**: joined at pin 3 |

## What a part looks like

`FL2015-7L` from `Coilcraft_Transformer`, drawn after schematic A: primary 1-3-5 (3 is the centre tap) and feedback 2-4 on the left, secondary 8-9 on the right. Pins 6, 7 and 10 are not connected and hidden.
Schematic B parts have only pin 9 on the right; the other end of the secondary is drawn joined to pin 3.

## Where the data comes from

| What | Source |
|---|---|
| Ratings, pins | `datasheets/fl.pdf`, document 293, revised 09/13/11, p. 1 |
| Land pattern, outline | the same file, p. 2 |
| Status | the datasheet marks no FL2015 as not recommended (it does for FL3209-1L to -4L). coilcraft.com, 2026-12-26: -7L in stock, no notice; the others not checked one by one. Not stocked by Mouser |

## How it is generated

```sh
python parts/transformers/coilcraft/generate.py
python parts/transformers/coilcraft/make_models.py    # needs cadquery-ocp
```

Order from Coilcraft; add `D` for the reel (FL2015-7LD). FL3209 and FL2810 from the same sheet are not included.

## Check before use

- **Pad rows:** the drawing dimensions the 2.5 mm pitch once; all positions are taken as equally spaced, the left side using positions 1, 2, 5 and 6. Compare the footprint with the drawing before ordering boards.
- **Body length (21.1 mm)** is scaled from the drawing; only the 24.51 mm over the leads is dimensioned.
- **3D model** drawn from the outline; the winding and core are only for looks.
