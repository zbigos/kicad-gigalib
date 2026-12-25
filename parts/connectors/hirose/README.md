# Hirose BM28 and DF40C board-to-board connectors

Fine-pitch receptacles (DS) and plugs (DP) for board to board and board to flex.

| | BM28B0.6 | DF40C |
|---|---|---|
| Pitch | 0.35 mm | 0.4 mm |
| Mated height | 0.6 mm | 1.5 mm with the DF40C-DS receptacle |
| Signal contacts | 6, 10, 16, 18, 20, 24, 30, 34, 36, 40, 44, 46, 50, 58, 60 | DS: 20, 24, 30, 34, 40, 50, 60, 70, 80, 90, 100, 120 <br> DP: the same, and 10, 12, 44 |
| Power contacts | 2, 5 A | none |
| Signal current | 0.3 A | 0.3 A (0.25 A on 120 contacts) |
| Voltage | 50 V | 50 V |
| Mating cycles | 10 | 30 |

Both packings are there: BM28 (51) 20000 and (53) 1000 per reel, DF40C (51) 5000 and (58) 1000. The 120-contact DF40C
comes as (51) only. The DF40 series has many more heights and variants; only DF40C and the 1.5 mm receptacle are here.

## What a part looks like

`BM28B0.6-10DS/2-0.35V(53)` from `Hirose_B2B`, footprint `BM28_Hirose_BM28B0.6-10DS-2-0.35V`. Pins `1`..`10` with the odd
numbers on the left of the symbol, and `P1`, `P2` for the power contacts (each is two pads at one end). The four corner
pads of a DF40C plug are `MP`: they hold it down, connect to nothing inside and aren't in the symbol.

**Pin numbering is the library's own**, because neither drawing numbers the contacts and the connectors have no polarity.
The receptacle has pin 1 bottom left, the plug top left. **Pin n of a plug mates with pin n of its receptacle**, when both
footprints are placed at the same rotation as seen through the mated pair (the plug flipped over its long axis).

Nothing on the connectors stops them being mated turned by 180 degrees. That swaps pin 1 with the other end, and P1 with P2.

## Where the data comes from

| What | Source |
|---|---|
| Ordering codes, HRS numbers, lengths, ratings, reels | `datasheets/bm28_catalog.pdf`, `df40_catalog.pdf` |
| Pads, paste, outline, height | the `*_drawing.pdf` files (BM28: 10 contacts) |
| Pad positions on other BM28 counts | the drawing's offsets from the signal span, see `data/series.toml` |

## How it is generated

```sh
python parts/connectors/hirose/generate.py
python parts/connectors/hirose/make_models.py    # needs cadquery-ocp
```

**3D models** are drawn by `make_models.py` from the drawings' outlines and sections, with simplified insides. Hirose's
STEP files are not used: their Readme doesn't allow distributing or changing them.

## Check before use

- **BM28 counts other than 10.** Only the 10-contact drawings were read. The pad spacing follows the same offsets on every
  count, as in Hirose's table. `# CHECK:` the "no conductive trace" area under the receptacle, which is stretched with the
  pin count: compare with the drawing of your count.
- **Pin numbering** against your other board and your flex, above all the orientation of the pair.
- **The keep-out under a BM28 receptacle** is a rule area in the footprint. The DF40C receptacle drawing also hatches an
  area between its pads; it is not a rule area here.
- **Stencil:** the drawings recommend 80 um (BM28) and 120 um (DF40).
- **DF40 mated height** depends on the receptacle. The DF40C plug also fits taller DF40 receptacles, which are not here.
- The drawing for `DF40C-10DS` lists it, the catalog doesn't, so it is left out.
