#!/usr/bin/env python3
"""Build a KiCad database library from the generated symbol libraries.

Reads every parts/*/*/symbols/*.kicad_sym, turns each part symbol's
fields into a database row, and writes:

    database/gigalib.sqlite     one table per part type (see TABLES);
                                 types without parts are skipped
    database/Gigalib_DB.kicad_sym     the generic symbols the rows point at
    database/gigalib.kicad_dbl  the KiCad database library definition

In KiCad you then add gigalib.kicad_dbl as a symbol library. Placing a
part from it fills in every field (MPN, footprint, datasheet, ratings) from
the row, the same as the per-part symbols do.

Needs the SQLite ODBC driver (http://www.ch-werner.de/sqliteodbc/ on Windows,
`apt install libsqliteodbc` / `brew install sqliteodbc` elsewhere).

    python tools/make_db.py
    python tools/make_db.py --driver "SQLite3 ODBC Driver"   # Windows driver name
"""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB_LIB = "Gigalib_DB"

SYMBOL_RE = re.compile(r'^\t\(symbol "([^"]+)"\n(.*?)^\t\)\n', re.S | re.M)
PROP_RE = re.compile(r'\(property "([^"]+)" "((?:[^"\\]|\\.)*)"')
EXTENDS_RE = re.compile(r'\(extends "([^"]+)"\)')

