# Labfacility miniature thermocouple socket

| Part number | Type | Contacts | Mounting |
|---|---|---|---|
| XE-1139-001 | K, ANSI colour (yellow), miniature flat-pin | 2, thermocouple alloy | PCB, through hole |

DigiKey sells it as "ANSI TYPE K PCB SOCKET AM-K-PCB".

## Placing it

The plug comes in from below at rotation 0: the plug face is 16.25 mm below the pins, which sit on the x axis.
Pin 1 (+) is on the right, with a square pad; silkscreen marks both pins.

## What a part looks like

`XE-1139-001` from `Labfacility_Thermocouple`, base symbol `J_Thermocouple_Socket`: pin 1 is +, pin 2 is -, at the
places of a 1 x 2 connector.

## Where the data comes from

| What | Source |
|---|---|
| Part number, type, status | DigiKey 5425-XE-1139-001-ND, 2027-01-01: active, in stock |
| Pins, pitch, body | measured on Labfacility's 3D model in `vendor_step/`: two 1.3 mm pins 7.9 mm apart, body 20.5 x 16.6 mm. No drawing was available |
| Pads | 1.6 mm drill, 2.6 mm pad: 0.3 mm over the pin, # CHECK: against a Labfacility drawing when one turns up |
| 3D model | Labfacility's, in `vendor_step/`; its file name is "11438-212-Yellow-Miniature PCB socket old dwg see 20403" |

## How it is generated

```sh
python parts/connectors/labfacility/generate.py
python parts/connectors/labfacility/make_models.py    # needs cadquery-ocp
```

`make_models.py` turns the vendor model a quarter turn to the footprint's axes and keeps its colours. Its two contact
springs are dense B-splines, 7 MB each: they are refitted to 0.002 mm, which keeps their volume and brings the
model from 15 MB to 1 MB.

## Check before use

- **Thermocouple alloy contacts:** route the pins to the cold-junction sensor with short, equal traces and keep them
  at the same temperature.
