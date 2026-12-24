# TI USB PD sink controller

| Part number | What it does | Package |
|---|---|---|
| TPS25730SRSMR | Asks a USB-C source for 5 to 20 V at up to 5 A and switches it on through two external N-MOSFETs | VQFN-32 4x4 |

Four resistor dividers set voltage and current, there is nothing to program. The template for it is `usb/pd/TPS25730S` in
[kicad-template-tools](https://github.com/zbigos/kicad-template-tools).

## What a part looks like

`TPS25730SRSMR` from `TI_USB`: the gate drivers are on top, for MOSFETs drawn above the chip. GND, VBUS and RESERVED are
stacked, pin 33 (the thermal pad) is in the GND stack.

## Where the data comes from

| What | Source |
|---|---|
| Pins, limits | `datasheets/tps25730.pdf`, SLVSGP9, October 2023: table 5-2, p. 7 and 9 |
| Land pattern, stencil | drawing RSM0032B 4219108/B in the same file, p. 68 to 70 |
| Status | the file's package addendum of 6 February 2026: active. DigiKey, 2026-12-24: active, 6,349 in stock |

## How it is generated

```sh
python parts/usb/ti/generate.py
python parts/usb/ti/make_models.py    # needs cadquery-ocp
```

Shared with FTDI and the EEPROMs: `common/ic.py`.

## Check before use

- **The TPS25730D** has the switch inside and other pins. It is not in this library.
- **3D model drawn from the outline**, not TI's own.
- **Thermal vias:** the footprint has none. Place your own under the pad; TI draws five of 0.2 mm.
