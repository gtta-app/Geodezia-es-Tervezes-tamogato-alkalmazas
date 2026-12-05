# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Vezetékjog (szolgalmi jog területe) több földrészleten át.

Munkamenet:
1. a nyomvonal (a rajzon megrajzolt vagy DXF-ből betöltött vonal) és a sávszélesség → az érintett földrészletek
   listája; ebből „Település;Fekvés;Hrsz” CSV az adatszolgáltatás igényléséhez;
2. a kapott adatszolgáltatásokból (földrészletenként vagy csoportosan kapott GML/ZIP) egy áttekintő állomány, amelyben
   a sáv egyben szerkeszthető;
3. a sáv földrészletenként SZOLGALMI_JOG_TERULET objektum (réteg: 22, BH01) a töréspontokban részletponttal;
4. szétosztás: földrészletenként külön változási állomány, mindegyik a saját (eredeti) adatszolgáltatására építve."""
import copy, csv, os

from . import geom as GE
from . import kodok as K

MIN_TERULET = 1.0               # m² – ennél kisebb érintettség (pl. a sáv csak súrolja a határt) nem kerül be
OBJ_FELS = "BH01"
# Az E-ING 2026. 11. 14-i tájékoztatója („Jogszabályváltozással összefüggő tájékoztatás földmérők számára”):
# az új miniszteri rendelet hatálybalépéséig az újonnan bejegyzendő jogot nem az E-ING-ben kell benyújtani.
# Ha a rendelet hatályba lép, ezt a szöveget kell átírni (vagy üresre tenni) – minden kiírás innen veszi.
BEADAS_FIGYELMEZTETES = (
    "Az E-ING tájékoztatása (2026. 11. 14.) szerint az új miniszteri rendelet hatálybalépéséig az újonnan "
    "bejegyzendő jogot (vezetékjog, szolgalmi jog) nem az E-ING-ben, hanem a régi módon (postán, e-papíron, "
    "ügyfélszolgálaton) kell benyújtani, a 8/2018. AM rendelet szerinti munkarészekkel; feltétel, hogy az "
    "adatszolgáltatás az E-ING-ből történjen. Az érintett földrészletek CSV-je és az áttekintő most is használható; "
    "a szolgalmi jogi terület GML-je a rendelet hatálybalépése után adható be az E-ING-ben.")
BEADAS_FORRAS = "https://landing.eing.foldhivatal.hu/hirek"


# ------------------------------------------------------------------ sáv és érintettség
def sav(nyomvonal, bal, jobb=None):
    """A vezetékjogi sáv sokszöge: a nyomvonal tengelyétől balra `bal`, jobbra `jobb` méter (alapból szimmetrikus),
    a végeken egyenesen levágva. nyomvonal: [(Y, X), …] vagy ilyenek listája (több vonal)."""
    from shapely.geometry import LineString
    from shapely.ops import unary_union
    jobb = bal if jobb is None else jobb
    if bal < 0 or jobb < 0 or bal + jobb <= 0:
        raise ValueError("A sávszélesség nem lehet nulla vagy negatív. Megoldás: adj meg pozitív szélességet méterben (a tengelytől balra és jobbra, pl. 1,0 és 1,0).")
    vonalak = nyomvonal if nyomvonal and isinstance(nyomvonal[0][0], (list, tuple)) else [nyomvonal]
    reszek = []
    for v in vonalak:
        v = [tuple(p[:2]) for p in v]
        if len(v) < 2:
            continue
        ls = LineString(v)
        if bal > 0:
            reszek.append(ls.buffer(bal, cap_style=2, join_style=2, single_sided=True))
        if jobb > 0:
            reszek.append(ls.buffer(-jobb, cap_style=2, join_style=2, single_sided=True))
    if not reszek:
        raise ValueError("A nyomvonalnak legalább két pontja kell. Megoldás: jelölj ki egy legalább kétpontos vonalat.")
    return unary_union(reszek).buffer(0)


def _darabok(g):
    return [x for x in getattr(g, "geoms", [g]) if x.geom_type == "Polygon" and not x.is_empty]


def erintett(a, savp, min_terulet=MIN_TERULET):
    """[(földrészlet, [darab sokszögek], terület m²)] – hrsz szerint rendezve."""
    ki = []
    for f in a.tipusu("FOLDRESZLETEK"):
        if not f.geometria:
            continue
        fp = GE.poligon(f.geometria)
        if not fp.intersects(savp):
            continue
        m = fp.intersection(savp)
        d = [x for x in _darabok(m) if x.area >= min_terulet]
        if d:
            ki.append((f, d, sum(x.area for x in d)))
    from .pontok import _szamkulcs
    return sorted(ki, key=lambda x: _szamkulcs(x[0].get("HRSZ") or ""))


def _fajlnev(s):
    import unicodedata
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    return "".join(c if c.isalnum() else "_" for c in s).strip("_").lower() or "x"


def csv_igenyles(sorok, ut):
    """Az E-ING adatigénylés hrsz-listája: soronként „település;fekvés;hrsz”, fejléc nélkül, UTF-8 (BOM-mal),
    CRLF sorvéggel – az E-ING tájékoztatója szerint. Egy állományba csak egy település és fekvés kerülhet, ezért
    több csoportnál csoportonként külön fájl készül (<név>_<település>_<fekvés>.csv).
    sorok: erintett() eredménye vagy [(település, fekvés, hrsz)]. Vissza: (sorok száma, [fájlok])."""
    adat = []
    for s in sorok:
        if hasattr(s[0], "get"):
            f = s[0]
            adat.append((K.telepules_nev(f.szam("TELEPULES_ID")) or str(f.get("TELEPULES_ID") or ""),
                         K.fekvesek().get(f.szam("FEKVES"), ""), f.get("HRSZ") or ""))
        else:
            adat.append(tuple(s[:3]))
    lat, egyedi = set(), []
    for r in adat:
        if r not in lat:
            lat.add(r)
            egyedi.append(r)
    csoport = {}
    for r in egyedi:
        csoport.setdefault(r[:2], []).append(r)
    alap, kit = os.path.splitext(ut)
    utak = []
    for (tel, fek), rs in csoport.items():
        u = ut if len(csoport) == 1 else f"{alap}_{_fajlnev(tel)}_{_fajlnev(fek)}{kit or '.csv'}"
        with open(u, "w", encoding="utf-8-sig", newline="") as g:
            csv.writer(g, delimiter=";", lineterminator="\r\n").writerows(rs)
        utak.append(u)
    return len(egyedi), utak


# ------------------------------------------------------------------ szolgalmi jog objektumok
def _gyuruk(p):
    """shapely Polygon → [[(Y, X), …], …] (zárás nélkül, cm-re kerekítve)."""
    def gy(r):
        c = [(round(x, 2), round(y, 2)) for x, y in r.coords]
        return c[:-1] if len(c) > 1 and c[0] == c[-1] else c
    return [gy(p.exterior)] + [gy(r) for r in p.interiors]


def romai(n):
    ki = ""
    for v, j in ((1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"), (90, "XC"), (50, "L"), (40, "XL"),
                 (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")):
        while n >= v:
            ki, n = ki + j, n - v
    return ki + "."


def letrehoz(sz, savp, felirat=None, min_terulet=MIN_TERULET):
    """Földrészletenként (darabonként) új SZOLGALMI_JOG_TERULET a sáv és a földrészlet metszetéből; a töréspontokban
    részletpont. Vissza: [új objektumok]. A meglévő szolgalmi jogi területekhez nem nyúl.
    felirat: üresen földrészletenként római szám (I., II., …, az E-ING 2.8 attribútumtáblájának példája szerint),
    a földrészlet meglévő szolgalmi jogi területeinek feliratát kihagyva."""
    a = sz.a
    lista = erintett(a, savp, min_terulet)
    if not lista:
        raise ValueError("A sáv egyetlen földrészletet sem érint (legalább 1 m²-en). Megoldás: ellenőrizd, hogy a nyomvonal a megnyitott állomány területén halad-e (EOV-koordinátákban), és a sávszélesség nem túl kicsi-e.")
    ujak = []
    felirat = (felirat or "").strip()
    for f, darabok, _ in lista:
        foglalt = {o.get("FELIRAT") for o in a.tipusu("SZOLGALMI_JOG_TERULET")
                   if o.get("HRSZ") == f.get("HRSZ") and o.get("TELEPULES_ID") == f.get("TELEPULES_ID")}
        n = 1
        for d in darabok:
            if felirat:
                fel = felirat
            else:
                while romai(n) in foglalt:
                    n += 1
                fel = romai(n)
                foglalt.add(fel)
            mezok = {"OBJ_FELS": OBJ_FELS, "TELEPULES_ID": f.get("TELEPULES_ID"), "FEKVES": f.get("FEKVES"),
                     "HRSZ": f.get("HRSZ"), "FELIRAT": fel, "SZINT": 0, "IRANY": 0,
                     "JOGI_TERULET": max(1, int(round(d.area))), "FRSZ_ID": f.geobj_id or None}
            ujak.append(a.uj("SZOLGALMI_JOG_TERULET", mezok, _gyuruk(d)))
    if getattr(sz, "valtozastipus", None) is None:
        sz.valtozastipus = "vezetekjog"
    sz._log(f"vezetékjog: {len(ujak)} szolgalmi jogi terület {len(lista)} földrészleten "
            f"({sum(t for _, _, t in lista):.0f} m²)")
    sz.reszletpontok()
    return ujak


def uj_szolgalmi(a):
    return [o for o in a.tipusu("SZOLGALMI_JOG_TERULET") if a.allapot(o) == "uj"]


# ------------------------------------------------------------------ áttekintő állomány
def attekinto(utak):
    """Több adatszolgáltatásból (GML, ZIP/ASICE vagy mappa) egy áttekintő állomány, amelyben a sáv egyben
    szerkeszthető (az azonos GEOBJ_ID-jű objektumok egyszer). Vissza: (Allomany, forrás, összesítés), ahol
    forrás = {földrészlet GEOBJ_ID: a földrészletet tartalmazó eredeti GML bájtjai} – a szétosztáshoz."""
    from . import allomany as EA, csomag as CS
    if not utak:
        raise ValueError("Nincs kiválasztott adatszolgáltatás. Megoldás: válaszd ki a vezeték mentén kapott összes GML-, ZIP- vagy ASICE-állományt.")
    egysegek, figy = [], []
    for u in utak:
        e, _, h = CS.beolvas(u)
        egysegek += e
        figy += h
    a, ossz = CS.egyesit(egysegek)
    forras = {}
    for e in egysegek:
        if not e.gml:
            continue
        b = EA.Allomany.bajtokbol(e.gml)
        for f in b.tipusu("FOLDRESZLETEK"):
            if f.geobj_id:
                forras.setdefault(f.geobj_id, e.gml)
    ossz["figyelmeztetesek"] = figy
    return a, forras, ossz


# ------------------------------------------------------------------ szétosztás
def szetosztas(a, kimappa, alapnev, forras=None):
    """Földrészletenként külön változási állomány: az adott földrészlet új szolgalmi jogi területei és a hozzájuk
    tartozó új részletpontok, a földrészlet saját adatszolgáltatására építve (forras: {GEOBJ_ID: GML bájtok}; ha
    nincs, az áttekintő állomány az alap). Vissza: [(hrsz, út, objektumszám)]."""
    from . import allomany as EA
    valt = a.valtozasok()
    mas = [o for o in valt["uj"] + valt["modositott"] if o.tipus not in ("SZOLGALMI_JOG_TERULET", "RESZLETPONTOK")]
    if mas or valt["torolt"]:
        raise ValueError("Az áttekintő állományban a vezetékjogon kívül más változás is van (pl. földrészlet, épület), "
                         "ezt a szétosztás nem tudja földrészletekre bontani. Megoldás: a többi változást külön "
                         "állományban készítsd el; az áttekintőben csak a vezetékjog legyen.")
    szolg = uj_szolgalmi(a)
    if not szolg:
        raise ValueError("Nincs új szolgalmi jogi terület az állományban. Megoldás: előbb hozd létre a sávot (Vezetékjog parancs a kijelölt nyomvonalra).")
    uj_pontok = [o for o in a.tipusu("RESZLETPONTOK") if a.allapot(o) == "uj" and o.geometria]
    csoport = {}
    for o in szolg:
        csoport.setdefault(o.teljes_hrsz, []).append(o)
    os.makedirs(kimappa, exist_ok=True)
    ki = []
    for k, objok in csoport.items():
        frsz = next((f for f in a.tipusu("FOLDRESZLETEK") if f.teljes_hrsz == k), None)
        src = (forras or {}).get(frsz.geobj_id if frsz is not None else None)
        if src:
            b = EA.Allomany.bajtokbol(src)
        else:                                         # az áttekintőből: az új objektumok kimaradnak, majd újra be
            b = EA.Allomany.bajtokbol(a.bajtok())
            for o in list(b.objektumok):
                if o.tipus in ("SZOLGALMI_JOG_TERULET", "RESZLETPONTOK") and b.allapot(o) == "uj":
                    b.torol(o)
            b = EA.Allomany.bajtokbol(b.bajtok())
        meglevo = {(round(o.geometria[0], 2), round(o.geometria[1], 2)) for o in b.tipusu("RESZLETPONTOK")
                   if o.geometria}
        tor = set()
        for o in objok:
            mezok = {m.nev: o.get(m.nev) for m in o.t.adatmezok if o.get(m.nev) is not None}
            b.uj("SZOLGALMI_JOG_TERULET", mezok, o.geometria)
            tor |= {(round(e, 2), round(n, 2)) for e, n in GE.toresponotok(o.geometria)}
        n_pont = 0
        for p in uj_pontok:
            q = (round(p.geometria[0], 2), round(p.geometria[1], 2))
            if q in tor and q not in meglevo and not _kozel(meglevo, q):
                mezok = {m.nev: p.get(m.nev) for m in p.t.adatmezok if p.get(m.nev) is not None}
                b.uj("RESZLETPONTOK", mezok, p.geometria)
                meglevo.add(q)
                n_pont += 1
        hrsz = objok[0].get("HRSZ") or "x"
        ut = os.path.join(kimappa, f"{alapnev}_{hrsz.replace('/', '_')}.gml")
        b.ment(ut)
        ki.append((hrsz, ut, len(objok) + n_pont))
    return ki


def _kozel(halmaz, q, tur=0.01):
    return any(abs(e - q[0]) <= tur and abs(n - q[1]) <= tur for e, n in halmaz)
