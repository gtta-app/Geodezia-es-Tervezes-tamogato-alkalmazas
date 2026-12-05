# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Kapcsolat az E-ING rendszerrel: földmérési adatszolgáltatás igénylésének előkészítése és a kapott
adatszolgáltatás átvétele.

Az igénylést az E-ING felületén a földmérő a saját ügyfélkapus azonosításával, érvényes földmérő igazolvánnyal
indítja (nyilvános, bárki által használható gépi felület nincs). A program ehhez:
- összeállítja az igénylés adatait (település, fekvés, helyrajzi számok, a munka jellege, munkaszám, megbízó) mezőnként
  másolható formában, és elkészíti a munkaterület-fájlokat (GML – EOV, EPSG:23700 – és DXF);
- megnyitja az E-ING belépési oldalát a böngészőben;
- figyeli a letöltési mappát, és a megérkező adatszolgáltatást (ZIP vagy GML) felismeri és megnyitja;
- vezeti az igénylések naplóját.
A belépési adatokat a program nem kéri, nem tárolja, és a felhasználó helyett semmit nem küld be."""
import datetime, json, os, re, shutil, time, zipfile
from pathlib import Path
from xml.sax.saxutils import escape

EING_BELEPES = "https://landing.eing.foldhivatal.hu/"
MUNKA_JELLEGE = ("Telekalakítás", "Épület feltüntetése / változás", "Művelési ág változása", "Határkitűzés",
                 "Kisajátítás", "Szolgalmi jog / vezetékjog", "Telekhatár-rendezés", "Egyéb változás")
EING_NS = re.compile(rb"eing\.foldhivatal\.hu|FOLDRESZLETEK|RESZLETPONTOK")


# ------------------------------------------------------------------ igénylés
def igenyles_adatai(a=None, kijelolt=(), **mezok):
    """Az igénylés mezői: a megnyitott állomány / a kijelölés adataiból, a megadott mezőkkel felülírva."""
    from . import kodok as K
    ad = {"telepules": "", "telepules_kod": "", "fekves": "", "hrsz": "", "munka_jellege": MUNKA_JELLEGE[0],
          "munkaszam": "", "megbizo": "", "megjegyzes": ""}
    fr = [o for o in kijelolt if getattr(o, "tipus", "") == "FOLDRESZLETEK"]
    if fr:
        f0 = fr[0]
        kod = f0.szam("TELEPULES_ID")
        ad.update(telepules=K.telepules_nev(kod) or "", telepules_kod=str(kod or ""),
                  fekves=K.fekvesek().get(f0.szam("FEKVES"), ""), hrsz=", ".join(o.get("HRSZ") for o in fr if o.get("HRSZ")))
    ad.update({k: v for k, v in mezok.items() if v is not None})
    return ad


def munkaterulet(kijelolt=(), rajzolt=(), puffer=0.0):
    """A munkaterület sokszöge (shapely): a kijelölt földrészletek és a rajzolt zárt alakzatok egyesítése."""
    from shapely.ops import unary_union
    from . import geom as GE
    reszek = [GE.poligon(o.geometria) for o in kijelolt if getattr(o, "tipus", "") == "FOLDRESZLETEK" and o.geometria]
    reszek += [GE.poligon([list(p)]) for p in rajzolt if len(p) >= 3]
    if not reszek:
        return None
    t = unary_union(reszek)
    return t.buffer(puffer) if puffer else t


def munkaterulet_gml(poli, ut):
    """A munkaterület GML 3.1.1-ben (EOV, EPSG:23700; Y X koordinátasorrend, mint az E-ING állományokban)."""
    geoms = getattr(poli, "geoms", [poli])
    tagok = []
    for i, g in enumerate(geoms, 1):
        kulso = " ".join(f"{x:.2f} {y:.2f}" for x, y in g.exterior.coords)
        belsok = "".join(f'<gml:interior><gml:LinearRing><gml:posList srsDimension="2">'
                         f'{" ".join(f"{x:.2f} {y:.2f}" for x, y in r.coords)}</gml:posList></gml:LinearRing></gml:interior>'
                         for r in g.interiors)
        tagok.append(f'<gml:featureMember><Munkaterulet gml:id="mt{i}"><geometria><gml:Polygon srsName="urn:x-ogc:def:crs:EPSG:23700">'
                     f'<gml:exterior><gml:LinearRing><gml:posList srsDimension="2">{kulso}</gml:posList></gml:LinearRing>'
                     f'</gml:exterior>{belsok}</gml:Polygon></geometria><terulet>{g.area:.2f}</terulet></Munkaterulet>'
                     f'</gml:featureMember>')
    x = ('<?xml version="1.0" encoding="UTF-8"?>\n<gml:FeatureCollection xmlns:gml="http://www.opengis.net/gml" '
         f'xmlns="urn:munkaterulet">{"".join(tagok)}</gml:FeatureCollection>\n')
    Path(ut).write_text(x, encoding="utf-8")
    return ut


def munkaterulet_dxf(poli, ut):
    import ezdxf
    import sablonok as SB
    doc = ezdxf.new("R2010")
    doc.layers.add("MUNKATERULET", color=1)
    msp = doc.modelspace()
    for g in getattr(poli, "geoms", [poli]):
        msp.add_lwpolyline(list(g.exterior.coords)[:-1], close=True, dxfattribs={"layer": "MUNKATERULET"})
        for r in g.interiors:
            msp.add_lwpolyline(list(r.coords)[:-1], close=True, dxfattribs={"layer": "MUNKATERULET"})
    SB.dxf_semleges(doc)
    doc.saveas(ut)
    return ut


def osszefoglalo(ad):
    """Az igénylés mezői szövegként (a felület mezőinek kitöltéséhez)."""
    sorok = [("Település", ad["telepules"] + (f" ({ad['telepules_kod']})" if ad.get("telepules_kod") else "")),
             ("Fekvés", ad["fekves"]), ("Helyrajzi szám(ok)", ad["hrsz"]), ("A munka jellege", ad["munka_jellege"]),
             ("Munkaszám", ad["munkaszam"]), ("Megbízó", ad["megbizo"]), ("Megjegyzés", ad["megjegyzes"])]
    return "\n".join(f"{k}: {v}" for k, v in sorok if v)


def csomag(ad, poli, mappa, mellekletek=()):
    """Igénylési csomag egy mappában: osszefoglalo.txt, igenyles.json, munkaterület GML és DXF (ha van terület),
    a mellékletek (pl. megbízólevél) másolata. Vissza: a mappa útja."""
    m = Path(mappa)
    m.mkdir(parents=True, exist_ok=True)
    (m / "osszefoglalo.txt").write_text(osszefoglalo(ad) + "\n", encoding="utf-8")
    (m / "igenyles.json").write_text(json.dumps(ad, ensure_ascii=False, indent=2), encoding="utf-8")
    if poli is not None and not poli.is_empty:
        munkaterulet_gml(poli, m / "munkaterulet.gml")
        munkaterulet_dxf(poli, m / "munkaterulet.dxf")
    for f in mellekletek:
        if f and os.path.isfile(f):
            shutil.copy2(f, m / os.path.basename(f))
    return m


def naplo_bejegyzes(ad, mappa):
    return {"datum": datetime.datetime.now().isoformat(timespec="minutes"), "munkaszam": ad.get("munkaszam", ""),
            "telepules": ad.get("telepules", ""), "hrsz": ad.get("hrsz", ""), "munka_jellege": ad.get("munka_jellege", ""),
            "mappa": str(mappa), "allapot": "előkészítve"}


# ------------------------------------------------------------------ adatszolgáltatás átvétele
def adatszolgaltatas_e(ut):
    """E-ING adatszolgáltatás-e a fájl (GML, ASICE-konténer, vagy GML-t / ASICE-t tartalmazó ZIP)."""
    import io
    ut = str(ut)

    def zipben(z, melyseg=0):
        for n in z.namelist():
            k = n.lower()
            if k.endswith(".gml"):
                if EING_NS.search(z.read(n)[:200000]):
                    return True
            elif k.endswith((".asice", ".zip")) and melyseg < 2:
                try:
                    with zipfile.ZipFile(io.BytesIO(z.read(n))) as b:
                        if zipben(b, melyseg + 1):
                            return True
                except zipfile.BadZipFile:
                    continue
        return False
    try:
        if ut.lower().endswith(".gml"):
            with open(ut, "rb") as f:
                return bool(EING_NS.search(f.read(200000)))
        if ut.lower().endswith((".zip", ".asice")):
            with zipfile.ZipFile(ut) as z:
                return zipben(z)
    except (OSError, zipfile.BadZipFile):
        return False
    return False


def kicsomagol(ut, cel_mappa):
    """A ZIP-ben kapott adatszolgáltatás kibontása; vissza: a fő GML útja (a legnagyobb .gml)."""
    ut = Path(ut)
    if ut.suffix.lower() == ".gml":
        return ut
    cel = Path(cel_mappa) / ut.stem
    cel.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(ut) as z:
        for n in z.namelist():
            p = (cel / n).resolve()
            if not p.is_relative_to(cel.resolve()):              # ne írhasson a mappán kívülre
                continue
            if n.endswith("/"):
                p.mkdir(parents=True, exist_ok=True)
                continue
            p.parent.mkdir(parents=True, exist_ok=True)
            with z.open(n) as be, open(p, "wb") as ki:
                shutil.copyfileobj(be, ki)
    gml = sorted(cel.rglob("*.gml"), key=lambda p: p.stat().st_size, reverse=True)
    if not gml:
        raise ValueError("A csomagban nincs GML-állomány.")
    return gml[0]


def letoltesi_mappa():
    p = Path(os.path.expanduser("~")) / "Downloads"
    return p if p.is_dir() else Path(os.path.expanduser("~"))


class Figyelo:
    """A letöltési mappa figyelése: az indítás után megjelenő (és már teljesen letöltött) E-ING-adatszolgáltatások."""

    def __init__(self, mappa=None):
        self.mappa = Path(mappa or letoltesi_mappa())
        self.ismert = {}
        for p in self._jeloltek():
            try:
                self.ismert[p] = p.stat().st_mtime
            except OSError:                                # közben törölték / áthelyezték
                pass
        self._meretek = {}

    def _jeloltek(self):
        try:
            return [p for p in self.mappa.iterdir() if p.suffix.lower() in (".zip", ".gml", ".asice") and p.is_file()]
        except OSError:
            return []

    def uj(self):
        """Az új, már nem növekvő méretű adatszolgáltatások listája (egyszer jelez mindegyikről)."""
        ki = []
        for p in self._jeloltek():
            try:
                mt, meret = p.stat().st_mtime, p.stat().st_size
            except OSError:
                continue
            if self.ismert.get(p) == mt:
                continue
            if self._meretek.get(p) != meret:              # még töltődik: a következő körben nézzük újra
                self._meretek[p] = meret
                continue
            self.ismert[p] = mt
            if adatszolgaltatas_e(p):
                ki.append(p)
        return ki
