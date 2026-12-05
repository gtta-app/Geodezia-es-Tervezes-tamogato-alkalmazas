# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""E-ING GML állomány: beolvasás, objektumok szerkesztése, visszaírás.

Elv: a földhivatali adatszolgáltatásban kapott állomány XML-fáját megtartjuk, és csak a változott objektumokat
módosítjuk / töröljük / szúrjuk be – így a kimenet szerkezete (gyűjtőelem, névterek, koordináta-írásmód, srsName,
tizedesjegyek) pontosan olyan marad, amilyet az E-ING (FTTR) kiadott. Az új objektum egy azonos típusú meglévő
objektum szerkezetét követi (ha van ilyen az állományban).

Változáskezelés (GML szerkesztési szabályok szakmai útmutató, 2026.09.23.):
- új objektum: GEOBJ_ID üres;  módosított: GEOBJ_ID változatlan;  törölt: az objektum kimarad az állományból.
"""
import copy, math, re
from lxml import etree


def biztonsagos_ertelmezo():
    """XML-értelmező a beolvasott GML-hez: nagy állományt is kezel, de külső entitást, DTD-t és hálózati hivatkozást
    nem tölt be (XXE-védelem)."""
    return etree.XMLParser(remove_blank_text=False, huge_tree=True, resolve_entities=False, load_dtd=False,
                           no_network=True)

from . import sema as S

E = "{%s}" % S.EING_NS
G = "{%s}" % S.GML_NS
RENDSZER_MEZOK = ("JOGI_STATUSZ", "MODOSITAS_DATUM")      # ezeket az E-ING tölti ki
SZAM_TIPUSOK = {"int", "long", "short", "double", "decimal", "float", "integer", "date", "dateTime", "boolean"}


def _helyi(tag):
    return tag.rsplit("}", 1)[-1] if isinstance(tag, str) else ""


class Iras:
    """A geometria írásmódja – a beolvasott állományból, geometriafajtánként (pont / vonal / felület) kiolvasva:
    koordinátaelem (pos / posList / coordinates), az elemek attribútumai (srsName, srsDimension), tizedesjegyek,
    koordinátasorrend. Alapértelmezés (ha az állományban nincs minta): a valódi FTTR-exportok szerinti
    Point/pos, Polygon/exterior/LinearRing/posList, srsName="urn:x-ogc:def:crs:EPSG:23700", srsDimension="2"."""

    def __init__(self):
        self.mod = {"pont": "pos", "vonal": "posList", "felulet": "posList"}
        self.attr = {"Point": {"srsDimension": "2", "srsName": "urn:x-ogc:def:crs:EPSG:23700"},
                     "LineString": {"srsDimension": "2", "srsName": "urn:x-ogc:def:crs:EPSG:23700"},
                     "Polygon": {"srsDimension": "2", "srsName": "urn:x-ogc:def:crs:EPSG:23700"},
                     "LinearRing": {"srsDimension": "2"}, "posList": {}, "pos": {}, "Envelope":
                         {"srsDimension": "2", "srsName": "urn:x-ogc:def:crs:EPSG:23700"}}
        self.tized, self.csere, self.boundedby = 2, False, False

    @property
    def srs(self):
        return self.attr["Polygon"].get("srsName") or self.attr["Point"].get("srsName")

    @staticmethod
    def felismer(fa):
        i = Iras()
        lattam = set()
        tized = []
        for geo in fa.iter(G + "Point", G + "LineString", G + "Polygon"):
            nev = _helyi(geo.tag)
            fajta = {"Point": "pont", "LineString": "vonal", "Polygon": "felulet"}[nev]
            if nev not in lattam:
                lattam.add(nev)
                i.attr[nev] = dict(geo.attrib)
                lr = geo.find(f"{G}exterior/{G}LinearRing")
                if lr is not None:
                    i.attr["LinearRing"] = dict(lr.attrib)
                kord = next((k for k in geo.iter(G + "posList", G + "pos", G + "coordinates")), None)
                if kord is not None:
                    i.mod[fajta] = _helyi(kord.tag)
                    i.attr[_helyi(kord.tag)] = dict(kord.attrib)
            for k in geo.iter(G + "posList", G + "pos", G + "coordinates"):
                if len(tized) < 400:
                    for s in re.split(r"[\s,]+", (k.text or "").strip())[:20]:
                        tized.append(len(s.split(".")[1]) if "." in s else 0)
            if len(lattam) == 3 and len(tized) >= 400:
                break
        if tized:
            i.tized = max(tized)
        elso = next(fa.iter(G + "posList", G + "pos", G + "coordinates"), None)
        if elso is not None:
            sz = _szamok(elso.text or "", _helyi(elso.tag) == "coordinates")
            if len(sz) >= 2:
                i.csere = sz[0] < 400000 < sz[1]          # EOV: E (Y) 400–950 ezer, N (X) 30–370 ezer
        env = next(fa.iter(G + "Envelope"), None)
        if env is not None:
            i.attr["Envelope"] = dict(env.attrib)
            i.boundedby = True
        return i

    def szam(self, v):
        s = f"{v:.{self.tized}f}"
        return s.rstrip("0").rstrip(".") if "." in s else s

    def szoveg(self, pontok, mod="posList"):
        ki = []
        for e, n in pontok:
            a, b = (n, e) if self.csere else (e, n)
            ki.append(f"{self.szam(a)},{self.szam(b)}" if mod == "coordinates" else f"{self.szam(a)} {self.szam(b)}")
        return " ".join(ki)


def _szamok(s, vesszos=False):
    return [float(x) for x in re.split(r"[\s,]+" if vesszos else r"\s+", s.strip()) if x]


class Objektum:
    """Egy térképi objektum (az XML-elem burkolója)."""

    def __init__(self, allomany, elem):
        self.a, self.elem = allomany, elem
        self.tipus = _helyi(elem.tag)
        self.t = S.TIPUSOK.get(self.tipus)

    # ---------- mezők
    def get(self, nev, alap=None):
        el = self.elem.find(E + nev)
        if el is None:
            return alap
        s = (el.text or "").strip()
        return s if s else alap

    def szam(self, nev, alap=None):
        v = self.get(nev)
        try:
            return int(v) if v is not None and re.fullmatch(r"-?\d+", v) else (float(v) if v is not None else alap)
        except ValueError:
            return alap

    def set(self, nev, ertek):
        el = self.elem.find(E + nev)
        if ertek is None:
            if el is not None and nev in RENDSZER_MEZOK:
                self.elem.remove(el)
            elif el is not None:
                el.text = ""
            return
        if el is None:
            el = etree.Element(E + nev)
            self._beszur(el, nev)
        el.text = str(ertek)

    def _beszur(self, el, nev):
        sorrend = [m.nev for m in self.t.mezok] if self.t else []
        utana = sorrend[sorrend.index(nev) + 1:] if nev in sorrend else ["geometry"]
        for kov in utana:
            k = self.elem.find(E + kov)
            if k is not None:
                k.addprevious(el)
                return
        self.elem.append(el)

    @property
    def geobj_id(self):
        return self.get("GEOBJ_ID")

    @property
    def teljes_hrsz(self):
        return (self.szam("TELEPULES_ID"), self.szam("FEKVES"), self.get("HRSZ"))

    # ---------- geometria
    def _geom_elem(self):
        return self.elem.find(E + "geometry")

    @property
    def geometria(self):
        """Pont: (E, N); vonal: [(E, N), …]; felület: [külső gyűrű, belső gyűrűk…] – a gyűrűk zártak."""
        g = self._geom_elem()
        if g is None or len(g) == 0:
            return None
        geo = g[0]
        nev = _helyi(geo.tag)
        if nev == "Point":
            p = self._pontok(geo)
            return p[0] if p else None
        if nev == "LineString":
            return self._pontok(geo)
        if nev == "Polygon":
            gyuruk = []
            for hat in geo:
                lr = hat.find(G + "LinearRing")
                if lr is not None:
                    gyuruk.append(self._pontok(lr))
            return gyuruk
        return None

    def _pontok(self, geo):
        ki = []
        pl = geo.find(G + "posList")
        if pl is not None:
            sz = _szamok(pl.text or "")
            d = int(pl.get("srsDimension") or geo.get("srsDimension") or 2)
            ki = [tuple(sz[i:i + 2]) for i in range(0, len(sz) - d + 1, d)]
        elif geo.find(G + "coordinates") is not None:
            c = geo.find(G + "coordinates")
            ts, cs = c.get("ts", " "), c.get("cs", ",")
            for t in (c.text or "").strip().split(ts if ts.strip() else None):
                if t.strip():
                    x = [float(v) for v in t.split(cs)]
                    ki.append((x[0], x[1]))
        else:
            for p in geo.findall(G + "pos"):
                sz = _szamok(p.text or "")
                ki.append((sz[0], sz[1]))
            for c in geo.findall(G + "coord"):
                ki.append((float(c.findtext(G + "X")), float(c.findtext(G + "Y"))))
        if self.a.iras.csere:
            ki = [(b, a) for a, b in ki]
        return ki

    def set_geometria(self, ertek):
        g = self._geom_elem()
        if g is None:
            g = etree.SubElement(self.elem, E + "geometry")
        for c in list(g):
            g.remove(c)
        iras = self.a.iras
        fajta = self.t.geom if self.t else "felulet"
        mod = iras.mod[fajta]

        def koord(szulo, pontok):
            if mod == "coordinates":
                c = etree.SubElement(szulo, G + "coordinates", decimal=".", cs=",", ts=" ")
                c.text = iras.szoveg(pontok, "coordinates")
            elif mod == "pos":
                for p in pontok:
                    etree.SubElement(szulo, G + "pos", **iras.attr["pos"]).text = iras.szoveg([p])
            else:
                etree.SubElement(szulo, G + "posList", **iras.attr["posList"]).text = iras.szoveg(pontok)

        if fajta == "pont":
            pt = etree.SubElement(g, G + "Point", **iras.attr["Point"])
            koord(pt, [ertek])
            pontok = [ertek]
        elif fajta == "vonal":
            koord(etree.SubElement(g, G + "LineString", **iras.attr["LineString"]), ertek)
            pontok = list(ertek)
        else:
            pg = etree.SubElement(g, G + "Polygon", **iras.attr["Polygon"])
            pontok = []
            for i, gy in enumerate(ertek):
                gy = list(gy)
                if gy[0] != gy[-1]:
                    gy.append(gy[0])
                pontok += gy
                hat = etree.SubElement(pg, G + ("exterior" if i == 0 else "interior"))
                koord(etree.SubElement(hat, G + "LinearRing", **iras.attr["LinearRing"]), gy)
        self._befoglalo(pontok)

    def _befoglalo(self, pontok):
        """A gml:boundedBy/gml:Envelope frissítése (ha az állomány objektumai használják)."""
        bb = self.elem.find(G + "boundedBy")
        if bb is None and not self.a.iras.boundedby:
            return
        if bb is None:
            bb = etree.Element(G + "boundedBy")
            self.elem.insert(0, bb)
        for c in list(bb):
            bb.remove(c)
        iras = self.a.iras
        env = etree.SubElement(bb, G + "Envelope", **iras.attr["Envelope"])
        e0, e1 = min(p[0] for p in pontok), max(p[0] for p in pontok)
        n0, n1 = min(p[1] for p in pontok), max(p[1] for p in pontok)
        etree.SubElement(env, G + "lowerCorner").text = iras.szoveg([(e0, n0)])
        etree.SubElement(env, G + "upperCorner").text = iras.szoveg([(e1, n1)])

    # ---------- egyéb
    def pillanatkep(self):
        return (tuple((m.nev, self.get(m.nev)) for m in (self.t.adatmezok if self.t else [])
                      if m.nev not in RENDSZER_MEZOK), _kerekit(self.geometria))

    def __repr__(self):
        from . import leiras
        return leiras.objektum(self)


def _kerekit(g):
    if g is None:
        return None
    if isinstance(g, tuple):
        return (round(g[0], 3), round(g[1], 3))
    return tuple(_kerekit(x) for x in g)


class Allomany:
    """Egy E-ING GML állomány (adatszolgáltatás vagy változási állomány)."""

    def __init__(self, fa):
        self.fa = fa
        self.gyoker = fa.getroot()
        self.iras = Iras.felismer(self.gyoker)
        self.objektumok = [Objektum(self, el) for el in self._objektum_elemek()]
        # az eredeti állapot: GEOBJ_ID szerint; GEOBJ_ID nélküli (pl. előzetesen záradékolt) objektumnál gml:id szerint
        self.eredeti = {self.kulcs(o): o.pillanatkep() for o in self.objektumok if self.kulcs(o)}
        self.eredeti_obj = {self.kulcs(o): (o.tipus, dict(o.pillanatkep()[0]), o.geometria)
                            for o in self.objektumok if self.kulcs(o)}
        self.torolt = []                     # (tipus, mezők, geometria) – a vázrajzhoz, területkimutatáshoz
        self.ut = None

    @classmethod
    def megnyit(cls, ut):
        fa = etree.parse(ut, biztonsagos_ertelmezo())
        a = cls(fa)
        a.ut = ut
        return a

    @classmethod
    def bajtokbol(cls, b):
        return cls(etree.ElementTree(etree.fromstring(b, biztonsagos_ertelmezo())))

    def _objektum_elemek(self):
        return [el for el in self.gyoker.iter() if isinstance(el.tag, str) and el.tag.startswith(E)
                and _helyi(el.tag) in S.TIPUSOK]

    # ---------- sémaverzió
    def semara_igazit(self):
        """Régebbi sémaverzió (2.2–2.6) szerinti állomány igazítása a programban lévő sémához: a típusban nem
        szereplő mezők kimaradnak, a mezők a séma sorrendjébe kerülnek. Vissza: [(típus, mező)] az eltávolítottakról."""
        torolt = []
        for o in self.objektumok:
            if o.t is None:
                continue
            ervenyes = [m.nev for m in o.t.mezok]
            sajat = [k for k in o.elem if isinstance(k.tag, str) and k.tag.startswith(E)]
            for k in sajat:
                if _helyi(k.tag) not in ervenyes:
                    o.elem.remove(k)
                    torolt.append((o.tipus, _helyi(k.tag)))
            maradt = sorted((k for k in o.elem if isinstance(k.tag, str) and k.tag.startswith(E)),
                            key=lambda k: ervenyes.index(_helyi(k.tag)))
            for k in maradt:
                o.elem.remove(k)
            for k in maradt:
                o.elem.append(k)
        # a címkoordináta jelkulcsa a szabványleírás szerint 195 (5. fejezet) – a régi állományokból hiányozhat
        for o in self.tipusu("CIMKOORDINATA"):
            if o.get("JELKULCS") is None:
                o.set("JELKULCS", 195)
                torolt.append(("CIMKOORDINATA", "JELKULCS pótolva: 195"))
        if self.meta("xsdVersion") != S.VERZIO:
            self.meta_beallit("xsdVersion", S.VERZIO)
        return torolt

    # ---------- metaadat
    def meta(self, nev):
        el = next((x for x in self.gyoker.iter() if isinstance(x.tag, str) and _helyi(x.tag) == nev
                   and _helyi(x.getparent().tag) == "MetaDataList"), None)
        return (el.text or "").strip() if el is not None else None

    def meta_beallit(self, nev, ertek):
        el = next((x for x in self.gyoker.iter() if isinstance(x.tag, str) and _helyi(x.tag) == nev
                   and _helyi(x.getparent().tag) == "MetaDataList"), None)
        if el is not None:
            el.text = str(ertek)

    @property
    def erintett_geobj_ids(self):
        return (self.meta("gmlGeobjIds") or "").split()

    # ---------- lekérdezés
    def tipusu(self, *tipusok):
        return [o for o in self.objektumok if o.tipus in tipusok]

    def foldreszlet(self, hrsz, telepules=None, fekves=None):
        for o in self.tipusu("FOLDRESZLETEK"):
            if o.get("HRSZ") == hrsz and (telepules is None or o.szam("TELEPULES_ID") == telepules) \
                    and (fekves is None or o.szam("FEKVES") == fekves):
                return o
        return None

    def hozzatartozok(self, frsz, *tipusok):
        """A földrészlethez kapcsolt objektumok (a TELEPULES_ID, FEKVES, HRSZ hármas egyezése alapján)."""
        k = frsz.teljes_hrsz
        return [o for o in self.tipusu(*tipusok) if o.teljes_hrsz == k]

    @staticmethod
    def kulcs(o):
        if o.geobj_id:
            return o.geobj_id
        gid = o.elem.get(G + "id")
        return ("gml", gid) if gid and not gid.startswith("fid-uj") else None

    def allapot(self, o):
        """uj | modositott | valtozatlan"""
        k = self.kulcs(o)
        if k is None or k not in self.eredeti:
            return "uj"
        return "valtozatlan" if self.eredeti[k] == o.pillanatkep() else "modositott"

    def valtozasok(self):
        ki = {"uj": [], "modositott": [], "torolt": list(self.torolt)}
        for o in self.objektumok:
            a = self.allapot(o)
            if a != "valtozatlan":
                ki[a].append(o)
        return ki

    # ---------- szerkesztés
    def torol(self, o):
        k = self.kulcs(o)
        if k is not None and k in self.eredeti_obj:
            self.torolt.append(self.eredeti_obj[k])
        tag = o.elem.getparent()
        if tag is not None and _helyi(tag.tag) == "featureMember":
            tag.getparent().remove(tag)
        elif tag is not None:
            tag.remove(o.elem)
        self.objektumok.remove(o)

    def uj(self, tipus, mezok, geometria, minta=None):
        """Új objektum a megadott mezőkkel; a szerkezetet egy azonos típusú meglévő objektumtól veszi át."""
        t = S.TIPUSOK[tipus]
        minta = minta or next((o for o in self.objektumok if o.tipus == tipus), None)
        if minta is not None:
            el = copy.deepcopy(minta.elem)
            for k in list(el):                       # a gml-elemek (boundedBy) maradnak, a set_geometria frissíti
                if isinstance(k.tag, str) and k.tag.startswith(E) and _helyi(k.tag) != "geometry":
                    el.remove(k)
            if el.get(G + "id") is not None:
                self._uj_db = getattr(self, "_uj_db", 0) + 1
                el.set(G + "id", f"fid-uj{self._uj_db}")
        else:
            el = etree.Element(E + tipus, nsmap={"eing": S.EING_NS, "gml": S.GML_NS})
        o = Objektum(self, el)
        reteg = REtEG_TIPUS.get(tipus)
        alap = {"GEOBJ_ID": "", "RETEG_ID": reteg, "RETEG_NEV": _reteg_nev(reteg)}
        alap.update(mezok)
        for m in t.adatmezok:
            if m.nev in alap and alap[m.nev] is not None:
                o.set(m.nev, alap[m.nev])
        o.set_geometria(geometria)
        self._hozzafuz(o, minta)
        self.objektumok.append(o)
        return o

    def _hozzafuz(self, o, minta):
        if minta is not None and minta.elem.getparent() is not None:
            szulo = minta.elem.getparent()
            if _helyi(szulo.tag) == "featureMember":
                fm = etree.Element(szulo.tag)
                fm.append(o.elem)
                # az azonos típusú objektumok után (olvashatóbb, a sorrend nem számít)
                utolso = [x for x in self.objektumok if x.tipus == o.tipus][-1].elem.getparent()
                utolso.addnext(fm)
                fm.tail = utolso.tail
                return
            szulo.append(o.elem)
            return
        tarolo = next(self.gyoker.iter(G + "featureMembers"), None)
        if tarolo is not None:
            tarolo.append(o.elem)
            return
        fm = etree.SubElement(self.gyoker, G + "featureMember")
        fm.append(o.elem)

    # ---------- mentés
    def bajtok(self):
        # az E-ING által kitöltendő, de üresen kapott egész típusú mező (JOGI_STATUSZ) a 2.8-as séma szerint nem
        # lehet üres elem – kihagyjuk (minOccurs=0)
        for el in list(self.gyoker.iter(E + "JOGI_STATUSZ")):
            if not (el.text or "").strip() and el.getparent() is not None:
                el.getparent().remove(el)
        # az adatszolgáltatásban üresen kapott, nem kötelező szám típusú mező (pl. KCR_ID) a séma szerint nem lehet
        # üres elem; az elhagyott mező ugyanazt jelenti (minOccurs=0)
        for o in self.objektumok:
            if o.t is None:
                continue
            for k in list(o.elem):
                if not isinstance(k.tag, str) or not k.tag.startswith(E) or len(k) or (k.text or "").strip():
                    continue
                m = o.t.mezo.get(_helyi(k.tag))
                if m is not None and not m.kotelezo and m.tipus in SZAM_TIPUSOK:
                    o.elem.remove(k)
        return etree.tostring(self.fa, xml_declaration=True, encoding="UTF-8")

    def ment(self, ut):
        with open(ut, "wb") as g:
            g.write(self.bajtok())

    def ellenoriz_semat(self):
        return S.ellenoriz(self.bajtok())


def _reteg_nev(rid):
    from . import kodok
    return kodok.retegek().get(rid)


# A típusokhoz tartozó térképi réteg (6. sz. melléklet) – a szabványleírás attribútumtáblái szerint
REtEG_TIPUS = {
    "SZIMBOLUMOK": 1, "FELIRATOK": 2, "VIZSZINTES_ALAPPONTOK": 4, "MAGASSAGI_ALAPPONTOK": 5, "RESZLETPONTOK": 6,
    "EPULETEK": 8, "EPULET_TARTOZEKAI_FELULETSZERU": 9, "EPULET_TARTOZEKAI_PONTSZERU": 10,
    "EPULET_TARTOZEKAI_VONALSZERU": 11, "KERITESEK_TAMFALAK_FOLDMUVEK_FELULETSZERU": 12,
    "KERITESEK_TAMFALAK_FOLDMUVEK_VONALSZERU": 13, "TEREPTARGYAK_EGYEDI_EPITMENYEK_FELULETSZERU": 14,
    "TEREPTARGYAK_EGYEDI_EPITMENYEK_PONTSZERU": 15, "TEREPTARGYAK_EGYEDI_EPITMENYEK_VONALSZERU": 16,
    "EGYEB_ONALLO_INGATLANOK_PONTSZERU": 18, "EGYEB_ONALLO_INGATLANOK_FELULETSZERU": 19, "FOLDRESZLETEK": 20,
    "ALRESZLETEK": 21, "SZOLGALMI_JOG_TERULET": 22, "TERMOFOLD_MINOSEGI_OSZTALYOK": 23, "KOZIGAZGATASI_EGYSEG": 24,
    "KOZIGAZGATASI_ALEGYSEG": 25, "FOLDMINOSITESI_MINTATEREK": 26, "EGYEB_OBJEKTUMOK_PONTSZERU": 33,
    "EGYEB_OBJEKTUMOK_VONALSZERU": 34, "EGYEB_OBJEKTUMOK_FELULETSZERU": 35, "INGATLAN_RESZERE_BEJEGYZETT_JOG": 36,
    "CIMKOORDINATA": 52, "EGYEB_ONALLO_INGATLANOK_NEM_ALAPSZINTEN_PONTSZERU": 54,
    "EGYEB_ONALLO_INGATLANOK_NEM_ALAPSZINTEN_FELULETSZERU": 55,
}
