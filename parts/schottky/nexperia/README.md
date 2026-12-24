# Nexperia Schottky diodes

796 parts. Left out: BAT86, a through-hole glass part (SOD68) with no surface-mount footprint.

| Library | Parts |
|---|---|
| `Nexperia_Schottky_DFN` | 121, leadless DFN and DSN packages |
| `Nexperia_Schottky_SOD` | 516, SOD, CFP and MiniMelf |
| `Nexperia_Schottky_SOT` | 159, leaded SOT packages |

Ratings are from Nexperia's Schottky product table, which has no status column, so nothing was filtered by status.
BAS86's row is empty; its values are from its datasheet. `Vf max` is the table's figure, without the current it
was measured at.

Pinouts and configurations are from the datasheets. Where the table differs:

- BAT120C is listed as common anode; it is common cathode.
- BAT721 is listed as common anode; it is a single diode.
- BAT854CW is listed as common anode; it is common cathode.
- PMBD353 is listed as common anode; it is two diodes in series.
- BAT54VY is listed as quad; it is three diodes.
- PMEG2020EPA is listed as common cathode; it is one diode with two anode pads.

BAT760's datasheet numbers both pins 1; the anode is taken as pin 2.

| Footprint | Parts |
|---|---|
| `D_CFP5_Nexperia_SOD128` | 100 |
| `D_CFP3_Nexperia_SOD123W` | 84 |
| `D_SOT23_Nexperia_SOT23` | 62 |
| `D_CFP15B_Nexperia_SOT1289B` | 59 |
| `D_SC-70_Nexperia_SOT323` | 49 |
| `D_SC-90_Nexperia_SOD323F` | 43 |
| `D_SOD323_Nexperia_SOD323` | 42 |
| `D_CFP2-HP_Nexperia_SOD323HP` | 41 |
| `D_SOD123F_Nexperia_SOD123F` | 39 |
| `D_SC-79_Nexperia_SOD523` | 31 |
| `D_CFP3-HP_Nexperia_SOD123HP` | 30 |
| `D_CFP15_Nexperia_SOT1289` | 26 |
| `D_DFN1006-2_Nexperia_SOD882` | 23 |
| `D_SOD123_Nexperia_SOD123` | 20 |
| `D_TSSOP6_Nexperia_SOT363-3` | 20 |
| `D_DFN2020-3_Nexperia_SOT1061` | 18 |
| `D_DFN2020D-3_Nexperia_SOT1061D` | 18 |
| `D_DFN1608D-2_Nexperia_SOD1608` | 16 |
| `D_DFN1006D-2_Nexperia_SOD882D` | 14 |
| `D_DSN0603-2_Nexperia_SOD962-2` | 12 |
| `D_SC-73_Nexperia_SOT223` | 11 |
| `D_SOT666_Nexperia_SOT666` | 9 |
| `D_DFN1006BD-2_Nexperia_SOD882BD` | 8 |
| `D_DSN1006-2_Nexperia_SOD993` | 6 |
| `D_SOT143B_Nexperia_SOT143B` | 5 |
| `D_DFN0603-2_Nexperia_SOD972E` | 3 |
| `D_TSOP6_Nexperia_SOT457` | 2 |
| `D_DFN1006-3_Nexperia_SOT883` | 2 |
| `D_MiniMelf_Nexperia_SOD80C` | 1 |
| `D_DSN1006U-2_Nexperia_SOD995` | 1 |
| `D_SC-70_Nexperia_SOT323-1` | 1 |

Footprints are Nexperia's recommended reflow footprints. 3D models are Nexperia's files, recoloured; SOT363-3
has none and is drawn.
