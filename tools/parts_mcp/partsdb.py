"""Parts index and search for the generated KiCad libraries.

Reads every parts/*/*/symbols/*.kicad_sym (part symbols that `extend` a base
symbol) and parts/*/*/footprints/*.pretty, keeps a SQLite index in the
repository root (parts_index.sqlite, rebuilt when a library changes), and answers:

    search(query, category, filters)      parametric + text search
    get(mpn)                              one part with all its fields
    replacements(mpn, footprint=...)      ranked drop-in / close replacements

Categories and their matching rules live in categories.toml. Standard library
only.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import sqlite3
import tomllib
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent

SYMBOL_RE = re.compile(r'^\t\(symbol "([^"]+)"\n(.*?)^\t\)\n', re.S | re.M)
PROP_RE = re.compile(r'\(property "([^"]+)" "((?:[^"\\]|\\.)*)"')
EXTENDS_RE = re.compile(r'\(extends "([^"]+)"\)')
PAD_RE = re.compile(r'\(pad "([^"]*)" (\w+) (\w+) \(at ([-\d.]+) ([-\d.]+)(?: ([-\d.]+))?\) \(size ([\d.]+) ([\d.]+)\)'
                    r'(?:[^\n]*?\(drill (?:oval )?([\d.]+)(?: ([\d.]+))?\))?')

SI = {"p": 1e-12, "n": 1e-9, "u": 1e-6, "µ": 1e-6, "μ": 1e-6, "m": 1e-3, "": 1.0,
      "k": 1e3, "K": 1e3, "M": 1e6, "G": 1e9}
NUM_RE = re.compile(r"([-+]?\d+(?:\.\d+)?)\s*([pnuµμmkKMG]?)\s*([A-Za-zΩ%]*)")
UNIT_ALIASES = {"ohm": "Ohm", "ohms": "Ohm", "Ω": "Ohm", "r": "Ohm"}


def quantity(text: str, unit: str) -> float | None:
    """'4.7uH' -> 4.7e-6 (unit H); '37.5 mOhm' -> 0.0375; '10k' -> 1e4 (Ohm);
    '90 mA rms at 100 kHz' -> 0.09 (unit A); '±1%' -> 1 (unit %);
    '2000 h at 105 C' -> 2000 (unit h). None when there's no number."""
    if text is None:
        return None
    t = str(text).replace(",", "")
    if unit == "%":
        m = re.search(r"([\d.]+)\s*%", t)
        return float(m[1]) if m else None
    for m in NUM_RE.finditer(t):
        val, pre, u = m.groups()
        u_norm = UNIT_ALIASES.get(u.lower(), u)
        if unit in ("", "mm", "h"):
            return float(val) * (SI[pre] if unit == "" and pre else 1.0)
        if u_norm.lower().startswith(unit.lower()) or (not u and unit in ("Ohm",)):
            return float(val) * SI.get(pre, 1.0)
        # prefix glued to the unit, e.g. "mOhm", "MHz", "kHz", "uF"
        if pre == "" and u and u[0] in SI and u[1:].lower().startswith(unit.lower()):
            return float(val) * SI[u[0]]
    return None


def parse_filter_value(expr: str, unit: str):
    """'>=25V' / '<=10mOhm' / '~10uF' (±10 %) / '10uF' (equal) / 'X7R' (text).
    Returns (op, value)."""
    e = expr.strip()
    m = re.match(r"^(>=|<=|>|<|~|=)?\s*(.+)$", e)
    op, rest = (m[1] or "="), m[2]
    if unit == "text":
        return op, rest
    v = quantity(rest, unit)
    if v is None:
        v = quantity(rest + unit, unit)
    return op, v


