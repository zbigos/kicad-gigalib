# Vishay high voltage resistor

| Part number | Value | Rating | Package |
|---|---|---|---|
| VR37000003303JA100 | 330k, 5 % | 3500 V, 0.5 W | axial, 4 x 9 mm, 15.24 mm pitch |

## What a part looks like

`VR37000003303JA100` from `Vishay_HV_Resistor`, a plain resistor.

## Where the data comes from

| What | Source |
|---|---|
| Ordering code, ratings | `datasheets/vr25vr37vr68.pdf`, document 28907, 03-Jun-2025, p. 1 and 2 |
| Dimensions | the same file, p. 8 |
| Status | Mouser, 2026-12-26: 135 in stock |

## How it is generated

```sh
python parts/resistors/vishay/generate.py
python parts/resistors/vishay/make_models.py    # needs cadquery-ocp
```

The footprint is meant to be shared by other Vishay parts with the same body.

## Check before use

- **No silkscreen** except the reference, placed beyond pad 1: the pads carry kilovolts. Keep copper and vias from between them too.
- **3D model** drawn from the dimensions; colour bands are approximate.
