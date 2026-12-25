# Vishay IHLP, IHLE and IHTH power inductors

1,480 power inductors from 0.047 to 100 uH, all in production.

| Family | What it is | Series | Parts | Footprints |
|---|---|---|---|---|
| IHLP | moulded, SMD, 0806 to 8787 | 107 | 1,257 | 36 |
| IHLE | IHLP with an e-field shield, SMD, 2020 to 5050 | 11 | 157 | 7 |
| IHTH | round, through hole, 19 to 38 mm | 6 | 66 | 38 |

Everything is in one library, `Vishay_Inductors`.

Left out: series Vishay marks "Not for New Designs" (IHLP-1212AB/AE/BZ-11), tin-lead versions
(-L1, -L6, -L7, -1L, -5L, -8L), and the commercial high-temperature -51 IHLPs, except IHLP-6767GZ-51.

## What a part looks like

`IHLP4040DZEK4R7M5A`:

| Field | Value |
|---|---|
| Spec (visible) | inductance and rated current: `4.7uH 9.2A`. The current is the lower of Isat and Iheat. |
| Isat | current for a 20 % drop in inductance, in every series |
| Iheat | current for a 40 C rise |
| DCR typ, DCR max, SRF | where the datasheet gives them |
| Size, Operating temperature, Series, AEC-Q200 | from the datasheet |

**IHLE** parts use a symbol with a third connection, the shield (pins 3 and 4). Vishay says
to connect it to ground. It is rated for 50 V to the inductor
(100 V on the 4040DDEW).

**IHTH** pads 3 and 4 are mechanical support leads. They have no symbol pin: leave them unconnected.

## Where the data comes from

| File | Source |
|---|---|
| `data/parts/*.csv` | Electrical table of each series' datasheet |
| `data/series.toml` | Part number pattern, grade, temperature, datasheet link, package |
| `data/packages.toml` | Dimensions and land patterns from the datasheet drawings |
| `datasheets/` | The current revisions, downloaded 2026-12-23 |
| `vendor_step/` | Vishay's STEP models. `_W4.7` are the files Vishay calls "4.7mm wide terminal" (4040DZ) and "0.1-0.6uH" (5050CE). |

## How it is generated

```sh
python parts/inductors/vishay/generate.py       # symbols, footprints
python parts/inductors/vishay/make_models.py    # missing 3D models (needs cadquery-ocp)
```

**Two lands for one size.** IHLP-4040DZ, IHLP-5050CE and IHLE-4040DD have 3.0 mm wide terminals at
high inductance and 4.7 mm at low inductance. The second kind uses the `_W4.7` footprints. The
limit differs per series (`low_l_max_uH`), so changing the value can change the footprint.

**IHTH holes.** Lead positions depend on the inductance, so every value has its own footprint.
Vishay gives no hole size. The hole is the largest lead + 0.2 mm (IPC-2221 level B), with a
0.3 mm ring.

**Solder paste.** Pads longer or wider than 5 mm get several rounded paste openings of at most
5 x 5 mm with 0.75 mm bars between them (`split_paste` in `common/kicad.py`).

**Pin 1** is marked by the filled or thicker silkscreen, or a dot on the smallest sizes. The parts
aren't polarized; it only matches Vishay's drawings.

**3D models** are Vishay's, turned upright and given one body and one terminal colour, because
Vishay's own colours differ from file to file. On IHTH-1125KZ 68 and 100 uH the support lead was moved
0.5 mm to where the datasheet has it. These have no STEP file of their own:

| Package | Shown as |
|---|---|
| IHLP-1212 ABEZ, AEEZ, BZEZ | drawn from the datasheet dimensions |
| IHLP-1212AZ, 1212BZ, 1210ABEZ, 5050DC, 505WFD, 7575JZ; IHLE-2020CD, IHLE-4040DDEW | the closest size, stretched to the right dimensions |
| IHLP-4W40DZ | the 4.7 mm terminal model; the real terminals are 7.6 mm wide |

## What was checked

- Every row was found in the datasheet downloaded on 2026-12-23, and the inductance in every part
  number was decoded and compared.
- Heating current of all IHLP and IHLE parts agrees with the parametric table on vishay.com, apart
  from seven 1.0 uH parts that table doesn't list. It has only filler values for IHTH.
- Every land dimension is printed in the series' own datasheet, except the cases listed below.
- The terminals of all Vishay SMD models sit on copper, and the IHTH leads are within 0.05 mm
  of their holes.
- All footprints pass `tools/check_footprints.py`.
- Nothing has been opened in KiCad itself yet.

## Lettering

The library models are blank. `mark_models.py` makes copies with the series, inductance and current on top, in Minecraft's
font, for the parts on a board (`--pcb board.kicad_pcb`) or the ones you name (`--mpn`). It takes the ER reels too. It is our
own lettering, not Vishay's.

## Check before use

- **IHLP-5050CE-A1 up to 0.6 uH:** its datasheet draws 3.0 mm terminals for all values; the sister
  series -01, -06 and -07 have 4.7 mm ones there. The datasheet is followed.
- **IHLP-5050FD-01:** its datasheet still shows a shorter land with no room for a fillet. The land
  of the other 5050FD series is used.
- **IHLP-2525AH-A1:** uses the slightly larger land of the -01.