@dataclass
class Param:
    name: str
    field: str
    unit: str
    rule: str
    weight: float = 1.0
    tol: float = 0.0
    pattern: str | None = None
    order: list | None = None
    required: bool = False

    def value(self, fields: dict):
        raw = fields.get(self.field)
        if raw is None or raw == "":
            return None
        if self.pattern:
            m = re.search(self.pattern, raw)
            if not m:
                return None
            raw = m[1]
            if self.unit not in ("text",):
                try:
                    return float(raw)
                except ValueError:
                    pass
        if self.unit == "text":
            return raw
        if self.unit == "%" and "%" not in raw:          # small MLCCs: "±0.1pF" -> % of the capacitance
            dev, nom = quantity(raw, "F"), quantity(fields.get("Capacitance"), "F")
            return round(100 * dev / nom, 6) if dev is not None and nom else None
        return quantity(raw, self.unit)


class Categories:
    def __init__(self, path: Path = HERE / "categories.toml"):
        data = tomllib.loads(path.read_text())
        self.cats = {}
        for name, c in data.items():
            self.cats[name] = {
                "bases": c["bases"], "package": c.get("package", "Footprint"),
                "params": [Param(**p) for p in c.get("params", [])],
            }

    def of_base(self, base: str) -> str | None:
        for name, c in self.cats.items():
            if any(base.startswith(b) for b in c["bases"]):
                return name
        return None

    def params(self, cat: str) -> list[Param]:
        return self.cats[cat]["params"]


# ------------------------------------------------------------------ index --
def land_key(text: str) -> tuple[str, int]:
    """Hash of the copper (pad shapes, sizes, positions, drills), so footprints
    with different names but identical copper count as the same land."""
    pads = []
    for m in PAD_RE.finditer(text):
        num, kind, shape, x, y, rot, w, h, d1, d2 = m.groups()
        if kind == "smd" and not num:                  # solder paste opening, no copper
            continue
        pads.append((num, kind, shape, round(float(x), 2), round(float(y), 2), round(float(rot or 0), 1),
                     round(float(w), 2), round(float(h), 2), d1, d2))
    pads.sort()
    return hashlib.sha1(repr(pads).encode()).hexdigest()[:12], len({p[0] for p in pads})


def _sources(repo: Path) -> list[Path]:
    return sorted(repo.glob("parts/*/*/symbols/*.kicad_sym")) + sorted(repo.glob("parts/*/*/footprints/*.pretty"))


def _stamp(repo: Path) -> str:
    h = hashlib.sha1()
    for p in _sources(repo) + [Path(__file__), Path(__file__).with_name("categories.toml")]:
        st = p.stat()
        h.update(f"{p.name}{st.st_mtime_ns}{st.st_size}".encode())
        if p.is_dir():
            h.update(str(max((f.stat().st_mtime_ns for f in p.iterdir()), default=0)).encode())
    return h.hexdigest()


