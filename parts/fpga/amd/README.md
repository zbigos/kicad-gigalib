# AMD Spartan-6, Artix-7 and Kintex-7 FPGAs

Every symbol KiCad has for these families: 90 symbols (45 Spartan-6, 27 Artix-7, 18 Kintex-7), 19 footprints, 19 models.

```sh
python parts/fpga/amd/generate.py
python parts/fpga/amd/make_models.py
```

| Footprint | Package | Families |
|---|---|---|
| `Xilinx_TQG144` | leaded, 20 mm, 0.5 mm pitch | Spartan-6 |
| `Xilinx_CPG196`, `Xilinx_CPG236` | wire bond, 8 and 10 mm, 0.5 mm | Spartan-6; Artix-7 |
| `Xilinx_CSG225`, `Xilinx_CSG324`, `Xilinx_CSG325`, `Xilinx_CSG484` | wire bond, 13 to 19 mm, 0.8 mm | Spartan-6; CSG324 also Artix-7, CSG325 only Artix-7 |
| `Xilinx_FTG256`, `Xilinx_FGG484`, `Xilinx_FGG676` | wire bond, 17 to 27 mm, 1.0 mm | Spartan-6, Artix-7 |
| `Xilinx_FGG900` | wire bond, 31 mm, 1.0 mm | Spartan-6 |
| `Xilinx_SBG484` | bare die flip chip, 19 mm, 0.8 mm | Artix-7 |
| `Xilinx_FBG484`, `Xilinx_FBG676`, `Xilinx_FBG900` | bare die flip chip, 23 to 31 mm, 1.0 mm | Artix-7 (not 900), Kintex-7 |
| `Xilinx_FFG676`, `Xilinx_FFG900`, `Xilinx_FFG901`, `Xilinx_FFG1156` | flip chip with a lid, 27 to 35 mm, 1.0 mm | Kintex-7; FFG1156 also Artix-7 |

Spartan-7, UltraScale and UltraScale+ are not here: KiCad has no symbols for them.

Production: AMD states 7 series availability through 2040 and Spartan-6 through at least 2030
([7 series](https://www.amd.com/en/blogs/2024/amd-supports-new-long-lifecycle-fpga-designs-thro.html),
[Spartan-6](https://www.amd.com/en/blogs/2023/amd-extends-spartan-6-product-lifecycle-through-at.html)).
Single orderable part numbers were not checked.

## Source

The symbols and footprints are **KiCad's own**, from the `kicad-symbols` and `kicad-footprints` 10.0.9 packages
(`data/kicad/`), under KiCad's library licence (CC-BY-SA 4.0 with its design exception,
https://www.kicad.org/libraries/license/). `generate.py` only fills in each symbol's Footprint field and points the
footprints at the models here.

**Five footprints are KiCad's footprint for another package with the same ball grid**, renamed: CPG196 (from CPGA196),
CSG225 (CSGA225), CSG484 (SBG484), FGG900 (FBG900) and FFG900/FFG901 (FFG900_FFG901). KiCad has none of its own for the
first four, so **check their pad sizes against AMD's** before use.

The TQG144 courtyard lines are reordered so `tools/check_footprints.py` can follow them; their geometry is KiCad's.

There are no per-speed-grade part symbols: set `Value` to the orderable number (such as XC7A100T-2FGG484I) on your schematic.
So the parts search and the database library don't list these.

Every symbol pin has a pad. The ball names of the XC7A100T-FGG484 symbol match AMD's `xc7a100tfgg484pkg.txt` on all
484 balls; the other symbols were not compared with AMD's files. Where a die has fewer pins than the package has balls
(such as the 15T to 50T in FGG484), the spare balls have no pin.

## 3D models

- **FBG484** is `data/XC7A200T-2FBG484.step`, from the klein-star-ein board.
- **SBG484, FBG676 and FBG900** take the die, underfill and capacitors of that model and put them on their own substrate.
- **The others** are drawn from `data/packages.toml`: a moulded cap, a lid for the FFG packages, or gull wing leads for
  the TQG144. Balls are twelve-sided to keep the files light, and sit under the footprint's pads.

The library models are blank. `mark_models.py` makes copies with the die name, logic cells, DSP slices, block RAM,
transceivers, I/O and a QR code (`data/qr.txt`, a link to https://youtu.be/dQw4w9WgXcQ) on top, the code in the lower
left corner. It is our own marking, not AMD's. Logic cells, DSP and block RAM are in `data/dies.toml`; transceivers and
I/O are counted from the symbol.

## Check before use

- **Every model dimension other than body size and pitch is assumed**: heights, ball sizes, mould cap, chamfers, lid and
  leads (the TQG144 also assumes a 22 mm span over them). AMD's drawings (UG475, UG385, PK081) were not read.
  Don't rely on them for a heatsink or a case.
- **The part layout on the bare die packages** is the XC7A200T-FBG484's, whatever die and package it is drawn on.
