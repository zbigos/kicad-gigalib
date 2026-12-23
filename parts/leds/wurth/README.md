# Würth Elektronik chip LEDs

28 water clear chip LEDs: seven colours in four sizes.

| Colour | Dom. λ | 0402 (WL-SMCC) | 0603 (WL-SMCW) | 0805 (WL-SMCW) | 1206 (WL-SMCW) |
|---|---|---|---|---|---|
| Red | 625 nm | `150040RS73240` | `150060RS75000` | `150080RS75000` | `150120RS75000` |
| Super red | 630 nm | `150040SS73240` | `150060SS75000` | `150080SS75000` | `150120SS75000` |
| Amber | 605 nm | `150040AS73240` | `150060AS75000` | `150080AS75000` | `150120AS75000` |
| Yellow | 590 nm | `150040YS73240` | `150060YS75000` | `150080YS75000` | `150120YS75000` |
| Bright green (yellow-green) | 570 nm | `150040VS73240` | `150060VS75000` | `150080VS75000` | `150120VS75000` |
| Green | 525 nm | `150040GS73240` | `150060GS75000` | `150080GS75000` | `150120GS75000` |
| Blue | 470 nm | `150040BS73240` | `150060BS75000` | `150080BS75000` | `150120BS75000` |

**No white.** The 0402 white's datasheet (`150040WS73240`) was still marked DRAFT, and the 0603
white's (`150060WS75000`) puts the anode on pin 1, the opposite of every other part here.

## What a part looks like

`150060RS75000`: visible `Spec` is `Red 625nm 250mcd`; hidden fields carry wavelength, intensity
(typ and min), forward voltage (typ and max), current and power limits, viewing angle, case and
datasheet link. All in `symbols/Wurth_LED.kicad_sym`. Pin 1 is the cathode (K), pin 2 the anode.

## Where the data comes from

| File | Source |
|---|---|
| `data/leds.csv` | Page 1 and 2 of each part's datasheet, `https://www.we-online.com/components/products/datasheet/<order code>.pdf`, revision and date in the last two columns. Read on screen on 2026-12-23. |
| `data/packages.toml` | Dimensions and recommended land pattern from the same drawings. |
| `datasheets/` | Not included yet (see below). |

## How it is generated

```sh
python parts/leds/wurth/generate.py       # symbols, footprints
python parts/leds/wurth/make_models.py    # missing 3D models (needs cadquery-ocp)
```

**Footprints**: `D_Wurth_<size>_<colour>`. The colours of a size have identical copper; each has
its own footprint so that it carries its own 3D model. Cathode (pin 1) on the silkscreen:
0805 and 1206 have no silk outline, only a filled arrow between the pads pointing at it; 0402 and 0603 have a dot left
of pad 1, just outside the courtyard. The mark does not change the courtyard.

**3D models** are drawn from the datasheet dimensions, not supplied by Würth: white substrate, tin
terminals, a green cathode mark, a **clear see-through lens** and inside it a **square block in
the emitting colour** standing for the die. The block is there to tell the LEDs apart; it is not the
size or colour of the real die. The display colours were picked by eye. A second model adds the
solder.

## Check before use

- **The datasheet PDFs are not in `datasheets/`.** Add them for traceability.
- **The values were typed in by hand from the rendered datasheets.** Check critical ones.
- **Stock was only sampled.** On 2026-12-23 findchips.com listed Mouser and/or Newark
  stock for 150060RS75000, 150040GS73240, 150040BS73240, 150080VS75000 (a cached
  copy of the page) and 150120SS75000. The other 23 were not checked. Würth's
  catalog shows these series as Active.
- **The see-through lens has not been viewed in KiCad.** It is checked only in
  renders made outside KiCad.
- **The 0805 and 1206 datasheets give no maximum reverse voltage**, so the field is absent.
- Nothing has been opened in KiCad yet.