def build_index(repo: Path = REPO, db: Path | None = None) -> Path:
    db = db or repo / "parts_index.sqlite"
    cats = Categories()
    lands = {}
    for pretty in sorted(repo.glob("parts/*/*/footprints/*.pretty")):
        for f in pretty.glob("*.kicad_mod"):
            lands[f"{pretty.stem}:{f.stem}"] = land_key(f.read_text())
    tmp = db.with_suffix(".tmp")
    tmp.unlink(missing_ok=True)
    con = sqlite3.connect(tmp)
    con.executescript("""
        CREATE TABLE meta (k TEXT PRIMARY KEY, v TEXT);
        CREATE TABLE parts (mpn TEXT PRIMARY KEY, category TEXT, symbol TEXT, manufacturer TEXT,
                            footprint TEXT, land TEXT, pads INTEGER, package TEXT, datasheet TEXT,
                            description TEXT, keywords TEXT, fields TEXT);
        CREATE TABLE params (mpn TEXT, name TEXT, num REAL, txt TEXT);
        CREATE INDEX params_idx ON params (name, num);
        CREATE INDEX params_mpn ON params (mpn);
        CREATE INDEX parts_cat ON parts (category, land);
        CREATE INDEX parts_mpn ON parts (mpn COLLATE NOCASE);
    """)
    for sym in sorted(repo.glob("parts/*/*/symbols/*.kicad_sym")):
        lib = sym.stem
        for name, body in SYMBOL_RE.findall(sym.read_text()):
            ext = EXTENDS_RE.search(body)
            if not ext:
                continue
            cat = cats.of_base(ext[1])
            if not cat:
                continue
            f = {k: v.replace('\\"', '"') for k, v in PROP_RE.findall(body)}
            fp = f.get("Footprint", "")
            land, npads = lands.get(fp, ("", 0))
            pkg_field = cats.cats[cat]["package"]
            pkg = f.get(pkg_field, "") if pkg_field != "Footprint" else fp.split(":")[-1]
            pkg = re.split(r"[ (]", pkg)[0] if pkg_field != "Footprint" else pkg
            con.execute("INSERT OR REPLACE INTO parts VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                        (name, cat, f"{lib}:{name}", f.get("Manufacturer", ""), fp, land, npads, pkg,
                         f.get("Datasheet", ""), f.get("Description", ""), f.get("ki_keywords", ""),
                         json.dumps({k: v for k, v in f.items()
                                     if k not in ("Reference", "Value", "ki_keywords")})))
            for p in cats.params(cat):
                v = p.value(f)
                if v is None:
                    continue
                con.execute("INSERT INTO params VALUES (?,?,?,?)",
                            (name, p.name, None if isinstance(v, str) else v, v if isinstance(v, str) else None))
    con.execute("INSERT INTO meta VALUES ('stamp', ?)", (_stamp(repo),))
    con.commit()
    con.close()
    tmp.replace(db)
    return db


