# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Új részek próbája: közmű (beépített motor, szolgáltatónkénti hírközlés), Dokumentum → MD, AI-beállítások, DPI."""
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import sys, os, time, glob, shutil, collections
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, PROJ); os.environ["EZDXF_DISABLE_C_EXT"] = "1"
S = os.path.dirname(os.path.abspath(__file__)); KI = os.path.join(S, "uj2_ki")
shutil.rmtree(KI, ignore_errors=True); os.makedirs(KI)
ok = True
def chk(n, f, i=""):
    global ok
    print(("OK   " if f else "HIBA ") + n, i); ok = ok and bool(f)

import ai_beallitas as AI
# --- DPAPI oda-vissza (ideiglenes fájllal, a valódi kulcsfájlt nem érinti)
AI.KULCS_FAJL = os.path.join(KI, "kulcs.bin")
AI.kulcs_ment("sk-proba-123")
chk("DPAPI: a fájlban nincs nyílt kulcs", b"sk-proba" not in open(AI.KULCS_FAJL, "rb").read())
chk("DPAPI: visszafejtés", AI.kulcs() == "sk-proba-123")
# cím vagy modell nélkül a felhős modell hálózat nélkül, érthető hibát ad (a protokollokat t_ai_szolgaltato próbálja)
AI.CFG.update(felho_api="openai", felho_url="", felho_modell="proba-modell")
try:
    AI.felho_chat("x", "y", 10, kulcs_="hamis-kulcs")
    chk("felhős modell: cím nélkül hibát ad", False)
except RuntimeError as e:
    chk("felhős modell: cím nélkül érthető hiba", "címét" in str(e), str(e)[:90])
AI.CFG.update(felho_modell="")
try:
    AI.felho_chat("x", "y", 10, kulcs_="hamis-kulcs", protokoll="messages")
    chk("felhős modell: modellnév nélkül hibát ad", False)
except RuntimeError as e:
    chk("felhős modell: modellnév nélkül érthető hiba", "modell nevét" in str(e), str(e)[:90])
AI.kulcs_torol()
chk("kulcs törlése", AI.kulcs() == os.environ.get(AI.FELHO_KULCS_VALTOZO, ""))

import bemeres_app as A, tema as T
from tkinter import messagebox, filedialog
for n in ("showinfo", "showwarning"):
    setattr(messagebox, n, lambda *a, **k: print("   üzenet:", a[1] if len(a) > 1 else a))
app = A.App()
app.geometry(f"{T.P(1320)}x{T.P(840)}+20+10"); app.lift(); app.attributes("-topmost", True)
def pump(s):
    t = time.time()
    while time.time() - t < s: app.update(); time.sleep(0.02)
pump(1)
print("nagyítás (SKALA):", T.SKALA)
chk("11 menüpont (az E-ING-gel, a Tervezéssel és a Fotódokumentációval)", len(app.folap.lapok) == 11
    and app.folap.lapok[8]["cim"] == "E-ING változás" and app.folap.lapok[9]["cim"] == "Tervezés"
    and app.folap.lapok[10]["cim"] == "Fotódokumentáció", [l["cim"] for l in app.folap.lapok])
from PIL import ImageGrab

# --- közmű, beépített motor
k = app.kozmu; app.folap.select(3); pump(0.3)
chk("szolgáltatónkénti hírközlés alapból be", k.beall["hi_szolgaltatonkent"].get())
z = glob.glob(PROJ + r"\tests\kozmu_minta\fotufj\*.zip")[0]
k.ki_mappa.set(KI); k.hi.set(True); k.szolg.set(True); k._hozzaad([z]); k.konvertal()
t0 = time.time()
while k.dolgozik and time.time() - t0 < 300: pump(0.3)
e = k.tetelek[0]["eredmeny"]
chk("közmű: kész (külső program nélkül)", k.tetelek[0]["allapot"] == "kész", e.get("uzenet"))
import ezdxf, kozmu_lap as KL
L = {x.dxf.layer for x in ezdxf.readfile(e["dxf"]).modelspace()}
hi = [n for n in L if KL.reteg_bontas(n)[1].startswith("HI")]
chk("közmű: minden hírközlési réteg szolgáltatónként", hi and all(KL.reteg_bontas(n)[0] for n in hi), len(hi))
kiv = [os.path.basename(f) for f, *_ in e.get("kivonatok", [])]
chk("közmű: szolgáltatónkénti kivonatok (feliratokkal)", any("_HI_MTA" in f for f in kiv), kiv)
mta = ezdxf.readfile([f for f, *_ in e["kivonatok"] if "_HI_MTA" in f][0])
chk("közmű: az MTA-kivonatban ott vannak a feliratok is",
    any(x.dxf.layer.endswith("_felirat") for x in mta.modelspace()))
