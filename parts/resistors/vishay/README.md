# Vishay high voltage resistor

| Part number | Value | Rating | Package |
|---|---|---|---|
| CRHV2512AF100MFKE5 | 100M, 1 % | 3000 V, 1 W | 2512 |
| HVR3700001003FR500 | 100k, 1 % | 3500 V DC, 0.5 W | axial, 15.24 mm pitch |
| VR37000003303JA100 | 330k, 5 % | 3500 V, 0.5 W | axial, 15.24 mm pitch |

## What a part looks like

`HVR3700001003FR500` from `Vishay_HV_Resistor`, a plain resistor.

## Where the data comes from

| What | Source |
|---|---|
| VR37 | `datasheets/vr25vr37vr68.pdf`, document 28907, 03-Jun-2025, p. 1, 2 and 8 |
| HVR37 | `datasheets/hvr2537.pdf`, document 30260, 14-Apr-2023, p. 1, 2 and 5 |
| CRHV | `datasheets/crhv.pdf`, document 68002, 12-Nov-2024, p. 1 to 3 |
| Status | Mouser, 2026-12-26: VR37 135, HVR37 17,383, CRHV 56 in stock and 2,500 due 17 February 2027 |

## How it is generated

```sh
python parts/resistors/vishay/generate.py
python parts/resistors/vishay/make_models.py    # needs cadquery-ocp
```

VR37 and HVR37 share one footprint (HVR37's body is 1 mm longer before the lacquer, both 12 mm with it).

## Check before use

- **CRHV land pattern:** Vishay gives none. Pads 1.5 x 3.4 with a 5.1 mm gap, so no copper is closer than the bare
  ceramic between the terminals.
- **No silkscreen** between pads: they carry kilovolts. Keep copper and vias from between them too.
- **3D models** drawn from the dimensions; the axial one has no colour bands.
