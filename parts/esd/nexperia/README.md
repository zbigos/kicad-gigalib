# Nexperia ESD protection diodes

294 parts, all single-line, two-pin. This is the first batch: SOT23, the multi-line arrays, the wafer-level parts and
the remaining two-pin packages (SOD882-2, SOD882L-1, SOD882LD-1, SOD962C, SOD962D, SOD972-S1, SOD992B) are not in yet. TVS diodes are in `parts/tvs/nexperia`.

| Library | Parts |
|---|---|
| `Nexperia_ESD_DFN` | 224, DSN0603 and DFN1006 |
| `Nexperia_ESD_SOD` | 70, SOD323, SC-90 and SC-79 |

All are "Production" in Nexperia's ESD product table. Left out: PESD15VW1ACSF, PESD33VV1ASF and PESD36VV1ASF, whose
two directions differ and need their own symbol.

| Footprint | Parts |
|---|---|
| `D_DSN0603-2_Nexperia_SOD962-2` | 5 |
| `D_DSN0603-2_Bidirectional_Nexperia_SOD962-2` | 88 |
| `D_DSN0603-2_Nexperia_SOD962` | 3 |
| `D_DSN0603-2_Bidirectional_Nexperia_SOD962` | 9 |
| `D_DFN1006-2_Nexperia_SOD882` | 17 |
| `D_DFN1006-2_Bidirectional_Nexperia_SOD882` | 35 |
| `D_DFN1006BD-2_Nexperia_SOD882BD` | 11 |
| `D_DFN1006BD-2_Bidirectional_Nexperia_SOD882BD` | 23 |
| `D_DFN1006D-2_Nexperia_SOD882D` | 15 |
| `D_DFN1006D-2_Bidirectional_Nexperia_SOD882D` | 12 |
| `D_DFN1006-2_Nexperia_SOD882-S1` | 1 |
| `D_DFN1006-2_Bidirectional_Nexperia_SOD882-S1` | 5 |
| `D_SOD-323_Nexperia_SOD323` | 12 |
| `D_SOD-323_Bidirectional_Nexperia_SOD323` | 21 |
| `D_SC-90_Nexperia_SOD323F` | 5 |
| `D_SC-79_Nexperia_SOD523` | 26 |
| `D_SC-79_Bidirectional_Nexperia_SOD523` | 6 |

Unidirectional parts have the cathode on pad 1.

## Where the data comes from

| File | Source |
|---|---|
| `data/parts.csv` | Nexperia's product table; pinouts and AEC-Q101 from the datasheets |
| `data/packages.json` | Reflow footprint drawings in `datasheets/` |
| `vendor/*.step` | Nexperia's 3D models |

## How it is generated

```sh
python parts/esd/nexperia/generate.py       # symbols, footprints
python parts/esd/nexperia/make_models.py    # missing 3D models (needs cadquery-ocp)
```

**Solder mask.** The SOD962 and SOD962-2 drawings show none (the board's default applies; their paste is a circle).
The SOD323 and SOD323F drawings show it without a size; 0.05 mm per side is used.

## What was checked

- Footprints overlaid on the drawings (within 0.04 mm); courtyard and silk with `tools/check_footprints.py`.
- Vrwm and Cd: each value appears somewhere in the part's datasheet; the tables were not compared row by row.
  Ipp and ESD are as the product table has them.
- Unidirectional parts: the datasheet's pinning table has the cathode on pin 1.
- All symbols and footprints export with KiCad 10. No ERC or netlist. Nothing has been soldered.
