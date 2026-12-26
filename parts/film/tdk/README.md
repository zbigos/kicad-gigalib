# TDK film capacitor

118 parts: the B32652 ordering tables (15 mm lead spacing), 59 ratings from 1 nF to 1 uF and 250 to 2000 V DC,
each in 10 % (K) and 5 % (J), untaped. Polypropylene.

| Box, w x h (all 18 mm long) | Footprints |
|---|---|
| 5 x 10.5, 6 x 11, 7 x 12.5, 8.5 x 14.5, 9 x 17.5, 11 x 18.5 | 6, one per width |

## What a part looks like

`B32652A2472K000` from `TDK_Film_Capacitor`, a plain capacitor.

## Where the data comes from

| What | Source |
|---|---|
| Ordering code, size, ratings | `datasheets/b3265x.pdf`, December 2012, p. 2, 9 to 11 and 20; the tables are in `data/b32652.csv` |
| Status | **not checked per part.** Mouser, 2026-12-26: B32652A2472K000 is not stocked; "B32652A2472K" (bulk) has 1,336 |

## How it is generated

```sh
python parts/film/tdk/generate.py
python parts/film/tdk/make_models.py    # needs cadquery-ocp
```

## Check before use

- **The datasheet is from 2012.** A newer one was not checked, so some ratings may no longer be made.
- **B32651 and B32653 to B32656**, on the same sheet, are not included. Nor are the taped packing codes.
- **Mouser's "B32652A2472K"** has no packaging code; it is taken to be the bulk part, not confirmed.
- **No silkscreen** between pads: they carry up to 2 kV. Keep copper and vias from between them too.
