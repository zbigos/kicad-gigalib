# Dailywell toggle switches

1M miniature toggles, SPDT and DPDT, with the standard T1 lever: 110 part numbers, 14 footprints.

| Model | Poles | Function, `( )` = momentary |
|---|---|---|
| 1MS1 / 1MD1 | SP / DP | ON-NONE-ON |
| 1MS2 / 1MD2 | SP / DP | ON-NONE-(ON) |
| 1MS3 / 1MD3 | SP / DP | ON-OFF-ON |
| 1MS4 / 1MD4 | SP / DP | (ON)-OFF-(ON) |
| 1MS5 / 1MD5 | SP / DP | ON-OFF-(ON) |
| 1MD6 | DP | ON-ON-ON |

Each comes as `T1B1M2` (vertical), `T1B4M6` (right angle) or `T1B4M7` (vertical right angle). The right angle ones also come with a
threaded bushing, `T1B3M6` and `T1B3M7`; B4 has no thread and is Dailywell's standard. All have silver (`Q`, 5 A) or
gold (`R`, 0.4 VA) contacts, epoxy sealed, RoHS (`ES`). Example: `1MS1T1B1M2QES`.

## What a part looks like

`1MS1T1B1M2QES` from `Dailywell_Switches`, footprint `SW_Dailywell_1M_SPDT_M2`. The lever towards pin 1 connects 2 to 3, the
other way 2 to 1; the keyway is on pin 3's side.

## Panel footprints

For a straight-terminal (`M2`) switch on a board used as its panel. They have **no pads**: wire the terminals. Pick one in
place of the symbol's footprint; KiCad then reports the pins as having no pad. The origin is the middle of the body.

| Footprint (`SPDT` and `DPDT`) | Board |
|---|---|
| `SW_Dailywell_1M_*_Panel_Hole` | 6.5 mm hole for the bushing; the switch is behind the board, bolted with its nut |
| `SW_Dailywell_1M_*_Panel_Cutout` | cutout 0.5 mm larger than the body on each side, 1 mm corners; the body goes through |

Nothing but the nut stops the switch turning in the round hole. The cutout one holds nothing: the switch needs its own
support. Its 3D model has the terminal face level with the back of a 1.6 mm board.

## Where the data comes from

`datasheets/1m_series.pdf` (Dailywell, file dated 10/2019), read into `data/1m.toml`. Holes of M6 and M7: pages 8 and 9.

## How it is generated

```sh
python parts/switches/dailywell/generate.py
python parts/switches/dailywell/make_models.py    # needs cadquery-ocp
```

**Pads** are numbered as the terminals. `MP` are the two bracket legs of M6 and M7: they connect to nothing and aren't in
the symbol.

## Check before use

- **M2 holes:** the datasheet draws no hole pattern for the straight pins. These use the pin spacing of the body drawing and
  the 1.85 mm hole Dailywell gives for the same pin section on M6 and M7.
- **Part numbers** are built from the ordering code. The datasheet has no list of what is stocked, and gives no status.
  Check stock before designing one in.
- **3D model:** body and lever sizes are from the drawings; the steel housing, lever angle and bracket plate are read off them.
  The nuts and washers are not drawn.
- **Left out:** 1MD7 and 1MD8 ("check availability"), 3 and 4 poles, the other levers, bushings, terminals and gold over
  silver, and unsealed switches.
