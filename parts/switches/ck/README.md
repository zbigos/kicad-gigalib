# C&K tactile switches

The four PTS810 part numbers: top-actuated SPST-NO, 4.2 x 3.2 x 2.5 mm, J leads.

| Part number | Force | Life (operations) | Actuator |
|---|---|---|---|
| PTS810SJM250SMTRLFS | 1.6 N | 150,000 | gray |
| PTS810SJK250SMTRLFS | 2.6 N | 50,000 | white |
| PTS810SJG250SMTRLFS | 4.0 N | 100,000 | blue |
| PTS810SJS250SMTRLFS | 6.0 N | 150,000 | gray |

## Where the data comes from

`datasheets/pts810.pdf` (C&K / Littelfuse, revised 02/02/26), read into `data/pts810.toml`.
All four are marked "available for ordering" there.

## How it is generated

```sh
python parts/switches/ck/generate.py                    # symbols, footprint
python parts/switches/ck/make_models.py --kicad-3d DIR  # the 3D model, from KiCad 10
```

**Symbols** have two pins, like KiCad's `SW_Push`.

**Footprint**: `SW_CK_PTS810`, the datasheet's land pattern. Pads are numbered as in KiCad's footprint:
the top pair is 1 (datasheet pins 1 and 2), the bottom pair 2 (datasheet pins 3 and 4). Each pair is
joined inside the switch.

**3D model**: `SW_SPST_PTS810.step` from [KiCad's packages3D](https://gitlab.com/kicad/libraries/kicad-packages3D),
unchanged, under [CC-BY-SA 4.0 with KiCad's library exception](https://www.kicad.org/libraries/license/).
One model serves all four parts, so it does not show the actuator colour.
