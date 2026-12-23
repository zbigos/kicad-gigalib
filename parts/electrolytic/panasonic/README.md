# Panasonic aluminium and hybrid can capacitors

1,176 SMD can (V-chip) capacitors, all in production.

| Library | Series | Sizes | Parts | Footprints |
|---|---|---|---|---|
| `Panasonic_AluCaps` | FK, FN, TG: aluminium electrolytic, 6.3 to 100 V | 4 x 5.8 to 18 x 16.5 mm | 808 | 18 |
| `Panasonic_HybridCaps` | ZA, ZC, ZE, ZF, ZK, ZKU, ZL, ZS, ZSU, ZT, ZTU, ZU, ZUU, ZV, ZVU: conductive polymer hybrid, 25 to 80 V | 5 x 5.8 to 10 x 16.5 mm | 368 | 13 |

Both include the anti-vibration (30 G) versions. **The HA series is left out**, because
Panasonic marks it "not recommended for new design". Halogen-free twins and radial leaded
parts are not included.

## What a part looks like

`EEEFK1V101P` from `Panasonic_AluCaps`:

| Field | Value |
|---|---|
| Spec (visible) | 100uF 35V |
| Capacitance, Tolerance, Voltage | 100uF, 20%, 35 V |
| Size, Height | D8x10.2 mm, 10.2 mm |
| Ripple current | 600 mA rms at 100 kHz |
| Impedance (FK) or ESR (FN, TG, hybrid) | 0.16 Ohm at 100 kHz |
| Endurance, Leakage, tan delta | 2000 h at 105 C, 35 uA, 0.12 |
| Series | FK, or FK-HT / FK-MS-HT / FN-HV for the high-temperature reflow and high-voltage parts |
| Reflow, Anti-vibration, AEC-Q200 | from the datasheet |

Pin 1 is +.

## Where the data comes from

| File | Source |
|---|---|
| `data/<alu or hybrid>/parts/*.csv` | The characteristics tables of the series datasheets, one file per datasheet. Each file names its document and revision. |
| `data/*/series.toml` | Series-level facts, part-number rules and the datasheet link |
| `data/*/packages.toml` | Can and seat-plate dimensions and land patterns. The hybrid lands come from Panasonic's mounting document `DMD0000COL4`. |
| `data/*/models.toml` | Which Panasonic STEP file belongs to which can |
| `datasheets/` | The 21 documents, as downloaded in December 2026 |
| `vendor_step/` | Panasonic's own STEP models, from its CAD download page. The two families share files. |

## How it is generated

```sh
python parts/electrolytic/panasonic/generate.py       # symbols, footprints
python parts/electrolytic/panasonic/make_models.py    # missing 3D models (needs cadquery-ocp)
```

**Footprints**: one per can size, plus `_AntiVibration` versions with cross-shaped lands
under the extra support terminals. The silkscreen follows the seat plate, whose two
chamfered corners are on the + side. The "+" sits in the chamfered corner, or just outside it
when there is no room. The courtyard follows the body and pads, not the "+".

**3D models** are Panasonic's, turned so + is at pad 1 and coloured, since the originals are
plain grey. The black print on the can top marks the minus side.

The two 10 x 10.2 mm files point the other way from all the others (`pin1` in `models.toml`).
`make_models.py` checks each file's own cathode print and stops if it ends up on the + side.

## Markings

The library models are blank. `mark_models.py` makes copies with series, capacitance (uF) and
voltage on the can top, only for the parts you use:

```sh
python parts/electrolytic/panasonic/mark_models.py --mpn EEEFK1V101P EEHZA1E101XP
python parts/electrolytic/panasonic/mark_models.py --pcb board.kicad_pcb
```

The first writes `marked/<MPN>.step`. The second makes a copy for every one of these
capacitors on the board in `3dmodels/marked/` next to it, points each part at its copy, and
backs the board up to `.bak`. It is safe to run again. A part on a footprint that isn't its
library footprint is reported and left alone.

The font is Minecraft's, as on the resistors. The layout is simplified: real cans show the
capacitance, a voltage code with the series, and a lot number.

## What was checked

- Capacitance and voltage of all 1,176 parts match the codes in the part number.
- Every part's can size matches its footprint.
- The 95 anti-vibration TG part numbers were built from Panasonic's rule. Each one has a
  product page on Panasonic's site, and none is marked NRFND (2026-12-23).
- On all 31 models, the chamfered corners are on the + side, the print is on the minus side
  and the terminals sit on copper.
- All footprints pass `tools/check_footprints.py`.
- Nothing has been opened in KiCad itself yet.

## Check before use

- **6.3 mm anti-vibration aluminium cans:** Panasonic's land dimensions add up to 3.7 mm in one
  place and 3.6 mm in another. The hybrid document has no such conflict.
- **The seat-plate chamfer is estimated** from the drawings. It only affects the silkscreen
  and Fab outline; on the largest cans the drawn corner sticks out a little beyond the model's.
- **On D4x5.8 the "+" is outside the courtyard**, so a close neighbour can cover it.
- Other notes are marked `# CHECK:` in `data/`.
