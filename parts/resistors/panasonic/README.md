# Panasonic ERJ chip resistors

18,213 thick film chip resistors: every standard value of the ERJ families below.

**General purpose and precision parts stop at 0805.** Panasonic marks the larger ones
(1206 to 2512) "not recommended for new design", so they are left out. In 1206 and up
you'll find only anti-sulfur, current sense and wide terminal parts.

| Family | Series | Sizes | Parts | Datasheet |
|---|---|---|---|---|
| General purpose, 5 %, and 0 Ω jumpers | XG, 1G, 2G, 3G, 6G | 01005 to 0805 | 996 | `AOA0000C301` |
| Precision, 0.5 % and 1 % | XG, 1G, 1R, 2R, 3R, 6R, 3E, 6E | 01005 to 0805 | 5,632 | `AOA0000C304` |
| Anti-sulfur, 0.5 %, 1 %, 5 % and 0 Ω jumpers | U08, U14, U12, U1D, U1T | 1206 to 2512 | 7,700 | `AOA0000C334` |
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

There is one symbol library per case size: `symbols/Panasonic_ERJ_<case>.kicad_sym`. The
symbol is the rectangular (IEC) resistor.

## Where the data comes from

| File | Source |
|---|---|
| `data/erj_series.toml` | Per series: part-number pattern, tolerances, value range, E-series, power, voltage, TCR, AEC-Q200. Read from the five datasheets above; revisions are in the file header. |
| `data/erj_packages.toml` | Per case: body and terminal dimensions (same datasheets) and land pattern (`AOA0000C90`, page 5). |
| `datasheets/` | Those six documents, as downloaded on 2026-12-17 (`AOA0000C334`: 2026-12-23). |

There is no part list to download. `generate.py` builds the part numbers instead: it
takes every E24 or E96 value in a series' range, or an explicit list, and encodes it
by Panasonic's rules. Series marked `nrfnd = true` in `data/erj_series.toml` are skipped;
their data stays there as a record.

### Part numbers

```
ERJ3EK   F          1002        V
series   tolerance  resistance  packaging
```

| Families | Resistance code | Example |
|---|---|---|
| General purpose | 3 characters | `103` = 10 kΩ, `4R7` = 4.7 Ω |
| Precision | 4 characters | `1002` = 10 kΩ, `97R6` = 97.6 Ω |
| Anti-sulfur | 3 characters at 5 %, 4 at 1 % and 0.5 % | `103`, `1002` |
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
have their terminals on the long sides, so they stand upright in the footprint. Silkscreen
is only drawn between the pads: a box from 0805 up, a solid bar on 0603 and 0612, nothing on
0402 and smaller or where the gap is too narrow (0508, 1020, 1225).

**3D models** are drawn from the datasheet dimensions, not supplied by Panasonic: white
substrate, dark coat, tin end caps, no value marking. A second model adds the solder
fillets.

## Value markings

The library models are blank. `mark_models.py` makes copies with the resistance printed
on top (`105`, `1002`, `100mR`), only for the parts you use (needs cadquery-ocp 8):

```sh
python parts/resistors/panasonic/mark_models.py --mpn ERJ6ENF1002V ERJ8BSFR10V
    # -> marked/<MPN>.step  (marked/ in the current folder; --out to change)

python parts/resistors/panasonic/mark_models.py --pcb board.kicad_pcb
    # -> <board folder>/3dmodels/marked/<MPN>.step, and points the footprints at them
```

Close the board in KiCad before using `--pcb`. The old board is kept as `board.kicad_pcb.bak`.
Run it again after changing parts. It keeps model files that already exist; delete
`3dmodels/marked/` to rebuild them.

Not marked, as on the real parts: general purpose up to 0402, precision up to 0603, current
sense 0402 and all LW, BW and CW (`marking = false` in `data/erj_series.toml`). Jumpers of the
other sizes (`ERJ3GEY0R00V`, `ERJ6GEY0R00V` and the ERJ-U ones) are left blank too, because
the datasheets don't say what is printed on them.

Parts of 1 Ω and up carry the resistance code from the part number. Below 1 Ω the text is in
milliohms (`100mR` where the real part says `R10`). The lettering is Minecraft's default font,
built into the script.

## What was checked

- The resistance of 10,455 parts was decoded back from the part number and matches.
  The other 58 were not covered by that check; 6 of them are the 0 Ω jumpers.
- All 7,700 anti-sulfur parts were also decoded back from the part number (value, tolerance, size,
  packaging letter) and compared with the symbol's power, voltage, footprint and AEC-Q200 fields.
- Anti-sulfur production status: Panasonic's catalog `DMM0000COL9` (2026.12) does not mark
  ERJ-U08 to U1T as not recommended for new design.
- All 26 footprints pass `tools/check_footprints.py`.
- Nothing has been opened in KiCad itself yet, or compared with distributor stock.

## Check before use

- **The land patterns come from a 2012 document.** A newer one may exist.
- **LW and 0805 CW lands are borrowed** from the BW parts of the same size, because Panasonic's
  table has no row for them. This matters for current sensing.
- **LW and CW automotive use:** the table says AEC-Q200 Grade 1, but a note says to
  contact Panasonic for automotive use.
- **Anti-sulfur parts:** only ERJ-U08, U14, U12, U1D and U1T are included, not the smaller ERJ-U sizes
  or ERJ-S. Their lands are the general rectangular ones for the size.
- **ERJ-L** lists only Panasonic's standard values. Others exist in 1 mΩ steps to order.
- **ERJ-B2 and B3 power** has two ratings, by ambient and by terminal temperature. See the notes in
  `data/erj_series.toml` before relying on either.
- **Wide terminal markings:** the datasheet photo shows marked parts, but the text never says
  that all four sizes are marked.
- Other notes are marked `# CHECK:` in `data/`.
