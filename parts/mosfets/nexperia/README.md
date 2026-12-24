# Nexperia MOSFETs

Single and dual transistors.

| Library | Parts |
|---|---|
| `Nexperia_MOSFETs_N_40V` | 213, N-channel up to 40 V |
| `Nexperia_MOSFETs_N_100V` | 141, N-channel 50 to 100 V |
| `Nexperia_MOSFETs_N_300V` | 4, N-channel 110 to 200 V |
| `Nexperia_MOSFETs_P` | 77, P-channel 12 to 150 V |
| `Nexperia_MOSFETs_Dual` | 61, two in a package: 39 N-channel, 13 P-channel, 9 of one each |

All are in production in Nexperia's "MOSFETs" category on 2026-12-23. Automotive MOSFETs and SiC parts are not in it.

| Footprint | Package | Parts |
|---|---|---|
| `LFPAK56D_Nexperia_SOT1205` | dual, 5 x 6 mm | 19 |
| `DFN2020-6_Nexperia_SOT1118` | dual, 2 x 2 mm | 9 |
| `DFN1010B-6_Nexperia_SOT1216` | dual, 1.1 x 1.0 mm | 13 |
| `SOT666_Nexperia_SOT666` | dual, 1.6 x 1.2 mm | 11 |
| `CCPAK1212_Nexperia_SOT8000A` | 12 x 12 mm, cooled through the board | 8 |
| `CCPAK1212i_Nexperia_SOT8005A` | 12 x 12 mm, cooled from the top | 8 |
| `D2PAK_Nexperia_SOT404` | TO-263 | 37 |
| `MLPAK33_Nexperia_SOT8002-1` | 3.3 x 3.3 mm | 19 |
| `MLPAK33_Nexperia_SOT8002-2` | 3.3 x 3.3 mm, other drain land | 3 |
| `DFN2020MD-6_Nexperia_SOT1220` | 2 x 2 mm | 22 |
| `DFN2020M-6_Nexperia_SOT1220-2` | 2 x 2 mm, also for SOT1220-4 | 15 |
| `TSSOP6_Nexperia_SOT363-3` | SC-88, 2 x 1.25 mm, 6 leads; dual but for PMG85XP | 10 |
| `LFPAK33_Nexperia_SOT1210` | 3.3 x 3.3 mm | 36 |
| `LFPAK56_Nexperia_SOT669` | 5 x 6 mm | 118 |
| `LFPAK56E_Nexperia_SOT1023` | 5 x 6 mm, longer body | 19 |
| `LFPAK56-UL2595_Nexperia_SOT1023A` | 5 x 6 mm, wider creepage | 2 |
| `LFPAK88_Nexperia_SOT1235` | 8 x 8 mm | 12 |
| `SOT223_Nexperia_SOT223` | SC-73, 6.5 x 3.5 mm | 1 |
| `TSOP6_Nexperia_SOT457` | 2.9 x 1.5 mm, 6 leads | 14 |
| `SOT23_Nexperia_SOT23` | 2.9 x 1.3 mm | 50 |
| `TO-236_Nexperia_SOT23-1` | SOT23 with other leads and lands | 3 |
| `SC-70_Nexperia_SOT323` | 2 x 1.25 mm | 9 |
| `DFN1010D-3_Nexperia_SOT1215` | 1.1 x 1.0 mm | 8 |
| `DFN1006-3_Nexperia_SOT883` | 1.0 x 0.6 mm | 18 |
| `DFN1006B-3_Nexperia_SOT883B` | 1.0 x 0.6 mm, thinner | 16 |
| `DFN0606-3_Nexperia_SOT8001` | 0.62 x 0.62 mm | 8 |
| `DFN0603-3_Nexperia_SOT8013` | 0.63 x 0.33 mm | 8 |

**The pin order differs between packages; check it before swapping one for another.** LFPAK88 and CCPAK1212 have the
gate on pin 1. The other LFPAKs have the source on pins 1 to 3 and the gate on pin 4. CCPAK1212i, the top-cooled
one, has the gate on pin 6. The drain tab of the LFPAKs is pad 5; the datasheets call it `mb`.

SOT1220-4 has the same body and reflow footprint as SOT1220-2, so those parts use its footprint and model.
The symbol's Package field still says SOT1220-4.