# ----------------------------------------------------------------- queries --
class PartsDB:
    def __init__(self, repo: Path = REPO):
        self.repo = Path(repo)
        self.db = self.repo / "parts_index.sqlite"
        self.cats = Categories()
        self._open()

    def _open(self):
        fresh = False
        if self.db.exists():
            try:
                con = sqlite3.connect(self.db)
                fresh = con.execute("SELECT v FROM meta WHERE k='stamp'").fetchone()[0] == _stamp(self.repo)
                con.close()
            except sqlite3.Error:
                fresh = False
        if not fresh:
            build_index(self.repo, self.db)
        self.con = sqlite3.connect(self.db, check_same_thread=False)
        self.con.row_factory = sqlite3.Row

    def rebuild(self) -> int:
        self.con.close()
        build_index(self.repo, self.db)
        self._open()
        return self.con.execute("SELECT COUNT(*) FROM parts").fetchone()[0]

    # -- helpers
    def _params(self, mpn: str) -> dict:
        out = {}
        for r in self.con.execute("SELECT name, num, txt FROM params WHERE mpn=?", (mpn,)):
            out[r["name"]] = r["num"] if r["num"] is not None else r["txt"]
        return out

    def _summary(self, row, params=None, **extra) -> dict:
        params = params if params is not None else self._params(row["mpn"])
        f = json.loads(row["fields"])
        return {"mpn": row["mpn"], "manufacturer": row["manufacturer"], "category": row["category"],
                "symbol": row["symbol"], "footprint": row["footprint"], "spec": f.get("Spec", ""),
                "params": {k: (f"{v:g} {p.unit}" if p.pattern and not isinstance(v, str) else
                               v if p.pattern else f.get(p.field, v))
                           for p in self.cats.params(row["category"]) for k, v in [(p.name, params.get(p.name))]
                           if v is not None},
                "datasheet": row["datasheet"], **extra}

    def categories(self) -> dict:
        out = {}
        for name, c in self.cats.cats.items():
            n = self.con.execute("SELECT COUNT(*) FROM parts WHERE category=?", (name,)).fetchone()[0]
            out[name] = {"parts": n, "parameters": [
                {"name": p.name, "unit": p.unit, "replacement_rule": p.rule} for p in c["params"]]}
        return out

    def get(self, mpn: str) -> dict | None:
        row = self.con.execute("SELECT * FROM parts WHERE mpn=? COLLATE NOCASE", (mpn,)).fetchone()
        if not row:
            row = self.con.execute("SELECT * FROM parts WHERE mpn LIKE ? ORDER BY length(mpn), rowid LIMIT 1",
                                   (mpn.rstrip("#*") + "%",)).fetchone()
        if not row:
            return None
        d = self._summary(row)
        d["fields"] = json.loads(row["fields"])
        d["description"] = row["description"]
        return d

    def search(self, query: str = "", category: str = "", filters: dict | None = None,
               manufacturer: str = "", limit: int = 20) -> dict:
        filters = filters or {}
        sql, args = "SELECT * FROM parts WHERE 1=1", []
        if category:
            sql += " AND category=?"
            args.append(category)
        if manufacturer:
            sql += " AND manufacturer LIKE ?"
            args.append(f"%{manufacturer}%")
        for tok in query.split():
            sql += " AND (mpn LIKE ? OR description LIKE ? OR keywords LIKE ? OR footprint LIKE ?)"
            args += [f"%{tok}%"] * 4
        # numeric filters: let the index find the candidates. The loop below still decides
        if category:
            numeric = {p.name.lower(): p for p in self.cats.params(category)}
            for key, expr in filters.items():
                p = numeric.get(key.lower())
                op, want = parse_filter_value(str(expr), p.unit) if p else ("", None)
                if want is None or isinstance(want, str):
                    continue
                slack = {"=": 2e-6, "~": 0.11}.get(op, 1e-6) * abs(want) + 1e-29
                low = want - slack if op in ("=", "~", ">=", ">") else -math.inf
                high = want + slack if op in ("=", "~", "<=", "<") else math.inf
                sql += " AND mpn IN (SELECT mpn FROM params WHERE name=? AND (num BETWEEN ? AND ? OR num IS NULL))"
                args += [p.name, low, high]
        sql += " ORDER BY land, rowid" if category else " ORDER BY rowid"
        rows = self.con.execute(sql, args).fetchall()
        # parametric filters, evaluated per category's parameter units
        out = []
        for row in rows:
            pdefs = {p.name.lower(): p for p in self.cats.params(row["category"])}
            params = self._params(row["mpn"])
            ok = True
            for key, expr in filters.items():
                p = pdefs.get(key.lower())
                if p is None:
                    if key.lower() in ("package", "case", "footprint", "size"):
                        f = json.loads(row["fields"])
                        hay = " ".join([row["package"], row["footprint"], f.get("Size", ""), f.get("Case", "")])
                        ok = str(expr).lower() in hay.lower()
                    else:
                        ok = False
                    if not ok:
                        break
                    continue
                v = params.get(p.name)
                op, want = parse_filter_value(str(expr), p.unit)
                if v is None or want is None:
                    ok = False
                elif isinstance(v, str):
                    ok = want.lower() in v.lower()
                else:
                    ok = {"=": abs(v - want) <= 1e-9 * max(abs(want), 1e-30) + 1e-6 * abs(want),
                          "~": abs(v - want) <= 0.1 * abs(want), ">=": v >= want * (1 - 1e-9),
                          "<=": v <= want * (1 + 1e-9), ">": v > want, "<": v < want}[op]
                if not ok:
                    break
            if ok:
                out.append((row, params))
        total = len(out)
        return {"total": total, "results": [self._summary(r, p) for r, p in out[:limit]]}

    def replacements(self, mpn: str, footprint: str = "same_land", limit: int = 10,
                     ignore: list | None = None, manufacturer: str = "") -> dict:
        """footprint: 'same_land' (identical copper), 'same_package' (same case /
        can size / footprint family), 'any'. ignore: parameter names not to
        match on."""
        ignore = {i.lower() for i in (ignore or [])}
        orig = self.con.execute("SELECT * FROM parts WHERE mpn=? COLLATE NOCASE", (mpn,)).fetchone()
        if not orig:
            return {"error": f"{mpn} not in the library"}
        cat = orig["category"]
        op = self._params(orig["mpn"])
        sql, args = "SELECT * FROM parts WHERE category=? AND mpn<>?", [cat, orig["mpn"]]
        if footprint == "same_land" and orig["land"]:
            sql += " AND land=?"
            args.append(orig["land"])
        elif footprint == "same_package":
            sql += " AND package=?"
            args.append(orig["package"])
        if manufacturer:
            sql += " AND manufacturer LIKE ?"
            args.append(f"%{manufacturer}%")
        pdefs = [p for p in self.cats.params(cat) if p.rule != "info" and p.name.lower() not in ignore]
        # narrow on the strictest numeric rule first
        for p in pdefs:
            if p.rule == "equal" and isinstance(op.get(p.name), float):
                v = op[p.name]
                lo, hi = v * (1 - p.tol) - 1e-30, v * (1 + p.tol) + 1e-30
                sql += " AND mpn IN (SELECT mpn FROM params WHERE name=? AND num BETWEEN ? AND ?)"
                args += [p.name, lo - abs(v) * 1e-9, hi + abs(v) * 1e-9]
                break
        found = []
        for row in self.con.execute(sql, args).fetchall():
            cp = self._params(row["mpn"])
            score, why, ok = 0.0, [], True
            for p in pdefs:
                a, b = op.get(p.name), cp.get(p.name)
                if a is None:
                    continue
                if b is None:
                    if p.required:
                        ok = False
                        break
                    score += p.weight
                    why.append(f"{p.name} unknown")
                    continue
                if p.rule == "equal" and isinstance(a, float):
                    if abs(b - a) > p.tol * abs(a) + 1e-12 * abs(a) + 1e-30:
                        ok = False
                        break
                    score += p.weight * abs(math.log(b / a)) if a and b else 0
                elif p.rule == "min" and isinstance(a, float):
                    if b < a * (1 - 1e-9):
                        ok = False
                        break
                    if b > a and a > 0:
                        score += 0.1 * p.weight * math.log(b / a)
                        why.append(f"{p.name} {b:g} vs {a:g} (better)")
                elif p.rule == "max" and isinstance(a, float):
                    if b > a + abs(a) * 1e-9:
                        ok = False
                        break
                    if b < a and b > 0:
                        score += 0.1 * p.weight * math.log(a / b)
                        why.append(f"{p.name} {b:g} vs {a:g} (better)")
                elif p.rule == "rank":
                    order = [o.lower() for o in (p.order or [])]
                    ra = order.index(a.lower()) if a.lower() in order else len(order)
                    rb = order.index(b.lower()) if b.lower() in order else len(order)
                    if rb > ra:
                        ok = False
                        break
                    if rb < ra:
                        score += 0.2 * p.weight
                        why.append(f"{p.name} {b} instead of {a} (better)")
                elif p.rule == "same" or (p.rule == "equal" and isinstance(a, str)):
                    if str(a).lower() != str(b).lower():
                        ok = False
                        break
            if not ok:
                continue
            if row["land"] != orig["land"]:
                score += 2
                why.append("different land pattern")
            if row["manufacturer"] != orig["manufacturer"]:
                why.append(f"other manufacturer ({row['manufacturer']})")
            found.append((score, row, cp, why))
        found.sort(key=lambda t: (t[0], t[1]["mpn"]))
        return {"original": self._summary(orig, op), "footprint_rule": footprint,
                "total": len(found),
                "replacements": [self._summary(r, cp, score=round(s, 3), notes=why)
                                 for s, r, cp, why in found[:limit]]}
