# TE Connectivity SFP+ cages

Press-fit SFP+ cages with EMI springs, for 1, 2 and 4 ports side by side. The connectors that go inside, UE76, are in
[`amphenol`](../amphenol/).

| Part number | Ports | Holes | PCB thickness |
|---|---|---|---|
| 2007198-1 | 1x1 | 20 | |
| 2007263-1 | 1x2 | 25 | 2.25 mm |
| 2007132-1 | 1x4 | 46 | 2.25 mm |

How to place a cage with its connectors: [see Amphenol](../amphenol/README.md#placing-a-cage-and-its-connectors).

## What a part looks like

`2007263-1` from `TE_SFP`: one pin, `SHIELD`, for all pads of the cage. `Ports`, `Termination`, `PCB thickness` and
`Operating temperature` are fields.

## Where the data comes from

**TE's drawings could not be downloaded where this was built, so `datasheets/` is missing.**

| What | Source |
|---|---|
| Holes, pads, outline, board edge | CERN's KiCad libraries, which have a footprint for each of the three part numbers. In [`common/sfp_layout.toml`](../../../common/sfp_layout.toml) |
| Part numbers, temperature, PCB thickness, length, height | web search extracts of te.com, DigiKey and distributors, 2026-12-24 |
| Status | active: DigiKey for 2007263-1 and 2007132-1, TE for 2007198-1, 2026-12-24 |

The holes and drills are the same as in Amphenol's drawings of its own SFP+ cages, for all three. So the boards take either
make: 2007198-1 or U77-A1618-2001, 2007263-1 or U77-A261M-2081, 2007132-1 or U77-A461M-2081.

## How it is generated

```sh
python parts/connectors/te/generate.py
python parts/connectors/te/make_models.py    # needs cadquery-ocp
```

## Check before use

- **TE's own drawings were not read**, see above. Press-fit holes have a tolerance that a footprint can't hold: see TE's application specification 114-13120 for the drill and plating.
- **PCB thickness:** 2.25 mm is TE's recommendation for the ganged cages, which also fits cages on both sides. For one side,
  114-13120 allows 1.5 mm.
- **Solder the connectors first**, then press the cage on (114-13120).
- **3D models are plain drawings** with the right outline and pins, not TE's own.
