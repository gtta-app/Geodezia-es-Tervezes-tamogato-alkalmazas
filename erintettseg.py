# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Helyrajzi szám-érintettség: mely telkeket keresztezi a tervezett nyomvonal, mekkora hosszban és a védősávon
belül mekkora területen – szelvény szerint rendezve. Szigorú: helyrajzi számot soha nem találgat.

A módszer
1. A DXF-ből a megadott rétegmintákra (fnmatch, kis-/nagybetű nem számít) illeszkedő rétegekről beolvassa
   - a telekhatárokat (LINE, LWPOLYLINE, POLYLINE, ARC – az íveket sűrű töréspontokkal közelítve),
   - a hrsz-feliratokat (TEXT, MTEXT és blokkok attribútumai, ha a szöveg hrsz-alakú: 123, 123/4, 0123/45, 123/4/A),
   - a nyomvonalat (LINE, LWPOLYLINE, POLYLINE).
2. Topológia: a tűrésen (alapból 3 cm) belüli végpontokat egy pontba vonja, a más vonal közelében végződő vonal
   végpontját a másik vonalba illeszti (shapely snap), majd az egész hálózatot csomópontosítja (unary_union).
3. Utcai lezárás (nem kötelező): a nyomvonal környékének OpenStreetMap-útvonalait EOV-ba számítja, utcaszélességre
   pufferolja, és a puffer körvonalát – csak a már zárt telkeken kívül – a hálózathoz adja, így az utcafronton nyitva
   maradt tömbök is bezáródnak. Hálózati vagy adat-hiba esetén figyelmeztetéssel OSM nélkül folytatja.
4. A hálózatból sokszögek képződnek (polygonize). Minden sokszögben megszámolja a hrsz-feliratokat:
   pontosan egy → érvényes telek; nulla → közterület (OSM), ha területének legalább fele az utcapufferben van,
   egyébként hiba („nincs helyrajzi szám”); kettő vagy több → hiba („több helyrajzi szám: …”), választás nélkül.
5. Nyomvonal: a vonalakat összefűzi, köré védősávot (alapból 1 m-es fél szélesség) számít; telkenként a nyomvonal
   telken belüli hossza, a védősáv telken belüli területe, valamint a szelvény-tól/-ig (a metszet pontjainak vetülete a
   nyomvonalra; több részből álló nyomvonalnál a részek hossza összeadódik).
   A hibás sokszögeket és a zárt telken kívül haladó szakaszokat „ellenőrizendő” tételként adja vissza.
6. Kimenetek: Excel-táblázat, DXF-másolat jelölő rétegekkel, KMZ áttekintő.

