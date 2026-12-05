# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Pontok és méretek: azonosítási tábla (új ↔ mért pontszám), az új pontok átszámozása (a kapott pontok nem
változnak), pontkódolás a szerep szerint, méretfajták (térképi, mért, átvett, kitűzési), a pontszámok ütközésmentes
elhelyezése, a koordinátajegyzék mért pontszámmal és címkoordinátákkal, és a Pontok és méretek szalagfül."""
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import os, sys, tempfile, time
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, PROJ); os.environ["EZDXF_DISABLE_C_EXT"] = "1"
from tkinter import messagebox
uzenetek = []
for _n in ("showinfo", "showwarning", "showerror"):
    setattr(messagebox, _n, lambda cim=None, szoveg=None, *a, **k: uzenetek.append(szoveg or ""))
from eing import allomany as EA, cad as C, ellenor as EC, ikonok as IK, minta as M, pontok as PO, rajzlap as RL, \
    valtozas as V, vazrajz as VZ

hibak = []
TMP = tempfile.mkdtemp(prefix="t_eing_pontok_")
E0, N0 = 553000.0, 186000.0


def ell(felt, szoveg):
    print(("ok   " if felt else "HIBA ") + szoveg)
    if not felt:
        hibak.append(szoveg)


# ---- feliratelhelyezés: sűrű pontok, a feliratok nem fedik egymást
import random
random.seed(7)
cimkek = [(random.uniform(0, 40), random.uniform(0, 30), 4.0, 1.5) for _ in range(60)]


def atfedes(dobozok):
    return sum(1 for i in range(len(dobozok)) for j in range(i)
               if min(dobozok[i][2], dobozok[j][2]) - max(dobozok[i][0], dobozok[j][0]) > 1e-6
               and min(dobozok[i][3], dobozok[j][3]) - max(dobozok[i][1], dobozok[j][1]) > 1e-6)


helyek = PO.felirat_helyek(cimkek, r=0.3)
auto = atfedes([(cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2) for (cx, cy), (_, _, w, h) in zip(helyek, cimkek)])
fix = atfedes([(x + 0.3, y + 0.3, x + 0.3 + w, y + 0.3 + h) for x, y, w, h in cimkek])
ell(len(helyek) == 60 and auto < fix / 3, f"felirat: 60 véletlen pont, átfedő feliratpár {fix} helyett {auto}")
# egy vonal mellett a felirat a vonal másik oldalára kerül
(h1,) = PO.felirat_helyek([(0, 0, 3, 1)], [((-10, 0.8), (10, 0.8))], r=0.3)
ell(h1[1] < 0, f"felirat: a jobb felső helyen vonal van → alá kerül ({h1[0]:.1f}, {h1[1]:.1f})")

# ---- minta + felosztás: új pontok
ut = os.path.join(TMP, "minta.gml")
M.keszit(ut)
a = EA.Allomany.megnyit(ut)
sz = V.Szerkeszto(a)
kapott = {id(o): o.get("PONTSZAM") for o in a.tipusu("RESZLETPONTOK")}
sz.felosztas(a.foldreszlet("102"), [[(E0 + 30, N0 - 1), (E0 + 30, N0 + 51)]])
uj = PO.uj_pontok(a)
ell(len(uj) >= 2, f"felosztás után {len(uj)} új részletpont")
mert = {"501": (uj[0].geometria[0] + 0.004, uj[0].geometria[1]), "KER7": (uj[1].geometria[0], uj[1].geometria[1] - 0.006),
        "999": (E0 - 500, N0 - 500)}
az = PO.azonositas(a, mert)
ell(sorted(x["mert"] for x in az if x["mert"]) == ["501", "KER7"] and sum(1 for x in az if not x["mert"]) == len(uj) - 2,
    "azonosítás: két mért pont 2 cm-en belül, a többi szerkesztett")

# ---- átszámozás
lista = PO.atszamoz(a, 1, "eszak", mert, mert_pontszam=True)
ujszam = {o.get("PONTSZAM") for o in uj}
kapott_most = {id(o): o.get("PONTSZAM") for o in a.tipusu("RESZLETPONTOK") if id(o) in kapott}
ell(kapott_most == kapott, "átszámozás: a kapott pontok pontszáma nem változott")
ell(uj[0].get("PONTSZAM") == "501", "átszámozás: a mért pont a (szám) mért pontszámát kapta")
osszes = [o.get("PONTSZAM") for o in a.tipusu("RESZLETPONTOK")]
ell(len(osszes) == len(set(osszes)), "átszámozás: minden pontszám egyedi")
ell(all(x[2] in (None, "501", "KER7") for x in lista) and len(lista) == len(uj), "átszámozás: napló (régi, új, mért)")
ell(not [x for x in EC.ellenoriz(a) if x.kod in ("PONTSZAM", "SEMA") and x.szint == "hiba"],
    "átszámozás után nincs pontszám- vagy sémahiba")

# ---- pontkódolás
jav = PO.kod_javaslat(a)
ell(set(jav) == {k for k, _ in PO.SZEREPEK} and all(isinstance(v, tuple) and len(v) == 2 for v in jav.values()),
    f"pontkód-javaslat szerepenként ({jav.get('hatar')})")
szab = {"hatar": ("AC02", "4215"), "epulet": ("AC03", "4236"), "kozos": ("AC02", "4115"), "egyeb": ("AC07", "4496")}
n = PO.pontkodolas(a, szab)
szr = PO.szerepek(a, uj)
ell(n >= 1 and all(o.get("PONTKOD") == szab[szr[id(o)]][1] and o.get("OBJ_FELS") == szab[szr[id(o)]][0] for o in uj),
    f"pontkódolás: {n} új pont kódja a szerepe szerint")
ell(not [x for x in EC.ellenoriz(a) if x.kod == "SEMA" and x.szint == "hiba"], "pontkódolás után sémahiba nincs")
sz.kod_szabaly = szab
sz.epulet_uj([[(E0 + 5, N0 + 5), (E0 + 5, N0 + 12), (E0 + 12, N0 + 12), (E0 + 12, N0 + 5)]])
ep_pontok = [o for o in PO.uj_pontok(a) if abs(o.geometria[0] - (E0 + 5)) < 0.01 and abs(o.geometria[1] - (N0 + 5)) < 0.01]
ell(ep_pontok and ep_pontok[0].get("PONTKOD") == "4236", "beállított szabálynál az új épületpont magától kódolódik")

# ---- méretfajták
m1 = C.meret((0, 0), (12.345, 0), 2)
m2 = C.meret((0, 0), (12.345, 0), 2, fajta="mert", ertek=12.30)
m3 = C.meret((0, 0), (5, 0), 2, fajta="atvett")
m4 = C.meret((0, 0), (5, 0), 2, fajta="kituzesi")
regi = {"t": "meret", "reteg": "MERET", "p1": (0, 0), "p2": (3, 4), "d": 1}
ell(C.meret_szoveg(m1) == "12.35" and m1["reteg"] == "MERET", "térképi méret: 12.35, MERET réteg")
ell(C.meret_szoveg(m2) == "12.30" and m2["reteg"] == "MERET_MERT", "mért méret: a megadott érték, MERET_MERT réteg")
ell(C.meret_szoveg(m3) == "5.00" and m3["reteg"] == "MERET_ATVETT" and m4["reteg"] == "MERET_KITUZESI",
    "átvett és kitűzési méret saját réteggel")
st = {k: (C.meret_stilus(m)["dolt"], C.meret_stilus(m)["alahuz"]) for k, m in
      (("t", m1), ("m", m2), ("a", m3), ("k", m4), ("r", regi))}
ell(st == {"t": (False, False), "m": (True, True), "a": (True, False), "k": (False, True), "r": (False, False)},
    f"11. melléklet: számított álló, mért dőlt aláhúzott, átvett dőlt, kitűzési aláhúzott ({st})")
ell(C.meret_szoveg(regi) == "5.00", "a korábbi (fajta nélküli) méret felirata nem változik")
C.MERET_FORMA["terkepi"] = "{} m"
ell(C.meret_szoveg(m1) == "12.35 m", "a formátum átírható")
C.MERET_FORMA.update({k: v[2] for k, v in C.MERET_FAJTAK.items()})

# ---- koordinátajegyzék: mért pontszám, címkoordináta
from eing import geom as GE
_rp = GE.poligon(a.foldreszlet("103").geometria).representative_point()
sz.cimkoord_uj((_rp.x + 0.3, _rp.y + 0.3))
xl = os.path.join(TMP, "kj.xlsx")
VZ.koordinatajegyzek_xlsx(a, xl, mert=mert)
from openpyxl import load_workbook
ws = load_workbook(xl).active
sorok = [[c.value for c in r] for r in ws.iter_rows()]
ell(any(r[:2] == ["501", "501"] for r in sorok) and any(r[1] == "KER7" for r in sorok),
    "koordinátajegyzék: mért pontszám oszlop")
ell(any(str(r[0]).startswith("Új címkoordináták") for r in sorok)
    and any(isinstance(r[2], int) for r in sorok[[str(x[0]).startswith("Új címk") for x in sorok].index(True) + 2:]),
    "koordinátajegyzék: új címkoordináták méter élességgel")

# ---- szalag és felület
ikonok = set(IK.nevek())
fulek = dict(RL.SZALAG_CSOPORTOK)
gombok = [k for _, g in fulek.get("Pontok és méretek", ()) for k, _, _ in g]
ell({"@mert_be", "@azonositas", "@atszamoz", "@pontkod", "meret", "meret_mert", "meret_atvett", "meret_kit", "@hatarok",
     "@ortogonalis", "@meretforma", "@felirat_auto"} <= set(gombok) and all(k in ikonok for k in gombok),
    "Pontok és méretek fül: minden gomb, mindnek ikonja")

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
uzenetek.clear()
L.kulso_pontok = {}
L.azonositas_ablak()
ell(uzenetek and uzenetek[-1].startswith("Probléma:") and "Mért pontok" in uzenetek[-1],
    "azonosítás mért koordinátajegyzék nélkül: Probléma + Megoldás")
uj = PO.uj_pontok(L.a)
L.kulso_pontok = {"77": uj[0].geometria}
L.azonositas_ablak()
pump(0.2)
fa = [w for w in L._azonositas_ablak.winfo_children()[0].winfo_children() if w.winfo_class() == "Treeview"]
ell(fa and len(fa[0].get_children()) == len(uj), "azonosítási tábla ablak: minden új pont egy sor")
L._azonositas_ablak.destroy()

elotte = sorted(o.get("PONTSZAM") for o in PO.uj_pontok(L.a))
L.atszamoz_ablak()
k_, mod_, mert_ = L._atszamoz_valtozok
k_.set("2001")
mert_.set(True)
L._atszamoz_ok()
ell(uj[0].get("PONTSZAM") == "77" and all(o.get("PONTSZAM") == "77" or int(o.get("PONTSZAM")) >= 2001 for o in uj),
    "átszámozás ablakból (2001-től, a mért 77 megmarad)")
L.visszavonas()
ell(sorted(o.get("PONTSZAM") for o in PO.uj_pontok(L.a)) == elotte, "az átszámozás visszavonható")

L.pontkod_ablak()
L._pontkod_valtozok["hatar"][1].set("4215")
L._pontkod_ok()
ell(all(o.get("PONTKOD") == "4215" for o, s in ((o, PO.szerepek(L.a, [o])[id(o)]) for o in PO.uj_pontok(L.a))
        if s == "hatar"), "pontkódolás ablakból")

L.meretforma_ablak()
L._meretforma_valtozok["mert"].set("{} m")
L._meretforma_ok()
ell(C.MERET_FORMA["mert"] == "{} m" and L._eing_all()["meret_forma"]["mert"] == "{} m", "méretformátum mentve")
C.MERET_FORMA.update({k: v[2] for k, v in C.MERET_FAJTAK.items()})
L._eing_all().pop("meret_forma", None)

# mért méret a parancssorból: két pont, méretvonal, érték
L.rl.inditas("meret_mert")
L.rl.pa.pont((E0, N0))
L.rl.pa.pont((E0 + 10, N0))
L.rl.pa.pont((E0 + 5, N0 - 2))
ell(L.rl.pa is not None and L.rl.pa.szamot_var(), "mért méret: az értéket kéri")
L.rl.pa.szam(10.03)
e = L.rl.ent[-1]
ell(e["t"] == "meret" and e.get("fajta") == "mert" and e.get("ertek") == 10.03 and e["reteg"] == "MERET_MERT",
    "mért méret a rajzon (10.03, MERET_MERT)")

# automatikus felirat a képernyőn (közelítve) és a nyomtatásban
L.rl.nezet = (E0 + 30, N0 + 25, 12.0) if len(L.rl.nezet) == 3 else L.rl.nezet
L.rl.rajzol()
pump(0.3)
ell(L.rl.felirat_auto.get(), "auto-felirat alapból bekapcsolva")
from eing import rajz_nyomtat as RN
pdf = os.path.join(TMP, "p.pdf")
RN.nyomtat(L, pdf, "A4 fekvő 1:500")
ell(os.path.getsize(pdf) > 1000, "nyomtatás auto-felirattal")
L.felirat_auto_valt()
ell(not L.rl.felirat_auto.get(), "auto-felirat kikapcsolható")
L.felirat_auto_valt()
app.destroy()
print("HIBÁS LÉPÉSEK:", ", ".join(hibak) if hibak else "nincs")
sys.exit(1 if hibak else 0)
