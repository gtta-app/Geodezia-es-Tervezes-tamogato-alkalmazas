# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""E-ING változási állomány: séma, beolvasás/visszaírás, változástípusok, ellenőrzések, vázrajz, területkimutatás.
Szintetikus próbaállománnyal (nyilvános E-ING mintaállomány nincs)."""
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import os, re, sys, tempfile
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, PROJ)
from eing import allomany as A, ellenor as C, kodok as K, minta as M, sema as S, valtozas as V, vazrajz as VZ

E0, N0 = 553000.0, 186000.0
hibak = []
TMP = tempfile.mkdtemp()


def ell(felt, szoveg):
    print(("ok   " if felt else "HIBA ") + szoveg)
    if not felt:
        hibak.append(szoveg)


def uj():
    a = A.Allomany.bajtokbol(M.keszit())
    return a, V.Szerkeszto(a)


def kodok(h, szint="hiba"):
    return sorted({x.kod for x in h if x.szint == szint})


# ---- séma és kódlisták
ell(S.VERZIO == "2.8" and len(S.TIPUSOK) == 30, f"XSD {S.VERZIO}, {len(S.TIPUSOK)} objektumtípus")
ell(len(K.telepulesek()) > 3100 and K.telepulesek()["Szentgál"] == 2961, "településazonosítók (3. sz. melléklet)")
ell(K.tipus_obj_fels("FOLDRESZLETEK")[:2] == ["BC01", "BC02"] and "CA01" in K.tipus_obj_fels("EPULETEK"), "réteg–objektumféleség")
ell(K.minosegi_osztalyok()[1000001503] == "3 osztály" and K.muvelesi_agak()[4561] == "Szántó", "minőségi osztály, művelési ág")

# ---- próbaállomány
a, sz = uj()
ell(a.ellenoriz_semat() == [], "a próbaállomány a séma szerint érvényes")
ell(C.ellenoriz(a) == [], "a próbaállomány ellenőrzése hibátlan")

# ---- a séma szerinti ellenőrzés hibát talál
b = M.keszit().replace(b"<eing:HRSZ>103</eing:HRSZ>", b"", 1)
ell(any("HRSZ" in u or "FELIRAT" in u for _, u in A.Allomany.bajtokbol(b).ellenoriz_semat()), "XSD: hiányzó kötelező HRSZ")
b = M.keszit().replace(b"<eing:JOGI_TERULET>1000</eing:JOGI_TERULET>", b"<eing:JOGI_TERULET>-5</eing:JOGI_TERULET>", 1)
ell(len(A.Allomany.bajtokbol(b).ellenoriz_semat()) > 0, "XSD: negatív terület")

# ---- írásmód-felismerés: gml:coordinates és N E sorrend
b = M.keszit().decode("utf-8")


def csere_ne(m):
    sz_ = m.group(2).split()
    par = [f"{sz_[i + 1]} {sz_[i]}" for i in range(0, len(sz_), 2)]
    return m.group(1) + " ".join(par) + m.group(3)


b2 = re.sub(r"(<gml:(?:posList|pos)>)([^<]+)(</gml:(?:posList|pos)>)", csere_ne, b)
a2 = A.Allomany.bajtokbol(b2.encode("utf-8"))
ell(a2.iras.csere and a2.foldreszlet("102").geometria[0][0] == a.foldreszlet("102").geometria[0][0],
    "N E koordinátasorrend felismerése")
b3 = re.sub(r"<gml:posList>([^<]+)</gml:posList>",
            lambda m: "<gml:coordinates>" + " ".join(f"{x},{y}" for x, y in zip(m.group(1).split()[::2], m.group(1).split()[1::2])) + "</gml:coordinates>", b)
a3 = A.Allomany.bajtokbol(b3.encode("utf-8"))
ell(a3.iras.mod["felulet"] == "coordinates" and abs(a3.foldreszlet("102").geometria[0][1][0] - (E0 + 40)) < 1e-6
    and a3.ellenoriz_semat() == [], "gml:coordinates írásmód beolvasása, érvényessége")
sz3 = V.Szerkeszto(a3)
sz3.felosztas(a3.foldreszlet("103"), [[(E0 + 52, N0 - 1), (E0 + 52, N0 + 51)]])
ell(b"<gml:posList" not in a3.bajtok().split(b"103/1")[1][:3000] and a3.ellenoriz_semat() == [],
    "az új objektum a beolvasott írásmódot (coordinates) követi")

# ---- telekfelosztás
a, sz = uj()
ujak = sz.felosztas(a.foldreszlet("102"), [[(E0 + 30, N0 - 1), (E0 + 30, N0 + 51)]])
v = a.valtozasok()
ell([f.get("HRSZ") for f in ujak] == ["102/1", "102/2"] and all(not f.geobj_id for f in ujak), "felosztás: új hrsz-ek, üres GEOBJ_ID")
ell(a.foldreszlet("102") is None and any(t == "FOLDRESZLETEK" and m["HRSZ"] == "102" for t, m, g in v["torolt"]),
    "felosztás: a kiinduló földrészlet törölt (kimarad)")
alr = a.hozzatartozok(ujak[0], "ALRESZLETEK")
ell(len(alr) == 2 and all(not x.geobj_id and not x.get("FRSZ_ID") for x in alr), "felosztás: új alrészletek, GEOBJ_ID és FRSZ_ID üres")
ell(all(not x.get("ALR_ID") for x in a.hozzatartozok(ujak[0], "TERMOFOLD_MINOSEGI_OSZTALYOK")), "felosztás: minőségi osztály ALR_ID üres")
ep = a.hozzatartozok(ujak[0], "EPULETEK")
ell(len(ep) == 1 and ep[0].geobj_id and a.allapot(ep[0]) == "modositott" and not ep[0].get("FRSZ_ID"),
    "felosztás: épület módosított, GEOBJ_ID marad, FRSZ_ID üres")
ell(sum(int(x.get("JOGI_TERULET")) for x in ujak) == 1000, "felosztás: területösszeg 1000 m²")
h = C.ellenoriz(a)
ell(kodok(h) == [] and a.ellenoriz_semat() == [], f"felosztás: ellenőrzés és séma hibátlan ({C.osszegzes(h)})")
ut = os.path.join(TMP, "felosztas.gml")
a.ment(ut)
a_be = A.Allomany.megnyit(ut)
ell(a_be.foldreszlet("102/2") is not None and len(a_be.objektumok) == len(a.objektumok), "mentés és visszaolvasás")
for f in ujak:
    ell(all(V.GE.oramutato_szerinti(f.geometria[0]) for _ in [0]), f"óramutató szerinti körüljárás ({f.get('HRSZ')})")

# ---- vázrajz és területkimutatás
pdf = os.path.join(TMP, "vazrajz.pdf")
ad = dict(keszito="Próba Kft.", szekhely="Várpalota", munkaszam="1/2026", iktatoszam="X-1", telepules_nev="Szentgál",
          fekves_nev="belterület", valtozas="Telekfelosztás", keszito_szemely="Minta Mérnök", igazolvany="123", hely="Várpalota")
VZ.keszit(a, pdf, ad)
import pypdfium2 as pdfium
d = pdfium.PdfDocument(pdf)
szoveg = " ".join(d[i].get_textpage().get_text_range() for i in range(len(d)))
ell(len(d) >= 3 and "VÁLTOZÁSI VÁZRAJZ" in szoveg and "102/1" in szoveg and "TERÜLETKIMUTATÁS" in szoveg
    and "méretek levételére nem alkalmas" in szoveg and "területkimutatással együtt érvényes" in szoveg, f"vázrajz PDF ({len(d)} lap)")
ell("Mindösszesen" in szoveg and "1 000" in szoveg, "területkimutatás összesítő")
d.close()
xl = os.path.join(TMP, "kim.xlsx")
VZ.kimutatas_xlsx(a, xl, ad)
from openpyxl import load_workbook
wb = load_workbook(xl)
ell(wb.sheetnames == ["Változás előtt", "Változás után"] and wb["Változás után"]["A4"].value == "102/1", "területkimutatás Excel")

# ---- telekegyesítés
a, sz = uj()
sz.egyesites(a.foldreszlet("102"), [a.foldreszlet("103")])
f = a.foldreszlet("102")
ep = a.hozzatartozok(f, "EPULETEK")
ell(a.allapot(f) == "modositott" and f.geobj_id == "900000000004" and f.get("JOGI_TERULET") == "2250",
    "egyesítés: a megmaradó módosított, GEOBJ_ID marad, 2250 m²")
ell(sorted(e.get("FELIRAT") for e in ep) == ["1.ép", "2.ép"] and all(e.get("FRSZ_ID") == f.geobj_id for e in ep),
    "egyesítés: épületek átszámozva, FRSZ_ID a megmaradóé")
ell(all(x.get("FRSZ_ID") == f.geobj_id for x in a.hozzatartozok(f, "ALRESZLETEK")), "egyesítés: alrészletek FRSZ_ID a megmaradóé")
ell(kodok(C.ellenoriz(a)) == [], "egyesítés: ellenőrzés hibátlan")

# ---- telekhatár-rendezés
a, sz = uj()
sz.hatarrendezes([a.foldreszlet("102"), a.foldreszlet("103")], [[(E0 + 45, N0 - 2), (E0 + 45, N0 + 52)]])
f2, f3 = a.foldreszlet("102"), a.foldreszlet("103")
ell(a.allapot(f2) == a.allapot(f3) == "modositott" and f2.get("JOGI_TERULET") == "1250" and f3.get("JOGI_TERULET") == "1000",
    "határrendezés: mindkettő módosított, 1250 + 1000 m²")
ell(kodok(C.ellenoriz(a)) == [], "határrendezés: ellenőrzés hibátlan")
try:
    sz.felosztas(a.foldreszlet("104"), [[(E0 + 75, N0 - 1), (E0 + 75, N0 + 51)]])
    ell(False, "egy futtatásban egy telekalakítási típus")
except ValueError:
    ell(True, "egy futtatásban egy telekalakítási típus")

# ---- telekcsoport-újraosztás
a, sz = uj()
sz.ujraosztas([a.foldreszlet("102"), a.foldreszlet("103")], [[(E0 + 19, N0 + 25), (E0 + 66, N0 + 25)]], ["102", "103"])
ell(all(not f.geobj_id for f in a.tipusu("FOLDRESZLETEK") if f.get("HRSZ") in ("102", "103")), "újraosztás: minden eredmény új")
ell(kodok(C.ellenoriz(a)) == [], "újraosztás: ellenőrzés hibátlan")

# ---- művelési ág és épület
a, sz = uj()
f = a.foldreszlet("103")
sz.muvelesi_ag(f, [([[(E0 + 40, N0), (E0 + 65, N0), (E0 + 65, N0 + 10), (E0 + 40, N0 + 10)]], 4561, 1000001505), (None, 4556, 1000001504)])
alr = a.hozzatartozok(f, "ALRESZLETEK")
ell(a.allapot(f) == "valtozatlan" and [(x.get("ALATORES"), x.get("JOGI_TERULET")) for x in alr] == [("a", "250"), ("b", "1000")],
    "művelési ág: földrészlet változatlan, a 250 + b 1000 m²")
ell(all(x.get("FRSZ_ID") == f.geobj_id for x in alr), "művelési ág: FRSZ_ID a meglévő földrészleté")
sz.epulet_uj([[(E0 + 50, N0 + 15), (E0 + 56, N0 + 15), (E0 + 56, N0 + 20), (E0 + 50, N0 + 20)]], "CA06")
ep = sorted(a.hozzatartozok(f, "EPULETEK"), key=lambda e: e.get("SORSZAM"))
ell([e.get("FELIRAT") for e in ep] == ["1.ép", "2.ép"] and ep[1].get("JOGI_TERULET") == "30", "új épület: 2.ép, 30 m²")
ell(kodok(C.ellenoriz(a)) == [], "művelési ág + épület: ellenőrzés hibátlan")
sz.epulet_torol(ep[0])
ell([e.get("FELIRAT") for e in a.hozzatartozok(f, "EPULETEK")] == ["1.ép"], "épület törlése: átszámozás")

# ---- az ellenőrző megtalálja a hibákat
a, sz = uj()
f = a.foldreszlet("103")
f.set_geometria([[(E0 + 38, N0), (E0 + 65, N0), (E0 + 65, N0 + 50), (E0 + 38, N0 + 50)]])          # átfedés + terület
ep = a.hozzatartozok(f, "EPULETEK")[0]
ep.set("FELIRAT", "1. épület")
h = C.ellenoriz(a)
ell({"ATFEDES", "TERULET", "RESZLETPONT", "EPULET_FELIRAT"} <= set(kodok(h)), f"hibák felismerése: {kodok(h)}")
a, sz = uj()
alr = a.hozzatartozok(a.foldreszlet("103"), "ALRESZLETEK")[0]
alr.set("ALATORES", "a")
mo = a.hozzatartozok(a.foldreszlet("103"), "TERMOFOLD_MINOSEGI_OSZTALYOK")[0]
mo.set("MIN_OSZT", "123")
f = a.foldreszlet("101")
f.set("MUVEL_AG", "4561")
h = C.ellenoriz(a)
ell({"ALATORES", "MIN_OSZT", "MUVEL_AG"} <= set(kodok(h)), f"szabályhibák felismerése: {kodok(h)}")

print("MINDEN OK" if not hibak else f"VAN HIBA ({len(hibak)})")
