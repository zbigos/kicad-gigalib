# Würth common mode chokes for power lines

28 SMT chokes: every WE-CNSW and WE-SL type that Würth rates at 1 A or more.

| Series | Size | Rated current | Common mode | Leakage | Parts |
|---|---|---|---|---|---|
| WE-CNSW | 1812 | 1 to 2 A | 90 to 800 Ω at 100 MHz | not given | 3 |
| WE-SL | 12.4 x 10.2 mm | 2 and 2.7 A | 1100 and 1600 Ω peak | 63 and 86 nH | 2 |
| WE-SL2 | 9.2 x 6 mm | 1 to 1.6 A | 920 to 5500 Ω peak | 55 to 85 nH; `S` types 850 to 3150 nH | 8 |
| WE-SL5 | 8.7 x 10 mm | 1.8 to 3 A | 450 to 1800 Ω peak | 860 to 3000 nH | 4 |
| WE-SL5HC | 9.5 x 8.3 mm | 1.4 to 5 A | 500 to 2200 Ω at 100 MHz | 570 to 3500 nH | 4 |
| WE-SLSP | 5 x 5 mm | 1.3 to 6 A | 100 to 1800 Ω at 100 MHz | not given | 7 |

## What a part looks like

`744273501` from `Wurth_Chokes`: visible `Spec` is `500Ohm 5A`, or inductance and current (`10uH 1.6A`)
where Würth gives no impedance at 100 MHz.

| Field | Meaning |
|---|---|
| Impedance, Impedance 10MHz | common mode, at 100 and 10 MHz |
| Peak impedance | Würth's Zmax, with its frequency where given |
| Inductance | common mode, one winding |
| Leakage inductance | typical; what is left for differential mode |
| Rated current | for 40 °C temperature rise |
| DCR max | one winding |
| Winding | `bifilar` (wires side by side, little leakage) or `sectional` (apart, more leakage) |
| Pinout | the two ends of each winding, for example `1-4, 2-3` |

**The pin-outs differ between series.** The symbol draws every line straight through from left to right,
with the dotted ends at the left; the pin numbers are the ones of the datasheet.

## Where the data comes from

| File | Source |
|---|---|
| `data/chokes.csv` | Page 1 of each part's datasheet. The `doc` column has its revision and date. |
| `data/packages.toml` | Bodies, lands and windings from the same pages; `winding` from Würth's KiCad library. |
| `datasheets/` | All 28 datasheets, downloaded 2026-12-24. |

## How it is generated

```sh
python parts/common_mode_chokes/wurth/generate.py       # symbols, footprints
python parts/common_mode_chokes/wurth/make_models.py    # missing 3D models (needs git and cadquery-ocp)
```

**3D models** are Würth's own, from [their KiCad library](https://github.com/WurthElektronik/KiCad-Library),
**modified**: `fetch_models.py` downloads them, `make_models.py` removes the sample lettering ("Marking", "Z-Code"),
adds a pin 1 dot to WE-SL5 HC and paints the terminals of WE-SL2 and WE-SL5 HC silver (the originals have
them in the body colour). Würth's licence allows modified models if they are marked as such and
credit Würth Elektronik eiSos; hence `_modified` in the file names and the
[notice](3dmodels/Wurth_Chokes.3dshapes/NOTICE.md) next to them. The untouched originals are not committed.

### Marked 3D models

`mark_models.py` makes copies with a part's real marking on top, in the same Minecraft font as the other families:

```sh
python parts/common_mode_chokes/wurth/mark_models.py --mpn 744272121 744226S
python parts/common_mode_chokes/wurth/mark_models.py --pcb board.kicad_pcb
```

The codes are printed in the datasheets. On WE-SL2 the dot stands for a **bifilar winding**, not for pin 1;
the sectional `S` types have none. WE-CNSW has no marking.

## Check before use

- **WE-SL5 currents and impedances** differ from Würth's KiCad library, which has older values
  (744272121: 2.5 A there, 3 A in the datasheet). This library follows the datasheets of 2026-02-06.
- **WE-SLSP:** Würth's own footprint numbers the pads differently, has them turned by 90° against its 3D model
  and sinks the model 0.85 mm into the board. The one here follows the datasheet drawing.
- **WE-SL:** pads 2, 3, 6 and 7 are only soldered; Würth's schematic shows nothing connected to them.
- **WE-SLSP marking:** its datasheet says "Z-Code" without the value. That this is the impedance code (`501`), the last
  three digits of the part number, is taken from the [WE-CMDC datasheet](https://www.we-online.com/components/products/datasheet/744240501.pdf),
  which spells it out.
- **Test conditions differ.** WE-SL2 inductance is measured at 1 kHz or 100 kHz depending on the part.
- **Production status** was not looked up part by part. The datasheets carry the document status "Valid"
  (none is printed on WE-SL5HC), and all parts are in Würth's current KiCad library.
