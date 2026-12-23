# TI linear regulators (LDOs)

212 orderable part numbers, all active.

| Series | What it is | Packages | Parts |
|---|---|---|---|
| TPS7A20 | 300 mA, 6 V, 7 uVrms | SOT-23-5, X2SON-4, DSBGA-4 | 87 |
| TLV1117 | 800 mA, 15 V | SOT-223, TO-252, TO-263 | 52 |
| LM1117 | 800 mA, 15 V | SOT-223, TO-252, TO-263 | 36 |
| TLV767 | 1 A, 16 V | WSON-6, HVSSOP-8, SOT-23-5 | 23 |
| LM3480 | 100 mA, 30 V | SOT-23-3 | 8 |
| TPS7A47 | 1 A, 35 V, 4 uVrms | VQFN-20 | 6 |

Symbols are in `TI_LDO`, footprints in `TI_Packages`. The footprint names end in TI's own
drawing name: `SOT-23-5_TI_DBV0005A`.

Left out: TO-220, and the 8-pin SON versions of LM1117 and TLV1117.

## What a part looks like

`TPS7A2033PDBVR`: Spec `3.3V 300mA LDO`, with Vout, Vin, Iout, Accuracy, Dropout, Iq, Noise, PSRR,
Package, Operating temperature, Marking and the datasheet link as fields. `Pinout` lists every pin and
is what the parts search compares before it calls something a replacement.

Pins with the same name are stacked on one position; only the first is visible.

## Where the data comes from

| File | Source |
|---|---|
| `data/parts/*.csv` | Packaging table of each datasheet: part number, package, status, marking |
| `data/series.toml` | Ratings and pinouts, with notes on the test conditions |
| `data/packages.toml` | TI's "EXAMPLE BOARD LAYOUT" and stencil drawings |
| `data/outlines.toml` | TI's "PACKAGE OUTLINE" drawings, for the 3D models |
| `datasheets/` | The current revisions, checked 2026-12-23 |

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

- All 212 part numbers against the datasheets of 2026-12-23: status, package, pins, marking, temperature.
- Every pinout, by eye, against the datasheet's pin table.
- Every pad against TI's board layout drawing.
- All footprints pass `tools/check_footprints.py`.
- Nothing has been opened in KiCad itself yet.

## Check before use

- **TLV1117:** TI ships two different chips under one part number; only the label tells them apart.
  Iq (5 mA) and dropout (1.2 V) are those of the older, worse one.
- **TLV76780DBVR:** the code means 8.0 V, but the datasheet's fixed range ends at 6.6 V.
- **TLV1117 in TO-263 (KTT0003A):** TI publishes no land pattern for it. The one of KTT0003B is used.
