# TI logic

SN74LVC244A, an octal buffer with 3-state outputs. 9 orderable part numbers, 3 base symbols, 6 footprints.

```sh
python parts/logic/ti/generate.py
python parts/logic/ti/make_models.py
```

| Part | Package | Footprint |
|---|---|---|
| SN74LVC244ARWPR | X1QFN-20, 2.5x3.3 mm | `X1QFN-20-2.5x3.3_TI_RWP0020A` |
| SN74LVC244ARKSR | VQFN-20, 2.5x4.5 mm | `VQFN-20-2.5x4.5_TI_RKS0020C` |
| SN74LVC244ADGSR | VSSOP-20, 0.5 mm pitch | `VSSOP-20-3.0x5.1_TI_DGS0020A` |
| SN74LVC244APW, APWR, APWT | TSSOP-20 | `TSSOP-20-4.4x6.5_TI_PW0020A` |
| SN74LVC244ADBR | SSOP-20 | `SSOP-20-5.3x7.2_TI_DB0020A` |
| SN74LVC244ADW, ADWR | SOIC-20, wide | `SOIC-20-7.5x12.8_TI_DW0020A` |

Supply 1.65 to 3.6 V, inputs up to 5.5 V at any supply, so it also shifts levels down. All are Active in the addendum of
21 October 2026. `data/logic.toml` holds the pins and the packages; everything is from the datasheet, `sn74lvc244a.pdf`
(SCAS414AG).

## Symbols

One unit. The three base symbols are for the leaded packages, for the RKS (with the thermal pad), and for the RWP, whose
pins are numbered differently.

## Left out

- **RGY, DGV, NS and N packages** (VQFN 3.5x4.5, TVSOP, SOP, PDIP), Active too: the datasheet has no land pattern for them.
- **Part numbers ending in E4, G3, G4, .A or .B**: the same chip and package with another finish or label.
- **SN74LVC244A-Q1**, which has a datasheet of its own.

## Lettering

The library models are blank. `mark_models.py` makes copies with the chip's name and what it is on top, in Minecraft's font,
for the parts on a board (`--pcb board.kicad_pcb`) or the ones you name (`--mpn`). It is our own lettering, not the real marking.

## Check before use

- **Thermal pad (pin 21).** TI says to solder it, but not which net it belongs to. The pin is passive; GND is the usual choice.
- **Inputs must not float**, the datasheet says. Tie unused ones to VCC or GND.
- **The 3D models** are drawn from the outline drawings, not TI files. No solder models.
