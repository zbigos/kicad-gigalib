# Molex Micro-Fit 3.0 surface mount headers

Upright power headers, one row, 3 mm pitch, held down by a solder nail at each end.

| Finish | Part numbers | Contacts | Temperature |
|---|---|---|---|
| tin | 43650-0224 to 43650-1224 | 2 to 12 | -40 to +105 °C |
| gold, 0.38 um | 43650-0225 to 43650-1225 | 2 to 12 | -40 to +125 °C |
| gold, 0.76 um | 43650-0226 to 43650-1226 | 2 to 12 | -40 to +125 °C |

The cable side is a 43645 receptacle. 600 V, 30 mating cycles.

| All contacts loaded, 30 °C rise | 2 | 6 | 12 |
|---|---|---|---|
| 18 AWG | 8.5 A | 7 A | 6.5 A |
| 20 AWG | 7 A | 5.5 A | 5 A |

`Contact current` is the 18 AWG row. Counts that Molex doesn't list have the value of the next larger one: 3 to 5 contacts 7 A,
7 to 11 contacts 6.5 A.

## What a part looks like

`43650-0224` from `Molex_MicroFit`, footprint `Molex_MicroFit_43650-02xx_1x02_P3.00mm_SMD`, which the three finishes share. The nail pads
are `MP`: they connect to nothing and aren't in the symbol.

**Swapping with KiCad's own.** The symbols have their pins where `Conn_01xNN` has them, and the pads are where
`Connector_Molex:Molex_Micro-Fit_3.0_43650-NN24` has them, so both swap in place. What differs is the outline: KiCad 10 draws the housing
0.51 mm too far towards the solder tails, and has no 3D model.

## Where the data comes from

| What | Source |
|---|---|
| Part numbers, finishes, land, length, height | [drawing SD-43650-009](https://www.molex.com/pdm_docs/sd/436500224_sd.pdf), rev E4 |
| Where the housing sits on the land, latch, tails, nails | Molex's 3D model of 43650-0224, measured 2026-12-28 |
| Current, voltage, temperature, mating cycles | [product specification PS-43650](https://docs.rs-online.com/23f9/A700000008643133.pdf), 2020-08-10 |

**`datasheets/` is missing** because Molex marks the drawing as proprietary. The 3D models are our own, and Molex's is not included.

## How it is generated

```sh
python parts/connectors/molex/generate.py
python parts/connectors/molex/make_models.py    # needs cadquery-ocp
```

## Check before use

- **Status:** distributors list 43650-0224 and 43650-0724 as active. The others were not checked one by one.
- **3D models:** the corners that are cut off inside some cavities are drawn on 2 and 5 contacts only, the counts seen. The place of
  the two ribs at the back is estimated on the other counts. Neither touches the board.
- **Left out:** 43650-0350 and 43650-0650, which have empty positions.
