#!/usr/bin/env python3
"""Packs the 3D models and datasheets into one zip per category, and unpacks them.

    python tools/archive.py unpack                  all 3D models, needed before using the library
    python tools/archive.py unpack mlcc ldo         only these categories
    python tools/archive.py unpack --datasheets     the datasheets as well
    python tools/archive.py pack                    after adding, changing or deleting files
    python tools/archive.py merge                   settles zips that a git merge left in conflict

archives/models/<category>.zip holds every STEP file below parts/<category>/ (ours and the vendors'),
archives/datasheets/<category>.zip everything in its datasheets/ folders. The zips are in Git LFS; the
files themselves are ignored by git. What a vendor folder's own .gitignore names is never packed.

archives/.unpacked.json (not in git) remembers what was unpacked. With it, unpack keeps files you
changed, and pack refuses to overwrite a zip that is newer than your files. Standard library only.
"""

import argparse
import hashlib
import io
import json
import subprocess
import sys
import zipfile
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ARCHIVES = ROOT / "archives"
STATE = ARCHIVES / ".unpacked.json"
KINDS = ("models", "datasheets")
Files = dict[str, bytes]
State = dict[str, dict]


def git(*args: str, data: bytes | None = None) -> bytes:
    """Output of a git command run in the repository."""
    return subprocess.run(["git", *args], cwd=ROOT, input=data, stdout=subprocess.PIPE, check=True).stdout


def kind_of(path: Path) -> str | None:
    """Which archive a file belongs in, None for files that stay in git."""
    if path.suffix.lower() in (".step", ".stp"):
        return "models"
    return "datasheets" if "datasheets" in path.parts else None


def private_folders(category: str) -> list[Path]:
    """Folders that a vendor's .gitignore names: files we may not pass on, such as Wuerth's originals."""
    found = [ROOT / "parts" / category / "marked"]
    for ignore in (ROOT / "parts" / category).glob("*/.gitignore"):
        found += [ignore.parent / line.strip("/ ") for line in ignore.read_text().splitlines()
                  if line.strip() and not line.startswith("#")]
    return found


def local_files(kind: str, category: str) -> dict[str, Path]:
    """The loose files of one archive, by their path from the repository root."""
    private = private_folders(category)
    return {p.relative_to(ROOT).as_posix(): p for p in sorted((ROOT / "parts" / category).rglob("*"))
            if p.is_file() and kind_of(p.relative_to(ROOT)) == kind and "marked" not in p.parts
            and not any(p.is_relative_to(d) for d in private)}


def digest(data: bytes) -> str:
    """Fingerprint of an archive."""
    return hashlib.sha256(data).hexdigest()


def is_pointer(data: bytes) -> bool:
    """Whether git-lfs has yet to replace this file by its real contents."""
    return data.startswith(b"version https://git-lfs")


def read_zip(data: bytes, category: str) -> Files:
    """Contents of an archive. Refuses paths outside its category."""
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for name in z.namelist():
            if not (ROOT / name).resolve().is_relative_to(ROOT / "parts" / category):
                raise SystemExit(f"{category}.zip: {name} is outside parts/{category}/")
        return {name: z.read(name) for name in z.namelist()}


def make_zip(files: Files) -> bytes:
    """An archive with fixed order and dates, so that it depends on the contents alone."""
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name in sorted(files):
            info = zipfile.ZipInfo(name)
            info.compress_type, info.external_attr = zipfile.ZIP_DEFLATED, 0o644 << 16
            z.writestr(info, files[name], compresslevel=9)
    return out.getvalue()


def sums(files: Files) -> dict[str, int]:
    """Checksum of each file."""
    return {name: zlib.crc32(data) for name, data in files.items()}


def save(state: State, key: str, data: bytes, files: Files) -> None:
    """Notes that the loose files now belong to this version of the archive."""
    state[key] = {"zip": digest(data), "files": sums(files)}
    ARCHIVES.mkdir(exist_ok=True)
    STATE.write_text(json.dumps(state))


def unpack(kind: str, category: str, state: State, force: bool) -> bool:
    """Brings the loose files up to date with the archive. False if it is not there yet."""
    key, archive = f"{kind}/{category}", ARCHIVES / kind / f"{category}.zip"
    if not archive.exists():
        return True
    data = archive.read_bytes()
    if is_pointer(data):
        print(f"{key}: not downloaded")
        return False
    before = state.get(key, {"zip": "", "files": {}})["files"]
    files, written, kept = read_zip(data, category), 0, []
    local = {name: zlib.crc32(p.read_bytes()) for name, p in local_files(kind, category).items()}
    for name, content in files.items():
        crc = zlib.crc32(content)
        if local.get(name) == crc:
            continue
        if name in local and local[name] != before.get(name) and not force:
            kept.append(name)
            continue
        (ROOT / name).parent.mkdir(parents=True, exist_ok=True)
        (ROOT / name).write_bytes(content)
        written += 1
    gone = [n for n in before if n not in files and n in local and local[n] == before[n]]
    for name in gone:
        (ROOT / name).unlink()
    save(state, key, data, files)
    print(f"{key}: {len(files)} files, {written} written, {len(gone)} removed")
    for name in kept:
        print(f"  kept your changed {name} (--force takes the archive's)")
    return True


