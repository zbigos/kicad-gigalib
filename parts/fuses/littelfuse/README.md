# Littelfuse resettable fuses

31 PTC fuses of the 1812L series, from 0.1 A hold / 0.3 A trip to 3 A hold / 5 A trip, 6 to 60 V.

## What a part looks like

`1812L150/24MR` from `Littelfuse_Fuses`:

| Field | Value |
|---|---|
| Spec (visible) | 1.5A/3A 24V (hold / trip, voltage) |
| Hold, Trip current | 1.5 A, 3 A at 20 °C in still air |
| Voltage, Fault current max | 24 V, 20 A |
| Time to trip max | 1.5 s at 8 A |
| Resistance min, max | 0.04 Ohm, 0.12 Ohm (max is after tripping or reflow) |
| Marking | what the real part carries: LF150 24 |
| AEC-Q200 | `yes` on 1812L075/24 and 1812L150/24 |

## Where the data comes from

| File | Source |
|---|---|
| `datasheets/1812L.pdf` | Littelfuse 1812L datasheet, revised 06/10/24 |
| `data/parts/1812L.csv` | Ratings (p. 2), body size (p. 6) and ordering numbers (p. 7) |
| `data/packages.toml` | Land pattern and terminals (p. 6) |
| `data/series.toml` | Temperature range, AEC-Q200 parts, parts left out |

## How it is generated

```sh
python parts/fuses/littelfuse/generate.py        # symbols, footprints
python parts/fuses/littelfuse/make_models.py     # missing 3D models (needs cadquery-ocp)
```

**Footprints**: one per trip current and thickness, `F_Littelfuse_1812L_T<thickness>_<trip>A`. The copper is
the same on all of them; only the 3D model differs.

**3D models** are drawn from the datasheet's mid dimensions, not supplied by Littelfuse: grey body with a green top, tin
terminals with half-round notches. They carry the **trip current**, not the real part's LF code. There are no
solder models.

## Check before use

- **Pick by hold current.** The number on the 3D model is the trip current; the part carries the hold current
  or more without tripping at 20 °C.
- **Both fall with temperature.** See the rerating table on p. 3 of the datasheet.
- **1812L200/16 is left out:** its Littelfuse page says "Inactive Part" although the datasheet lists it.
  The other parts' status pages were not checked.
- **Land pattern:** 3.45 mm is the gap between the pads, as the drawing dimensions it.
- Nothing has been compared with distributor stock.
