# TI linear regulators (LDOs)

225 orderable part numbers, all active: 206 positive and 19 negative regulators.

| Series | What it is | Packages | Parts |
|---|---|---|---|
| TPS7A20 | 300 mA, 6 V, 7 uVrms | SOT-23-5, X2SON-4, DSBGA-4 | 87 |
| TLV1117 | 800 mA, 15 V | SOT-223, TO-252, TO-263 | 52 |
| LM1117 | 800 mA, 15 V | SOT-223, TO-252, TO-263 | 36 |
| TLV767 | 1 A, 16 V | WSON-6, HVSSOP-8, SOT-23-5 | 23 |
| LM3480 | 100 mA, 30 V | SOT-23-3 | 8 |

### Negative regulators

| Series | What it is | Output | Packages | Parts |
|---|---|---|---|---|
| TPS7A30 | 200 mA, -35 V, **15.1 uVrms** | adj -1.18 to -33 V | HVSSOP-8, VSON-8 | 6 |
| TPS7A33 | 1 A, -35 V, **16 uVrms** | adj -1.18 to -33 V | VQFN-20 | 3 |
| TPS723 | 200 mA, -10 V, 60 uVrms | adj -1.186 to -10 V, fixed -2.5 V | SOT-23-5, SOT-23-THIN-5, WSON-6 | 8 |
| LM2991 | 1 A, -26 V | adj -3 to -24 V | TO-263-5 | 2 |

Their symbols are `U_LDO_NEG_*`, voltages carry their sign and currents are magnitudes.

Symbols are in `TI_LDO`, footprints in `TI_Packages`. The footprint names end in TI's own
drawing name: `SOT-23-5_TI_DBV0005A`.

Left out: TO-220, and the 8-pin SON versions of LM1117 and TLV1117. Also TPS72301DBVT (obsolete),
TPS72301DDCR and TPS72301DRVR (not recommended for new designs).

## What a part looks like

`TPS7A2033PDBVR`: Spec `3.3V 300mA LDO`, with Vout, Vin, Iout, Accuracy, Dropout, Iq, Noise, PSRR,
Package, Operating temperature, Marking and the datasheet link as fields. `Pinout` lists every pin and
is what the parts search compares before it calls something a replacement.

Pins with the same name are stacked on one position; only the first is visible. NC and DNC pins are hidden.

## Where the data comes from

| File | Source |
|---|---|
| `data/parts/*.csv` | Packaging table of each datasheet: part number, package, status, marking |
| `data/series.toml` | Ratings and pinouts, with notes on the test conditions |
| `data/packages.toml` | TI's "EXAMPLE BOARD LAYOUT" and stencil drawings |
| `data/outlines.toml` | TI's "PACKAGE OUTLINE" drawings, for the 3D models |
| `datasheets/` | The current revisions, checked 2026-12-23 |

The TO-263-5 land is the "land pattern recommendation" of TI's KTT0005B mechanical drawing, mirrored.

## How it is generated

```sh
python parts/ldo/ti/generate.py       # symbols, footprints
python parts/ldo/ti/make_models.py    # missing 3D models (needs cadquery-ocp)
```

**Courtyard** hugs the part at 0.25 mm, with rounded corners. The space between the legs counts as part
of it; the notches beside pads and tabs stay free. The pin 1 triangle sits just outside.

**3D models** are drawn from TI's outline drawings, at the middle of the tolerances. Bend radii, draft
angles and the height of the leads at the body are scaled off the drawing. TO-263 (KTT0003A) uses the
KTT0003B outline.

**Footprints** follow TI's drawings, including the copper that runs under the solder mask on X2SON
and HVSSOP, and the thermal vias. Large thermal pads and tabs get their paste in several windows.

## What was checked

- All 206 part numbers against the datasheets of 2026-12-23: status, package, pins, marking, temperature.
- Every pinout, by eye, against the datasheet's pin table.
- Every pad against TI's board layout drawing.
- All footprints pass `tools/check_footprints.py`.
- Nothing has been opened in KiCad itself yet.

## Lettering

The library models are blank. `mark_models.py` makes copies with the chip's name and what it is on top, in Minecraft's font,
for the parts on a board (`--pcb board.kicad_pcb`) or the ones you name (`--mpn`). It is our own lettering, not the real marking.

## Check before use

- **TPS723 in WSON-6 (DRV):** TI doesn't say what the thermal pad connects to. It is its own pin, `EP`;
  don't assume ground on a negative rail without checking.
- **TPS723:** a new and a legacy chip share each part number. Dropout (280 mV) and Iq (130 uA) are the
  legacy ones.
- **LM2991:** the tab (pad 6) is at input potential, not ground. ON/OFF high switches it off.
- **TPS7A33 input:** page 1 says -36 V, the electrical table -35 V. The fields use -35 V.
- **TLV1117:** TI ships two different chips under one part number; only the label tells them apart.
  Iq (5 mA) and dropout (1.2 V) are those of the older, worse one.
- **TLV76780DBVR:** the code means 8.0 V, but the datasheet's fixed range ends at 6.6 V.
- **TLV1117 in TO-263 (KTT0003A):** TI publishes no land pattern for it. The one of KTT0003B is used.
