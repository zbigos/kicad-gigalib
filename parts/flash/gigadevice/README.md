# GigaDevice SPI NOR flash: GD25Q..E (3.3 V) and GD25LQ..E (1.8 V)

106 orderable part numbers, 8-pin.

Lands are IPC-7351B nominal: the datasheets read here give no land pattern. Footprints and symbols
come from `data/flash.toml` through `common/flash.py`. 3D models are drawn from the datasheet dimensions.

The datasheet PDFs are not in the repository; `data/flash.toml` has their addresses.

## Check before use

- Production status is **not verified**.
- Nothing has been opened in KiCad yet.
- Quad mode is off from the factory: set QE before quad reads.
- GD25Q16E has no datasheet link in its symbols.
- GD25LQ16E to 128E (1.8 V) added: temperature grades I, J, E. Left out: 16-pin, BGA, WLCSP, automotive.
