# Abracon crystals

258 orderable part numbers.

| Series | Size (maximum height) | Frequencies in the library | Parts |
|---|---|---|---|
| ABM8 | 3.2 x 2.5 x 0.8 mm | 12 to 114.285 MHz | 199 |
| ABM81 | 3.2 x 2.5 x 0.7 mm | 12 and 27.12 MHz | 2 |
| ABM82 | 3.2 x 2.5 x 0.7 mm | 25 and 40 MHz | 2 |
| ABM10 | 2.5 x 2.0 x 0.7 mm | 16 to 48 MHz | 54 |
| ABM10-166 | 2.5 x 2.0 x 0.5 mm, own land pattern | 12 MHz | 1 |

ABM8-272-T3 (12 MHz, 10 pF, 50 Ω) has its own Abracon drawing and is included.

## What a part looks like

`ABM8-12.000MHZ-B2-T`: Spec `12MHz 18pF`, with Frequency, Load capacitance, ESR max, Tolerance, Stability,
Operating temperature, Mode, Shunt capacitance, Drive level, Aging, Size, Packing and the datasheet link as fields.
The symbol is drawn like KiCad's `Crystal_GND24_Small`: 1 and 3 are the crystal (left, right), 2 and 4 are ground
(top, bottom).

### Part numbers

```
ABM8  -  12.000MHZ  -  12              -  R40           -  B            1          U          -  T
series   frequency     load cap. in pF    ESR max in Ohm   temperature  tolerance  stability     packing
```

A field left out means the standard value: 18 pF, ±50 ppm, ±50 ppm, -10 to +60 °C on ABM8. ABM10 writes temperature
and stability as `D30` (-40 to +85 °C, ±30 ppm). The codes are in `data/series.toml`.

## Where the data comes from

| File | Source |
|---|---|
| `data/packages.toml` | Outline drawing and recommended land pattern of each datasheet |
| `data/series.toml` | Ratings and ordering codes of each datasheet, with the page |
| `data/parts/*.csv` | Part numbers in stock at distributors, from [Abracon's inventory search](https://dilp.netcomponents.com/abracon.html), 2026-12-23. `also`: other spelling of the same part |
| `data/left_out.csv` | Numbers from that search that were left out, and why |

The datasheet PDFs are not in the repository yet; `data/series.toml` has their addresses.

## How it is generated

```sh
python parts/crystals/abracon/generate.py               # symbols, footprints
python parts/crystals/abracon/make_models.py            # missing 3D models (needs cadquery-ocp)
python parts/crystals/abracon/mark_models.py --mhz 12   # copies with CRYSTAL / 12MHz on the lid
```

`mark_models.py` also takes part numbers (`--mpn`), a board (`--pcb`) and your own text
(`--text "CPU CLK" 12MHz`). The library models stay blank.

**Ratings** are decoded from the part number with the datasheet's ordering code. A number that doesn't fit the code
stops the script.

**Footprints:** pin 1 is bottom left, as in Abracon's top view. The pin 1 triangle sits outside the courtyard.

**3D models** are drawn from the datasheet dimensions, at the maximum height Abracon allows. The
lid is scaled off the drawing. There is no solder model: the terminals are underneath.

## What was checked

- Land pattern, terminals and pin numbers of every package, by eye, against the drawings.
- All footprints pass `tools/check_footprints.py`.
- Production status: no discontinuation notice found for ABM8 or ABM10. DigiKey lists ABM8-16.000MHZ-B2-T and
  ABM10-24.576MHZ-E20-T as active, Abracon lists ABM10-16.000MHZ-E20-T as active. The other parts were not looked up
  one by one.
- All symbols and footprints load in KiCad 7.0.11, as copies converted to its older file format. Not tried in KiCad 8 or 9.

## Check before use

- **The part list is a snapshot of distributor stock,** not Abracon's full range, and some parts may be missing.
- **Heights are maximums,** in the 3D models and in the Size field. Nominal: ABM81 0.65 mm, ABM82 0.60 mm, ABM10
  0.50 mm. Abracon gives only the maximum for ABM8 and ABM10-166.
- **ABM10-166 needs its own footprint.** Its land is larger than that of the other ABM10.
- **From 64 MHz up ABM8 is a 3rd overtone crystal** and needs an oscillator circuit made for that. See the Mode field.
- **Chamfered pad:** it can be on pin 1, 2, 3 or 4, depending on the series and lot. It doesn't mark pin 1.
