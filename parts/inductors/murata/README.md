# Murata LQH inductors

1038 wire wound chip inductors: every LQH part that Murata lists as "In Production", December 2026.
Left out: 268 LQH parts marked "Discontinued".

| Family | Size | Coil | Inductance | Current | Parts |
|---|---|---|---|---|---|
| LQH2MC | 0806 | open | 1 to 82 uH | 0.6 to 0.09 A | 31 |
| LQH2MP | 0806 | shielded | 0.33 to 82 uH | 1.13 to 0.15 A | 30 |
| LQH2HN | 1008 | open | 0.56 to 100 uH | 0.6 to 0.05 A | 28 |
| LQH2HP | 1008 | shielded | 0.47 to 100 uH | 2.75 to 0.15 A | 65 |
| LQH32C, LQH32D | 1210 | open | 0.15 to 560 uH | 1.45 to 0.06 A | 106 |
| LQH32M, LQH32N | 1210 | open, tighter tolerance | 1 to 560 uH | 0.78 to 0.04 A | 127 |
| LQH32P | 1210 | shielded | 0.47 to 120 uH | 2.9 to 0.17 A | 93 |
| LQH3NP | 1212 | shielded | 0.68 to 100 uH | 2.7 to 0.26 A | 63 |
| LQH43C | 1812 | open | 0.56 to 470 uH | 2.95 to 0.09 A | 26 |
| LQH43M, LQH43N | 1812 | open, tighter tolerance | 1 to 2400 uH | 1.3 to 0.025 A | 259 |
| LQH43P | 1812 | shielded | 1 to 220 uH | 3.3 to 0.22 A | 48 |
| LQH44N | 1515 | open, 4.3 mm high | 0.51 to 470 uH | 4.5 to 0.15 A | 20 |
| LQH44P | 1515 | shielded | 1 to 220 uH | 3.2 to 0.28 A | 28 |
| LQH5BP | 2020 | shielded | 0.47 to 150 uH | 4.6 to 0.55 A | 65 |
| LQH55D | 2220 | open | 0.12 to 10000 uH | 6 to 0.05 A | 25 |
| LQH66S | 2525 | shielded (ferrite cup) | 0.27 to 10000 uH | 6 to 0.05 A | 24 |

Current is the lower of Isat and Iheat. Nothing in the family is smaller than 0806.

## What a part looks like

`LQH32PN100MN0L` from `Murata_Inductors`:

| Field | Value |
|---|---|
| Spec (visible) | 10uH 0.7A, the lower of Isat and Iheat |
| Inductance, Tolerance | 10uH, ±20% |
| Isat, Iheat | 0.75 A, 0.7 A |
| Current limits | what the two currents stand for: 30% inductance change and 40 C rise |
| Iheat 105C, Iheat 125C | at that ambient temperature, only where Murata gives it |
| DCR typ, DCR max | 380 and 456 mOhm; some series only have a maximum |
| SRF, Q min | minimum self-resonant frequency; Q only on general-purpose and RF series |
| Shield | `none`, `magnetic resin` or `ferrite core` |
| Case, Size | 1210, 3.2x2.5x1.55 mm |
| Series, Applications | with the grade, and Murata's list of allowed uses |
| AEC-Q200 | `yes` where Murata states it, otherwise absent |
| Datasheet | Murata's reference specification (PDF) |

Part numbers end in `L`, the 180 mm reel. The parts have no polarity, so there is no pin 1 mark.

## Where the data comes from

| File | Source |
|---|---|
| `data/parts/LQH.csv` | Murata's product search, the "Get CSV" export. `fetch_parts.py` downloads it again. |
| `data/packages.toml` | Bodies and reflow lands, read from the reference specifications. Names the documents. |
| `data/series.toml` | Package and reference specification of each series, and the limits behind the rated current. |
| `datasheets/` | All 58 reference specifications, downloaded 2026-12-24. |

## How it is generated

```sh
python parts/inductors/murata/fetch_parts.py     # optional: refresh the part list from Murata
python parts/inductors/murata/generate.py        # symbols, footprints
python parts/inductors/murata/make_models.py     # missing 3D models (needs cadquery-ocp)
```

**Footprints**: `L_Murata_<family>_<inch size>_T<thickness>`. The copper is Murata's reflow land.
LQH32 (open) and LQH43 have T-shaped pads, on LQH43N and LQH43PH with cut corners, and LQH44P has
trapezoids. LQH2HPH and LQH43PH have their own footprint because Murata gives them another land
than their sister series.

**3D models** are drawn from the datasheet dimensions; Murata supplies none. A ferrite drum core with a
copper wire wound round its post; both ends run down notches in the lower flange into slots in the tin
electrodes, as in Murata's drawings. On shielded parts the winding is under dark resin (LQH66S: under a
ferrite cup) and only the wire ends show. Wire thickness and number of turns are the same for a whole
size, not those of one inductance; flange heights are approximate; the marking on LQH3NP is left out.
No solder models.

## What was checked

- Inductance, tolerance, DC resistance, SRF, Q and currents of all 1038 symbols match the rating
  tables in the reference specifications.
- All 23 footprints pass `tools/check_footprints.py`.
- KiCad 10 opens the symbol library and all 23 footprints. Nothing was compared with distributor stock.

## Check before use

- **Isat does not mean the same everywhere.** Shielded parts: 30 % inductance change. LQH32 and LQH43
  open parts: 10 % (LQH43C with `33`: 20 %). LQH44N: 30 %. LQH55D and LQH66S: 40 %. See `Current limits`.
- **Open parts have one rated current** that meets both limits. It is in both Isat and Iheat, so the
  real saturation current may be higher.
- **LQH2HN has no Isat:** Murata only limits its temperature rise.
- **Operating temperature is Murata's catalogue value.** On many shielded parts it includes the part's own heating: LQH32PN
  says -40 to 125 C, but only up to 85 C ambient. The reference specification has both.
- **T-shaped pads reach far out** (5.5 mm on a 3.2 mm part). The neck is Murata's land up to the edge
  of the solder resist; it gets paste too, as Murata gives no stencil.
- **LQH32NH...X23L05 and L10:** the tolerance is the typical spread inside one lot. Murata gives no
  absolute tolerance.
