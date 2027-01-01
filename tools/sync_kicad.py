#!/usr/bin/env python3
"""Bring a local KiCad up to date with this checkout: rebuild the database library, then register any new libraries.

    python tools/sync_kicad.py                  # what the post-pull hook runs
    python tools/sync_kicad.py --dry-run        # show the libraries it would add, change nothing

1. Runs tools/make_db.py, so database/ (not in git) matches the parts. On Windows the ODBC driver is called
   "SQLite3 ODBC Driver", elsewhere "SQLite3"; --driver overrides it.
   Under WSL, KiCad is the Windows one: the script uses Windows' driver name and Windows' tables.
2. Adds what KiCad 10's global library tables lack:
   - fp-lib-table: every parts/*/*/footprints/*.pretty,
   - sym-lib-table: every parts/*/*/symbols/*.kicad_sym, plus database/Gigalib_DB.kicad_sym (nickname Gigalib_DB,
     which the database rows point at) and database/gigalib.kicad_dbl (nickname Gigalib).
   Nicknames are the file or folder names (what the symbols, footprints and database refer to), paths go through
   ${GIGALIB_DIR}. Existing entries are never changed or removed; each table is first copied to <table>.bak.

KiCad reads all of it at start-up: close KiCad before running, start it afterwards. Set GIGALIB_DIR in
Preferences > Configure Paths once.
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
NAME = re.compile(r'\(name\s+"?([^")\s]+)"?\s*\)')       # quoted or not


def in_wsl() -> bool:
    """Running under WSL, where the KiCad to update is the Windows one."""
    version = Path("/proc/version")
    return sys.platform == "linux" and version.exists() and "microsoft" in version.read_text().lower()


def windows_appdata() -> Path:
    """Windows' %APPDATA%, seen from WSL."""
    win = subprocess.run(["cmd.exe", "/c", "echo %APPDATA%"], capture_output=True, text=True, cwd="/mnt/c").stdout.strip()
    return Path(subprocess.run(["wslpath", "-u", win], capture_output=True, text=True, check=True).stdout.strip())


def config_dir() -> Path:
    """KiCad 10's settings folder for this user (the Windows one under WSL)."""
    if in_wsl():
        return windows_appdata() / "kicad" / "10.0"
    if sys.platform == "win32":
        return Path(os.environ["APPDATA"]) / "kicad" / "10.0"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Preferences" / "kicad" / "10.0"
    return Path.home() / ".config" / "kicad" / "10.0"


def build_db(driver: str) -> None:
    """Run make_db.py with this interpreter."""
    subprocess.run([sys.executable, str(ROOT / "tools" / "make_db.py"), "--driver", driver], check=True)


def wanted_footprints() -> list[tuple[str, str, str]]:
    """(nickname, type, path under GIGALIB_DIR) of every footprint library."""
    return [(p.stem, "KiCad", p.relative_to(ROOT).as_posix()) for p in sorted(ROOT.glob("parts/*/*/footprints/*.pretty"))]


def wanted_symbols() -> list[tuple[str, str, str]]:
    """(nickname, type, path under GIGALIB_DIR) of every symbol library, the database ones included."""
    libs = [(p.stem, "KiCad", p.relative_to(ROOT).as_posix()) for p in sorted(ROOT.glob("parts/*/*/symbols/*.kicad_sym"))]
    if (ROOT / "database" / "Gigalib_DB.kicad_sym").exists():
        libs.append(("Gigalib_DB", "KiCad", "database/Gigalib_DB.kicad_sym"))
    if (ROOT / "database" / "gigalib.kicad_dbl").exists():
        libs.append(("Gigalib", "Database", "database/gigalib.kicad_dbl"))
    return libs


def sync_table(table: Path, head: str, wanted: list[tuple[str, str, str]], dry_run: bool) -> None:
    """Add the wanted libraries whose nickname the table lacks; create the table if KiCad hasn't yet."""
    text = table.read_text(encoding="utf-8") if table.exists() else f"({head}\n  (version 7)\n)\n"
    have = set(NAME.findall(text))
    new = [w for w in wanted if w[0] not in have]
    for name, _, _ in new:
        print(f"{table.name}: add {name}")
    print(f"{table.name}: {len(new)} of {len(wanted)} gigalib libraries missing")
    if dry_run or not new:
        return
    lines = "".join(f'  (lib (name "{name}")(type "{kind}")(uri "${{GIGALIB_DIR}}/{path}")(options "")(descr "gigalib"))\n'
                    for name, kind, path in new)
    end = text.rstrip().rindex(")")                        # the table's closing paren
    if table.exists():
        shutil.copy2(table, table.with_name(table.name + ".bak"))
    table.parent.mkdir(parents=True, exist_ok=True)
    table.write_text(text[:end].rstrip("\n") + "\n" + lines + text[end:], encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--driver", default="SQLite3 ODBC Driver" if sys.platform == "win32" or in_wsl() else "SQLite3",
                    help="ODBC driver name for the database library")
    ap.add_argument("--config", type=Path, default=None, help="KiCad settings folder holding the two tables")
    ap.add_argument("--dry-run", action="store_true", help="only list the libraries that would be added")
    a = ap.parse_args()
    config = a.config or config_dir()
    if not a.dry_run:
        build_db(a.driver)
    sync_table(config / "fp-lib-table", "fp_lib_table", wanted_footprints(), a.dry_run)
    sync_table(config / "sym-lib-table", "sym_lib_table", wanted_symbols(), a.dry_run)
    print("start KiCad to pick up the changes")


if __name__ == "__main__":
    main()
