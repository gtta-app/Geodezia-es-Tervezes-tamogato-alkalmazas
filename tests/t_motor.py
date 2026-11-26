# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""A beépített ekozmu-motor gyors összevetése a referencia-kimenettel – rétegenként, típusonként."""
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import sys, os, glob, collections, time
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, PROJ); os.environ["EZDXF_DISABLE_C_EXT"] = "1"
import ezdxf, ekozmu
from _kozos import ref_dxf
S = os.path.dirname(os.path.abspath(__file__)); KI = os.path.join(S, "motor_ki"); os.makedirs(KI, exist_ok=True)
M = PROJ + r"\tests\kozmu_minta"
ok = True
for mappa in ("fotufj", "nagykaracsony"):
    z = glob.glob(os.path.join(M, mappa, "*.zip"))[0]
    ref = ref_dxf(mappa, z)   # a referencia-kimenet (ha még nincs, most készül)
    ki = os.path.join(KI, mappa + ".dxf")
    t = time.time()
    r = ekozmu.konvertal(z, ki, naplo=lambda s: None)
    c = lambda p: collections.Counter((e.dxf.layer, e.dxftype()) for e in ezdxf.readfile(p).modelspace())
    egy = c(ki) == c(ref)
    print(f"{mappa}: {r['elemek']} elem, {r['retegek']} réteg, {time.time() - t:.0f} s – egyezik a mintával: {egy}")
    ok = ok and egy
print("MINDEN OK" if ok else "VAN HIBA")
