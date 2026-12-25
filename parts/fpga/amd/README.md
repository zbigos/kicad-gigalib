# AMD Artix-7 and Kintex-7 FPGAs

Every symbol KiCad has for these families: 45 symbols (27 Artix-7, 18 Kintex-7), 22 footprints, 22 models.

```sh
python parts/fpga/amd/generate.py
python parts/fpga/amd/make_models.py
```

| Footprint `Xilinx_...` | Package | Devices |
|---|---|---|
| `CPG236`, `CSG324`, `CSG325`, `FTG256` | wire bond, 10 to 17 mm | Artix-7 |
| `FGG484`, `FGG676` | wire bond, 23 and 27 mm, chamfered mould cap | Artix-7 |
| `SBG484`, `FBG484`, `FBG676` | bare die, 19 to 27 mm | XC7A200T |
| `FBG484_<die>`, `FBG676_<die>`, `FBG900_<die>` | bare die, 23 to 31 mm | Kintex-7, one per die |
| `FFG900`, `FFG1156`, `FFG1156_K7` | stamped lid, 27, 30.7 and 31 mm | XC7K325T/410T; XC7A200T; XC7K420T/480T |
| `FFG676`, `FFG901` | flat lid to the edges | Kintex-7 |

Footprints of one package differ only in their 3D model, because the die or the lid differs.

Production: AMD states 7 series availability through 2040
([blog](https://www.amd.com/en/blogs/2024/amd-supports-new-long-lifecycle-fpga-designs-thro.html)).
Single orderable part numbers were not checked.

## Source

The symbols and footprints are **KiCad's own**, from the `kicad-symbols` and `kicad-footprints` 10.0.9 packages
(`data/kicad/`), under KiCad's library licence (CC-BY-SA 4.0 with its design exception,
https://www.kicad.org/libraries/license/). `generate.py` only fills in each symbol's Footprint field and points the
footprints at the models here.

There are no per-speed-grade part symbols: set `Value` to the orderable number (such as XC7A100T-2FGG484I) on your schematic.
So the parts search and the database library don't list these.

Every symbol pin has a pad. The ball names of the XC7A100T-FGG484 symbol match AMD's `xc7a100tfgg484pkg.txt` on all
484 balls; the other symbols were not compared with AMD's files. Where a die has fewer pins than the package has balls
(such as the 15T to 50T in FGG484), the spare balls have no pin.

## 3D models

Drawn from the nominal values in AMD UG475 v1.20; `data/packages.toml` names the page for each package. From the
drawings: body size, overall and ball height, ball diameter, die size, mould cap width, stamped lid width, and the
capacitor positions on the Kintex-7 bare die packages (read off the figures into `data/capacitors.toml`).

**Not from a drawing**, so don't rely on them: how the height splits between substrate and cap or lid on the wire bond
and lidded packages, the mould chamfer size, lid rim and step shapes, pin 1 and dimple positions, underfill (shape and colours copied from the klein-star-ein model), capacitor
sizes, and the capacitors on the Artix-7 bare die packages (taken from `data/XC7A200T-2FBG484.step`, the klein-star-ein
model). The flat lids are drawn solid; the drawing shows a recess under them.

The library models are blank. `mark_models.py` makes copies with the die name, logic cells, DSP slices, block RAM,
transceivers, I/O and a QR code (`data/qr.txt`, a link to https://youtu.be/dQw4w9WgXcQ) on top, the code in the lower
left corner. It is our own marking, not AMD's. On bare dies the code is inverted (white modules on the
silicon), which not every scanner reads. Logic cells, DSP and block RAM are in `data/dies.toml`; transceivers and
I/O are counted from the symbol.
