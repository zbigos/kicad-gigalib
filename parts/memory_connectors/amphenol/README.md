# Amphenol CAMM2 and SOCAMM2 connectors

This page starts with CAMM2; [SOCAMM2](#socamm2) is at the end.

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

## SOCAMM2

CMM5S1001001A: 694 contacts, 1.60 x 0.93 mm, 1.0 mm high, with backplate CMM5BP021. The footprints have the same names and
variants as for CAMM2, with backplate builds for 2.4 and 1.6 mm boards. One symbol unit per contact row.

- **No soldermask** in the whole 86.7 x 14.0 mm of the connector, as sheet 2 asks. The footprint opens it, so tracks and
  vias in there are bare: keep other nets out of the top layer between the pads.
- **Column 27** has long pads, 1.36 x 0.56 mm, in rows G to P. Contacts are missing around the three holes.
- **1.6 mm boards need a 0.8 mm shim** between board and backplate. From above, the connector's pegs reach 1.0 mm into
  the holes, and from below the nuts 1.0 mm. Together that is more than 1.6 mm, so without a shim they meet. With one,
  everything is where it is on Amphenol's 2.4 mm board. The shim must support the whole contact area.
  **Amphenol does not list this**: try it on a sample.

| File | Source |
|---|---|
| `data/socamm2.toml` | Drawing C CMM5SXXXXXXXXX rev X9, 2025-09-24: connector on sheet 1, land on 2, module on 3, part numbers on 5, backplate on 6 |
| `datasheets/ccmm5sxxxxxxxxx.pdf` | That drawing as 300 dpi black and white. The original is heavy vector art and can crash a browser; its SHA-256 is `4bd6f5a2ca2c9878c89138aa621a35d3591f6423028242fe7da595e1b7ebb447` |

The pads were compared with the vector data of sheet 2: all 694, and the three holes, are where it draws them.

The 3D models are drawn from the drawing, not Amphenol's: no STEP file was found. `contacts.py` makes the connector with its
694 spring contacts. Sheet 1 gives the housing, pegs, contact positions and the 0.30 mm that the tips stand out. What it draws
without a dimension is measured from it, and marked so in the data file: contact profile and width, pockets, bevels, notches.
The upper contacts stand free, as without a module; the lower ones are pressed flat, as on the board. Left out are the wider pocket
ends on the underside and the lettering. The backplate and shim are plain plates.

**Check before use:** the drawing's release level is "PROPOSAL", revision X9. There are no signal names: the pinout is
JEDEC's and has not been read. The status is from a web search excerpt.
