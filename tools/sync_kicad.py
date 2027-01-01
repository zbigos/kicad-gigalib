#!/usr/bin/env python3
"""Bring a local KiCad up to date with this checkout: rebuild the database library, then register any new footprints.

    python tools/sync_kicad.py                  # what the post-pull hook runs
    python tools/sync_kicad.py --dry-run        # show the footprint libraries it would add, change nothing

1. Runs tools/make_db.py, so database/ (not in git) matches the parts. On Windows the ODBC driver is called
   "SQLite3 ODBC Driver", elsewhere "SQLite3"; --driver overrides it.
   Under WSL, KiCad is the Windows one: the script uses Windows' driver name and Windows' table.
2. Adds every parts/*/*/footprints/*.pretty missing from KiCad 10's global footprint library table, with the folder
   name as nickname (what the symbols and the database refer to) and a ${GIGALIB_DIR} path. Existing entries are never
   changed, and the old table is kept as fp-lib-table.bak.

KiCad reads both at start-up: restart it afterwards. Set GIGALIB_DIR in Preferences > Configure Paths once.
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def in_wsl() -> bool:
    """Running under WSL, where the KiCad to update is the Windows one."""
    version = Path("/proc/version")
    return sys.platform == "linux" and version.exists() and "microsoft" in version.read_text().lower()


def windows_appdata() -> Path:
    """Windows' %APPDATA%, seen from WSL."""
    win = subprocess.run(["cmd.exe", "/c", "echo %APPDATA%"], capture_output=True, text=True, cwd="/mnt/c").stdout.strip()
    return Path(subprocess.run(["wslpath", "-u", win], capture_output=True, text=True, check=True).stdout.strip())


def default_table() -> Path:
    """KiCad 10's global fp-lib-table for this user (the Windows one under WSL)."""
    if in_wsl():
        return windows_appdata() / "kicad" / "10.0" / "fp-lib-table"
    if sys.platform == "win32":
        return Path(os.environ["APPDATA"]) / "kicad" / "10.0" / "fp-lib-table"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Preferences" / "kicad" / "10.0" / "fp-lib-table"
    return Path.home() / ".config" / "kicad" / "10.0" / "fp-lib-table"


def build_db(driver: str) -> None:
    """Run make_db.py with this interpreter."""
    subprocess.run([sys.executable, str(ROOT / "tools" / "make_db.py"), "--driver", driver], check=True)


def sync_footprints(table: Path, dry_run: bool) -> None:
    """Add the gigalib footprint libraries the table lacks."""
    if not table.exists():
        sys.exit(f"{table} not found: start KiCad once so it creates its tables, or pass --table")
    text = table.read_text(encoding="utf-8")
    have = set(re.findall(r'\(name "([^"]+)"\)', text))
    folders = sorted(ROOT.glob("parts/*/*/footprints/*.pretty"))
    new = [p for p in folders if p.stem not in have]
    for p in new:
        print("add", p.stem)
    print(f"{len(new)} of {len(folders)} gigalib footprint libraries missing from {table}")
    if dry_run or not new:
        return
    lines = "".join(f'  (lib (name "{p.stem}")(type "KiCad")(uri "${{GIGALIB_DIR}}/{p.relative_to(ROOT).as_posix()}")'
                    f'(options "")(descr "gigalib"))\n' for p in new)
    end = text.rstrip().rindex(")")                        # the table's closing paren
    shutil.copy2(table, table.with_name(table.name + ".bak"))
    table.write_text(text[:end].rstrip("\n") + "\n" + lines + text[end:], encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    windows = sys.platform == "win32" or in_wsl()
    ap.add_argument("--driver", default="SQLite3 ODBC Driver" if windows else "SQLite3",
                    help="ODBC driver name for the database library")
    ap.add_argument("--table", type=Path, default=default_table(), help="fp-lib-table to update")
    ap.add_argument("--dry-run", action="store_true", help="only list the footprint libraries that would be added")
    a = ap.parse_args()
    if not a.dry_run:
        build_db(a.driver)
    sync_footprints(a.table, a.dry_run)
    print("restart KiCad to pick up the changes")


if __name__ == "__main__":
    main()
