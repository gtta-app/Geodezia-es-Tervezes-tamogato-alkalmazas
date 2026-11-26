# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import sys, os, glob, collections
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, PROJ); os.environ["EZDXF_DISABLE_C_EXT"] = "1"
import ezdxf, ekozmu, kozmu_lap as KL
from _kozos import ref_dxf
S = os.path.dirname(os.path.abspath(__file__)); KI = os.path.join(S, "motor_ki"); os.makedirs(KI, exist_ok=True)
z = glob.glob(PROJ + r"\tests\kozmu_minta\fotufj\*.zip")[0]
ok = True
ki = os.path.join(KI, "fotufj_hi.dxf")
r = ekozmu.konvertal(z, ki, {"hi_szolgaltatonkent": True}, naplo=lambda s: None)
d = ezdxf.readfile(ki)
retegek = collections.Counter(e.dxf.layer for e in d.modelspace())
hi = {n: c for n, c in retegek.items() if KL.reteg_bontas(n)[1].startswith("HI")}
elotag_nelkul = [n for n in hi if KL.reteg_bontas(n)[0] == ""]
szolg = collections.Counter(KL.reteg_bontas(n)[0] for n in hi)
print("HI-rétegek:", len(hi), "| szolgáltatónként:", dict(szolg))
print("előtag nélküli HI-réteg:", elotag_nelkul[:5])
print("példák:", [n for n in hi if n.endswith("_felirat")][:3])
ok = not elotag_nelkul and any(n.endswith("_felirat") for n in hi)
print("önellenőrzés:", "OK" if not r["elteres"] else r["elteres"][:3], "| audit hiba:", r["audit_hiba"])
ok = ok and not r["elteres"] and not r["audit_hiba"]
# kikapcsolva továbbra is egyezik az exe-vel
ki2 = os.path.join(KI, "fotufj_alap.dxf")
ekozmu.konvertal(z, ki2, naplo=lambda s: None)
c = lambda p: collections.Counter((e.dxf.layer, e.dxftype()) for e in ezdxf.readfile(p).modelspace())
egy = c(ki2) == c(ref_dxf("fotufj", z))
print("alapbeállítással egyezik az exe-vel:", egy)
print("MINDEN OK" if ok and egy else "VAN HIBA")
