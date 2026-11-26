# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Keresztező közművek és gáz-védőtávolság – a felhasználó Szentgál-mintájával összevetve."""
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import sys, os, math, time
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, PROJ); os.environ["EZDXF_DISABLE_C_EXT"] = "1"
import kituzes as K, kozmu_keresztezes as KK
S = os.path.dirname(os.path.abspath(__file__))
doc = K.megnyit(os.path.join(S, "dwg_dxf", "szentgal.dxf"))
rt = K.retegek(doc)
kr = KK.kozmu_retegek(rt)
print("Felismert közműrétegek:")
for n, b in sorted(kr.items(), key=lambda x: (x[1]["fajta"], x[0])):
    print(f"   {b['fajta']:<11} {b['vt']:>5.1f} m  {n}  ({b['vonal']} vonal)")
t = time.time()
r = KK.keres(doc, ["T_ALEP_CSO"], kr, kezdo=(551144.183, 198002.567))
print(f"\n{time.time() - t:.1f} s")
print(KK.jelentes(r, "szentgal.dxf"))
minta = {"GAZ_VT_1": (551260.414, 198772.286), "GAZ_VT_2": (551276.139, 198809.058), "GAZ_1": (551268.294, 198790.662)}
print("\nÖsszevetés a kézi GAZ-listával:")
ok = True
for nev, (E, N) in minta.items():
    leg = min(r["pontok"], key=lambda p: math.hypot(p["E"] - E, p["N"] - N))
    d = math.hypot(leg["E"] - E, leg["N"] - N)
    print(f"   {nev}: legközelebbi számolt {leg['nev']} ({leg['forras']}) – eltérés {d * 100:.1f} cm")
    ok = ok and d < 0.10
print("MINDEN OK" if ok else "VAN ELTÉRÉS")
