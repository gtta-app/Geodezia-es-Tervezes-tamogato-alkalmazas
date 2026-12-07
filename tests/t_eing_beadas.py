# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Beadási csomag és kitűzési dokumentáció: koordinátajegyzék és műszaki leírás PDF-ben, a csomag minden fájlja egy
mappában (GML séma szerint érvényes, mérési vázlat zippelt DXF-fel, méretellenőrzés), változás nélkül nincs GML;
kitűzendő pontok, kitűzési méretek, CSV, vázlat, jegyzőkönyv; szalaggombok. CAD-programot és PDF-olvasót nem indít."""
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import os, sys, tempfile, time, zipfile
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, PROJ); os.environ["EZDXF_DISABLE_C_EXT"] = "1"
from tkinter import messagebox
uzenetek = []
for _n in ("showinfo", "showwarning", "showerror"):
    setattr(messagebox, _n, lambda cim=None, szoveg=None, *a, **k: uzenetek.append(szoveg or ""))
messagebox.askyesno = lambda *a, **k: True
megnyitott = []
os.startfile = lambda *a, **k: megnyitott.append(a)
import urlap


class _Urlap:
    def __init__(self, szulo, cim, mezok, *a, **k):
        kitolt = {"keszito": "Teszt Kft.", "keszito_szemely": "Teszt Elek", "igazolvany": "123", "munkaszam": "M-7/2026",
                  "iktatoszam": "999/2026", "hely": "Szentgál", "meres_modszer": "GNSS RTK", "muszer": "teszt vevő"}
        kitolt.update(_Urlap.extra)
        self.eredmeny = {m[1]: kitolt.get(m[1], m[3][0] if m[0] == "valaszt" else m[3]) for m in mezok}


_Urlap.extra = {}
urlap.Urlap = _Urlap
from eing import allomany as EA, beadas as BE, ikonok as IK, minta as M, pontok as PO, rajzlap as RL, valtozas as V

hibak = []
TMP = tempfile.mkdtemp(prefix="t_eing_beadas_")
E0, N0 = 553000.0, 186000.0


def ell(felt, szoveg):
    print(("ok   " if felt else "HIBA ") + szoveg)
    if not felt:
        hibak.append(szoveg)


try:
    import fitz
except Exception:
    fitz = None


def pdf_szoveg(u):
    if fitz is None:
        return None
    with fitz.open(u) as d:
        return "".join(p.get_text() for p in d)


# ---- modul
ut = os.path.join(TMP, "minta.gml")
M.keszit(ut)
a = EA.Allomany.megnyit(ut)
sz = V.Szerkeszto(a)
sz.felosztas(a.foldreszlet("102"), [[(E0 + 30, N0 - 1), (E0 + 30, N0 + 51)]])
uj = PO.uj_pontok(a)
mert = {"501": uj[0].geometria}
d = BE.koord_adatok(a, mert)
ell(len(d["uj"]) == len(uj) and any(m == "501" for *_, m in d["uj"]), "koordinátajegyzék adatai (mért pontszámmal)")
kj = os.path.join(TMP, "k.pdf")
BE.koordinatajegyzek_pdf(a, kj, mert, {"munkaszam": "M-1"})
t = pdf_szoveg(kj)
ell(os.path.getsize(kj) > 1000 and (t is None or ("KOORDINÁTAJEGYZÉK" in t and "501" in t and "M-1" in t)),
    "koordinátajegyzék PDF")
ml = os.path.join(TMP, "m.pdf")
BE.muszaki_leiras_pdf(a, ml, {"valtozas": "Telekfelosztás", "meres_modszer": "GNSS RTK"}, mert, (0, 2))
t = pdf_szoveg(ml)
ell(os.path.getsize(ml) > 1000 and (t is None or ("MŰSZAKI LEÍRÁS" in t and "Telekfelosztás" in t and "GNSS RTK" in t
                                                   and "0 hiba, 2 figyelmeztetés" in t)), "műszaki leírás PDF")
kp = BE.kituzendo_pontok(a)
ell(kp and len(kp) <= len(uj), f"kitűzendő pontok: {len(kp)} új határpont")
mer = BE.kituzesi_meretek(a)
ujk = {(round(g[0], 2), round(g[1], 2)) for _, g, _ in kp}
ell(mer and all(e["fajta"] == "kituzesi" and ((round(e["p1"][0], 2), round(e["p1"][1], 2)) in ujk or
                                              (round(e["p2"][0], 2), round(e["p2"][1], 2)) in ujk) for e in mer),
    f"kitűzési méretek az új pontokhoz ({len(mer)} db)")
cs = BE.kituzes_csv(kp, os.path.join(TMP, "p.csv"))
sorok = open(cs, encoding="utf-8").read().splitlines()
ell(sorok[0] == "Pontszám;Y;X;Kód" and len(sorok) == len(kp) + 1, "kitűzendő pontok CSV")

# ---- szalag
gombok = [k for _, g in dict(RL.SZALAG_CSOPORTOK)["Ellenőrzés"] for k, _, _ in g]
ell({"@beadas", "@kituzes"} <= set(gombok) and {"@beadas", "@kituzes"} <= set(IK.nevek()),
    "Ellenőrzés › Kimenet: Beadási csomag és Kitűzés gomb ikonnal")

# ---- felület
try:
    import eing_app as APP
except ImportError:
    import bemeres_app as APP
app = APP.App()


def pump(sec):
    tt = time.time()
    while time.time() - tt < sec:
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
# változás nélkül: nincs GML, nincs vázrajz, megjegyzés; kitűzés: Probléma + Megoldás
uzenetek.clear()
r = L.beadasi_csomag(os.path.join(TMP, "ures"), megnyit=False)
ell(r and not any(u.endswith(".gml") for _, u in r[0]) and any("GML" in m for m in r[1])
    and uzenetek and uzenetek[-1].startswith("Probléma:"), "változás nélkül: nincs GML, a csomag szól")
uzenetek.clear()
ell(L.kituzesi_dok(megnyit=False) is None and uzenetek and uzenetek[-1].startswith("Probléma:")
    and "Megoldás:" in uzenetek[-1], "kitűzés változás nélkül: Probléma + Megoldás")
L.sz.felosztas(L.a.foldreszlet("102"), [[(E0 + 30, N0 - 1), (E0 + 30, N0 + 51)]])
L._frissit()
L.kulso_pontok = {"501": PO.uj_pontok(L.a)[0].geometria, "KER1": (E0 + 31.5, N0 + 20.0)}
mappa = os.path.join(TMP, "beadas")
megnyitott.clear()
r = L.beadasi_csomag(mappa, megnyit=False)
ki, megj, mb = r
nevek = sorted(os.path.basename(u) for _, u in ki)
ell(nevek == sorted(["minta_valtozas.gml", "minta_vazrajz.pdf", "minta_meresi_vazlat.pdf", "minta_meresi_vazlat_dxf.zip",
                     "minta_koordinatajegyzek.pdf", "minta_muszaki_leiras.pdf"]), f"a csomag fájljai: {nevek}")
ell(all(os.path.isfile(u) and os.path.dirname(u) == mappa for _, u in ki) and 0 < mb < BE.MAX_MB and not megj,
    f"minden fájl a mappában, {mb:.2f} MB, megjegyzés nélkül")
g = EA.Allomany.megnyit(os.path.join(mappa, "minta_valtozas.gml"))
ell(not g.ellenoriz_semat() and len(PO.uj_pontok(g)) == len(PO.uj_pontok(L.a)), "a csomag GML-je séma szerint érvényes")
with zipfile.ZipFile(os.path.join(mappa, "minta_meresi_vazlat_dxf.zip")) as z:
    ell(z.namelist() == ["minta_meresi_vazlat.dxf"], "mérési vázlat zippelt DXF-fel")
t = pdf_szoveg(os.path.join(mappa, "minta_muszaki_leiras.pdf"))
ell(t is None or ("M-7/2026" in t and "Teszt Elek" in t and "GNSS RTK" in t), "a műszaki leírásban az űrlap adatai")
ell(L._eing_all().get("meres_modszer") == "GNSS RTK" and L._munkaadat().get("munkaszam") == "M-7/2026",
    "a mérési módszer és a munkaszám megjegyezve")
ell(BE.DARABOK_CIM in L.naplo.get("1.0", "end") and "módosított" in L.naplo.get("1.0", "end").split(BE.DARABOK_CIM)[-1],
    "a naplóban a változó objektumok fajtánként (tájékoztató a díjhoz)")
ell(L._munkaadat().get("regi_zaradek") is False, "régi záradék jelölő: alapból nincs bejelölve")
_Urlap.extra = {"regi_zaradek": True}
uzenetek.clear()
r2 = L.beadasi_csomag(os.path.join(TMP, "beadas_regi"), megnyit=False)
_Urlap.extra = {}
ell(r2 and BE.REGI_ZARADEK_FIGYELMEZTETES in r2[1] and L._munkaadat().get("regi_zaradek") is True,
    "régi rendszerben záradékolt vázrajz: figyelmeztetés az újrazáradékolás módjáról, a jelölő megjegyezve")
ell(not megnyitott, "megnyit=False: semmi nem nyílik meg")
r = L.kituzesi_dok(megnyit=False)
alap = os.path.splitext(ut)[0]
ell(r and all(os.path.isfile(alap + s) for s in ("_kituzes_pontok.csv", "_kituzesi_vazlat.pdf",
                                                  "_kituzesi_jegyzokonyv.pdf")), "kitűzési dokumentáció: CSV, vázlat, jegyzőkönyv")
ell(not [e for e in L.rl.ent if e.get("fajta") == "kituzesi"], "a kitűzési méretek nem maradnak a rajzon")
t = pdf_szoveg(alap + "_kituzesi_vazlat.pdf")
ell(t is None or "KITŰZÉSI VÁZLAT" in t, "kitűzési vázlat címe")
t = pdf_szoveg(alap + "_kituzesi_jegyzokonyv.pdf")
ell(t is None or ("KITŰZÉSI JEGYZŐKÖNYV" in t and "Jelen voltak" in t and str(BE.kituzendo_pontok(L.a)[0][0]) in t),
    "kitűzési jegyzőkönyv a pontokkal és a kitöltendő rovatokkal")
# majdnem egyenes töréspont: dupla kattintás a hibasoron → vetítés (Igen) vagy törlés (Nem)
from eing import ellenor as EC
for valasz, nev in ((True, "vetítés"), (False, "törlés")):
    L.sz.torespont_beszur((E0 + 30, N0 + 25))          # a felosztás új határán (az új földrészletek finomodnak)
    L.sz.torespont_mozgat((E0 + 30, N0 + 25), (E0 + 30.01, N0 + 25))
    L.ellenoriz(csendes=True)
    sor = [i for i, x in enumerate(L._rendezett) if x.kod == "EGYENES"]
    messagebox.askyesnocancel = lambda *a, _v=valasz, **k: _v
    if sor:
        L.hlista.selection_set(str(sor[0]))
        L._hiba_javit()
    pump(0.1)
    ell(sor and not [x for x in EC.ellenoriz(L.a, semaval=False) if x.kod == "EGYENES"]
        and (valasz or not any(abs(e - E0 - 30) < 0.02 and abs(n - N0 - 25) < 0.02 for o in L.a.tipusu("FOLDRESZLETEK")
                               for e, n in EC.GE.toresponotok(o.geometria or []))),
        f"majdnem egyenes töréspont javítása dupla kattintással: {nev}")
    if valasz:
        L.sz.torespont_torol((E0 + 30, N0 + 25))
app.destroy()
print("HIBÁS LÉPÉSEK:", ", ".join(hibak) if hibak else "nincs")
sys.exit(1 if hibak else 0)
