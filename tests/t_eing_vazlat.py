# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Mérési vázlat egy kattintással: terület, lapméret és méretarány, „új (mért)” pontfeliratok, a nem E-ING mért
pontok, fejléc a mentett munkaadatokból, PDF és zippelt DXF a GML mellett, a rétegállapot visszaáll.
CAD-programot nem indít (a DXF-et ezdxf olvassa), a PDF-et nem nyitja meg."""
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import os, sys, tempfile, time, zipfile
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, PROJ); os.environ["EZDXF_DISABLE_C_EXT"] = "1"
from tkinter import messagebox
uzenetek = []
for _n in ("showinfo", "showwarning", "showerror"):
    setattr(messagebox, _n, lambda cim=None, szoveg=None, *a, **k: uzenetek.append(szoveg or ""))
megnyitott = []
os.startfile = lambda *a, **k: megnyitott.append(a)
from eing import allomany as EA, ikonok as IK, leiras as LR, minta as M, pontok as PO, rajzlap as RL, \
    valtozas as V, vazlat as VL

hibak = []
TMP = tempfile.mkdtemp(prefix="t_eing_vazlat_")
E0, N0 = 553000.0, 186000.0


def ell(felt, szoveg):
    print(("ok   " if felt else "HIBA ") + szoveg)
    if not felt:
        hibak.append(szoveg)


# ---- lapméret és méretarány
ell(VL.lap_es_arany((0, 0, 30, 40)) == ("A4 álló", 200), f"30×40 m → A4 álló 1:200 ({VL.lap_es_arany((0, 0, 30, 40))})")
ell(VL.lap_es_arany((0, 0, 100, 40))[1] == 500, f"100×40 m → 1:500 ({VL.lap_es_arany((0, 0, 100, 40))})")
ell(VL.lap_es_arany((0, 0, 1500, 900))[1] >= 4000, "nagy terület → kisebb méretarány")

# ---- minta + felosztás
ut = os.path.join(TMP, "minta.gml")
M.keszit(ut)
a = EA.Allomany.megnyit(ut)
sz = V.Szerkeszto(a)
sz.felosztas(a.foldreszlet("102"), [[(E0 + 30, N0 - 1), (E0 + 30, N0 + 51)]])
uj = PO.uj_pontok(a)
bb = VL.terjedelem(a)
ell(all(bb[0] < o.geometria[0] < bb[2] and bb[1] < o.geometria[1] < bb[3] for o in uj),
    "a vázlat területe tartalmazza az új pontokat")
mert = {"501": (uj[0].geometria[0] + 0.004, uj[0].geometria[1]), "KER1": (E0 + 31.5, N0 + 20.0),
        "MESSZE": (E0 - 5000, N0 - 5000)}
bb2 = VL.terjedelem(a, mert)
ell(bb2[0] <= E0 + 31.5 <= bb2[2] and bb2[0] > E0 - 5000, "a közeli mért pont a területen belül, a távoli kívül")
f = VL.pont_feliratok(a, mert)
from eing import cad as C_
f0 = f[id(uj[0])]
ell(len(f) == len([o for o in uj if o.get("PONTSZAM")]) and [s for s, _ in f0] == [str(uj[0].get("PONTSZAM")), " ", "501"]
    and f0[0][1] is C_.PONT_STILUS["uj"] and f0[2][1] is C_.PONT_STILUS["mert"],
    f"új pontszám piros aláhúzott, mellette a mért zöld dőlt aláhúzott: {[s for s, _ in f0]}")
ell(VL.meret_jelek([C_.meret((0, 0), (1, 0), fajta="atvett")], VL.JELMAGYARAZAT) == [
    ("meret_atvett", C_.MERET_STILUS["atvett"]["nev"])], "jelmagyarázat: a rajzon lévő méretfajta")
k = VL.kulso_pontok(a, mert, bb2)
ell([n for n, _ in k] == ["KER1"], f"nem E-ING mért pont: csak a KER1 ({[n for n, _ in k]})")
cim, alcim = VL.fejlec(a, {"munkaszam": "M-12/2026", "keszito": "Teszt Kft."})
ell(cim.startswith("MÉRÉSI VÁZLAT") and "102" in cim and "M-12/2026" in alcim and "Teszt Kft." in alcim,
    f"fejléc: {cim} / {alcim}")
h = LR.hibauzenet(ValueError("Az állományban nincs rajzolható objektum."), "vazlat")
ell(h.startswith("Probléma:") and "mérési vázlatot" in h, "hibaüzenet: Probléma + Megoldás")

# ---- szalag
gombok = [k for _, g in dict(RL.SZALAG_CSOPORTOK)["Ellenőrzés"] for k, _, _ in g]
ell("@vazlat" in gombok and "@vazlat" in set(IK.nevek()), "Ellenőrzés › Kimenet: Mérési vázlat gomb ikonnal")

# ---- egy kattintás a felületen
try:
    import eing_app as APP
except ImportError:
    import bemeres_app as APP
app = APP.App()


def pump(s):
    t = time.time()
    while time.time() - t < s:
        app.update()
        time.sleep(0.02)


L = app.eing
if hasattr(app, "folap"):
    app.folap.select(8)
pump(0.4)
L.megnyit(ut)
pump(0.3)
for w in app.winfo_children():
    if w.winfo_class() == "Toplevel":
        w.destroy()
L.sz.felosztas(L.a.foldreszlet("102"), [[(E0 + 30, N0 - 1), (E0 + 30, N0 + 51)]])
L._frissit()
uj = PO.uj_pontok(L.a)
L.kulso_pontok = {"501": uj[0].geometria, "KER1": (E0 + 31.5, N0 + 20.0)}
L._munkaadat(munkaszam="M-12/2026", iktatoszam="1234/2026")
ell(L._munkaadat() == {"munkaszam": "M-12/2026", "iktatoszam": "1234/2026"}, "munkaszám és iktatószám megjegyezve")
L.rajztipus("terkep")
elotte = {k: v.get() for k, v in L.rl.reteg.items()}
megnyitott.clear()
L.rl.inditas("@vazlat")
pump(0.2)
pdf = os.path.splitext(ut)[0] + "_meresi_vazlat.pdf"
zp = os.path.splitext(ut)[0] + "_meresi_vazlat_dxf.zip"
ell(os.path.isfile(pdf) and os.path.getsize(pdf) > 2000, "PDF a GML mellett")
ell(megnyitott and megnyitott[-1][0] == pdf, "a kész PDF megnyílik (CAD nem)")
ell({k: v.get() for k, v in L.rl.reteg.items()} == elotte, "a rétegállapot visszaállt")
ell(os.path.isfile(zp), "zippelt DXF a GML mellett")
with zipfile.ZipFile(zp) as z:
    nevek = z.namelist()
    ell(nevek == ["minta_meresi_vazlat.dxf"], f"a ZIP-ben egy DXF: {nevek}")
    d = os.path.join(TMP, "ki")
    z.extractall(d)
import ezdxf
doc = ezdxf.readfile(os.path.join(d, nevek[0]))
retegek = {e.dxf.layer for e in doc.modelspace()}
ell("MERT_PONTOK" in retegek, f"a DXF-ben a nem E-ING mért pont is ({len(retegek)} réteg)")
ell(len(doc.modelspace()) > 20, f"a DXF-ben a vázlat rajza ({len(doc.modelspace())} elem)")
uzenetek.clear()
L.ut = None
L.a = None
ell(L.meresi_vazlat() is None and uzenetek and "nyisd meg" in uzenetek[-1],
    "megnyitott állomány nélkül: útmutatás, nem készül semmi")
app.destroy()
print("HIBÁS LÉPÉSEK:", ", ".join(hibak) if hibak else "nincs")
sys.exit(1 if hibak else 0)
