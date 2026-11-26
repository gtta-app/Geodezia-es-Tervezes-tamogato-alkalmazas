# -*- coding: utf-8 -*-
# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""A tesztek közös segédei."""
import os
import subprocess

TESZT = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(TESZT)
# a referencia-DXF-eket korábban előállító helyi program útvonala (csak akkor kell, ha a referencia még nincs meg)
REF_PROGRAM = os.environ.get("BEMERES_REF_PROGRAM", "")      # a referencia-DXF-ek újraelőállításához (nem kötelező)


def ref_dxf(nev, bemenet):
    """A referencia-kimenet a mintára (összevetési alap a beépített motorhoz) – ha még nincs, most készül
    (tests/ekozmu_munka/exe/<nev>.dxf; nincs a gitben, mert nagy)."""
    cel = os.path.join(TESZT, "ekozmu_munka", "exe", nev + ".dxf")
    if not os.path.isfile(cel):
        if not os.path.isfile(REF_PROGRAM):
            raise FileNotFoundError(f"A referencia elkészítéséhez kell a referenciaprogram: {REF_PROGRAM}")
        os.makedirs(os.path.dirname(cel), exist_ok=True)
        subprocess.run([REF_PROGRAM, bemenet, cel], cwd=os.path.dirname(REF_PROGRAM), check=True, capture_output=True, timeout=1800,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return cel
