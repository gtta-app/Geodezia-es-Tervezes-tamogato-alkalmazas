# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Utcakép élőben (kézi teszt, böngésző indul): a helyi oldal a böngészőben a programtól kapott Embed-címet
tölti be, és helyváltáskor frissíti. Próbakulccsal – a szolgáltató ekkor hibaüzenetet mutat, de a cím ellenőrizhető."""
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import sys, os, time
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, PROJ)
import utcakep_lap as SV
print("böngésző:", SV.bongeszo_exe())
o = SV.HelyiOldal()
url = o.indit()
b = SV.Bongeszo(os.path.join(os.path.dirname(os.path.abspath(__file__)), "sv_profil"))
b.rejtett = False
ok = True
for i, (lat, lon) in enumerate(((47.4979, 19.0402), (47.5070, 19.0450)), 1):
    cel = SV.embed_url("PROBA_KULCS", lat, lon, 90)
    o.beallit(cel)
    if i == 1:
        print("indítás:", b.indit(url))
    t0 = time.time()
    while o.visszajelzes.get("seq") != o.adat["seq"] and time.time() - t0 < 20:
        time.sleep(0.2)
    jo = o.visszajelzes.get("src") == cel
    print(f"{i}. hely betöltve: {jo} ({time.time() - t0:.1f} s)")
    ok &= jo
b.bezar()
o.leallit()
print("MINDEN OK" if ok else "VAN HIBA")
