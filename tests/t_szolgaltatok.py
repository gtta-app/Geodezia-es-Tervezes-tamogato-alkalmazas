# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Település → közműszolgáltató adatbázis: lekérdezés (ékezet- és kisbetű-független, Budapest / Szeged részei
összesítve), lefedettség, és a bekötés: a nyomtatási nézet jelmagyarázata és a műszaki leírás."""
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import os, sys, tempfile
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, PROJ)
os.environ.setdefault("EZDXF_DISABLE_C_EXT", "1")
TMP = Path(tempfile.mkdtemp(prefix="t_szolg_"))
import szolgaltatok as SZ
from eing import kodok as K

hibak = []


def ell(felt, szoveg):
    print(("ok   " if felt else "HIBA ") + szoveg)
    if not felt:
        hibak.append(szoveg)


d = SZ.adat()["telepulesek"]
osszes = list(K.telepulesek())
ell(len(d) >= 0.99 * len(osszes), f"az adatbázis a települések {len(d)}/{len(osszes)}-ét lefedi")
for ag, also in (("aram", 0.98), ("ivoviz", 0.97)):
    db = sum(1 for n in osszes if d.get(n, {}).get(ag))
    ell(db >= also * len(osszes), f"{SZ.AGAZATOK[ag]}: {db} település ({db / len(osszes):.1%})")
ell(SZ.telepules("kisapostag") == SZ.telepules("Kisapostag") and SZ.telepules("KISAPOSTAG"), "kis- és nagybetűtől független")
ell(SZ.telepules("Morahalom") == SZ.telepules("Mórahalom"), "ékezettől független")
bp = SZ.telepules("Budapest")
ell(bp.get("aram") and bp.get("ivoviz") and len(bp["ivoviz"]) <= 3, f"Budapest: a kerületek összesítve, a fővárosi szolgáltatókkal ({bp.get('ivoviz')})")
ell(SZ.telepules("Szeged").get("aram"), "Szeged: a városrészek összesítve")
ell(SZ.telepules("Nincsilyen település") == {}, "ismeretlen település: üres")
egy = next(n for n in osszes if len(d.get(n, {}).get("aram", [])) == 1)
ell(SZ.egyertelmu(egy, "aram") == d[egy]["aram"][0], "egyértelmű szolgáltató")
ell("közműszolgáltatói" in SZ.szoveg(egy) and not SZ.szoveg(egy).endswith(".."), "összefoglaló mondat")
ell(all(not s.isspace() and len(s) > 3 for v in d.values() for lst in v.values() for s in lst), "szolgáltatónevek kitöltve")

# ---- nyomtatási nézet: a rajzból ki nem derülő üzemeltető a település szerint
import ezdxf
import nyomtatasi_nezet as NY
doc = ezdxf.new("R2010")
m = doc.modelspace()
m.add_line((0, 0), (100, 0), dxfattribs={"layer": "T_NYOMVONAL"})
m.add_line((0, 10), (100, 10), dxfattribs={"layer": "EL1_Vezeték_földkábel"})
lap = doc.layouts.new("L01")
lap.page_setup(size=(420, 297), margins=(0, 0, 0, 0), units="mm")
lap.add_viewport(center=(210, 160), size=(380, 240), view_center_point=(50, 5), view_height=60)
doc.saveas(TMP / "terv.dxf")
r = NY.keszit(str(TMP / "terv.dxf"), str(TMP / "ki.dxf"), "T_*", telepules=egy)
ell(any(k[1] == d[egy]["aram"][0] for k in r["kozmuvek"]), f"jelmagyarázat: üzemeltető a település szerint ({egy})")

# ---- műszaki leírás: közműszolgáltatók fejezet és helyőrzők
import muszaki_leiras as ML
a = ML.kinyer(str(TMP / "terv.dxf"))
fej = ML.tartalom(a, "tervezes", {"telepules": egy})
ell(any(c == "Közműszolgáltatók" for c, _, _ in fej), "műszaki leírás: közműszolgáltatók fejezet")
ert = ML.mezok_ertekei(a, {"telepules": egy})
ell(ert["szolg_aram"] == d[egy]["aram"][0] and "szolgaltatok" in ert, "helyőrzők: {{szolg_aram}}, {{szolgaltatok}}")
print("HIBÁS LÉPÉSEK:", ", ".join(hibak) if hibak else "nincs")