# table -> (base symbol name prefix, columns shown in the chooser, extra columns)
TABLES = {
    "Inductors": ("L_", ["Inductance", "Isat", "Iheat", "DCR typ", "Manufacturer"],
                  ["Inductance", "Tolerance", "Isat", "Iheat", "DCR typ", "DCR max", "SRF", "Size",
                   "Operating temperature", "Series", "AEC-Q200"]),
    "Resistors": ("R_", ["Resistance", "Tolerance", "Power", "Case"],
                  ["Resistance", "Tolerance", "Power", "TCR", "Voltage", "Case", "Max current", "AEC-Q200"]),
    "Capacitors": ("C_", ["Capacitance", "Voltage", "Dielectric", "Size"],
                   ["Capacitance", "Tolerance", "Voltage", "Dielectric", "Size", "Operating temperature",
                    "Series", "AEC-Q200"]),
    "PolarizedCapacitors": ("CP_", ["Capacitance", "Voltage", "Size", "ESR"],
                            ["Capacitance", "Tolerance", "Voltage", "Size", "Height", "ESR", "Impedance",
                             "Ripple current", "Endurance", "Leakage", "Anti-vibration", "Series", "AEC-Q200"]),
    "Displays": ("DS_", ["Digits", "Segments", "Common", "Digit height"],
                 ["Digits", "Segments", "Common", "Digit height", "Size"]),
    "Spacers": ("H_", ["Length", "Thread", "Hole", "Series"],
                ["Length", "Thread", "Hole", "Outer diameter", "Material", "Packaging", "Series", "Status"]),
    "Regulators": ("U_LDO_", ["Vout", "Iout", "Vin max", "Package"],
                   ["Function", "Vout", "Vin min", "Vin max", "Iout", "Accuracy", "Dropout", "Iq", "Noise", "PSRR",
                    "Package", "Pinout", "Operating temperature", "Series"]),
    "BuckConverters": ("U_BUCK_", ["Iout", "Vin max", "Frequency", "Package"],
                       ["Function", "Vin min", "Vin max", "Iout", "Frequency", "Vref", "Package", "Pinout",
                        "Operating temperature", "Series"]),
    "VTTRegulators": ("U_VTT_", ["Function", "Vin max", "Package", "Manufacturer"],
                      ["Function", "Vin min", "Vin max", "VLDOIN", "REFIN", "Current limit", "Package", "Pinout", "Packing",
                       "Operating temperature", "Series"]),
    "ADCs": ("U_ADC_", ["Channels", "Resolution", "Data rate", "Package"],
             ["Function", "Channels", "Resolution", "Data rate", "Input noise", "AVDD", "DVDD", "Package", "Pinout",
              "Operating temperature", "Series"]),
    "OpAmps": ("U_OPA_", ["Channels", "GBW", "Noise", "Package"],
               ["Function", "Channels", "GBW", "Noise", "Vin min", "Vin max", "Rail to rail", "Package", "Pinout",
                "Operating temperature", "Series"]),
    "References": ("U_REF_", ["Vout", "Accuracy", "Temperature coefficient", "Package"],
                   ["Function", "Vout", "Accuracy", "Temperature coefficient", "Vin max", "Iout", "Package", "Pinout",
                    "Operating temperature", "Series"]),
    "ClockBuffers": ("U_CLK_", ["Outputs", "Supply voltage", "Frequency max", "Package"],
                     ["Function", "Outputs", "Output type", "Supply voltage", "Input max", "Frequency max",
                      "Output impedance", "Package", "Pinout", "Operating temperature", "Series"]),
    "Logic": ("U_LOGIC_", ["Function", "Vin min", "Vin max", "Package"],
              ["Function", "Channels", "Output type", "Vin min", "Vin max", "Input max", "Package", "Pinout", "Packing",
               "Operating temperature", "Series"]),
    "AnalogMuxes": ("U_MUX_", ["Configuration", "Supply voltage", "On-resistance", "Package"],
                    ["Function", "Configuration", "Supply voltage", "VSS min", "On-resistance", "Leakage max", "On capacitance",
                     "Charge injection", "Package", "Pinout", "Operating temperature", "Series"]),
    "Flash": ("U_Flash_", ["Capacity", "Package", "Quad enable", "Manufacturer"],
              ["Function", "Capacity", "Vin min", "Vin max", "Package", "Quad enable", "Pinout",
               "Operating temperature", "Series"]),
    "SDRAM": ("U_SDRAM_", ["Capacity", "Organization", "Speed", "Package"],
              ["Function", "Capacity", "Organization", "Speed", "Vin min", "Vin max", "Package", "Pinout",
               "Operating temperature", "Series"]),
    "EEPROMs": ("U_EEPROM_", ["Capacity", "Organization", "Vin min", "Package"],
                ["Function", "Capacity", "Organization", "Vin min", "Vin max", "Package", "Pinout", "Packing",
                 "Operating temperature", "Series"]),
    "UsbICs": ("U_USB_", ["Function", "Package", "Manufacturer"],
               ["Function", "Vin min", "Vin max", "Vio", "Package", "Pinout", "Packing", "Operating temperature", "Series"]),
    "UsbConnectors": ("J_USB_", ["Type", "Contacts", "Voltage", "Current"],
                      ["Type", "Contacts", "Voltage", "Current", "Mating cycles", "Contact plating", "Termination", "PCB thickness",
                       "Operating temperature", "Series"]),
    "FerriteBeads": ("FB_", ["Impedance", "Rated current", "DCR max", "Size"],
                     ["Impedance", "Tolerance", "Impedance min", "Rated current", "Rated current 125C",
                      "Rated current 150C", "DCR max", "Size", "Operating temperature", "Series", "AEC-Q200"]),
    "Switches": ("SW_", ["Operating force", "Height", "Actuator colour", "Manufacturer"],
                 ["Contacts", "Operating force", "Force tolerance", "Operating life", "Travel", "Actuator colour",
                  "Voltage", "Current", "Height", "Size", "Operating temperature", "Series", "Function", "Contact plating",
                  "Mounting", "Power"]),
    "Encoders": ("ENC_", ["Pulses per turn", "Detents", "Shaft length", "Manufacturer"],
                 ["Pulses per turn", "Detents", "Shaft length", "Shaft", "Flat length", "Bushing", "Switch", "Contact rating",
                  "Rotational life", "Operating temperature", "Series"]),
    "Shields": ("SH_", ["Type", "Size", "Manufacturer"],
                ["Type", "Size", "Height", "Assembled height", "Material", "Mates with", "Series"]),
    "Fuses": ("F_", ["Hold current", "Trip current", "Voltage", "Size"],
              ["Hold current", "Trip current", "Voltage", "Fault current max", "Power tripped", "Time to trip max",
               "Resistance min", "Resistance max", "Size", "Height max", "Operating temperature", "Series", "AEC-Q200"]),
    "CommonModeChokes": ("FL_CMC_", ["Impedance", "Rated current", "DCR max", "Leakage inductance"],
                         ["Impedance", "Peak impedance", "Inductance", "Leakage inductance", "Rated current", "DCR max",
                          "Voltage", "Winding", "Pinout", "Size", "Operating temperature", "Series", "AEC-Q200"]),
    "MOSFETs": ("Q_", ["Channel", "Vds", "Id", "Rds(on)", "Package"],
                ["Channel", "Vds", "Id", "Rds(on)", "Vgs max", "Vgs(th)", "Qg", "Package", "Pinout",
                 "Technology", "Features", "Qualification", "Operating temperature"]),
    "MemoryConnectors": (("J_CAMM", "J_SOCAMM"), ["Type", "Contacts", "Height", "PCB thickness"],
                         ["Type", "Contacts", "Pitch", "Height", "Contact plating", "PCB thickness", "Status"]),
    "SfpCages": ("J_SFP_Cage", ["Ports", "Type", "Termination", "Manufacturer"],
                 ["Ports", "Type", "Termination", "PCB thickness", "Operating temperature", "Series"]),
    "SfpConnectors": ("J_SFP_Connector", ["Type", "Contact plating", "Contact current", "Manufacturer"],
                      ["Type", "Contact plating", "Contact current", "Termination", "Series"]),
    "PowerHeaders": ("J_Molex_MicroFit_", ["Series", "Contacts", "Contact current", "Contact plating"],
                     ["Series", "Contacts", "Pitch", "Voltage", "Contact current", "Contact plating", "Operating temperature",
                      "Mating cycles", "Mates with", "Packing"]),
    "BoardConnectors": ("J_Hirose_", ["Series", "Type", "Contacts", "Mated height"],
                        ["Series", "Type", "Contacts", "Pitch", "Mated height", "Contact current", "Voltage",
                         "Mating cycles", "Mates with", "Packing", "Operating temperature"]),
    "Crystals": ("Y_", ["Frequency", "Load capacitance", "ESR max", "Size"],
                 ["Frequency", "Load capacitance", "ESR max", "Tolerance", "Stability", "Operating temperature", "Mode",
                  "Shunt capacitance", "Drive level", "Aging", "Size", "Pinout", "Packing", "Series"]),
    "Oscillators": ("X_", ["Frequency", "Output", "Supply voltage", "Stability", "Size"],
                    ["Frequency", "Supply voltage", "Supply voltage range", "Supply current max", "Stability",
                     "Operating temperature", "Output", "Output load", "Phase jitter", "Duty cycle",
                     "Standby current max", "Enable", "Technology", "Size", "Pinout", "Packing", "Series"]),
    "LEDs": ("D_Wurth_LED", ["Colour", "Case", "Luminous intensity", "Forward voltage"],
             ["Colour", "Dominant wavelength", "Luminous intensity", "Forward voltage", "Forward current max",
              "Reverse voltage max", "Viewing angle", "Case", "Series", "Operating temperature"]),
    "TVS": ("D_TVS_", ["Direction", "Vrwm", "Ppp 10/1000us", "Package"],
            ["Direction", "Vrwm", "Vbr min", "Vbr typ", "Vbr max", "Vclamp max", "Ipp 10/1000us", "Ipp 8/20us",
             "Ppp 10/1000us", "ESD IEC61000-4-2", "Ir max", "Tj max", "Package", "Pinout", "Qualification", "Status"]),
    "ESD": ("D_ESD_", ["Direction", "Vrwm", "Cd typ", "Package"],
            ["Direction", "Vrwm", "Cd typ", "Ipp max", "ESD", "Package", "Pinout", "Qualification", "Status"]),
    "Schottky": ("D_Schottky_", ["Configuration", "Vr max", "If(AV) max", "Package"],
                 ["Configuration", "Vr max", "If(AV) max", "If max", "Vf max", "Ir max", "Ifsm max", "Cd", "Package",
                  "Pinout", "Qualification"]),
    "Zener": ("D_Zener_", ["Vz", "Tolerance", "Ptot max", "Configuration", "Package"],
              ["Configuration", "Vz", "Tolerance", "Vz min", "Vz max", "Iz test", "If max", "Ptot max", "Pzsm max",
               "Package", "Pinout", "Qualification"]),
    "Switching": ("D_Switching_", ["Configuration", "Vr max", "If max", "Package"],
                  ["Configuration", "Vr max", "If max", "Ifsm max", "Ifrm max", "Vf max", "Ir max", "trr max", "Cd max",
                   "Package", "Pinout", "Qualification"]),
    "Rectifiers": ("D_Rectifier_", ["Vr max", "If(AV) max", "trr max", "Package"],
                   ["Vr max", "If(AV) max", "Ifsm max", "Vf max", "Ir max", "trr max", "Package", "Pinout"]),
    "Transformers": ("T_", ["Turns ratio", "Power", "Package", "Manufacturer"],
                     ["Turns ratio", "Feedback ratio", "Power", "Inductance", "Isolation", "Package", "Pinout"]),
    "eFuses": ("U_eFuse_", ["Function", "Vin max", "Iout", "Package"],
               ["Function", "Pinout", "Vin min", "Vin max", "Iout", "Current limit", "Package", "Operating temperature"]),
    "GasDischargeTubes": ("GDT_", ["DC sparkover", "Electrodes", "Nominal surge 8/20us", "Series"],
                          ["DC sparkover", "Tolerance", "Impulse sparkover 100V/us", "Impulse sparkover 1kV/us",
                           "Surge current max", "Nominal surge 8/20us", "Surge 10/350us", "Surge 10/1000us", "AC current",
                           "Capacitance", "Insulation resistance", "DC holdover", "Electrodes", "Packing",
                           "Operating temperature", "Series"]),
}
COMMON = ["MPN", "Symbol", "Footprint", "Value", "Spec", "Description", "Keywords",
          "Datasheet", "Manufacturer"]
