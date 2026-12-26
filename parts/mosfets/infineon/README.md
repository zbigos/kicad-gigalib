# Infineon power MOSFETs

The parts come in batches, one symbol library each. So far:

| Library | Parts | | Footprints |
|---|---|---|---|
| `Infineon_MOSFETs_P` | 85 | P-channel, 20 to 250 V, 51 of them automotive | 13 |
| `Infineon_MOSFETs_N_40V` | 119 | N-channel, 15 to 40 V | 25 |
| `Infineon_MOSFETs_N_100V` | 218 | N-channel, 60 to 100 V | 31 |
| `Infineon_MOSFETs_N_Auto` | 281 | N-channel, 20 to 100 V, automotive | 20 |

All are "active and preferred" at Infineon on 2026-12-23, surface mount, one silicon transistor per package.

The footprints are in one library, `Infineon_MOSFETs`. A footprint's name ends in Infineon's own package name:
`PQFN-5x6_Infineon_PG-TDSON-8-7`. Infineon has several names for some shapes: PG-TDSON-8-1, -5, -6, -45 and -58 have the same
pads, paste and body as PG-TDSON-8-7. Such packages share one footprint, named after the one used by most parts; see the
`footprint` column in `data/packages.csv`. Bodies in a group may differ by up to 0.3 mm (DPAK tabs). The `Package` field
of a symbol has the exact name.

## What a part looks like

`IPD42DP15LM`: Spec with voltage, current and resistance; fields for Vds, Id, Rds(on) (max at 10 V), Qg (typ
at 10 V), Vgs max, Vgs(th), Pinout, Package, Technology, Qualification, Operating temperature and the
datasheet link. Values of P-channel parts are given without the minus sign.

The symbol is KiCad's usual transistor in a circle. Pads with the same function share one pin position, only
the first shows.

## Where the data comes from

| File | Source |
|---|---|
| `data/parts.csv` | Infineon's product table (Excel export, 2026-12-23) for the ratings; each part's datasheet for pinout and gate voltages, see `read_datasheets.py` |
| `data/lands.json` | Infineon's footprint drawings, `datasheets/*_fpd.jpg` |
| `data/outlines.json` | Infineon's package outline drawings, `datasheets/*_spo.jpg` |
| `data/packages.csv` | Which drawings and which footprint each package uses |

## How it is generated

```sh
python parts/mosfets/infineon/generate.py       # symbols, footprints
python parts/mosfets/infineon/make_models.py    # missing 3D models (needs cadquery-ocp, shapely, numpy)
```

**Pads and solder paste** follow Infineon's drawings. Where the drawing says "solder mask defined", the copper
reaches 0.05 mm under the mask. Pads that join several pins carry the lowest pin number.

**Silkscreen** marks the corners of the body, beside the part and never under it. The triangle outside the
courtyard points at pin 1. **Courtyard** hugs the part at 0.25 mm.

**3D models** are drawn from the outline drawings at the middle of the tolerances; bend radii and draft angles
are estimated. They say INFINEON on top. For the part number as well, make marked copies:

```sh
python parts/mosfets/infineon/mark_models.py --mpn IPD42DP15LM BSS84PW
python parts/mosfets/infineon/mark_models.py --pcb board.kicad_pcb
```

The lettering reads with pin 1 at the lower left. It isn't what Infineon prints on the real part.

## What was checked

- Every pad against Infineon's footprint drawing, by laying one over the other.
- Every model: its metal sits on the pads.
- Fused or separate source leads on the 5x6 and 3.3x3.3 parts, against the datasheets.
- Every package: the function of each pad (gate, large pad) against the pinout.
- Pinouts and gate voltages: values that came from OCR or from a picture were compared with the datasheet by eye. For 30
  parts there were two independent readings, and they agree.
- All footprints pass `tools/check_footprints.py`.
- KiCad's command-line tool loads and draws every symbol and footprint. That was KiCad 7 with converted copies; the files
  themselves need KiCad 8.

## TO-220: IRLZ44NPBF

