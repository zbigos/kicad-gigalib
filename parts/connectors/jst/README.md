# JST XH headers, upright, surface mount

JST makes no upright surface mount XH header. This library makes one out of a right-angle, through-hole header: stand it on its back,
opening up, and its solder pins lie flat on the board. The plugs, crimps and pin numbers stay the ordinary XH ones.

| | |
|---|---|
| Sizes | 2 to 16 circuits, 2.5 mm pitch |
| Footprint | `JST_XH_Upright:JST_XH_Upright_1xNN_P2.50mm_SMD` |
| Symbol | KiCad's own `Connector_Generic:Conn_01xNN`. There is no part symbol, because no maker sells this as a part |
| Rating | 3 A with AWG 22 wire, as any XH |

## Which headers fit

- **Right-angle XH headers without side walls.** Their pins run straight along the back of the housing, which rests on them.
  Nothing to change.
- **JST S*N*B-XH-A-1 with both side walls cut off flush.** The pins stand on the board and the housing hangs
  about 0.9 mm above it: put a spacer under it, or the pins take the force when a plug goes in.
- S*N*B-XH-A works too, but the gap is about 2.5 mm.

## Fitting it

- Seen from above with the two key slots at the top, circuit 1 is on the left. The gaps in the silkscreen are the slots, the triangle is circuit 1.
- Each pad has a pair of vias at both ends, so that a pull on the plug does not peel it off. They go through the whole board: keep
  other nets clear of them on every layer.
- Solder the pins where they come out from under the housing. The pad carries on underneath it for paste, or for solder that wicks in.

## Where the data comes from

| What | Source |
|---|---|
| Circuits, pitch, pins, height, key side, position of the pin row | `datasheets/exh.pdf` p. 3 |
| Circuit 1 | `datasheets/exh.pdf` p. 2, the mark on the plug |
| Length of the solder pins, walls and slots | a 3D model of a wingless 5-circuit header, maker unknown, measured 2026-12-28. Not included |
| Land | our own, there is no recommended one |

## How it is generated

```sh
python parts/connectors/jst/generate.py
python parts/connectors/jst/make_models.py    # needs cadquery-ocp
```

## Check before use

- **Not soldered yet.** Try one on a scrap board before ordering a real one.
- **Hold your header over a 1:1 print.** Wingless headers come from several makers, and only one 3D model was measured.
- **The key slots must be on the side away from the solder pins.** If they are on the same side, circuit 1 is at the other end.
