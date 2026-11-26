# -*- coding: utf-8 -*-
# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""e-közmű shape -> DXF konverter.

A kimenet a beépített szabálytábla (kozmu_szabalyok) szerint készül:
  * rétegnevek: HI1_Vezeték_vezetékes hírközlés_föld feletti_helyi (elosztó) hálózat, EL1_Vezeték_szabadvezeték_elosztó_KIF ...
  * a távközlési vezetékek / alépítmények szolgáltatónként KÜLÖN rétegre kerülnek előtaggal
    (MTA_ = Telekom, 2CON_ = 2Connect, Pro-M_, MAVIR_ ...), szolgáltató-specifikus vonaltípussal
  * feliratok külön rétegeken: _hossz_, _adat_neve_, _tulajdonos_, _üzemeltető_, _anyag_, _magasság_felirat
  * jelkulcs-blokkok, színek, vonaltípusok a szabálymappa sablon.dxf-jéből
  * a shape-adatok EKOZMU_T0..T4 / EKOZMU_META0..4 XDATA-ként („kapcsolt adatok”)

A shape-fájlokat a saját shp_olvaso modul olvassa (külső csomag nélkül), a szabálymappát először a
modul-szintű CONFIG_MAPPA változó adja (alapérték: <modul mappája>/kozmu_szabalyok, ha létezik).
"""
import collections
import glob
import json
import math
import os
import re
import sys
import tempfile
import zipfile

import ezdxf
from ezdxf.enums import TextEntityAlignment

_MODUL_MAPPA = os.path.dirname(os.path.abspath(__file__))
if _MODUL_MAPPA not in sys.path:
    sys.path.insert(0, _MODUL_MAPPA)
import shp_olvaso as shapefile  # noqa: E402  (saját shapefile-olvasó, külső csomag nélkül)

# felülírható: a config mappa (szabalyok.json + sablon.dxf), amit a config_konyvtar() először néz
CONFIG_MAPPA = os.path.join(_MODUL_MAPPA, "kozmu_szabalyok")
if not os.path.isdir(CONFIG_MAPPA):
    CONFIG_MAPPA = None

FAJLNEV_RE = re.compile(r"^(?P<ugy>\d+)_(?P<szolg>\d+)_(?P<x>\d+)_(?P<tip>[a-zA-Z]+)(?P<n>\d+)_")
CSOPORT_RETEG = {"HI": "HI", "EL": "EL", "SZ": "SZ", "VI": "VI", "VE": "VE", "TH": "TH"}
CSOPORT_NEV = {"HI": "Hírközlés", "EL": "Villamos energia", "SZ": "Szénhidrogén", "VI": "Vízellátás",
               "VE": "Vízelvezetés", "TH": "Távhő"}
JELMAGYARAZAT_RETEG = "JELMAGYARAZAT"
TILTOTT = re.compile(r'[<>/\\":;?*|=`]')
FELIRAT_TIPUSOK = ["hossz", "adat_neve", "tulajdonos", "üzemeltető", "anyag", "magasság"]

ALAP_BEALLITASOK = {
    "felirat_hossz": True,
    "felirat_adat_neve": True,
    "felirat_tulajdonos": True,
    "felirat_üzemeltető": True,
    "felirat_anyag": True,
    "felirat_magasság": True,
    "biztonsagi_ovezet_kihagyasa": False,
    "adatok_xdata": True,
    "reteg_atnevezes": False,    # fólia-átnevezés (szabalyok.json: folia_retegek)
    "jelmagyarazat": False,      # jelmagyarázat a rajz jobb oldalán (JELMAGYARAZAT réteg)
    "hi_szolgaltatonkent": False,  # bővítés: a hírközlés minden eleme (feliratok is) szolgáltató-előtagos rétegen
    "sablon": "",            # üres = a szabálymappa sablon.dxf-je
}

# Arial előtolási szélességek (1/1000 em) – a vezérvonalas feliratok aláhúzásának hosszához
_ARIAL = dict(zip(
    " !\"#$%&'()*+,-./0123456789:;<=>?@ABCDEFGHIJKLMNOPQRSTUVWXYZ[\\]^_`abcdefghijklmnopqrstuvwxyz{|}~",
    [278, 278, 355, 556, 556, 889, 667, 191, 333, 333, 389, 584, 278, 333, 278, 278] + [556] * 10 +
    [278, 278, 584, 584, 584, 556, 1015, 667, 667, 722, 722, 667, 611, 778, 722, 278, 500, 667, 556, 833, 722, 778,
     667, 778, 722, 667, 611, 722, 667, 944, 667, 667, 611, 278, 278, 278, 469, 556, 333, 556, 556, 500, 556, 556,
     278, 556, 556, 222, 222, 500, 222, 833, 556, 556, 556, 556, 333, 500, 278, 556, 500, 722, 500, 500, 500, 334,
     260, 334, 584]))
_EKEZET = str.maketrans("áéíóöőúüűÁÉÍÓÖŐÚÜŰ", "aeiooouuuAEIOOOUUU")


def szoveg_szelesseg(szoveg, h, szorzo):
    return sum(_ARIAL.get(c.translate(_EKEZET), 556) for c in szoveg) / 1000.0 * h * szorzo


# ---------------------------------------------------------------- konfiguráció
def config_konyvtar():
    jeloltek = []
    if CONFIG_MAPPA:
        jeloltek.append(CONFIG_MAPPA)
    if getattr(sys, "frozen", False):
        jeloltek.append(os.path.join(os.path.dirname(sys.executable), "config"))
        jeloltek.append(os.path.join(getattr(sys, "_MEIPASS", ""), "config"))
    jeloltek.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "config"))
    for j in jeloltek:
        if os.path.isfile(os.path.join(j, "szabalyok.json")):
            return j
    raise FileNotFoundError("Nem található a config mappa (szabalyok.json).")


class Szabalyok:
    def __init__(self):
        with open(os.path.join(config_konyvtar(), "szabalyok.json"), encoding="utf-8-sig") as f:
            self.r = json.load(f)

    def kod(self, tipus, mezo, ertek):
        """(szöveg, állapot) – állapot: 'ok' | 'kovetkeztetett' | 'ismeretlen' | None (nem kódolt mező)"""
        k = kulcs(ertek)
        for tab, allapot in ((self.r["kodok"], "ok"), (self.r["kovetkeztetett_kodok"], "kovetkeztetett")):
            for kk in (f"{tipus}|{mezo}", f"*|{mezo}"):
                if kk in tab and k in tab[kk]:
                    return tab[kk][k], allapot
        kodolt = any(kk in tab for tab in (self.r["kodok"], self.r["kovetkeztetett_kodok"])
                     for kk in (f"{tipus}|{mezo}", f"*|{mezo}"))
        if kodolt:
            return None, "ismeretlen"
        return None, None

    def tech_cimke(self, tipus, mezo):
        if tipus in self.r["tech_cimkek"]:          # a mintában látott típus: pontosan az ott látott mezők
            return self.r["tech_cimkek"][tipus].get(mezo)
        return self.r["tech_cimkek_alap"].get(mezo)


def kulcs(v):
    if v is None:
        return None
    if isinstance(v, float):
        if v != v:
            return None
        if v == int(v):
            return str(int(v))
        return ("%.15g" % v)
    s = str(v).strip()
    return s or None


def ures(v):
    if v is None:
        return True
    if isinstance(v, (int, float)):
        return v == 0 or v != v
    return str(v).strip() == ""


def xdata_ertek(v):
    s = kulcs(v)
    return None if s is None else s.replace("/", "").replace(":", "").replace(";", ",")


def reteg_nev(nev):
    return TILTOTT.sub("", nev).strip()[:255]


# ---------------------------------------------------------------- bemenet
def log_olvas(konyvtar):
    meta = {}
    for log in glob.glob(os.path.join(konyvtar, "*.log")):
        raw = open(log, "rb").read()
        szoveg = None
        for enc in ("utf-8", "cp1250"):
            try:
                szoveg = raw.decode(enc)
                break
            except UnicodeDecodeError:
                pass
        if szoveg is None:
            continue
        fej = None
        for sor in szoveg.splitlines():
            m = re.match(r"^(.+?) - (.+?) - (.+?) adatok mentése$", sor.strip())
            if m:
                fej = m.groups()
            g = re.search(r"URL mentése (\S+)\.gml", sor)
            if g and fej:
                meta[os.path.basename(g.group(1))] = fej
    return meta


def dbf_olvaso(shp_ut):
    """Olvasó a shape-hez: cp1250, utf-8, végül cp1250 helyettesítéssel (a próba-olvasót lezárja)."""
    alap = shp_ut[:-4]
    for enc in ("cp1250", "utf-8"):
        r = None
        try:
            r = shapefile.Reader(alap, encoding=enc)
            list(r.iterRecords())
            r.close()
            return shapefile.Reader(alap, encoding=enc)
        except Exception:
            if r is not None:
                r.close()
            continue
    return shapefile.Reader(alap, encoding="cp1250", encodingErrors="replace")


# ---------------------------------------------------------------- geometria
def olvashato(szog):
    szog %= 360.0
    if 90.0 < szog <= 270.0:
        szog -= 180.0
    return szog


def irany(szog):
    r = math.radians(szog)
    return math.cos(r), math.sin(r)


def felezopont(pts):
    hosszak = [math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts, pts[1:])]
    ossz = sum(hosszak)
    cel, acc = ossz / 2.0, 0.0
    for (a, b), L in zip(zip(pts, pts[1:]), hosszak):
        if L > 0 and acc + L >= cel:
            t = (cel - acc) / L
            return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t), math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
        acc += L
    a, b = pts[0], pts[-1]
    return a, math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))


def vegponti_irany(pts, eleje):
    """A vonal belseje felé mutató irány a kezdő- vagy végpontban (az első nem nulla hosszú szakasz)."""
    seq = pts if eleje else pts[::-1]
    for b in seq[1:]:
        if math.hypot(b[0] - seq[0][0], b[1] - seq[0][1]) > 1e-9:
            return seq[0], math.degrees(math.atan2(b[1] - seq[0][1], b[0] - seq[0][0]))
    return seq[0], 0.0


# ---------------------------------------------------------------- fő folyamat
class Konverter:
    def __init__(self, beall, naplo, haladas=None):
        self.haladas = haladas or (lambda *a: None)
        self.b = dict(ALAP_BEALLITASOK)
        self.b.update(beall or {})
        self.naplo = naplo
        self.sz = Szabalyok()
        self.r = self.sz.r
        sablon = self.b.get("sablon") or os.path.join(config_konyvtar(), "sablon.dxf")
        self.doc = ezdxf.readfile(sablon)
        self.sablon_retegek = {l.dxf.name for l in self.doc.layers}
        self.msp = self.doc.modelspace()
        for e in list(self.msp):
            self.msp.delete_entity(e)
        for i in range(5):
            for ap in (f"EKOZMU_T{i}", f"EKOZMU_META{i}"):
                if ap not in self.doc.appids:
                    self.doc.appids.add(ap)
        self.hasznalt = collections.Counter()
        self.varhato = collections.Counter()
        self.hibak = []
        self.kovetkeztetett = collections.Counter()
        self.ismeretlen = collections.Counter()
        self.auto_elotag = {}
        self.kihagyott = collections.Counter()
        self.reteg_csoport = {}

    # ---- rétegek
    def reteg(self, nev, minta=None, vonaltipus=None, csoport=None, kenyszer=False, szin=None):
        """Réteg létrehozása (szín / vonalvastagság a mintarétegről); vonaltípus csak a saját, egyébként folytonos.
        kenyszer: meglévő rétegen is beállítja a vonaltípust; szin: ACI szín, ha nincs pontos mintaréteg."""
        nev = reteg_nev(nev)
        if vonaltipus and vonaltipus not in self.doc.linetypes:
            self.hibak.append(f"A(z) '{vonaltipus}' vonaltípus nincs a sablonban -> {nev}: folytonos")
            vonaltipus = None
        if nev not in self.doc.layers:
            src = self.doc.layers.get(minta) if minta and minta in self.doc.layers else None
            if src is None and csoport and csoport in self.doc.layers:
                src = self.doc.layers.get(csoport)
            if (minta is None or minta not in self.doc.layers) and szin:
                src = None
            uj = self.doc.layers.new(nev)
            if src is None and szin:
                uj.dxf.color = int(szin)
            if src is not None:
                uj.dxf.color = src.dxf.color
                if src.rgb is not None:
                    uj.rgb = src.rgb
                uj.dxf.lineweight = src.dxf.get("lineweight", -3)
            uj.dxf.linetype = vonaltipus or "Continuous"
        elif kenyszer:
            self.doc.layers.get(nev).dxf.linetype = vonaltipus or "Continuous"
        return nev

    def szabaly_vonaltipus(self, elotag, alapreteg):
        reszek = alapreteg.split("_")
        for sz in self.r.get("vonaltipus_szabalyok", []):
            if sz["elotag"] == elotag and all(t in reszek for t in sz["tartalmaz"]):
                return sz["vonaltipus"]
        return None

    def rokon_reteg(self, alapnev):
        """Sablonbeli réteg ugyanezzel az alapnévvel (bármely szolgáltató-előtaggal)."""
        for n in sorted(self.sablon_retegek):
            if n == alapnev or n.endswith("_" + alapnev):
                return n
        # nincs pontos egyezés: a leghasonlóbb sablonréteg ugyanabból az elemcsoportból
        # (azonos előtag+elem, azonos utolsó tag – pl. feszültség vagy felirat-fajta –, a legtöbb közös résszel)
        reszek = alapnev.split("_")
        if len(reszek) < 3:
            return None
        legjobb, pont = None, 0
        for n in sorted(self.sablon_retegek):
            nr = n.split("_")
            if nr[:2] != reszek[:2] or nr[-1] != reszek[-1] or len(nr) != len(reszek):
                continue
            p = sum(1 for a, b in zip(nr, reszek) if a == b)
            if p > pont:
                legjobb, pont = n, p
        return legjobb

    def szolgaltato_elotag(self, *nevek):
        """Szolgáltató-előtag az első nem üres névből (rövid mintánál csak egész szóra illeszkedik)."""
        nev = next((str(n).strip() for n in nevek if n and str(n).strip()), "ISMERETLEN")
        for sz in self.r["szolgaltato_elotag"]:
            minta = sz["minta"]
            if len(minta) <= 4:
                talalt = re.search(r"(?<!\w)" + re.escape(minta) + r"(?!\w)", nev, re.I)
            else:
                talalt = minta.lower() in nev.lower()
            if talalt:
                return sz["elotag"], sz.get("vonaltipus", {})
        el = re.sub(r"[^0-9A-Za-zÁÉÍÓÖŐÚÜŰáéíóöőúüű-]", "", nev.split()[0])[:8].upper() or "ISM"
        self.auto_elotag[nev] = el
        return el, {}

    # ---- XDATA
    def xdata(self, entitasok, tipus, mezok, rek):
        T, M = [], []
        for f in mezok:
            v = rek.get(f)
            if ures(v):
                continue
            if f in self.r["meta_cimkek"]:
                cimke, cel = self.r["meta_cimkek"][f], M
            else:
                cimke, cel = self.sz.tech_cimke(tipus, f), T
            if not cimke:
                continue
            szoveg, allapot = self.sz.kod(tipus, f, v)
            ertek = xdata_ertek(szoveg if szoveg is not None else v)
            if ertek is None:
                continue
            cel.append(f"{cimke};{ertek};")
        n = self.r["xdata_darab"]
        for e in entitasok:
            for elotag, resz in (("EKOZMU_T", "".join(T)), ("EKOZMU_META", "".join(M))):
                darabok = [resz[i:i + n] for i in range(0, len(resz), n)][:5]
                darabok += [""] * (5 - len(darabok))
                for i, d in enumerate(darabok):
                    e.set_xdata(f"{elotag}{i}", [(1000, d)])

    # ---- feliratok
    def kozepfelirat(self, pts, szoveg, reteg, h, eltolas):
        p, szog = felezopont(pts)
        rot = olvashato(szog)
        nx, ny = irany(rot + 90)
        hely = (p[0] + nx * eltolas, p[1] + ny * eltolas)
        t = self.msp.add_text(szoveg, height=h, rotation=rot, dxfattribs={"layer": reteg, "style": "Standard"})
        t.set_placement(hely, align=TextEntityAlignment.CENTER)

    def vezeres_felirat(self, pts, eleje, szoveg, reteg, h, vezer, alfa):
        f = self.r["felirat"]
        v, s = vegponti_irany(pts, eleje)
        rot = olvashato(s)
        fordit = abs(((rot - s) % 360.0) - 180.0) < 1e-6
        w = szoveg_szelesseg(szoveg, h, f["arial_szorzo"])
        l1 = s - alfa if fordit else s + alfa
        ex, ey = irany(l1)
        E = (v[0] + ex * vezer, v[1] + ey * vezer)
        dx, dy = irany(rot)
        if fordit:
            U = (E[0] - dx * w, E[1] - dy * w)
            kezdo = U
        else:
            U = (E[0] + dx * w, E[1] + dy * w)
            kezdo = E
        self.msp.add_line(v, E, dxfattribs={"layer": reteg})
        self.msp.add_line(E, U, dxfattribs={"layer": reteg})
        nx, ny = irany(rot + 90)
        d = f["alavonal_tav"] * h
        self.msp.add_text(szoveg, height=h, rotation=rot,
                          dxfattribs={"layer": reteg, "style": "Standard", "insert": (kezdo[0] + nx * d, kezdo[1] + ny * d)})

    def feliratoz(self, tipus, alapreteg, pts, rek, szolg=None):
        f = self.r["felirat"]
        b = self.b
        elo = f"{szolg}_" if szolg else ""          # bővítés: szolgáltatónkénti hírközlési feliratrétegek
        retegnev = lambda fajta: self.reteg(f"{elo}{alapreteg}_{fajta}_felirat",
                                            minta=self.rokon_reteg(f"{alapreteg}_{fajta}_felirat"),
                                            csoport=CSOPORT_RETEG.get(tipus[:2].upper()))
        if b["felirat_hossz"] and not ures(rek.get("a_vezhossz")):
            try:
                self.kozepfelirat(pts, "%.2f" % float(rek["a_vezhossz"]), retegnev("hossz"), f["hossz"]["h"], f["hossz"]["eltolas"])
            except (TypeError, ValueError):
                pass
        for fajta, mezo, kulcsnev in (("adat_neve", "m_adatnev", "adat_neve"), ("tulajdonos", "a_tulnev1", "tulajdonos"),
                                      ("üzemeltető", "a_uzemnev", "uzemelteto")):
            if b[f"felirat_{fajta}"] and not ures(rek.get(mezo)):
                self.kozepfelirat(pts, str(rek[mezo]).strip(), retegnev(fajta), f[kulcsnev]["h"], f[kulcsnev]["eltolas"])
        if b["felirat_anyag"] and tipus in self.r["anyag_felirat"]:
            mezok, elv = self.r["anyag_felirat"][tipus]
            reszek = []
            for m in mezok:
                if ures(rek.get(m)):
                    continue
                szoveg, _ = self.sz.kod(tipus, m, rek[m])
                reszek.append(szoveg if szoveg is not None else kulcs(rek[m]))
            if reszek and not ures(rek.get(mezok[0])):
                a = f["anyag"]
                self.vezeres_felirat(pts, True, elv.join(reszek), retegnev("anyag"), a["h"], a["vezer"], a["szog"])
        if b["felirat_magasság"]:
            a = f["magassag"]
            for mezo, eleje in (("a_kezdmag", True), ("a_vegmag", False)):
                v = rek.get(mezo)
                if not ures(v):
                    try:
                        self.vezeres_felirat(pts, eleje, "%.2f" % float(v), retegnev("magasság"), a["h"], a["vezer"], a["szog"])
                    except (TypeError, ValueError):
                        pass

    # ---- blokk
    def blokk(self, tipus, rek):
        for tab in (self.r["blokkok"], self.r["kovetkeztetett_blokkok"]):
            sz = tab.get(tipus)
            if not sz:
                continue
            if "mezo" in sz:
                k = kulcs(rek.get(sz["mezo"]))
                if k in sz["kodok"]:
                    if tab is self.r["kovetkeztetett_blokkok"]:
                        self.kovetkeztetett[(tipus, "blokk", k, sz["kodok"][k])] += 1
                    return sz["kodok"][k]
            elif "alap" in sz:
                return sz["alap"]
        return self.r["alap_blokk"]

    # ---- egy shape-fájl
    def shape(self, shp, meta):
        alap = os.path.basename(shp)[:-4]
        m = FAJLNEV_RE.match(alap)
        if not m:
            self.hibak.append(f"Ismeretlen fájlnév-formátum, kihagyva: {alap}")
            return
        tipus = (m.group("tip") + m.group("n")).lower()
        elotag = tipus.upper()
        csoport = CSOPORT_RETEG.get(m.group("tip").upper())
        log_szolg, log_kozmu, log_elem = meta.get(alap, ("", "", ""))
        elem = self.r["elem_nevek"].get(elotag) or log_elem or elotag
        r = dbf_olvaso(shp)
        try:
            return self._shape(r, alap, tipus, elotag, csoport, meta)
        finally:
            r.close()

    def _shape(self, r, alap, tipus, elotag, csoport, meta):
        log_szolg, log_kozmu, log_elem = meta.get(alap, ("", "", ""))
        elem = self.r["elem_nevek"].get(elotag) or log_elem or elotag
        self.rekordok += len(r)
        mezok = [f[0].lower() for f in r.fields[1:]]
        if "biztonsági övezet" in elem.lower() and self.b["biztonsagi_ovezet_kihagyasa"]:
            self.naplo(f"kihagyva (biztonsági övezet): {alap}")
            return
        db = 0
        for sr in r.iterShapeRecords():
            rek = dict(zip(mezok, sr.record))
            for f in mezok:
                if ures(rek.get(f)):
                    continue
                szoveg, allapot = self.sz.kod(tipus, f, rek[f])
                if allapot == "kovetkeztetett":
                    self.kovetkeztetett[(tipus, f, kulcs(rek[f]), szoveg)] += 1
                elif allapot == "ismeretlen":
                    self.ismeretlen[(tipus, f, kulcs(rek[f]))] += 1
            geo = sr.shape
            pts = [(p[0], p[1]) for p in geo.points]
            st = geo.shapeType
            vonal, polig, pont = st in (3, 13, 23), st in (5, 15, 25), st in (1, 11, 21, 8, 18, 28)

            # rétegnév
            reszek = []
            elhely = ""
            for f in self.r["reteg_mezok"].get(tipus, []):
                if ures(rek.get(f)):
                    continue
                szoveg, allapot = self.sz.kod(tipus, f, rek[f])
                if allapot == "ismeretlen" or szoveg is None:
                    szoveg = f"kód {kulcs(rek[f])}"
                if f == "v_elhmod":
                    elhely = szoveg
                reszek.append(szoveg)
            alapreteg = reteg_nev("_".join([f"{elotag}_{elem}"] + reszek))
            folia = self.r.get("folia_retegek", {})
            folia = folia.get(alapreteg) or {}
            atnev = (folia.get("atnevezes") or "").strip() if self.b["reteg_atnevezes"] else ""
            if atnev.upper() == "DELETE":
                self.kihagyott[alapreteg] += 1
                continue
            felirat_alap = alapreteg
            if atnev:
                alapreteg = felirat_alap = reteg_nev(atnev)
            reteg = alapreteg
            vonaltipus = None
            kenyszer = False
            if tipus in self.r["elotag_tipusok"]:
                # távközlés: szolgáltatónként külön réteg, a szolgáltató saját vonaltípusával
                szolg_elotag, vt = self.szolgaltato_elotag(rek.get("a_uzemnev"), rek.get("m_szolg"), log_szolg)
                reteg = f"{szolg_elotag}_{alapreteg}"
                vonaltipus = vt.get("hi2") if tipus == "hi2" else (vt.get(elhely) or vt.get("*") if elhely else vt.get("", vt.get("*")))
                kenyszer = True
            else:
                vonaltipus = self.szabaly_vonaltipus(elotag, reteg_nev("_".join([f"{elotag}_{elem}"] + reszek)))
                if not vonaltipus and folia.get("vonaltipus") not in (None, "", "Continuous"):
                    vonaltipus = folia["vonaltipus"]
            # bővítés: a hírközlés MINDEN eleme (feliratok, védőcső, objektumok, övezet) szolgáltatónként külön rétegen
            szolg_hi = None
            if self.b.get("hi_szolgaltatonkent") and elotag.startswith("HI"):
                if tipus in self.r["elotag_tipusok"]:
                    szolg_hi = szolg_elotag
                else:
                    szolg_hi = self.szolgaltato_elotag(rek.get("a_uzemnev"), rek.get("m_szolg"), log_szolg)[0]
                    reteg = f"{szolg_hi}_{alapreteg}"
            reteg = self.reteg(reteg, minta=self.rokon_reteg(alapreteg), vonaltipus=vonaltipus, csoport=csoport,
                               kenyszer=kenyszer, szin=folia.get("szin"))
            self.reteg_csoport.setdefault(reteg, elotag.rstrip("0123456789"))

            uj = []
            if pont:
                if pts:
                    bn = self.blokk(tipus, rek)
                    if bn not in self.doc.blocks:
                        self.hibak.append(f"{alap}: a(z) {bn} blokk nincs a sablonban -> ISMERETLEN")
                        bn = self.r["alap_blokk"]
                        if bn not in self.doc.blocks:
                            blk = self.doc.blocks.new(bn)
                            blk.add_circle((0, 0), 0.5)
                    uj.append(self.msp.add_blockref(bn, pts[0], dxfattribs={"layer": reteg}))
            elif vonal or polig:
                hatarok = list(geo.parts) + [len(pts)]
                for a, c in zip(hatarok[:-1], hatarok[1:]):
                    resz = pts[a:c]
                    if polig and len(resz) > 2 and resz[0] == resz[-1]:
                        resz = resz[:-1]
                    if len(resz) >= 2:
                        uj.append(self.msp.add_lwpolyline(resz, close=polig, dxfattribs={"layer": reteg}))
            else:
                self.hibak.append(f"{alap}: nem támogatott geometria ({geo.shapeTypeName})")
            if not uj:
                self.hibak.append(f"{alap}: üres geometria (o_azon={rek.get('o_azon')})")
                continue
            self.varhato[reteg] += len(uj)
            db += 1
            if self.b["adatok_xdata"]:
                self.xdata(uj, tipus, mezok, rek)
            if vonal and tipus.endswith("1") and len(tipus) == 3:
                hatarok = list(geo.parts) + [len(pts)]
                self.feliratoz(tipus, felirat_alap, pts[hatarok[0]:hatarok[1]], rek, szolg_hi)
        self.naplo(f"{alap}: {db} elem")
        return db

    # ---- jelmagyarázat
    def jelmagyarazat(self):
        """Jelmagyarázat a rajz jobb oldalán: rétegenként mintavonal / jelkulcs + megnevezés, csoportosítva."""
        retegek = collections.OrderedDict()
        for e in self.msp:
            n = e.dxf.layer
            if n.endswith("_felirat") or e.dxftype() not in ("LWPOLYLINE", "INSERT"):
                continue
            retegek.setdefault((n, e.dxf.name if e.dxftype() == "INSERT" else ""), True)
        if not retegek:
            return
        xs, ys = [], []
        for e in self.msp:
            if e.dxftype() == "LWPOLYLINE":
                for x, y in e.get_points("xy"):
                    xs.append(x); ys.append(y)
            elif e.dxftype() in ("INSERT", "TEXT"):
                xs.append(e.dxf.insert.x); ys.append(e.dxf.insert.y)
        if not xs:
            return
        L = self.doc.layers.get(JELMAGYARAZAT_RETEG) if JELMAGYARAZAT_RETEG in self.doc.layers else self.doc.layers.new(JELMAGYARAZAT_RETEG)
        L.dxf.color, L.dxf.linetype = 7, "Continuous"
        h, sor, minta = 1.0, 2.5, 15.0
        x0 = max(xs) + 30.0
        y = max(ys)
        jm = self.r.get("jelmagyarazat", {})

        def szoveg(t, x, yy, hh=h):
            self.msp.add_text(t, height=hh, dxfattribs={"layer": JELMAGYARAZAT_RETEG, "style": "Standard",
                                                        "insert": (x, yy - hh / 2.0)})

        szoveg("JELMAGYARÁZAT", x0, y, 2.0)
        y -= 2 * sor

        def csop(n):
            return self.reteg_csoport.get(n, "")

        for cs in sorted({csop(n) for n, _ in retegek}, key=lambda c: list(CSOPORT_NEV).index(c) if c in CSOPORT_NEV else 99):
            szoveg(CSOPORT_NEV.get(cs, "Egyéb"), x0, y, 1.4)
            y -= sor
            for n, bn in sorted(k for k in retegek if csop(k[0]) == cs):
                l = self.doc.layers.get(n)
                attr = {"layer": JELMAGYARAZAT_RETEG, "color": l.dxf.color}
                if bn:
                    e = self.msp.add_blockref(bn, (x0 + minta / 2.0, y), dxfattribs=attr)
                else:
                    attr["linetype"] = l.dxf.linetype
                    e = self.msp.add_lwpolyline([(x0, y), (x0 + minta, y)], dxfattribs=attr)
                if l.rgb is not None:
                    e.rgb = l.rgb
                m = re.match(r"^(?:(.+?)_)?(?:HI|EL|SZ|VI|VE|TH)\d+_(.*)$", n)
                if m:
                    t = " - ".join(p for p in m.group(2).split("_") if p)
                    if m.group(1):
                        t += f" ({m.group(1)})"
                else:
                    t = n
                lt = l.dxf.linetype
                if not bn and lt in jm:
                    t += f"  [{jm[lt]['nev']}]"
                elif bn and bn != self.r["alap_blokk"]:
                    t += f"  [{bn}]"
                szoveg(t, x0 + minta + 3.0, y)
                y -= sor
            y -= sor / 2.0

    def futtat(self, bemenet, kimenet):
        tmp = None
        if os.path.isfile(bemenet) and bemenet.lower().endswith(".zip"):
            tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
            with zipfile.ZipFile(bemenet) as z:
                z.extractall(tmp.name)
            konyvtar = tmp.name
        else:
            konyvtar = bemenet
        try:
            shp_fajlok = sorted(glob.glob(os.path.join(konyvtar, "**", "*.shp"), recursive=True))
            if not shp_fajlok:
                raise RuntimeError("Nem található .shp fájl a bemenetben.")
            meta = {}
            for d in {os.path.dirname(p) for p in shp_fajlok}:
                meta.update(log_olvas(d))
            self.rekordok = 0
            for i, shp in enumerate(shp_fajlok):
                self.haladas(i, len(shp_fajlok) + 1, os.path.basename(shp))
                try:
                    self.shape(shp, meta)
                except Exception as e:
                    self.hibak.append(f"{os.path.basename(shp)}: nem olvasható, kihagyva ({type(e).__name__}: {e})")
                    self.naplo(f"HIBA – kihagyva: {os.path.basename(shp)}")
            self.haladas(len(shp_fajlok), len(shp_fajlok) + 1, "mentés és ellenőrzés")
            rekordok = self.rekordok
            if self.b["jelmagyarazat"]:
                self.jelmagyarazat()
            # nem használt sablonrétegek törlése (a 0 és Defpoints marad)
            hasznalt = {e.dxf.layer for e in self.msp}
            for l in list(self.doc.layers):
                n = l.dxf.name
                if n not in hasznalt and n not in ("0", "Defpoints"):
                    try:
                        self.doc.layers.remove(n)
                    except Exception:
                        pass
            import sablonok as SB
            SB.dxf_semleges(self.doc)
            self.doc.saveas(kimenet)
            return self.ellenoriz(bemenet, kimenet, len(shp_fajlok), rekordok)
        finally:
            if tmp:
                tmp.cleanup()

    def ellenoriz(self, bemenet, kimenet, nfajl, rekordok):
        ell = ezdxf.readfile(kimenet)
        audit = ell.audit()
        tenyleges = collections.Counter(e.dxf.layer for e in ell.modelspace()
                                        if e.dxftype() in ("LWPOLYLINE", "INSERT") and not e.dxf.layer.endswith("_felirat")
                                        and e.dxf.layer != JELMAGYARAZAT_RETEG)
        elteres = [(k, self.varhato[k], tenyleges.get(k, 0)) for k in set(self.varhato) | set(tenyleges)
                   if self.varhato[k] != tenyleges.get(k, 0)]
        jel = os.path.splitext(kimenet)[0] + "_jelentes.txt"
        with open(jel, "w", encoding="utf-8") as f:
            f.write(f"Bemenet: {bemenet}\nKimenet: {kimenet}\n")
            f.write(f"Shape fájlok: {nfajl}, rekordok: {rekordok}, rétegek: {len(self.varhato)}, DXF elemek: {sum(tenyleges.values())}\n")
            olvasasi = [h for h in self.hibak if "nem olvasható" in h]
            f.write("Ellenőrzés (shape elem = DXF elem rétegenként): " +
                    ("OK\n" if not elteres else f"HIBA – {len(elteres)} réteg eltér!\n"))
            if olvasasi:
                f.write(f"FIGYELEM: {len(olvasasi)} shape-fájl nem volt olvasható, lásd lent!\n")
            for k, a, c in elteres:
                f.write(f"  {k}: várt {a}, DXF-ben {c}\n")
            f.write(f"DXF audit: {'OK' if not audit.has_errors else str(len(audit.errors)) + ' hiba'}\n")
            f.write("\nRétegek (elemszám):\n")
            for k in sorted(self.varhato):
                f.write(f"  {self.varhato[k]:7d}  {k}\n")
            if self.kovetkeztetett:
                f.write("\nKÖVETKEZTETETT kódok (a szabálytáblában nem szerepeltek; ellenőrizd!):\n")
                for (t, m, k, s), n in sorted(self.kovetkeztetett.items()):
                    f.write(f"  {t} {m}={k} -> '{s}'  ({n} elem)\n")
            if self.ismeretlen:
                f.write("\nISMERETLEN kódok (nyers kóddal szerepelnek, a szabalyok.json-ben pótolhatók):\n")
                for (t, m, k), n in sorted(self.ismeretlen.items()):
                    f.write(f"  {t} {m}={k}  ({n} elem)\n")
            if self.kihagyott:
                f.write("\nRéteg-átnevezés szerint törölt (DELETE) elemek:\n")
                for k, n in sorted(self.kihagyott.items()):
                    f.write(f"  {n:7d}  {k}\n")
            if self.auto_elotag:
                f.write("\nSzolgáltatók automatikus előtaggal (a szabalyok.json 'szolgaltato_elotag' listájában pótolható):\n")
                for n, e in self.auto_elotag.items():
                    f.write(f"  {e}_  <- {n}\n")
            if self.hibak:
                f.write("\nFigyelmeztetések:\n")
                for h in self.hibak:
                    f.write(f"  - {h}\n")
        if any("nem olvasható" in h for h in self.hibak):
            elteres = elteres + [("olvasási hiba", 0, 0)]
        return {"retegek": len(self.varhato), "elemek": sum(tenyleges.values()), "elteres": elteres,
                "hibak": self.hibak, "jelentes": jel, "audit_hiba": audit.has_errors,
                "kovetkeztetett": dict(self.kovetkeztetett), "ismeretlen": dict(self.ismeretlen)}


def konvertal(bemenet, kimenet, beall=None, naplo=print, haladas=None):
    return Konverter(beall, naplo, haladas).futtat(bemenet, kimenet)


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Használat: ekozmu.py <bemenet.zip|mappa> <kimenet.dxf>")
        sys.exit(1)
    res = konvertal(sys.argv[1], sys.argv[2])
    print(f"Kész: {res['retegek']} réteg, {res['elemek']} elem, eltérés: {len(res['elteres'])}, audit hiba: {res['audit_hiba']}. "
          f"Jelentés: {res['jelentes']}")