## Duals

A dual's symbol has two units, A for transistor 1 and B for transistor 2. PSMN013-40VLD and PSMN4R2-40VSH are wired
as a half-bridge inside the package, so each is one symbol with the middle (pins 7 and 8) brought out; their
transistor 1, the high side, is on pins 3 to 6.

Where the two transistors differ, a field gives both, transistor 1 first: `0.4/0.22 A`. In the N/P pairs
transistor 1 is the N-channel one.

## What a part looks like

`PSMN1R0-30YLD`: Spec with voltage, current and resistance; fields for Vds, Id, Rds(on) max, Qg typ, Vgs max,
Vgs(th), Pinout, Package and the datasheet link. Rds(on) and Qg are at 10 V; where Nexperia only gives another
gate voltage, the field says which. P-channel values are given without the minus sign.

## Where the data comes from

| File | Source |
|---|---|
| `data/parts.csv` | Nexperia's product table (2026-12-23) for the ratings; each part's datasheet for pinout and gate voltages, see `read_datasheets.py`. Where the table lacks a value it is from the datasheet: Id of PXP062-60QL and two other P-channel parts, Rds(on) of PHB29N08T, gate values of PHB21N06LT, Qg of PHB32N06LT |
| the duals' values in `data/parts.csv` | Each datasheet, per transistor; see `per_transistor` in `read_datasheets.py` |
| `data/packages.json` | Page 2 (outline) and page 3 (reflow footprint) of the drawings in `datasheets/` |
| `vendor/*.step` | Nexperia's 3D models |

The datasheets themselves are not in the repository; every symbol links to its own.

## How it is generated

```sh
python parts/mosfets/nexperia/generate.py       # symbols, footprints
python parts/mosfets/nexperia/make_models.py    # missing 3D models (needs cadquery-ocp)
python parts/mosfets/nexperia/mark_models.py --mpn PSMN1R0-30YLD     # copies with the part number on top
```

**Pads, solder mask and paste** follow Nexperia's reflow drawings. The drawings of SOT23, SOT23-1, SOT323, SOT457
SOT223, SOT363-3 and SOT666 show the solder mask opening without a size; 0.05 or 0.075 mm per side is used. **3D models** are Nexperia's, with the pressed-in
logo filled, the library's colours, NEXPERIA on top and a dot at pin 1 (on CCPAK1212i along the plastic beside the top pad). SOT23-1 and SOT363-3 (no file from Nexperia) and
SOT8013 (their file is one plain block) are drawn from the outline.

## What was checked

- Every model: the metal that touches the board is on the pads.
- Every datasheet names the package of the footprint its part gets.
- Every datasheet's pinout table gives the pads their function; the large pad is the drain.
- The typical threshold voltage against Nexperia's table. It differs on PSMN1R9-80SSJ and PSMN2R3-100SSJ, where
  the table has the value at 100 mA; the symbol has the datasheet's value at 1 mA.
- All footprints pass `tools/check_footprints.py`.
- Voltage and polarity of the small-signal parts against the datasheet's title (PMF250XNE's was not read that way),
  and of the D2PAK, DFN2020, MLPAK33, CCPAK and TSSOP6 parts against its quick reference table.
- PMPB10EN and PMPB11EN: the table says SOT1220-4, their datasheets SOT1220. The datasheets are followed.

## Check before use

- DFN1010B-6 has two drain pads under the middle of the body. Nexperia's footprint does not solder them; the drains
  connect through pins 6 and 3.
- PMCXB900UE's pinout was typed from its datasheet, the script does not find it.
- NX6008NBKS is a dual by its datasheet; the product table says one transistor.
- Duals' Id is at the condition the product table uses; for some it is the solder point temperature, not ambient.
- TSSOP6: the two middle lands are read as 0.4 mm along the pin row and 0.6 mm long. The drawing is not clear there.
- PSMN3R8-100BS has no typical or minimum threshold voltage: its datasheet gives only the maximum at 25 °C.
- On DFN1010D-3 the model has a drain bar under the middle of the body. Nexperia's footprint has no pad there.
- Pads and paste were typed from the drawings. They were not laid over them by script.
- Values from datasheets were read by script. Only the odd ones were looked at by eye.
