# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Koordinátajegyzék és mérési fájl beolvasása választható / felismert oszlopelválasztóval és tizedesjellel – a
tizedes rész nem veszhet el; a három modul (Geodéziai számítások, E-ING, Bemérés) ugyanígy olvas. E-ING: a
kikapcsolt ellenőrzések a mentés előtti ellenőrzésben sem jelennek meg; a megérkezett adatszolgáltatás a helyrajzi
számok szerint kapcsolódik az igényléshez."""
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import os, sys, tempfile, time
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, PROJ)
os.environ.setdefault("EZDXF_DISABLE_C_EXT", "1")
TMP = Path(tempfile.mkdtemp(prefix="t_koord_"))
os.environ["BEMERES_ALLAPOT"] = str(TMP / "allapot.json")
import koordinata_olvaso as KO

hibak = []


def ell(felt, szoveg):
    print(("ok   " if felt else "HIBA ") + szoveg)
    if not felt:
        hibak.append(szoveg)


Y, X, Z = 650123.456, 237456.789, 125.312
ESETEK = {
    "pontosvessző + tizedesvessző": "1;650123,456;237456,789;125,312;KOD\n2;650124,5;237457,1;125,4;KOD",
    "pontosvessző + tizedespont": "1;650123.456;237456.789;125.312;KOD\n2;650124.5;237457.1;125.4;KOD",
    "vessző + tizedespont": "1,650123.456,237456.789,125.312,KOD\n2,650124.5,237457.1,125.4,KOD",
    "szóköz + tizedesvessző": "1 650123,456 237456,789 125,312 KOD\n2 650124,5 237457,1 125,4 KOD",
    "szóköz + tizedespont": "1   650123.456  237456.789 125.312 KOD\n2 650124.5 237457.1 125.4 KOD",
    "tabulátor + tizedesvessző": "1\t650123,456\t237456,789\t125,312\tKOD\n2\t650124,5\t237457,1\t125,4\tKOD",
    "vessző + tizedesvessző": "1,650123,456,237456,789,125,312,KOD\n2,650124,5,237457,1,125,4,KOD",
}
for nev, s in ESETEK.items():
    sorok, e, t = KO.tablazat(s)
    r = sorok[0]
    try:
        ert = [KO.szam(x, t) for x in r[1:4]]
    except ValueError:
        ert = None
    ell(ert is not None and abs(ert[0] - Y) < 1e-9 and abs(ert[1] - X) < 1e-9 and abs(ert[2] - Z) < 1e-9,
        f"automatikus felismerés: {nev} ({r[:4]})")
# kézzel választott elválasztó és tizedesjel
sorok, e, t = KO.tablazat(ESETEK["szóköz + tizedesvessző"], " ", ",")
ell(KO.szam(sorok[0][1], t) == 650123.456, "kézzel választott: szóköz, tizedesvessző")
sorok, e, t = KO.tablazat(ESETEK["pontosvessző + tizedespont"], ";", ".")
ell(KO.szam(sorok[1][2], t) == 237457.1, "kézzel választott: pontosvessző, tizedespont")
ell(KO.szam("1.234,5", ",") == 1234.5, "ezres pont + tizedesvessző")
ell(KO.szam("650 123,456", ",") == 650123.456 and KO.szam("650" + chr(0xa0) + "123.5", ".") == 650123.5,
    "ezres tagolás szóközzel / nem törő szóközzel")
# vessző + tizedesvessző: 100 m alatti és negatív magasság, tizedes nélküli magasság
for s, z in (("1,650123,456,237456,789,95,3,KOD", 95.3), ("1,650123,456,237456,789,-2,5,KOD", -2.5),
             ("1,650123,456,237456,789,125,KOD", 125.0)):
    sorok, e, t = KO.tablazat(s + "\n" + s)
    try:
        ok = (e, t) == (",", ",") and [KO.szam(x, t) for x in sorok[0][1:4]] == [650123.456, 237456.789, z]
    except ValueError:
        ok = False
    ell(ok, f"vessző + tizedesvessző, magasság {z} ({sorok[0]})")
# egész koordináták vesszővel: nem tizedesvessző
sorok, e, t = KO.tablazat("1,650123,237456,125,KOD\n2,650124,237457,126,KOD")
ell((e, t) == (",", ".") and sorok[0][:4] == ["1", "650123", "237456", "125"], "egész koordináták vesszővel tagolva")
# szóközzel tagolt sor, vessző a kód oszlopban
sorok, e, t = KO.tablazat("1 650123.45 237456.78 125.3 KOD,X\n2 650124.45 237457.78 125.3 A,B")
ell(e == " " and t == "." and sorok[0][4] == "KOD,X", "szóköz-elválasztó, vessző a kódban")

# ---- a három modul
import geo_io as IO
from eing import cad_csere as CC
import bemeres as B
for i, (nev, s) in enumerate(ESETEK.items()):
    ut = TMP / f"k{i}.txt"
    ut.write_text(s, encoding="utf-8")
    ad, megj = IO.coo_szoveg_olvas(str(ut))
    p = ad.coo.get("1", {})
    ell(abs((p.get("E") or 0) - Y) < 1e-9 and abs((p.get("N") or 0) - X) < 1e-9 and abs((p.get("Z") or 0) - Z) < 1e-9,
        f"Geodéziai számítások: {nev}")
    k = CC.koordinatak_be(str(ut))
    ell(k.get("1") and abs(k["1"][0] - Y) < 1e-9 and abs(k["1"][1] - X) < 1e-9, f"E-ING: {nev}")
    pts = B.beolvas(str(ut), lambda m: None)
    ell(pts and abs(pts[0]["y"] - Y) < 1e-9 and abs(pts[0]["x"] - X) < 1e-9 and abs(pts[0]["z"] - Z) < 1e-9,
        f"Bemérés: {nev}")
ut = TMP / "k_kez.txt"
ut.write_text(ESETEK["szóköz + tizedesvessző"], encoding="utf-8")
ad, _ = IO.coo_szoveg_olvas(str(ut), elvalaszto=" ", tizedes=",")
ell(abs(ad.coo["2"]["E"] - 650124.5) < 1e-9, "Geodéziai számítások: kézzel választott formátum")

# ---- E-ING: kikapcsolt ellenőrzések, igénylés-párosítás
from tkinter import messagebox
messagebox.showinfo = messagebox.showwarning = lambda *a, **k: None
import bemeres_app as BA
from eing import adatigenyles as AI_
app = BA.App()


def pump(s):
    t0 = time.time()
    while time.time() - t0 < s:
        app.update()
        time.sleep(0.02)


app.folap.select(8)
L = app.eing
L.proba()
pump(0.3)
L._kikapcsolt()[:] = ["TERULET", "RESZLETPONT", "VALTOZAS"]
ell(not any(x.kod in ("TERULET", "RESZLETPONT", "VALTOZAS") for x in L._ellenorzes()),
    "a kikapcsolt ellenőrzések a közös ellenőrzésből kimaradnak (mentés, vázrajz, magyarázat)")
L._kikapcsolt()[:] = []
naplo = L._eing_all().setdefault("igenylesek", [])
naplo[:] = [dict(AI_.naplo_bejegyzes({"munkaszam": "1/2026", "hrsz": "999", "telepules": "Másik"}, TMP), datum="2026-11-01"),
            dict(AI_.naplo_bejegyzes({"munkaszam": "2/2026", "hrsz": "102, 103", "telepules": ""}, TMP), datum="2026-11-02"),
            dict(AI_.naplo_bejegyzes({"munkaszam": "3/2026", "hrsz": "500", "telepules": ""}, TMP), datum="2026-11-03")]
b = L._igenyles_parosit("adat.zip")
ell(b is not None and b["munkaszam"] == "2/2026" and naplo[1]["allapot"].startswith("megérkezett")
    and naplo[2]["allapot"] == "előkészítve", "igénylés-párosítás a helyrajzi számok szerint (nem a legutóbbi)")
app.destroy()
print("HIBÁS LÉPÉSEK:", ", ".join(hibak) if hibak else "nincs")
