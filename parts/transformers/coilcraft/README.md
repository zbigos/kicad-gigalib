# Coilcraft CCFL transformer

| Part number | What it does | Package |
|---|---|---|
| FL2015-7L | Royer inverter transformer, 1:67, feedback 1:0.19, 6 W, secondary isolated (1500 Vrms) | FL package 1, SMT |

## What a part looks like

`FL2015-7L` from `Coilcraft_Transformer`, drawn after schematic A: primary 1-3-5 (3 is the centre tap) and feedback 2-4 on the left, secondary 8-9 on the right. Pins 6, 7 and 10 are not connected and hidden.

## Where the data comes from

| What | Source |
|---|---|
| Ratings, pins | `datasheets/fl.pdf`, document 293, revised 09/13/11, p. 1 |
| Land pattern, outline | the same file, p. 2 |
| Status | coilcraft.com product page, 2026-12-26: in stock, no not-recommended notice. Not stocked by Mouser |

## How it is generated

```sh
python parts/transformers/coilcraft/generate.py
python parts/transformers/coilcraft/make_models.py    # needs cadquery-ocp
```

Order from Coilcraft; the reel code is FL2015-7LD. The `-6L` has no isolation and is not in this library.

## Check before use

- **Pad rows:** the drawing dimensions the 2.5 mm pitch once; all positions are taken as equally spaced, the left side using positions 1, 2, 5 and 6. Compare the footprint with the drawing before ordering boards.
- **Body length (21.1 mm)** is scaled from the drawing; only the 24.51 mm over the leads is dimensioned.
- **3D model** drawn from the outline; the winding and core are only for looks.
