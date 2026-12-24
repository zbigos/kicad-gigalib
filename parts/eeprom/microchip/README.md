# Microchip Microwire EEPROMs, 2 kbit

93AA56, 93LC56 and 93C56, each as A, B and C version: 180 part numbers in 7 packages.

| Series | Supply | | Version | Organization |
|---|---|---|---|---|
| 93AA56 | 1.8 to 5.5 V | | A | 256 x 8 |
| 93LC56 | 2.5 to 5.5 V | | B | 128 x 16 |
| 93C56 | 4.5 to 5.5 V | | C | either, set by the ORG pin |

Packages: PDIP-8, SOIC-8 (standard and rotated pinout, X), TSSOP-8, MSOP-8, SOT-23-6 (A and B), DFN-8 and TDFN-8 2x3.
For FTDI's chips take a B version, such as `93LC56BT-I/OT`.

## What a part looks like

`93LC56BT-I/OT` from `Microchip_EEPROM`. Pins without a function (NC, and ORG on the A and B versions) are hidden and not
connected. Symbol and 3D model say `EEPROM`, `Microchip` and `2 kbit`. On the real part is a code instead, see p. 14 of the
datasheet.

## Where the data comes from

| What | Source |
|---|---|
| Pins, supply, ordering code | `datasheets/21794G.pdf`, DS21794G, December 2011. All 12 examples of p. 33 are in the library |
| Pads | Microchip's land patterns in the same file, except for the PDIP |
| Status | Microchip's product pages, through web search, 2026-12-24: 93AA56B, 93AA56C, 93LC56B, 93C56B and 93C56C in production |
| Stock | DigiKey, 2026-12-24: 14,610 of 93LC56BT-I/OT, 9,901 of 93LC56B-I/SN |

## How it is generated

```sh
python parts/eeprom/microchip/generate.py
python parts/eeprom/microchip/make_models.py    # needs cadquery-ocp
```

The part numbers come from the ordering code. The DFN has the extended temperature range on the 93LC56C only, as in the table
of marking codes on p. 14.

## Check before use

- **Status of 93AA56A, 93LC56A, 93C56A and 93LC56C was not seen.** Nor is every combination sure to be stocked.
- **93LC56 and 93AA56 without a letter are older parts** that Microchip doesn't recommend for new designs. They are not in here.
- **Rotated pinout (X):** doesn't fit the pads of the standard SOIC's circuit.
- **PDIP:** the datasheet has no layout. Pads of 2.4 x 1.6 mm with holes of 0.8 mm were chosen.
- **Thermal pad of DFN and TDFN:** the datasheet calls it optional and doesn't say what it is connected to. It is pin 9, EP.