NUMERIC = {"Inductance": "L_uH", "Resistance": "R_ohm", "Capacitance": "C_F",
           "Frequency": "F_Hz"}   # sortable copies

SI = {"p": 1e-12, "n": 1e-9, "u": 1e-6, "m": 1e-3, "": 1.0, "k": 1e3, "M": 1e6, "G": 1e9}


def unescape(s: str) -> str:
    return s.replace('\\"', '"').replace("\\\\", "\\")


def si_value(text: str, unit: str) -> float | None:
    m = re.match(r"\s*([0-9.]+)\s*([pnumkMG]?)" + unit, text)
    if not m:
        return None
    return float(m[1]) * SI[m[2]]


def read_symbols(path: Path) -> tuple[dict[str, str], list[dict]]:
    """Base symbol blocks (by name) and the part symbols' properties."""
    text = path.read_text()
    bases, parts = {}, []
    for name, body in SYMBOL_RE.findall(text):
        ext = EXTENDS_RE.search(body)
        if not ext:
            bases[name] = f'\t(symbol "{name}"\n{body}\t)\n'
            continue
        props = {k: unescape(v) for k, v in PROP_RE.findall(body)}
        props["_base"] = ext[1]
        parts.append(props)
    return bases, parts


def table_for(base: str) -> str | None:
    for t, (prefix, *_ ) in TABLES.items():
        if base.startswith(prefix):
            return t
    return None


