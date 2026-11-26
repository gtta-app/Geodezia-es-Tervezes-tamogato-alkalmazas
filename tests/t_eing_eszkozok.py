# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""E-ING szerkesztőeszközök: terület szerinti osztás (párhuzamos, forgó, egyenlő részek), hrsz-átírás, attribútumok,
DXF-csere, koordinátajegyzék, AI-segéd (a modell helyett rögzített válasszal), valódi FTTR-export (ha van helyben)."""
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import os, sys, tempfile
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, PROJ); os.environ["EZDXF_DISABLE_C_EXT"] = "1"
from eing import ai_seged as AS, allomany as A, cad_csere as CC, ellenor as C, geom as G, minta as M, valtozas as V

hibak = []
TMP = tempfile.mkdtemp()
E0, N0 = 553000.0, 186000.0


def ell(felt, szoveg):
    print(("ok   " if felt else "HIBA ") + szoveg)
    if not felt:
        hibak.append(szoveg)


def uj():
    a = A.Allomany.bajtokbol(M.keszit())
    return a, V.Szerkeszto(a)


def kodok(h):
    return sorted({x.kod for x in h if x.szint == "hiba"})


# ---- terület szerinti osztás
a, sz = uj()
f = a.foldreszlet("103")
p = G.poligon(f.geometria)
ab = AS.oldal(a, f, "utca")
ell(ab is not None and abs(ab[0][1] - (N0 + 50)) < 1e-6 and abs(ab[1][1] - (N0 + 50)) < 1e-6, f"utcafront felismerése: {ab}")
v, r = G.parhuzamos_osztas(p, 400, *ab)
ell(abs(r.area - 400) < 1e-3, f"párhuzamos osztás 400 m²-re ({r.area:.4f})")
v2, r2 = G.forgo_osztas(p, 300, *ab)
ell(abs(r2.area - 300) < 1e-3, f"forgó osztás 300 m²-re ({r2.area:.4f})")
uj_fr = sz.felosztas(f, G.egyenlo_reszek(p, 3, *ab))
ter = [int(x.get("JOGI_TERULET")) for x in uj_fr]
ell(len(uj_fr) == 3 and sum(ter) == 1250 and max(ter) - min(ter) <= 1, f"3 egyenlő rész, összeg 1250 ({ter})")
ell(kodok(C.ellenoriz(a)) == [], "egyenlő osztás: ellenőrzés hibátlan")
ell(any("FIGYELEM" in s and "hrsz" in s for s in sz.naplo), "figyelmeztetés a javasolt hrsz-ekről")

# ---- hrsz átírása, attribútumok
a, sz = uj()
uj_fr = sz.felosztas(a.foldreszlet("102"), [[(E0 + 30, N0 - 1), (E0 + 30, N0 + 51)]])
f = uj_fr[1]
regi = f.get("HRSZ")
sz.attributumok(f, {"HRSZ": "102/9", "OBJ_FELS": "BD01"})
ell(f.get("HRSZ") == "102/9" and f.get("FELIRAT") == "102/9" and
    all(x.get("HRSZ") == "102/9" for x in a.hozzatartozok(f, "ALRESZLETEK", "TERMOFOLD_MINOSEGI_OSZTALYOK")),
    f"hrsz átírása ({regi} → 102/9) a kapcsolt objektumokkal")
try:
    sz.hrsz_atnevez(f, "103")
    ell(False, "foglalt hrsz elutasítása")
except ValueError:
    ell(True, "foglalt hrsz elutasítása")
ell(kodok(C.ellenoriz(a)) == [], "átírás után az ellenőrzés hibátlan")

# ---- DXF-csere, koordinátajegyzék
ut = os.path.join(TMP, "csere.dxf")
CC.dxf_export(a, ut, [[(E0 + 50, N0 - 2), (E0 + 50, N0 + 52)]])
import ezdxf
d = ezdxf.readfile(ut)
d.modelspace().add_lwpolyline([(E0 + 45, N0 + 5), (E0 + 49, N0 + 5), (E0 + 49, N0 + 9), (E0 + 45, N0 + 9)], close=True,
                              dxfattribs={"layer": "EING_EPULET_UJ"})
d.saveas(ut)
r = CC.dxf_import(ut)
ell(len(r["EING_VAGO"]) == 1 and len(r["EING_EPULET_UJ"]) == 1 and isinstance(r["EING_VAGO"][0][0][0], float),
    "DXF oda-vissza: vágóvonal és épület a szerkesztőrétegről")
sz.valtozastipus = None
e = sz.epulet_uj([r["EING_EPULET_UJ"][0] + [r["EING_EPULET_UJ"][0][0]]], "CA06")
ell(e.get("JOGI_TERULET") == "16" and e.get("FELIRAT") == "2.ép", "a CAD-ben rajzolt épület felvétele (16 m²)")
k = os.path.join(TMP, "pontok.csv")
n = CC.koordinatak_ki(a, k)
with open(os.path.join(TMP, "xy.txt"), "w", encoding="utf-8") as g:
    g.write("1 186010.00 553010.00\n2;553020.5;186020.25;K\nfejléc sor\n")
be = CC.koordinatak_be(os.path.join(TMP, "xy.txt"))
ell(n >= 3 and be == {"1": (553010.0, 186010.0), "2": (553020.5, 186020.25)}, "koordinátajegyzék ki/be (X Y sorrend felismerése)")

# ---- szabályalapú értelmező (AI nélkül)
a, sz = uj()
for szoveg, vart in (("a 103-as telket oszd fel három egyenlő részre az utcával párhuzamosan", ("egyenlo_osztas", ["103"], 3)),
                     ("A 102-ből vágj le 400 m2-t forgatással", ("terulet_osztas", ["102"], 400.0)),
                     ("egyesítsd a 102 és 103 telket", ("egyesites", ["102", "103"], None)),
                     ("nevezd át a 103-at 103/5-re", ("hrsz_atnevezes", ["103"], None)),
                     ("a 103 művelési ága legyen szántó 3. osztály", ("muvelesi_ag", ["103"], None))):
    t_ = AS.szabaly_ertelmez(szoveg)
    t2_, _ = AS.ellenoriz_terv(t_, a)
    ertek = t2_.get("reszek") or t2_.get("terulet")
    ell((t2_["muvelet"], t2_["hrsz"], ertek) == vart, f"szabályalapú: „{szoveg}” → {t2_['muvelet']} {t2_['hrsz']} {ertek or ''}")
ell(AS.szabaly_ertelmez("mi az idő?") is None, "szabályalapú: ismeretlen kérésnél nincs találgatás")
tl = AS.hibak_teendoi([C.Hiba("hiba", "RESZLETPONT", "x"), C.Hiba("hiba", "RESZLETPONT", "y"), C.Hiba("figyelmeztetes", "EPULET_HATAR", "z")])
ell("RESZLETPONT (2×, hiba)" in tl and "EPULET_HATAR (1×, figyelmeztetés)" in tl, "beépített teendőlista AI nélkül")

# ---- AI-segéd rögzített válaszokkal (a modell helyett)
valaszok = iter([
    'Itt a terv: {"muvelet": "egyenlo_osztas", "hrsz": ["103"], "reszek": 2, "irany": "utca", "uj_hrsz": ["103/1", "103/2"]}',
    '{"muvelet": "terulet_osztas", "hrsz": ["999"], "terulet": 100}',
    '{"muvelet": "torles_mindent", "hrsz": ["103"]}',
])
AS._kerdez = lambda system, prompt, max_tokens=600, hosszu=False: (next(valaszok), "teszt")
a, sz = uj()
terv, _ = AS.parancs("a 103-at oszd ketté az utcával párhuzamosan", a)
t2, leir = AS.ellenoriz_terv(terv, a)
ell(t2["muvelet"] == "egyenlo_osztas" and "2 egyenlő" in leir, f"AI-terv értelmezése: {leir}")
uj_fr = sz.felosztas(a.foldreszlet("103"), AS.vagovonalak(a, t2), t2["uj_hrsz"])
ell([x.get("HRSZ") for x in uj_fr] == ["103/1", "103/2"] and [x.get("JOGI_TERULET") for x in uj_fr] == ["625", "625"],
    "AI-terv végrehajtása (determinisztikusan)")
for elv in ("nem létező hrsz", "ismeretlen művelet"):
    terv, _ = AS.parancs("x", a)
    try:
        AS.ellenoriz_terv(terv, a)
        ell(False, f"AI-terv elutasítása: {elv}")
    except ValueError as e:
        ell(True, f"AI-terv elutasítása: {elv} ({e})")

# ---- valódi FTTR-export (helyi tesztadat, nincs a gitben: tests/eing_valodi/)
VAL = os.path.join(PROJ, "tests", "eing_valodi", "export.gml")
if os.path.isfile(VAL):
    a = A.Allomany.megnyit(VAL)
    ell(a.meta("gmlGeobjIds") == "24652400001305" and a.iras.mod == {"pont": "pos", "vonal": "posList", "felulet": "posList"},
        "valódi export: metaadat és írásmód")
    a.semara_igazit()
    a.eredeti = {a.kulcs(o): o.pillanatkep() for o in a.objektumok if a.kulcs(o)}
    ell(a.ellenoriz_semat() == [] and not any(a.valtozasok().values()), "valódi export: 2.3 → 2.8 igazítás, XSD érvényes")
    f = a.foldreszlet("251/5")
    p = G.poligon(f.geometria)
    sz = V.Szerkeszto(a)
    uj_fr = sz.felosztas(f, [[(p.centroid.x, p.bounds[1] - 5), (p.centroid.x, p.bounds[3] + 5)]])
    ell([x.get("FELIRAT")[:1] for x in uj_fr] == ["0", "0"], "valódi export: külterületi felirat „0” előtaggal")
    h = C.ellenoriz(a, csak_valtozott=True)
    ell(kodok(h) == [], f"valódi export: felosztás után hibátlan ({C.osszegzes(h)})")
    b = a.bajtok().decode("utf-8")
    ell("fid-uj" in b and "<gml:lowerCorner>" in b.split("fid-uj1")[1][:600], "valódi export: új objektum gml:id és boundedBy")
else:
    print("kihagyva: valódi FTTR-export (tests/eing_valodi/export.gml) – lásd tests/README.md")

print("MINDEN OK" if not hibak else f"VAN HIBA ({len(hibak)})")