t0 = time.time()
while not k.stat and time.time() - t0 < 60: pump(0.3)
pump(0.5); ImageGrab.grab().save(os.path.join(S, "uj2_kozmu.png"))

# --- Dokumentum → MD
m = app.md; app.folap.select(6); pump(0.3)
pdf = glob.glob(os.path.expanduser(r"~\Downloads\bemeres-*\bemeres\KÉSZ\*.pdf"))[0]
docx = PROJ + r"\sablon\Műszaki_leírás.docx"
xlsx = os.path.join(KI, "proba.xlsx")
import openpyxl
wb = openpyxl.Workbook(); ws = wb.active; ws.append(["Pontszám", "EOV Y", "EOV X"]); ws.append(["1", 650684.1, 237444.2]); wb.save(xlsx)
for f in (pdf, docx):
    shutil.copy(f, KI)
m._hozzaad([os.path.join(KI, os.path.basename(f)) for f in (pdf, docx, xlsx)])
m.egybe.set(True); m.konvertal()
t0 = time.time()
while m.dolgozik and time.time() - t0 < 300: pump(0.3)
allapot = [(os.path.basename(t["ut"]), t["allapot"], t.get("hiba")) for t in m.tetelek]
chk("MD: mind a három kész", all(a == "kész" for _, a, _ in allapot), allapot)
chk("MD: .md fájlok és összefűzött", len(glob.glob(os.path.join(KI, "*.md"))) == 4, os.listdir(KI))
chk("MD: Excel-táblázat MD-táblázatként", "| Pontszám" in open(os.path.join(KI, "proba.md"), encoding="utf-8").read())
m.lista.selection_set("0"); pump(0.5)
chk("MD: előnézet és statisztika", "szó" in m.stat.cget("text") and m.elo.get("1.0", "end").strip(), m.stat.cget("text"))
ImageGrab.grab().save(os.path.join(S, "uj2_md.png"))

# --- AI-beállítások
a = app.aibe; app.folap.select(7); pump(0.3)
a.v["mod"].set("helyi"); pump(0.2)
chk("AI: beállítás mentve az állapotfájlba", A.json.load(open(A.ALLAPOT, encoding="utf-8"))["ai"]["mod"] == "helyi")
chk("AI: csak helyi módban nem megy ki adat", not AI.felho_hasznalhato())
print("   helyi modell elérhető:", AI.helyi_el())
try:
    AI.kerdez("x", "y", hosszu=True)
    chk("AI: hosszú szöveg + beépített szerver → érthető hiba", False)
except RuntimeError as e:
    chk("AI: hosszú szöveg + beépített szerver → érthető hiba", "hosszú" in str(e), str(e)[:80])
a.v["mod"].set("helyi_felugyel"); pump(0.2)
regi_ai = dict(AI.CFG)
a.protokoll_v.set(dict(AI.FELHO_PROTOKOLLOK)["generatecontent"]); a._protokoll_valt(); pump(0.2)
chk("AI: felhős protokoll választható és mentődik", AI.CFG["felho_api"] == "generatecontent"
    and A.json.load(open(A.ALLAPOT, encoding="utf-8"))["ai"]["felho_api"] == "generatecontent")
chk("AI: a protokollválasztó nem nevez meg szolgáltatót",
    not any(n in " ".join(a.protokoll_cb.cget("values")).lower() for n in ("gemini", "google", "anthropic", "claude")))
a.protokoll_v.set(dict(AI.FELHO_PROTOKOLLOK).get(regi_ai["felho_api"], AI.FELHO_PROTOKOLLOK[0][1]))
a._protokoll_valt(); pump(0.2)
ImageGrab.grab().save(os.path.join(S, "uj2_ai.png"))
app.destroy()
print("MINDEN OK" if ok else "VAN HIBA")
