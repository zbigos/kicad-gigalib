# Nexperia ESD protection diodes

590 parts. Left out: IP4369CX4, PESD1USB30, PESD2USB30 and PESD3USB30, wafer-level parts whose package
documents give no reflow footprint. TVS diodes are in `parts/tvs/nexperia`.

| Library | Parts |
|---|---|
| `Nexperia_ESD_DFN` | 322, leadless packages, two to ten pads |
| `Nexperia_ESD_SOD` | 70, SOD323, SC-90 and SC-79 |
| `Nexperia_ESD_SOT` | 198, leaded SOT packages, one symbol per pinout |

All are "Production" in Nexperia's ESD product table. Where the table and a datasheet differ:

- BZA408B's row links another part's datasheet; its pinout and direction are from its own.
- MMBZ15VA-T is listed as bidirectional; its datasheet says unidirectional, which is used.
- PESD5V0X2UMB-Q is listed with 2.5 A peak current; its datasheet says 1.5 A, which is used.
- The ESD rating of some rows is a date in the table export (a range such as 10-15 kV); it is left empty.

On PESD15VW1ACSF, PESD33VV1ASF and PESD36VV1ASF the two directions differ. `Vrwm` is the pin 1 side's, and they
use the footprint with the pin 1 bar.

| Footprint | Parts |
|---|---|
| `D_SOT23_Nexperia_SOT23` | 125 |
| `D_DSN0603-2_Bidirectional_Nexperia_SOD962-2` | 88 |
| `D_DFN1006-2_Bidirectional_Nexperia_SOD882` | 35 |
| `D_TSOP6_Nexperia_SOT457` | 28 |
| `D_SC-79_Nexperia_SOD523` | 26 |
| `D_DFN1006BD-2_Bidirectional_Nexperia_SOD882BD` | 23 |
| `D_SOD-323_Bidirectional_Nexperia_SOD323` | 21 |
| `D_DFN1006-2_Nexperia_SOD882` | 17 |
| `D_DFN1006D-2_Nexperia_SOD882D` | 15 |
| `D_SC-70_Nexperia_SOT323` | 13 |
| `D_SOD-323_Nexperia_SOD323` | 12 |
| `D_DFN1006D-2_Bidirectional_Nexperia_SOD882D` | 12 |
| `D_DFN2510A-10_Nexperia_SOT1176-1` | 12 |
| `D_DFN1006BD-2_Nexperia_SOD882BD` | 11 |
| `D_DSN0603-2_Bidirectional_Nexperia_SOD962` | 9 |
| `D_SOT665_Nexperia_SOT665` | 9 |
| `D_DFN1006-3_Nexperia_SOT883` | 9 |
| `D_DFN1006B-3_Nexperia_SOT883B` | 9 |
| `D_XSON6_Nexperia_SOT886` | 9 |
| `D_DSN0603-2_Nexperia_SOD962-2` | 8 |
| `D_SOT143B_Nexperia_SOT143B` | 8 |
| `D_DFN1412D-3_Nexperia_SOT8009` | 7 |
| `D_DFN1110D-3_Nexperia_SOT8015` | 7 |
| `D_SC-79_Bidirectional_Nexperia_SOD523` | 6 |
| `D_SOT663_Nexperia_SOT663` | 6 |
| `D_SC-90_Nexperia_SOD323F` | 5 |
| `D_DFN1006-2_Bidirectional_Nexperia_SOD882-S1` | 5 |
| `D_DFN2510A-10_Nexperia_SOT1176-2` | 5 |
| `D_TSSOP5_Nexperia_SOT353` | 5 |
| `D_DFN1010D-3_Nexperia_SOT1215` | 4 |
| `D_DFN0603-3_Nexperia_SOT8013` | 4 |
| `D_DSN0603-2_Nexperia_SOD962` | 3 |
| `D_XSON7_Nexperia_SOT1358-1` | 3 |
| `D_DFN1006-3_Nexperia_SOT883-2` | 3 |
| `D_DFN1006-2_Bidirectional_Nexperia_SOD882-2` | 2 |
| `D_DFN1006-2_Nexperia_SOD882-2` | 2 |
| `D_DSN0603D-2_Bidirectional_Nexperia_SOD962D` | 2 |
| `D_DFN0603-2_Bidirectional_Nexperia_SOD972-S1` | 2 |
| `D_DFN2020-3_Nexperia_SOT1061-3` | 2 |
| `D_DFN2510-10_Nexperia_SOT1165-1` | 2 |
| `D_DFN2510-10_Nexperia_SOT1165-3` | 2 |
| `D_SOT666_Nexperia_SOT666` | 2 |
| `D_DFN1308-6_Nexperia_SOT8006` | 2 |
| `D_DFN1006-2_Nexperia_SOD882-S1` | 1 |
| `D_DFN1006L-2_Bidirectional_Nexperia_SOD882L-1` | 1 |
| `D_DFN1006LD-2_Bidirectional_Nexperia_SOD882LD-1` | 1 |
| `D_DSN0603C-2_Bidirectional_Nexperia_SOD962C` | 1 |
| `D_DSN0402B-2_Bidirectional_Nexperia_SOD992B` | 1 |
| `D_TSSOP6_Nexperia_SOT363` | 1 |
| `D_TSSOP6_Nexperia_SOT363-3` | 1 |
| `D_DFN1308-6_Nexperia_SOT8006B` | 1 |
| `D_DFN1006LD-3_Nexperia_SOT8079LD-1` | 1 |
| `D_DFN1006-3_Nexperia_SOT883-3` | 1 |

