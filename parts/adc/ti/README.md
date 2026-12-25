# TI ADS1299 EEG front ends

ADS1299-4, ADS1299-6 and ADS1299: 4-, 6- and 8-channel 24-bit ADCs, TQFP-64 (PAG).
7 orderable part numbers, 3 base symbols, 1 footprint.

```sh
python parts/adc/ti/generate.py
python parts/adc/ti/make_models.py
```

| Source | What was taken from it |
|---|---|
| `datasheets/ads1299.pdf` (SBAS499C) | pin-out, ratings, part numbers, package outline (MTQF006A) |
| `datasheets/pm0064a.pdf` (4215162/A) | pad size and position |

## Symbol units

| Unit | Contents |
|---|---|
| A | analog: inputs, SRB, bias, reference, VCAP, AVDD/AVSS; drawing of the MUX, PGAs, ADCs and bias amplifier |
| B | digital: SPI, control, clock, GPIO, DVDD/DGND; NC pins (hidden); drawing of SPI, control and clock selection |

Power pins are not stacked: the datasheet asks for decoupling at them. The drawing is simplified from
the block diagram (datasheet 9.2) and the input multiplexer (figure 18).

## Lettering

The library models are blank. `mark_models.py` makes copies with the chip's name and what it is on top, in Minecraft's font,
for the parts on a board (`--pcb board.kicad_pcb`) or the ones you name (`--mpn`). It is our own lettering, not the real marking.

## Check before use

- **Land pattern:** the datasheet has none for PAG. The pads are TI's example layout for
  PM0064A (LQFP-64), which has the same body size, pitch, lead span, width and foot.
- **4 and 6 channel symbols:** pins for the missing channels are named `NA_IN..`.
  Connect unused analog inputs to AVDD (datasheet 10.1.1).
- **Pins to leave open:** 27, 29 and 64 (hidden on unit B). **RESV1 (31)** goes to DGND.
- **3D model** is drawn from the outline drawing, not a TI file. No solder model.
