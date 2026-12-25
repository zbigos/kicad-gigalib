# TI analog multiplexers

TMUX1109 in the UQFN-16 (RSV). 1 orderable part number, 1 base symbol, 1 footprint.

```sh
python parts/mux/ti/generate.py
python parts/mux/ti/make_models.py
```

| Part | Switches | Supply | On-resistance | Leakage, channel on | Datasheet |
|---|---|---|---|---|---|
| TMUX1109RSVR | differential or dual 4:1 | 1.08 to 5.5 V, or up to ±2.75 V | 1.8 Ohm typical | 0.1 nA max at 25 °C | `tmux1109.pdf` (SCDS406A) |

`data/mux.toml` holds the pins, the values and the package. The part is Active in the datasheet's addendum. The values
are those for ±2.5 V at 25 °C.

## Symbol

The inputs are grouped by output, S1A to S4A and S1B to S4B. A0 and A1 switch both groups together. The drawing shows
all switches open, as with EN low.

## Left out

- **TMUX1109PWR**, the same chip in a TSSOP-16.

## Lettering

The library models are blank. `mark_models.py` makes copies with the chip's name and what it is on top, in Minecraft's font,
for the parts on a board (`--pcb board.kicad_pcb`) or the ones you name (`--mpn`). It is our own lettering, not the real marking.

## Check before use

- **Logic levels on a bipolar supply.** At ±2.5 V, VIH is specified from 1.2 to 2.75 V. Section 6.3.4 allows up to 5.5 V
  above VSS, which is +3.0 V, so 3.3 V logic is too high.
- **VSS goes to GND** with a single supply.
- **The 3D model** is drawn from the outline drawing, not a TI file. No solder model.
