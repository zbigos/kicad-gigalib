#!/usr/bin/env python3
"""Make copies of the Coilcraft 3D models with the part number, inductance and current printed on top.

Only for the parts you name or have on a board; the library models just say the series. The current is the lower
of Isat and Iheat, as in the symbol. Windings get the number of turns that fits the part's DC resistance.

    pip install cadquery-ocp shapely
    python parts/inductors/coilcraft/mark_models.py --mpn XAL4030-472MEC SER2013-472MLD
    python parts/inductors/coilcraft/mark_models.py --pcb board.kicad_pcb
"""
from __future__ import annotations

import tomllib
from pathlib import Path

import coilcraft_step as cs
import generate
from common import marking
from common.inductor import inductance_text
from common.kicad import num

HERE = Path(__file__).resolve().parent
MODELS = HERE / "3dmodels" / f"{generate.LIB}.3dshapes"
TABLE = tomllib.loads((HERE / "data" / "models.toml").read_text())["models"]


def main() -> None:
    parts = {p.mpn: p for p in generate.load()}

    def mark(mpn: str, dst: Path) -> None:
        p = parts[mpn]
        solids = [s for s in cs.read(MODELS / p.package.model) if s[1][0][1] != cs.INK]         # without the lettering
        coil = cs.coil_of(solids)
        if coil:                                                # as many turns as this part has
            dcr = float(p.row["dcr_typ_mOhm"] or p.row["dcr_max_mOhm"])
            solids = [s for s in solids if s[1][0][1] != cs.COIL] + [cs.winding(coil, cs.turns(coil, dcr))]
        rated = [float(p.row[k]) for k in ("isat_A", "iheat_A") if p.row[k]]
        values = [inductance_text(p.uh)] + ([f"{num(min(rated))}A"] if rated else [])
        side = TABLE.get(p.package.name, {}).get("side", False)
        cs.write(solids + cs.printing(solids, ["CoilCraft", mpn[:mpn.index("-") + 4]], values, side), dst)

    marking.run("Coilcraft inductor", {m: p.package.footprint for m, p in parts.items()}, mark)


if __name__ == "__main__":
    main()
