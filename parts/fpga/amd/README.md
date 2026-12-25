# AMD Artix-7 FPGAs

Every Artix-7 symbol KiCad has: 27 symbols, 10 footprints, 10 models.

```sh
python parts/fpga/amd/generate.py
python parts/fpga/amd/make_models.py
```

| Footprint | Package | Dies |
|---|---|---|
| `Xilinx_CPG236` | wire bond, 10 mm, 0.5 mm pitch, 238 balls | 15T, 35T, 50T |
| `Xilinx_CSG324`, `Xilinx_CSG325` | wire bond, 15 mm, 0.8 mm | 15T to 100T; 15T to 50T |
| `Xilinx_FTG256` | wire bond, 17 mm, 1.0 mm | 15T to 100T |
| `Xilinx_FGG484` | wire bond, 23 mm, 1.0 mm | 15T to 100T |
| `Xilinx_FGG676` | wire bond, 27 mm, 1.0 mm | 75T, 100T |
| `Xilinx_SBG484` | bare die flip chip, 19 mm, 0.8 mm | 200T |
| `Xilinx_FBG484`, `Xilinx_FBG676` | bare die flip chip, 23 and 27 mm, 1.0 mm | 200T |
| `Xilinx_FFG1156` | flip chip with a lid, 35 mm, 1.0 mm | 200T |

## Source

The symbols and footprints are **KiCad's own**, from the `kicad-symbols` and `kicad-footprints` 10.0.9 packages
(`data/kicad/`), under KiCad's library licence (CC-BY-SA 4.0 with its design exception,
https://www.kicad.org/libraries/license/). `generate.py` only fills in each symbol's Footprint field and points the
footprints at the models here.

There are no per-speed-grade part symbols: set `Value` to the orderable number (such as XC7A100T-2FGG484I) on your schematic.
So the parts search and the database library don't list these.

The ball names of the XC7A100T-FGG484 symbol match AMD's `xc7a100tfgg484pkg.txt` on all 484 balls. The other symbols were
not compared with AMD's files. The 15T, 35T and 50T FGG484 symbols have 449 pins: the other 35 balls (bank 13 and its
supply) have no pin.

## 3D models

- **FBG484** is `data/XC7A200T-2FBG484.step`, from the klein-star-ein board.
- **SBG484 and FBG676** take the die, underfill and capacitors of that model and put them on their own substrate.
- **The others** are drawn from `data/packages.toml`: a moulded cap, or a lid for the FFG1156. Balls are twelve-sided to
  keep the files light, and sit under the footprint's pads.

The library models are blank. `mark_models.py` makes copies with the die name, logic cells, DSP slices, block RAM, GTPs,
I/O and a QR code (`data/qr.txt`, a link to https://youtu.be/dQw4w9WgXcQ) on top, the code in the lower left corner. It is our own marking, not AMD's.
Logic cells, DSP and block RAM are in `data/dies.toml`; GTPs and I/O are counted from the symbol.

## Check before use

- **Every model dimension other than body size and pitch is assumed**: heights, ball sizes, mould cap, chamfers and lid.
  AMD's drawings (UG475, PK081) have them in figures that were not read. Don't rely on them for a heatsink or a case.
- **The part layout on SBG484 and FBG676** is copied from the FBG484, not from a picture or drawing of those packages.
