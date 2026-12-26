# Vishay ultrafast rectifier

| Part number | Rating | trr | Package |
|---|---|---|---|
| US1M-E3/61T | 1000 V, 1 A | 75 ns max | SMA (DO-214AC) |

## What a part looks like

`US1M-E3/61T` from `Vishay_Rectifier`: cathode (pin 1) on the left.

## Where the data comes from

| What | Source |
|---|---|
| Ratings | `datasheets/us1.pdf`, document 88768, 12-Aug-2022, p. 1 and 2 |
| Outline, mounting pads | the same file, p. 4 |
| Status | Mouser, stored copy of 2026-10-30: active, 19,861 in stock |

## How it is generated

```sh
python parts/rectifiers/vishay/generate.py
python parts/rectifiers/vishay/make_models.py    # needs cadquery-ocp
```

Data in `data/us1.toml`.

## Check before use

- **3D model** drawn from the outline, not Vishay's own.
