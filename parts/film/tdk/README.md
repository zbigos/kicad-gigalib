# TDK film capacitor

| Part number | Value | Rating | Package |
|---|---|---|---|
| B32652A2472K000 | 4.7 nF, 10 % | 2000 V DC / 700 V AC, polypropylene | box 18 x 9 x 17.5 mm, 15 mm lead spacing |

## What a part looks like

`B32652A2472K000` from `TDK_Film_Capacitor`, a plain capacitor.

## Where the data comes from

| What | Source |
|---|---|
| Ordering code, size, ratings | `datasheets/b3265x.pdf`, December 2012, p. 2, 11, 19 and 20 |
| Status | Mouser, 2026-12-26: B32652A2472K000 is not stocked; "B32652A2472K" (bulk) has 1,336 |

## How it is generated

```sh
python parts/film/tdk/generate.py
python parts/film/tdk/make_models.py    # needs cadquery-ocp
```

## Check before use

- **The datasheet is from 2012.** A newer one was not checked.
- **Mouser's "B32652A2472K"** has no packaging code; it is taken to be the bulk part, not confirmed.
- **No silkscreen** between pads: they carry up to 2 kV. Keep copper and vias from between them too.
