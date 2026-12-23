# Murata MLCCs

22,259 chip multilayer ceramic capacitors: every part of seven Murata series that
Murata listed as "In Production" in December 2026.

| Series | Use | Parts |
|---|---|---|
| GRM | general purpose | 9,229 |
| GQM | high Q, high power | 4,011 |
| GCM | automotive, AEC-Q200 | 3,661 |
| GJM | high Q | 3,567 |
| GRT | automotive infotainment / comfort, AEC-Q200 | 1,077 |
| GCJ | automotive, soft termination, AEC-Q200 | 616 |
| GRJ | soft termination | 98 |

## What a part looks like

`GRM21BR61E106KA73L` from `Murata_GRM_0805`:

| Field | Value |
|---|---|
| Spec (visible) | 10uF 25V X5R |
| Capacitance, Tolerance, Voltage | 10uF, ±10%, 25 V |
| Dielectric | X5R |
| Size | 0805 (2x1.25x1.25 mm) |
| Operating temperature | -55 to 85 C |
| Series, Applications | GRM (general purpose), Murata's list of allowed uses |
| AEC-Q200 | `yes` where Murata states it, otherwise absent |
| Datasheet | the part's page on pim.murata.com |

There is one symbol library per series and size: `symbols/Murata_<series>_<size>.kicad_sym`.

### Part numbers

```
GRM  21    B          R6          1E       106          K          A73         L
series size thickness dielectric  voltage  capacitance  tolerance  individual  packaging
```

Murata's export ends in `#` instead of the packaging letter, so `generate.py` adds
the 180 mm reel letter: `D` (paper tape) or `L` (embossed tape), by size and thickness.

## Where the data comes from

| File | Source |
|---|---|
| `data/parts/<series>.csv` | Murata's product search, the "Get CSV" export. `fetch_parts.py` downloads it again. |
| `data/mlcc_land.toml` | Recommended **reflow** lands and packaging rules, read from the reference sheets in `datasheets/`. The file names the sheet and page. |
| `data/mlcc_colors.toml` | Body colours for the 3D models. No standard exists; the file explains the choice. |
| `datasheets/` | One or more reference sheets for most series and sizes, plus Murata's part numbering guide (`SMD-EN.pdf`). They are samples, not one per part. |

## How it is generated

```sh
python parts/mlcc/murata/fetch_parts.py     # optional: refresh the part lists from Murata
python parts/mlcc/murata/generate.py        # symbols, footprints
python parts/mlcc/murata/make_models.py     # missing 3D models (needs cadquery-ocp)
```

**Footprints.** The name says what a footprint is for:
`C_Murata_0805_2012Metric_T1.25_X5R_Tol0.15` is an 0805, 1.25 mm thick, X5R, with
±0.15 mm on length and width.

- **Copper** depends on size and dimensional tolerance. Murata gives larger lands to
  parts with looser tolerances (0201, 0402, 0603, 0805, 1206), so `generate.py`
  picks the row from each part's length and width tolerance. The larger lands have
  a `_Tol` suffix. GQM 0805 has its own row (`_GQM`).
- **Thickness and dielectric** only change the 3D model. KiCad ties the model to the
  footprint, which is why there are 290 of them for 14 body sizes.
- The lands can look narrow next to the terminations. That is Murata's
  recommendation, which limits solder volume to avoid cracking.

**3D models** are drawn from the nominal dimensions, not supplied by Murata: ceramic body
in the dielectric's colour and Ni/Sn ends. Greys are class 1 (C0G, CH, U2J...),
browns X7x/X8x, tans X5x/X6x and JIS B. GJM and GQM are a lighter grey. The
termination width is estimated (a quarter of the length, at most 0.6 mm). A
second model adds the solder fillets.

## What was checked

- Capacitance, voltage, tolerance and dielectric of all 22,259 symbols match
  Murata's export, and the capacitance matches the code in the part number.
- All 290 footprints pass `tools/check_footprints.py`.
- Nothing has been opened in KiCad itself yet, or compared with distributor stock.

## Check before use

- **DC bias is not included.** High-capacitance X5R/X7R parts lose much of their
  capacitance at rated voltage. Look at Murata's curves (SimSurfing).
- **1808 lands are an estimate** (13 parts, `GRM42...`): no Murata table was
  found, so they are interpolated between 1210 and 1812. Verify before you use them.
- **The packaging letter is inferred** from Murata's tape rules, not listed per part.
  Check the last character before you order.
- **Two odd sizes** (codes `JN`, 1.8 x 1.0 mm, and `MD`, 0.5 x 0.25 mm; 6 parts) have
  lands that only one reference sheet lists.
- The part lists are a snapshot. Run `fetch_parts.py` to update them.
- Other notes are marked `# CHECK:` in `data/mlcc_land.toml`.
