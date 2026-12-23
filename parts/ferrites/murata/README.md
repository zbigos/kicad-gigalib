# Murata high-current ferrite beads

140 chip ferrite beads for power lines: every part "In Production" in the nine series of
Murata's chart [Lineup of Ferrite Beads That Support Large Currents up to 20A](https://www.murata.com/en-global/products/emc/emifil/overview/lineup/bl),
plus the 1806 series BLM41PG, December 2026.

| Series | Size | Impedance at 100 MHz | Rated current | Parts |
|---|---|---|---|---|
| BLM15PX | 0402 | 23 to 600 Ω | 3 to 0.9 A | 37 |
| BLM18SP | 0603 | 30 to 1000 Ω | 6 to 1.2 A | 15 |
| BLM18SN | 0603 | 22 Ω | 8 A | 3 |
| BLM21SP | 0805 | 70 to 1000 Ω | 6 to 1.6 A | 28 |
| BLM21SN | 0805 | 30 Ω | 8.5 A | 3 |
| BLM31KN | 1206 | 120 to 1000 Ω | 6 to 1.4 A | 24 |
| BLM31SN | 1206 | 50 Ω | 12 A | 4 |
| BLM41PG | 1806 | 60 to 1000 Ω | 6 to 1.5 A | 15 |
| BLE32PN | 1210 | 26 and 30 Ω | 10 A | 6 |
| BLE32SN | 1210 | 12 Ω | 20 A | 5 |

## What a part looks like

`BLM21SP111SN1D` from `Murata_FerriteBeads`:

| Field | Value |
|---|---|
| Spec (visible) | 110Ohm 5A |
| Impedance, Tolerance | 110Ohm at 100 MHz, ±25% |
| Impedance min | only on the 60 and 75 Ω BLM41PG, instead of a tolerance |
| Rated current | 5 A, up to 85 °C ambient |
| Rated current 125C | 3.3 A |
| Rated current 150C | only on 150 °C parts |
| DCR max | 13 mOhm (initial value) |
| Size | 0805 (2x1.25x0.85 mm) |
| Series, Applications | BLM21SP (consumer and industrial), Murata's list of allowed uses |
| AEC-Q200 | `yes` where Murata states it, otherwise absent |
| Datasheet | Murata's reference specification (PDF) |

### Part numbers

```
BLM   21    SP      111        S            N      1         D
type  size  series  impedance  performance  grade  circuits  packaging
```

| Letter | Meaning |
|---|---|
| Performance | `S` standard, `T` thin body, `B` up to 150 °C |
| Grade | `N` consumer and industrial, `Z` automotive infotainment, `H` automotive powertrain and safety |
| Packaging | 180 mm reel: `D` paper tape, `L` embossed tape |

## Where the data comes from

| File | Source |
|---|---|
| `data/parts/<series>.csv` | Murata's product search, the "Get CSV" export. `fetch_parts.py` downloads it again. |
| `data/packages.toml` | Body, electrodes and reflow land, read from the reference specifications. The file names document and page. |
| `data/series.toml` | Package, packaging letter and reference specification of each series and grade. |
| `datasheets/` | All 30 reference specifications, one per series and grade, downloaded 2026-12-23. |

## How it is generated

```sh
python parts/ferrites/murata/fetch_parts.py     # optional: refresh the part lists from Murata
python parts/ferrites/murata/generate.py        # symbols, footprints
python parts/ferrites/murata/make_models.py     # missing 3D models (needs cadquery-ocp)
```

**Footprints**: one per case size and thickness, `FB_Murata_<inch>_<metric>Metric_T<thickness>`.
The copper is Murata's reflow land and depends only on the size; the thickness changes the 3D
model. Silkscreen is only drawn between the pads: a box from 0805 up, a solid 0.3 mm bar on 0603
(the gap is too narrow for an open box), nothing on 0402.

**3D models** are drawn from the datasheet dimensions, not supplied by Murata: grey ferrite
body, tin end caps, no marking (the real parts have none). A second model adds the solder
fillets.

## What was checked

- All 140 part numbers, with their packaging letter, are printed in the reference specifications.
- Impedance, tolerance, rated currents and DC resistance of all 140 symbols match those documents.
- The consumer and automotive documents of each series give the same body and the same land.
- Production status: Murata's product search flags parts as NRND, To Be Discontinued or
  Discontinued. None of the parts in these ten series has such a flag.
- All 10 footprints pass `tools/check_footprints.py`.
- Nothing has been opened in KiCad itself yet, or compared with distributor stock.

## Check before use

- **Copper width.** Murata gives the rated current together with a minimum width of the copper
  pattern on both sides, much wider than the pads. The footprint has only the pads, so draw the
  copper yourself:

  | Series | Rated current | 18 μm | 35 μm | 70 μm |
  |---|---|---|---|---|
  | BLM15PX | up to 1.5 A | 0.5 mm | 0.5 mm | 0.5 mm |
  | BLM15PX | up to 2.2 A | 1.2 mm | 0.7 mm | 0.5 mm |
  | BLM15PX | up to 3 A | 2.4 mm | 1.2 mm | 0.5 mm |
  | BLM18SP | 1.2 to 6 A | | 6.4 mm | |
  | BLM18SN | 8 A | | 6.4 mm | 3.3 mm |
  | BLM21SP, BLM21SN | all | | 6.8 mm | 3.4 mm |
  | BLM31KN | 2 A | 1.8 mm | 1.8 mm | 1.8 mm |
  | BLM31KN | 2.5 to 2.9 A | 2.4 mm | 1.8 mm | 1.8 mm |
  | BLM31KN | 4 to 6 A | 6.4 mm | 3.3 mm | 1.8 mm |
  | BLM31SN | 12 A | | 9.8 mm | 4.9 mm |
  | BLM41PG | 1.5 to 2 A | 1.2 mm | 1.2 mm | 1.2 mm |
  | BLM41PG | 3.5 A | 2.4 mm | 1.2 mm | 1.2 mm |
  | BLM41PG | 6 A | 6.4 mm | 3.3 mm | 1.65 mm |
  | BLE32PN | 10 A | | 4 mm to 85 °C, 8 mm to 125 °C | |

  Blank: Murata gives no value. **BLE32SN (20 A) is specified only with 38 mm of 210 μm copper.**
- **Current falls with temperature.** Between 85 and 125 °C the limit drops to the "125C" value.
  Parts for 150 °C carry only 10 mA there.
- **BLM31KN...BH1L:** Murata rates these at 125 and 150 °C only, so "Rated current" repeats the
  125 °C value. The SN, SZ and SH versions of the same bead allow more up to 85 °C.
- **BLM41PG 60 and 75 Ω have a wide spread:** Murata guarantees only 30 and 45 Ω.
- **DC bias is not included.** Impedance is measured without DC current and drops as the current
  rises. Look at Murata's curves (SimSurfing).
- **Reflow only:** BLM15 and BLM31KN. The others may be flow soldered, but Murata gives a
  different land for that on BLM18, BLM21 and BLM31SN.
