#!/usr/bin/env python3
"""Refresh data/parts/<SERIES>.csv from Murata's product search.

Sends the request behind the "Get CSV" button of Murata's chip ferrite bead
list, one series at a time. Only parts "In Production" and the columns
generate.py uses are kept; anything left out is printed with its status.

    python parts/ferrites/murata/fetch_parts.py                  # all series
    python parts/ferrites/murata/fetch_parts.py BLM21SP BLE32SN  # some

Standard library only. If Murata ever puts this behind a login or a bot
check, download the CSVs by hand from the product search instead.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import tomllib
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
URL = "https://pimapi.murata.com/public/api/pim/v1/products/search/part-numbers"
COLUMNS = ["Part Number", "Product Status", "Specific Applications", "Length", "Width", "Thickness(max.)",
           "Impedance (at 100MHz)", "Rated Current", "Rated Current (at 125℃)", "Rated Current (at 150℃)",
           "DC Resistance(max.)", "Operating Temperature", "AEC-Q200 Support"]


def get(prefix: str) -> list[dict]:
    body = json.dumps({"productCategoryId": "ferriteBeadInductortypefilter", "partNum": prefix,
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
    known = tomllib.loads((HERE / "data" / "series.toml").read_text(encoding="utf-8"))["series"]
    ap = argparse.ArgumentParser(description="Refresh the Murata ferrite bead part lists.")
    ap.add_argument("series", nargs="*", default=list(known))
    ap.add_argument("--out", type=Path, default=HERE / "data" / "parts")
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    for s in args.series:
        rows = {}
        for r in get(s):
            if r["Product Status"] != "In Production":
                print(f"{s}: left out {r['Part Number']} ({r['Product Status']})")
            elif r["Part Number"].startswith(s):
                rows[r["Part Number"]] = {c: r[c] for c in COLUMNS}
        if not rows:
            raise SystemExit(f"{s}: nothing in production, {s}.csv left as it is")
        with (args.out / f"{s}.csv").open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, COLUMNS, lineterminator="\n")
            w.writeheader()
            w.writerows(rows[k] for k in sorted(rows))
        print(f"{s}: {len(rows)} parts in production")


if __name__ == "__main__":
    main()
