# Laird board level shields

The two-piece BMI-S shields 201 to 207: a soldered frame and a snap-on cover, ordered separately.

| Size | Frame (mm) | Frame height | Parts | Land taken from |
|---|---|---|---|---|
| 201 | 13.66 x 12.70 | 2.54 | -F, -C | catalogue p. 7 |
| 202 | 16.50 x 16.50 | 3.60 | -F, -C | catalogue p. 8 |
| 203 | 26.21 x 26.21 | 5.08 | -F, -C | drawing BMI-S-203-F rev D |
| 204 | 32.00 x 32.00 | 6.00 | -F, -C | catalogue p. 10 |
| 205 | 38.10 x 25.40 | 6.00 | -F, -C | catalogue p. 11 |
| 206 | 36.83 x 33.68 | 5.08 | -F, -C, -CNH | catalogue p. 12 and drawing BMI-S-206-SALES |
| 207 | 44.37 x 44.37 | 9.75 | -F, -C | drawing BMI-S-207-SALES |

## Where the data comes from

`datasheets/`: Laird's board level shields catalogue and the drawings for 203, 206 and 207, read into
`data/shields.toml`. The documents don't mark any of these sizes as not recommended or obsolete;
Laird's product pages were not checked.

## How it is generated

```sh
python parts/shields/laird/generate.py      # symbols, footprints
python parts/shields/laird/make_models.py   # 3D models
```

**Symbols**: a frame has one pin, `Shield`, for ground. A cover has no pin and no footprint; place it
next to its frame so that it lands in the BOM.

**Footprints**: Laird's land, 1.0 mm wide, L-shaped in the corners, every pad numbered 1. The courtyard is
a **ring**: parts can be placed inside the shield without a courtyard error. Check their height yourself
against the frame and its cross braces. No solder models.

**3D models**: drawn here, not Laird's. The frame shows by default; the cover is the footprint's second
model, hidden until you tick it in the footprint's 3D settings.

## Check before use

- **201 width**: the catalogue's tables say 12.10 mm, its drawing and land say 12.70. The drawing is used.
- **203 and 207**: the separate drawings give slightly different land from the catalogue (up to 0.2 mm);
  the drawings are used. There is no separate drawing here for 201, 202, 204 or 205.
- **205**: one pad run across the short side is 2.7 mm and the other two are 3.3 mm, as printed.
- **Models**: dimples, latches and lettering are left out, and the cover holes are only approximate. The
  cover material of 201 to 205 is taken as 0.13 mm.
