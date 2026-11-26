# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Az E-ING rajzlap (CAD-szerű szerkesztő) valódi egér- és billentyűeseményekkel és parancssorral: illesztés,
pontbevitel, rajzoló és módosító parancsok, fogók, vágólap, rétegek, töréspont-szerkesztés az E-ING szabályai szerint,
változástípus a segédrajzból, visszavonás / újra, teljes képernyő, nyomtatás PDF-be, DXF-csere."""
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import math, os, sys, tempfile, time
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, PROJ); os.environ["EZDXF_DISABLE_C_EXT"] = "1"
import bemeres_app as A
from eing import cad as C, minta as M, rajzlap as RL

hibak = []
E0, N0 = 553000.0, 186000.0
TMP = tempfile.mkdtemp()


def ell(felt, szoveg):
    print(("ok   " if felt else "HIBA ") + szoveg)
    if not felt:
        hibak.append(szoveg)


app = A.App()
app.geometry("1500x900+10+10")


def pump(s=0.1):
    t = time.time()
    while time.time() - t < s:
        app.update()
        time.sleep(0.02)


pump(1)
app.folap.select(8)
pump(0.3)
L = app.eing
R = L.rl
ut = os.path.join(TMP, "t_rajzlap.gml")
M.keszit(ut)
L.megnyit(ut)
L.kijelolt = []
pump(0.4)
v = R.vaszon


def mutat(e, n):
    x, y = R._kep(e, n)
    v.event_generate("<Motion>", x=int(round(x)), y=int(round(y)))
    pump(0.03)
    return int(round(x)), int(round(y))


def katt(e, n, shift=False):
    x, y = mutat(e, n)
    v.event_generate("<ButtonPress-1>", x=x, y=y, state=1 if shift else 0)
    v.event_generate("<ButtonRelease-1>", x=x, y=y, state=1 if shift else 0)
    pump(0.05)


def p(s):
    R.parancs(s)
    pump(0.03)


def kozel(a, b, t=1e-6):
    return math.dist(a, b) < t


def utolso():
    return R.ent[-1] if R.ent else None


# ---- segédfüggvények
ell(RL.dms(45.5) == "45-30-00" and abs(RL.szog_olvas("45-30-00") - 45.5) < 1e-9 and abs(RL.iranyszog((0, 0), (1, 0)) - 90) < 1e-9,
    "irányszög, fok-perc-mperc")

# ---- illesztések (vonal parancs közben)
p("l")
ell(isinstance(R.pa, RL.PVonal), "parancs indítása rövidítéssel (L)")
mutat(E0 + 20.3, N0 + 0.2)
ell(R.illeszt_info[0] == "toresp" and R.kurzor == (E0 + 20, N0), f"illesztés töréspontra ({R.illeszt_info})")
mutat(E0 + 30.4, N0 - 0.3)
ell(R.illeszt_info[0] == "felezo" and R.kurzor == (E0 + 30, N0), f"illesztés felezőpontra ({R.illeszt_info})")
mutat(E0 + 25.6, N0 + 50.3)
ell(R.illeszt_info[0] in ("vonalon", "felezo") and abs(R.kurzor[1] - (N0 + 50)) < 1e-6, f"illesztés vonalra ({R.illeszt_info})")

# ---- pontbevitel a parancssorból
rp = {o.geometria: o.get("PONTSZAM") for o in L.a.tipusu("RESZLETPONTOK")}
p(rp[(E0 + 20, N0 + 20)])
p("@20 0")
p("@10<0-00-00")
R.illesztes.set(False)
R.ortho.set(True)
mutat(E0 + 40.3, N0 + 44)
p("t5")
R.ortho.set(False)
R.illesztes.set(True)
p(f"{N0 + 5:.2f} {E0 + 5:.2f}")
p("u")
pts = R.pa.pontok
ell([tuple(round(c, 6) for c in q) for q in pts] == [(E0 + 20, N0 + 20), (E0 + 40, N0 + 20), (E0 + 40, N0 + 30), (E0 + 40, N0 + 35)],
    f"pontszám, @dY dX, @táv<irányszög, t5 derékszöggel, Y/X sorrend, u ({pts})")
p("")
e = utolso()
ell(R.pa is None and e and e["t"] == "vonal" and len(e["p"]) == 4, "Enter: a törtvonal elkészül")

# ---- merőleges talppont
p("l")
p(f"{E0 + 70:.2f} {N0 + 30:.2f}")
mutat(E0 + 65.2, N0 + 30.5)
ell(R.illeszt_info[0] in ("meroleges", "vonalon") and abs(R.kurzor[0] - (E0 + 65)) < 1e-6, f"merőleges talppont ({R.illeszt_info})")
R.megszakit()
ell(R.pa is None, "Esc: megszakítás")
R.ent = []

# ---- rajzoló parancsok
p("c"); p(f"{E0 + 75} {N0 + 30}"); p("4")
ell(utolso()["t"] == "kor" and abs(utolso()["r"] - 4) < 1e-9, "kör: középpont + sugár")
p("c"); p("3p"); p(f"{E0} {N0 + 70}"); p(f"{E0 + 10} {N0 + 70}"); p(f"{E0 + 5} {N0 + 75}")
ell(abs(utolso()["r"] - 5) < 1e-6, "kör 3 pontból")
p("a"); p(f"{E0 + 20} {N0 + 70}"); p(f"{E0 + 25} {N0 + 75}"); p(f"{E0 + 30} {N0 + 70}")
ell(utolso()["t"] == "iv" and abs(utolso()["r"] - 5) < 1e-6, "ív 3 pontból")
p("rec"); p(f"{E0 + 66} {N0 + 2}"); p("@6 4")
ell(utolso()["zart"] and abs(C.terulet(utolso()) - 24) < 1e-6, "téglalap (@dY dX): 24 m²")
p("pol"); p(f"{E0 + 45} {N0 + 5}"); p("@6 0"); p("@0 5"); p("@-6 0"); p("")
ell(utolso()["zart"] and abs(C.terulet(utolso()) - 30) < 1e-6, "sokszög: 30 m²")
p("po"); p(f"{E0 + 90} {N0 + 90}"); p("")
ell(utolso()["t"] == "pont" and utolso()["nev"] == "S1" and "S1" in L._pontok(), "segédpont, pontszámként is (S1)")
p("dim"); p(f"{E0} {N0}"); p(f"{E0 + 20} {N0}"); p(f"{E0 + 10} {N0 - 3}")
ell(utolso()["t"] == "meret" and abs(C.hossz(utolso()) - 20) < 1e-9 and utolso()["reteg"] == "MERET", "méretezés")

# ---- módosító parancsok (kijelöléssel: kattintás / keret, utána a parancs)
n0 = len(R.ent)
R.kij = {e["id"] for e in R.ent if e["t"] == "kor" and abs(e["r"] - 4) < 1e-9}
kor = next(e for e in R.ent if e["id"] in R.kij)
p("co"); p(f"{E0 + 75} {N0 + 30}"); p(f"{E0 + 75} {N0 + 40}"); p(f"{E0 + 75} {N0 + 50}"); p("")
ell(len(R.ent) == n0 + 2 and kozel(R.ent[-1]["c"], (E0 + 75, N0 + 50)), "másolás két helyre")
R.kij = {kor["id"]}
p("m"); p(f"{E0 + 75} {N0 + 30}"); p("@0 -10")
ell(kozel(kor["c"], (E0 + 75, N0 + 20)), "mozgatás @0 -10")
R.kij = {kor["id"]}
p("ro"); p(f"{E0 + 75} {N0 + 30}"); p("90")
ell(kozel(kor["c"], (E0 + 85, N0 + 30), 1e-6), f"forgatás 90° ({kor['c']})")
R.kij = {kor["id"]}
p("sc"); p(f"{E0 + 85} {N0 + 30}"); p("2")
ell(abs(kor["r"] - 8) < 1e-9, "lépték 2×")
R.kij = {kor["id"]}
p("mi"); p(f"{E0 + 70} {N0}"); p(f"{E0 + 70} {N0 + 10}"); p("")
ell(any(e["t"] == "kor" and kozel(e["c"], (E0 + 55, N0 + 30), 1e-6) for e in R.ent) and kozel(kor["c"], (E0 + 85, N0 + 30), 1e-6),
    "tükrözés (az eredeti megmarad)")
R.kij = set()
R.ent = [C.vonal([(E0 + 100, N0), (E0 + 110, N0)]), C.vonal([(E0 + 103, N0 - 2), (E0 + 103, N0 + 2)]),
         C.vonal([(E0 + 107, N0 - 2), (E0 + 107, N0 + 2)]), C.vonal([(E0 + 100, N0 + 10), (E0 + 104, N0 + 10)]),
         C.vonal([(E0 + 115, N0 + 5), (E0 + 115, N0 + 15)])]
R.valtozott()
R.ide([(E0 + 95, N0 - 5), (E0 + 120, N0 + 20)])
pump(0.1)
p("o"); p("2")
katt(E0 + 101, N0 + 10)
katt(E0 + 101, N0 + 12)
p("")
ell(any(kozel(e["p"][0], (E0 + 100, N0 + 12)) for e in R.ent if e["t"] == "vonal"), "párhuzamos eltolás 2 m (kattintással)")
p("tr")
katt(E0 + 105, N0)
p("")
ell(sum(1 for e in R.ent if e["t"] == "vonal" and abs(e["p"][0][1] - N0) < 1e-9 and abs(e["p"][-1][1] - N0) < 1e-9) == 2,
    "vágás két él között")
p("ex")
katt(E0 + 103.5, N0 + 10)
p("")
ell(any(kozel(e["p"][-1], (E0 + 115, N0 + 10)) for e in R.ent if e["t"] == "vonal"), "meghosszabbítás a határig")
R.kij = {next(e["id"] for e in R.ent if e["t"] == "vonal" and kozel(e["p"][0], (E0 + 115, N0 + 5)))}
p("e")
ell(not any(kozel(e["p"][0], (E0 + 115, N0 + 5)) for e in R.ent if e["t"] == "vonal"), "törlés (E)")
R.ent.append(C.teglalap((E0 + 100, N0 + 30), (E0 + 104, N0 + 33)))
R.kij = {R.ent[-1]["id"]}
p("x")
ell(sum(1 for e in R.ent if e["t"] == "vonal" and e["p"][0][1] >= N0 + 30) == 4, "felbontás: téglalap → 4 szakasz")
R.ent += [C.vonal([(E0 + 100, N0 + 50), (E0 + 108, N0 + 50)]), C.vonal([(E0 + 110, N0 + 52), (E0 + 110, N0 + 60)])]
R.valtozott()
R.ide([(E0 + 95, N0 + 45), (E0 + 115, N0 + 65)])
p("f")
katt(E0 + 102, N0 + 50)
katt(E0 + 110, N0 + 58)
ell(kozel(R.ent[-2]["p"][-1], (E0 + 110, N0 + 50)) and kozel(R.ent[-1]["p"][0], (E0 + 110, N0 + 50)), "letörés (sarok)")

# ---- fogó, vágólap, rétegek
R.kij = {R.ent[-1]["id"]}
R.rajzol()
pump(0.05)
fogo = R.ent[-1]["p"][-1]
katt(*fogo)
ell(R.fogo is not None, "fogó megfogása")
p("@1 1")
ell(kozel(R.ent[-1]["p"][-1], (fogo[0] + 1, fogo[1] + 1)), "fogó mozgatása a parancssorból")
R.kij = {R.ent[-1]["id"]}
mutat(E0 + 105, N0 + 62)
R.masolas()
R.beillesztes()
ell(len(R.kij) == 1 and R.ent[-1]["id"] in R.kij, "Ctrl+C / Ctrl+V")
R.retegek["SEGED"]["zarolt"] = True
regi = list(R.ent[-1]["p"])
p("m"); p(f"{E0} {N0}"); p("@5 5")
ell(R.ent[-1]["p"] == regi, "zárolt réteg nem módosul")
R.retegek["SEGED"]["zarolt"] = False
R.retegek["SEGED"]["lathato"] = False
ell(R.objektum_ott(R.ent[-1]["p"][0], csak_seged=True) is None, "rejtett réteg nem választható ki")
R.retegek["SEGED"]["lathato"] = True

# ---- lekérdezések
R.ent, R.kij = [], set()
R.teljes_nezet()
p("di"); p(f"{E0} {N0}"); p(f"{E0 + 30} {N0 + 40}")
ell("50.000 m" in R.allapot_v.get() and "36-52-12" in R.allapot_v.get(), f"távolság + irányszög ({R.allapot_v.get()})")
p("aa"); p(f"{E0} {N0}"); p(f"{E0 + 40} {N0}"); p(f"{E0 + 40} {N0 + 30}"); p("")
ell("600.00 m²" in R.allapot_v.get(), "terület pontokkal")
p("aa"); p("o")
katt(E0 + 30, N0 + 10)
ell("1000.00 m²" in R.allapot_v.get(), f"terület objektumból (102) ({R.allapot_v.get()})")
p("id")
katt(E0 + 20.2, N0 + 0.1)
ell("553020.000" in R.allapot_v.get(), "pont azonosítása")

# ---- változástípus a segédrajzból: felosztás a megrajzolt vonallal (a vonal elfogy)
L.tipus.set("Telekfelosztás")
L._tipus_valt()
p("l"); p(f"{E0 + 30} {N0 - 1}"); p(f"{E0 + 30} {N0 + 51}"); p("")
L.kijelolt = [L.a.foldreszlet("102")]
L.vegrehajt()
pump(0.3)
ell(L.a.foldreszlet("102/1") is not None and not R.ent, "felosztás a segédrajz vonalával (a vonal felhasználva)")
L.visszavonas()
pump(0.2)
ell(L.a.foldreszlet("102") is not None and len(R.ent) == 1, "visszavonás: az állomány és a segédrajz is visszaáll")
L.ujra()
pump(0.2)
ell(L.a.foldreszlet("102/1") is not None and not R.ent, "újra")
L.visszavonas()
R.ent = []

# ---- épület a téglalapból
L.tipus.set("Épület felvétele / módosítása / törlése")
L._tipus_valt()
p("rec"); p(f"{E0 + 45} {N0 + 5}"); p("@6 5")
L.vegrehajt()
pump(0.3)
uj_ep = [e for e in L.a.tipusu("EPULETEK") if L.a.allapot(e) == "uj"]
ell(len(uj_ep) == 1 and uj_ep[0].get("JOGI_TERULET") == "30" and uj_ep[0].get("HRSZ") == "103", "téglalapból épület (30 m², 103)")
L.visszavonas()
pump(0.2)

# ---- töréspont-parancsok (E-ING szabályai)
L.tipus.set("Telekhatár-rendezés")
L._tipus_valt()
R.ent = []
p("tm")
katt(E0 + 40, N0 + 50)
p("@2 0")
f2, f3 = L.a.foldreszlet("102"), L.a.foldreszlet("103")
ell(f2.get("JOGI_TERULET") == "1050" and f3.get("JOGI_TERULET") == "1200" and L.a.allapot(f2) == "modositott",
    "töréspont mozgatása (határrendezés: 1050 + 1200 m²)")
ell(not [h for h in L.hibak if h.szint == "hiba"], "mozgatás után az ellenőrzés hibátlan")
p("")
L.visszavonas()
pump(0.2)
p("tb")
katt(E0 + 30, N0)
p("")
ell(len(L.a.foldreszlet("102").geometria[0]) == 6, "töréspont beszúrása")
p("tt")
katt(E0 + 30, N0)
p("")
ell(len(L.a.foldreszlet("102").geometria[0]) == 5, "töréspont törlése")
L.visszavonas()
L.visszavonas()
pump(0.2)

# ---- keretes kijelölés, Shift, Enter: az előző parancs ismétlése
R.teljes_nezet()
x0, y0 = mutat(E0 + 18, N0 + 52)
x1, y1 = R._kep(E0 + 66, N0 - 2)
v.event_generate("<ButtonPress-1>", x=x0, y=y0)
v.event_generate("<B1-Motion>", x=int(x1), y=int(y1))
v.event_generate("<ButtonRelease-1>", x=int(x1), y=int(y1))
pump(0.1)
ell(sorted(o.get("HRSZ") for o in L.kijelolt if o.tipus == "FOLDRESZLETEK") == ["102", "103"], "keretes kijelölés (ablak)")
katt(E0 + 10, N0 + 10, shift=True)
ell("101" in [o.get("HRSZ") for o in L.kijelolt], "Shift + kattintás: hozzáadás")
R.megszakit()
ell(L.kijelolt == [], "Esc: kijelölés törlése")
R.elozo_parancs = "tavolsag"
R.enter()
ell(isinstance(R.pa, RL.PTavolsag), "üres Enter: az előző parancs ismétlése")
R.megszakit()

# ---- nézet: nagyítás, ablak, előző nézet, teljes képernyő, rács, tulajdonságok
m0 = R.nezet[2]
x, y = R._kep(E0 + 40, N0 + 25)
v.event_generate("<MouseWheel>", x=int(x), y=int(y), delta=120)
e1_, n1_ = R._vilag(int(x), int(y))
ell(R.nezet[2] > m0 and abs(e1_ - (E0 + 40)) < 0.5, "nagyítás a kurzorhoz")
m1 = R.nezet[2]
p("z"); p(f"{E0} {N0}"); p(f"{E0 + 20} {N0 + 20}")
ell(R.nezet[2] > m1 * 1.5, "ablakos nagyítás (Z)")
p("zp")
ell(abs(R.nezet[2] - m1) < 1e-9, "előző nézet (ZP)")
L.teljes_kepernyo()
pump(0.3)
ell(not app.folap.sav.winfo_ismapped() and not L._lent.winfo_ismapped(), "teljes képernyő: oldalsáv és lista elrejtve")
L.teljes_kepernyo()
pump(0.3)
ell(app.folap.sav.winfo_ismapped(), "teljes képernyő vége: minden visszaáll")
R._kapcsol(R.racs)
R._kapcsol(R.tulajdonsag)
pump(0.1)
ell(R.paletta.winfo_ismapped(), "tulajdonságok paletta")
R._kapcsol(R.tulajdonsag)
R._kapcsol(R.racs)

# ---- nyomtatás PDF-be, DXF-csere
from eing import cad_csere as CC, rajz_nyomtat as RN
R.ent = [C.kor((E0 + 75, N0 + 30), 4), C.szoveg((E0 + 70, N0 + 40), "próba", 2), C.meret((E0, N0), (E0 + 20, N0), -3)]
pdf = os.path.join(TMP, "rajz.pdf")
mar = RN.nyomtat(L, pdf, "A3 fekvő 1:500")
import pypdfium2 as pdfium
d = pdfium.PdfDocument(pdf)
sz = d[0].get_textpage().get_text_range()
ell(mar == 500 and "M = 1:500" in sz and "próba" in sz and "20.00" in sz, "nyomtatás PDF-be (A3, 1:500, szöveg, méret)")
d.close()
dxf = os.path.join(TMP, "csere.dxf")
CC.dxf_export(L.a, dxf, ents=R.ent)
vissza = CC.dxf_segedrajz(dxf)
ell(sorted(e["t"] for e in vissza) == ["kor", "szoveg", "szoveg", "vonal", "vonal", "vonal"], f"DXF ki/be ({sorted(e['t'] for e in vissza)})")
app.destroy()
print("MINDEN OK" if not hibak else f"VAN HIBA ({len(hibak)})")
