# Nexperia switching diodes

187 surface-mount parts, 87 of them automotive (`-Q`). Left out: 1N4531 (through-hole) and PMLL4153, whose datasheet link in the
product table is broken.

| Library | Parts |
|---|---|
| `Nexperia_Switching_DFN` | 48, leadless DFN packages |
| `Nexperia_Switching_SOD` | 33, SOD and MiniMelf |
| `Nexperia_Switching_SOT` | 106, leaded SOT packages |

Ratings are from Nexperia's switching diode product table, which has no status column, so nothing was filtered by
status. `Vf max` and `Ir max` are the table's figures, without the conditions they were measured at.

Dual, triple and quad parts have one symbol unit per diode (A to D). A pad that two diodes share is a pin of both units,
so both need it on the same net, or KiCad's ERC reports it.

Pinouts and configurations are from each datasheet's pinning table, not from the product table's `Configuration`
column. On the DFN1010D-3 (SOT1215) parts the datasheet lists a pin 4, the bar under the body; Nexperia's footprint has
no land for it and it is the same net as pin 3 (or unconnected on single diodes), so the symbols leave it out.

From the datasheets where the table differs or is empty:

- `If max`: BAS16GW-Q 215 mA (table 200), BAS116L-Q 325 mA (table 290).
- `Vr max`, empty in the table: BAS21SW-Q 250 V; BAS32L, MMBD4148, PMLL4148L and PMLL4448 75 V.

| Footprint | Parts |
|---|---|
| `D_SOT23_Nexperia_SOT23` | 55 |
| `D_SC-70_Nexperia_SOT323` | 20 |
| `D_DFN1010D-3_Nexperia_SOT1215` | 15 |
| `D_TSSOP6_Nexperia_SOT363-3` | 14 |
| `D_SC-79_Nexperia_SOD523` | 8 |
| `D_SOT143B_Nexperia_SOT143B` | 7 |
| `D_SOD123_Nexperia_SOD123` | 6 |
| `D_SOD123F_Nexperia_SOD123F` | 6 |
| `D_DFN1006-2_Nexperia_SOD882` | 6 |
| `D_DFN1006BD-2_Nexperia_SOD882BD` | 6 |
| `D_DFN1110D-3_Nexperia_SOT8015` | 6 |
| `D_SC-90_Nexperia_SOD323F` | 5 |
| `D_SOD323_Nexperia_SOD323` | 5 |
| `D_DFN1006-3_Nexperia_SOT883` | 5 |
| `D_DFN1006D-2_Nexperia_SOD882D` | 4 |
| `D_TSOP6_Nexperia_SOT457` | 4 |
| `D_DFN1412-6_Nexperia_SOT1268` | 4 |
| `D_MiniMelf_Nexperia_SOD80C` | 3 |
| `D_TSSOP5_Nexperia_SOT353` | 2 |
| `D_DFN1412D-3_Nexperia_SOT8009` | 2 |
| `D_SC-70_Nexperia_SOT323-1` | 2 |
| `D_SOT666_Nexperia_SOT666` | 1 |
| `D_TSSOP6_Nexperia_SOT363` | 1 |

Footprints are Nexperia's recommended reflow footprints. 3D models are Nexperia's files, recoloured; SOT363-3 has none
and is drawn.
