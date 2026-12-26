"""Build the orderable part numbers of the Vishay high voltage resistors from their series rules."""
from __future__ import annotations

E24 = [100, 110, 120, 130, 150, 160, 180, 200, 220, 240, 270, 300,
       330, 360, 390, 430, 470, 510, 560, 620, 680, 750, 820, 910]
E96 = [round(10 ** (i / 96) * 100) for i in range(96)]
SERIES = {"E24": E24, "E96": E96}


def values(names: list[str], lo: float, hi: float) -> list[tuple[int, int]]:
    """(three digits, power of ten) of every E-series value from lo to hi ohms."""
    digits = sorted({v for n in names for v in SERIES[n]})
    return [(d, e) for e in range(2, 10) for d in digits if lo <= d * 10 ** e <= hi]


def text(digits: int, exp: int) -> str:
    """Resistance as written in a schematic: 330k, 4.64M, 1G."""
    ohms = digits * 10 ** exp
    for scale, unit in ((10 ** 9, "G"), (10 ** 6, "M"), (10 ** 3, "k")):
        if ohms >= scale:
            return f"{ohms / scale:.3g}{unit}"
    return str(ohms)


def chip_code(digits: int, exp: int) -> str:
    """CRHV's four character value: 2M00, 10M0, 100M, 1G00 (p. 2)."""
    ohms = digits * 10 ** exp
    unit, scale = ("G", 10 ** 9) if ohms >= 10 ** 9 else ("M", 10 ** 6)
    whole = str(ohms // scale)
    return f"{whole}{unit}{str(digits)[len(whole):]}"


def _part(series: str, s: dict, mpn: str, value: str, tol: str, power: str, volts: str, tcr: str,
          case: str, what: str) -> dict:
    """The symbol fields of one part."""
    kv = f"{int(volts.split()[0]) / 1000:g}kV"
    fields = {"Manufacturer": "Vishay", "MPN": mpn, "Resistance": value, "Tolerance": tol, "Power": power,
              "Voltage": volts, "TCR": tcr, "Case": case, "Operating temperature": "-55 to 155 C",
              "Series": series}
    return {"mpn": mpn, "datasheet_url": s["datasheet_url"], "description": what, "spec": f"{value} {tol} {kv}",
            "keywords": f"resistor high voltage Vishay {series}", "fields": fields}


def parts(d: dict) -> list[tuple[str, str, dict]]:
    """(series, package key, part) for every part of the three series."""
    out = []
    for series, case in (("VR37", "0309 axial"), ("HVR37", "0411 axial")):
        s = d["series"][series]
        for r in s["ranges"]:
            for digits, exp in values(r["e"], r["min"], r["max"]):
                value = text(digits, exp)
                zeros = "00000" if series == "VR37" else "0000"  # HVR37 numbers are one digit longer in the name
                mpn = f"{series}{zeros}{digits}{exp}{r['code']}{s['packaging']}00"
                volts = s["volts"] + (" DC" if series == "HVR37" else "")
                what = f"{s['kind']}, {value} {r['tol']}, 0.5 W, {volts}, axial"
                p = _part(series, s, mpn, value, r["tol"], "0.5 W", s["volts"], "200 ppm/K", case, what)
                p["keywords"] = f"resistor high voltage axial THT Vishay {series}"
                out.append((series, "axial", p))
    s = d["series"]["CRHV"]
    for size, c in d["chips"].items():
        for tol, code, top in (("1%", "F", min(c["max"], 10 ** 9)), ("5%", "J", c["max"])):
            for digits, exp in values(["E24"], c["min"], top):
                value = text(digits, exp)
                mpn = f"CRHV{size}AF{chip_code(digits, exp)}{code}KE5"
                what = (f"High voltage thick film chip resistor, {value} {tol}, {c['power']:g} W, "
                        f"{c['volts']} V, {size}")
                p = _part("CRHV", s, mpn, value, tol, f"{c['power']:g} W", f"{c['volts']} V", "100 ppm/K",
                          size, what)
                p["fields"]["Packing"] = "T/R 500"
                p["keywords"] = f"resistor high voltage chip SMD Vishay CRHV {size}"
                out.append(("CRHV", size, p))
    return out
