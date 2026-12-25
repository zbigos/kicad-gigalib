# Micron DDR3L SDRAM

MT41K512M8DA-107:P, 4 Gbit (512M x 8) in the 8 x 10.5 mm FBGA-78. 1 orderable part number, 1 base symbol, 1 footprint.

```sh
python parts/sdram/micron/generate.py
python parts/sdram/micron/make_models.py
```

## Footprint

The pads are **not** a Micron land pattern. They are 0.33 mm round NSMD pads with a 0.43 mm mask opening, which leaves
room for two 0.09 mm traces with 0.10 / 0.09 / 0.10 mm clearances between balls. Check that your fab can do that.

## Lettering

The library model is blank. `mark_models.py` makes a copy with lettering in Minecraft's font, as for the other ICs.

## Check before use

- **There is no Micron datasheet in `datasheets/` yet**, and the symbols have no datasheet link. The ball map and pads
  are those of the [klein-star-ein](https://github.com/zbigos/klein-star-ein) board. Voltage, temperature, body size and
  height are from distributor listings.
- **Production status is not checked** against a Micron page.
- **3D model:** ball size (0.45 mm) and standoff (0.35 mm) are guesses; height is taken as 1.2 mm.
