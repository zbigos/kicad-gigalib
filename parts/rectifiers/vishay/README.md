# Vishay ultrafast rectifier

7 parts, 1 A, SMA (DO-214AC), one footprint. Commercial grade, E3 finish, 7 inch reel.

| Part numbers | Voltage | trr max | Vf max |
|---|---|---|---|
| US1A-, US1B-, US1D-, US1G-E3/61T | 50, 100, 200, 400 V | 50 ns | 1.0 V |
| US1J-, US1K-, US1M-E3/61T | 600, 800, 1000 V | 75 ns | 1.7 V |

## What a part looks like

`US1M-E3/61T` from `Vishay_Rectifier`: cathode (pin 1) on the left.

## Where the data comes from

| What | Source |
|---|---|
| Ratings | `datasheets/us1.pdf`, document 88768, 12-Aug-2022, p. 1 and 2 |
| Outline, mounting pads | the same file, p. 4 |
| Status | US1M on Mouser, stored copy of 2026-10-30: active, 19,861 in stock. The other voltages were not checked one by one |

## How it is generated

```sh
python parts/rectifiers/vishay/generate.py
python parts/rectifiers/vishay/make_models.py    # needs cadquery-ocp
```

Data in `data/us1.toml`. The halogen-free (M3), 13 inch reel and automotive (HE3, HM3) codes are not included.

## Check before use

- **3D model** drawn from the outline, not Vishay's own.
