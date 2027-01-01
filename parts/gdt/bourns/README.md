# Bourns gas discharge tubes

28 surge arrestors, 50 part numbers, 75 to 750 V DC sparkover.

| Series | What | Voltages | Part numbers | Footprints |
|---|---|---|---|---|
| GDT21 | 2 electrodes, 1206 chip, 500 A | 150 to 600 V | 6 | 6 |
| GDT25 | 2 electrodes, 5 mm tube, 10 kA max | 75 to 600 V | 16 | 8 |
| GDT25H | 2 electrodes, 5 mm tube, high voltage | 750 V | 2 | 1 |
| GDT35 | 3 electrodes, 5 mm tube, 20 kA max | 75 to 600 V | 26 | 13 |

## What a part looks like

`GDT35-23-S1-RP` from `Bourns_GDT`: Spec `230V 20kA`. Pins 1 and 3 are the lines, **pin 2 (middle pad) is ground**.
Reel (`-RP`) and bulk (`-BK`) are separate symbols; GDT21 comes on reel only.

## Where the data comes from

`datasheets/`, downloaded from bourns.com and read into `data/series.toml`.

## How it is generated

```sh
python parts/gdt/bourns/generate.py
python parts/gdt/bourns/make_models.py     # needs cadquery-ocp
```

**Footprints**: Bourns' recommended pads, one footprint per series and voltage so that each has its lettered 3D model.
The copper is the same within a series, and GDT25 and GDT25H share it.

**3D models** are drawn from the datasheets, not supplied by Bourns. The lettering is ours, not the real marking
(which is the Bourns logo, type and date code).

## Check before use

- **Production status:** the datasheets mark only the GDT25 cut tape option (no packing suffix) as not recommended
  for new designs; it is left out. Product status pages and distributor stock were not checked.
- **3D shape:** the GDT35 ceramic diameter (4.7 mm), the corner cuts of the GDT25 electrodes and the dimple rings are
  read off the drawings by eye or chosen.
- **GDT25H impulse sparkover:** the table heads the first column `100 V/s`; read as 100 V/us, as in the other series.
- **Surge current:** GDT21 gives no maximum, so its Spec shows the nominal 500 A. The others show the single-shot maximum.
