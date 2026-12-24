# Amphenol CAMM2 and SOCAMM2 connectors

**CAMM2 is finished. SOCAMM2 is a draft: [do not make a board from it](#socamm2-draft).**

CMM5C1001001A: 644-contact compression connector for LPDDR5 CAMM2 modules, 1.0 mm
high, with its backplate. Nothing is soldered: three M2 screws clamp module,
connector and board onto the backplate's nuts.

| Footprint `Amphenol_CAMM2_...` | 3D models |
|---|---|
| `Bare` | none |
| `Connector` | connector |
| `Backplate_PCB1.2`, `Backplate_PCB1.6` | CMM5BP005 |
| `Connector_Backplate_PCB1.2`, `Connector_Backplate_PCB1.6` | both |

The copper is the same in all six. `PCB` is the board thickness: it only sets how
far down the backplate model sits, so choose the one that matches your stackup.

Two symbols: `CMM5C1001001A` (one unit per contact row; pick any of the
footprints) and `CMM5BP005`, which only adds the backplate to the BOM.

## The backplate on a 1.6 mm board

Amphenol makes the backplate for boards up to 1.2 mm; the part number sets the nut height:

| | CMM5BP001 | 002 | 003 | 004 | 005 |
|---|---|---|---|---|---|
| Board | 0.8 | 0.9 | 1.0 | 1.1 | 1.2 mm |
| Nut height | 1.6 | 1.7 | 1.8 | 1.9 | 2.0 mm |

For 1.6 mm, use the tallest one with **screws 0.4 mm longer than for a 1.2 mm board** (or the next
standard length: the thread goes right through). No shim, it would make this worse.

| mm above the board | 1.2 mm board | 1.6 mm board |
|---|---|---|
| Top of nuts | 0.8 | 0.4 |
| Underside of module | 1.0 | 1.0 |

The nuts still reach through the board, and the module still stops on the connector
housing. This is worked out from the drawing. **Amphenol does not list it**: try it on a sample.

Boards of 0.8 to 1.1 mm: add the plate and a `[[boards]]` entry to `data/camm2.toml`.

## Where the data comes from

| File | Source |
|---|---|
| `data/camm2.toml` | Drawing C CMM5XXXXXXXXXX rev A, 2024-10-29: land on sheet 2, module on 3, part numbers on 5, backplate on 6 |
| `datasheets/ccmm5xxxxxxxxxx.pdf` | That drawing as 300 dpi black and white, 0.4 MB. The original is 10 MB and can crash a browser; its SHA-256 is `c85ed08f49d6cec52bccd6ce8751cf898efa1bfb3f2c2520cd6421141a9669b2` |
| `vendor_step/` | Amphenol's STEP files for the connector and CMM5BP001 |

All pads and holes were laid over sheet 2 and fall on its circles. The 3D models are
Amphenol's; CMM5BP005 is CMM5BP001 with its nuts lengthened by 0.4 mm. Amphenol's connector file
only has contacts at the corners of the four fields.

## How it is generated

```sh
python parts/memory_connectors/amphenol/generate.py
python parts/memory_connectors/amphenol/make_models.py    # needs cadquery-ocp
```

## Check before use

- **No signal names.** The pinout is in JEDEC JESD318, which has not been read. Pin
  numbers are from the drawing.
- **The courtyard is the module's outline**, 78 x 34 mm. There is 1.0 mm under the module outside the connector.
- **Module outline** (`Dwgs.User`) is without the optional cover CMM5CP001, which stays inside it.
- **Backplate**: glued to the board and made of steel. Keep parts out from under it, and
  check exposed vias there.
- **Drawing note 3** says contact and ground shield designs "have not been finalized".
- **Status** is from web search excerpts (2026-12-24), not from the product page itself.
- **Other platings** (15 and 10 uin, flash) are in the ordering code but were not found on sale, so they are left out.

## SOCAMM2 (draft)

CMM5S1001001A with 694 contacts, and backplate CMM5BP021. No drawing has been read:
the contact matrix, pads, pin numbers, holes and backplate shape are placeholders. Every name ends
in `_DRAFT` and the silkscreen says so. Good for reserving board space, not for routing.

Only these come from Amphenol's pages (search excerpts): 694 contacts, 1.60 x 0.93 mm pitch,
86.7 x 14.0 x 1.0 mm body, 2.4 mm board. `# CHECK:` in `data/socamm2.toml` marks the rest.

Here the backplate is too **tall** for a 1.6 mm board, the opposite of CAMM2. A flat 0.8 mm FR-4
shim between board and plate puts its nuts back at the height they have on a 2.4 mm board.
The shim must support the whole contact area; try it on a sample.

It is left out of the database library and the parts search until it is finished.
