# Vishay high voltage resistor

1,336 parts. No silkscreen between pads anywhere.

| Series | Parts | Values | Rating | Footprint |
|---|---|---|---|---|
| VR37 | 347 | 100k to 33M, 1 % (E24 + E96) and 5 % (E24) | 3500 V, 0.5 W | axial, 15.24 mm pitch |
| HVR37 | 278 | 100k to 10M, 1 % (E24 + E96) and 5 % (E24) | 3500 V DC, 0.5 W | the same |
| CRHV | 711 | E24; 1 % up to 1G, 5 % up to 47G | 1500 to 3000 V, 0.3 to 1 W | 1206, 1210, 2010, 2510, 2512 |

## What a part looks like

`HVR3700001003FR500` from `Vishay_HV_Resistor`, a plain resistor.

## Where the data comes from

| What | Source |
|---|---|
| VR37 | `datasheets/vr25vr37vr68.pdf`, document 28907, 03-Jun-2025, p. 1, 2 and 8 |
| HVR37 | `datasheets/hvr2537.pdf`, document 30260, 14-Apr-2023, p. 1, 2 and 5 |
| CRHV | `datasheets/crhv.pdf`, document 68002, 12-Nov-2024, p. 1 to 3 |
| Status | no series is marked not recommended in these datasheets. Mouser, 2026-12-26, one part per series: VR37000003303JA100 135, HVR3700001003FR500 17,383, CRHV2512AF100MFKE5 56 in stock and 2,500 due 17 February 2027 |

## How it is generated

```sh
python parts/resistors/vishay/generate.py    # series.py builds the part numbers
python parts/resistors/vishay/make_models.py    # needs cadquery-ocp
```

VR37 and HVR37 share one footprint (HVR37's body is 1 mm longer before the lacquer, both 12 mm with it).

## Check before use

- **Values are generated, not stocked.** Most combinations are made to order; check stock before designing one in.
- **CRHV values:** Vishay makes any value in range. E24 was chosen here; 0.5 %, 2 %, 10 % and 20 % are left out.
- **CRHV TCR code K (100 ppm/K):** Vishay notes it is not offered for all values.
- **CRHV land pattern:** Vishay gives none. Pads 1.5 long, 0.2 wider than the body, gap equal to the bare
  ceramic between the terminals (1.9 mm on 1206 up to 5.1 mm on 2510 and 2512).
- **VR25, VR68 and HVR25**, on the same sheets, are not included.
- **No silkscreen** between pads: they carry kilovolts. Keep copper and vias from between them too.
- **3D models** drawn from the dimensions; the axial one has no colour bands.
