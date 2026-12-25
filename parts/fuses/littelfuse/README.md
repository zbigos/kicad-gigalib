# Littelfuse resettable fuses

136 PTC fuses of seven surface-mount series, from 0.01 to 7 A hold, 6 to 90 V.

| Series | Parts |
|---|---|
| 0603L | 10 |
| 0805L | 12 |
| 1206L | 25 |
| 1210L | 20 |
| 1812L | 31 |
| 2016L | 11 |
| 2920L | 27 |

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
| AEC-Q200 | `yes` on 1812L075/24, 1812L150/24, 1206L020 and 0805L050 |

## Where the data comes from

| File | Source |
|---|---|
| `datasheets/<series>.pdf` | Littelfuse series datasheets |
| `data/parts/<series>.csv` | Ratings, body size and ordering numbers |
| `data/packages.toml` | Land patterns and terminals |
| `data/series.toml` | Temperature range, datasheet links, AEC-Q200 parts, parts left out |

The 2016L thickness was read off the drawing page by eye, because its table cells are merged.

## How it is generated

```sh
python parts/fuses/littelfuse/generate.py        # symbols, footprints
python parts/fuses/littelfuse/make_models.py     # missing 3D models (needs cadquery-ocp)
```

**Footprints**: one per series, trip current and thickness, `F_Littelfuse_<series>_T<thickness>_<trip>A`.
The copper is the same across a series; only the 3D model differs.

**3D models** are drawn from the datasheet's mid dimensions, not supplied by Littelfuse: grey body with a green top, tin
terminals with half-round notches. They carry the **trip current**, not the real part's LF code. There are no
solder models.

## Check before use

- **Pick by hold current.** The number on the 3D model is the trip current; the part carries the hold current
  or more without tripping at 20 °C.
- **Both fall with temperature.** See the rerating table in the series datasheet.
- **1812L200/16 is left out:** its Littelfuse page says "Inactive Part" although the datasheet lists it.
  The other parts' status pages were not checked.
- **Land pattern:** the datasheet's middle dimension is read as the gap between the pads.
- **AEC-Q200 on 0805L050:** the datasheet calls it the typical rating representing the whole series.
- **Datasheet links:** only the 1812L one is a PDF link. The other product page links have not been opened.
- **2920L notch depth** (0.6 mm) is a chosen value; the drawing allows 0.25 to 2.0 mm.
- Nothing has been compared with distributor stock.
