# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Az E-ING rajzlap szalagja: minden gombnak van ikonja és gazdája; az E-ING objektumok fül műveletei
(címkoordináta elhelyezése / áthelyezése / törlése, helyrajzi szám átírása, árva pontok), az új ellenőrzési
szabályok (közeli pontok eltérő pontszámmal, címkoordináta helye) és a hibák Probléma + Megoldás üzenete."""
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import os, sys, time
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, PROJ); os.environ["EZDXF_DISABLE_C_EXT"] = "1"
from tkinter import messagebox, simpledialog
uzenetek = []
for _n in ("showinfo", "showwarning", "showerror"):
    setattr(messagebox, _n, lambda cim=None, szoveg=None, *a, **k: uzenetek.append(szoveg or ""))
messagebox.askyesno = lambda *a, **k: True
try:
    import eing_app as APP
except ImportError:
    import bemeres_app as APP
from eing import ellenor as EC, geom as GE, ikonok as IK, minta as M, rajzlap as RL

hibak = []


def ell(felt, szoveg):
    print(("ok   " if felt else "HIBA ") + szoveg)
    if not felt:
        hibak.append(szoveg)


# ---- szalag: ikon és gazda minden gombhoz
ikonok = set(IK.nevek())
gombok = [k for _, csop in RL.SZALAG_CSOPORTOK for _, g in csop for k, _, _ in g]
ell(all(k in ikonok for k in gombok), f"minden szalaggombnak saját ikonja van ({len(gombok)} gomb)")
ell(all(k in RL.PARANCSOK for k in gombok if not k[0] in "@_"), "a rajzparancsok mind léteznek")
fulek = dict(RL.SZALAG_CSOPORTOK)
eing_gombok = [k for _, g in fulek["E-ING objektumok"] for k, _, _ in g]
ell({"@felosztas", "@egyesites", "@hatarrendezes", "@osztas", "@muvelesi_ag", "@hrsz", "@adatok", "@epulet",
     "@epulet_torol", "ck", "ckm", "@ck_torol", "tm", "tb", "tt", "@arva"} <= set(eing_gombok),
    "az E-ING objektumok fülön minden objektumművelet")
ell("Ellenőrzés" in fulek, "külön Ellenőrzés fül (ellenőrzés, rajztípus, kimenet)")
ell(RL.ALIAS.get("ck") == "ck" and RL.ALIAS.get("ckm") == "ckm" and RL.ALIAS.get("ell") == "@ellenoriz",
    "parancssori rövidítések (CK, CKM, ELL)")

app = APP.App()


def pump(s):
    t = time.time()
    while time.time() - t < s:
        app.update()
        time.sleep(0.02)


L = app.eing
if hasattr(app, "folap"):
    app.folap.select(8)
pump(0.5)

# ---- minden „@” gomb eljut a gazdához (a hívott függvényeket csak feljegyezzük)
hivott = []
eredeti = {}
for nev in ("osztas_ablak", "hrsz_ablak", "_kijelolt_adatai", "epulet_torol", "cimkoord_torol", "arva_torol",
            "ellenoriz", "kovetkezo_hiba", "import_osszesito", "vazrajz", "koord_jegyzek", "ment", "dxf_ki",
            "tipus_valaszt", "rajztipus", "koord_be", "azonositas_ablak", "atszamoz_ablak", "pontkod_ablak",
            "hatarok_meretezese", "ortogonalis_meretezes", "meretforma_ablak", "felirat_auto_valt", "meresi_vazlat", "vezetekjog_ablak",
            "vj_attekinto", "vj_szetosztas", "beadasi_csomag", "kituzesi_dok"):
    eredeti[nev] = getattr(L, nev)
    setattr(L, nev, lambda *a, _n=nev: hivott.append(_n))
ut = os.path.join(os.environ.get("TEMP", "."), "t_eing_szalag_minta.gml")
M.keszit(ut)
eredeti["megnyit"] = L.megnyit
L.megnyit(ut)
pump(0.3)
for k in (k for _, csop in RL.SZALAG_CSOPORTOK for _, g in csop for k, _, _ in g if k.startswith("@")):
    L.rl.inditas(k)
ell(set(hivott) >= {"osztas_ablak", "hrsz_ablak", "_kijelolt_adatai", "epulet_torol", "cimkoord_torol", "arva_torol",
                    "ellenoriz", "kovetkezo_hiba", "import_osszesito", "vazrajz", "koord_jegyzek", "ment", "dxf_ki",
                    "tipus_valaszt", "rajztipus", "koord_be", "azonositas_ablak", "atszamoz_ablak", "pontkod_ablak",
                    "hatarok_meretezese", "ortogonalis_meretezes", "meretforma_ablak", "felirat_auto_valt", "meresi_vazlat", "vezetekjog_ablak",
                    "vj_attekinto", "vj_szetosztas", "beadasi_csomag", "kituzesi_dok"}, "minden szalaggomb a saját műveletét indítja")
for nev, fn in eredeti.items():
    setattr(L, nev, fn)
L.megnyit(ut)
pump(0.3)

# ---- címkoordináta elhelyezése
a = L.a
f = a.foldreszlet("102")
hely = GE.poligon(f.geometria).representative_point()
elotte = len(a.hozzatartozok(f, "CIMKOORDINATA"))
max_sz = max([c.szam("PONTSZAM") or 0 for c in a.hozzatartozok(f, "CIMKOORDINATA")], default=0)
L.rl.inditas("ck")
L.rl.pa.pont((hely.x + 0.37, hely.y + 0.21))
pump(0.2)
uj = [c for c in a.hozzatartozok(f, "CIMKOORDINATA") if a.allapot(c) == "uj"]
ell(len(a.hozzatartozok(f, "CIMKOORDINATA")) == elotte + 1 and len(uj) == 1, "CK: új címkoordináta a 102-n")
c = uj[0] if uj else None
ell(c is not None and c.szam("PONTSZAM") == max_sz + 1 and c.get("FELIRAT") == str(max_sz + 1)
    and c.get("OBJ_FELS") == "AD01" and c.get("FRSZ_ID") == (f.geobj_id or None),
    f"CK: sorszám, felirat, objektumféleség, földrészlet-kapcsolat ({c.get('PONTSZAM') if c else '–'})")
ell(c is not None and c.geometria == (round(hely.x + 0.37), round(hely.y + 0.21)), "CK: méterre kerekített hely")
h = EC.ellenoriz(a)
ell(not [x for x in h if x.obj is c and x.szint == "hiba"], "CK: az új címkoordináta hibátlan (séma is)")
L.rl.megszakit(csendes=True)

# rossz hely: Probléma + Megoldás
uzenetek.clear()
L.rl.inditas("ck")
x0, y0, x1, y1 = GE.poligon(f.geometria).bounds
L.rl.pa.pont((x0 - 500, y0 - 500))
ell(uzenetek and uzenetek[-1].startswith("Probléma:") and "Megoldás:" in uzenetek[-1],
    "CK földrészleten kívül: Probléma + Megoldás üzenet")
L.rl.megszakit(csendes=True)

# ---- áthelyezés másik földrészletre
f2 = a.foldreszlet("103")
hely2 = GE.poligon(f2.geometria).representative_point()
L.kijelol([c])
L.rl.inditas("ckm")
L.rl.pa.pont((hely2.x, hely2.y))
pump(0.2)
ell(c.get("HRSZ") == "103" and c.get("FRSZ_ID") == (f2.geobj_id or None) and not c.geobj_id,
    "CKM: áthelyezve a 103-ra, földrészlet-kapcsolat átírva, GEOBJ_ID törölve")
ell(L.kijelolt == [c] and L.rl.paletta.winfo_manager(), "CKM után kijelölve, a tulajdonságpanel mutatja")

# ---- törlés és visszavonás
db = len(a.tipusu("CIMKOORDINATA"))
L.kijelol([c])
L.cimkoord_torol()
ell(len(L.a.tipusu("CIMKOORDINATA")) == db - 1, "címkoordináta törlése")
L.visszavonas()
ell(len(L.a.tipusu("CIMKOORDINATA")) == db, "visszavonás: a címkoordináta visszakerült")

# ---- helyrajzi szám átírása (új földrészleten)
a = L.a
f = a.foldreszlet("102")
simpledialog.askstring = lambda *x, **k: "102/9"
L.kijelol([f])
L.hrsz_ablak()
ell(a.foldreszlet("102/9") is not None and all(o.get("HRSZ") == "102/9" for o in a.hozzatartozok(a.foldreszlet("102/9"),
                                                                                                    "EPULETEK")),
    "hrsz átírása a kapcsolt objektumokkal")
uzenetek.clear()
L.kijelol([])
L.hrsz_ablak()
ell(uzenetek and uzenetek[-1].startswith("Probléma:") and "Megoldás:" in uzenetek[-1], "hrsz kijelölés nélkül: útmutatás")

# ---- ellenőrzés: közeli pontok eltérő pontszámmal
rp = a.tipusu("RESZLETPONTOK")[0]
e, n = rp.geometria
masik = a.uj("RESZLETPONTOK", {k.nev: rp.get(k.nev) for k in rp.t.adatmezok if rp.get(k.nev)} | {"GEOBJ_ID": "",
             "PONTSZAM": "98765"}, (e + 0.005, n))
h = EC.ellenoriz(a, semaval=False)
ell(any(x.kod == "PONT_KOZEL" and x.szint == "figyelmeztetes" for x in h), "5 mm-re lévő, más pontszámú pont: figyelmeztetés")
ell(all(x.megoldas for x in h if x.kod in ("PONT_KOZEL", "CIMKOORD")), "az új szabályoknak van megoldás-szövege")
a.torol(masik)

# ---- árva új pont törlése
arva = a.uj("RESZLETPONTOK", {k.nev: rp.get(k.nev) for k in rp.t.adatmezok if rp.get(k.nev)} | {"GEOBJ_ID": "",
            "PONTSZAM": "98766"}, (e + 7.0, n + 7.0))
uzenetek.clear()
L.arva_torol()
ell(arva not in a.objektumok and uzenetek and "1 árva" in uzenetek[-1], "árva új részletpont törlése")

# ---- képernyőkép a fülről (kézi ellenőrzéshez)
for w in app.winfo_children():
    if w.winfo_class() == "Toplevel":
        w.destroy()
L.teljes_nezet()
L.rl.szalag_lap.set("E-ING objektumok")
L.rl._szalag()
pump(0.5)
ell(len(L.rl.szalag_gombok.winfo_children()) >= 5, "az E-ING objektumok fül csoportjai a szalagon")
try:
    from PIL import ImageGrab
    x, y = app.winfo_rootx(), app.winfo_rooty()
    ImageGrab.grab((x, y, x + app.winfo_width(), y + app.winfo_height())).save(
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "t_eing_szalag.png"))
except Exception:
    pass
app.destroy()
print("HIBÁS LÉPÉSEK:", ", ".join(hibak) if hibak else "nincs")
sys.exit(1 if hibak else 0)
