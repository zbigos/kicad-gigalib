# Nexperia MOSFETs

The parts come in batches. So far the LFPAK packages:

| Library | Parts |
|---|---|
| `Nexperia_MOSFETs_N_40V` | 120, N-channel up to 40 V |
| `Nexperia_MOSFETs_N_100V` | 63, N-channel 50 to 100 V |
| `Nexperia_MOSFETs_N_300V` | 2, N-channel 150 and 200 V |
| `Nexperia_MOSFETs_P` | 2, P-channel 60 V |

All are in production in Nexperia's "MOSFETs" category on 2026-12-23. Automotive MOSFETs and SiC parts are not in it.

| Footprint | Package | Parts |
|---|---|---|
| `LFPAK33_Nexperia_SOT1210` | 3.3 x 3.3 mm | 36 |
| `LFPAK56_Nexperia_SOT669` | 5 x 6 mm | 118 |
| `LFPAK56E_Nexperia_SOT1023` | 5 x 6 mm, longer body | 19 |
| `LFPAK56-UL2595_Nexperia_SOT1023A` | 5 x 6 mm, wider creepage | 2 |
| `LFPAK88_Nexperia_SOT1235` | 8 x 8 mm | 12 |

**Pin 1 of LFPAK88 is the gate.** On the other packages pins 1 to 3 are the source and pin 4 the gate. The drain
tab is pad 5 on all of them; the datasheets call it `mb`.

## What a part looks like

`PSMN1R0-30YLD`: Spec with voltage, current and resistance; fields for Vds, Id, Rds(on) max, Qg typ, Vgs max,
Vgs(th), Pinout, Package and the datasheet link. Rds(on) and Qg are at 10 V; where Nexperia only gives another
gate voltage, the field says which. P-channel values are given without the minus sign.

## Where the data comes from

| File | Source |
|---|---|
| `data/parts.csv` | Nexperia's product table (2026-12-23) for the ratings; each part's datasheet for pinout and gate voltages, see `read_datasheets.py`. Id of the two P-channel parts is from their datasheets, as the table lacks it |
| `data/packages.json` | Page 2 (outline) and page 3 (reflow footprint) of the drawings in `datasheets/` |
| `vendor/*.step` | Nexperia's 3D models |

The datasheets themselves are not in the repository; every symbol links to its own.

## How it is generated

```sh
python parts/mosfets/nexperia/generate.py       # symbols, footprints
python parts/mosfets/nexperia/make_models.py    # missing 3D models (needs cadquery-ocp)
python parts/mosfets/nexperia/mark_models.py --mpn PSMN1R0-30YLD     # copies with the part number on top
```

**Pads, solder mask and paste** follow Nexperia's reflow drawings. **3D models** are Nexperia's, with the pressed-in
logo filled, the library's colours, NEXPERIA on top and a dot at pin 1.

## What was checked

- Every model: the metal that touches the board is on the pads.
- Every datasheet names the package of the footprint its part gets.
- Every datasheet's pinout table gives the pads their function; the large pad is the drain.
- The typical threshold voltage against Nexperia's table. It differs on PSMN1R9-80SSJ and PSMN2R3-100SSJ, where
  the table has the value at 100 mA; the symbol has the datasheet's value at 1 mA.
- All footprints pass `tools/check_footprints.py`.

## Check before use

- Pads and paste were typed from the drawings. They were not laid over them by script.
- Values from datasheets were read by script. Only the odd ones were looked at by eye.
