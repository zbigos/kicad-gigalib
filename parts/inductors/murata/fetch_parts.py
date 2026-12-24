#!/usr/bin/env python3
"""Refresh data/parts/LQH.csv from Murata's product search.

Sends the request behind the "Get CSV" button of Murata's inductor list.
Only parts "In Production" and the columns generate.py uses are kept.

    python parts/inductors/murata/fetch_parts.py

Standard library only. If Murata ever puts this behind a login or a bot
check, download the CSV by hand from the product search instead.
"""
from __future__ import annotations

import collections
import csv
import io
import json
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
URL = "https://pimapi.murata.com/public/api/pim/v1/products/search/part-numbers"
FAMILY = "LQH"
COLUMNS = ["Part Number", "Product Status", "Series", "Specific Applications", "Characteristic",
           "Size code in mm(inch)", "Length", "Width", "Thickness", "Inductance",
           "Rated Current (Temperature Rise) / Max.", "Rated Current (Temperature Rise) / Max.(at 105℃)",
           "Rated Current (Temperature Rise)  / Max.(at 125℃)", "Rated Current (L Change) / Max.",
           "DC Resistance(max.)", "DC Resistance", "Self-resonant frequency(min.)", "Q(min.)", "Q test frequency",
           "Operating Temperature", "Type of magnetic shield"]


def get(prefix: str) -> list[dict]:
    body = json.dumps({"productCategoryId": "inductor", "partNum": prefix,
                       "languageRegion": "en-us", "searchCondClass": 1, "series": "", "sortKey": "",
                       "valSearchCondList": [], "rangeValSearchCondList": [], "dateRangeSearchCondList": [],
                       "formFormat": "csv", "formOutputItemsList": []}).encode()
    req = urllib.request.Request(URL, data=body, headers={"content-type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as r:
        text = r.read().decode("utf-8-sig")
    rows = list(csv.DictReader(io.StringIO(text)))
    if not rows or not text.endswith("\n") or any(None in r.values() for r in rows):
        raise SystemExit(f"{prefix}: empty or truncated answer")
    return rows


def main() -> None:
    rows = [r for r in get(FAMILY) if r["Part Number"].startswith(FAMILY)]
    print(dict(collections.Counter(r["Product Status"] for r in rows)))
    keep = {r["Part Number"]: {c: r[c] for c in COLUMNS} for r in rows if r["Product Status"] == "In Production"}
    if not keep:
        raise SystemExit("nothing in production, CSV left as it is")
    with (HERE / "data" / "parts" / f"{FAMILY}.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(keep[k] for k in sorted(keep))
    print(f"{len(keep)} parts in production")


if __name__ == "__main__":
    main()
