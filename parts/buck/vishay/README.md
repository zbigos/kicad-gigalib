# Vishay microBUCK regulators

All 30 parts of [Vishay's integrated microBUCK table](https://www.vishay.com/en/power-ics/integrated-microbuck/)
(read 2026-12-25), 33 order codes: SiC431 has four.

| Parts | Vin | Iout | Footprint |
|---|---|---|---|
| SiC431A to D | up to 24 V | 24 A | MLP44-24L |
| SiC437A to D, SiC438A to D | up to 28 V | 12 A, 8 A | MLP44-24L |
| SiC448 | 4.5 to 45 V | 6 A | MLP55-27L |
| SiC461 to 464 | 4.5 to 60 V | 10 to 2 A | MLP55-27L |
| SiC466 to 469 | 4.5 to 60 V | 10 to 2 A | MLP55-27L BWL |
| SiC471 to 474, SiC476 to 479 | 4.5 to 55 V | 12 to 3 A | MLP55-27L BWL |
| SiC450, 451, 453 (PMBus) | 4.5 to 20 V | 40, 25, 15 A | MLP34-57 |
| SiC454 (PMBus) | 4.5 to 20 V | 12 A | MLP29-55 |

## What a part looks like

`SiC461ED-T1-GE3` from `Vishay_Buck`: supply, settings and bias pins on the left, switch node, feedback and status on the
right, AGND and PGND below. Pins of one signal are stacked. There are five base symbols: SiC43x (with 431), SiC46x
(with 448 and 471 to 474), SiC466 (with 476 to 479), SiC45x and SiC454.

## Where the data comes from

| What | Source |
|---|---|
| Pins, order codes, ratings | the datasheets in `datasheets/`, p. 2 to 4 |
| Land patterns | Vishay drawings 78231, 74550, 61822, 62187 (in the datasheets) and 62098 (`datasheets/land_mlp29-55.pdf`) |
| Status | Vishay's table and datasheets carry no NRND or obsolete mark (2026-12-25) |

The copper of all five footprints was compared with the undimensioned figure of each land drawing: edges agree to 0.02 mm.

## How it is generated

```sh
python parts/buck/vishay/generate.py
python parts/buck/vishay/make_models.py    # needs cadquery-ocp
```

A shape that covers several pins (VIN, SW and so on) is cut into one pad per pin number, edge to edge.

## Check before use

- **Stencil and vias:** Vishay gives neither. Large pads are pasted in windows (64 % cover), small ones in full,
  and there are no thermal vias.
- **Lands differ inside MLP55-27L.** SiC448 and 46x use drawing 74550; SiC466 to 479 use the newer 61822, with shorter
  leads and a long pin 15.
- **3D models are drawn** from the body size and the land pattern, not Vishay's own.
- **Some datasheets are old** (SiC431: 2018). Compare with vishay.com before a design.
