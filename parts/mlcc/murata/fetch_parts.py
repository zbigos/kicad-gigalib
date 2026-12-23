#!/usr/bin/env python3
"""Refresh data/parts/<SERIES>.csv from Murata's product search.

Sends the request behind the "Get CSV" button of Murata's MLCC lineup page,
one series at a time. The server truncates long answers, so a truncated
prefix is split into longer part-number prefixes until each answer is whole.
Only parts "In Production" and the columns generate.py uses are kept.

    python parts/mlcc/murata/fetch_parts.py             # all series
    python parts/mlcc/murata/fetch_parts.py GRJ GCJ     # some
    python parts/mlcc/murata/fetch_parts.py --raw DIR   # keep the raw answers (resumes from them)

Standard library only. If Murata ever puts this behind a login or a bot
check, download the CSVs by hand from the product search instead.
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import csv
import io
import json
import tempfile
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
URL = "https://pimapi.murata.com/public/api/pim/v1/products/search/part-numbers"
ALPHA = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
SERIES = ["GRM", "GRT", "GCM", "GJM", "GQM", "GCJ", "GRJ"]
COLUMNS = ["Part Number", "Product Status", "Specific Applications", "Length", "Width", "Thickness",
           "Thickness(max.)", "Temperature characteristics", "Operating Temperature", "Capacitance",
           "Tolerance of capacitance", "Rated Voltage DC", "Characteristic"]


def get(prefix):
    body = json.dumps({"productCategoryId": "ceramicCapacitorSMD", "partNum": prefix, "languageRegion": "en-us",
                       "searchCondClass": 1, "series": "", "sortKey": "", "valSearchCondList": [],
                       "rangeValSearchCondList": [], "dateRangeSearchCondList": [], "formFormat": "csv",
                       "formOutputItemsList": []}).encode()
    req = urllib.request.Request(URL, data=body, headers={"content-type": "application/json"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=900) as r:
                return r.read()
        except Exception as e:
            err = e
    raise err


def complete(raw):
    """(rows, ok): ok when the text ends on a whole record."""
    t = raw.decode("utf-8-sig", errors="replace")
    if not t.strip():
        return [], True
    rows = list(csv.reader(io.StringIO(t)))
    if len(rows) < 1:
        return [], True
    n = len(rows[0])
    ok = t.endswith("\n") and all(len(r) == n for r in rows[1:] if r) and "\ufffd" not in t[-200:]
    return rows, ok


def leaf(prefix, raw_dir):
    f = raw_dir / f"{prefix}.csv"
    if f.exists():
        return [prefix]
    raw = get(prefix)
    rows, ok = complete(raw)
    if ok:
        f.write_bytes(raw)
        print(f"{prefix}: {max(len(rows) - 1, 0)}", flush=True)
        return [prefix]
    print(f"{prefix}: truncated at {len(rows)} rows, splitting", flush=True)
    out = []
    with cf.ThreadPoolExecutor(4) as ex:
        for r in ex.map(lambda c: leaf(prefix + c, raw_dir), ALPHA):
            out += r
    return out


def merge(series: str, leaves: list[str], raw_dir: Path, out: Path) -> None:
    rows = {}
    for p in leaves:
        text = (raw_dir / f"{p}.csv").read_bytes().decode("utf-8-sig", errors="replace")
        for r in csv.DictReader(io.StringIO(text)):
            if r["Part Number"].startswith(series) and r["Product Status"] == "In Production":
                rows.setdefault(r["Part Number"], {c: r[c] for c in COLUMNS})
    if not rows:
        raise SystemExit(f"{series}: no parts in the answer, {series}.csv left as it is")
    with (out / f"{series}.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows[k] for k in sorted(rows))
    print(f"{series}: {len(rows)} parts in production", flush=True)


def main() -> None:
    ap = argparse.ArgumentParser(description="Refresh the Murata part lists.")
    ap.add_argument("series", nargs="*", default=SERIES)
    ap.add_argument("--raw", type=Path, help="folder for the raw answers (default: temporary)")
    ap.add_argument("--out", type=Path, default=HERE / "data" / "parts")
    args = ap.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        raw_dir = args.raw or Path(tmp)
        raw_dir.mkdir(parents=True, exist_ok=True)
        args.out.mkdir(parents=True, exist_ok=True)
        for s in args.series:
            merge(s, leaf(s, raw_dir), raw_dir, args.out)


if __name__ == "__main__":
    main()
