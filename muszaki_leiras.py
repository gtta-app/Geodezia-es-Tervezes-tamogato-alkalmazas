# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Műszaki leírás készítése tervrajzból (DXF; DWG a CAD-programmal DXF-fé alakítva).

1. Kinyerés (kinyer): rétegprofil szerint – melyik réteg / blokk mit jelent (gerinc, légkábel, oszlop, akna, helyrajzi
   szám…) – a vonalas elemek hossza, a blokkok / pontok darabszáma, a helyrajzi számok és utcanevek, a kiterjedés, és a
   tervezett nyomvonal keresztezései a meglévő közművekkel és a közutakkal.
2. Szöveg (tartalom): a leírás fejezetei szabályalapúan, csak a rajzból kiolvasott adatokból és a megadott mezőkből
   (AI nem kell; semmit nem talál ki – ami nincs a rajzban, az nem kerül a szövegbe).
3. Dokumentum (keszit): a felhasználó saját Word-mintájába ({{mező}} helyőrzők; a {{tartalom}}, {{mennyisegek}},
   {{hrsz_tabla}}, {{keresztezesek}} bekezdés helyére a megfelelő fejezet / táblázat kerül), vagy minta nélkül egy
   semleges alapformába.
Leírástípusok: tervezési (hírközlési / közmű-nyomvonal), geodéziai (bemérés, felmérés), általános (mennyiségek)."""
import datetime, fnmatch, math, os, re, zipfile
from pathlib import Path
from xml.sax.saxutils import escape

os.environ.setdefault("EZDXF_DISABLE_C_EXT", "1")

# kategória: (felirat, fajta: hossz / darab / szoveg / kozmu / ut, alap rétegminták)
KATEGORIAK = {
    "gerinc": ("Gerinc-nyomvonal", "hossz", ["*gerinc*"]),
    "leagazas": ("Leágazás", "hossz", ["*leag*", "*leág*"]),
    "legkabel": ("Légkábel", "hossz", ["*légkáb*", "*legkab*", "*lég_káb*", "*leg_kab*"]),
    "foldkabel": ("Földkábel", "hossz", ["*földkáb*", "*foldkab*", "*föld_káb*", "*fold_kab*"]),
    "alepitmeny": ("Alépítmény", "hossz", ["*alép*", "*alep*"]),
    "vedocso": ("Védőcső", "hossz", ["*védőcs*", "*vedocs*", "*kpe*"]),
    "oszlop": ("Oszlop", "darab", ["*oszlop*"]),
    "akna": ("Akna", "darab", ["*akna*"]),
    "kotes": ("Kötés, kötődoboz", "darab", ["*kötés*", "*kotes*", "*kötőd*", "*kotod*"]),
    "szekreny": ("Szekrény, elosztó", "darab", ["*szekr*", "*eloszt*"]),
    "igenyhely": ("Igényhely, végpont", "darab", ["*igényhely*", "*igenyhely*", "*végpont*", "*vegpont*"]),
    "meres_pont": ("Mért / számozott pont", "darab", ["*pont*", "*psz*"]),
    "hrsz": ("Helyrajzi szám felirat", "szoveg", ["*hrsz*", "*helyrajz*"]),
    "utca": ("Utcanév felirat", "szoveg", ["*utca*", "*közter*", "*kozter*", "*utcanev*"]),
    "kozmu": ("Meglévő közmű", "kozmu", ["*gáz*", "*gaz*", "*víz*", "*viz*", "*csatorn*", "*villamos*", "*elektr*",
                                         "*hírközl*", "*hirkozl*", "*távhő*", "*tavho*", "*közmű*", "*kozmu*"]),
    "ut": ("Közút (burkolat, tengely)", "ut", ["*útburk*", "*utburk*", "*burkolat*", "*úttengely*", "*uttengely*",
                                              "*közút*", "*kozut*"]),
}
NYOMVONAL = ("gerinc", "leagazas", "legkabel", "foldkabel", "alepitmeny")
# a tervezett elemek (hossz, darab) közé nem számít: meglévő közmű e-közmű-kódos rétegen (pl. „HI1_…”, „2CON_HI1_…”,
# „MTA_EL1_…”), nyilvántartott (leltári) elem, felirat – ezek a „meglévő közmű” kategóriába tartozhatnak
NEM_TERV = re.compile(r"^(?:mta_|2con_|\d?con_)?[a-z]{2}\d+_|felirat|_text\b|^_?inv_|_inv_|^inv\b", re.I)
ALAP_PROFIL = {k: list(v[2]) for k, v in KATEGORIAK.items()}
HRSZ_RE = re.compile(r"^\s*(?:hrsz\.?:?\s*)?(0?\d{1,6}(?:/\d{1,4}){0,2}(?:/[A-Z])?)\s*$", re.I)

TIPUSOK = {
    "tervezes": "Tervezési műszaki leírás",
    "geodezia": "Geodéziai műszaki leírás",
    "altalanos": "Általános műszaki leírás (mennyiségek)",
}
# a felületen kitölthető mezők: kulcs, felirat
MEZOK = [("projekt", "Projekt (terv) megnevezése"), ("megrendelo", "Megrendelő / megbízó"),
         ("beruhazo", "Beruházó"), ("munkaszam", "Munkaszám"), ("telepules", "Település"),
         ("tervezo", "Tervező / készítő neve"), ("jogosultsag", "Jogosultság (kamarai szám)"),
         ("alapadatok", "Felhasznált alapadatok"), ("megjegyzes", "Egyéb megjegyzés")]


class Hiba(Exception):
    pass


# ================================================================== kinyerés
def _illik(nev, mintak):
    n = (nev or "").lower()
    return any(fnmatch.fnmatchcase(n, m.lower()) for m in mintak)


def kategoria(reteg, profil, blokk=None, fajtak=None):
    """A réteg (vagy a blokk neve) melyik kategóriába tartozik – az első illeszkedő a KATEGORIAK sorrendjében."""
    terv_kizart = bool(NEM_TERV.search(reteg or ""))
    for k, (_, fajta, _) in KATEGORIAK.items():
        if fajtak and fajta not in fajtak:
            continue
        if terv_kizart and fajta in ("hossz", "darab"):
            continue
        m = profil.get(k) or []
        if _illik(reteg, m) or (blokk and _illik(blokk, m)):
            return k
    return None


def _hossz_pontok(e):
    from ezdxf import path as P
    try:
        pts = [(v.x, v.y) for v in P.make_path(e).flattening(0.05)]
    except Exception:
        return 0.0, []
    return sum(math.dist(a, b) for a, b in zip(pts, pts[1:])), pts


def _szoveg(e):
    t = e.dxftype()
    if t == "TEXT":
        return e.dxf.text
    if t == "MTEXT":
        return e.plain_text()
    if t == "ATTRIB":
        return e.dxf.text
    return ""


def megnyit(ut, naplo=lambda s: None):
    import ezdxf
    if Path(ut).suffix.lower() == ".dwg":
        import kituzes
        naplo("DWG átalakítása DXF-fé a CAD-programmal…")
        try:
            ut = kituzes.dwg_dxf(ut)
        except kituzes.Hiba as e:
            raise Hiba(str(e)) from e
    try:
        return ezdxf.readfile(ut)
    except (OSError, ezdxf.DXFError) as e:
        raise Hiba(f"A rajz nem olvasható: {e}") from e


def kinyer(ut, profil=None, naplo=lambda s: None, doc=None):
    """Az adatok kinyerése a rajzból. Vissza: dict (hossz, darab, retegenként, hrsz, utcak, keresztezesek, kiterjedes)."""
    profil = {k: list(v) for k, v in (profil or ALAP_PROFIL).items()}
    doc = doc or megnyit(ut, naplo)
    msp = doc.modelspace()
    hossz = {k: 0.0 for k, v in KATEGORIAK.items() if v[1] == "hossz"}
    darab = {k: 0 for k, v in KATEGORIAK.items() if v[1] == "darab"}
    reteg_hossz, blokk_db = {}, {}
    hrsz, utcak = set(), set()
    nyomvonal_vonalak, kozmu_vonalak, ut_vonalak = [], [], []
    xs, ys = [], []
    for e in msp:
        t = e.dxftype()
        reteg = e.dxf.get("layer", "0")
        if t in ("LINE", "LWPOLYLINE", "POLYLINE", "ARC", "SPLINE", "ELLIPSE"):
            k = kategoria(reteg, profil, fajtak=("hossz", "kozmu", "ut"))
            if not k:
                continue
            h, pts = _hossz_pontok(e)
            if len(pts) < 2:
                continue
            xs += [p[0] for p in pts]
            ys += [p[1] for p in pts]
            fajta = KATEGORIAK[k][1]
            if fajta == "hossz":
                hossz[k] += h
                reteg_hossz[(k, reteg)] = reteg_hossz.get((k, reteg), 0.0) + h
                if k in NYOMVONAL:
                    nyomvonal_vonalak.append((pts, k))
            elif fajta == "kozmu":
                kozmu_vonalak.append((pts, reteg))
            else:
                ut_vonalak.append((pts, reteg))
        elif t in ("INSERT", "POINT", "CIRCLE"):
            nev = e.dxf.name if t == "INSERT" else ""
            k = kategoria(reteg, profil, blokk=nev, fajtak=("darab",))
            if t == "INSERT":
                for a in e.attribs:                           # helyrajzi szám blokk-attribútumban
                    s = _szoveg(a)
                    if kategoria(reteg, profil, blokk=nev, fajtak=("szoveg",)) == "hrsz" and HRSZ_RE.match(s or ""):
                        hrsz.add(HRSZ_RE.match(s).group(1))
            if k:
                darab[k] += 1
                blokk_db[(k, nev or t)] = blokk_db.get((k, nev or t), 0) + 1
                p = e.dxf.insert if t == "INSERT" else (e.dxf.location if t == "POINT" else e.dxf.center)
                xs.append(p.x)
                ys.append(p.y)
        elif t in ("TEXT", "MTEXT"):
            k = kategoria(reteg, profil, fajtak=("szoveg",))
            s = (_szoveg(e) or "").strip()
            if not s or not k:
                continue
            if k == "hrsz":
                m = HRSZ_RE.match(s)
                if m:
                    hrsz.add(m.group(1))
            elif k == "utca" and len(s) <= 60 and not s.replace(" ", "").isdigit():
                utcak.add(re.sub(r"\s+", " ", s))
    kereszt = keresztezesek(nyomvonal_vonalak, kozmu_vonalak, ut_vonalak)
    kit = None
    if xs:
        kit = (min(xs), min(ys), max(xs), max(ys))
    return {"hossz": hossz, "darab": darab, "reteg_hossz": reteg_hossz, "blokk_db": blokk_db,
            "hrsz": sorted(hrsz, key=_hrsz_kulcs), "utcak": sorted(utcak), "keresztezesek": kereszt,
            "kiterjedes": kit, "profil": profil, "fajl": str(ut)}


def _hrsz_kulcs(h):
    """Rendezési kulcs: 12 < 12/3 < 12/10 < 13 < 0123 (külterület a végén); vegyes alakú feliratnál sem hibázik."""
    reszek = [int(x) if x.isdigit() else -1 for x in h.split("/")][:3]
    return (1 if h.startswith("0") else 0, tuple(reszek + [-1] * (3 - len(reszek))), h)


def keresztezesek(nyom, kozmu, utak, tures=0.5):
    """A tervezett nyomvonal metszéspontjai a meglévő közművekkel és a közutakkal (0,5 m-en belül egynek számít)."""
    if not nyom or not (kozmu or utak):
        return []
    from shapely.geometry import LineString, MultiPoint, Point
    from shapely.strtree import STRtree
    ny = [(LineString(p), k) for p, k in nyom if len(p) >= 2]
    ki = []
    for fajta, lista in (("közmű", kozmu), ("közút", utak)):
        geom = [LineString(p) for p, _ in lista if len(p) >= 2]
        if not geom:
            continue
        fa = STRtree(geom)
        for g, k in ny:
            for i in fa.query(g):
                x = g.intersection(geom[int(i)])
                pts = [x] if isinstance(x, Point) else list(x.geoms) if isinstance(x, MultiPoint) else []
                for p in pts:
                    if all(math.dist((p.x, p.y), (q["x"], q["y"])) > tures for q in ki
                           if q["fajta"] == fajta and q["mit"] == lista[int(i)][1]):
                        ki.append({"fajta": fajta, "mit": lista[int(i)][1], "nyomvonal": KATEGORIAK[k][0],
                                   "x": p.x, "y": p.y})
    ki.sort(key=lambda q: (q["fajta"], q["x"], q["y"]))
    return ki


# ================================================================== szöveg
def hu(v, n=0):
    s = f"{v:,.{n}f}".replace(",", " ").replace(".", ",")
    return s


def mezok_ertekei(adat, mezok):
    """A sablon helyőrzőinek értékei: a megadott mezők + a rajzból számolt adatok."""
    d = dict(mezok)
    ma = datetime.date.today()
    d.setdefault("kelt", f"{ma.year}. {ma.month:02d}. {ma.day:02d}.")
    nyom = sum(adat["hossz"].get(k, 0.0) for k in NYOMVONAL)
    d["osszes_hossz"] = f"{hu(nyom)} m"
    for k, v in adat["hossz"].items():
        d[f"hossz_{k}"] = f"{hu(v)} m"
    for k, v in adat["darab"].items():
        d[f"db_{k}"] = f"{v} db"
    d["hrsz_db"] = str(len(adat["hrsz"]))
    if d.get("telepules"):                              # a település közműszolgáltatói (tájékoztató adatbázis)
        import szolgaltatok as SZ
        t = SZ.telepules(d["telepules"])
        d.setdefault("szolgaltatok", SZ.szoveg(d["telepules"]) or "–")
        for ag in SZ.AGAZATOK:
            d.setdefault(f"szolg_{ag}", ", ".join(t.get(ag, [])) or "–")
    d["hrsz_lista"] = ", ".join(adat["hrsz"]) or "–"
    d["utcak"] = ", ".join(adat["utcak"]) or "–"
    kk = adat["keresztezesek"]
    d["keresztezes_kozmu_db"] = str(sum(1 for q in kk if q["fajta"] == "közmű"))
    d["keresztezes_kozut_db"] = str(sum(1 for q in kk if q["fajta"] == "közút"))
    if adat["kiterjedes"]:
        x0, y0, x1, y1 = adat["kiterjedes"]
        d["kiterjedes"] = f"{hu(x1 - x0)} m × {hu(y1 - y0)} m"
    else:
        d["kiterjedes"] = "–"
    return d


def mennyisegek(adat):
    """A mennyiségi táblázat sorai: (megnevezés, mennyiség, egység) – csak a rajzban szereplő tételek."""
    sorok = []
    for k, v in adat["hossz"].items():
        if v > 0:
            sorok.append((KATEGORIAK[k][0], hu(v, 1), "m"))
    for k, v in adat["darab"].items():
        if v > 0:
            sorok.append((KATEGORIAK[k][0], str(v), "db"))
    return sorok


def tartalom(adat, tipus, mezok):
    """A leírás fejezetei: [(cím, [bekezdés, …], táblázat vagy None)] – csak a rajzból adódó tényekből."""
    d = mezok_ertekei(adat, mezok)
    hossz, darab = adat["hossz"], adat["darab"]
    tel = d.get("telepules") or "a tervezési területen"
    hely = []
    if d.get("telepules"):
        hely.append(f"A munka helyszíne: {d['telepules']}.")
    if adat["utcak"]:
        hely.append("Érintett közterületek: " + ", ".join(adat["utcak"]) + ".")
    if adat["hrsz"]:
        hely.append(f"A rajzon {len(adat['hrsz'])} helyrajzi szám szerepel: " + ", ".join(adat["hrsz"][:80])
                    + (" …" if len(adat["hrsz"]) > 80 else "") + ".")
    if adat["kiterjedes"]:
        hely.append(f"A rajzi elemek kiterjedése {d['kiterjedes']} (EOV).")
    fejezetek = []
    if tipus == "tervezes":
        elozmeny = []
        if d.get("megrendelo") or d.get("projekt"):
            elozmeny.append(f"{d.get('megrendelo') or 'A megbízó'} megbízásából elkészült a(z) "
                            f"{d.get('projekt') or 'tárgyi'} terve {('(' + d['telepules'] + ')') if d.get('telepules') else ''}."
                            .replace(" .", "."))
        if d.get("beruhazo"):
            elozmeny.append(f"Beruházó: {d['beruhazo']}.")
        if d.get("alapadatok"):
            elozmeny.append(f"Felhasznált alapadatok: {d['alapadatok']}.")
        fejezetek.append(("Előzmények, megbízás", elozmeny or ["–"], None))
        fejezetek.append(("A létesítmény helye", hely or ["–"], None))
        mm = []
        nyom = sum(hossz.get(k, 0.0) for k in NYOMVONAL)
        if nyom:
            mm.append(f"A tervezett nyomvonal teljes hossza {hu(nyom)} m.")
        for k in NYOMVONAL + ("vedocso",):
            if hossz.get(k):
                mm.append(f"{KATEGORIAK[k][0]}: {hu(hossz[k])} m.")
        for k, v in darab.items():
            if v and k != "meres_pont":
                mm.append(f"{KATEGORIAK[k][0]}: {v} db.")
        fejezetek.append(("Tervezett műszaki megoldás", mm or ["A rajzon nem találtam a profil szerinti tervezett elemet."],
                          None))
        fejezetek.append(("Mennyiségek", [], [("Megnevezés", "Mennyiség", "Egység")] + mennyisegek(adat)))
        kk = adat["keresztezesek"]
        kp = []
        km = [q for q in kk if q["fajta"] == "közmű"]
        ku = [q for q in kk if q["fajta"] == "közút"]
        if km:
            szerint = {}
            for q in km:
                szerint[q["mit"]] = szerint.get(q["mit"], 0) + 1
            kp.append(f"A tervezett nyomvonal {len(km)} helyen keresztez meglévő közművet ("
                      + ", ".join(f"{n}: {v}" for n, v in sorted(szerint.items())) + ").")
        if ku:
            kp.append(f"A tervezett nyomvonal {len(ku)} helyen keresztez közutat.")
        if kk:
            kp.append("A keresztezéseknél és megközelítéseknél a vonatkozó szabványok és az érintett üzemeltetők "
                      "előírásai szerinti védőtávolságokat be kell tartani; a meglévő közművek helyét kivitelezés előtt "
                      "kutatóárokkal kell tisztázni.")
        else:
            kp.append("A rajz alapján a tervezett nyomvonal meglévő közművet és közutat nem keresztez (a rajzon "
                      "ábrázolt elemek szerint).")
        fejezetek.append(("Keresztezések, megközelítések", kp,
                          [("Sorszám", "Keresztezett elem", "Nyomvonal", "EOV Y", "EOV X")] +
                          [(str(i), f"{q['fajta']} – {q['mit']}", q["nyomvonal"], hu(q["x"], 2), hu(q["y"], 2))
                           for i, q in enumerate(kk, 1)] if kk else None))
        if d.get("telepules"):
            import szolgaltatok as SZ
            t = SZ.telepules(d["telepules"])
            if t:
                fejezetek.append(("Közműszolgáltatók",
                                  [f"A település ({d['telepules']}) közműszolgáltatói a nyilvános működési engedélyek "
                                   "alapján (tájékoztató adat; a pontos üzemeltetőt a közmű-adatszolgáltatás adja meg):"],
                                  [("Ágazat", "Szolgáltató")] + [(SZ.AGAZATOK[a].capitalize(), ", ".join(t[a]))
                                                                 for a in SZ.AGAZATOK if t.get(a)]))
        fejezetek.append(("Érintett ingatlanok",
                          [f"A rajzon szereplő helyrajzi számok ({len(adat['hrsz'])} db): " + d["hrsz_lista"] + "."]
                          if adat["hrsz"] else ["A rajzon nem találtam helyrajzi szám feliratot."], None))
        fejezetek.append(("Munkavédelem, környezetvédelem",
                          ["A kivitelezés során a vonatkozó munkavédelmi, tűzvédelmi és környezetvédelmi előírásokat be "
                           "kell tartani. A munkaterületet a közlekedés biztonsága érdekében ki kell táblázni; a "
                           "keletkező hulladékot az előírások szerint kell kezelni, a burkolatokat és a zöldfelületet "
                           "eredeti állapotában kell helyreállítani."], None))
    elif tipus == "geodezia":
        fejezetek.append(("A munka tárgya",
                          [f"{d.get('projekt') or 'A tárgyi munka'} geodéziai munkarészei"
                           + (f" – megbízó: {d['megrendelo']}." if d.get("megrendelo") else ".")], None))
        fejezetek.append(("A munka helye", hely or ["–"], None))
        fejezetek.append(("Felhasznált alapadatok", [d.get("alapadatok") or "A megbízótól kapott szakági terv."], None))
        pont = darab.get("meres_pont", 0)
        mm = ["A koordináták egységes országos vetületi rendszerben (EOV), a magasságok balti alapszintű (EOMA) "
              "rendszerben értendők."]
        if pont:
            mm.append(f"A rajzon {pont} mért / számozott pont szerepel.")
        nyom = sum(hossz.get(k, 0.0) for k in NYOMVONAL)
        if nyom:
            mm.append(f"A bemért / ábrázolt nyomvonal hossza összesen {hu(nyom)} m.")
        fejezetek.append(("A munka leírása", mm, None))
        fejezetek.append(("Mennyiségek", [], [("Megnevezés", "Mennyiség", "Egység")] + mennyisegek(adat)))
    else:
        fejezetek.append(("A létesítmény helye", hely or ["–"], None))
        fejezetek.append(("Mennyiségek", [], [("Megnevezés", "Mennyiség", "Egység")] + mennyisegek(adat)))
    if d.get("megjegyzes"):
        fejezetek.append(("Egyéb", [d["megjegyzes"]], None))
    return fejezetek


# ================================================================== dokumentum
def _xml_fejezetek(fejezetek, szamoz=True):
    import sablonok as SB
    x = ""
    for i, (cim, bek, tabla) in enumerate(fejezetek, 1):
        x += SB._p(f"{i}. {cim}" if szamoz else cim, True, 12, ter_utan=80)
        for b in bek:
            x += SB._p(b, igazit="both")
        if tabla and len(tabla) > 1:
            n = len(tabla[0])
            szel = {3: [5200, 2000, 2000], 5: [900, 3300, 2000, 1500, 1500]}.get(n, [9200 // n] * n)
            x += SB._tabla([list(s) for s in tabla], szel, fejlec=True) + SB._p("")
    return x


def _tabla_xml(sorok):
    import sablonok as SB
    if not sorok or len(sorok) < 2:
        return SB._p("–")
    n = len(sorok[0])
    szel = {3: [5200, 2000, 2000], 5: [900, 3300, 2000, 1500, 1500], 2: [3000, 6200]}.get(n, [9200 // n] * n)
    return SB._tabla([list(s) for s in sorok], szel, fejlec=True)


def blokkok(adat, tipus, mezok):
    """A bekezdés-helyőrzők tartalma (OOXML): {{tartalom}}, {{mennyisegek}}, {{hrsz_tabla}}, {{keresztezesek}}."""
    fej = tartalom(adat, tipus, mezok)
    kk = adat["keresztezesek"]
    return {
        "tartalom": _xml_fejezetek(fej),
        "mennyisegek": _tabla_xml([("Megnevezés", "Mennyiség", "Egység")] + mennyisegek(adat)),
        "hrsz_tabla": _tabla_xml([("Sorszám", "Helyrajzi szám")] + [(str(i), h) for i, h in enumerate(adat["hrsz"], 1)]),
        "keresztezesek": _tabla_xml([("Sorszám", "Keresztezett elem", "Nyomvonal", "EOV Y", "EOV X")] +
                                    [(str(i), f"{q['fajta']} – {q['mit']}", q["nyomvonal"], hu(q["x"], 2), hu(q["y"], 2))
                                     for i, q in enumerate(kk, 1)]),
    }


BLOKK_MEZOK = ("tartalom", "mennyisegek", "hrsz_tabla", "keresztezesek")


def elerheto_mezok():
    """A sablonban használható helyőrzők listája (a felületen és a súgóban)."""
    ki = [(k, f) for k, f in MEZOK] + [("kelt", "Keltezés"), ("osszes_hossz", "A tervezett nyomvonal teljes hossza"),
                                        ("hrsz_db", "Helyrajzi számok darabszáma"), ("hrsz_lista", "Helyrajzi számok"),
                                        ("utcak", "Érintett közterületek"), ("kiterjedes", "A rajz kiterjedése"),
                                        ("keresztezes_kozmu_db", "Közmű-keresztezések száma"),
                                        ("keresztezes_kozut_db", "Közút-keresztezések száma"),
                                        ("szolgaltatok", "A település közműszolgáltatói (egy mondatban)"),
                                        ("szolg_aram", "Villamosenergia-szolgáltató"), ("szolg_gaz", "Földgázszolgáltató"),
                                        ("szolg_ivoviz", "Ivóvíz-szolgáltató"), ("szolg_szennyviz", "Szennyvíz-szolgáltató")]
    ki += [(f"hossz_{k}", f"{v[0]} hossza") for k, v in KATEGORIAK.items() if v[1] == "hossz"]
    ki += [(f"db_{k}", f"{v[0]} darabszáma") for k, v in KATEGORIAK.items() if v[1] == "darab"]
    ki += [("ceg", "Cégnév"), ("ceg_fejlec", "Fejléc-név"), ("ceg_cim", "Székhely"), ("kelt_hely", "Keltezés helye")]
    ki += [(k, {"tartalom": "A teljes generált szöveg (külön bekezdésben)", "mennyisegek": "Mennyiségi táblázat "
            "(külön bekezdésben)", "hrsz_tabla": "Helyrajzi számok táblázata (külön bekezdésben)",
            "keresztezesek": "Keresztezések táblázata (külön bekezdésben)"}[k]) for k in BLOKK_MEZOK]
    return ki


def keszit(adat, tipus, mezok, ki, sablon=None, ceg=None):
    """A műszaki leírás (docx). sablon: a felhasználó Word-mintája helyőrzőkkel; nélküle semleges alapforma.
    Vissza: {'fajl', 'hianyzo_mezok' (a sablonban kitöltetlenül maradt helyőrzők)}."""
    import sablonok as SB
    ertek = dict(ceg or {})
    if ertek.get("ceg") and not ertek.get("ceg_fejlec"):
        ertek["ceg_fejlec"] = ertek["ceg"].upper()
    ertek.update({k: v for k, v in mezok.items() if v})
    ertek = mezok_ertekei(adat, ertek)
    blokk = blokkok(adat, tipus, ertek)
    Path(ki).parent.mkdir(parents=True, exist_ok=True)
    if sablon:
        _sablon_kitolt(sablon, ki, ertek, blokk)
    else:
        cim = TIPUSOK.get(tipus, "Műszaki leírás").split(" (")[0].upper()
        fej = [["Készítő:", (ertek.get("ceg_fejlec", "") + " " + ertek.get("ceg_cim", "")).strip() or "–"]]
        for k, f in (("projekt", "Projekt (terv) megnevezése:"), ("megrendelo", "Megrendelő:"), ("beruhazo", "Beruházó:"),
                     ("munkaszam", "Munkaszám:"), ("telepules", "Település:")):
            if ertek.get(k):
                fej.append([f, ertek[k]])
        torzs = (SB._p(cim, True, 16, "center", 240) + SB._tabla(fej, [3400, 5800]) + SB._p("") + blokk["tartalom"] +
                 SB._p("") + SB._p(f"Kelt: {ertek.get('kelt_hely') or ertek.get('telepules') or ''}, {ertek['kelt']}"
                                   .replace(": , ", ": ")) +
                 SB._alairas(ertek.get("tervezo") or "", ("Jogosultság: " + ertek["jogosultsag"]) if ertek.get("jogosultsag")
                             else "készítő"))
        _docx_ir(ki, torzs)
    hianyzo = sorted(set(re.findall(r"\{\{(\w+)\}\}", " ".join(SB.docx_bekezdesek(ki)))))
    return {"fajl": str(ki), "hianyzo_mezok": hianyzo}


def _docx_ir(cel, torzs):
    import sablonok as SB
    tmp = Path(cel).with_suffix(".tmp.docx")
    SB.alap_docx("Műszaki_leírás", tmp)
    with zipfile.ZipFile(tmp) as z:
        reszek = {n: z.read(n) for n in z.namelist()}
    x = reszek["word/document.xml"].decode("utf-8")
    eleje = x.index("<w:body>") + len("<w:body>")
    vege = x.index("<w:sectPr")
    reszek["word/document.xml"] = (x[:eleje] + torzs + x[vege:]).encode("utf-8")
    with zipfile.ZipFile(cel, "w", zipfile.ZIP_DEFLATED) as z:
        for n, d in reszek.items():
            z.writestr(n, d)
    tmp.unlink(missing_ok=True)


def _sablon_kitolt(sablon, ki, ertek, blokk):
    """A Word-minta kitöltése: a bekezdés-helyőrzők ({{tartalom}} …) helyére egész fejezet / táblázat, a többi
    helyőrző helyére szöveg (a minta formázása megmarad)."""
    import bemeres as B
    kozbenso = Path(ki).with_suffix(".tmp.docx")
    with zipfile.ZipFile(sablon) as zin, zipfile.ZipFile(kozbenso, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename == "word/document.xml":
                x = data.decode("utf-8")

                def bek(m):
                    s = B.bekezdes_szoveg(m.group(0)).strip()
                    for k in BLOKK_MEZOK:
                        if s == "{{" + k + "}}":
                            return blokk[k]
                    return m.group(0)
                data = B.P_RE.sub(bek, x).encode("utf-8")
            elif item.filename == "docProps/core.xml":
                c = data.decode("utf-8")
                data = re.sub(r"<(dc:creator|cp:lastModifiedBy)>[^<]*</\1>", r"<\1></\1>", c).encode("utf-8")
            zout.writestr(item, data)
    cserek = [("{{" + k + "}}", str(v)) for k, v in ertek.items() if isinstance(v, (str, int, float))]
    try:
        B.docx_kitolt(str(kozbenso), str(ki), cserek)
    finally:
        kozbenso.unlink(missing_ok=True)


def mintabol_sablon(minta, cel, ertekek):
    """Egy kész (kitöltött) műszaki leírásból sablon: a megadott szövegek helyére a helyőrzők kerülnek.
    ertekek: {mező: a mintában szereplő szöveg}. Vissza: {mező: találatok száma}."""
    import sablonok as SB
    return SB.docx_jelol(minta, cel, ertekek)
