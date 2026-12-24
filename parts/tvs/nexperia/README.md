# Nexperia TVS diodes

935 parts. ESD protection diodes are not in it.

| Library | Parts |
|---|---|
| `Nexperia_TVS_SMA` | 224, SMA, 400 and 600 W |
| `Nexperia_TVS_SMB` | 166, SMB, 600 W |
| `Nexperia_TVS_SMC` | 184, SMC, 1500 and 3000 W |
| `Nexperia_TVS_CFP` | 317, SOD123W, SOD128 and SOD128FL |
| `Nexperia_TVS_DFN` | 44, small leadless DFN and DSN packages |

**Production status: not checked.** The list is Nexperia's TVS product table as exported on 2026-12-24, which has no
status column. Each symbol has `Status: not checked`.

| Footprint | Parts |
|---|---|
| `D_SMA_Nexperia_SOD1001-1` | 112 |
| `D_SMA_Bidirectional_Nexperia_SOD1001-1` | 112 |
| `D_SMB_Nexperia_SOD1002-1` | 83 |
| `D_SMB_Bidirectional_Nexperia_SOD1002-1` | 83 |
| `D_SMC_Nexperia_SOD1003-1` | 92 |
| `D_SMC_Bidirectional_Nexperia_SOD1003-1` | 92 |
| `D_SOD-123W_Nexperia_SOD123W` | 139 |
| `D_SOD-128_Nexperia_SOD128` | 140 |
| `D_SOD-128FL_Bidirectional_Nexperia_SOD128FL-1` | 38 |
| `D_DFN1610-2_Nexperia_SOD1610-1` | 10 |
| `D_DFN1006-2_Bidirectional_Nexperia_SOD882` | 5 |
| `D_DFN1006-2_Nexperia_SOD882P-1` | 5 |
| `D_DSN1006-2_Bidirectional_Nexperia_SOD993B` | 2 |
| `D_DSN1608-2_Nexperia_SOD964` | 10 |
| `D_DFN2020-3_Nexperia_SOT1061` | 9 |
| `D_HUSON3_Nexperia_SOT1061-3` | 2 |
| `D_HWSON6_Nexperia_SOT8044-1` | 1 |

Unidirectional two-pad parts have the cathode on pad 1. **The two 2 x 2 mm DFN parts differ in polarity:** on SOT1061
the large pad (3) is the cathode, on SOT1061-3 it is the anode.

## What a part looks like

`SMAJ5.0CA`: Spec with standoff voltage, peak power and Uni or Bi; fields for Vrwm, Vbr, Vclamp max, Ipp, Ppp, ESD,
Ir max, Tj max, Pinout, Package and the datasheet link. Where Nexperia's table leaves a value blank (mostly the small
DSN and DFN parts), the field is missing.

## Where the data comes from

| File | Source |
|---|---|
| `data/parts.csv` | Nexperia's product table; pinouts and AEC-Q101 from the datasheets |
| `data/packages.json` | Outline and reflow footprint drawings in `datasheets/` |
| `vendor/*.step` | Nexperia's 3D models |

Where the product table and a datasheet disagree, the datasheet is used:

| Part | Value | Table | Datasheet |
|---|---|---|---|
| PTVS3V3S1UR, S1UTR and their -Q | Vrwm | 3.5 V | 3.3 V |
| the 43 V SMA6J, SMAJ, SMBJ, SMCJ, SMDJ and PTVS43VP1BPL that list it | Vbr min | 47.98 V | 47.8 V |
| PTVS75VP1BPL | Vbr min / typ | 83.2 / 87.65 V | 83.3 / 87.7 V |
| SMBJ11CA | Vclamp | 275 V | 18.2 V |
| PTVS58VP1UP, UTP and their -Q | Vclamp, Ipp | 96.8 V, 6.2 A | 93.6 V, 6.4 A |
| PTVS22VZ1USK | Vclamp, Ipp | 40 V, 5 A | 39.5 V, 5.3 A |
| PTVS5V0Z1USKP | Vbr typ, Vclamp, Ipp | 7.0 V, 12 V, 20 A | 7.1 V, 11.4 V, 23 A |

## How it is generated

```sh
python parts/tvs/nexperia/generate.py       # symbols, footprints
python parts/tvs/nexperia/make_models.py    # missing 3D models (needs cadquery-ocp)
```

**3D models.** Nexperia's files for SOD1003-1, SOD123W, SOD128, SOD882, SOD964, SOD993B and SOT1061. SOD1001-1,
SOD1002-1, SOD128FL-1, SOD1610-1, SOD882P-1, SOT1061-3 and SOT8044-1 have none from Nexperia and are drawn simply from the
outline dimensions. All have NEXPERIA on top and, if unidirectional, a band at the cathode.

SOD964 has copper traces that the solder resist cuts to size; the footprint's pads are the openings, with no extra
mask margin.

## What was checked

- Ratings against the datasheet tables. Not every field: Ipp 8/20, ESD, Ir and Tj are as the product table has them.
- Footprints overlaid on the drawings; courtyard and silk with `tools/check_footprints.py`.
- Every model's contacts are on the pads.
- All symbols and footprints export with KiCad 10. No ERC or netlist. Nothing has been soldered.
