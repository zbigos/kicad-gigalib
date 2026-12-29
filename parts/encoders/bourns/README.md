# Bourns PEC11R encoders

12 mm encoders with a push switch, pins at the back and a 6 mm metal shaft with a flat (`PEC11R-4xxxF-S`).

| Digit after the 4 | Detents | Pulses per turn |
|---|---|---|
| 0 | none | 12, 18, 24 |
| 1 | 18 | 18 |
| 2 | 24 | 12, 24 |
| 3 | 12 | 12, 24 |

Each comes with a 15, 20, 25 or 30 mm shaft, measured from the front of the body: 32 part numbers, 4 footprints.

## What a part looks like

`PEC11R-4215F-S0024` from `Bourns_Encoders`, footprint `Encoder_Bourns_PEC11R-4x15F-Sxxxx`. **A knob needs** a 6 mm bore for a flat to 4.5 mm.

**Swapping with KiCad's own.** The symbol has its pins where `Device:RotaryEncoder_Switch` has them, and the five pin holes are where
KiCad's Alps EC11E footprint has them. The mounting slots differ: Bourns asks for 1.8 mm wide ones, and the Alps slots are 1.5 mm.

## Where the data comes from

`datasheets/pec11r.pdf` (Bourns, rev. 04/26), read into `data/pec11r.toml`.

**Mounting slots:** Bourns draws rectangles of 2.6 x 1.8 mm. A routed slot has round ends, so these are 3.4 x 1.9 mm, for the 2.5 mm leg
to pass. That is our own choice. The pads are `MP`: they connect to nothing and aren't in the symbol.

**Switch pins:** Bourns' pin 1 is `S2` and pin 2 is `S1`, as in KiCad's footprint. The switch works either way round.

## How it is generated

```sh
python parts/encoders/bourns/generate.py
python parts/encoders/bourns/make_models.py    # needs cadquery-ocp
```

## Check before use

- **Part numbers** are every combination of the ordering table. The datasheet has no list of what is stocked, and gives no status.
- **3D model:** drawn from the datasheet, with the colours of its photo. The parts inside the overall size (plate, wafer, legs, thickness of
  the pins) are read off the drawing, and the thread is a stack of rings. The loose nut and washer are not drawn.
- **Hand soldering** is "not recommended" by Bourns: 260 °C for 3 s in a wave.
- **Left out:** the versions without a switch, with a knurled shaft or with side-facing pins.
