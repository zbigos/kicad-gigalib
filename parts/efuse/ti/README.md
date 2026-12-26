# TI eFuse

4 parts: both TPS25921 versions, tube and reel. 4.5 to 18 V, limit set 0.4 to 1.6 A, undervoltage and
overvoltage lockout, SOIC-8.

| Part number | After a thermal fault | Packing |
|---|---|---|
| TPS25921AD, TPS25921ADR | retries by itself | tube 75, reel 2500 |
| TPS25921LD, TPS25921LDR | latches off | tube 75, reel 2500 |

## What a part looks like

`TPS25921LD` from `TI_eFuse`: supply and lockout inputs on the left, output, fault and settings on the right.

## Where the data comes from

| What | Source |
|---|---|
| Pins, limits | `datasheets/slvsce1c.pdf`, SLVSCE1C, November 2015, p. 3 and 4 |
| Outline, land pattern | drawing D0008A 4214825/C in the same file, p. 37 and 38 |
| Status | the file's package addendum of 10 November 2025: all four active. Mouser, 2026-12-26: TPS25921LD 10,695 in stock |

## How it is generated

```sh
python parts/efuse/ti/generate.py
python parts/efuse/ti/make_models.py    # needs cadquery-ocp
```

Shared with the other IC libraries: `common/ic.py`.

## Check before use

- **3D model drawn from the outline**, not TI's own.
