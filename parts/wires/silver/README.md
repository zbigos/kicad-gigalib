# Straight silver wire between two boards

For stacked boards that are joined by bare wire and then potted: one plated hole on each board, with the wire standing in it.

| Wire | Hole | Pad | Field at the wire, 10 kV, 20 mm from ground |
|---|---|---|---|
| 0.5 mm | 0.8 mm | 1.6 mm | 7.9 kV/mm |
| 0.8 mm | 1.1 mm | 2.2 mm | 5.4 kV/mm |
| 1.0 mm | 1.3 mm | 2.6 mm | 4.6 kV/mm |
| 1.5 mm | 1.8 mm | 3.6 mm | 3.4 kV/mm |
| 2.0 mm | 2.3 mm | 4.6 mm | 2.7 kV/mm |

The field is V / (r ln(2h / r)), a long wire of radius r at height h over a flat ground. It is for comparing the sizes, not a safety margin.
Closer to ground it is higher.

## Using it

- **On the board the wire starts from:** `Silver_Wire:Wire_Silver_D1.0mm_L40mm`. `L` is the gap between the facing sides of the boards, 5 to 80 mm
  in steps of 5. The 3D model shows the wire going up from the top side.
- **On the other board:** `Silver_Wire:Wire_Silver_D1.0mm_FarEnd`, the same pad without a 3D model. Otherwise every wire would be drawn twice.
- **Cut length:** the gap plus 5.2 mm, for two 1.6 mm boards and 1 mm to solder on each.
- **Wire on the bottom side:** flip the footprint, and the model goes down.
- **Symbol:** KiCad's `Connector_Generic:Conn_01x01`, or any other with one pin. There is no part symbol.

A gap between two sizes: take the nearest, only the 3D model changes.

## Where the data comes from

There is no document. Holes are 0.3 mm over the wire and pads are twice the hole: our own choice, in `data/wires.toml`.

## How it is generated

```sh
python parts/wires/silver/generate.py
python parts/wires/silver/make_models.py    # needs cadquery-ocp
```

## Check before use

- **Both pads must sit exactly over each other** when the boards are stacked. KiCad doesn't check that between two boards.
- **Clearance is up to the board.** The footprint has no high-voltage keep-out.
