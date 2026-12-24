# Renders

A pull request that adds or changes parts needs three pictures:

| Picture | Made by | Where it goes |
|---|---|---|
| The family's parts on their footprints | `tools/render/render.py <family>` | committed, `docs/renders/<family>.png` |
| The board with every family, shown in the main README | `tools/render/render.py all` | committed, `docs/renders/all.png` |
| The footprints, flat | `tools/render/footprints.py` | attached to the pull request, not committed |

KiCad isn't needed. Install once:

```sh
pip install cadquery-ocp shapely numpy pillow numba matplotlib
```

## 1. Choose the parts

[`tools/render/scenes.toml`](../tools/render/scenes.toml) lists what is in each picture, as rows from
back to front.

`[all]` needs no list: it shows every footprint in the repository, biggest at the back. If a new library would take over
the picture, leave some of it out with `skip`.

- **New family:** add a section named after it.
- **Existing family:** add the new sizes to its section.

```toml
[ldos]
gap = 1.5
margin = 1.2
rows = [
  ["TO-263-3_TI_KTT0003B", "TO-252-3_TI_NDP0003B"],
  ["SOT-223-4_TI_DCY0004A", "SOT-23-5_TI_DBV0005A"],
]
```

An entry is a footprint name. For a part with a printed marking, add the part number:
`"CP_Panasonic_D8x10.2 @ EEEFK1V101P"`. The marked model is made for you by the family's `mark_models.py`.

Put big parts at the back, so that they don't hide small ones. Show the smallest, the largest and
anything unusual.

## 2. Draw

```sh
python tools/render/render.py ldos all
python tools/render/footprints.py --out footprints.png parts/ldo/ti/footprints/TI_Packages.pretty
```

A picture takes seconds, `all` about a minute. The first run takes several minutes: marked models and the triangles
of every 3D model are made once and kept in `tools/render/marked/` (not in git). Both are made again when what they
come from changes, so deleting the folder is only needed to free space. Without a name, `render.py` draws all of
them; only do that if something changed for every family.

For a big library, give `footprints.py` a few `.kicad_mod` files instead of the whole folder.

## 3. Look at them

The renders show mistakes that the checks don't:

- Do the leads sit on the pads, and does the pin 1 mark on the part match the footprint?
- Is anything floating, sunk into the board or lying on its side?
- Do the colours match the other families? Dark grey body, one shade of tin.

## 4. Commit

1. New family: add its picture to [`docs/renders/README.md`](renders/README.md).
2. Commit the pictures with `scenes.toml`.
3. Show the family's picture in the pull request too, and attach the footprint picture.

Keep the look as it is: aligned rows, transparent background, no captions, no solder fillets.
