# Nexperia Zener diodes

3505 surface-mount parts, 1611 of them automotive (`-Q`). Left out: the through-hole parts (SOD27 and SOD66, 241 parts), and BAS17,
which is a forward-voltage stabistor rather than a Zener.

| Library | Parts |
|---|---|
| `Nexperia_Zener_DFN` | 539, leadless DFN packages |
| `Nexperia_Zener_SOD123` | 648, SOD123, SOD123F and CFP3 |
| `Nexperia_Zener_SOD323` | 921, SOD323 and SOD323F |
| `Nexperia_Zener_SOD523` | 350, SOD523 |
| `Nexperia_Zener_SOD80` | 74, MiniMelf |
| `Nexperia_Zener_SOT` | 973, leaded SOT packages |

Ratings are from Nexperia's Zener product table, which has no status column, so nothing was filtered by status. A script
searched each part's datasheet (often shared by a family) for its minimum and maximum voltage as a pair; it did not match
them row by row. Where they differ, the datasheet's figure is used:

| Part (and its `-Q` twin where it has one) | Table | Datasheet |
|---|---|---|
| HPZR-C3V0 | 70 to 79 V | 2.8 to 3.2 V |
| PDZ33BGW | min 23.15 V | min 32.15 V |
| BZX84-A11, BZT52H-A11, BZX384-A11 | min 10.8 V | min 10.89 V |
| BZX84-B15, BZT52H-B15, BZX884S-B15 | min 14 V | min 14.7 V |
| BZX384-B16 | min 15 V | min 15.7 V |
| BZX84-C27, BZX884S-C27-Q | min 25 V | min 25.1 V |
| BZX84W-C30 | min 28 V | min 28.5 V |
| BZX84J-B11 (not the `-Q`) | 10.8 to 11.2 V | 10.78 to 11.22 V |
| BZX884-B27 | max 27.54 V | max 27.57 V |
| BZT5250H-C39, BZX38450-C39, BZX58550-C39, BZX8850-C39 | max 41.95 V | max 40.95 V |
| NZH6V2B | min 5.98 V | min 5.96 V |
| NZH16C | min 15.96 V | min 15.69 V |
| PZU84-C5V1, PZU884LS-C5V1-Q | 4.84 to 5.37 V | 4.8 to 5.4 V |

TDZ7V5J keeps the table's 7.35 V minimum: its datasheet prints 7.5 V, which is the nominal value.

The dual parts have one symbol unit per diode (A and B). The shared pad is a pin of both units, so both need it on the same
net, or KiCad's ERC reports it.

BZB100A and BZB100A-Q are two diodes back to back with only the cathodes brought out; they have their own SOD323
footprint without a cathode mark.

| Footprint | Parts |
|---|---|
| `D_SOT23_Nexperia_SOT23` | 691 |
| `D_SOD323_Nexperia_SOD323` | 620 |
| `D_SOD123F_Nexperia_SOD123F` | 387 |
| `D_SC-79_Nexperia_SOD523` | 350 |
| `D_DFN1006-2_Nexperia_SOD882` | 328 |
| `D_SC-90_Nexperia_SOD323F` | 299 |
| `D_DFN1006BD-2_Nexperia_SOD882BD` | 209 |
| `D_SC-70_Nexperia_SOT323` | 188 |
| `D_SOD123_Nexperia_SOD123` | 177 |
| `D_CFP3_Nexperia_SOD123W` | 84 |
| `D_MiniMelf_Nexperia_SOD80C` | 74 |
| `D_SOT89_Nexperia_SOT89` | 37 |
| `D_SC-73_Nexperia_SOT223` | 37 |
| `D_SOT663_Nexperia_SOT663` | 20 |
| `D_SOD323_Nexperia_SOD323_Bidirectional` | 2 |
| `D_DFN1006D-2_Nexperia_SOD882D` | 2 |

Footprints are Nexperia's recommended reflow footprints. 3D models are Nexperia's files, recoloured.
