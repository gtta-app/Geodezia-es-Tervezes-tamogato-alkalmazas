# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""E-ING fül a felületen: próbaállomány, kijelölés kattintással, vágóvonal rajzolása, felosztás, ellenőrzés,
visszavonás, pontszámos bevitel."""
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import os, sys, time
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, PROJ); os.environ["EZDXF_DISABLE_C_EXT"] = "1"
import bemeres_app as A
from eing import allomany as EA, minta as M

hibak = []


def ell(felt, szoveg):
    print(("ok   " if felt else "HIBA ") + szoveg)
    if not felt:
        hibak.append(szoveg)


app = A.App()
app.geometry("1400x860+20+10")


def pump(s):
    t = time.time()
    while time.time() - t < s:
        app.update()
        time.sleep(0.02)


pump(1)
app.folap.select(8)
pump(0.4)
L = app.eing
ell(app.folap.cim.cget("text") == "E-ING változás", "a 8. lap az E-ING változás")
ell(app.folap._menu_rend().index(8) == 2, "a kezdőlapon a Geodéziai számítások után áll")
ell(app.folap.modul.winfo_ismapped() and not app.folap.kezdo.winfo_ismapped(), "a modul az egész ablakot kitölti")
ut = os.path.join(os.environ.get("TEMP", "."), "t_eing_gui_minta.gml")
M.keszit(ut)
L.megnyit(ut)
pump(0.4)
ell(L.a is not None and len(L.kijelolt) == 2, "megnyitás; az adatszolgáltatás tárgya (102, 103) kijelölve")
L.kijelolt = []
x, y = L._kep(553030.0, 186010.0)
L.vaszon.event_generate("<ButtonPress-1>", x=int(x), y=int(y))
L.vaszon.event_generate("<ButtonRelease-1>", x=int(x), y=int(y))
pump(0.2)
ell([o.get("HRSZ") for o in L.kijelolt] == ["102"], "kijelölés kattintással")
L.rl.inditas("vonal")
for e, n in ((553030.0, 185998.0), (553030.0, 186052.0)):
    x, y = L._kep(e, n)
    L.vaszon.event_generate("<Motion>", x=int(x), y=int(y))
    L.vaszon.event_generate("<ButtonPress-1>", x=int(x), y=int(y))
    L.vaszon.event_generate("<ButtonRelease-1>", x=int(x), y=int(y))
    pump(0.6)                                    # ne legyen dupla kattintás
L.rl.enter()
pump(0.2)
ell(len(L.vonalak) == 1 and len(L.vonalak[0]) == 2, "vágóvonal rajzolása")
L.vegrehajt()
pump(0.4)
ell(L.a.foldreszlet("102/1") is not None and L.a.foldreszlet("102") is None, "felosztás a felületről")
ell(len(L.vlista.get_children()) >= 8, f"változáslista ({len(L.vlista.get_children())} sor)")
ell(any("Épület a telekhatáron" in str(L.hlista.item(i)["values"]) for i in L.hlista.get_children()), "ellenőrzés lefutott")
L.visszavonas()
pump(0.3)
ell(L.a.foldreszlet("102") is not None and not L.a.valtozasok()["torolt"], "visszavonás")
# pontszámos bevitel: a részletpontok számai
rp = {o.geometria: o.get("PONTSZAM") for o in L.a.tipusu("RESZLETPONTOK")}
p1, p2 = rp[(553020.0, 186020.0)], rp[(553040.0, 186020.0)]
L.vonalak = [[]]
L.psz_v.set(f"{p1} {p2}")
L.pontszamok()
ell(L.vonalak[0] == [(553020.0, 186020.0), (553040.0, 186020.0)], "pontszámos bevitel")
L.tipus.set("Művelési ág, minőségi osztály változása")
L._tipus_valt()
L.kijelolt = [L.a.foldreszlet("103")]
from eing import cad as CAD
L.rl.hozzaad(CAD.vonal([(553040.0, 186000.0), (553065.0, 186000.0), (553065.0, 186010.0), (553040.0, 186010.0)], zart=True))
L.vegrehajt()
pump(0.3)
ell(len(L.a.hozzatartozok(L.a.foldreszlet("103"), "ALRESZLETEK")) == 2, "művelési ág változás a felületről")
app.destroy()
print("MINDEN OK" if not hibak else "VAN HIBA")
