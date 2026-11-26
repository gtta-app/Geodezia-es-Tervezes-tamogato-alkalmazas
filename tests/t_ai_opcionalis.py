# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Az AI teljesen opcionális: bekötött AI nélkül az AI-elemek nem látszanak, nincs „nem fut” jelzés, és a szöveges
funkciók a beépített megoldással működnek; ha a felhasználó beköt egy AI-t, az elemek azonnal megjelennek."""
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import os, sys, tempfile, time
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, PROJ)
os.environ.setdefault("EZDXF_DISABLE_C_EXT", "1")
TMP = Path(tempfile.mkdtemp(prefix="t_ai_opc_"))
os.environ["BEMERES_ALLAPOT"] = str(TMP / "allapot.json")
os.environ["APPDATA"] = str(TMP / "appdata")                 # ne a valódi kulcsfájlt lássa
os.environ.pop("BEMERES_AI_KULCS", None)
from tkinter import messagebox
messagebox.showinfo = messagebox.showwarning = lambda *a, **k: None
import ai_beallitas as AI
AI.KULCS_FAJL = str(TMP / "appdata" / "api_kulcs.bin")
import bemeres_app as BA

hibak = []


def ell(felt, szoveg):
    print(("ok   " if felt else "HIBA ") + szoveg)
    if not felt:
        hibak.append(szoveg)


app = BA.App()


def pump(s):
    t0 = time.time()
    while time.time() - t0 < s:
        app.update()
        time.sleep(0.02)


pump(0.5)
ell(not AI.bekotve(), "alapból nincs AI bekötve")
segedpanel = app.ai_allapot.master
ell(segedpanel.winfo_manager() == "", "Bemérés: a Segédeszközök (AI) panel nem látszik")
ell("nem fut" not in str(app.ai_allapot.cget("text")) and "nem fut" not in app.folap.ai_szoveg,
    "nincs „nem fut” jelzés")


def cimkek(w):
    ki = []
    for c in w.winfo_children():
        try:
            ki.append((c, str(c.cget("text"))))
        except Exception:
            pass
        ki += cimkek(c)
    return ki


geo = dict((t, c) for c, t in cimkek(app.geo))
ell("AI-SEGÉD" not in geo and "GYORS PARANCS" in geo, "Geodéziai számítások: a parancssor AI-említés nélkül")
ell(geo["Külső felügyelet kérése"].winfo_manager() == "", "Geodéziai számítások: a külső felügyelet gombja rejtve")
kit = dict((t, c) for c, t in cimkek(app.kit))
ell(kit["AI-javaslat"].winfo_manager() == "", "Kitűzés: az AI-javaslat gomb rejtve")

from eing import ai_seged as AS


class H:
    szint, kod, uzenet = "hiba", "TERULET", "eltérő terület"


s, forras = AS.hibak_magyarazata([H()])
ell(s and "AI" not in forras, f"E-ING hibamagyarázat AI nélkül: {forras}")
try:
    AS.parancs_vegyes("valami értelmetlen kérés", None)
    ell(False, "E-ING ismeretlen parancs: érthető üzenet")
except ValueError as e:
    ell("AI" not in str(e) and "Fogalmazza" in str(e), "E-ING ismeretlen parancs: érthető üzenet, AI-említés nélkül")

# ---- AI bekötése (felhős modell kulccsal): az elemek megjelennek, a helyükön
os.environ["BEMERES_AI_KULCS"] = "proba-kulcs"
AI.CFG["felho_engedely"] = True
AI.ertesit()
pump(0.3)
ell(AI.bekotve(), "bekötött felhős AI felismerve")
ell(segedpanel.winfo_manager() == "pack", "AI-val: a Segédeszközök panel látszik")
ell(geo["Külső felügyelet kérése"].winfo_manager() == "pack" and str(geo["GYORS PARANCS"].cget("text")) == "AI-SEGÉD",
    "AI-val: Geodéziai számítások AI-segéd")
sor = kit["AI-javaslat"].master.pack_slaves()
ell(kit["AI-javaslat"].winfo_manager() == "pack" and sor.index(kit["AI-javaslat"]) == sor.index(kit["Egyik sem"]) + 1,
    "AI-val: az AI-javaslat gomb az eredeti helyén")
# ---- és újra ki
os.environ.pop("BEMERES_AI_KULCS")
AI.ertesit()
pump(0.3)
ell(segedpanel.winfo_manager() == "" and kit["AI-javaslat"].winfo_manager() == "", "AI kikapcsolva: újra rejtve")
app.destroy()
print("HIBÁS LÉPÉSEK:", ", ".join(hibak) if hibak else "nincs")
