# TI eFuse

| Part number | What it does | Package |
|---|---|---|
| TPS25921LD | 4.5 to 18 V eFuse, limit set 0.4 to 1.6 A, undervoltage and overvoltage lockout, latches off | SOIC-8 |

## What a part looks like

`TPS25921LD` from `TI_eFuse`: supply and lockout inputs on the left, output, fault and settings on the right.

## Where the data comes from

| What | Source |
|---|---|
| Pins, limits | `datasheets/slvsce1c.pdf`, SLVSCE1C, November 2015, p. 3 and 4 |
| Outline, land pattern | drawing D0008A 4214825/C in the same file, p. 37 and 38 |
| Status | the file's package addendum of 10 November 2025: active. Mouser, 2026-12-26: 10,695 in stock |

## How it is generated

```sh
python parts/efuse/ti/generate.py
python parts/efuse/ti/make_models.py    # needs cadquery-ocp
```

Shared with the other IC libraries: `common/ic.py`.

## Check before use

- **TPS25921A** retries by itself and is not in this library.
- **3D model drawn from the outline**, not TI's own.