`generate_to220.py` and `make_models_to220.py` (`data/to220.toml`) write the logic-level `IRLZ44NPBF` to
`Infineon_THT` and two footprints to `Infineon_TO-220`, from `datasheets/irlz44npbf.pdf`. Mouser listed 91,923 on a
stored copy of 2026-11-27.

- `TO-220-3_Vertical` (the symbol's default): standing, with room for a clip-on heatsink (`# CHECK:` the size).
- `TO-220-3_Horizontal_Cutout_HeatsinkBelow`: lying in a rounded cut-out, metal face down, 5 mm under the underside
  of a 1.6 mm board. Bend the leads 5.1 mm from the body and put them up through the holes from below. The tab is the
  drain: insulate it from a shared heatsink.

## Check before use

- **Rds(on) and Qg at 10 V are missing** on 21 and 44 parts, most of them not rated at 10 V, and Id on 3. Infineon's table
  doesn't have them.
- **Vgs(th) without a typical value** (40 parts): the datasheet only gives min and max.
- **35 parts follow their datasheet instead of the product table:**
  - No variant in the table, fused leads in the datasheet: ISC008N06LM6, ISC009N06NM6, ISC015N06NM5LF2, ISC016N04NM7V,
    ISC016N08NM8, ISC018N08NM6, ISC019N10NM8, ISC025N06LM6, ISC025N08NM5LF2, ISC027N10NM6, ISC035N10NM5LF2, ISC060N06NM6,
    ISC080N10NM6, ISCH54N04NM7V and ISCH69N04NM7V.
  - The table says PG-TDSON-8-37, which has no package page: BSC022N04LS6, ISC028N04NM5, ISC056N08NM6, ISC088N08NM6 and
    ISC230N10NM6.
  - The table says separate source leads, the datasheet fused ones: BSC014N04LS, BSC059N04LS6 and BSZ060NE2LS.
  - The table names an automotive package with longer leads: ISC019N08NM7 and ISC034N08NM7.
  - The table says PG-HDSOP-16-2, the datasheet -16-1 (same pads): IAUTN06S5N008T.
  - No variant in the table for the centre-gate parts IQD005N04NM6CG, IQD009N06NM5CG, IQD016N08NM5CG, IQD020N10NM5CG,
    IQDH29NE2LM5CG, IQDH35N03LM5CG, IQDH45N04LM6CG and IQDH88N06LM5CG. Their datasheets print the package PG-TTFN-9-U02 but no
    solder pads. Its underside has the same dimensions as PG-WHTFN-9-2, the version with an exposed top, so they use its pads.
  - No variant for BSZ065N03LS; its package group is the one of PG-TSDSON-8-26.

  PG-TDSON-8-FL is our name for the "TDSON-8 Fused Leads" drawing. The datasheets of ISC015N06NM5LF2, ISC018N08NM6,
  ISC025N08NM5LF2, ISC028N04NM5, ISC056N08NM6 and ISC088N08NM6 print only the fused-lead outline, no footprint; they use it too.
- **IAUTN08S5N012L has two gates:** a low-resistance FET (ON, pin 1) and a linear FET for precharging (LIN, pin 2) share drain,
  source and body diode. Its Rds(on) and Id are with both gates on.
- **BSS159N, BSS169 and BSS169I are depletion-mode parts:** they conduct at 0 V. Their symbol has a solid channel line and
  their Vgs(th) keeps the minus sign.
- **Some 5x6 datasheets show another edition of the fused-lead footprint** than Infineon's page for that package variant.
  The drain pad edge differs by up to 0.28 mm, the others by about 0.1 mm. The footprint follows the package page.

Left out, because their own datasheet is still missing here: BSR315P, BSR316P, BSR92P (SC-59), BSV236SP (SOT-363),
BSZ086P03NS3E G and IQEH50NE2LM7UCGSC.

Left out, duals: BSL308PE, ISG0613N04NM6H, ISG0613N04NM6HSC, ISG0614N06NM5H, ISG0614N06NM5HSC, ISG0616N10NM5HSC,
ITD50N04S4L-07 and the seven automotive half bridges (IAUCN04S7L023H, L025AH, L037H, L050H and IAUCN04S7N024H, N040H, N054H).
