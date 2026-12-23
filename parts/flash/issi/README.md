# ISSI IS25LP and IS25WP SPI NOR flash

80 orderable part numbers, 8-pin.

Lands are IPC-7351B nominal: no land pattern was found in the datasheets used. Footprints and symbols
come from `data/flash.toml` through `common/flash.py`. 3D models are drawn from the datasheet dimensions.

The datasheet PDFs are not in the repository; `data/flash.toml` has their addresses.

## Check before use

- IS25LP (3 V) and IS25WP (1.8 V), 16 to 128 Mbit, extended temperature (-40 to +105 C) 8-pin parts. Automotive (A3), 16-pin and BGA are left out.
- Production status: only the IS25LP016D was seen listed as "Prod" on issi.com; the others are **not verified**.
- No current datasheet link for the IS25LP and IS25WP 016D and 064D symbols (`~`).
- Nothing has been opened in KiCad yet.
