# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Adatszolgáltatás bármilyen csomagolásban: ZIP-ben ASICE-konténerek (hrsz-enként GML + földkönyv), összevonás,
földkönyvi adatok, import-összesítő (árva pont, nem illeszkedő töréspont), érthető ellenőrzési üzenetek, DXF Arial-
stílussal és címkoordináta-jelkulccsal, a felületen az Adatok lap. A próbacsomag kitalált adatokból készül; ha a gépen
megvan egy valódi csomag (EING_VALODI_CSOMAG vagy a Letöltések mappa), azon is lefut."""
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import glob, io, json, os, sys, tempfile, time, zipfile
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, PROJ)
os.environ["EZDXF_DISABLE_C_EXT"] = "1"
TMP = Path(tempfile.mkdtemp(prefix="t_eing_csomag_"))
os.environ.setdefault("EING_ALLAPOT", str(TMP / "allapot.json"))
os.environ.setdefault("BEMERES_ALLAPOT", str(TMP / "allapot.json"))
from eing import allomany as EA, cad_csere as CC, csomag as CS, ellenor as EC, import_jelentes as IJ, minta as M

hibak = []


def ell(felt, szoveg):
    print(("ok   " if felt else "HIBA ") + szoveg)
    if not felt:
        hibak.append(szoveg)


FK = """<ingatlanok><ingatlanDTO><azonosito><telepules><value>Próbafalva</value></telepules><fekves>BELTERULET</fekves>
<hrsz>{hrsz}</hrsz></azonosito><cimek><teljesCim>9999 Próbafalva, Fő utca {hrsz}</teljesCim></cimek><alapadatok>
<terulet>{ter}</terulet><alreszletek><muvelesiAg><value>Kivett</value></muvelesiAg><terulet>{ter}</terulet>
<kivettAlreszletek><kivettKod><value>{kivett}</value></kivettKod></kivettAlreszletek></alreszletek></alapadatok>
<tullap2Bejegyzesek><jogKod><value>Tulajdonjog</value></jogKod><bejegyzesSzovegesTartalmaKiegeszitoadatok>Tulajdoni
hányad: 1/1</bejegyzesSzovegesTartalmaKiegeszitoadatok><jogosult><type>JOGI_SZEMELY</type><adat><teljesMegnevezes>
PRÓBA ÖNKORMÁNYZAT</teljesMegnevezes></adat></jogosult></tullap2Bejegyzesek></ingatlanDTO></ingatlanok>"""


def asice(nev, gml, hrsz, kivett):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("mimetype", "application/vnd.etsi.asic-e+zip")
        z.writestr(f"terkepi_kivagat_{hrsz}.gml", gml)
        z.writestr(f"foldmeresi_foldkonyv_{hrsz}.XML", FK.format(hrsz=hrsz, ter=1000, kivett=kivett))
        z.writestr(f"kisero_bizonylat_{hrsz}.pdf", b"%PDF-1.4 proba")
        z.writestr("data.json", json.dumps({"INGATLANOK": [{"hrsz": hrsz}]}))
        z.writestr("META-INF/manifest.xml", "<manifest/>")
    return b.getvalue()


# ---- próbacsomag: két ASICE ugyanabból a próbaállományból (átfedés), az egyikben egy árva és egy elcsúszott pont
alap = M.keszit()
a1 = EA.Allomany.bajtokbol(alap)
a2 = EA.Allomany.bajtokbol(alap)
p0 = a2.tipusu("RESZLETPONTOK")[0]
mezok = {m.nev: p0.get(m.nev) for m in p0.t.adatmezok if p0.get(m.nev) not in (None, "")}
mezok.update(PONTSZAM="9999", GEOBJ_ID="")
a2.uj("RESZLETPONTOK", mezok, (553100.0, 186100.0), minta=p0)                       # árva pont
f = a1.tipusu("FOLDRESZLETEK")[0]                                                # az alapállományban
g = [list(map(tuple, r)) for r in f.geometria]
g[0][1] = (g[0][1][0] + 0.07, g[0][1][1])                                         # 7 cm-re elcsúsztatott töréspont
g[0][-1] = g[0][0]
f.set_geometria(g)
zip_ut = TMP / "Foldhivatali_adat_PROBA.zip"
with zipfile.ZipFile(zip_ut, "w") as z:
    z.writestr("Foldhivatali_adat_PROBA/FADATSZOLG-1.asice", asice("FADATSZOLG-1", a1.bajtok(), "101", "beépítetlen terület"))
    z.writestr("Foldhivatali_adat_PROBA/FADATSZOLG-2.asice", asice("FADATSZOLG-2", a2.bajtok(), "102", "közterület"))
    z.writestr("Foldhivatali_adat_PROBA/attekinto.dxf", "0\nEOF\n")

eg, mappa, figy = CS.beolvas(zip_ut)
ell(len(eg) == 2 and not figy, f"ZIP-ben két ASICE → két egység ({len(eg)}; {figy})")
ell((mappa / "FADATSZOLG-1" / "kisero_bizonylat_101.pdf").exists(), "a PDF-ek hrsz-enként kibontva")
a, oss = CS.egyesit(eg)
ell(oss["egysegek"] == 2 and oss["objektum"] == len(a1.objektumok) + 1 and oss["atfedes"] == len(a1.objektumok),
    f"összevonás: az átfedő objektumok egyszer ({oss})")
ell(len(EA.Allomany.bajtokbol(a.bajtok()).objektumok) == len(a.objektumok), "az összevont állomány menthető és visszaolvasható")
fk = CS.foldkonyv(eg)
x = CS.adatok_hrsz(fk, "102")
ell(x and x["kozterulet"] and x["jogosultak"][0]["nev"] == "PRÓBA ÖNKORMÁNYZAT" and x["jogosultak"][0]["hanyad"] == "1/1",
    f"földkönyv: közterület, jogosult neve és hányada ({x and x['jogosultak']})")
ell(CS.adatok_hrsz(fk, "101")["kozterulet"] is False, "földkönyv: nem közterület")
eg2, _, _ = CS.beolvas(mappa / "FADATSZOLG-2.asice") if (mappa / "FADATSZOLG-2.asice").exists() else (None, None, None)
asice_ut = TMP / "egy.asice"
asice_ut.write_bytes(asice("e", a1.bajtok(), "101", "x"))
ell(len(CS.beolvas(asice_ut)[0]) == 1, "önálló ASICE is megnyitható")
from eing import adatigenyles as AI_
ell(AI_.adatszolgaltatas_e(zip_ut) and AI_.adatszolgaltatas_e(asice_ut), "a letöltésfigyelő a ZIP-ben lévő ASICE-t is felismeri")

# ---- import-összesítő
j = IJ.keszit(a)
fajtak = j["stat"]
ell(fajtak.get(IJ.ARVA, 0) >= 1 and any(t["pontszam"] == "9999" for t in j["tetelek"] if t["fajta"] == IJ.ARVA),
    f"árva részletpont felismerve ({dict(fajtak)})")
ell(fajtak.get(IJ.NEM_ILLESZKEDO, 0) + fajtak.get(IJ.T_CSATLAKOZAS, 0) + fajtak.get(IJ.TORES, 0) >= 1,
    "az elcsúsztatott töréspont jelezve (nem illeszkedő / nem csatlakozó / részletpont nélküli)")
ell(all(t["y"] is None or 500000 < t["y"] < 1000000 for t in j["tetelek"]), "minden tételnek EOV-helye van")
ell(j["retegek"] and "Beolvasva" in j["osszegzes"], "rétegösszesítés")

# ---- ellenőrzés: emberi nyelven, nem kódokkal
h = EC.ellenoriz(a)
ell(all(not x.uzenet.startswith("<") for x in h), "az üzenetek nem kódolt objektumnévvel kezdődnek")
o = a.tipusu("CIMKOORDINATA")[0]
u = EC.sema_szoveg(o, "Element 'KCR_ID': '' nem érvényes érték: the atomic type 'xs:int'.", a)
ell(u.startswith("Címkoordináta") and "KCR-azonosító" in u and "egész számot" in u, f"sémahiba érthetően: {u}")
o.set("KCR_ID", "")
ell(not [x for x in EC.ellenoriz(a) if x.kod == "SEMA"], "üres, nem kötelező számmező mentéskor elhagyva (nincs sémahiba)")

# ---- DXF: Arial, címkoordináta-jelkulcs, házszám
import ezdxf
d_ut = TMP / "ki.dxf"
CC.dxf_export(a, str(d_ut), ents=[{"t": "szoveg", "s": "Árvíztűrő", "h": 1.0, "forg": 0, "p": (553000, 186000),
                                    "reteg": "SEGED"}])
d = ezdxf.readfile(str(d_ut))
stilusok = {s.dxf.name: s.dxf.font for s in d.styles}
ell(set(stilusok.values()) == {"arial.ttf"}, f"csak Arial szövegstílus ({stilusok})")
ell({t.dxf.style for t in d.modelspace().query("TEXT")} == {CC.BETU}, "minden szöveg Arial stílusú")
ell(len(d.modelspace().query(f"INSERT[name=='{CC.CIM_BLOKK}']")) == len(a.tipusu("CIMKOORDINATA")),
    "a címkoordináták jelkulccsal (nem csak pontként)")
ell(any(t.dxf.text == "Árvíztűrő" for t in d.modelspace().query("TEXT")), "ékezetes szöveg épen")

# ---- felület: megnyitás ZIP-ből, összesítő, Adatok lap
from tkinter import messagebox
messagebox.showinfo = messagebox.showwarning = messagebox.showerror = lambda *a_, **k: None
try:
    import eing_app as APP
except ImportError:
    import bemeres_app as APP
app = APP.App()


def pump(s):
    t0 = time.time()
    while time.time() - t0 < s:
        app.update()
        time.sleep(0.02)


L = app.eing
if hasattr(app, "folap"):
    app.folap.select(8)
pump(0.3)
gml = L.adatszolgaltatas_be(str(zip_ut))
pump(0.5)
ell(gml and gml.endswith("_osszevont.gml") and L.a is not None and len(L.a.objektumok) == len(a.objektumok),
    f"felület: a ZIP megnyitva, összevonva ({gml})")
ablakok = [w for w in app.winfo_children() if w.winfo_class() == "Toplevel" and "összesítő" in w.title().lower()]
ell(len(ablakok) == 1, "felület: az import-összesítő rögtön megjelenik")
for w in ablakok:
    w._mutat()
    w.destroy()
fr = L.a.foldreszlet("102")
L.kijelol([fr])
pump(0.3)
sorok = [L.alista.item(i)["values"] for i in L.alista.get_children()]
ell(str(L.nb.select()) == str(L._adat_lap) and any("PRÓBA ÖNKORMÁNYZAT" in str(s) for s in sorok)
    and any("Helyrajzi szám" in str(s[0]) for s in sorok), f"felület: kijelölésre az Adatok lap ({len(sorok)} sor)")
c = L.a.tipusu("CIMKOORDINATA")[0]
L.kijelol([c])
pump(0.2)
ell(L.adat_cim.get().startswith("Címkoordináta"), f"felület: címkoordináta adatai ({L.adat_cim.get()})")
app.destroy()

# ---- valódi csomag (ha van a gépen; nincs a tárolóban)
valodi = os.environ.get("EING_VALODI_CSOMAG") or next(iter(sorted(glob.glob(
    os.path.join(os.path.expanduser("~"), "Downloads", "Foldhivatali_adat_*.zip")))), None)
if valodi and os.path.exists(valodi):
    t = time.time()
    eg, mappa, figy = CS.beolvas(valodi, TMP / "valodi")
    av, oss = CS.egyesit(eg)
    jv = IJ.keszit(av)
    ell(len(eg) >= 2 and oss["objektum"] > 0 and jv["tetelek"] is not None,
        f"valódi csomag: {len(eg)} egység, {oss['objektum']} objektum, {len(jv['tetelek'])} import-tétel, "
        f"{time.time() - t:.1f} s")
else:
    print("kihagyva: valódi adatszolgáltatás (nincs a gépen)")
print("HIBÁS LÉPÉSEK:", ", ".join(hibak) if hibak else "nincs")
