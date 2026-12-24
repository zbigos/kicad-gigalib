# Infineon power MOSFETs

The parts come in batches, one symbol library each. So far:

| Library | Parts | | Footprints |
|---|---|---|---|
| `Infineon_MOSFETs_P` | 85 | P-channel, 20 to 250 V, 51 of them automotive | 13 |
| `Infineon_MOSFETs_N_40V` | 112 | N-channel, 15 to 40 V | 24 |
| `Infineon_MOSFETs_N_100V` | 80 | N-channel, 60 V | 25 |
| `Infineon_MOSFETs_N_Auto` | 165 | N-channel, 20 to 75 V, automotive | 18 |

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

## Check before use

- **Rds(on) and Qg at 10 V are missing** on 19 and 35 parts, most of them not rated at 10 V, and Id on 3. Infineon's table
  doesn't have them.
- **Vgs(th) without a typical value** (37 parts): the datasheet only gives min and max.
- **12 parts follow their datasheet instead of the product table.** The table has no package variant for ISC016N04NM7V,
  ISCH54N04NM7V, ISCH69N04NM7V, ISC008N06LM6, ISC009N06NM6, ISC015N06NM5LF2, ISC025N06LM6 and ISC060N06NM6. It names one
  with separate source leads for BSC014N04LS, BSC059N04LS6 and BSZ060NE2LS, while their datasheets show fused leads, and
  PG-HDSOP-16-2 for IAUTN06S5N008T, whose datasheet says -16-1 (same pads). PG-TDSON-8-FL is our name for the "TDSON-8
  Fused Leads" drawing.
- **BSS159N is a depletion-mode part:** it conducts at 0 V. Its symbol has a solid channel line and its Vgs(th) keeps the minus sign.
- **Some 5x6 datasheets show another edition of the fused-lead footprint** than Infineon's page for that package variant.
  The drain pad edge differs by up to 0.28 mm, the others by about 0.1 mm. The footprint follows the package page.

Left out of the P-channel parts: BSR315P, BSR316P, BSR92P (SC-59) and BSV236SP (SOT-363) without a package drawing,
BSZ086P03NS3E G with an unclear package variant, and the dual BSL308PE.

Left out of the N-channel parts up to 75 V: BSR802N (SC-59), BSC022N04LS6 and ISC028N04NM5 (PG-TDSON-8-37) without a
package drawing; BSZ065N03LS, IQDH29NE2LM5CG, IQDH35N03LM5CG, IQD005N04NM6CG, IQDH45N04LM6CG, IQD009N06NM5CG and
IQDH88N06LM5CG with an unclear package variant; and the duals: ISG0613N04NM6H, ISG0613N04NM6HSC, ISG0614N06NM5H,
ISG0614N06NM5HSC, ITD50N04S4L-07 and the seven automotive half bridges (IAUCN04S7L023H, L025AH, L037H, L050H and
IAUCN04S7N024H, N040H, N054H).
