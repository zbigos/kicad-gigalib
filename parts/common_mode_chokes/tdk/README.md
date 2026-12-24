# TDK ACM common mode chokes for power lines

18 chokes, all that are in TDK's ACM power line catalogues.

| Series | Size | Impedance at 100 MHz | Rated current | Parts |
|---|---|---|---|---|
| ACM4520 | 4.7 x 4.5 mm | 230 to 1400 Ω | 3 to 1.7 A (60 °C) | 4 |
| ACM55V | 5.5 x 5.5 mm | 700 Ω | 4.7 A | 1 |
| ACM7060, ACM70V | 7 x 6 mm | 300 and 700 Ω | 4 to 5.5 A | 3 |
| ACM9070, ACM90V | 9 x 7 mm | 700 and 1500 Ω | 5 to 8 A | 3 |
| ACM1211, ACM12V | 12 x 11 mm | 350 to 1700 Ω | 6 to 16 A | 6 |
| ACM1513 | 15 x 13 mm | 550 Ω | 10 A | 1 |

The `V` series are automotive (AEC-Q200, -40 to 125 °C); the others go up to 85 °C.

## What a part looks like

`ACM7060-701-2PL-TL01` from `TDK_Chokes`: visible `Spec` is `700Ohm 4A`. `Impedance` is typical,
`Impedance min` guaranteed. `Rated current at` says for which ambient temperature the current holds;
`Rated current 85C`, `105C` and `125C` are there where TDK gives them. `DCR max` is for one line.
Windings are 1-4 and 2-3; the parts have no polarity, so there is no pin 1 mark.

## Where the data comes from

`data/chokes.csv` and `data/packages.toml`, read off the ten catalogues in `datasheets/`, downloaded 2026-12-24.
The `doc` column has the date of each.

## How it is generated

```sh
python parts/common_mode_chokes/tdk/generate.py       # symbols, footprints
python parts/common_mode_chokes/tdk/make_models.py    # missing 3D models (needs cadquery-ocp)
```

**3D models** are drawn after TDK's drawings: two wires side by side on one core, each led to a weld on its
own terminals (1 to 4, 2 to 3). Outer size and terminals are TDK's; number of turns, wire thickness and
inner sizes are approximate.

## Check before use

- **No leakage inductance.** The catalogues don't give it, nor the common mode inductance, so these fields are absent.
- **Isolation:** 50 or 80 V, only ACM12V-701-2PL-TL05 has 500 V.
- **ACM7060, ACM9070, ACM1211 and ACM1513:** TDK gives no ambient temperature for the rated current.
- **Production status** was not looked up part by part, only that TDK's catalogue page lists the series (December 2026).
