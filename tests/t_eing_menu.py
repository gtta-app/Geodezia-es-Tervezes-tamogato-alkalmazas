# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""E-ING: menüsor, munkafolyamat-lépések, rajztípusok, jogi terület mód (ráosztás / községi gyűjtő), területszámítási
tábla, koordinátajegyzék új és megszűnő pontokkal."""
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import os, sys, time
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, PROJ)
os.environ.setdefault("EZDXF_DISABLE_C_EXT", "1")
from tkinter import messagebox
messagebox.askyesno = lambda *a, **k: True
messagebox.showinfo = messagebox.showwarning = messagebox.showerror = lambda *a, **k: None
from eing import allomany as EA, minta as EM, valtozas as EV
import bemeres_app as BA

hibak = []


def ell(felt, szoveg):
    print(("ok   " if felt else "HIBA ") + szoveg)
    if not felt:
        hibak.append(szoveg)


# ---- motor: jogi terület módok
VAGO = [[(553030.4, 185999.0), (553030.4, 186051.0)]]
for mod in ("raosztas", "gyujto"):
    a = EA.Allomany.bajtokbol(EM.keszit())
    s = EV.Szerkeszto(a)
    s.terulet_mod = mod
    regi = a.foldreszlet("102").szam("JOGI_TERULET")
    s.felosztas(a.foldreszlet("102"), VAGO)
    t = s.terulet_tabla
    ujak = [x for x in t if x["hrsz"] != "községi gyűjtő"]
    ell(all(x["V"] == x["E"] + x["J"] for x in t), f"{mod}: V = E + J minden sorban")
    if mod == "raosztas":
        ell(sum(x["V"] for x in ujak) == regi, f"ráosztás: az új területek összege a régi ({regi} m²)")
    else:
        gy = [x for x in t if x["hrsz"] == "községi gyűjtő"]
        ell(sum(x["V"] for x in ujak) + sum(x["V"] for x in gy) == regi and all(x["J"] == 0 for x in ujak),
            f"községi gyűjtő: a földrészletek a számított területet kapják, az eltérés a gyűjtőbe ({gy})")

# ---- felület
app = BA.App()


def pump(s):
    t = time.time()
    while time.time() - t < s:
        app.update()
        time.sleep(0.02)


app.folap.select(8)
pump(0.4)
L = app.eing
ell(list(L._menuk) == ["Fájl", "Szerkesztés", "Nézet", "Terület", "Épület", "Ellenőrzés", "Vázrajz", "E-ING", "Eszközök"],
    f"menüsor ({list(L._menuk)})")
ell(L._lepesek[0].cget("bg") == BA.T.SZ["kiemelo"], "munkafolyamat: üresen az 1. lépés (Megnyitás) aktív")
L.proba()
pump(0.3)
ell(L._lepesek[1].cget("bg") == BA.T.SZ["kiemelo"], "megnyitás után a 2. lépés (Változás) aktív")
L.tipus_valaszt("felosztas")
L.kijelolt = [L.a.foldreszlet("102")]
L.vonalak = VAGO
L.vegrehajt()
pump(0.3)
ell(L._lepesek[3].cget("bg") == BA.T.SZ["kiemelo"], "hibátlan változás után a 4. lépés (Mentés) aktív")
ell(len(L.tlista.get_children()) == 2, "területszámítás tábla: két új földrészlet")
ell(L.nb.tab(0, "text").startswith("Ellenőrzés ("), f"ellenőrzés fül számlálóval ({L.nb.tab(0, 'text')})")
L.rajztipus("vazrajz")
ell(L.rl.reteg["megszuno"].get() and L.rl.reteg["pontszam"].get(), "rajztípus: változási vázrajz")
L.rajztipus("terkep")
ell(not L.rl.reteg["megszuno"].get(), "rajztípus: E-ING térkép")
L.terulet_mod.set("gyujto")
ell(L.sz.terulet_mod == "gyujto", "a jogi terület mód a szerkesztőbe jut")
L.visszavonas()
pump(0.2)
ell(L.sz.terulet_mod == "gyujto" and not L.tlista.get_children(), "visszavonás után a mód marad, a tábla üres")
L.ujra()
pump(0.2)
ell(len(L.tlista.get_children()) == 2, "újra: a tábla visszajön")
from eing import vazrajz as EZ
ut = os.path.join(os.environ.get("TEMP", "."), "t_eing_menu_kj.xlsx")
nu, nm = EZ.koordinatajegyzek_xlsx(L.a, ut, L.sz.terulet_tabla)
from openpyxl import load_workbook
wb = load_workbook(ut)
ell(nu > 0 and wb.sheetnames == ["Koordinátajegyzék", "Területszámítás"], f"koordinátajegyzék: {nu} új, {nm} megszűnő")
L.osztas_ablak()
pump(0.2)
ablakok = [w for w in L.winfo_children() if w.winfo_class() == "Toplevel"]
ell(len(ablakok) == 1, "osztás párbeszédablak")
for w in ablakok:
    w.destroy()
app.folap.kezdolap()
pump(0.2)
ell(app.folap.kezdo.winfo_ismapped() and app.folap.aktiv is None, "vissza a kezdőlapra")
app.destroy()
print("HIBÁS LÉPÉSEK:", ", ".join(hibak) if hibak else "nincs")
