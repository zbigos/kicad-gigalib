# AMD Artix-7 FPGAs, 484 balls

7 symbols, 3 footprints, 3 models.

```sh
python parts/fpga/amd/generate.py
python parts/fpga/amd/make_models.py
```

| Symbol | Footprint | Package |
|---|---|---|
| XC7A15T-, XC7A35T-, XC7A50T-, XC7A75T-, XC7A100T-FGG484 | `Xilinx_FGG484` | wire bond, moulded, 23 mm, 1.0 mm pitch |
| XC7A200T-FBG484 | `Xilinx_FBG484` | bare die flip chip, 23 mm, 1.0 mm pitch |
| XC7A200T-SBG484 | `Xilinx_SBG484` | bare die flip chip, 19 mm, 0.8 mm pitch |

## Source

The symbols and footprints are **KiCad's own**, from the `kicad-symbols` and `kicad-footprints` 10.0.9 packages
(`data/kicad/`), under KiCad's library licence (CC-BY-SA 4.0 with its design exception,
https://www.kicad.org/libraries/license/). `generate.py` only fills in each symbol's Footprint field and points the
footprints at the models here.

There are no per-speed-grade part symbols: set `Value` to the orderable number (such as XC7A100T-2FGG484I) on your schematic.
So the parts search and the database library don't list these.

The ball names of the XC7A100T symbol match AMD's `xc7a100tfgg484pkg.txt` on all 484 balls. The 75T and both 200T symbols
have the same names as the 100T. The 15T, 35T and 50T symbols have 449 pins: the other 35 balls (bank 13 and its supply)
have no pin.

## 3D models

- **FBG484** is `data/XC7A200T-2FBG484.step`, from the klein-star-ein board.
- **SBG484** takes the die, underfill and capacitors of that model and puts them on a 19 mm substrate.
- **FGG484** is drawn from `data/packages.toml`: a moulded cap with chamfered corners.

The library models are blank. `mark_models.py` makes copies with the die name on top.

## Check before use

- **Every height in the FGG484 model, and the SBG484's ball and standoff, is assumed.** AMD's package drawings (PK081,
  UG475) have them in figures that were not read. Don't rely on them for a heatsink or a case.
- **The FGG484 mould cap** (20 mm square, 2.1 mm chamfers) is assumed too.
- **The SBG484's part layout** is copied from the FBG484, not taken from a picture or drawing of the SBG484.
- **The XC7A75T and smaller symbols** were not compared with AMD's pinout files.
