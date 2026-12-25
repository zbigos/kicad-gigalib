# Coilcraft power inductors

1,047 shielded power inductors from 0.033 to 470 uH, all in `Coilcraft_Inductors`.

| Family | What it is | Footprints |
|---|---|---|
| XAL, XEL, XGL, XFL | moulded, SMD, 2 to 17 mm | 77 |
| XAR | moulded, raised 1.5 mm so that parts fit underneath | 1 |
| MLC | flat wire in a moulded block, SMD | 15 |
| SER | flat wire on a ferrite core, SMD | 21 |
| AGP, VER | flat wire, through hole | 5 |

Left out: XFL2010, whose land pattern is in a document we don't have.

## What a part looks like

`XAL4030-472MEC`: the visible Spec is `4.7uH` and the lower of Isat and Iheat, as for the Vishay parts.

- **Isat at** says what drop in inductance Isat stands for: 20 % where the datasheet has it, else 30 %.
  SER20xx datasheets don't say, so the field is missing there. Compare parts with care.
- **Tolerance** is the letter after the value: K = 10 %, M = 20 %, N = 30 %.
- Every datasheet claims AEC-Q200.
- Part numbers are for the 7-inch reel (`C`) where there is one, else 13-inch (`D`).

Pad `MP` is a terminal for mounting. **On SER20xx it is connected to the winding**: don't tie it to ground.

**AGP4233** has three footprints, because its terminals depend on the inductance.

## Where the data comes from

| File | Source |
|---|---|
| `data/parts/*.csv` | Electrical table of each series' datasheet, named in the first line |
| `data/series.toml` | Datasheet link, Isat basis, temperature |
| `data/packages.toml` | Dimensions and land patterns from the datasheet drawings |
| `data/models.toml` | Which of Coilcraft's 3D models each package uses |

## How it is generated

```sh
python parts/inductors/coilcraft/generate.py                 # symbols, footprints
python parts/inductors/coilcraft/make_models.py <folder>     # missing 3D models; see its docstring for the files
python parts/inductors/coilcraft/mark_models.py --pcb board.kicad_pcb
```

**3D models.** 61 packages use Coilcraft's own models, with these changes:

- Their lettering is replaced. The library models say the series; `mark_models.py` prints part number, inductance and
  current.
- Coilcraft draws the winding of SER, AGP2923 and VER2923 as a plain cylinder. Here it is a stack of flat turns. The
  number of turns is an **estimate from the DC resistance**, for the look only. Many series have one winding for
  all values, and differ in the core gap.
- SER1390, SER2009 and the MLC75xx are the closest sibling, stretched. XAL6030, MLC1560 and MLC1565 are stretched too,
  because Coilcraft's files have the wrong height.

The other 58 are moulded blocks, drawn from the datasheet's dimensions, with terminals slightly smaller than the pads
as in Coilcraft's XAL models. AGP4233 has no winding under its cover, in Coilcraft's model neither.

## What was checked

- The inductance in every part number was decoded and compared with the table.
- The terminals of every model were compared with the pads: on copper, and through-hole pins in their slots. Coilcraft's
  models of XFL2006, XFL3010, XFL3012, XAL1580 and SER14xx have terminals a little larger than the land.
- All footprints pass `tools/check_footprints.py`.

## Check before use

- **Production status** could not be read. No datasheet marks a part obsolete.
- `# CHECK:` notes in `data/` mark what a drawing leaves open.
- Models of 2013 vintage can differ in detail from today's parts.
