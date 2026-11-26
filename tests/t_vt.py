# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import sys, os, time, math
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, PROJ); os.environ["EZDXF_DISABLE_C_EXT"] = "1"
S = os.path.dirname(os.path.abspath(__file__))
ok = True
def chk(n, f, i=""):
    global ok
    print(("OK   " if f else "HIBA ") + n, i); ok = ok and bool(f)
import bemeres_app as A, tema as T, json
from tkinter import messagebox
for n in ("showinfo", "showwarning"): setattr(messagebox, n, lambda *a, **k: print("   üzenet:", a[1] if len(a) > 1 else a))


def indit():
    app = A.App()
    app.geometry(f"{T.P(1320)}x{T.P(840)}+20+10"); app.lift(); app.attributes("-topmost", True)
    return app


def pump(app, s):
    t = time.time()
    while time.time() - t < s: app.update(); time.sleep(0.02)


def betolt(app):
    kl = app.kit; app.folap.select(2); pump(app, 0.3)
    kl.betolt(os.path.join(S, "dwg_dxf", "szentgal.dxf"))
    t0 = time.time()
    while not kl.rt and time.time() - t0 < 120: pump(app, 0.5)
    pump(app, 0.5)
    kl.egyik_sem()
    for r in ("T_ALEP_CSO", "T_VEDELEM"):
        kl.beall[r]["ki"] = True
    kl.frissit(); pump(app, 0.3)
    return kl


def vt_kozel(kl, kereszt):
    k = next(x for x in kl.kk["keresztezesek"] if x["reteg"] == kereszt)
    return sorted(abs(v["s"] - k["s"]) for v in kl.kk["vt"] if k["nev"] in v["okok"])


app = indit(); kl = betolt(app)
chk("alapérték gáz: 20", kl.vt_v["gaz"].get() == "20", kl.vt_v["gaz"].get())
chk("±20 m a Saját gázvezeték keresztezésénél", [round(x, 2) for x in vt_kozel(kl, "Saját gázvezeték")] == [20.0, 20.0])
kl.vt_v["gaz"].set("10"); kl._vt_alkalmaz("gaz"); pump(app, 0.3)
chk("10 m-re állítva: minden gázréteg 10", all(b["vt"] == 10 for b in kl.kozmu.values() if b["fajta"] == "gaz"))
chk("±10 m a keresztezésnél", [round(x, 2) for x in vt_kozel(kl, "Saját gázvezeték")] == [10.0, 10.0],
    vt_kozel(kl, "Saját gázvezeték"))
kl.vt_v["elektromos"].set("5"); kl._vt_alkalmaz("elektromos"); pump(app, 0.3)
chk("elektromosra 5 m: ELEKTR_VT pontok", any(p["nev"].startswith("ELEKTR_VT") for p in kl.kk["vt"]))
kl.nb_kozmu = None
from PIL import ImageGrab
kl.winfo_children()  # noqa
for w in kl.winfo_children():
    pass
# a „Keresztező közművek” lap megjelenítése a képernyőképhez
nb = kl.ktabla.master.master
nb.select(1); pump(app, 0.8)
ImageGrab.grab().save(os.path.join(S, "kit_vt.png"))
app.destroy()
chk("mentve az állapotfájlba", json.load(open(A.ALLAPOT, encoding="utf-8")).get("kituzes_vt", {}).get("gaz") == 10)
app = indit(); kl = betolt(app)
chk("új indítás után is 10", kl.vt_v["gaz"].get() == "10" and all(b["vt"] == 10 for b in kl.kozmu.values() if b["fajta"] == "gaz"))
kl.vt_v["gaz"].set("20"); kl._vt_alkalmaz("gaz")
kl.vt_v["elektromos"].set("0"); kl._vt_alkalmaz("elektromos")
app.destroy()
chk("visszaállítva 20 / 0", json.load(open(A.ALLAPOT, encoding="utf-8"))["kituzes_vt"] in ({**json.load(open(A.ALLAPOT, encoding="utf-8"))["kituzes_vt"], "gaz": 20.0, "elektromos": 0.0},))
print("MINDEN OK" if ok else "VAN HIBA")
