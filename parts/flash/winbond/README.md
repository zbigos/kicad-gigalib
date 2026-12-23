# Winbond SPI NOR flash: W25Q..JV (3.3 V) and W25Q..JW (1.8 V)

61 orderable part numbers, 8-pin.

Lands are IPC-7351B nominal: the datasheets read here give no land pattern. Footprints and symbols
come from `data/flash.toml` through `common/flash.py`. 3D models are drawn from the datasheet dimensions.

The datasheet PDFs are not in the repository; `data/flash.toml` has their addresses.

## Check before use

- Production status is **not verified**.
- Nothing has been opened in KiCad yet.
- Some distributor listings mark W25Q16JVUXIQ and W25Q16JVUUIQ as end of life.
- W25Q16JW to 128JW (1.8 V) added: IQ, IN, JQ, IM. Left out: VSOP (no drawing in the datasheet), 16-pin, BGA, WLCSP.
