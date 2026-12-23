# Panasonic ERJ chip resistors

14,230 thick film chip resistors: every standard value of the ERJ families below.

| Family | Series | Sizes | Parts | Datasheet |
|---|---|---|---|---|
| General purpose, 5 %, and 0 Ω jumpers | XG, 1G, 2G, 3G, 6G, 8G, 14, 12, 12Z, 1T | 01005 to 2512 | 1,822 | `AOA0000C301` |
| Precision, 0.5 % and 1 % | XG, 1G, 1R, 2R, 3R, 6R, 3E, 6E, 8E, 14, 12, 1T | 01005 to 2512 | 8,523 | `AOA0000C304` |
| Current sense / low resistance | LW, BW, CW, B, D, R, L | 0402 to 2512 | 2,257 | `AOA0000C313` |
| Wide terminal, high power | A1, B1, B2, B3 | 0508, 0612, 1020, 1225 | 1,628 | `AOA0000C325` |

## What a part looks like

`ERJ3EKF1002V` from `Panasonic_ERJ_0603`:

| Field | Value |
|---|---|
| Spec (visible) | 10k 1% 0.1W |
| Resistance, Tolerance | 10kOhm, 1% |
| Power | 0.1W, at 70 °C ambient unless the field says otherwise |
| TCR | ±100 ppm/K |
| Voltage | 75 V (limiting element voltage; absent where the datasheet rates by power only) |
| Case | 0603 (1608) |
| AEC-Q200 | Grade 0, Grade 1, or absent |
| Max current | jumpers only |
| Status | `NRFND` where Panasonic says "not recommended for new design" |

There is one symbol library per case size: `symbols/Panasonic_ERJ_<case>.kicad_sym`. The
symbol is the rectangular (IEC) resistor.

## Where the data comes from

| File | Source |
|---|---|
| `data/erj_series.toml` | Per series: part-number pattern, tolerances, value range, E-series, power, voltage, TCR, AEC-Q200. Read from the four datasheets above; revisions are in the file header. |
| `data/erj_packages.toml` | Per case: body and terminal dimensions (same datasheets) and land pattern (`AOA0000C90`, page 5). |
| `datasheets/` | Those five documents, as downloaded on 2026-12-17. |

There is no part list to download. `generate.py` builds the part numbers instead: it
takes every E24 or E96 value in a series' range, or an explicit list, and encodes it
by Panasonic's rules.

### Part numbers

```
ERJ3EK   F          1002        V
series   tolerance  resistance  packaging
```

| Families | Resistance code | Example |
|---|---|---|
| General purpose | 3 characters | `103` = 10 kΩ, `4R7` = 4.7 Ω |
| Precision | 4 characters | `1002` = 10 kΩ, `97R6` = 97.6 Ω |
| LW, BW, CW | `R` + mΩ | `R005` = 5 mΩ |
| ERJ-L | `M` = mΩ | `47M` = 47 mΩ, `10C` = 100 mΩ |
| B, D, R, wide terminal | 3 or 4 characters, plus a letter for the resistance range | `R10` = 0.1 Ω |

The packaging letter is the standard reel of each size. The full rules are in the
header of `data/erj_series.toml`.

## How it is generated

```sh
python parts/resistors/panasonic/generate.py       # symbols, footprints
python parts/resistors/panasonic/make_models.py    # missing 3D models (needs cadquery-ocp)
```

**Footprints**: one per case size and body variant, `R_Panasonic_ERJ-<case>[-<variant>]`.
Panasonic gives ranges for the land pattern; the midpoint is used. Wide terminal parts
have their terminals on the long sides, so they stand upright in the footprint. On small
chips the pads leave no room for silkscreen between them, so the lines run outside
the pads.

**3D models** are drawn from the datasheet dimensions, not supplied by Panasonic: white
substrate, dark coat, tin end caps, no value marking. A second model adds the solder
fillets.

## What was checked

- The resistance of 14,167 parts was decoded back from the part number and matches.
  The other 63 were not covered by that check; 11 of them are the 0 Ω jumpers.
- All 26 footprints pass `tools/check_footprints.py`.
- Nothing has been opened in KiCad itself yet, or compared with distributor stock.

## Check before use

- **3,717 parts are NRFND**: general purpose and precision parts in 1206 and larger.
  They are kept, with the `Status` field set and "NRFND" in the description.
- **The land patterns come from a 2012 document.** A newer one may exist.
- **LW and 0805 CW lands are borrowed** from the BW parts of the same size, because Panasonic's
  table has no row for them. This matters for current sensing.
- **LW and CW automotive use:** the table says AEC-Q200 Grade 1, but a note says to
  contact Panasonic for automotive use.
- **Packaging letter of precision parts in 1210 and larger** was read from the general
  purpose datasheet.
- **ERJ-L** lists only Panasonic's standard values. Others exist in 1 mΩ steps to order.
- **ERJ-B2 and B3 power** has two ratings, by ambient and by terminal temperature. See the notes in
  `data/erj_series.toml` before relying on either.
- Other notes are marked `# CHECK:` in `data/`.
