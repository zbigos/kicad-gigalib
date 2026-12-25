# TI op amps

OPAx350 (38 MHz, ADC driver), OPAx376 (precision, low noise) and TLV900x (general purpose).
53 orderable part numbers, 9 base symbols, 12 footprints.

```sh
python parts/opamp/ti/generate.py
python parts/opamp/ti/make_models.py
```

| Series | Parts | Packages | Datasheet |
|---|---|---|---|
| OPA350, OPA2350, OPA4350 | 14 | SOIC-8/14, VSSOP-8, SSOP-16 | `opa350.pdf` |
| OPA376, OPA2376, OPA4376 | 20 | SOT-23-5, SC70-5, SOIC-8, VSSOP-8, TSSOP-14 | `opa376.pdf` |
| TLV9001, TLV9002, TLV9004 | 19 | SC70, SOT-23, SOIC, VSSOP, TSSOP | `tlv9001.pdf` |

`data/parts.csv` holds the orderables from each datasheet's addendum. Land patterns and outlines
are TI's; `common/ti_ic.py` has them with their drawing numbers.

## Left out

- **Last Time Buy:** OPA350EA/250, /250G4, /2K5G4, OPA350UA, UAG4, OPA4350EA/250, /250G4, OPA4350UA, UAG4.
- **Packages not drawn:** DSBGA, X2SON, WSON, X2QFN, WQFN, and SOT-23-14 (DYY).

## Lettering

The library models are blank. `mark_models.py` makes copies with the chip's name and what it is on top, in Minecraft's font,
for the parts on a board (`--pcb board.kicad_pcb`) or the ones you name (`--mpn`). It is our own lettering, not the real marking.

## Check before use

- **TLV9001 has two pin-outs in the same package** (the U and T suffixes). Each part points at its own base symbol.
- **3D models** are drawn from the outline drawings, not TI files. No solder models.