Az EOV-koordinátáknál a DXF x = EOV Y (kelet), y = EOV X (észak)."""
import fnmatch, json, math, os, re, urllib.error, urllib.parse, urllib.request, zipfile
from collections import Counter
from pathlib import Path
from xml.sax.saxutils import escape

os.environ.setdefault("EZDXF_DISABLE_C_EXT", "1")

import ezdxf
from ezdxf import path as ezpath
import shapely
from shapely.geometry import LineString, MultiLineString, MultiPoint, Point, Polygon
from shapely.ops import linemerge, polygonize, snap, unary_union
from shapely.strtree import STRtree

import geo_io

OSM_OVERPASS_URL = "https://overpass-api.de/api/interpreter"
# nyilvános tartalék lekérdező szerverek (csak ha az előző nem válaszol; szerverenként legfeljebb egy kérés)
OSM_OVERPASS_URLOK = (OSM_OVERPASS_URL, "https://overpass.kumi.systems/api/interpreter",
                      "https://overpass.private.coffee/api/interpreter")
OSM_FELHASZNALO = "GeodeziaTervezes/1.1 (hrsz-erintettseg; OSM-utcak egyszeri lekerdezese)"
OSM_GYORSITOTAR_NAP = 30             # ugyanarra a területre ennyi napig nem kérdez újra
OSM_MIN_SZUNET = 10.0                # s, két élő lekérdezés között legalább
OSM_PIHENO = 300.0                   # s, „túl sok kérés” / túlterhelés után a szerver pihentetése (ha nem ad meg mást)
OSM_MAX_FOK2 = 0.25                  # a befoglaló téglalap legnagyobb területe (fok²; kb. 35 km × 30 km)
OSM_FORRAS = "© OpenStreetMap-közreműködők (ODbL)"
OSM_IDOTULLEPES = 60
OSM_MARGO = 50.0                     # m, a nyomvonal befoglaló téglalapja körül
OSM_KIHAGYOTT = {"footway", "path", "steps", "cycleway", "bridleway", "corridor", "proposed", "construction",
                 "platform", "elevator", "raceway", "bus_stop"}
KOZTERULET_OSM = "közterület (OSM)"
KOZTERULET_RAJZ = "közterület (útréteg)"
OSM_OSSZ_IDO = 75.0                  # s, az OSM-próbálkozások együttes felső korlátja (utána OSM nélkül tovább)
HRSZ_MINTA = re.compile(r"^\d{1,6}(?:/\d{1,5})?(?:/[A-Za-z]{1,2})?$")
RACS = 1e-4                          # m, a csomópontosítás rácsa
IV_TURES = 0.02                      # m, az ívek töréspontos közelítésének legnagyobb eltérése
MIN_HOSSZ = 0.005                    # m, ennél rövidebb metszet nem érintés
MIN_TERULET = 0.005                  # m², ennél kisebb védősáv-metszet nem érintés

PROFIL_KULCSOK = ("telek_retegek", "hrsz_retegek", "nyomvonal_retegek", "utca_retegek")
_JAVASOLT = {
    "hrsz_retegek": ("hrsz", "helyrajzi", "helyrajz"),
    "telek_retegek": ("telek", "foldreszlet", "hatar", "parcel"),
    "nyomvonal_retegek": ("nyomvonal", "tervezett", "terv_", "t_kabel", "t_nyomv", "t_gerinc", "t_alep"),
}
# nem javasolt: meglévő közmű (e-közmű kódos rétegek), nyilvántartott (leltári) elemek, feliratok, településhatár
_NEM_JAVASOLT = re.compile(r"^(?:[a-z]{2}\d+_|mta_|2con_)|felirat|_text|text_|^inv_|_inv_|jelzo|telepules|kulterulet|"
                           r"belterulet|keret|hazszam|cim", re.I)


# ================================================================== koordináta-átszámítás
def wgs84_eov(lat, lon):
    """WGS84 (szélesség°, hosszúság°) → EOV (Y, X), a geo_io.eov_wgs84 Newton-iterációs inverzével
    (numerikus Jacobi-mátrix, a javítás 0,1 mm alá csökkenéséig). Pontossága az eov_wgs84-é (kb. 1 m abszolút),
    de az oda-vissza számítás egyezése 1 mm-en belüli."""
    # kezdőérték: közelítő síkvetület az EOV kezdőpontja körül
    E = 650000.0 + (lon - 19.04857177777778) * 111320.0 * math.cos(math.radians(lat))
    N = 200000.0 + (lat - 47.14439372222222) * 111132.0
    h = 1.0
    for _ in range(30):
        f_lat, f_lon, _z = geo_io.eov_wgs84(E, N)
        r1, r2 = lat - f_lat, lon - f_lon
        a_lat, a_lon, _z = geo_io.eov_wgs84(E + h, N)
        b_lat, b_lon, _z = geo_io.eov_wgs84(E, N + h)
        j11, j12 = (a_lat - f_lat) / h, (b_lat - f_lat) / h
        j21, j22 = (a_lon - f_lon) / h, (b_lon - f_lon) / h
        det = j11 * j22 - j12 * j21
        if det == 0:
            break
        dE = (r1 * j22 - j12 * r2) / det
        dN = (j11 * r2 - j21 * r1) / det
        E += dE
        N += dN
        if math.hypot(dE, dN) < 1e-4:
            break
    return E, N


# ================================================================== DXF-olvasás
def _mintak(m):
    if m is None:
        return []
    if isinstance(m, str):
        m = re.split(r"[;,\n]", m)
    return [s.strip() for s in m if s and s.strip()]


def _illik(reteg, mintak):
    r = (reteg or "").lower()
    return any(fnmatch.fnmatchcase(r, m.lower()) for m in mintak)


def retegek(ut):
    """A DXF modelltérének rétegei: [(rétegnév, {entitástípus: darab}), …] rétegnév szerint rendezve."""
    doc = ezdxf.readfile(str(ut))
    db = {}
    for e in doc.modelspace():
        db.setdefault(e.dxf.layer, Counter())[e.dxftype()] += 1
    for l in doc.layers:                                   # üres rétegek is látszódjanak
        db.setdefault(l.dxf.name, Counter())
    return sorted(((k, dict(v)) for k, v in db.items()), key=lambda t: t[0].lower())


def _ekezet_nelkul(s):
    tabla = str.maketrans("áéíóöőúüűÁÉÍÓÖŐÚÜŰ", "aeiooouuuAEIOOOUUU")
    return s.translate(tabla).lower()


def _fn_escape(s):
    return re.sub(r"([\[\]*?])", r"[\1]", s)


def javasolt_profil(ut):
    """Rétegnév-javaslat a szokásos magyar rétegnevek alapján – csak kiindulás, a felhasználónak ellenőriznie kell."""
    profil = {k: [] for k in PROFIL_KULCSOK}
    for nev, _db in retegek(ut):
        n = _ekezet_nelkul(nev)
        if _NEM_JAVASOLT.search(n) and not any(sz in n for sz in _JAVASOLT["hrsz_retegek"]):
            continue
        for kulcs in ("hrsz_retegek", "telek_retegek", "nyomvonal_retegek"):   # a hrsz-réteg előnyt élvez
            if any(sz in n for sz in _JAVASOLT[kulcs]):
                profil[kulcs].append(_fn_escape(nev))
                break
    return profil


def hrsz_szoveg(s):
    """A felirat hrsz-alakú változata (szóközök nélkül), vagy None, ha nem helyrajzi szám."""
    if not s:
        return None
    t = re.sub(r"\s+", "", str(s))
    return t if HRSZ_MINTA.match(t) else None


def _vonal_pontok(e):
    try:
        p = ezpath.make_path(e)
        pts = [(v.x, v.y) for v in p.flattening(IV_TURES)]
    except Exception:
        return None
    ki = []
    for q in pts:
        if not ki or math.hypot(q[0] - ki[-1][0], q[1] - ki[-1][1]) > 1e-9:
            ki.append(q)
    return ki if len(ki) >= 2 else None


def _szoveg_pont(e):
    d = e.dxf
    if e.dxftype() == "TEXT" and (d.get("halign", 0) or d.get("valign", 0)) and d.hasattr("align_point"):
        p = d.align_point
    else:
        p = d.insert
    return float(p[0]), float(p[1])


def _beolvas(ut, profil):
    doc = ezdxf.readfile(str(ut))
    telek_m = _mintak(profil.get("telek_retegek"))
    hrsz_m = _mintak(profil.get("hrsz_retegek"))
    nyv_m = _mintak(profil.get("nyomvonal_retegek"))
    utca_m = _mintak(profil.get("utca_retegek"))
    telek, nyv, feliratok, utca = [], [], [], []
    for e in doc.modelspace():
        t, reteg = e.dxftype(), e.dxf.layer
        if t in ("LINE", "LWPOLYLINE", "POLYLINE", "ARC"):
            if _illik(reteg, telek_m):
                pts = _vonal_pontok(e)
                if pts:
                    telek.append(LineString(pts))
            if t != "ARC" and _illik(reteg, nyv_m):
                pts = _vonal_pontok(e)
                if pts:
                    nyv.append(LineString(pts))
            if utca_m and _illik(reteg, utca_m):
                pts = _vonal_pontok(e)
                if pts:
                    utca.append(LineString(pts))
        elif t in ("TEXT", "MTEXT") and _illik(reteg, hrsz_m):
            try:
                s = e.plain_text() if t == "MTEXT" else e.dxf.text
            except Exception:
                s = ""
            h = hrsz_szoveg(s)
            if h:
                feliratok.append((h, _szoveg_pont(e)))
        elif t == "INSERT":
            try:
                attribok = list(e.attribs)
            except Exception:
                attribok = []
            for a in attribok:
                if _illik(reteg, hrsz_m) or _illik(a.dxf.layer, hrsz_m):
                    h = hrsz_szoveg(a.dxf.text)
                    if h:
                        p = e.dxf.insert
                        feliratok.append((h, (float(p[0]), float(p[1]))))
                        break
    return telek, nyv, feliratok, utca


# ================================================================== topológia
def _csomopontosit(vonalak, tures):
    """Végpontok összevonása a tűrésen belül, végpont illesztése a közeli vonalba, majd csomópontosítás."""
    if not vonalak:
        return MultiLineString()
    coords = [list(v.coords) for v in vonalak]
    vegek = []
    for c in coords:
        vegek.append(c[0])
        vegek.append(c[-1])
    pontok = [Point(p) for p in vegek]
    fa = STRtree(pontok)
    szulo = list(range(len(vegek)))

    def gyoker(i):
        while szulo[i] != i:
            szulo[i] = szulo[szulo[i]]
            i = szulo[i]
        return i

    for i, p in enumerate(pontok):
        for j in fa.query(p, predicate="dwithin", distance=tures):
            a, b = gyoker(i), gyoker(int(j))
            if a != b:
                szulo[b] = a
    csoport = {}
    for i in range(len(vegek)):
        csoport.setdefault(gyoker(i), []).append(i)
    uj = list(vegek)
    for tagok in csoport.values():
        if len(tagok) > 1:
            x = sum(vegek[i][0] for i in tagok) / len(tagok)
            y = sum(vegek[i][1] for i in tagok) / len(tagok)
            for i in tagok:
                uj[i] = (x, y)
    vonalak2 = []
    for k, c in enumerate(coords):
        c = list(c)
        c[0], c[-1] = uj[2 * k], uj[2 * k + 1]
        if len(c) == 2 and c[0] == c[1]:
            continue
        vonalak2.append(LineString(c))
    # a más vonal közelében végződő vonal: a végpontot a másik vonalba illesztjük (a snap beszúrja csúcsnak)
    vegpontok = [Point(p) for p in dict.fromkeys(uj)]
    fa2 = STRtree(vegpontok)
    illesztett = []
    for v in vonalak2:
        kozel = fa2.query(v, predicate="dwithin", distance=tures)
        if len(kozel):
            v = snap(v, MultiPoint([vegpontok[int(i)] for i in kozel]), tures)
        if v.length > 0:
            illesztett.append(v)
    return shapely.unary_union(illesztett, grid_size=RACS)


def _sokszogek(halo):
    if halo.is_empty:
        return []
    geomok = list(halo.geoms) if hasattr(halo, "geoms") else [halo]
    return [p for p in polygonize(geomok) if p.area > 1e-6]


# ================================================================== OpenStreetMap
def osm_lekerdezes(bbox):
    """Csak az utak (highway) címkéi és töréspontjai – a lehető legkisebb válasz."""
    s, w, n, e = bbox
    return (f'[out:json][timeout:50];way["highway"]({s:.7f},{w:.7f},{n:.7f},{e:.7f});'
            f'out tags geom qt;')


def _osm_mappa():
    m = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "GeodeziaTervezes" / "osm"
    m.mkdir(parents=True, exist_ok=True)
    return m


def _osm_allapot(m):
    try:
        return json.loads((m / "allapot.json").read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return {}


def osm_letoltes(bbox, mappa=None, most=None, _kuldo=None):
    """Udvarias OSM-lekérdezés (dél, nyugat, észak, kelet) befoglalóra; a válasz JSON-ja dict-ként.
    - gyorsítótár: ugyanarra a (kerekített) területre OSM_GYORSITOTAR_NAP napig a mentett választ adja;
    - két élő lekérdezés között legalább OSM_MIN_SZUNET másodperc; túl nagy területre nem kérdez;
    - „túl sok kérés” (429) vagy túlterhelés (502/503/504) esetén a szervert a válasz szerinti ideig (alapból
      OSM_PIHENO) pihenteti, és legfeljebb egyszer próbál egy-egy tartalék szervert; ismétlés nincs.
    Hiba esetén OSError – a hívó OSM nélkül számol tovább."""
    import hashlib, time
    m = Path(mappa) if mappa else _osm_mappa()
    most = time.time() if most is None else most
    s, w, n, e = bbox
    if (n - s) * (e - w) > OSM_MAX_FOK2:
        raise OSError("a terület túl nagy az OSM-lekérdezéshez (a szerver kímélése érdekében)")
    kulcs = hashlib.sha1(("%.4f %.4f %.4f %.4f" % (round(s, 4), round(w, 4), round(n, 4), round(e, 4))).encode()).hexdigest()[:16]
    tar = m / f"{kulcs}.json"
    if tar.exists() and most - tar.stat().st_mtime < OSM_GYORSITOTAR_NAP * 86400:
        try:
            return json.loads(tar.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError):
            pass
    all_ = _osm_allapot(m)
    if most - float(all_.get("utolso", 0)) < OSM_MIN_SZUNET:
        raise OSError(f"az előző OSM-lekérdezés óta {OSM_MIN_SZUNET:.0f} másodpercnél kevesebb telt el – próbálja újra kicsit később")
    adat = urllib.parse.urlencode({"data": osm_lekerdezes(bbox)}).encode("utf-8")
    kezdet = time.monotonic()
    marad = lambda: OSM_OSSZ_IDO - (time.monotonic() - kezdet)
    kuldo = _kuldo or (lambda url: urllib.request.urlopen(urllib.request.Request(
        url, data=adat, headers={"User-Agent": OSM_FELHASZNALO, "Accept": "application/json"}),
        timeout=max(5.0, min(OSM_IDOTULLEPES, marad()))))

    def el_e(url):
        """Gyors állapotkérdés (nem lekérdezés): a nem válaszoló / hibás szervert kihagyja."""
        if _kuldo is not None:
            return True
        try:
            with urllib.request.urlopen(urllib.request.Request(url.replace("/interpreter", "/status"),
                                                               headers={"User-Agent": OSM_FELHASZNALO}), timeout=5) as v:
                v.read(2000)
            return True
        except (urllib.error.URLError, OSError, ValueError):
            return False
    pihen = all_.setdefault("piheno", {})
    hibak = []
    for url in OSM_OVERPASS_URLOK:
        nev = urllib.parse.urlparse(url).hostname
        if float(pihen.get(url, 0)) > most:
            hibak.append(f"{nev}: pihentetve")
            continue
        if marad() < 10:
            hibak.append(f"{nev}: kimaradt (időkorlát)")
            continue
        if not el_e(url):
            pihen[url] = most + OSM_PIHENO
            hibak.append(f"{nev}: nem válaszol")
            continue
        all_["utolso"] = most
        try:
            with kuldo(url) as v:
                nyers = v.read().decode("utf-8")
            valasz = json.loads(nyers)
            if not isinstance(valasz.get("elements"), list):
                raise ValueError("hiányos válasz")
            if "remark" in valasz and "runtime error" in str(valasz["remark"]).lower():
                raise ValueError(str(valasz["remark"])[:120])
            tar.write_text(nyers, encoding="utf-8")
            (m / "allapot.json").write_text(json.dumps(all_), encoding="utf-8")
            return valasz
        except urllib.error.HTTPError as h:
            if h.code in (429, 502, 503, 504):
                try:
                    vart = float(h.headers.get("Retry-After") or OSM_PIHENO)
                except (TypeError, ValueError):
                    vart = OSM_PIHENO
                pihen[url] = most + max(vart, 60.0)
            hibak.append(f"{nev}: HTTP {h.code}")
            if h.code not in (429, 502, 503, 504):
                break                                    # kliensoldali hiba: nem próbálja máshol sem
        except (urllib.error.URLError, OSError, ValueError) as h:
            pihen[url] = most + OSM_PIHENO                  # lassú / nem válaszoló szerver: ezt is pihentetjük
            hibak.append(f"{nev}: {getattr(h, 'reason', h)}")
    try:
        (m / "allapot.json").write_text(json.dumps(all_), encoding="utf-8")
    except OSError:
        pass
    raise OSError("az OSM-szerverek most nem érhetők el (" + "; ".join(hibak) + ")")


def _osm_utcak(nyomvonal, letolto, naplo):
    """Az OSM-útvonalak EOV-vonalakként; hiba esetén kivételt dob (a hívó kezeli)."""
    x0, y0, x1, y1 = nyomvonal.bounds
    x0, y0, x1, y1 = x0 - OSM_MARGO, y0 - OSM_MARGO, x1 + OSM_MARGO, y1 + OSM_MARGO
    sarkok = [geo_io.eov_wgs84(x, y)[:2] for x, y in ((x0, y0), (x0, y1), (x1, y0), (x1, y1))]
    bbox = (min(p[0] for p in sarkok), min(p[1] for p in sarkok), max(p[0] for p in sarkok), max(p[1] for p in sarkok))
    naplo("OSM-utcák letöltése…")
    valasz = letolto(bbox)
    if not isinstance(valasz, dict) or not isinstance(valasz.get("elements"), list):
        raise ValueError("az OSM-válasz nem értelmezhető")
    csucsok, utak = {}, []
    for el in valasz["elements"]:
        if not isinstance(el, dict):
            continue
        if el.get("type") == "node" and "lat" in el and "lon" in el:
            csucsok[el["id"]] = (float(el["lat"]), float(el["lon"]))
        elif el.get("type") == "way":
            utak.append(el)
            for i, g in enumerate(el.get("geometry") or []):     # „out geom”: a töréspontok az útban
                if isinstance(g, dict) and "lat" in g and "lon" in g:
                    nid = ("g", el.get("id"), i)
                    csucsok[nid] = (float(g["lat"]), float(g["lon"]))
            if el.get("geometry") and not el.get("nodes"):
                el = dict(el, nodes=[("g", el.get("id"), i) for i in range(len(el["geometry"]))])
                utak[-1] = el
    eov = {}
    vonalak = []
    for w in utak:
        if (w.get("tags") or {}).get("highway") in OSM_KIHAGYOTT:
            continue
        pts = []
        for nid in w.get("nodes") or []:
            if nid not in csucsok:
                continue
            if nid not in eov:
                eov[nid] = wgs84_eov(*csucsok[nid])
            if not pts or pts[-1] != eov[nid]:
                pts.append(eov[nid])
        if len(pts) >= 2:
            vonalak.append(LineString(pts))
    naplo(f"OSM: {len(vonalak)} útvonal")
    return vonalak


# ================================================================== nyomvonal, szelvény
def _nyomvonal_reszek(vonalak):
    u = unary_union(vonalak)
    m = linemerge(u) if u.geom_type == "MultiLineString" else u
    reszek = list(m.geoms) if hasattr(m, "geoms") else [m]
    reszek = [r for r in reszek if r.length > 0]
    # az első rész iránya a rajzolás irányát kövesse
    if reszek:
        kezdo = Point(vonalak[0].coords[0])
        r = reszek[0]
        if Point(r.coords[-1]).distance(kezdo) < Point(r.coords[0]).distance(kezdo):
            reszek[0] = r.reverse()
    eltolas, s = [], 0.0
    for r in reszek:
        eltolas.append(s)
        s += r.length
    return reszek, eltolas


def _szelveny(reszek, eltolas, x, y):
    p = Point(x, y)
    i = min(range(len(reszek)), key=lambda k: reszek[k].distance(p))
    return eltolas[i] + reszek[i].project(p)


def _tartomany(reszek, eltolas, geom):
    c = shapely.get_coordinates(geom)
    if len(c) == 0:
        return None, None
    sz = [_szelveny(reszek, eltolas, x, y) for x, y in c]
    return min(sz), max(sz)


# ================================================================== fő számítás
def gml_telkek(ut):
    """A földrészletek az ingatlan-nyilvántartási adatszolgáltatásból (E-ING GML): [(hrsz, shapely Polygon)].
    A földrészletek zárt sokszögek, helyrajzi számmal – lezárásra, feliratkeresésre nincs szükség."""
    from eing import allomany as EA, geom as EG
    try:
        a = EA.Allomany.megnyit(str(ut))
    except Exception as e:
        raise ValueError(f"A GML-állomány nem olvasható: {e}") from e
    ki = []
    for f in a.tipusu("FOLDRESZLETEK"):
        g = f.geometria
        h = (f.get("HRSZ") or "").strip()
        if not h or not g or not isinstance(g, list) or not g or not isinstance(g[0], list):
            continue
        p = EG.poligon(g)
        if not p.is_empty:
            ki.append((h, p))
    if not ki:
        raise ValueError("A GML-állományban nincs földrészlet (FOLDRESZLETEK).")
    return ki


def szamol(ut, profil, vedosav=1.0, tures=0.03, osm=True, utca_fel_szelesseg=5.0, osm_letolto=None,
           naplo=lambda s: None, osm_elo=True, kivonat_mappa=None, telek_gml=None):
    """Az érintett telkek számítása. A visszatérési érték dict:
    telkek: [{hrsz, tol, ig, hossz, terulet, megjegyzes}] szelvény szerint; ellenorzendo: [{ok, y, x, szelveny}];
    figyelmeztetesek: [str]; osm_hasznalva; forras (OSM-forrásmegjelölés vagy ""); nyomvonal_hossz;
    a kimenetekhez szükséges geometriák „_” kezdetű kulcsokon."""
    profil = profil or {}
    naplo("DXF beolvasása…")
    telek_vonalak, nyv_vonalak, feliratok, utca_rajz = _beolvas(ut, profil)
    if not nyv_vonalak:
        raise ValueError("A nyomvonal-rétegeken (" + ", ".join(_mintak(profil.get("nyomvonal_retegek"))) +
                         ") nem található vonal.")
    gml = None
    if telek_gml:                                           # a telkek a földhivatali adatszolgáltatásból
        naplo("Földrészletek a GML-ből…")
        gml = gml_telkek(telek_gml)
        feliratok = [(h, (p.representative_point().x, p.representative_point().y)) for h, p in gml]
        telek_vonalak = []
    elif not telek_vonalak:
        raise ValueError("A telekhatár-rétegeken (" + ", ".join(_mintak(profil.get("telek_retegek"))) +
                         ") nem található vonal.")
    figy = []
    if not feliratok:
        figy.append("A hrsz-rétegeken nincs helyrajzi szám alakú felirat.")
    naplo(f"{len(telek_vonalak)} telekhatár-vonal, {len(feliratok)} hrsz-felirat, {len(nyv_vonalak)} nyomvonal-elem")

    reszek, eltolas = _nyomvonal_reszek(nyv_vonalak)
    nyomvonal = MultiLineString(reszek) if len(reszek) > 1 else reszek[0]
    if len(reszek) > 1:
        figy.append(f"A nyomvonal {len(reszek)} különálló részből áll; a szelvény a részek sorrendjében folytatódik.")

    if gml is not None:
        poligonok = [p for _, p in gml]
        halo = MultiLineString()
        osm = False                                         # zárt földrészletek: utcai lezárás nem kell
        utca_rajz = []
        lefedes = unary_union(poligonok)
        kivul = nyomvonal.difference(lefedes).length
        if kivul > 1.0:
            figy.append(f"A nyomvonal {kivul:.1f} m-en a GML-ben lévő földrészleteken kívül halad (az adatszolgáltatás "
                        "területén túl) – ott az érintettség nem állapítható meg.")
    else:
        naplo("Topológia: végpontok illesztése, csomópontosítás…")
        halo = _csomopontosit(telek_vonalak, tures)
        poligonok = _sokszogek(halo)

    # ---- utcai lezárás: a rajz útrétegeiből (internet nélkül) és / vagy OSM-ből
    utcak, utca_puffer, osm_hasznalva = list(utca_rajz), None, False
    if utca_rajz:
        naplo(f"{len(utca_rajz)} útvonal a rajz útrétegeiből")
    osm_forras = ""
    if osm:
        # forrás: 1. a megadott letöltő (tesztek); 2. a helyi OSM-kivonat (internet nélkül), ha importálva van és
        # lefedi a területet; 3. élő lekérdezés (ha engedélyezett) – szerverkímélő módon
        import osm_kivonat as OK
        forrasok = []
        if osm_letolto is not None:
            forrasok.append(("", osm_letolto))
        else:
            meta = OK.allapot(kivonat_mappa)
            if meta is not None:
                forrasok.append((f"helyi kivonat ({meta.get('datum', '')})", OK.letolto(kivonat_mappa)))
            if osm_elo:
                forrasok.append(("élő lekérdezés", osm_letoltes))
            if not forrasok:
                figy.append("OSM: nincs importált helyi kivonat, az élő lekérdezés pedig ki van kapcsolva.")
        hibak_ = []
        for nev_, letolto_ in forrasok:
            try:
                osm_utcak = _osm_utcak(nyomvonal, letolto_, naplo)
                if osm_utcak:
                    utcak += osm_utcak
                    osm_hasznalva = True
                    osm_forras = nev_
                else:
                    figy.append("Az OSM-ben a környéken nincs útvonal.")
                break
            except Exception as ex:                         # hálózat, időtúllépés, hibás adat: a következő forrás
                hibak_.append(f"{nev_ or 'OSM'}: {type(ex).__name__}: {ex}")
        if forrasok and not osm_hasznalva and hibak_:
            figy.append("Az OSM-utcák nem érhetők el (" + "; ".join(hibak_) + "); OSM nélkül számoltam"
                        + (" (a rajz útrétegeivel)." if utca_rajz else "."))
    utca_kozel = None
    if utcak:
        utca_puffer = unary_union(utcak).buffer(utca_fel_szelesseg)
        utca_kozel = unary_union(utcak).buffer(3 * utca_fel_szelesseg)
        korvonal = utca_puffer.boundary
        if poligonok:
            korvonal = korvonal.difference(unary_union(poligonok))
        if not korvonal.is_empty:
            halo = shapely.unary_union([halo, korvonal], grid_size=RACS)
            poligonok = _sokszogek(halo)
    kozt_cimke = KOZTERULET_OSM if osm_hasznalva and not utca_rajz else KOZTERULET_RAJZ if not osm_hasznalva else \
        "közterület (útréteg, OSM)"
    naplo(f"{len(poligonok)} zárt sokszög")

    # ---- hrsz-feliratok a sokszögekben
    fa = STRtree(poligonok) if poligonok else None
    bennuk = [set() for _ in poligonok]
    hrsz_helyek = {}
    for h, (x, y) in feliratok:
        talalat = fa.query(Point(x, y), predicate="within") if fa is not None else []
        if len(talalat) == 0:
            figy.append(f"A(z) {h} hrsz-felirat ({x:.2f}; {y:.2f}) egyik zárt sokszögben sincs – a közelében nyitott "
                        f"a telekhatár.")
            continue
        for i in talalat:
            bennuk[int(i)].add(h)
            hrsz_helyek.setdefault(h, set()).add(int(i))
    tobbszor = {h for h, s in hrsz_helyek.items() if len(s) > 1}
    for h in sorted(tobbszor):
        figy.append(f"A(z) {h} hrsz több zárt sokszögben is szerepel – a telket valószínűleg egy fölös vonal osztja.")

    osztaly = []                                            # (fajta, hrsz vagy ok)
    for i, p in enumerate(poligonok):
        s = bennuk[i]
        if len(s) == 1:
            osztaly.append(("telek", next(iter(s))))
        elif not s:
            if utca_puffer is not None and (p.intersection(utca_puffer).area >= 0.5 * p.area or
                                            (p.intersects(utca_puffer) and
                                             p.intersection(utca_kozel).area >= 0.8 * p.area)):
                # a sávba eső, vagy a széles utca sáv és telkek közé eső keskeny maradéka (az úttól legfeljebb
                # 3× fél sávszélességre): hrsz nélküli közterület-rész
                osztaly.append(("kozterulet", kozt_cimke))
            else:
                osztaly.append(("hiba", "nincs helyrajzi szám"))
        else:
            osztaly.append(("hiba", "több helyrajzi szám: " + ", ".join(sorted(s, key=_hrsz_kulcs))))

    # ---- metszetek a nyomvonallal és a védősávval
    naplo("Metszetek számítása…")
    sav = unary_union([r.buffer(vedosav, cap_style="flat") for r in reszek])
    telkek, telek_geom, ellenorzendo, hiba_geom = [], [], [], []
    jeloltek = fa.query(sav, predicate="intersects") if fa is not None else []
    for i in sorted(int(k) for k in jeloltek):
        p = poligonok[i]
        fajta, nev = osztaly[i]
        metszet = nyomvonal.intersection(p)
        hossz = metszet.length
        sav_metszet = sav.intersection(p)
        terulet = sav_metszet.area
        if hossz < MIN_HOSSZ and terulet < MIN_TERULET:
            continue
        tol, ig = _tartomany(reszek, eltolas, metszet if hossz >= MIN_HOSSZ else sav_metszet)
        if fajta == "hiba":
            rp = p.representative_point()
            ellenorzendo.append({"ok": nev, "y": round(rp.x, 2), "x": round(rp.y, 2),
                                 "szelveny": round(tol, 2), "szelveny_ig": round(ig, 2)})
            hiba_geom.append(p)
            continue
        megj = []
        if fajta == "kozterulet":
            megj.append(nev + ", hrsz nélkül")
        if hossz < MIN_HOSSZ:
            megj.append("csak a védősáv érinti")
        else:
            vonalas = [g for g in getattr(metszet, "geoms", [metszet]) if g.geom_type == "LineString"]
            darab = linemerge(MultiLineString(vonalas)) if len(vonalas) > 1 else metszet
            n = len(darab.geoms) if hasattr(darab, "geoms") else 1
            if n > 1:
                megj.append(f"{n} szakaszon érinti")
            if nyomvonal.intersection(p.boundary).length > 0.01:
                megj.append("a nyomvonal részben a telekhatáron fut")
        if fajta == "telek" and nev in tobbszor:
            megj.append("a hrsz több sokszögben is szerepel – ellenőrizendő")
        telkek.append({"hrsz": nev if fajta == "telek" else "", "tol": round(tol, 2), "ig": round(ig, 2),
                       "hossz": round(hossz, 2), "terulet": round(terulet, 2), "megjegyzes": "; ".join(megj),
                       "kozterulet": fajta == "kozterulet"})
        telek_geom.append(p)

    # ---- zárt sokszögön kívül haladó nyomvonal-szakaszok
    lefedett = unary_union(poligonok) if poligonok else None
    kivul = nyomvonal.difference(lefedett) if lefedett is not None else nyomvonal
    darabok = list(kivul.geoms) if hasattr(kivul, "geoms") else ([kivul] if not kivul.is_empty else [])
    for d in darabok:
        if d.geom_type != "LineString" or d.length < 0.05:
            continue
        k = d.interpolate(0.5, normalized=True)
        tol, ig = _tartomany(reszek, eltolas, d)
        ellenorzendo.append({"ok": f"a nyomvonal zárt telken kívül halad ({d.length:.2f} m) – nyitott telekhatár "
                                   f"vagy a térkép széle", "y": round(k.x, 2), "x": round(k.y, 2),
                             "szelveny": round(tol, 2), "szelveny_ig": round(ig, 2)})
        hiba_geom.append(None)

    sorrend = sorted(range(len(telkek)), key=lambda k: (telkek[k]["tol"], telkek[k]["ig"]))
    telkek = [telkek[k] for k in sorrend]
    telek_geom = [telek_geom[k] for k in sorrend]
    sorrend = sorted(range(len(ellenorzendo)), key=lambda k: ellenorzendo[k]["szelveny"])
    ellenorzendo = [ellenorzendo[k] for k in sorrend]
    hiba_geom = [hiba_geom[k] for k in sorrend]
    naplo(f"{sum(1 for t in telkek if t['hrsz'])} érintett telek, {len(ellenorzendo)} ellenőrizendő hely")
    return {
        "telkek": telkek, "ellenorzendo": ellenorzendo, "figyelmeztetesek": figy,
        "osm_hasznalva": osm_hasznalva,
        "forras": (OSM_FORRAS + (f", {osm_forras}" if osm_forras else "")) if osm_hasznalva else "",
        "nyomvonal_hossz": round(nyomvonal.length, 2), "vedosav": vedosav,
        "_nyomvonal": nyomvonal, "_sav": sav, "_telek_geom": telek_geom, "_hiba_geom": hiba_geom,
        "_utcak": utcak, "_poligonok": poligonok,
    }


def _hrsz_kulcs(h):
    return [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", h)]


# ================================================================== Excel
def excel_ment(eredmeny, ut):
    """Érintettségi táblázat (Érintettség és Ellenőrizendő munkalap) mentése xlsx-be."""
    from openpyxl import Workbook
    from openpyxl.styles import Font
    import sablonok
    wb = Workbook()
    ws = wb.active
    ws.title = "Érintettség"
    fej = ["Sorszám", "Szelvény-tól (m)", "Szelvény-ig (m)", "Hrsz", "Hossz (m)", "Terület (m²)", "Megjegyzés"]
    ws.append(fej)
    for c in ws[1]:
        c.font = Font(bold=True)
    for n, t in enumerate(eredmeny["telkek"], 1):
        ws.append([n, t["tol"], t["ig"], t["hrsz"], t["hossz"], t["terulet"], t["megjegyzes"]])
    ws.append(["", "", "", "Összesen",
               round(sum(t["hossz"] for t in eredmeny["telkek"]), 2),
               round(sum(t["terulet"] for t in eredmeny["telkek"]), 2), ""])
    for c in ws[ws.max_row]:
        c.font = Font(bold=True)
    for sor in ws.iter_rows(min_row=2, min_col=2, max_col=6):
        for c in sor:
            if isinstance(c.value, float):
                c.number_format = "0.00"
    ws.append([])
    ws.append([f"Nyomvonal hossza: {eredmeny['nyomvonal_hossz']:.2f} m; védősáv: ±{eredmeny.get('vedosav', 1.0):.2f} m"])
    if eredmeny.get("osm_hasznalva"):
        ws.append([f"Utcai lezárás: {eredmeny['forras']}"])
    for oszlop, sz in zip("ABCDEFG", (9, 16, 16, 14, 12, 14, 50)):
        ws.column_dimensions[oszlop].width = sz

    we = wb.create_sheet("Ellenőrizendő")
    we.append(["Hiba", "EOV Y", "EOV X", "Szelvény (m)"])
    for c in we[1]:
        c.font = Font(bold=True)
    for e in eredmeny["ellenorzendo"]:
        we.append([e["ok"], e["y"], e["x"], e["szelveny"]])
    if eredmeny.get("figyelmeztetesek"):
        we.append([])
        we.append(["Figyelmeztetések"])
        we[we.max_row][0].font = Font(bold=True)
        for f in eredmeny["figyelmeztetesek"]:
            we.append([f])
    for oszlop, sz in zip("ABCD", (70, 14, 14, 14)):
        we.column_dimensions[oszlop].width = sz
    sablonok.xlsx_semleges(wb)
    sablonok.xlsx_ment(wb, ut)
    return ut


# ================================================================== DXF
def _reteg(doc, nev, szin):
    if nev not in doc.layers:
        doc.layers.add(nev, color=szin)


def dxf_ment(eredmeny, forras_dxf, ut):
    """A bemenő DXF másolata az ERINTETT_TELEK, ELLENORZENDO_HRSZ és (OSM esetén) KOZTERULET_OSM rétegekkel."""
    import sablonok
    doc = ezdxf.readfile(str(forras_dxf))
    msp = doc.modelspace()
    _reteg(doc, "ERINTETT_TELEK", 9)
    _reteg(doc, "ELLENORZENDO_HRSZ", 1)
    for t, p in zip(eredmeny["telkek"], eredmeny["_telek_geom"]):
        if not t["hrsz"]:
            continue
        try:
            h = msp.add_hatch(color=9, dxfattribs={"layer": "ERINTETT_TELEK"})
            h.paths.add_polyline_path(list(p.exterior.coords)[:-1], is_closed=True,
                                      flags=ezdxf.const.BOUNDARY_PATH_EXTERNAL)
            for belso in p.interiors:
                h.paths.add_polyline_path(list(belso.coords)[:-1], is_closed=True)
            try:
                h.transparency = 0.5
            except Exception:
                pass
        except Exception:                                   # régi DXF-változat: kitöltés helyett körvonal
            msp.add_polyline2d(list(p.exterior.coords), close=True, dxfattribs={"layer": "ERINTETT_TELEK"})
    for e in eredmeny["ellenorzendo"]:
        msp.add_circle((e["y"], e["x"]), 3.0, dxfattribs={"layer": "ELLENORZENDO_HRSZ", "color": 1})
        msp.add_text(f"{e['szelveny']:.2f} m: {e['ok']}", height=1.0,
                     dxfattribs={"layer": "ELLENORZENDO_HRSZ", "color": 1, "insert": (e["y"] + 3.5, e["x"])})
    if eredmeny.get("osm_hasznalva") and eredmeny.get("_utcak"):
        _reteg(doc, "KOZTERULET_OSM", 8)
        for u in eredmeny["_utcak"]:
            msp.add_polyline2d(list(u.coords), dxfattribs={"layer": "KOZTERULET_OSM"})
    sablonok.dxf_semleges(doc)
    Path(ut).parent.mkdir(parents=True, exist_ok=True)
    doc.saveas(str(ut))
    return ut


# ================================================================== KMZ
def _kml_koord(coords):
    ki = []
    for x, y in coords:
        lat, lon, _h = geo_io.eov_wgs84(x, y)
        ki.append(f"{lon:.8f},{lat:.8f},0")
    return " ".join(ki)


def _kml_poligon(p):
    s = ("<Polygon><outerBoundaryIs><LinearRing><coordinates>" + _kml_koord(p.exterior.coords) +
         "</coordinates></LinearRing></outerBoundaryIs>")
    for b in p.interiors:
        s += "<innerBoundaryIs><LinearRing><coordinates>" + _kml_koord(b.coords) + \
             "</coordinates></LinearRing></innerBoundaryIs>"
    return s + "</Polygon>"


def kmz_ment(eredmeny, ut, nev="Hrsz-érintettség"):
    """Áttekintő KMZ: nyomvonal, érintett telkek (félig átlátszó kitöltéssel), ellenőrizendő helyek."""
    r = ['<?xml version="1.0" encoding="UTF-8"?>', '<kml xmlns="http://www.opengis.net/kml/2.2">', "<Document>",
         f"<name>{escape(nev)}</name>"]
    if eredmeny.get("osm_hasznalva"):
        r.append(f"<description>{escape('Utcai lezárás: ' + eredmeny['forras'])}</description>")
    r.append('<Style id="nyomvonal"><LineStyle><color>ffff00ff</color><width>3</width></LineStyle></Style>')
    r.append('<Style id="telek"><LineStyle><color>ff00a5ff</color><width>1.5</width></LineStyle>'
             '<PolyStyle><color>6600a5ff</color></PolyStyle></Style>')
    r.append('<Style id="kozterulet"><LineStyle><color>ff999999</color><width>1</width></LineStyle>'
             '<PolyStyle><color>40999999</color></PolyStyle></Style>')
    r.append('<Style id="hiba"><IconStyle><color>ff0000ff</color><scale>1.2</scale></IconStyle>'
             '<LabelStyle><color>ff0000ff</color></LabelStyle></Style>')
    ny = eredmeny["_nyomvonal"]
    r.append("<Folder><name>Nyomvonal</name>")
    for i, v in enumerate(list(ny.geoms) if hasattr(ny, "geoms") else [ny], 1):
        r.append(f"<Placemark><name>Nyomvonal {i}</name><styleUrl>#nyomvonal</styleUrl><LineString><tessellate>1"
                 f"</tessellate><coordinates>{_kml_koord(v.coords)}</coordinates></LineString></Placemark>")
    r.append("</Folder><Folder><name>Érintett telkek</name>")
    for t, p in zip(eredmeny["telkek"], eredmeny["_telek_geom"]):
        cim = f"Hrsz {t['hrsz']}" if t["hrsz"] else "közterület"
        leiras = (f"Szelvény: {t['tol']:.2f}–{t['ig']:.2f} m; hossz: {t['hossz']:.2f} m; "
                  f"terület: {t['terulet']:.2f} m²" + (f"; {t['megjegyzes']}" if t["megjegyzes"] else ""))
        stilus = "telek" if t["hrsz"] else "kozterulet"
        r.append(f"<Placemark><name>{escape(cim)}</name><description>{escape(leiras)}</description>"
                 f"<styleUrl>#{stilus}</styleUrl>{_kml_poligon(p)}</Placemark>")
    r.append("</Folder><Folder><name>Ellenőrizendő</name>")
    for e in eredmeny["ellenorzendo"]:
        lat, lon, _h = geo_io.eov_wgs84(e["y"], e["x"])
        r.append(f"<Placemark><name>{escape(e['ok'])}</name><description>"
                 f"{escape('Szelvény: %.2f m; EOV Y %.2f, X %.2f' % (e['szelveny'], e['y'], e['x']))}</description>"
                 f"<styleUrl>#hiba</styleUrl><Point><coordinates>{lon:.8f},{lat:.8f},0</coordinates></Point>"
                 f"</Placemark>")
    r.append("</Folder></Document></kml>")
    Path(ut).parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(ut, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("doc.kml", "\n".join(r))
    return ut
