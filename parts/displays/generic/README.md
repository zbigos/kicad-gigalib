# Generic LED displays

One display: six 14-segment digits with decimal points, common cathode,
10 mm digits, 49 x 15 x 8 mm, 22 through-hole pins.

| Symbol | Footprint |
|---|---|
| `DS_6Digit_14Seg_CC_10mm` | `Display_6Digit_14Seg_49x15mm` |

## Source

`datasheets/6digit-14segment.png`, a seller's drawing. It names no maker and no
part number, and gives no electrical ratings, so the symbol has none.

The 3D model's look (cream shell, black face, open back with a board under
see-through epoxy) follows a photo of a part printed 3692AS / 3692BS.

## How it is generated

```sh
python parts/displays/generic/generate.py
python parts/displays/generic/make_models.py
```

## Check before use

- **Pin rows are 12 mm apart**, as drawn. That is not 12.7 mm (0.5 in). Put a
  printout against the real part before ordering boards.
- The drawing gives no hole size; drills are 0.9 mm for the 0.51 mm pins.
- Forward voltage, current and colour depend on what you buy.
- 3D model only: pin length and the recess under the body are scaled off the
  drawing; the walls, board and epoxy are estimated; the traces are for looks and
  don't show the real wiring. The "3692AS" on its side assumes AS means common cathode.