Two-pin unidirectional parts have the cathode on pad 1. SOT pads are numbered as on Nexperia's outline drawings.
SOT8013 parts are drawn with pin 2 as the common pin (the datasheet's recommended ground). On SOT1358-1 pin 2 is GND;
PUSB3AB6 allows any pin.
On SOT1215 the bar between the pads (pin 4) has no land in Nexperia's footprint, so it has no pad.

## Where the data comes from

| File | Source |
|---|---|
| `data/parts.csv` | Nexperia's product table; pinouts and AEC-Q101 from the datasheets |
| `data/packages.json` | Reflow footprint drawings in `datasheets/` |
| `vendor/*.step` | Nexperia's 3D models; packages without one are drawn from the outline drawings |

## How it is generated

```sh
python parts/esd/nexperia/generate.py       # symbols, footprints
python parts/esd/nexperia/make_models.py    # missing 3D models (needs cadquery-ocp)
```

**Solder mask.** The SOD962, SOD962-2, SOD962C, SOD992B and SOT8013 drawings show none or a single opening over all lands
(the board's default applies).
The SOD323 and SOD323F drawings show it without a size; 0.05 mm per side is used. The SOT353, SOT363, SOT663,
SOT665 and SOT666 footprints use 0.05 mm, and SOT143B 0.075 mm, where the drawing gives no size.

## What was checked

- Footprints overlaid on the drawings (within 0.06 mm; the script could not read the SOT1165-1,
  SOT1176-1 and SOT1176-2 drawings, whose pads are from their dimension tables); courtyard and silk with `tools/check_footprints.py`.
- Vrwm and Cd: each value appears somewhere in the part's datasheet; the tables were not compared row by row.
  Ipp and ESD are as the product table has them.
- Two-pin unidirectional parts: the datasheet's pinning table has the cathode on pin 1.
- SOT parts: each pinout is read from the datasheet's pinning table by script. Pad numbering compared with the
  outline drawings. BZA856AVL's Vrwm of 3.3 V is the product table's; its datasheet states no standoff voltage.
- The last 99 parts: pinouts from the datasheets' pinning tables and, per family, a pattern; not every datasheet was
  read by eye. Their ratings were compared with the datasheet text by script only.
- All symbols and footprints export with KiCad 10. No ERC or netlist. Nothing has been soldered.
