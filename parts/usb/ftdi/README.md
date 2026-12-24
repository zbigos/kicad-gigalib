# FTDI USB bridge

FT232H: USB 2.0 Hi-Speed to one channel of 245 FIFO (synchronous at 60 MHz, or asynchronous), UART, JTAG, SPI or I2C.

| Part number | Package | Packing |
|---|---|---|
| FT232HL-REEL, FT232HL-TRAY | LQFP-48 7x7 | 1500, 250 |
| FT232HQ-REEL, FT232HQ-TRAY | VQFN-48 8x8 | 3000, 260 |

The FIFO modes need an EEPROM of 128 x 16 bits: 93LC56BT-I/OT from [`eeprom/microchip`](../../eeprom/microchip/) is the one
FTDI draws.

## What a part looks like

`FT232HL-REEL` from `FTDI_USB`: supplies, USB and EEPROM on the left, VPHY and VPLL on top for their filters, ADBUS and ACBUS on the right. The block diagram inside follows figure 2.1 of the datasheet. All VCCIO and all GND
pins are stacked. The names are those of the datasheet's tables; its figures call pins 1, 2 and 38 XCSI, XCSO and VCCCORE.

## Where the data comes from

| What | Source |
|---|---|
| Pins, limits, package dimensions | `datasheets/DS_FT232H.pdf`, FT_000288 version 2.3 |
| Pads | IPC-7351B nominal, with at least 0.2 mm between pads: FTDI gives no land pattern |
| Pin numbers | compared with KiCad's own FT232H symbol: all 48 agree |
| Status | DigiKey, 2026-12-24: FT232HL-REEL active. LCSC, same day: 4,643 FT232HL-REEL and 572 FT232HQ-REEL in stock |

## How it is generated

```sh
python parts/usb/ftdi/generate.py
python parts/usb/ftdi/make_models.py    # needs cadquery-ocp
```

## Check before use

- **Stock:** DigiKey and Mouser had none on 2026-12-24.
- **VBUS of more than 5.5 V:** the chip can't run from it, and FTDI's 39 kOhm from VBUS to ACBUS7 isn't enough protection either.
- **3.3 V at VREGIN** needs revision C of the chip (table 5.2, note 1).
- **Packages:** the overall sizes have no tolerance in the datasheet; +-0.2 mm (LQFP) and +-0.1 mm (QFN) were assumed.
- **Thermal vias:** the FT232HQ footprint has none. Place your own under the pad.
