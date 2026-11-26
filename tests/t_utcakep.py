# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Utcakép: a helyi oldal kiszolgálója, a szolgáltató hivatalos hivatkozásai és az API-kulcs titkosított tárolása
(böngésző nélkül). A szolgáltató weboldalát semmi nem vezérli – csak a saját helyi oldal adja az Embed API címét."""
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import sys, os, json, tempfile, urllib.request, urllib.parse
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, PROJ)
tmp = tempfile.mkdtemp()
os.environ["APPDATA"] = tmp                      # a kulcsfájl ide kerüljön, ne a valódi beállítások közé
import utcakep_lap as SV
os.environ.pop(SV.KULCS_KORNYEZETI, None)
hibak = []


def ell(felt, szoveg):
    print(("ok   " if felt else "HIBA ") + szoveg)
    if not felt:
        hibak.append(szoveg)


forras = open(os.path.join(PROJ, "utcakep_lap.py"), encoding="utf-8").read()
ell("remote-debugging" not in forras and "Page.navigate" not in forras, "nincs böngésző-távvezérlés (DevTools)")
ell("__CAD_PROGIDOK__" not in SV.FIGYELO_PS and all("'" + a + "'" in SV.FIGYELO_PS for a in SV.CAD_PROGIDOK),
    "a figyelő minden CAD-program-azonosítót kipróbál")
ell(len(SV.CAD_PROGIDOK) >= 3 and all(SV.progid_ervenyes(a) for a in SV.CAD_PROGIDOK), "a beépített azonosítók szabályosak")
ps = SV.figyelo_ps("Sajat.Application")
ell(ps.index("'Sajat.Application'") < ps.index("'" + SV.CAD_PROGIDOK[0] + "'")
    and all("'" + a + "'" in ps for a in SV.CAD_PROGIDOK), "a saját azonosító elöl, utána a beépítettek")
ell(SV.progid_lista(SV.CAD_PROGIDOK[1].upper()) == [SV.CAD_PROGIDOK[1].upper()] + [a for a in SV.CAD_PROGIDOK
                                                                                 if a != SV.CAD_PROGIDOK[1]],
    "a saját azonosító nem ismétlődik")
for rossz in ("x'; Remove-Item C:\\ -Recurse; '", "Nincs pont", "", "  ", "1abc.App", "a.b.c.d.e"):
    ell(not SV.progid_ervenyes(rossz) and SV.figyelo_ps(rossz) == SV.FIGYELO_PS, "szabálytalan azonosító kimarad: " + repr(rossz))
ell("NINCS" in SV.FIGYELO_PS and "VIEWCTR" in SV.FIGYELO_PS and "GetActiveObject" in SV.FIGYELO_PS, "a figyelő logikája változatlan")

# vágólap-követés: koordináta kinyerése szövegből
K = SV.koordinata_szovegbol
for szoveg, vart in (
        ("650123.45 237456.78", (650123.45, 237456.78)),
        ("237456.78 650123.45", (650123.45, 237456.78)),                     # fordított sorrend → nagyság szerint
        ("650123,45 237456,78", (650123.45, 237456.78)),                     # magyar tizedesvessző
        ("237456,78;650123,45", (650123.45, 237456.78)),
        ("650123.45,237456.78", (650123.45, 237456.78)),                     # vesszővel elválasztva
        ("650123,45,237456,78", (650123.45, 237456.78)),
        ("650123,237456", (650123.0, 237456.0)),                             # egész számok vesszővel
        ("650123 237456", (650123.0, 237456.0)),
        ("X = 650123.4500     Y = 237456.7800     Z = 0.0000", (650123.45, 237456.78)),
        ("  X = 237456.78  Y = 650123.45  Z = 112.30", (650123.45, 237456.78)),
        ("Pont: 12  Y=650123.45  X=237456.78  H=101.25", (650123.45, 237456.78)),
        ("EOV Y: 650 123? nem – Y: 650123.45\tX: 237456.78", (650123.45, 237456.78)),
        ("101;650123.456;237456.789;112.5;OSZLOP", (650123.456, 237456.789)),
        ("Y X\r\n650123.45 237456.78\r\n", (650123.45, 237456.78)),
        ("650123.45, 237456.78", (650123.45, 237456.78)),                    # az alkalmazás saját másolása
        ("900000.5 50000.25", (900000.5, 50000.25)),
        ("123 456 650123.45 237456.78", (650123.45, 237456.78))):
    k = K(szoveg)
    ell(k is not None and abs(k[0] - vart[0]) < 1e-6 and abs(k[1] - vart[1]) < 1e-6,
        f"koordináta szövegből: {szoveg!r} → {k}")
for szoveg in ("", None, "Helló, világ", "47.4979, 19.0402", "12 34", "650123.45", "650123.45 650124.45",
               "237456.78 237457.78", "380000 650000", "1650123.45 237456.78", "650123.45 2237456.78",
               "Telefonszám: 0612345678, irsz. 1234", "350000 950000", "x" * 5000 + " 650123.45 237456.78"):
    ell(K(szoveg) is None, f"nem koordináta: {str(szoveg)[:40]!r}")
ell(K("650123.45 237456.78 650200.00 237500.00") == (650123.45, 237456.78), "több pár közül az első")
e = SV.embed_url("PROBA_KULCS", 47.4979, 19.0402, 450)
q = urllib.parse.parse_qs(urllib.parse.urlparse(e).query)
ell(e.startswith(SV.EMBED_URL + "?") and q["key"] == ["PROBA_KULCS"]
    and q["location"] == ["47.4979000,19.0402000"] and q["heading"] == ["90"], "Embed API cím: " + e)
for u in (SV.sv_url(47.5, 19.0, 10), SV.terkep_url(47.5, 19.0), SV.terkep_url(47.5, 19.0, True)):
    ell(u.startswith(SV.TERKEP_ALAP) and "api=1" in u, "hivatalos hivatkozás: " + u)

ell(SV.utcakep_kulcs() == "", "kulcs nélkül üres")
SV.utcakep_kulcs_ment("  titkos-123  ")
ell(os.path.isfile(SV.KULCS_FAJL) and b"titkos-123" not in open(SV.KULCS_FAJL, "rb").read(), "a kulcs titkosítva tárolódik")
ell(SV.utcakep_kulcs() == "titkos-123", "a kulcs visszaolvasható")
SV.utcakep_kulcs_torol()
ell(SV.utcakep_kulcs() == "", "a kulcs törölhető")

o = SV.HelyiOldal()
url = o.indit()
ell(url.startswith("http://127.0.0.1:"), "helyi oldal: " + url)
html = urllib.request.urlopen(url, timeout=3).read().decode("utf-8")
ell("<iframe" in html and "/hely" in html, "az oldal iframe-et és lekérdezést tartalmaz")
o.beallit(e)
h = json.load(urllib.request.urlopen(url + "hely", timeout=3))
ell(h["seq"] == 1 and h["src"] == e, "/hely az új címet adja")
o.beallit("", "nincs kulcs")
h = json.load(urllib.request.urlopen(url + "hely", timeout=3))
ell(h["seq"] == 2 and h["src"] == "" and h["uzenet"] == "nincs kulcs", "/hely kulcs nélkül üzenetet ad")
urllib.request.urlopen(url + "allapot?seq=2&src=", timeout=3).read()
ell(o.visszajelzes == {"seq": 2, "src": ""}, "/allapot visszajelzés")
o.leallit()
print("MINDEN OK" if not hibak else "VAN HIBA")
