# Abracon oscillators

663 orderable part numbers: quartz and MEMS with CMOS output, ClearClock with differential outputs.

| Series | What it is | Size | Frequencies in the library | Parts |
|---|---|---|---|---|
| ASE | CMOS, 3.3 V | 3.2 x 2.5 mm | 1.8432 to 100 MHz | 58 |
| ASD, ASD1, ASD2, ASD3 | CMOS, 3.3 / 3.0 / 2.5 / 1.8 V | 2.5 x 2.0 mm | 3.6864 to 50 MHz | 34 |
| ASDMB | MEMS, CMOS, 1.8 to 3.3 V | 2.5 x 2.0 mm | 1.544 to 150 MHz | 95 |
| ASEMB | MEMS, CMOS, 1.8 to 3.3 V | 3.2 x 2.5 mm | 1.8432 to 150 MHz | 185 |
| ASFLMB | MEMS, CMOS, 1.8 to 3.3 V | 5.0 x 3.2 mm | 1.8432 to 150 MHz | 107 |
| AK1B | ClearClock, fundamental | 2.0 x 1.6 mm | 100 and 156.25 MHz | 4 |
| AK2, AK2A | ClearClock, 3rd overtone | 2.5 x 2.0 mm | 100 to 200 MHz | 18 |
| AX3, AK3A | ClearClock, 3rd overtone | 3.2 x 2.5 mm | 100 to 212.5 MHz | 69 |
| AK5 | ClearClock, 3rd overtone | 5.0 x 3.2 mm | 100 to 200 MHz | 14 |
| AK7 | ClearClock, 3rd overtone | 7.0 x 5.0 mm | 100 to 200 MHz | 15 |
| AX5 | ClearClock, PLL | 5.0 x 3.2 mm | 100 to 644.53125 MHz | 52 |
| AX7 | ClearClock, PLL | 7.0 x 5.0 mm | 74.175824 to 712.52 MHz | 12 |

ClearClock outputs are LVPECL, LVDS or HCSL. AX5V and AX7V (voltage controlled) are left out on purpose.

## What a part looks like

`AX3DAF1-156.2500T`: Spec `156.25MHz 3.3V LVDS`, with Frequency, Output, Supply voltage and range, Supply current max,
Stability, Operating temperature, Phase jitter, Duty cycle, Enable, Technology, Size, Pinout, Packing and the
datasheet link as fields. `Pinout` lists every pin and is what the parts search compares.

| Base symbol | Pins | Used for |
|---|---|---|
| `X_Abracon` | 1 EN, 2 GND, 3 OUT, 4 VDD | ASE, ASD, MEMS |
| `X_Abracon_Diff6_OE1`, `_OE2` | OE on pin 1 or 2, the other NC; 3 GND, 4 OUT+, 5 OUT-, 6 VDD | AK1B, AK2, AK2A, AK3A, AX3, AK5, AK7 |
| `X_Abracon_Diff8_OE1`, `_Low` | the same, and 7 and 8 NC; `_Low`: enable active low | AX5, AX7 |

VDD, enable and GND are on the left, from top to bottom, the outputs on the right. EN is the pin
Abracon calls Tri-State. **NC pins are hidden;** the Pinout field lists them.

### Part numbers

```
ASD3-25.000MHZ-L-C-S-T     supply (3 = 1.8 V), frequency, temperature, stability, duty cycle, packing
ASEMB-25.000MHZ-LY-40-T    frequency, temperature, stability, load in pF, packing
AX3DAF1-156.2500T          output (D = LVDS), supply (A = 3.3 V), stability, enable pin, frequency, packing
```

The codes are in `data/series.toml`. Distributors write ASE parts both as `-L-C-T` and `-LC-T`. Where both exist, the
library has the datasheet's spelling and the other one is in the keywords.

## Where the data comes from

| File | Source |
|---|---|
| `data/packages.toml` | Mechanical drawing and recommended land pattern of each datasheet |
| `data/series.toml` | Ratings and ordering codes of each datasheet, with revision and page |
| `data/parts/*.csv` | Part numbers in stock at distributors, from [Abracon's inventory search](https://dilp.netcomponents.com/abracon.html), 2026-12-23. For AX5 also the numbers printed in its datasheet (page 9), for AX7 the printed example |
| `data/left_out.csv` | Numbers from that search that were left out, and why |

The datasheet PDFs are not in the repository; `data/series.toml` has their addresses.

## How it is generated

```sh
python parts/oscillators/abracon/generate.py               # symbols, footprints
python parts/oscillators/abracon/make_models.py            # missing 3D models (needs cadquery-ocp)
python parts/oscillators/abracon/mark_models.py --mhz 12   # copies with OSCILLATOR / 12MHz on top
```

`mark_models.py` also takes part numbers (`--mpn`), a board (`--pcb`) and your own text
(`--text "PCIE CLK" 100MHz`). The library models stay blank, except for the parts listed in
`data/marked.csv`: each gets a footprint of its own, named with the frequency, whose model is marked (now
ASE-2.048MHZ-L-C-T). `make_models.py` builds it.

**Footprints:** pin 1 is bottom left, as in Abracon's top view. The pin 1 triangle sits outside the courtyard. AK2 and
AK2A share a footprint, and so do AX3 and AK3A: the drawings are the same.

**3D models** are drawn from the datasheet dimensions, at the maximum height Abracon allows. The lid is scaled off the drawing. There is no solder model:
the terminals are underneath.

## What was checked

- Land pattern, terminals and pin table of every package, by eye, against the drawings.
- All footprints pass `tools/check_footprints.py`.
- Production status, 2026-12-23, from one or two parts per series on DigiKey or Abracon's site. No discontinuation
  notice for a whole series was found.

  | Sample listed as active | No active listing found |
  |---|---|
  | ASE, ASD, ASD3, ASDMB, ASEMB, ASFLMB, AK2, AK3A, AK5, AK7, AX5 | ASD1, ASD2, AK1B, AK2A, AX3, AX7 |

- All symbols and footprints load in KiCad 7.0.11, as copies converted to its older file format. Not tried in KiCad 8 or 9.

## Check before use

- **ASE-2.048MHZ-L-C-T** was added by hand on 2026-12-24: 651 pieces in stock at DigiKey (read by the maintainer).
- **The part list is a snapshot of distributor stock,** not Abracon's full range, and some parts may be missing.
- **AX5 and AX7 numbers ending in `C` are left out.** They are most of the distributor stock, but Abracon's ordering
  code has no `C`, and DigiKey lists AX7DBF1-156.2500C as obsolete. Ask Abracon before designing in an AX7.
- **AK1B** is listed as "In Stock Soon" on Abracon's product page.
- **Heights are maximums,** in the 3D models and in the Size field. The nominal is 0.05 mm less on the MEMS parts and
  0.10 mm less on ClearClock. Abracon gives only the maximum for ASE and ASD.
- **The enable code differs:** "enable on pin 2" is `2` on AK2 but `3` on AK2A, AK3A, AX3, AK5 and AK7.
- **AX5 and AX7, pins 7 and 8:** factory use, don't connect them. Abracon doesn't require them to be soldered.
- **Supply current** of the ClearClock parts is given by Abracon at one supply voltage and frequency only, which the
  field names. MEMS currents are without load.
- **Phase jitter** is only filled in where the datasheet has a value for that output, supply and frequency.
- **AK3A bypass capacitor:** the datasheet says "between pin 2 and pin 4", which are NC or enable, and an output.
  Supply and ground are pins 6 and 3.
- **AK3APAF1-212.2500T** is listed like this by a distributor; Abracon's standard frequency is 212.5 MHz.