def main() -> None:
    ap = argparse.ArgumentParser(description="Build the KiCad database library.")
    ap.add_argument("--root", type=Path, default=ROOT, help="repository root")
    ap.add_argument("--out", type=Path, default=ROOT / "database")
    ap.add_argument("--driver", default="SQLite3", help="ODBC driver name on your system")
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    bases: dict[str, str] = {}
    rows: dict[str, list[dict]] = {t: [] for t in TABLES}
    for sym in sorted(args.root.glob("parts/*/*/symbols/*.kicad_sym")):
        b, parts = read_symbols(sym)
        bases.update(b)
        for p in parts:
            t = table_for(p["_base"])
            if t:
                rows[t].append(p)

    # generic symbols the rows point at
    (args.out / f"{DB_LIB}.kicad_sym").write_text(
        '(kicad_symbol_lib\n\t(version "20231120")\n\t(generator "gigalib")\n'
        '\t(generator_version "1.0")\n' + "".join(bases[k] for k in sorted(bases)) + ")\n")

    dbfile = args.out / "gigalib.sqlite"
    dbfile.unlink(missing_ok=True)
    con = sqlite3.connect(dbfile)
    dbl_libs = []
    for table, (_, chooser, extra) in TABLES.items():
        if not rows[table]:
            continue
        cols = COMMON + [c for c in extra if c not in COMMON]
        num = [NUMERIC[c] for c in extra if c in NUMERIC]
        coldefs = ", ".join(f'"{c}" TEXT' for c in cols) + "".join(f', "{n}" REAL' for n in num)
        con.execute(f'CREATE TABLE "{table}" ({coldefs}, "Key" TEXT, PRIMARY KEY ("Key"))')
        keys_used = set()
        for p in rows[table]:
            rec = {c: p.get(c, "") for c in cols}
            rec["Symbol"] = f"{DB_LIB}:{p['_base']}"
            rec["Keywords"] = p.get("ki_keywords", "")
            for c, n in NUMERIC.items():
                if n in num:
                    rec[n] = si_value(p.get(c, ""), {"Inductance": "H", "Resistance": "Ohm", "Capacitance": "F",
                                                          "Frequency": "Hz"}[c])
                    if n == "R_ohm" and rec[n] is None and "jumper" in p.get(c, ""):
                        rec[n] = 0.0
            # two makers can sell the same part number (2N7002): the later one gets the maker in its key
            rec["Key"] = rec["MPN"] if rec["MPN"] not in keys_used else f'{rec["MPN"]} ({p.get("Manufacturer", "")})'
            keys_used.add(rec["Key"])
            keys = list(rec)
            con.execute(f'INSERT INTO "{table}" ({", ".join(chr(34) + k + chr(34) for k in keys)}) '
                        f'VALUES ({", ".join("?" * len(keys))})', [rec[k] for k in keys])
        order = {"Inductors": "L_uH", "Resistors": "R_ohm", "Regulators": "MPN", "ADCs": "MPN", "Spacers": "MPN",
                 "SfpCages": "MPN", "Rectifiers": "MPN", "GasDischargeTubes": "MPN", "Transformers": "MPN", "eFuses": "MPN", "Shields": "MPN", "SfpConnectors": "MPN", "Encoders": "MPN", "BoardConnectors": "MPN", "PowerHeaders": "MPN", "MemoryConnectors": "MPN",
                 "LEDs": "MPN", "OpAmps": "MPN", "References": "MPN", "FerriteBeads": "MPN", "Crystals": "F_Hz", "Oscillators": "F_Hz"}.get(table, "C_F")
        con.execute(f'CREATE INDEX "{table}_order" ON "{table}" ("{order}")')

        def field(col, visible=False, chooser_col=False, name=None):
            return {"column": col, "name": name or col, "visible_on_add": visible,
                    "visible_in_chooser": chooser_col, "show_name": False,
                    "inherit_properties": True}
        fields = [field("Value", visible=True), field("Spec", visible=True, chooser_col=True),
                  field("MPN"), field("Manufacturer", chooser_col="Manufacturer" in chooser),
                  field("Datasheet", name="Datasheet")]
        fields += [field(c, chooser_col=c in chooser) for c in extra]
        dbl_libs.append({
            "name": table,
            "table": table,
            "key": "Key",
            "symbols": "Symbol",
            "footprints": "Footprint",
            "fields": fields,
            "properties": {"description": "Description", "keywords": "Keywords"},
        })
        print(f"{table}: {len(rows[table])} rows")
    con.commit()
    con.close()

    dbl = {
        "meta": {"version": 0},
        "name": "gigalib (database)",
        "description": "All gigalib parts",
        "source": {
            "type": "odbc",
            "dsn": "",
            "username": "",
            "password": "",
            "timeout_seconds": 2,
            "connection_string": f"Driver={{{args.driver}}};Database=${{CWD}}/gigalib.sqlite",
        },
        "libraries": dbl_libs,
    }
    (args.out / "gigalib.kicad_dbl").write_text(json.dumps(dbl, indent=2) + "\n")


if __name__ == "__main__":
    main()
