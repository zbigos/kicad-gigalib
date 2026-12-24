# Amphenol SFP and SFP+ connectors and cages

Host connectors, and press-fit cages for 1, 2 and 4 ports side by side.

| | SFP, up to 6 Gb/s | SFP+, up to 16 Gb/s |
|---|---|---|
| Connector, 20 contacts | UE75-A20-3000T, UE75-A20-6000T | UE76-A20-3000T |
| Cage 1x1 | U77-A1118-200T | U77-A1618-2001 |
| Cage 1x2 | U77-A2114-200T | U77-A261M-2081 |
| Cage 1x4 | U77-A4114-2001 | U77-A461M-2081 |

- The -3000T connectors have 0.76 um gold, the -6000T 0.38 um.
- Distributors also write the numbers without hyphens (UE75A203000T). The parts search finds both.
- The two connectors have the same pads. The single cages have the same holes too, the 1x2 and 1x4 ones don't.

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

| What | Source |
|---|---|
| Ordering codes, plating, current, data rate, PCB thickness | `datasheets/hsio_cn_sfp.pdf` and `hsio_cn_expressport_sfp.pdf` |
| Pads and holes | Amphenol's drawings, named in [`common/sfp_layout.toml`](../../../common/sfp_layout.toml) |
| Outline, height, springs | measured on Amphenol's 3D models, `vendor_step/` |
| Temperature | the drawings: -40 to 85 C. The datasheets say -55 to 85 C |
| Status | DigiKey, through web search, 2026-12-24: active. For U77-A261M-2081 no page with its status was found, only its price |

**The drawings are not in this repository**, because they carry a note that forbids passing them on. Amphenol has them on the
product pages: [P-U77-A111X-XX0X](https://cdn.amphenol-cs.com/media/wysiwyg/files/drawing/p-u77-a111x-xx0x.pdf),
[P-U77-AX61M-X081](https://cdn.amphenol-cs.com/media/wysiwyg/files/drawing/u77ax61mx081.pdf), P-U77-AX11X-XX0X,
P-U77-A1618-2X0X, P-UE75-A20-X00XX and P-UE76-A20-X00XX.

## How it is generated

```sh
python parts/connectors/amphenol/generate.py
python parts/connectors/amphenol/make_models.py    # needs cadquery-ocp
```

The code and the layout are shared with TE: `common/sfp.py`, `common/sfp_step.py` and `common/sfp_layout.toml`.

**3D models** are Amphenol's, turned to the footprint's origin and coloured. A cut just below the board shows every pin of all
six cages in its hole, and no other metal there.

## Check before use

- **Hole sizes of the U77-A2114 and U77-A4114.** The drawing is from 2006, marked "proposal", and its counts leave a choice for
  the pins of the inner walls. They are 1.05 mm here; `common/sfp_layout.toml` says why.
- **Belly to belly:** the holes are those for a cage on one side of the board. With cages on both sides the board has to be at
  least 3.0 mm thick, and the drawings have a layout of their own.
- **PCB thickness:** the datasheet asks for 1.45 mm (SFP) and 1.57 mm (SFP+) at least.
- **Solder the connectors first**, then press the cage on.
