# Amphenol SFP connectors and cage

Two SFP host connectors and a single-port cage. For cages with 2 and 4 ports, see [TE Connectivity](../te/).

| Part number | What it is |
|---|---|
| UE75-A20-3000T | 20-contact host connector, 0.8 mm pitch, SMT, 0.76 um gold |
| UE75-A20-6000T | the same with 0.38 um gold |
| U77-A1118-200T | cage, 1x1, press-fit |

Distributors also write them without hyphens (UE75A203000T). The parts search finds both.

## Placing a cage and its connectors

Every cage and connector footprint, here and in [`te`](../te/), has its origin in the middle of port 1's connector:

1. Put the cage and the first connector on the same point, with the same rotation.
2. Put connector n at `(n - 1) * 14.25 mm` from there, towards the cage's other ports.

The module comes in from the left at rotation 0. The board ends 35.4 mm left of the origin; the cage footprint draws that
line on `Dwgs.User`. The cage's courtyard has a hole for each connector, so KiCad's DRC doesn't report an overlap.

Port 1 is the leftmost one, seen from the front with the cage on top of the board.

## What a part looks like

`UE75-A20-3000T` from `Amphenol_SFP`: 20 pins with the names of SFF-8431, equal grounds stacked. `U77-A1118-200T`: one pin,
`SHIELD`, for all pads of the cage.

Contact 9 is called RS1. It is VeeR on modules made to the older SFP agreement (INF-8074i).

## Where the data comes from

**Amphenol's documents could not be downloaded where this was built, so `datasheets/` is missing.** Its link
is in the `Datasheet` field.

| What | Source |
|---|---|
| Part numbers, plating, current, termination | web search extracts of Amphenol's `hsio_cn_sfp.pdf`, DigiKey, Mouser and TME, 2026-12-24 |
| Status | DigiKey: active, all three, 2026-12-24 |
| Pads and holes | [`common/sfp_layout.toml`](../../../common/sfp_layout.toml): KiCad's own SFP footprint and CERN's KiCad libraries |

The single cage has one hole pattern, whoever makes it: CERN's footprints for Amphenol U77A16131001, Molex 74737-0009 and TE
2007198-1 have the same 20 holes, and so has KiCad's. The hole sizes are those in the text of Amphenol's drawing
P-U77-A111X-XX0X. The connector's pads are the same for Amphenol UE76, Molex 74441, TE 1367073 and KiCad.

## How it is generated

```sh
python parts/connectors/amphenol/generate.py
python parts/connectors/amphenol/make_models.py    # needs cadquery-ocp
```

The code and the layout are shared with TE: `common/sfp.py`, `common/sfp_step.py` and `common/sfp_layout.toml`.

## Check before use

- **Compare the footprints with Amphenol's drawings** P-UE75-A20-X000X and P-U77-A111X-XX0X. No footprint for these exact
  part numbers was available, only for the parts named above.
- **2 and 4 ports: U77-A2114-200T and U77-A4114-2001 are left out.** Their hole pattern is in Amphenol's drawing
  P-U77-AX11X-XX0X, which could not be read. TE's ganged cages have a pattern of their own, and nothing says that Amphenol's
  U77 is the same. To add them, put their walls into `common/sfp_layout.toml`.
- **UE75 is the SFP connector, not the SFP+ one** (UE76). Distributors give 4 to 6 Gb/s for it. Don't use it for 10 Gb/s.
- **3D models are plain drawings** with the right outline and pins. The connector's height (5.4 mm) is a guess, and the cage's
  (9.7 mm) is TE's.
