# Same Sky USB-C receptacle

| Part number | Contacts | Rating | Mounting |
|---|---|---|---|
| UJ20-C-R-G-TH-P14 | 14: USB 2.0, CC1, CC2, VBUS, GND | 48 V, 5 A | upright, right angle, contacts and shell all through hole |

Same Sky was called CUI Devices until 2024.

## Placing it

The plug comes in from below at rotation 0. The board ends 7.5 mm below the origin, which is the middle of the four shell
pins; the footprint draws that line on `Dwgs.User`. The connector sticks out 3 mm past it.

## What a part looks like

`UJ20-C-R-G-TH-P14` from `SameSky_USB`: VBUS and GND are stacked into one pin each, `SHIELD` is the shell. D+ and D- of the
two sides are separate pins: join A6 with B6 and A7 with B7 on the board.

## Where the data comes from

| What | Source |
|---|---|
| Ratings, pins, holes, outline | `datasheets/uj20-c-r-g-th-p14.pdf`, 09/12/2024 |
| Width of the shell pads, 0.90 mm | Kycon's drawing of KUSBX-SL-CS1N14-B, which has the same holes. Same Sky gives only the length |
| 3D model | Same Sky's, in `vendor_step/`. Its pins sit within 0.01 mm of the middle of the holes |
| Status | DigiKey, 2026-12-24: active, 2,972 in stock |

## How it is generated

```sh
python parts/connectors/samesky/generate.py
python parts/connectors/samesky/make_models.py    # needs cadquery-ocp
```

The vendor's model is one solid without colours. `make_models.py` turns it and colours its faces by where they are.

## Check before use

- **Annular ring:** Same Sky's layout has 0.6 mm pads on 0.4 mm holes, a ring of 0.1 mm. Check that your board maker does that.
- **Kycon KUSBX-SL-CS1N14-B and Amphenol 10151348 have the same holes**, but are rated 3 A and 5 V.
