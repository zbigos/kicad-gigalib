# Contributing

## Fixing a part

The symbols, footprints and 3D models are generated, so don't edit them by hand.

Unpack the 3D models and datasheets first: `python tools/archive.py unpack --datasheets`.

1. Find the value in `parts/<type>/<vendor>/data/`, or the rule in that
   folder's `generate.py`.
2. Fix it there. Name the document and page you took it from in a comment.
3. Regenerate and check:

   ```sh
   python parts/<type>/<vendor>/generate.py
   python parts/<type>/<vendor>/make_models.py    # builds missing models only
   python tools/check_footprints.py               # must report 0 problems
   python tools/archive.py pack                   # if a 3D model or datasheet changed
   git diff --stat
   ```

4. Look at the diff. Symbols and footprints regenerate byte for byte, so
   anything you didn't mean to change is a bug.
5. Commit the data change together with the regenerated files.

## 3D models and datasheets

STEP files and everything in `datasheets/` are not in git one by one. They are in `archives/models/<type>.zip` and
`archives/datasheets/<type>.zip`, in Git LFS.

- **After a pull:** `python tools/archive.py unpack`. It keeps files you changed yourself.
- **After adding, changing or deleting one:** `python tools/archive.py pack`, and commit the zips.
- **Two branches changed the same zip:** merge master locally, then `python tools/archive.py merge`. It merges the zips
  file by file and stages them.
- **A branch from before the zips** that brings loose files: merge master, run `unpack --datasheets`, then `pack`.
  It takes loose files out of git.
- Models we may not pass on go in the vendor folder's `.gitignore`. They are never packed.

## Setup

Python 3.11 or newer. `generate.py`, `make_db.py` and the parts index use only
the standard library. The rest needs:

| For | Install |
|---|---|
| `make_models.py` | `pip install cadquery-ocp` |
| `tools/check_footprints.py` | `pip install shapely` |
| `tools/parts_mcp/server.py` | `pip install mcp` (2.x) |
| `tools/render/` | `pip install -r tools/render/requirements.txt` |

## Adding a vendor or part type

1. Create `parts/<type>/<vendor>/` with the layout shown in the
   [README](README.md#layout). The existing folders are the templates.
2. Put the vendor's documents in `datasheets/` and what you read from them in
   `data/` (TOML for packages and series, CSV for long part lists).
3. Write `generate.py`. `common/kicad.py` has the file writers and the silk and
   courtyard geometry; `common/chip.py` draws any two-terminal chip;
   `common/polarized.py` has the polarized-capacitor symbol; `common/inductor.py` the
   inductor symbol and two-pad silkscreen; `common/choke.py` common mode chokes; `common/ceramic.py` draws crystal and
   oscillator packages with 4, 6 or 8 pads; `common/ic.py` does symbols, footprints and models of ICs in standard packages.
4. Write `make_models.py`. Prefer the vendor's STEP model where you can get one
   (`common/vendor_step.py` turns it to KiCad's axes).
   Otherwise draw the part from its dimensions with `common/step.py`.
   `common/solder.py` makes the solder models.
5. A new part type also needs an entry in `tools/parts_mcp/categories.toml` and
   in `TABLES` in `tools/make_db.py`. Both already have entries for inductors,
   polarized capacitors, LDOs and MOSFETs, and `categories.toml` has one for ICs.
6. Write the folder's `README.md` with the same sections as the existing ones,
   and a `row.toml` (`type`, `vendor`, `contents`)
   for the table in the main README. Don't edit that table: GitHub Actions rebuilds it after the
   merge, counts included. Change `row.toml` when the contents change.

## What the pull request (MR) must contain

Every PR that adds or changes parts needs these. Counts and status go in its description:

- **Part counts**: parts and footprints per series, and the totals before and after.
- **Production status**: say whether every part is recommended for new designs, and
  which document or page you checked. Name any series the vendor marks as NRND/NRFND,
  discontinued or obsolete, and confirm that it was left out.
- **Renders**, made as described in [docs/rendering.md](docs/rendering.md):
  - the 3D parts sitting on their footprints
  - the footprints on their own (copper, silkscreen, courtyard)

  Attach them to the PR, **don't commit them**. GitHub Actions redraws the pictures in the READMEs after the merge.

  Pick the smallest, the largest and anything unusual.

## Conventions

**Symbols**
- One symbol per orderable part number, extending one base symbol per vendor.
  The base name's prefix sets the category: `R_`, `C_`, `L_`, `FB_`, `FL_`, `CP_`, `Q_`, `U_`, `Y_`, `X_`.
- `Value` is the part number. `Spec` is the short visible summary. Everything
  else is a hidden field with its unit in the text (`25 V`, `10uF`).

**Footprints**
- Copper is the manufacturer's recommended land pattern. Where they give a
  range, use the midpoint.
- Silkscreen stays 0.2 mm from copper. On two-terminal chips it is only drawn between the pads:
  a box from 0805 up, a solid bar on 0603, nothing on 0402 and smaller.
- Courtyard is 0.25 mm around body and pads, and does not grow for a "+" or pin-1 mark. On chips
  up to 0603 it is a plain box with 0.1 mm corners.
- `F.Fab` shows the real body outline.

**Data**
- Only parts in production. Leave out anything the vendor marks as not recommended
  for new design, discontinued or obsolete.
- Every number comes from a document in `datasheets/` or a named web source.
- Mark guesses, conflicts and readings you're unsure of with `# CHECK:`, and
  list the ones that matter in the vendor README under "Check before use".
- Build part numbers from the datasheet's ordering code and compare some with
  examples the vendor prints.
