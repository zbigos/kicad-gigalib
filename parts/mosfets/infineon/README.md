# Infineon power MOSFETs

The parts come in batches, one symbol library each. So far:

| Library | Parts | Footprints |
|---|---|---|
| `Infineon_MOSFETs_P` | 57 P-channel, 20 to 250 V, 33 of them automotive | 19 |

All are "active and preferred" at Infineon on 2026-12-23, surface mount, one silicon transistor per package. The
footprints are in one library, `Infineon_MOSFETs`. A footprint's name ends in Infineon's own package name:
`PQFN-5x6_Infineon_PG-TDSON-8-34`.

## What a part looks like

`IPD42DP15LM`: Spec with voltage, current and resistance; fields for Vds, Id, Rds(on) (max at 10 V), Qg (typ
at 10 V), Vgs max, Vgs(th), Pinout, Package, Technology, Qualification, Operating temperature and the
datasheet link. Values of P-channel parts are given without the minus sign.

The symbol is KiCad's usual transistor in a circle. Pads with the same function share one pin position, only
the first shows.

## Where the data comes from

| File | Source |
|---|---|
| `data/parts.csv` | Infineon's product table (Excel export, 2026-12-23) for the ratings; datasheets for pinout and gate voltages |
| `data/lands.json` | Infineon's footprint drawings, `datasheets/*_fpd.jpg` |
| `data/outlines.json` | Infineon's package outline drawings, `datasheets/*_spo.jpg` |
| `data/packages.csv` | Which drawings each package uses |

`pinout_read_from` in `parts.csv` is the part whose datasheet the pinout was read from.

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
- Every package: the function of each pad (gate, large pad) against the pinout.
- The 20 datasheets at hand as PDF: no pinout or gate voltage in the table disagrees with them.
- All footprints pass `tools/check_footprints.py`.
- Nothing has been opened in KiCad itself yet.

## Check before use

- **Pinouts:** 19 were read from the part's own datasheet. The other 38 are taken from a part with the same package
  and polarity, see `pinout_read_from`.
- **Vgs max and Vgs(th) are missing on 36 parts.** The product table doesn't have them. Rds(on) and Qg at 10 V are
  missing on 3 and Id on 1.
- **PG-SOT323-3-3, PG-TDSON-8-58, PG-TO252-3-1:** no outline drawing; the model is that of the nearest variant.

Left out: 29 P-channel parts whose pinout couldn't be read from the datasheet, most in SOT-223, and 5 without a
package drawing.
