# Abracon power inductors

One part, `AOTA-B201610S3R3-101-T`: 3.3 uH, 2.0 x 1.6 x 1.0 mm, moulded, **polarized**.

## What a part looks like

Visible `Spec` is `3.3uH 2.1A`, the lower of Isat and Iheat. `Isat` and `Iheat` hold the
datasheet's "Max" column, which is the lower one; `Isat typ` and `Iheat typ` hold the typical values.

**Polarity.** Pin 1 is the end with the white dot. It is marked by a dot on the symbol, on the
silkscreen beside pad 1, on `F.Fab` and on the 3D model.

## Where the data comes from

`data/parts.toml`, read off the [datasheet](https://abracon.com/datasheets/AOTA-B201610S3R3-101-T.pdf),
revision A, 9/13/2024. Production status (Active) is from the part's page on abracon.com.

## How it is generated

```sh
python parts/inductors/abracon/generate.py       # symbols, footprints
python parts/inductors/abracon/make_models.py    # missing 3D models (needs cadquery-ocp)
```

The 3D model is drawn from the datasheet dimensions. Abracon offers a STEP file, which is not used.

## Check before use

- **Isat is for a 30 % drop in inductance**; the Vishay parts use 20 %.
- **The datasheet numbers the pins nowhere.** Pin 1 = dot is this library's choice. Its drawing
  labels the dot end "+", with the current entering there.
- The size and position of the dot and the terminal thickness are scaled off the drawing.
- The datasheet PDF is not in `datasheets/` yet.
- Nothing has been opened in KiCad yet.
