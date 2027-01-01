# 3D-printed isolation barrier parts

| Name | What | Barrier |
|---|---|---|
| OptoLink_TSAL6200_BPW85C | Vishay TSAL6200 IR LED and BPW85C phototransistor facing each other through a 10/8 mm acrylic tube | 184 mm of bare tube between the holders |
| RodTransformer_ROD10-200 | Ferroxcube ROD10/200-4B1 ferrite rod potted in epoxy in a 20/16 mm acrylic tube, two printed bobbins of 40 turns | 100 mm between the coils |

Both tubes are 208 mm long and sit in rounded-A holders, each screwed to the board with M3 screws from below into
two heat-set inserts. They were made for [IsoTherm](https://github.com/zbigos/isotherm), a thermocouple reader at
up to 25 kV; the CadQuery scripts that make the printed parts are in its `hw/mech/`.

These are assemblies, not orderable parts: `Value` is the assembly's name and the `Contents` field lists what to buy
and print.

## Placing it

The tube lies along x, centred on the origin.

| Footprint | Pads |
|---|---|
| OptoLink_TSAL6200_BPW85C_Tube208mm | 1 anode, 2 cathode (LED, -x end); 3 collector, 4 emitter (phototransistor, +x end); leads splayed to 5.08 mm |
| Transformer_Rod_ROD10-200_Tube208mm | 1 start, 2 finish (primary, -x); 3 start, 4 finish (secondary, +x); wire ends 12 mm apart |

Pads are 2.5 mm on 1.0 mm drills. The four NPTH holes (3.2 mm) take the M3 screws.

## What a part looks like

Two units per symbol, for the two sides of the barrier: `U_OptoLink_Tube` has the LED (unit A) and the
phototransistor (unit B); `T_Rod_Transformer` has the primary (unit A) and the secondary (unit B).

## Where the data comes from

| What | Source |
|---|---|
| Geometry, pads, holes | zbigos/isotherm `hw/mech/optical_link.py`, `transformer.py`, `holders.py` |
| 3D models | exported by those scripts, in `vendor_step/`; already in the footprint's axes |
| TSAL6200, BPW85C body sizes | estimates, # CHECK: against the Vishay datasheets |
| LED and phototransistor lead order | # CHECK: against the Vishay datasheets |
| Status | TSAL6200: Mouser, active. BPW85C: distributors list it as active, two RS pages as being discontinued. ROD10/200-4B1: Farnell, in stock |

## How it is generated

```sh
python parts/isolation/printed/generate.py
python parts/isolation/printed/make_models.py    # needs cadquery-ocp
```

## Check before use

- **Air in the tube:** the rod floats at about half the barrier voltage. Pot the rod so no air is left between it and
  the tube, or the gap will corona.
- **Creepage** runs along the outside of the tube and over the board: keep the board slotted or bare between the
  two ends.
- **Coil drive** is not characterised: tune the primary's series capacitor on the bench.
