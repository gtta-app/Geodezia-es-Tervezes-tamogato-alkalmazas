# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Vezetékjog: sáv a nyomvonal körül, érintett földrészletek és igénylési CSV, szolgalmi jogi terület
földrészletenként (töréspontokban részletpont, hibátlan ellenőrzés és séma), áttekintő állomány több
adatszolgáltatásból, szétosztás földrészletenként a saját adatszolgáltatásra, a felület (szalag, ablak, üzenetek)."""
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import os, sys, tempfile, time
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, PROJ); os.environ["EZDXF_DISABLE_C_EXT"] = "1"
from tkinter import messagebox
uzenetek = []
for _n in ("showinfo", "showwarning", "showerror"):
    setattr(messagebox, _n, lambda cim=None, szoveg=None, *a, **k: uzenetek.append(szoveg or ""))
from eing import allomany as EA, cad as C, ellenor as EC, ikonok as IK, minta as M, rajzlap as RL, valtozas as V, \
    vezetekjog as VJ

hibak = []
TMP = tempfile.mkdtemp(prefix="t_eing_vezetekjog_")
E0, N0 = 553000.0, 186000.0
NYV = [(E0 - 5, N0 + 40), (E0 + 70, N0 + 40), (E0 + 70, N0 + 70)]


def ell(felt, szoveg):
    print(("ok   " if felt else "HIBA ") + szoveg)
    if not felt:
        hibak.append(szoveg)


def hibai(a):
    return [x for x in EC.ellenoriz(a) if x.szint == "hiba"]


# ---- sáv
s = VJ.sav([(0, 0), (100, 0)], 1.0, 2.0)
ell(abs(s.area - 300) < 0.01 and abs(s.bounds[1] + 2) < 1e-6 and abs(s.bounds[3] - 1) < 1e-6,
    f"aszimmetrikus sáv: balra 1 m, jobbra 2 m, 300 m² ({s.area:.1f})")
try:
    VJ.sav([(0, 0), (1, 0)], 0)
    ell(False, "nulla szélesség: hiba")
except ValueError as e:
    ell("Megoldás:" in str(e), "nulla szélesség: Probléma + Megoldás")

# ---- érintettség, CSV
ut = os.path.join(TMP, "minta.gml")
M.keszit(ut)
a = EA.Allomany.megnyit(ut)
s = VJ.sav(NYV, 1.0)
er = VJ.erintett(a, s)
ell([f.get("HRSZ") for f, _, _ in er] == ["101", "102", "103", "104", "105"], "érintett földrészletek hrsz-sorrendben")
csv_ut = os.path.join(TMP, "i.csv")
n = VJ.csv_igenyles(er + er[:1], csv_ut)
sorok = open(csv_ut, encoding="utf-8").read().splitlines()
ell(n == 5 and sorok[0] == "Település;Fekvés;Hrsz" and sorok[1] == "Szentgál;Belterület;101",
    f"igénylési CSV (ismétlés nélkül): {sorok[:2]}")

# ---- szolgalmi jogi terület
sz = V.Szerkeszto(a)
uj = VJ.letrehoz(sz, s, "v")
ell(len(uj) == 5 and all(o.get("OBJ_FELS") == "BH01" and o.szam("RETEG_ID") == 22 for o in uj),
    "földrészletenként egy szolgalmi jogi terület (BH01, 22. réteg)")
ok_ter = all(abs(o.szam("JOGI_TERULET") - t) < 1 for o, (_, _, t) in zip(uj, er))
ell(ok_ter and all(o.get("FRSZ_ID") == f.geobj_id for o, (f, _, _) in zip(uj, er)),
    "JOGI_TERULET a metszet területe, FRSZ_ID a földrészletre mutat")
ell(not hibai(a), f"ellenőrzés hibátlan ({[x.uzenet[:60] for x in hibai(a)][:2]})")
ell(not a.ellenoriz_semat(), "a változási állomány séma szerint érvényes")
ell(sum(1 for o in a.tipusu("RESZLETPONTOK") if a.allapot(o) == "uj") >= 10, "a töréspontokban új részletpontok")
try:
    VJ.letrehoz(sz, VJ.sav([(E0 - 900, N0 - 900), (E0 - 800, N0 - 900)], 1.0))
    ell(False, "a területen kívüli sáv: hiba")
except ValueError as e:
    ell("Megoldás:" in str(e), "a területen kívüli sáv: Probléma + Megoldás")

# ---- áttekintő két adatszolgáltatásból, szétosztás a saját adatszolgáltatásra
ua, ub = os.path.join(TMP, "a.gml"), os.path.join(TMP, "b.gml")
for u, ki_ in ((ua, ("101",)), (ub, ("104", "105"))):
    x = EA.Allomany.megnyit(ut)
    for h in ki_:
        f_ = x.foldreszlet(h)
        for o_ in x.hozzatartozok(f_, *{o_.tipus for o_ in x.objektumok} - {"FOLDRESZLETEK"}):
            x.torol(o_)
        x.torol(f_)
    x.ment(u)
at, forras, ossz = VJ.attekinto([ua, ub])
ell(sorted(f.get("HRSZ") for f in at.tipusu("FOLDRESZLETEK")) == ["101", "102", "103", "104", "105"]
    and not at.valtozasok()["uj"], f"áttekintő: minden földrészlet egyszer, változás nélkül ({ossz['egysegek']} egység)")
f101 = at.foldreszlet("101").geobj_id
f105 = at.foldreszlet("105").geobj_id
ell(EA.Allomany.bajtokbol(forras[f101]).foldreszlet("101") is not None
    and EA.Allomany.bajtokbol(forras[f105]).foldreszlet("101") is None,
    "a földrészletek eredeti adatszolgáltatása megvan")
sz2 = V.Szerkeszto(at)
VJ.letrehoz(sz2, s)
ki = VJ.szetosztas(at, os.path.join(TMP, "ki"), "vj", forras)
ell([h for h, _, _ in ki] == ["101", "102", "103", "104", "105"], "szétosztás: öt változási állomány")
jo = True
for h, u, _ in ki:
    b = EA.Allomany.megnyit(u)
    sj = VJ.uj_szolgalmi(b)
    jo &= len(sj) == 1 and sj[0].get("HRSZ") == h and not hibai(b) and not b.ellenoriz_semat()
    jo &= not [o for o in b.valtozasok()["uj"] if o.tipus not in ("SZOLGALMI_JOG_TERULET", "RESZLETPONTOK")]
ell(jo, "minden állományban csak a saját szolgalmi területe és pontjai; hibátlan, séma szerint érvényes")
b101 = EA.Allomany.megnyit(ki[0][1])
ell(b101.foldreszlet("105") is None and b101.foldreszlet("102") is not None,
    "a 101-es a saját adatszolgáltatására épül (a 105 abban nincs)")
try:
    sz2.felosztas(at.foldreszlet("103"), [[(E0 + 55, N0 - 1), (E0 + 55, N0 + 51)]])
    ell(False, "vezetékjog mellé telekalakítás: hiba")
except ValueError as e:
    ell("Vezetékjog" in str(e), f"vezetékjog mellé telekalakítás nem kerül (egy állomány – egy típus): {e}")
sz3 = V.Szerkeszto(at)
sz3.epulet_uj([[(E0 + 60, N0 + 5), (E0 + 64, N0 + 5), (E0 + 64, N0 + 9), (E0 + 60, N0 + 9)]])
try:
    VJ.szetosztas(at, os.path.join(TMP, "ki2"), "vj", forras)
    ell(False, "más változás mellett: hiba")
except ValueError as e:
    ell("Megoldás:" in str(e), "más változás mellett a szétosztás: Probléma + Megoldás")

# ---- szalag és felület
gombok = [k for _, g in dict(RL.SZALAG_CSOPORTOK)["E-ING objektumok"] for k, _, _ in g]
ell({"@vj_attekinto", "@vezetekjog", "@vj_szetoszt"} <= set(gombok) and
    {"@vj_attekinto", "@vezetekjog", "@vj_szetoszt"} <= set(IK.nevek()), "Vezetékjog csoport a szalagon, ikonokkal")
try:
    import eing_app as APP
except ImportError:
    import bemeres_app as APP
app = APP.App()


def pump(sec):
    t = time.time()
    while time.time() - t < sec:
        app.update()
        time.sleep(0.02)


L = app.eing
if hasattr(app, "folap"):
    app.folap.select(8)
pump(0.4)
r = L.vj_attekinto([ua, ub])
pump(0.2)
for w in app.winfo_children():
    if w.winfo_class() == "Toplevel":
        w.destroy()
ell(r and L.a is not None and len(L.a.tipusu("FOLDRESZLETEK")) == 5 and L._vj_forras, "áttekintő betöltve a felületre")
uzenetek.clear()
L.rl.kij = set()
L.vezetekjog_ablak()
ell(uzenetek and uzenetek[-1].startswith("Probléma:") and "nyomvonal" in uzenetek[-1],
    "kijelölt nyomvonal nélkül: Probléma + Megoldás")
e = C.vonal(NYV)
L.rl.ent.append(e)
L.rl.kij = {e["id"]}
L.rl.inditas("@vezetekjog")
pump(0.2)
csv_, letrehoz = L._vj_muv
bal, jobb, fel = L._vj_valtozok
bal.set("abc")
uzenetek.clear()
csv_()
ell(uzenetek and uzenetek[-1].startswith("Probléma:") and "nem szám" in uzenetek[-1], "hibás szélesség: Probléma + Megoldás")
bal.set("1,0")
cu = csv_()
ell(cu and os.path.isfile(cu) and len(open(cu, encoding="utf-8").read().splitlines()) == 6, "CSV a felületről")
r = letrehoz()
ell(r and len(VJ.uj_szolgalmi(L.a)) == 5, "szolgalmi jogi terület a felületről")
mappa = os.path.join(TMP, "ki_felulet")
uzenetek.clear()
ki = L.vj_szetosztas(mappa)
ell(ki and len(ki) == 5 and len(os.listdir(mappa)) == 5 and uzenetek, "szétosztás a felületről: 5 állomány, összesítő")
app.destroy()
print("HIBÁS LÉPÉSEK:", ", ".join(hibak) if hibak else "nincs")
sys.exit(1 if hibak else 0)