def pack(kind: str, category: str, state: State) -> bool:
    """Writes the archive if the loose files differ from it. False if that would lose something."""
    key, archive = f"{kind}/{category}", ARCHIVES / kind / f"{category}.zip"
    files = {name: p.read_bytes() for name, p in local_files(kind, category).items()}
    if not files:
        return True
    old: Files = {}
    if archive.exists():
        data = archive.read_bytes()
        if is_pointer(data) or state.get(key, {}).get("zip") != digest(data):
            option = " --datasheets" if kind == "datasheets" else ""
            print(f"{key}: the archive is newer than your files, first run: archive.py unpack {category}{option}")
            return False
        old = read_zip(data, category)
    tracked = set(git("ls-files", "-z", f"parts/{category}").decode().split("\0"))
    if loose := sorted(tracked & set(files)):
        git("rm", "-q", "--cached", "--pathspec-from-file=-", "--pathspec-file-nul", data="\0".join(loose).encode())
        print(f"{key}: {len(loose)} loose files taken out of git")
    if files == old:
        return True
    new = make_zip(files)
    archive.parent.mkdir(parents=True, exist_ok=True)
    archive.write_bytes(new)
    save(state, key, new, files)
    changed = sum(files[n] != old[n] for n in files.keys() & old.keys())
    print(f"{key}: {len(files)} files, {len(new) / 1e6:.1f} MB: {len(files.keys() - old.keys())} added, "
          f"{changed} changed, {len(old.keys() - files.keys())} removed")
    return True


def merge(state: State) -> bool:
    """Merges archives in conflict file by file. Where both sides changed a file, ours stays."""
    paths = git("diff", "--name-only", "--diff-filter=U", "-z", "--", "archives").decode().split("\0")
    for path in filter(None, paths):
        kind, category = Path(path).parts[1], Path(path).stem
        stages = {line.split()[2] for line in git("ls-files", "-u", "--", path).decode().splitlines()}
        sides: list[Files] = []
        for stage in "123":
            blob = git("show", f":{stage}:{path}") if stage in stages else b""
            blob = git("lfs", "smudge", data=blob) if is_pointer(blob) else blob
            sides.append(read_zip(blob, category) if blob else {})
        base, ours, theirs = sides
        result: Files = {}
        for name in sorted(base.keys() | ours.keys() | theirs.keys()):
            b, o, t = (side.get(name) for side in sides)
            pick = t if o == b else o
            if o != t and b not in (o, t):
                print(f"  both sides changed {name}, kept ours")
            if pick is not None:
                result[name] = pick
        (ROOT / path).parent.mkdir(parents=True, exist_ok=True)
        (ROOT / path).write_bytes(make_zip(result))
        git("add", "--", path)
        print(f"{path}: merged, {len(result)} files")
        unpack(kind, category, state, force=False)
    return True


def main() -> int:
    """Command line."""
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("pack", "unpack", "merge"))
    ap.add_argument("category", nargs="*", help="folders of parts/, default all")
    ap.add_argument("--datasheets", action="store_true", help="unpack the datasheets as well")
    ap.add_argument("--force", action="store_true", help="unpack over files you changed")
    args = ap.parse_args()
    state: State = json.loads(STATE.read_text()) if STATE.exists() else {}
    if args.command == "merge":
        return 0 if merge(state) else 1
    known = {p.name for p in (ROOT / "parts").iterdir() if p.is_dir()}
    if unknown := set(args.category) - known:
        ap.error(f"no such category: {', '.join(sorted(unknown))}")
    categories = sorted(args.category or known)
    if args.command == "pack":
        return 0 if all([pack(k, c, state) for k in KINDS for c in categories]) else 1
    kinds = KINDS if args.datasheets else KINDS[:1]
    wanted = [f"archives/{k}/{c}.zip" for k in kinds for c in categories]
    if any((ROOT / w).exists() and is_pointer((ROOT / w).read_bytes()[:64]) for w in wanted):
        try:
            git("lfs", "pull", "--include", ",".join(wanted), "--exclude", "")
        except (OSError, subprocess.CalledProcessError):
            print("Could not download the archives. Is git-lfs installed? (https://git-lfs.com)")
    return 0 if all([unpack(k, c, state, args.force) for k in kinds for c in categories]) else 1


if __name__ == "__main__":
    sys.exit(main())
