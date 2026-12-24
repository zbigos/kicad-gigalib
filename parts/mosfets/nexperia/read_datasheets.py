#!/usr/bin/env python3
"""Pinout, gate voltages and package out of Nexperia MOSFET datasheets. No network, no AI.

    python parts/mosfets/nexperia/read_datasheets.py *.pdf      (needs poppler's pdftotext)
"""
from __future__ import annotations

import csv
import re
import subprocess
import sys
from pathlib import Path

DASH = re.compile("[\u00ad\u2010-\u2015\u2212]")
NUM = r"-?\d+(?:\.\d+)?"


def text(pdf: str) -> str:
    out = subprocess.run(["pdftotext", "-layout", pdf, "-"], capture_output=True, check=True).stdout.decode()
    return DASH.sub("-", out)


def section(t: str, start: str, stop: str) -> str:
    """From a numbered heading to the next one named; the longest, as the contents page has the titles too."""
    found = re.findall(r"^\s*\d+\.\s+" + start + r"\b.*?^\s*\d+\.\s+" + stop, t, re.M | re.S | re.I)
    return max(found, key=len, default="")


PINNING = ("Pinning information", "(?:Ordering information|Marking|Limiting values)")


def pinout(t: str) -> str:
    """'1:S 2:S 3:S 4:G tab:D' from the pinning table."""
    out = {}
    for line in section(t, *PINNING).splitlines():
        m = re.match(r"\s{0,12}(mb|\d{1,2})\s+(G|S|D)([12])?(?=\s|$)", line)
        if m:
            out["tab" if m[1] == "mb" else m[1]] = m[2] + (m[3] or "")
    return " ".join(f"{k}:{out[k]}" for k in sorted(out, key=lambda k: (k == "tab", k.zfill(2))))


def numbers(s: str) -> list[float]:
    s = re.sub(r"(?:=|≤|≥|<|>)\s*" + NUM + r"\s*(?:°C|[numkµ]?[AVΩs]\b)?", " ", s)
    return [float(x) for x in re.findall(r"(?<![\w.\[(/])" + NUM + r"(?![\w.\])/])", s)]


def vgs(t: str) -> tuple | None:
    """(min, max) of the gate voltage in the limiting values. None when it isn't read."""
    lines = section(t, "Limiting values", "Thermal characteristics").splitlines()
    found = []
    for i, line in enumerate(lines):
        if not re.match(r"\s*VGS\b", line):
            continue
        for row in (line, *lines[i + 1:i + 3]):
            n = numbers(re.sub(r"^\s*VGS\s*(gate-source voltage)?", "", row))
            if len(n) >= 2 and n[-2] < 0 < n[-1]:
                found.append((n[-2], n[-1]))
                break
    return min(found, key=lambda v: v[1] - v[0]) if found else None


def vgsth(t: str) -> tuple | None:
    """(min, typ, max) of the threshold at 25 °C, an empty string where the sheet has a dash."""
    lines = section(t, "Characteristics", "(?:Package outline|Test information)").splitlines()
    for i, line in enumerate(lines):
        if not re.match(r"\s*VGS\(?th\)?(?!\s*/)", line):
            continue
        for row in lines[i:i + 9] + lines[max(i - 2, 0):i]:
            if re.match(r"\s*IDSS", row):
                break
            if re.search(r"Tj\s*=\s*(?!25\b)-?\d+", row):
                continue
            m = re.search(r"(?:\s|^)(-|" + NUM + r")\s+(-|" + NUM + r")\s+(-|" + NUM + r")\s+V\s*$", row)
            # a breakdown voltage row nearby has the same shape: thresholds are small
            if m and all(abs(float(x)) <= 6 for x in m.groups() if x != "-") and not re.search("BR|breakdown", row):
                return tuple("" if x == "-" else x for x in m.groups())
    return None


def package(t: str) -> str:
    body = section(t, *PINNING) + section(t, "Ordering information", "(?:Marking|Limiting values)")
    return " ".join(sorted(set(re.findall(r"SOT\d+[A-Z]?(?:-\d)?", body))))


def read(pdf: str) -> dict:
    t = text(pdf)
    v, th = vgs(t), vgsth(t)
    return {"mpn": Path(pdf).stem, "package": package(t), "pinout": pinout(t),
            "vgs_min_V": f"{v[0]:g}" if v else "", "vgs_max_V": f"{v[1]:g}" if v else "",
            "vgsth_min_V": th[0] if th else "", "vgsth_typ_V": th[1] if th else "", "vgsth_max_V": th[2] if th else "",
            "aec": "Y" if re.search(r"AEC-Q101", t) else ""}


def main() -> None:
    rows = [read(p) for p in sys.argv[1:]]
    w = csv.DictWriter(sys.stdout, fieldnames=list(rows[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(rows)


if __name__ == "__main__":
    main()
