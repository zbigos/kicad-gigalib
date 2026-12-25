# Renders

**Don't commit pictures.** After every merge that changes parts, GitHub Actions
([`renders.yml`](../.github/workflows/renders.yml)) draws them all and puts them on the branch
[`renders`](https://github.com/zbigos/kicad-gigalib/tree/renders). The READMEs show them from there, a few minutes later.
That branch only keeps the latest pictures.

| Picture | Made by | Where it goes |
|---|---|---|
| Each family's parts on their footprints | `tools/render/render.py <family>` | drawn after the merge |
| The pile at the top of the main README: 4000 random parts dropped on a board | `tools/render/pile.py` | drawn after the merge |
| The board with every family | `tools/render/render.py all` | drawn after the merge |
| The footprints, flat | `tools/render/footprints.py` | attached to the pull request |

In a pull request, choose the parts (1), draw your family's picture to check it (2 and 3), and commit your scene file (4).

KiCad isn't needed. Install once:

```sh
pip install -r tools/render/requirements.txt
```

## 1. Choose the parts

Each picture has its own file in [`tools/render/scenes/`](../tools/render/scenes/), named after it, which lists its parts
as rows from back to front. One file per picture keeps pull requests from clashing.

`all.toml` needs no list: it shows every footprint in the repository, biggest at the back. If a new library would take over
the picture, leave some of it out with `skip`.

- **New family:** add a file named after it.
- **Existing family:** add the new sizes to its file.

`scenes/ldos.toml`:

```toml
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
python tools/render/render.py ldos
python tools/render/footprints.py --out footprints.png parts/ldo/ti/footprints/TI_Packages.pretty
```

A picture takes seconds, `all` about a minute. The first run takes several minutes: marked models and the triangles
of every 3D model are made once and kept in `tools/render/marked/` (not in git). Both are made again when what they
come from changes, so deleting the folder is only needed to free space. Without a name, `render.py` draws all of
them; leave that to GitHub Actions. The files in `docs/renders/` are ignored by git.

For a big library, give `footprints.py` a few `.kicad_mod` files instead of the whole folder.

## 3. Look at them

The renders show mistakes that the checks don't:

- Do the leads sit on the pads, and does the pin 1 mark on the part match the footprint?
- Is anything floating, sunk into the board or lying on its side?
- Do the colours match the other families? Dark grey body, one shade of tin.

## 4. Commit

1. New family: add its picture to [`docs/renders/README.md`](renders/README.md), with the same kind of link as the others.
2. Commit the scene file, not the pictures.
3. Attach the family's picture and the footprint picture to the pull request.

Keep the look as it is: aligned rows, transparent background, no captions, no solder fillets.
