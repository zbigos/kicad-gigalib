# Panasonic POSCAP and SP-Cap

426 molded polymer capacitors, all in production.

| Library | Type | Series | Parts | Footprints |
|---|---|---|---|---|
| `Panasonic_POSCAP` | conductive polymer tantalum, 2 to 35 V | TPS, TPSF, TPE, TPF, TPB, TPC, TQC, TQS, TQT, TCE, TCF, TDC | 238 | 10 |
| `Panasonic_SPCap` | conductive polymer aluminium, 2 to 6.3 V, 7.3 x 4.3 mm | AX, CS, CT, CX, GX, GX-L, GY, HX, JX, JZ, KX, KZ, LR, LS, LT, LX, SR, SS, ST, SX, TX, TZ | 188 | 10 |

Parts that Panasonic marks as not recommended for new design (NRFND) are left out, also
inside series that are otherwise active.

## What a part looks like

`6TPE150MI` from `Panasonic_POSCAP`:

| Field | Value |
|---|---|
| Spec (visible) | capacitance, voltage and ESR: `150uF 6.3V 18mR` |
| Size, Height | body size with Panasonic's case code (D2E) |
| ESR, Ripple current | with the frequency and temperature they are rated at |
| Endurance, Leakage, tan delta, Operating temperature | from the datasheet |
| Terminals | 2, or 3 for the low-inductance SP-Caps |
| AEC-Q200 | only SP-Cap AX |

Pin 1 is +. On 3-terminal parts the centre terminal is pin 2 as well.

## Where the data comes from

| File | Source |
|---|---|
| `data/<poscap or spcap>/parts/*.csv` | The series datasheets, cross-read with the part list on Panasonic's site, which also gives the NRFND status |
| `data/*/series.toml` | Series-level facts, datasheet link, and notes where the site and the datasheet disagree (the datasheet is used) |
| `data/*/packages.toml` | Body, terminals and land patterns. The lands come from Panasonic's mounting documents `ast-ind-139507` (POSCAP) and `ABE0000COL4` (SP-Cap). |
| `data/*/models.toml` | Which Panasonic STEP file belongs to which case |
| `datasheets/` | The 27 documents, as downloaded in December 2026 |
| `vendor_step/` | Panasonic's own STEP models, from its CAD download page |

## How it is generated

```sh
python parts/polymer/panasonic/generate.py       # symbols, footprints
python parts/polymer/panasonic/make_models.py    # missing 3D models (needs cadquery-ocp)
```

**Footprints**: one per case. The "+" is between the pads, or outside the body on the small
and 3-terminal cases. The courtyard follows the body and pads, not the "+".

**3D models** are Panasonic's, turned so the anode is at pad 1 and coloured, since the
originals are plain grey. The light bar marks the anode. A second model adds the solder
fillets.

## Markings

The library models are blank. `mark_models.py` makes copies with text on the body, only for
the parts you use: `6TPE` and `150` on a POSCAP, series, capacitance and voltage on an SP-Cap.

```sh
python parts/polymer/panasonic/mark_models.py --mpn 6TPE150MI EEFSX0D331E4
python parts/polymer/panasonic/mark_models.py --pcb board.kicad_pcb
```

It works like the [can capacitor script](../../electrolytic/panasonic/README.md#markings), in the
same Minecraft font. The layout is simplified, not a copy of Panasonic's print.

## What was checked

- Capacitance and voltage of all 426 parts match the codes in the part number, except
  `1CTQC15173F1`, a special part whose 150 uF is not coded the usual way. It is as printed in the datasheet.
- The drawn outline is the molded body and matches Panasonic's 3D model to 0.1 mm on every case.
  The datasheet length also counts the terminals.
- Terminals of all 20 models sit on copper.
- All footprints pass `tools/check_footprints.py`.
- Nothing has been opened in KiCad itself yet.

## Check before use

- **SP-Cap land length** comes from a drawing Panasonic calls "typical".
- **3-terminal SP-Caps:** the meaning of two land dimensions (P3, P4) was inferred from the drawing
  and the STEP model. Compare with the datasheet before you order boards.
- **Anode end of the 3D models:** most of Panasonic's files carry no polarity mark. The end was
  chosen to match pad 1; the copper and silkscreen don't depend on it.
- **LR series:** for two parts the site and the datasheet disagree. The datasheet is used.
- Other notes are marked `# CHECK:` in `data/`.
