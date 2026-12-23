# Macronix MX25L (3 V) and MX25U (1.8 V) SPI NOR flash

40 orderable part numbers, 8-pin.

Lands are IPC-7351B nominal: no land pattern was found in the datasheets used. Footprints and symbols
come from `data/flash.toml` through `common/flash.py`. 3D models are drawn from the datasheet dimensions.

The datasheet PDFs are not in the repository; `data/flash.toml` has their addresses.

## Check before use

- MX25L1606E, 3233F, 6433F, 12833F: 8-pin parts from each ordering table. 16-pin, DIP and BGA are left out.
- **MX25L1606E has no quad mode**: the symbol pins named IO2 and IO3 are WP# and HOLD# on it.
- Production status is **not verified**.
- Nothing has been opened in KiCad yet.
- MX25U1632F to 12832F (1.8 V) added. Left out: 16-pin, BGA, WLCSP.
