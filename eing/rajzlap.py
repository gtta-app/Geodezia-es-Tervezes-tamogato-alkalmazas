# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Rajzlap: grafikus szerkesztő az E-ING változáshoz (Tkinter Canvas).

Két rajzi réteg van: az E-ING állomány objektumai (földrészlet, alrészlet, épület, pontok – ezeket az E-ING szabályai
szerint a töréspont-parancsok és a változástípusok módosítják) és a segédrajz (vonal, törtvonal, sokszög, téglalap,
kör, ív, pont, szöveg, méret – szabadon szerkeszthető, ebből készülnek a vágó- és határvonalak, épületkörvonalak).

Parancsok (magyar név / a CAD-programokban megszokott rövidítés), a szalagról vagy a parancssorból:
  rajz:      VONAL L · TÖRTVONAL PL · SOKSZÖG POL · TÉGLALAP REC · KÖR C · ÍV A · PONT PO · SZÖVEG T · MÉRET DIM
  módosítás: TÖRÖL E · MOZGAT M · MÁSOL CO · FORGAT RO · TÜKRÖZ MI · LÉPTÉK SC · ELTOL O · VÁG TR · HOSSZABBÍT EX ·
             LETÖR F · FELBONT X
  E-ING:     TÖRÉSPONT MOZGAT TM · BESZÚR TB · TÖRÖL TT
  lekérdez:  TÁVOLSÁG DI · TERÜLET AA · AZONOSÍT ID · LISTA LI
  nézet:     ABLAK Z · TELJES ZE · ELŐZŐ ZP · RÉTEGEK LA · TULAJDONSÁGOK PR (Ctrl+1) · NYOMTAT PLOT · TELJES KÉPERNYŐ F11
Pontbevitel: kattintás (illesztéssel) · pontszám · „Y X” · „@dY dX” · „@táv<irányszög” (fok-perc-mperc, északtól az
óramutató szerint) · „t5” vagy „5.0” (távolság a kurzor irányában). Üres Enter / szóköz / jobb kattintás: parancs vége
vagy az előző parancs ismétlése. Esc: megszakítás. Ctrl+Z / Ctrl+Y, Ctrl+A, Ctrl+C / Ctrl+V, Del.
Kapcsolók: F3 illesztés, F7 rács, F8 derékszög, F10 poláris követés, F11 teljes képernyő.
"""
import copy, math, re
import tkinter as tk
from tkinter import simpledialog, ttk

import tema as TM
from . import cad as C
from . import geom as GE

Z = TM.SZ
TUR_PX = 10
RETEGEK_EING = (("foldreszlet", "Földrészletek", True), ("alreszlet", "Alrészletek", True),
                ("minoseg", "Minőségi osztályok", False), ("epulet", "Épületek", True),
                ("megszuno", "Megszűnő határok", True), ("reszletpont", "Részletpontok", True),
                ("pontszam", "Pontszámok", True), ("felirat", "Hrsz-feliratok", True),
                ("cimkoord", "Címkoordináták", True), ("segedpont", "Külső és Geodéziai számítások pontjai", True))
ILLESZTESEK = (("toresp", "Végpont, töréspont, pont"), ("felezo", "Felezőpont"), ("kozep", "Középpont"),
               ("negyed", "Negyedpont"), ("metszes", "Metszéspont"), ("meroleges", "Merőleges talppont"),
               ("vonalon", "Vonalra (legközelebbi)"))
SZINEK = {"fehér/fekete": None, "piros": "#e5484d", "sárga": "#f5d90a", "zöld": "#30a46c", "cián": "#05a2c2",
          "kék": "#3e63dd", "lila": "#8e4ec6", "szürke": "#8b8d98", "narancs": "#f76b15"}
SZALAG = (
    ("Rajzolás", (("vonal", "Vonal"), ("tortvonal", "Törtvonal"), ("sokszog", "Sokszög"), ("teglalap", "Téglalap"),
                  ("kor", "Kör"), ("iv", "Ív"), ("pont", "Pont"), ("szoveg", "Szöveg"), ("meret", "Méret"))),
    ("Módosítás", (("torol", "Töröl"), ("mozgat", "Mozgat"), ("masol", "Másol"), ("forgat", "Forgat"),
                   ("tukroz", "Tükröz"), ("leptek", "Lépték"), ("eltol", "Eltol"), ("vag", "Vág"),
                   ("hosszabbit", "Hosszabbít"), ("letor", "Letör"), ("felbont", "Felbont"))),
    ("E-ING", (("tm", "Töréspont mozgatása"), ("tb", "Töréspont beszúrása"), ("tt", "Töréspont törlése"))),
    ("Lekérdezés", (("tavolsag", "Távolság"), ("terulet", "Terület"), ("azonosit", "Pont azonosítása"),
                    ("lista", "Lista"))),
    ("Nézet", (("ablak", "Ablakos nagyítás"), ("_teljes", "Teljes nézet"), ("_elozo", "Előző nézet"),
               ("_retegek", "Rétegek…"), ("_tulajdonsag", "Tulajdonságok"), ("_nyomtat", "Nyomtatás PDF-be…"),
               ("_kepernyo", "Teljes képernyő"))),
)
ALIAS = {}
for _nev, _rov in (("vonal", "l line vonal"), ("tortvonal", "pl pline törtvonal tortvonal"),
                   ("sokszog", "pol polygon sokszög sokszog"), ("teglalap", "rec rectang rectangle téglalap teglalap"),
                   ("kor", "c circle kör kor"), ("iv", "a arc ív iv"), ("pont", "po point pont"),
                   ("szoveg", "t dt text mtext szöveg szoveg"), ("meret", "dim dal dimaligned méret meret"),
                   ("torol", "e erase töröl torol"), ("mozgat", "m move mozgat"), ("masol", "co cp copy másol masol"),
                   ("forgat", "ro rotate forgat"), ("tukroz", "mi mirror tükröz tukroz"),
                   ("leptek", "sc scale lépték leptek"), ("eltol", "o offset eltol párhuzamos"),
                   ("vag", "tr trim vág vag"), ("hosszabbit", "ex extend hosszabbít hosszabbit"),
                   ("letor", "f fillet letör letor sarok"), ("felbont", "x explode felbont"),
                   ("tm", "tm töréspontmozgat"), ("tb", "tb töréspontbeszúr"), ("tt", "tt töréspontöröl"),
                   ("tavolsag", "di dist távolság tavolsag"), ("terulet", "aa area terület terulet"),
                   ("azonosit", "id azonosít azonosit"), ("lista", "li list lista"), ("ablak", "z zoom ablak"),
                   ("_teljes", "ze teljes extents"), ("_elozo", "zp előző elozo"), ("_retegek", "la layer rétegek retegek"),
                   ("_tulajdonsag", "pr properties tulajdonságok tulajdonsagok"),
                   ("_nyomtat", "plot print nyomtat"), ("_kepernyo", "képernyő kepernyo fullscreen"),
                   ("_visszavon", "u undo visszavon"), ("_ujra", "redo újra ujra"), ("_mind", "all mind")):
    for _r in _rov.split():
        ALIAS[_r] = _nev


def dms(fok):
    fok %= 360
    f = int(fok)
    p = int((fok - f) * 60)
    mp = round(((fok - f) * 60 - p) * 60)
    if mp == 60:
        p, mp = p + 1, 0
    if p == 60:
        f, p = f + 1, 0
    return f"{f % 360}-{p:02d}-{mp:02d}"


def iranyszog(a, b):
    """Irányszög fokban (északtól, óramutató járásával) a-ból b-be."""
    return math.degrees(math.atan2(b[0] - a[0], b[1] - a[1])) % 360


def szog_olvas(s):
    """„45-30-15” (fok-perc-mperc) vagy „45.5” (tizedes fok)."""
    s = s.strip().replace(",", ".")
    if re.fullmatch(r"-?\d+(?:\.\d+)?", s):
        return float(s)
    neg = s.startswith("-")
    r = [float(x) for x in re.split(r"[-\s°'\"]+", s.lstrip("-")) if x]
    v = r[0] + (r[1] if len(r) > 1 else 0) / 60 + (r[2] if len(r) > 2 else 0) / 3600
    return -v if neg else v


# ================================================================ parancsok
class Parancs:
    """Egy rajzparancs állapotgépe. A rajzlap a pontokat, számokat, szavakat és az Entert adja át."""
    nev = ""
    kijeloles = False             # a parancs objektumkijelöléssel indul
    objektumot_var = False        # a kattintás objektumválasztás (nem illesztett pont)
    kerdes = "Pont:"

    def __init__(self, rl):
        self.rl = rl
        self.pontok = []

    @property
    def alap(self):
        return self.pontok[-1] if self.pontok else None

    def pont(self, p):
        pass

    def szam(self, x):
        raise ValueError("Itt pontot kérek.")

    def szamot_var(self):
        return False

    def szo(self, s):
        return False

    def enter(self):
        self.rl.parancs_vege()

    def elonezet(self, k):
        return []


class PVonal(Parancs):
    nev, kerdes = "Vonal", "Következő pont (Enter: vége, c: zár, u: vissza):"
    zart = False

    def pont(self, p):
        self.pontok.append(p)
        if len(self.pontok) > 1:
            self.rl.allapot(f"{len(self.pontok)} pont · hossz {C.hossz(C.vonal(self.pontok)):.3f} m")
        self.rl.kerdes(f"{self.nev}: {self.kerdes}")

    def szo(self, s):
        if s in ("c", "z", "zár", "zar", "close") and len(self.pontok) >= 3:
            self.zart = True
            self.enter()
            return True
        if s in ("u", "vissza") and self.pontok:
            self.pontok.pop()
            return True
        return False

    def enter(self):
        if len(self.pontok) >= 2:
            zart = self.zart or (self.kell_zarni() and len(self.pontok) >= 3)
            self.rl.hozzaad(C.vonal(self.pontok, zart=zart, reteg=self.rl.aktiv_reteg))
        self.rl.parancs_vege()

    def kell_zarni(self):
        return False

    def elonezet(self, k):
        if not self.pontok:
            return []
        pts = self.pontok + [k]
        return [C.vonal(pts, zart=self.kell_zarni() and len(pts) >= 3)]


class PTortvonal(PVonal):
    nev = "Törtvonal"


class PSokszog(PVonal):
    nev, kerdes = "Sokszög", "Következő pont (Enter: zárás, u: vissza):"

    def kell_zarni(self):
        return True


class PTeglalap(Parancs):
    nev, kerdes = "Téglalap", "Első sarok:"

    def pont(self, p):
        self.pontok.append(p)
        if len(self.pontok) == 2:
            self.rl.hozzaad(C.teglalap(self.pontok[0], self.pontok[1], self.rl.aktiv_reteg))
            self.rl.parancs_vege()
        else:
            self.rl.kerdes("Téglalap: szemközti sarok (vagy @dY dX):")

    def elonezet(self, k):
        return [C.teglalap(self.pontok[0], k)] if self.pontok else []


class PKor(Parancs):
    nev, kerdes = "Kör", "Középpont (3p: három ponton át):"
    harom = False

    def szo(self, s):
        if s in ("3p", "3") and not self.pontok:
            self.harom = True
            self.rl.kerdes("Kör: első pont a körön:")
            return True
        return False

    def szamot_var(self):
        return bool(self.pontok) and not self.harom

    def pont(self, p):
        self.pontok.append(p)
        if self.harom:
            if len(self.pontok) == 3:
                k = C.kor_3pontbol(*self.pontok)
                if k is None:
                    self.pontok.pop()
                    raise ValueError("A három pont egy egyenesen van.")
                self.rl.hozzaad(C.kor(k[0], k[1], self.rl.aktiv_reteg))
                self.rl.parancs_vege()
            else:
                self.rl.kerdes(f"Kör: {len(self.pontok) + 1}. pont a körön:")
            return
        if len(self.pontok) == 1:
            self.rl.kerdes("Kör: sugár (szám) vagy pont a körön:")
        else:
            self.szam(math.dist(self.pontok[0], p))

    def szam(self, r):
        if not self.pontok or self.harom:
            raise ValueError("Előbb a középpontot add meg.")
        if r <= 0:
            raise ValueError("A sugár pozitív legyen.")
        self.rl.hozzaad(C.kor(self.pontok[0], r, self.rl.aktiv_reteg))
        self.rl.parancs_vege()

    @property
    def alap(self):
        if not self.pontok:
            return None
        return self.pontok[-1] if self.harom else self.pontok[0]

    def elonezet(self, k):
        if not self.pontok:
            return []
        if self.harom:
            if len(self.pontok) == 2:
                kk = C.kor_3pontbol(self.pontok[0], self.pontok[1], k)
                return [C.kor(*kk)] if kk else []
            return [C.vonal([self.pontok[0], k])]
        return [C.kor(self.pontok[0], max(math.dist(self.pontok[0], k), 1e-6))]


class PIv(Parancs):
    nev, kerdes = "Ív", "Kezdőpont:"

    def pont(self, p):
        self.pontok.append(p)
        if len(self.pontok) == 3:
            try:
                self.rl.hozzaad(C.iv_3pontbol(*self.pontok, reteg=self.rl.aktiv_reteg))
            except ValueError:
                self.pontok.pop()
                raise
            self.rl.parancs_vege()
        else:
            self.rl.kerdes("Ív: az ív egy pontja:" if len(self.pontok) == 1 else "Ív: végpont:")

    def elonezet(self, k):
        if len(self.pontok) == 2:
            try:
                return [C.iv_3pontbol(self.pontok[0], self.pontok[1], k)]
            except ValueError:
                return []
        return [C.vonal(self.pontok + [k])] if self.pontok else []


class PPont(Parancs):
    nev, kerdes = "Pont", "Pont helye (Enter: vége):"

    def pont(self, p):
        self.rl.hozzaad(C.pont(p, self.rl.kov_pontnev(), self.rl.aktiv_reteg))
        self.pontok.append(p)


class PSzoveg(Parancs):
    nev, kerdes = "Szöveg", "Beszúrási pont:"
    h = 1.0

    def szamot_var(self):
        return len(self.pontok) == 1

    def pont(self, p):
        self.pontok.append(p)
        if len(self.pontok) == 1:
            self.rl.kerdes(f"Szöveg: betűmagasság (m, Enter: {self.h:g}) vagy az irány pontja:")
        else:
            self._kesz(C.szog(self.pontok[0], p))

    def szam(self, h):
        if not self.pontok:
            raise ValueError("Előbb a beszúrási pontot add meg.")
        self.h = h
        self.rl.kerdes("Szöveg: az irány pontja vagy Enter (vízszintes):")

    def enter(self):
        if self.pontok:
            self._kesz(0.0)
        else:
            self.rl.parancs_vege()

    def _kesz(self, forg):
        s = self.rl.szoveg_ker("Szöveg", "A felirat szövege:")
        if s:
            self.rl.hozzaad(C.szoveg(self.pontok[0], s, self.h, forg, self.rl.aktiv_reteg))
        self.rl.parancs_vege()


class PMeret(Parancs):
    nev, kerdes = "Méret", "A méret első pontja:"

    def pont(self, p):
        self.pontok.append(p)
        if len(self.pontok) == 1:
            self.rl.kerdes("Méret: második pont:")
        elif len(self.pontok) == 2:
            self.rl.kerdes("Méret: a méretvonal helye:")
        else:
            p1, p2 = self.pontok[:2]
            self.rl.hozzaad(C.meret(p1, p2, self._d(p), "MERET"))
            self.rl.parancs_vege()

    def _d(self, p):
        p1, p2 = self.pontok[:2]
        dx, dy = p2[0] - p1[0], p2[1] - p1[1]
        h = math.hypot(dx, dy) or 1
        return ((p[0] - p1[0]) * -dy + (p[1] - p1[1]) * dx) / h

    @property
    def alap(self):
        return self.pontok[0] if len(self.pontok) == 1 else None

    def elonezet(self, k):
        if len(self.pontok) == 1:
            return [C.vonal([self.pontok[0], k])]
        if len(self.pontok) == 2:
            return [C.meret(self.pontok[0], self.pontok[1], self._d(k))]
        return []


# ---- módosító parancsok (kijelöléssel)
class PKijelolos(Parancs):
    kijeloles = True

    def __init__(self, rl, kij):
        super().__init__(rl)
        self.kij = kij
        self.seged = [e for e in kij if isinstance(e, dict) and not rl.zarolt(e)]
        self.eing = [o for o in kij if not isinstance(o, dict)]
        self.indul()

    def indul(self):
        if not self.seged:
            if self.eing:
                self.rl.allapot("Az E-ING objektumok a töréspont-parancsokkal és a változástípusokkal módosíthatók; "
                                "a körvonaluk a Másol paranccsal segédrajzba másolható.")
            self.rl.parancs_vege()


class PTorol(PKijelolos):
    nev = "Töröl"

    def indul(self):
        self.rl.torol_kijelolt(self.kij)
        self.rl.parancs_vege()


class PMozgat(PKijelolos):
    nev, kerdes = "Mozgat", "Alappont:"
    masol = False

    def indul(self):
        if self.masol and self.eing:        # E-ING objektum másolása: a körvonala segédrajzba kerül
            for o in self.eing:
                g = o.geometria
                if g and not isinstance(g, tuple):
                    self.seged.append(C.vonal(GE.toresponotok([g[0]]), zart=True, reteg=self.rl.aktiv_reteg))
        if not self.seged:
            super().indul()

    def pont(self, p):
        self.pontok.append(p)
        if len(self.pontok) == 1:
            self.rl.kerdes(f"{self.nev}: cél pont (vagy @dY dX):")
            return
        dx, dy = p[0] - self.pontok[0][0], p[1] - self.pontok[0][1]
        if self.masol:
            self.rl.hozzaad_tobb([C.transzformal(C.masolat(e), C.mozgato(dx, dy)) for e in self.seged])
            self.rl.kerdes("Másol: következő cél pont (Enter: vége):")
            self.pontok = self.pontok[:1]
        else:
            self.rl.modosit(self.seged, lambda e: C.transzformal(e, C.mozgato(dx, dy)))
            self.rl.parancs_vege()

    @property
    def alap(self):
        return self.pontok[0] if self.pontok else None

    def elonezet(self, k):
        if not self.pontok:
            return []
        dx, dy = k[0] - self.pontok[0][0], k[1] - self.pontok[0][1]
        return [C.transzformal(copy.deepcopy(e), C.mozgato(dx, dy)) for e in self.seged]


class PMasol(PMozgat):
    nev = "Másol"
    masol = True


class PForgat(PKijelolos):
    nev, kerdes = "Forgat", "Forgatás középpontja:"

    def szamot_var(self):
        return bool(self.pontok)

    def pont(self, p):
        self.pontok.append(p)
        if len(self.pontok) == 1:
            self.rl.kerdes("Forgat: szög (fok, + az óramutatóval ellentétes; fok-perc-mperc is) vagy pont:")
        else:
            self.szam(C.szog(self.pontok[0], p))

    def szam(self, fok):
        if not self.pontok:
            raise ValueError("Előbb a középpontot add meg.")
        c = self.pontok[0]
        self.rl.modosit(self.seged, lambda e: C.transzformal(e, C.forgato(c, fok)))
        self.rl.parancs_vege()

    @property
    def alap(self):
        return self.pontok[0] if self.pontok else None

    def elonezet(self, k):
        if not self.pontok:
            return []
        fok = C.szog(self.pontok[0], k)
        return [C.transzformal(copy.deepcopy(e), C.forgato(self.pontok[0], fok)) for e in self.seged]


class PTukroz(PKijelolos):
    nev, kerdes = "Tükröz", "A tükörtengely első pontja:"
    torles = False

    def szo(self, s):
        if s in ("t", "töröl", "torol") and len(self.pontok) == 2:
            self.torles = True
            self.enter()
            return True
        return False

    def pont(self, p):
        self.pontok.append(p)
        if len(self.pontok) == 1:
            self.rl.kerdes("Tükröz: a tengely második pontja:")
        elif len(self.pontok) == 2:
            self.rl.kerdes("Tükröz: az eredeti megmarad? (Enter: igen · t: törlés)")

    def enter(self):
        if len(self.pontok) == 2:
            fn = C.tukrozo(*self.pontok)
            if self.torles:
                self.rl.modosit(self.seged, lambda e: C.transzformal(e, fn, tukor=True))
            else:
                self.rl.hozzaad_tobb([C.transzformal(C.masolat(e), fn, tukor=True) for e in self.seged])
        self.rl.parancs_vege()

    def elonezet(self, k):
        if len(self.pontok) == 1:
            fn = C.tukrozo(self.pontok[0], k)
            return [C.vonal([self.pontok[0], k])] + [C.transzformal(copy.deepcopy(e), fn, tukor=True)
                                                     for e in self.seged]
        return []


class PLeptek(PKijelolos):
    nev, kerdes = "Lépték", "Alappont:"

    def szamot_var(self):
        return bool(self.pontok)

    def pont(self, p):
        if self.pontok:
            raise ValueError("Írd be a méretarány-tényezőt (szám).")
        self.pontok.append(p)
        self.rl.kerdes("Lépték: méretarány-tényező (szám):")

    def szam(self, k):
        if not self.pontok or k <= 0:
            raise ValueError("Alappont és pozitív tényező kell.")
        c = self.pontok[0]
        self.rl.modosit(self.seged, lambda e: C.transzformal(e, C.leptekezo(c, k), k=k))
        self.rl.parancs_vege()


class PEltol(Parancs):
    nev, kerdes = "Eltol", "Eltolási távolság (m):"
    d = None
    cel = None

    @property
    def objektumot_var(self):
        return self.d is not None and self.cel is None

    def szamot_var(self):
        return self.d is None

    def szam(self, d):
        if d <= 0:
            raise ValueError("A távolság pozitív legyen.")
        self.d = d
        self.rl.kerdes("Eltol: melyik objektumot? (kattintás)")

    def pont(self, p):
        if self.d is None:
            raise ValueError("Előbb a távolságot add meg.")
        if self.cel is None:
            e = self.rl.objektum_ott(p, csak_seged=True)
            if e is None:
                raise ValueError("Itt nincs segédrajz-objektum.")
            self.cel = e
            self.rl.kerdes("Eltol: melyik oldalra? (kattintás)")
            return
        self.rl.hozzaad(C.eltol(self.cel, self.d, p))
        self.cel = None
        self.rl.kerdes("Eltol: következő objektum (Enter: vége):")

    @property
    def alap(self):
        return None

    def elonezet(self, k):
        if self.cel is None or self.d is None:
            return []
        try:
            return [C.eltol(self.cel, self.d, k)]
        except ValueError:
            return []


class PVag(Parancs):
    nev, kerdes = "Vág", "Kattints a levágandó részre (vágóél: minden objektum és E-ING határ) · Enter: vége"
    hosszabbit = False
    objektumot_var = True

    def pont(self, p):
        e = self.rl.objektum_ott(p, csak_seged=True)
        if e is None:
            raise ValueError("Itt nincs segédrajz-objektum.")
        elek = self.rl.osszes_el()
        if self.hosszabbit:
            self.rl.csere(e, [C.hosszabbit(e, elek, p)])
        else:
            self.rl.csere(e, C.vag(e, elek, p))

    @property
    def alap(self):
        return None


class PHosszabbit(PVag):
    nev, kerdes = "Hosszabbít", "Kattints a meghosszabbítandó vonal végéhez közel · Enter: vége"
    hosszabbit = True


class PLetor(Parancs):
    nev, kerdes = "Letör", "Első vonal (a megmaradó részénél kattints):"
    objektumot_var = True

    def pont(self, p):
        e = self.rl.objektum_ott(p, csak_seged=True)
        if e is None:
            raise ValueError("Itt nincs segédrajz-vonal.")
        self.pontok.append((e, p))
        if len(self.pontok) == 1:
            self.rl.kerdes("Letör: második vonal:")
            return
        (e1, p1), (e2, p2) = self.pontok
        if e1["id"] == e2["id"]:
            self.pontok.pop()
            raise ValueError("Két különböző vonal kell.")
        u1, u2 = C.letores(e1, p1, e2, p2)
        self.rl.csere_tobb({e1["id"]: [u1], e2["id"]: [u2]})
        self.rl.parancs_vege()

    @property
    def alap(self):
        return None


class PFelbont(PKijelolos):
    nev = "Felbont"

    def indul(self):
        if self.seged:
            self.rl.csere_tobb({e["id"]: C.felbont(e) for e in self.seged})
        else:
            super().indul()
        self.rl.parancs_vege()


class PTorespont(Parancs):
    """E-ING töréspont mozgatása / beszúrása / törlése – a gazda az E-ING szabályai szerint alkalmazza."""
    fajta = "mozgat"

    def __init__(self, rl):
        super().__init__(rl)
        self.kerdes = {"mozgat": "a mozgatandó töréspont:", "beszur": "pont a határvonalon:",
                       "torol": "a törlendő töréspont:"}[self.fajta]
        self.nev = {"mozgat": "Töréspont mozgatása", "beszur": "Töréspont beszúrása", "torol": "Töréspont törlése"}[self.fajta]

    def pont(self, p):
        g = self.rl.g
        if self.fajta == "mozgat":
            if not self.pontok:
                if not g.sz.torespont_hasznalok(p):
                    raise ValueError("Ez nem földrészlet- vagy épület-töréspont (az illesztés „töréspont” jele mutatja).")
                self.pontok.append(p)
                self.rl.kerdes("Töréspont: az új hely (kattintás, koordináta, @dY dX, @táv<irányszög):")
                return
            regi = self.pontok.pop()
            g.torespont_muvelet("mozgat", regi, p)
        elif self.fajta == "torol":
            if not g.sz.torespont_hasznalok(p):
                raise ValueError("Ez nem földrészlet- vagy épület-töréspont.")
            g.torespont_muvelet("torol", p)
        else:
            g.torespont_muvelet("beszur", p)
        self.rl.kerdes(f"{self.nev}: {self.kerdes} (Enter: vége)")

    def elonezet(self, k):
        if self.fajta != "mozgat" or not self.pontok:
            return []
        ki = []
        for o in self.rl.g.sz.torespont_hasznalok(self.pontok[0]):
            for r in (o.geometria or []):
                ki.append(C.vonal([k if math.dist(q, self.pontok[0]) < 0.003 else q for q in r]))
        return ki


class PTM(PTorespont):
    fajta = "mozgat"


class PTB(PTorespont):
    fajta = "beszur"


class PTT(PTorespont):
    fajta = "torol"


class PTavolsag(Parancs):
    nev, kerdes = "Távolság", "Első pont:"

    def pont(self, p):
        self.pontok.append(p)
        if len(self.pontok) == 1:
            self.rl.kerdes("Távolság: második pont:")
            return
        a, b = self.pontok[-2], self.pontok[-1]
        self.rl.allapot(f"Távolság {math.dist(a, b):.3f} m · irányszög {dms(iranyszog(a, b))} · "
                        f"dY {b[0] - a[0]:+.3f} · dX {b[1] - a[1]:+.3f}", naplo=True)
        self.rl.parancs_vege(uzenet_marad=True)

    def elonezet(self, k):
        return [C.vonal([self.pontok[-1], k])] if self.pontok else []


class PTerulet(Parancs):
    nev, kerdes = "Terület", "Pontok körbe (Enter: eredmény) · o: objektum területe:"
    objektum = False

    @property
    def objektumot_var(self):
        return self.objektum

    def szo(self, s):
        if s in ("o", "objektum") and not self.pontok:
            self.objektum = True
            self.rl.kerdes("Terület: kattints a zárt objektumra:")
            return True
        return False

    def pont(self, p):
        if self.objektum:
            e = self.rl.objektum_ott(p)
            if e is None:
                raise ValueError("Itt nincs objektum.")
            if isinstance(e, dict):
                t, k = C.terulet(e), C.hossz(e)
            else:
                pg = GE.poligon(e.geometria)
                t, k = pg.area, pg.length
            self.rl.allapot(f"Terület {t:.2f} m² · kerület {k:.3f} m", naplo=True)
            self.rl.parancs_vege(uzenet_marad=True)
            return
        self.pontok.append(p)
        if len(self.pontok) >= 3:
            self.rl.allapot(self._eredmeny())

    def _eredmeny(self):
        return (f"Terület {GE.Polygon(self.pontok).area:.2f} m² · kerület "
                f"{C.hossz(C.vonal(self.pontok, zart=True)):.3f} m")

    def enter(self):
        if len(self.pontok) >= 3:
            self.rl.allapot(self._eredmeny(), naplo=True)
        self.rl.parancs_vege(uzenet_marad=True)

    def elonezet(self, k):
        return [C.vonal(self.pontok + [k], zart=True)] if self.pontok else []


class PAzonosit(Parancs):
    nev, kerdes = "Pont azonosítása", "Pont:"

    def pont(self, p):
        nev = self.rl.illeszt_info[1] if self.rl.illeszt_info and self.rl.illeszt_info[0] else ""
        self.rl.allapot(f"Y = {p[0]:.3f}   X = {p[1]:.3f}   {nev}", naplo=True)
        self.rl.parancs_vege(uzenet_marad=True)


class PLista(PKijelolos):
    nev = "Lista"

    def indul(self):
        sorok = []
        for x in self.kij:
            if isinstance(x, dict):
                sorok.append(f"[{x['reteg']}] {C.leiras(x)}")
            else:
                g = x.geometria
                ter = f", {GE.poligon(g).area:.2f} m²" if g and not isinstance(g, tuple) else ""
                sorok.append(f"[E-ING] {x.tipus} {x.get('HRSZ') or ''} {x.get('FELIRAT') or ''} "
                             f"GEOBJ_ID={x.geobj_id or '–'}{ter}")
        self.rl.g._naplo("Lista:\n" + "".join(f"  {s}\n" for s in sorok))
        self.rl.allapot(sorok[0] if len(sorok) == 1 else f"{len(sorok)} objektum – részletek a Napló lapon")
        self.rl.parancs_vege(uzenet_marad=True)


class PAblak(Parancs):
    nev, kerdes = "Ablakos nagyítás", "Az ablak első sarka:"

    def pont(self, p):
        self.pontok.append(p)
        if len(self.pontok) == 2:
            self.rl.ide(self.pontok, 10)
            self.rl.parancs_vege()
        else:
            self.rl.kerdes("Ablak: a szemközti sarok:")

    @property
    def alap(self):
        return None

    def elonezet(self, k):
        return [C.teglalap(self.pontok[0], k)] if self.pontok else []


PARANCSOK = {"vonal": PVonal, "tortvonal": PTortvonal, "sokszog": PSokszog, "teglalap": PTeglalap, "kor": PKor,
             "iv": PIv, "pont": PPont, "szoveg": PSzoveg, "meret": PMeret, "torol": PTorol, "mozgat": PMozgat,
             "masol": PMasol, "forgat": PForgat, "tukroz": PTukroz, "leptek": PLeptek, "eltol": PEltol, "vag": PVag,
             "hosszabbit": PHosszabbit, "letor": PLetor, "felbont": PFelbont, "tm": PTM, "tb": PTB, "tt": PTT,
             "tavolsag": PTavolsag, "terulet": PTerulet, "azonosit": PAzonosit, "lista": PLista, "ablak": PAblak}


# ================================================================ a rajzlap
class Rajzlap(ttk.Frame):
    def __init__(self, szulo, gazda):
        super().__init__(szulo, style="Card.TFrame")
        self.g = gazda
        self.ent = []                         # segédrajz
        self.kij = set()                      # kijelölt segédrajz-objektumok azonosítói
        self.retegek = {"SEGED": {"lathato": True, "zarolt": False, "szin": None},
                        "MERET": {"lathato": True, "zarolt": False, "szin": "#05a2c2"}}
        self.aktiv_reteg = "SEGED"
        self.reteg = {k: tk.BooleanVar(value=v) for k, _, v in RETEGEK_EING}
        self.ill = {k: tk.BooleanVar(value=True) for k, _ in ILLESZTESEK}
        self.illesztes = tk.BooleanVar(value=True)
        self.ortho = tk.BooleanVar(value=False)
        self.polar = tk.BooleanVar(value=False)
        self.polar_lepes = 15.0
        self.racs = tk.BooleanVar(value=False)
        self.tulajdonsag = tk.BooleanVar(value=False)
        self.nezet = None
        self.nezetek = []
        self.kurzor = None
        self.illeszt_info = None
        self.pa = None                        # futó parancs
        self.pa_varakozo = None               # kijelölésre váró parancs neve
        self.elozo_parancs = None
        self.keret = None
        self.fogo = None                      # (objektum, kulcs, eredeti pont) – megfogott fogó
        self._fog = None
        self._cache = None
        self.vagolap = []
        self.tortenet, self.tort_i = [], 0
        self._felulet()
        TM.ujrarajzolo(self.rajzol)

    # ================================================================ felület
    def _felulet(self):
        fej = ttk.Frame(self, style="Card.TFrame")
        fej.pack(fill="x", padx=6, pady=(6, 0))
        self.szalag_lap = tk.StringVar(value=SZALAG[0][0])
        for nev, _ in SZALAG:
            ttk.Radiobutton(fej, text=nev, value=nev, variable=self.szalag_lap, style="Szalag.Toolbutton",
                            command=self._szalag).pack(side="left", padx=(0, 2))
        self.szalag_gombok = ttk.Frame(self, style="Card.TFrame")
        self.szalag_gombok.pack(fill="x", padx=6, pady=(3, 4))
        self.aktiv_gomb = tk.StringVar(value="")
        self._szalag()

        al = ttk.Frame(self, style="Card.TFrame")
        al.pack(side="bottom", fill="x", padx=6, pady=(2, 6))
        self.kerdes_v = tk.StringVar(value="Parancs:")
        ttk.Label(al, textvariable=self.kerdes_v, style="CardMuted.TLabel").pack(side="left")
        self.parancs_v = tk.StringVar()
        self.parancs_e = ttk.Entry(al, textvariable=self.parancs_v, width=22)
        self.parancs_e.pack(side="left", padx=(6, 8))
        self.parancs_e.bind("<Return>", lambda e: self.parancs())
        self.parancs_e.bind("<Escape>", lambda e: (self.parancs_v.set(""), self.megszakit(), "break")[-1])
        self.parancs_e.bind("<Up>", lambda e: self._tortenet(-1))
        self.parancs_e.bind("<Down>", lambda e: self._tortenet(1))
        for szoveg, var, gomb in (("Képernyő", None, "_kepernyo"), ("Tulajd.", self.tulajdonsag, None),
                                  ("Rétegek", None, "_retegek"), ("Rács", self.racs, None),
                                  ("Poláris", self.polar, None), ("Derékszög", self.ortho, None),
                                  ("Illesztés", self.illesztes, None)):
            if var is not None:
                ttk.Checkbutton(al, text=szoveg, variable=var, style="Eszkoz.Toolbutton",
                                command=self._kapcsolo_valt).pack(side="right", padx=(2, 0))
            else:
                ttk.Button(al, text=szoveg, style="Eszkoz.Toolbutton",
                           command=lambda g=gomb: self.inditas(g)).pack(side="right", padx=(2, 0))
        mb = ttk.Menubutton(al, text="Módok ▴", style="Eszkoz.Toolbutton")
        m = TM.regisztral(tk.Menu(mb, tearoff=0), "menu")
        for k, nev in ILLESZTESEK:
            m.add_checkbutton(label=nev, variable=self.ill[k], command=self.ervenytelenit)
        m.add_separator()
        for lep in (5, 10, 15, 30, 45, 90):
            m.add_command(label=f"Poláris lépés: {lep}°", command=lambda l=lep: setattr(self, "polar_lepes", float(l)))
        mb["menu"] = m
        mb.pack(side="right", padx=(2, 0))
        self.koord_v = tk.StringVar()
        ttk.Label(al, textvariable=self.koord_v, style="CardMuted.TLabel", width=26).pack(side="right", padx=(0, 6))
        self.allapot_v = tk.StringVar()
        allsor = ttk.Frame(self, style="Card.TFrame")
        allsor.pack(side="bottom", fill="x", padx=8, before=al)
        ttk.Label(allsor, textvariable=self.allapot_v, style="CardMuted.TLabel").pack(side="left", fill="x")

        kozep = ttk.Frame(self, style="Card.TFrame")
        kozep.pack(fill="both", expand=True, padx=6)
        self.paletta = ttk.Frame(kozep, style="Card.TFrame", width=TM.P(250), padding=(8, 4))
        self.paletta.pack_propagate(False)
        self.vaszon = TM.regisztral(tk.Canvas(kozep, highlightthickness=1, cursor="crosshair"), "vaszon")
        self.vaszon.pack(side="left", fill="both", expand=True)
        v = self.vaszon
        v.bind("<Configure>", lambda e: self.rajzol())
        v.bind("<Motion>", self._mozog)
        v.bind("<Leave>", lambda e: (setattr(self, "kurzor", None), v.delete("din")))
        v.bind("<ButtonPress-1>", self._bal_le)
        v.bind("<B1-Motion>", self._bal_huz)
        v.bind("<ButtonRelease-1>", self._bal_fel)
        v.bind("<Double-Button-1>", self._dupla)
        for gomb in ("2", "3"):
            v.bind(f"<ButtonPress-{gomb}>", self._jobb_le)
            v.bind(f"<B{gomb}-Motion>", self._jobb_huz)
            v.bind(f"<ButtonRelease-{gomb}>", self._jobb_fel)
        v.bind("<MouseWheel>", self._gorget)
        v.bind("<Enter>", lambda e: v.focus_set())
        for b, fn in (("<Escape>", self.megszakit), ("<Return>", self.enter), ("<space>", self.enter),
                      ("<BackSpace>", lambda: self.szo_be("u")), ("<Delete>", lambda: self.inditas("torol")),
                      ("<F3>", lambda: self._kapcsol(self.illesztes)), ("<F7>", lambda: self._kapcsol(self.racs)),
                      ("<F8>", lambda: self._kapcsol(self.ortho)), ("<F10>", lambda: self._kapcsol(self.polar)),
                      ("<F11>", lambda: self.inditas("_kepernyo")), ("<Home>", self.teljes_nezet),
                      ("<Control-z>", lambda: self.g.visszavonas()), ("<Control-y>", lambda: self.g.ujra()),
                      ("<Control-a>", lambda: self.inditas("_mind")), ("<Control-c>", self.masolas),
                      ("<Control-v>", self.beillesztes), ("<Control-Key-1>", lambda: self._kapcsol(self.tulajdonsag))):
            v.bind(b, lambda e, fn=fn: (fn(), "break")[1])
        v.bind("<KeyPress>", self._billentyu)
        self.allapot("Írj be egy parancsot (pl. L, PL, C, REC, M, CO, O, TR) vagy válassz a szalagról.")

    def _szalag(self):
        for w in self.szalag_gombok.winfo_children():
            w.destroy()
        for k, nev in dict(SZALAG)[self.szalag_lap.get()]:
            ttk.Radiobutton(self.szalag_gombok, text=nev, value=k, variable=self.aktiv_gomb, style="Eszkoz.Toolbutton",
                            command=lambda k=k: self.inditas(k)).pack(side="left", padx=(0, 2))

    def _kapcsol(self, var):
        var.set(not var.get())
        self._kapcsolo_valt()

    def _kapcsolo_valt(self):
        if self.tulajdonsag.get() and not self.paletta.winfo_ismapped():
            self.paletta.pack(side="right", fill="y", before=self.vaszon)
            self.paletta_frissit()
        elif not self.tulajdonsag.get() and self.paletta.winfo_ismapped():
            self.paletta.pack_forget()
        self.rajzol()

    def allapot(self, s, naplo=False):
        self.allapot_v.set(s)
        if naplo:
            self.g._naplo(s + "\n")

    def kerdes(self, s):
        self.kerdes_v.set(s if len(s) < 58 else s[:55] + "…")
        self.allapot_v.set(s)

    def zarolt(self, e):
        return self.retegek.get(e["reteg"], {}).get("zarolt", False)

    def lathato(self, e):
        return self.retegek.get(e["reteg"], {}).get("lathato", True)

    # ================================================================ parancsok
    def inditas(self, nev):
        """Parancs indítása a szalagról, gyorsbillentyűvel vagy a parancssorból."""
        if nev.startswith("_"):
            self.megszakit(csendes=True)
            {"_teljes": self.teljes_nezet, "_elozo": self.elozo_nezet, "_retegek": self.retegkezelo,
             "_tulajdonsag": lambda: self._kapcsol(self.tulajdonsag), "_nyomtat": self.g.rajz_nyomtatas,
             "_kepernyo": self.g.teljes_kepernyo, "_visszavon": self.g.visszavonas, "_ujra": self.g.ujra,
             "_mind": self.mind_kijelol}[nev]()
            self.aktiv_gomb.set("")
            return
        if self.pa is not None:
            self.megszakit(csendes=True)
        self.pa_varakozo = None
        if nev in ("tm", "tb", "tt") and self.g.a is None:
            self.allapot("Előbb nyiss meg egy állományt.")
            return
        osztaly = PARANCSOK[nev]
        self.aktiv_gomb.set(nev)
        self.elozo_parancs = nev
        if osztaly.kijeloles:
            kij = self.kijelolt_objektumok()
            if not kij:
                self.pa_varakozo = nev
                self.kerdes(f"{osztaly.nev}: jelöld ki az objektumokat (kattintás, keret), majd Enter")
                self.rajzol()
                return
            self.pa = osztaly(self, kij)
        else:
            self.pa = osztaly(self)
        if self.pa is not None:
            self.kerdes(f"{self.pa.nev}: {self.pa.kerdes}")
        self.rajzol()

    def parancs_vege(self, uzenet_marad=False):
        self.pa = None
        self.pa_varakozo = None
        self.aktiv_gomb.set("")
        self.kerdes_v.set("Parancs:")
        if not uzenet_marad:
            pass
        self.rajzol()

    def megszakit(self, csendes=False):
        if self.pa is not None or self.pa_varakozo:
            self.pa = None
            self.pa_varakozo = None
            self.aktiv_gomb.set("")
            self.kerdes_v.set("Parancs:")
            if not csendes:
                self.allapot("Megszakítva.")
        elif self.fogo is not None:
            self.fogo = None
        elif not csendes:
            self.kij.clear()
            self.g.kijelol([], frissit=False)
            self.paletta_frissit()
        self.rajzol()

    def enter(self):
        if self.pa is not None:
            try:
                self.pa.enter()
            except ValueError as e:
                self.allapot(f"⚠ {e}")
            self.rajzol()
        elif self.pa_varakozo:
            nev = self.pa_varakozo
            if self.kijelolt_objektumok():
                self.inditas(nev)
        elif self.elozo_parancs:
            self.inditas(self.elozo_parancs)

    def pont_be(self, p):
        if self.pa is None:
            return False
        try:
            self.pa.pont((round(p[0], 4), round(p[1], 4)))
        except ValueError as e:
            self.allapot(f"⚠ {e}")
        self.dinamikus()
        return True

    def szo_be(self, s):
        if self.pa is not None and self.pa.szo(s.lower()):
            self.rajzol()
            return True
        return False

    # ---- modellműveletek (segédrajz) – minden módosítás előtt pillanatkép (visszavonás)
    def _reteg_biztos(self, e):
        self.retegek.setdefault(e["reteg"], {"lathato": True, "zarolt": False, "szin": None})

    def hozzaad(self, e):
        self.hozzaad_tobb([e])

    def hozzaad_tobb(self, lista):
        if not lista:
            return
        self.g._pillanat()
        for e in lista:
            self._reteg_biztos(e)
            self.ent.append(e)
        self.valtozott()

    def modosit(self, lista, fn):
        self.g._pillanat()
        for e in lista:
            if not self.zarolt(e):
                fn(e)
        self.valtozott()

    def csere(self, regi, ujak):
        self.csere_tobb({regi["id"]: ujak})

    def csere_tobb(self, cserek):
        self.g._pillanat()
        uj = []
        for e in self.ent:
            if e["id"] in cserek:
                uj += cserek[e["id"]]
                self.kij.discard(e["id"])
            else:
                uj.append(e)
        self.ent = uj
        self.valtozott()

    def torol_kijelolt(self, kij):
        seged = {e["id"] for e in kij if isinstance(e, dict) and not self.zarolt(e)}
        ep = [o for o in kij if not isinstance(o, dict) and o.tipus == "EPULETEK"]
        if seged:
            self.g._pillanat()
            self.ent = [e for e in self.ent if e["id"] not in seged]
            self.kij -= seged
        if ep:
            self.g.kijelolt = ep
            self.g.epulet_torol()
        elif any(not isinstance(o, dict) for o in kij):
            self.allapot("Földrészlet nem törölhető – a változástípusok (felosztás, egyesítés…) kezelik.")
        self.valtozott()

    def valtozott(self):
        self._cache = None
        self.paletta_frissit()
        self.rajzol()

    def kov_pontnev(self):
        nevek = {e.get("nev") for e in self.ent if e["t"] == "pont"}
        i = 1
        while f"S{i}" in nevek:
            i += 1
        return f"S{i}"

    def osszes_el(self):
        """Vágóél / határ: minden látható segédrajz-objektum és az E-ING földrészlet- és épülethatárok."""
        elek = [e for e in self.ent if self.lathato(e)]
        if self.g.a is not None:
            for o in self.g.a.tipusu("FOLDRESZLETEK", "EPULETEK"):
                for r in o.geometria or []:
                    elek.append(C.vonal(r, reteg="_EING"))
        return elek

    def szoveg_ker(self, cim, kerdes):
        return simpledialog.askstring(cim, kerdes, parent=self)

    # ---- kijelölés
    def kijelolt_objektumok(self):
        return [e for e in self.ent if e["id"] in self.kij] + list(self.g.kijelolt)

    def mind_kijelol(self):
        self.kij = {e["id"] for e in self.ent if self.lathato(e)}
        self._kijeloles_utan()

    def objektum_ott(self, p, csak_seged=False):
        """A pont közelében lévő objektum: előbb a (legközelebbi) segédrajz, aztán épület, földrészlet."""
        r = TUR_PX / self.nezet[2]
        legj, dmin = None, r
        for e in self.ent:
            if not self.lathato(e):
                continue
            d = C.tavolsag(e, p)
            if d <= dmin:
                legj, dmin = e, d
        if legj is not None or csak_seged or self.g.a is None:
            return legj
        from shapely.geometry import Point
        q = Point(p)
        for tip in ("EPULETEK", "FOLDRESZLETEK"):
            for o in self.g.a.tipusu(tip):
                if o.geometria and GE.poligon(o.geometria).contains(q):
                    return o
        return None

    def masolas(self):
        self.vagolap = [copy.deepcopy(e) for e in self.ent if e["id"] in self.kij]
        self.allapot(f"{len(self.vagolap)} objektum a vágólapon (Ctrl+V: beillesztés a kurzorhoz).")

    def beillesztes(self):
        if not self.vagolap or self.kurzor is None:
            return
        bb = [C.befoglalo(e) for e in self.vagolap]
        x0, y0 = min(b[0] for b in bb), min(b[1] for b in bb)
        dx, dy = self.kurzor[0] - x0, self.kurzor[1] - y0
        uj = [C.transzformal(C.masolat(e), C.mozgato(dx, dy)) for e in self.vagolap]
        self.hozzaad_tobb(uj)
        self.kij = {e["id"] for e in uj}
        self.rajzol()

    # ---- a gazda (E-ING lap) felé
    def vonalak_lista(self):
        """A változástípusok vonalai: a kijelölt segédrajz-vonalak, ha van ilyen, különben minden látható vonal."""
        kij = [e for e in self.ent if e["id"] in self.kij and e["t"] == "vonal"]
        forras = kij or [e for e in self.ent if e["t"] == "vonal" and self.lathato(e)]
        return [list(e["p"]) for e in forras]

    def sokszogek(self):
        """Zárt alakzatok (épület, részterület): a kijelölt, különben minden zárt segédrajz-objektum."""
        kij = [e for e in self.ent if e["id"] in self.kij]
        forras = kij or [e for e in self.ent if self.lathato(e)]
        return [C.zart_poligon(e)[0] for e in forras if C.zart_poligon(e) and (e["t"] == "kor" or e.get("zart"))]

    def vonal_objektumok(self):
        """A változástípusokhoz felhasználható segédrajz-objektumok (kijelölt, különben minden látható)."""
        kij = [e for e in self.ent if e["id"] in self.kij and e["t"] in ("vonal", "kor")]
        return kij or [e for e in self.ent if e["t"] in ("vonal", "kor") and self.lathato(e)]

    def eltavolit(self, idk):
        if idk:
            self.ent = [e for e in self.ent if e["id"] not in idk]
            self.kij -= set(idk)
            self.valtozott()

    def vonalak_beallit(self, lista):
        """A program által számított vonalak (pl. terület szerinti osztás) segédrajzba kerülnek, a korábbi
        SEGED-rétegű vonalak helyére."""
        self.ent = [e for e in self.ent if e["t"] != "vonal" or e["reteg"] != "SEGED"]
        for v in lista:
            if len(v) >= 2:
                self.ent.append(C.vonal(v))
        self.kij.clear()
        self.valtozott()

    def pontnevek(self):
        return {e["nev"]: e["p"] for e in self.ent if e["t"] == "pont" and e.get("nev")}

    # ================================================================ nézet
    def _kep(self, e, n):
        ce, cn, m = self.nezet
        return self.vaszon.winfo_width() / 2 + (e - ce) * m, self.vaszon.winfo_height() / 2 - (n - cn) * m

    def _vilag(self, x, y):
        ce, cn, m = self.nezet
        return ce + (x - self.vaszon.winfo_width() / 2) / m, cn - (y - self.vaszon.winfo_height() / 2) / m

    def _nezet_ment(self):
        if self.nezet is not None:
            self.nezetek = (self.nezetek + [self.nezet])[-30:]

    def teljes_nezet(self):
        a = self.g.a
        pts = []
        if a is not None:
            pts = [p for o in a.tipusu("FOLDRESZLETEK") for p in GE.toresponotok(o.geometria or [])]
            if not pts:
                pts = [o.geometria for o in a.tipusu("RESZLETPONTOK") if o.geometria]
        for e in self.ent:
            bb = C.befoglalo(e)
            pts += [(bb[0], bb[1]), (bb[2], bb[3])]
        if not pts:
            self.nezet = None
            self.rajzol()
            return
        self.ide(pts, 40)

    def elozo_nezet(self):
        if self.nezetek:
            self.nezet = self.nezetek.pop()
            self.rajzol()

    def ide(self, pts, keret=80):
        if not pts:
            return
        self._nezet_ment()
        w, h = max(self.vaszon.winfo_width(), 200), max(self.vaszon.winfo_height(), 200)
        e0, e1 = min(p[0] for p in pts), max(p[0] for p in pts)
        n0, n1 = min(p[1] for p in pts), max(p[1] for p in pts)
        m = min((w - keret) / max(e1 - e0, 5), (h - keret) / max(n1 - n0, 5))
        self.nezet = ((e0 + e1) / 2, (n0 + n1) / 2, min(m, 2000.0))
        self.rajzol()

    def _gorget(self, ev):
        if self.nezet is None:
            return
        ce, cn, m = self.nezet
        f = 1.25 if ev.delta > 0 else 0.8
        w, h = self.vaszon.winfo_width(), self.vaszon.winfo_height()
        e, n = ce + (ev.x - w / 2) / m, cn - (ev.y - h / 2) / m
        m2 = max(1e-3, min(m * f, 5000.0))
        self.nezet = (e - (ev.x - w / 2) / m2, n + (ev.y - h / 2) / m2, m2)
        self.rajzol()

    def _jobb_le(self, ev):
        self._fog = (ev.x, ev.y, False)
        if self.nezet is not None:
            self._nezet_ment()

    def _jobb_huz(self, ev):
        if self.nezet is None or self._fog is None:
            return
        fx, fy, _ = self._fog
        ce, cn, m = self.nezet
        self.nezet = (ce - (ev.x - fx) / m, cn + (ev.y - fy) / m, m)
        self._fog = (ev.x, ev.y, True)
        self.rajzol()

    def _jobb_fel(self, ev):
        mozgott = self._fog and self._fog[2]
        self._fog = None
        if not mozgott:
            if self.nezetek:
                self.nezetek.pop()
            self.enter()

    # ================================================================ gyorsítótár (rajz és illesztés)
    def ervenytelenit(self):
        self._cache = None

    def _gyors(self):
        if self._cache is not None:
            return self._cache
        a = self.g.a
        tetel, csucs, szak = [], {}, {}
        CELLA = 5.0

        def add_csucs(p, nev, tip="toresp"):
            csucs.setdefault((int(p[0] // CELLA), int(p[1] // CELLA)), []).append((p, nev, tip))

        def add_szak(p, q):
            e0, e1 = sorted((p[0], q[0]))
            n0, n1 = sorted((p[1], q[1]))
            for i in range(int(e0 // CELLA), int(e1 // CELLA) + 1):
                for j in range(int(n0 // CELLA), int(n1 // CELLA) + 1):
                    szak.setdefault((i, j), []).append((p, q))
        if a is not None:
            for o in a.objektumok:
                g = o.geometria
                if not g or o.t is None:
                    continue
                if isinstance(g, tuple):
                    tetel.append((o, None, (g[0], g[1], g[0], g[1])))
                    add_csucs(g, f"pont {o.get('PONTSZAM') or o.get('FELIRAT') or ''}".strip())
                    continue
                gy = g if o.t.geom == "felulet" else [g]
                pts = [p for r in gy for p in r]
                if not pts:
                    continue
                bb = (min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts))
                tetel.append((o, gy, bb))
                if o.tipus in ("FOLDRESZLETEK", "EPULETEK", "ALRESZLETEK"):
                    for r in gy:
                        for p, q in zip(r, r[1:]):
                            add_csucs(p, "töréspont")
                            add_csucs(((p[0] + q[0]) / 2, (p[1] + q[1]) / 2), "felezőpont", "felezo")
                            add_szak(p, q)
        for p_id, p in self.g._pontok().items():
            add_csucs(p, f"pont {p_id}")
        nevek = {"toresp": "végpont", "felezo": "felezőpont", "kozep": "középpont", "negyed": "negyedpont"}
        for e in self.ent:
            if not self.lathato(e):
                continue
            for p, tip in C.pontjai(e):
                add_csucs(p, nevek[tip], tip)
            for p, q in C.szakaszok(e):
                add_szak(p, q)
        self._cache = {"tetel": tetel, "csucs": csucs, "szak": szak, "cella": CELLA}
        return self._cache

    def _kozeli(self, idx, e, n, r):
        c = self._gyors()["cella"]
        ki = []
        for i in range(int((e - r) // c), int((e + r) // c) + 1):
            for j in range(int((n - r) // c), int((n + r) // c) + 1):
                ki += idx.get((i, j), [])
        return ki

    # ================================================================ illesztés
    def illeszt(self, x, y, alap=None):
        """A képpont illesztése. Vissza: ((E, N), típus, leírás); típus None, ha nincs illesztés."""
        e, n = self._vilag(x, y)
        if not self.illesztes.get() or self.nezet is None:
            return self._korlat((e, n), alap), None, ""
        r = TUR_PX / self.nezet[2]
        gy = self._gyors()
        legj = None

        def jobb(p, tip, nev, d):
            nonlocal legj
            if d <= r and (legj is None or d < legj[3] - 1e-9):
                legj = (p, tip, nev, d)
        engedve = {k for k, v in self.ill.items() if v.get()}
        for p, nev, tip in self._kozeli(gy["csucs"], e, n, r):
            if tip in engedve:
                jobb(p, tip, nev, math.hypot(p[0] - e, p[1] - n))
        if self.pa is not None and "toresp" in engedve:
            for q in self.pa.pontok:
                if isinstance(q, tuple) and len(q) == 2 and not isinstance(q[0], dict):
                    jobb(q, "toresp", "rajzolt pont", math.hypot(q[0] - e, q[1] - n))
        if legj:
            return legj[0], legj[1], legj[2]
        szak = self._kozeli(gy["szak"], e, n, r)
        if self.pa is not None and len(getattr(self.pa, "pontok", [])) >= 2:
            pts = [q for q in self.pa.pontok if isinstance(q, tuple) and not isinstance(q[0], dict)]
            szak = szak + list(zip(pts, pts[1:]))
        if "metszes" in engedve:
            kozel = [s for s in szak if C._szakasz_tav((e, n), *s) <= r]
            for i, s1 in enumerate(kozel):
                for s2 in kozel[i + 1:]:
                    m = C.metszespont(s1, s2)
                    if m:
                        jobb(m[0], "metszes", "metszéspont", math.hypot(m[0][0] - e, m[0][1] - n))
            if legj:
                return legj[0], legj[1], legj[2]
        if alap is not None and "meroleges" in engedve:
            for p, q in szak:
                t = _talppont(alap, p, q)
                if t:
                    jobb(t, "meroleges", "merőleges talppont", math.hypot(t[0] - e, t[1] - n))
            if legj:
                return legj[0], legj[1], legj[2]
        if "vonalon" in engedve:
            for p, q in szak:
                t = _vetit((e, n), p, q)
                jobb(t, "vonalon", "vonalon", math.hypot(t[0] - e, t[1] - n))
            if legj:
                return legj[0], legj[1], legj[2]
        return self._korlat((e, n), alap), None, ""

    def _korlat(self, p, alap):
        """Derékszög- és poláris kényszer a kiinduló ponthoz képest."""
        if alap is None or not (self.ortho.get() or self.polar.get()):
            return (round(p[0], 3), round(p[1], 3))
        dx, dy = p[0] - alap[0], p[1] - alap[1]
        d = math.hypot(dx, dy)
        if d == 0:
            return alap
        a = math.degrees(math.atan2(dy, dx))
        if self.ortho.get():
            ref = 0.0
            pts = [q for q in (self.pa.pontok if self.pa else []) if isinstance(q, tuple) and not isinstance(q[0], dict)]
            if len(pts) >= 2 and pts[-1] == alap:
                ref = math.degrees(math.atan2(pts[-1][1] - pts[-2][1], pts[-1][0] - pts[-2][0]))
            k = round((a - ref) / 90) * 90 + ref
        else:
            k = round(a / self.polar_lepes) * self.polar_lepes
            if abs(a - k) > 3:
                return (round(p[0], 3), round(p[1], 3))
        vet = d * math.cos(math.radians(a - k))
        return (round(alap[0] + vet * math.cos(math.radians(k)), 3), round(alap[1] + vet * math.sin(math.radians(k)), 3))

    def _alap(self):
        if self.fogo is not None:
            return self.fogo[2]
        return self.pa.alap if self.pa is not None else None

    # ================================================================ egér
    def _mozog(self, ev):
        if self.nezet is None:
            return
        p, tip, nev = self.illeszt(ev.x, ev.y, self._alap())
        self.kurzor, self.illeszt_info = p, (tip, nev)
        self.koord_v.set(f"Y {p[0]:,.2f}  X {p[1]:,.2f}".replace(",", " "))
        self.dinamikus()

    def _bal_le(self, ev):
        self.vaszon.focus_set()
        if self.nezet is None:
            return
        if self.pa is not None:
            if self.pa.objektumot_var:
                self.pont_be(self._vilag(ev.x, ev.y))        # objektumválasztás: a kattintás helye
            else:
                p, tip, nev = self.illeszt(ev.x, ev.y, self._alap())
                self.pont_be(p)
            return
        if self.fogo is not None:
            p, tip, nev = self.illeszt(ev.x, ev.y, self.fogo[2])
            self.fogo_vege(p)
            return
        f = self._fogo_ott(ev.x, ev.y)
        if f is not None:
            self.fogo = f
            self.allapot("Fogó: kattints az új helyre vagy írd be (@dY dX, koordináta) · Esc: mégse")
            return
        self.keret = (ev.x, ev.y, bool(ev.state & 0x0001))

    def fogo_vege(self, p):
        e, kulcs, _ = self.fogo
        self.fogo = None
        self.g._pillanat()
        C.fogo_mozgat(e, kulcs, p)
        self.valtozott()

    def _bal_huz(self, ev):
        if self.keret is None:
            return
        x0, y0, _ = self.keret
        v = self.vaszon
        v.delete("keret")
        metsz = ev.x < x0
        v.create_rectangle(x0, y0, ev.x, ev.y, outline=Z["kiemelo"], dash=(4, 3) if metsz else None,
                           tags=("keret", "din"))

    def _bal_fel(self, ev):
        if self.keret is None:
            return
        x0, y0, shift = self.keret
        self.keret = None
        self.vaszon.delete("keret")
        if abs(ev.x - x0) < 4 and abs(ev.y - y0) < 4:
            self._kijelol_pont(ev.x, ev.y, shift)
            return
        e0, n1 = self._vilag(min(x0, ev.x), min(y0, ev.y))
        e1, n0 = self._vilag(max(x0, ev.x), max(y0, ev.y))
        self.keret_kijeloles(e0, n0, e1, n1, metszo=ev.x < x0, hozza=shift)

    def keret_kijeloles(self, e0, n0, e1, n1, metszo=False, hozza=False):
        from shapely.geometry import LineString, box
        k = box(e0, n0, e1, n1)
        seged = set()
        for e in self.ent:
            if not self.lathato(e):
                continue
            bb = C.befoglalo(e)
            benne = e0 <= bb[0] and bb[2] <= e1 and n0 <= bb[1] and bb[3] <= n1
            if benne or (metszo and any(LineString(s).intersects(k) for s in C.szakaszok(e))) or \
                    (metszo and e["t"] in ("pont", "szoveg") and k.contains(GE.Point(e["p"]))):
                seged.add(e["id"])
        talalt = []
        for o, gy, bb in self._gyors()["tetel"]:
            if o.tipus not in ("FOLDRESZLETEK", "EPULETEK") or gy is None:
                continue
            p = GE.poligon(gy)
            if (metszo and p.intersects(k)) or (not metszo and k.contains(p)):
                talalt.append(o)
        if not hozza:
            self.kij = set()
        self.kij |= seged
        self.g.kijelol(talalt, hozza=hozza, frissit=False)
        self._kijeloles_utan()

    def _kijelol_pont(self, x, y, hozza):
        o = self.objektum_ott(self._vilag(x, y))
        if not hozza:
            self.kij = set()
            self.g.kijelol([], frissit=False)
        if isinstance(o, dict):
            self.kij ^= {o["id"]}
        elif o is not None:
            self.g.kijelol([o], hozza=True, valt=True, frissit=False)
        self._kijeloles_utan()

    def _kijeloles_utan(self):
        self.paletta_frissit()
        n = len(self.kijelolt_objektumok())
        if self.pa_varakozo and n:
            self.kerdes(f"{n} kijelölve – Enter: a parancs indítása")
        elif n:
            self.allapot(f"{n} objektum kijelölve · Del: törlés · a négyzetek (fogók) húzhatók · M, CO, RO, MI, SC…")
        self.rajzol()

    def _fogo_ott(self, x, y):
        for e in self.ent:
            if e["id"] not in self.kij or self.zarolt(e):
                continue
            for p, kulcs in C.fogok(e):
                px, py = self._kep(*p)
                if abs(px - x) <= 5 and abs(py - y) <= 5:
                    return (e, kulcs, p)
        return None

    def _dupla(self, ev):
        """Dupla kattintás. A Tk ilyenkor a második egyszerű kattintást nem küldi el – parancs közben ez is pont."""
        if self.pa is not None:
            self._bal_le(ev)
            return
        o = self.objektum_ott(self._vilag(ev.x, ev.y))
        if o is None:
            return
        if isinstance(o, dict):
            self.kij = {o["id"]}
            self.tulajdonsag.set(True)
            self._kapcsolo_valt()
        else:
            self.g.attributumok(o)

    # ================================================================ billentyűzet, parancssor
    def _billentyu(self, ev):
        if ev.char and ev.char.isprintable() and ev.char != " " and not (ev.state & 0x0004):
            self.parancs_e.focus_set()
            self.parancs_e.insert("end", ev.char)
            return "break"
        return None

    def _tortenet(self, irany):
        if not self.tortenet:
            return
        self.tort_i = max(0, min(len(self.tortenet) - 1, self.tort_i + irany))
        self.parancs_v.set(self.tortenet[self.tort_i])
        self.parancs_e.icursor("end")

    def parancs(self, szoveg=None):
        s = (szoveg if szoveg is not None else self.parancs_v.get()).strip()
        self.parancs_v.set("")
        if not s:
            self.enter()
            self.vaszon.focus_set()
            return
        self.tortenet.append(s)
        self.tort_i = len(self.tortenet)
        try:
            self._parancs(s)
        except ValueError as e:
            self.allapot(f"⚠ {e}")
        self.vaszon.focus_set()

    def _parancs(self, s):
        k = s.lower()
        if self.fogo is not None:
            self.fogo_vege(self.pont_ertelmez(s))
            return
        if self.pa is not None:
            if self.szo_be(k):
                return
            szamszeru = re.fullmatch(r"-?\d+(?:[.,]\d+)?|-?\d+-\d+(?:-\d+(?:[.,]\d+)?)?", k)
            if szamszeru and self.pa.szamot_var():
                v = szog_olvas(k) if "-" in k.lstrip("-") else float(k.replace(",", "."))
                self.pa.szam(v)
                self.rajzol()
                return
            if k in ALIAS and k not in self.g._pontok():
                self.inditas(ALIAS[k])
                return
            self.pont_be(self.pont_ertelmez(s))
            return
        if k in ALIAS:
            self.inditas(ALIAS[k])
            return
        p = self.pont_ertelmez(s)
        self.ide([(p[0] - 10, p[1] - 10), (p[0] + 10, p[1] + 10)])
        self.allapot(f"Ugrás: {p[0]:.2f}, {p[1]:.2f}")

    def pont_ertelmez(self, s):
        """Koordináta, relatív, poláris, pontszám vagy távolság a kurzor irányában."""
        alap = self._alap()
        pontok = self.g._pontok()
        t = s.strip()
        if t.lower().startswith("p") and t[1:] in pontok:
            return pontok[t[1:]]
        if t in pontok:
            return pontok[t]
        if re.fullmatch(r"[tT]\s*\d+(?:[.,]\d+)?", t):
            t = t[1:].strip()
            t = t if ("." in t or "," in t) else t + ".0"
        if t.startswith("@"):
            if alap is None:
                raise ValueError("Nincs kiinduló pont a relatív bevitelhez.")
            if "<" in t:
                d, a = t[1:].split("<", 1)
                d, a = float(d.replace(",", ".")), math.radians(szog_olvas(a))
                return (alap[0] + d * math.sin(a), alap[1] + d * math.cos(a))
            r = [float(x.replace(",", ".")) for x in re.split(r"[;\s]+|,(?=\s*-?\d)", t[1:].strip()) if x]
            if len(r) != 2:
                raise ValueError("Relatív bevitel: @dY dX  vagy  @távolság<irányszög")
            return (alap[0] + r[0], alap[1] + r[1])
        r = [x for x in re.split(r"[;\s]+", t.replace(",", " ")) if x]
        try:
            szamok = [float(x) for x in r]
        except ValueError:
            raise ValueError(f"Nem értelmezhető: „{s}” (parancs, pontszám, Y X, @dY dX, @táv<irányszög, t5)")
        if len(szamok) == 2:
            a_, b_ = szamok
            return (b_, a_) if a_ < 400000 < b_ else (a_, b_)
        if len(szamok) == 1:
            if alap is None or self.kurzor is None:
                raise ValueError("Távolsághoz előbb legyen kiinduló pont, és mutasd az irányt az egérrel.")
            irany = math.atan2(self.kurzor[1] - alap[1], self.kurzor[0] - alap[0])
            return (alap[0] + szamok[0] * math.cos(irany), alap[1] + szamok[0] * math.sin(irany))
        raise ValueError(f"Nem értelmezhető: „{s}”")

    # ================================================================ tulajdonságok paletta, rétegkezelő
    def paletta_frissit(self):
        if not self.paletta.winfo_ismapped():
            return
        for w in self.paletta.winfo_children():
            w.destroy()
        ttk.Label(self.paletta, text="TULAJDONSÁGOK", style="Csoport.TLabel").pack(anchor="w")
        kij = self.kijelolt_objektumok()
        if not kij:
            ttk.Label(self.paletta, text="Nincs kijelölés.", style="CardMuted.TLabel").pack(anchor="w", pady=4)
            ttk.Label(self.paletta, text=f"Aktuális réteg: {self.aktiv_reteg}", style="CardMuted.TLabel").pack(anchor="w")
            ttk.Label(self.paletta, text=f"Segédrajz: {len(self.ent)} objektum", style="CardMuted.TLabel").pack(anchor="w")
            return
        if len(kij) > 1:
            ttk.Label(self.paletta, text=f"{len(kij)} objektum", style="CardMuted.TLabel").pack(anchor="w", pady=4)
            seged = [e for e in kij if isinstance(e, dict)]
            if seged:
                self._reteg_valaszto(seged)
            return
        o = kij[0]
        if not isinstance(o, dict):
            sorok = [("Típus", o.tipus), ("Hrsz", o.get("HRSZ")), ("Felirat", o.get("FELIRAT")),
                     ("GEOBJ_ID", o.geobj_id or "– (új)"), ("Állapot", self.g.a.allapot(o)),
                     ("Jogi terület", o.get("JOGI_TERULET"))]
            if o.geometria and not isinstance(o.geometria, tuple):
                sorok.append(("Számított terület", f"{GE.poligon(o.geometria).area:.2f} m²"))
            for k, v in sorok:
                if v not in (None, ""):
                    ttk.Label(self.paletta, text=f"{k}: {v}", style="CardMuted.TLabel", wraplength=TM.P(220)).pack(anchor="w")
            ttk.Button(self.paletta, text="Adatok szerkesztése…", style="Muvelet.TButton",
                       command=lambda: self.g.attributumok(o)).pack(fill="x", pady=(6, 0))
            return
        ttk.Label(self.paletta, text=C.leiras(o), style="CardMuted.TLabel", wraplength=TM.P(220)).pack(anchor="w", pady=(2, 6))
        self._reteg_valaszto([o])
        mezok = []
        if o["t"] == "kor":
            mezok = [("Középpont Y", "c", 0), ("Középpont X", "c", 1), ("Sugár", "r", None)]
        elif o["t"] == "iv":
            mezok = [("Középpont Y", "c", 0), ("Középpont X", "c", 1), ("Sugár", "r", None)]
        elif o["t"] == "pont":
            mezok = [("Y", "p", 0), ("X", "p", 1), ("Név", "nev", None)]
        elif o["t"] == "szoveg":
            mezok = [("Y", "p", 0), ("X", "p", 1), ("Szöveg", "s", None), ("Magasság", "h", None)]
        elif o["t"] == "vonal":
            mezok = [m for i in range(min(len(o["p"]), 8)) for m in ((f"{i + 1}. pont Y", ("p", i), 0),
                                                                     (f"{i + 1}. pont X", ("p", i), 1))]
        valt = []
        for cim, kulcs, idx in mezok:
            sor = ttk.Frame(self.paletta, style="Card.TFrame")
            sor.pack(fill="x", pady=1)
            ttk.Label(sor, text=cim, style="CardMuted.TLabel", width=12).pack(side="left")
            ert = o["p"][kulcs[1]][idx] if isinstance(kulcs, tuple) else (o[kulcs][idx] if idx is not None else o[kulcs])
            var = tk.StringVar(value=f"{ert:.3f}" if isinstance(ert, float) else str(ert))
            ttk.Entry(sor, textvariable=var, width=12).pack(side="left", fill="x", expand=True)
            valt.append((kulcs, idx, var))

        def alkalmaz():
            self.g._pillanat()
            try:
                for kulcs, idx, var in valt:
                    s = var.get().strip()
                    if isinstance(kulcs, tuple):
                        p = list(o["p"][kulcs[1]])
                        p[idx] = float(s.replace(",", "."))
                        o["p"][kulcs[1]] = tuple(p)
                    elif idx is not None:
                        p = list(o[kulcs])
                        p[idx] = float(s.replace(",", "."))
                        o[kulcs] = tuple(p)
                    elif kulcs in ("r", "h"):
                        o[kulcs] = float(s.replace(",", "."))
                    else:
                        o[kulcs] = s
            except ValueError:
                self.allapot("⚠ Hibás szám a tulajdonságoknál.")
            self.valtozott()
        if mezok:
            ttk.Button(self.paletta, text="Alkalmaz", style="Muvelet.TButton", command=alkalmaz).pack(fill="x", pady=(6, 0))

    def _reteg_valaszto(self, lista):
        sor = ttk.Frame(self.paletta, style="Card.TFrame")
        sor.pack(fill="x", pady=2)
        ttk.Label(sor, text="Réteg", style="CardMuted.TLabel", width=12).pack(side="left")
        var = tk.StringVar(value=lista[0]["reteg"] if len({e["reteg"] for e in lista}) == 1 else "")
        cb = ttk.Combobox(sor, textvariable=var, values=list(self.retegek), width=12)
        cb.pack(side="left", fill="x", expand=True)

        def valt(_=None):
            r = var.get().strip()
            if not r:
                return
            self.retegek.setdefault(r, {"lathato": True, "zarolt": False, "szin": None})
            self.g._pillanat()
            for e in lista:
                e["reteg"] = r
            self.valtozott()
        cb.bind("<<ComboboxSelected>>", valt)
        cb.bind("<Return>", valt)

    def retegkezelo(self):
        """Rétegkezelő: az E-ING rétegek láthatósága, a segédrajz rétegei (látható, zárolt, szín, aktuális)."""
        ab = tk.Toplevel(self)
        ab.title("Rétegek")
        ab.transient(self.winfo_toplevel())
        ab.configure(bg=Z["kartya"], padx=14, pady=12)
        TM.cimsor(ab, TM.sotet_e)
        self._reteg_ablak = ab
        ttk.Label(ab, text="E-ING ÁLLOMÁNY", style="Csoport.TLabel").grid(row=0, column=0, columnspan=4, sticky="w")
        sor = 1
        for k, nev, _ in RETEGEK_EING:
            ttk.Checkbutton(ab, text=nev, variable=self.reteg[k], command=self.rajzol).grid(row=sor, column=0,
                                                                                         columnspan=4, sticky="w")
            sor += 1
        ttk.Label(ab, text="SEGÉDRAJZ (a kijelölt az aktuális réteg)", style="Csoport.TLabel").grid(
            row=sor, column=0, columnspan=4, sticky="w", pady=(10, 2))
        sor += 1
        for i, c in enumerate(("Réteg", "Látható", "Zárolt", "Szín")):
            ttk.Label(ab, text=c, style="CardMuted.TLabel").grid(row=sor, column=i, sticky="w", padx=(0, 10))
        sor += 1
        akt = tk.StringVar(value=self.aktiv_reteg)
        for nev, r in sorted(self.retegek.items()):
            lv, zv = tk.BooleanVar(value=r["lathato"]), tk.BooleanVar(value=r["zarolt"])
            sv = tk.StringVar(value=next((k for k, v in SZINEK.items() if v == r["szin"]), "fehér/fekete"))
            ttk.Radiobutton(ab, text=f"{nev} ({sum(1 for e in self.ent if e['reteg'] == nev)})", value=nev,
                            variable=akt).grid(row=sor, column=0, sticky="w")

            def frissit(n=nev, lv=lv, zv=zv, sv=sv):
                self.retegek[n].update(lathato=lv.get(), zarolt=zv.get(), szin=SZINEK[sv.get()])
                self.valtozott()
            ttk.Checkbutton(ab, variable=lv, command=frissit).grid(row=sor, column=1)
            ttk.Checkbutton(ab, variable=zv, command=frissit).grid(row=sor, column=2)
            cb = ttk.Combobox(ab, textvariable=sv, values=list(SZINEK), state="readonly", width=11)
            cb.grid(row=sor, column=3, pady=1)
            cb.bind("<<ComboboxSelected>>", lambda e, f=frissit: f())
            sor += 1
        uj_v = tk.StringVar()
        ttk.Entry(ab, textvariable=uj_v, width=16).grid(row=sor, column=0, columnspan=2, sticky="we", pady=(10, 0))

        def uj():
            n = uj_v.get().strip()
            if n and n not in self.retegek:
                self.retegek[n] = {"lathato": True, "zarolt": False, "szin": None}
                self.aktiv_reteg = n
                ab.destroy()
                self.retegkezelo()

        ttk.Button(ab, text="Új réteg", command=uj).grid(row=sor, column=2, columnspan=2, sticky="we", pady=(10, 0))

        def kesz():
            self.aktiv_reteg = akt.get()
            self.allapot(f"Aktuális réteg: {self.aktiv_reteg}")
            ab.destroy()
            self.paletta_frissit()
        ttk.Button(ab, text="Rendben", style="Accent.TButton", command=kesz).grid(row=sor + 1, column=0, columnspan=4,
                                                                               sticky="e", pady=(12, 0))

    # ================================================================ rajzolás
    def _szin(self, e):
        return self.retegek.get(e["reteg"], {}).get("szin") or Z["szoveg"]

    def rajzol(self):
        v = self.vaszon
        v.delete("all")
        w, h = max(v.winfo_width(), 50), max(v.winfo_height(), 50)
        if self.nezet is None:
            v.create_text(w / 2, h / 2, fill=Z["halvany"], font=TM.BETU["alap"], justify="center",
                          text="Nyisd meg az E-ING adatszolgáltatásban kapott GML-t\n(vagy próbáld ki a próbaállománnyal).")
            return
        m = self.nezet[2]
        e0, n1 = self._vilag(0, 0)
        e1, n0 = self._vilag(w, h)
        self._rkepek, v._export_kepek = [], {}
        for r in getattr(self, "raszterek", []):
            if r.lathato:
                self._raszter_rajz(r, w, h, e0, e1, n0, n1)
        if self.racs.get():
            self._racs(w, h, m, e0, e1, n0, n1)
        if self.g.a is not None:
            self._eing_rajz(m, e0, e1, n0, n1)
        for e in self.ent:
            if not self.lathato(e):
                continue
            bb = C.befoglalo(e)
            if bb[2] < e0 or bb[0] > e1 or bb[3] < n0 or bb[1] > n1:
                continue
            kij = e["id"] in self.kij
            self._ent_rajz(e, self._szin(e) if not kij else Z["kiemelo"], 2 if kij else 1.4, dash=(6, 3) if kij else None)
            if kij and not self.zarolt(e):
                for p, _ in C.fogok(e):
                    x, y = self._kep(*p)
                    v.create_rectangle(x - 4, y - 4, x + 4, y + 4, fill=Z["kiemelo"], outline=Z["kartya"])
        self._meretarany(w, h, m)
        self.dinamikus()

    def _raszter_rajz(self, r, w, h, e0, e1, n0, n1):
        try:
            res = r.kivagas(e0, e1, n0, n1, w, h)
        except Exception:
            return
        if res is None:
            return
        from PIL import ImageTk
        kep, x, y = res
        ph = ImageTk.PhotoImage(kep)
        self._rkepek.append(ph)
        i = self.vaszon.create_image(x, y, image=ph, anchor="nw")
        self.vaszon._export_kepek[i] = kep

    def _racs(self, w, h, m, e0, e1, n0, n1):
        lep = 10 ** math.floor(math.log10(40 / m))
        for k in (1, 2, 5, 10):
            if k * lep * m >= 40:
                lep *= k
                break
        v = self.vaszon
        x = math.floor(e0 / lep) * lep
        while x <= e1:
            px, _ = self._kep(x, 0)
            v.create_line(px, 0, px, h, fill=Z["keret"])
            x += lep
        y = math.floor(n0 / lep) * lep
        while y <= n1:
            _, py = self._kep(0, y)
            v.create_line(0, py, w, py, fill=Z["keret"])
            y += lep

    def _ent_rajz(self, e, szin, vast=1.4, dash=None, tag=None):
        v = self.vaszon
        t = e["t"]
        lap = lambda pts: [c for p in pts for c in self._kep(*p)]
        tags = (tag,) if tag else ()
        kw = {"fill": szin, "width": vast, "tags": tags}
        if dash:
            kw["dash"] = dash
        if t == "vonal":
            pts = e["p"] + ([e["p"][0]] if e.get("zart") else [])
            if len(pts) >= 2:
                v.create_line(*lap(pts), **kw)
        elif t == "kor":
            x, y = self._kep(*e["c"])
            r = e["r"] * self.nezet[2]
            v.create_oval(x - r, y - r, x + r, y + r, outline=szin, width=vast, dash=dash or (), tags=tags)
        elif t == "iv":
            v.create_line(*lap(C.iv_pontok(e["c"], e["r"], e["a0"], e["a1"])), **kw)
        elif t == "pont":
            x, y = self._kep(*e["p"])
            v.create_line(x - 5, y, x + 5, y, fill=szin, width=vast, tags=tags)
            v.create_line(x, y - 5, x, y + 5, fill=szin, width=vast, tags=tags)
            if e.get("nev"):
                v.create_text(x + 6, y - 7, text=e["nev"], anchor="w", fill=szin, font=("Segoe UI", 8), tags=tags)
        elif t == "szoveg":
            x, y = self._kep(*e["p"])
            meret = max(6, min(200, int(e["h"] * self.nezet[2] * 0.75)))
            v.create_text(x, y, text=e["s"], anchor="sw", fill=szin, angle=e["forg"], font=("Segoe UI", -meret), tags=tags)
        elif t == "meret":
            a, b = C.meret_vonal(e)
            v.create_line(*self._kep(*e["p1"]), *self._kep(*a), fill=szin, width=1, tags=tags)
            v.create_line(*self._kep(*e["p2"]), *self._kep(*b), fill=szin, width=1, tags=tags)
            v.create_line(*self._kep(*a), *self._kep(*b), fill=szin, width=vast, arrow="both", tags=tags)
            c = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            ang = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
            if ang > 90 or ang < -90:
                ang += 180
            x, y = self._kep(*c)
            v.create_text(x, y - 2, text=f"{C.hossz(e):.2f}", anchor="s", angle=ang, fill=szin,
                          font=("Segoe UI", 9, "bold"), tags=tags)

    def _eing_rajz(self, m, e0, e1, n0, n1):
        v = self.vaszon
        a = self.g.a
        kij = {id(o) for o in self.g.kijelolt}
        lap = lambda r: [c for p in r for c in self._kep(*p)]
        lathato = lambda bb: not (bb[2] < e0 or bb[0] > e1 or bb[3] < n0 or bb[1] > n1)
        szin_all = {"uj": Z["ok"], "modositott": Z["figyelem"]}
        R = self.reteg
        mt = getattr(self.g, "munkaterulet", None)
        tetel = [t for t in self._gyors()["tetel"] if lathato(t[2])]
        if mt is not None:
            for g in getattr(mt, "geoms", [mt]):
                v.create_line(*lap(list(g.exterior.coords)), fill=Z["kiemelo"], dash=(8, 4), width=2)
        for o, gy, bb in tetel:
            if gy is None:
                continue
            if (o.tipus == "TERMOFOLD_MINOSEGI_OSZTALYOK" and R["minoseg"].get()) or \
                    (o.tipus == "ALRESZLETEK" and R["alreszlet"].get()):
                for r in gy:
                    v.create_line(*lap(r), fill=Z["halvany"], dash=(2, 4) if o.tipus == "ALRESZLETEK" else (1, 6))
        if R["megszuno"].get():
            for t, mz, g in a.torolt:
                if t in ("FOLDRESZLETEK", "EPULETEK") and g:
                    for r in g:
                        v.create_line(*lap(r), fill=Z["hiba"], dash=(5, 3))
        if R["epulet"].get():
            for o, gy, bb in tetel:
                if o.tipus != "EPULETEK" or gy is None:
                    continue
                all_ = a.allapot(o)
                v.create_polygon(*lap(gy[0]), fill=Z["kartya2"],
                                 outline=Z["kiemelo"] if id(o) in kij else szin_all.get(all_, Z["halvany"]),
                                 width=3 if id(o) in kij else (2 if all_ != "valtozatlan" else 1))
                if R["felirat"].get() and (bb[2] - bb[0]) * m > 30:
                    c = ((bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2)
                    v.create_text(*self._kep(*c), text=o.get("FELIRAT") or "", fill=Z["halvany"], font=("Segoe UI", 7))
        if R["foldreszlet"].get():
            for o, gy, bb in tetel:
                if o.tipus != "FOLDRESZLETEK" or gy is None:
                    continue
                all_ = a.allapot(o)
                szin = Z["kiemelo"] if id(o) in kij else szin_all.get(all_, Z["szoveg"])
                if mt is not None and szin == Z["szoveg"] and not self.g.munkateruleten(o):
                    szin = Z["halvany"]
                for r in gy:
                    v.create_line(*lap(r), fill=szin, width=3 if id(o) in kij else (2 if all_ != "valtozatlan" else 1))
        if R["felirat"].get():
            from . import kodok as K
            for o, gy, bb in tetel:
                if o.tipus == "FOLDRESZLETEK" and gy and (bb[2] - bb[0]) * m > 24:
                    c = self._felirat_hely(o, gy, bb)
                    all_ = a.allapot(o)
                    v.create_text(*self._kep(c.x, c.y), text=o.get("FELIRAT") or o.get("HRSZ"),
                                  fill=Z["kiemelo"] if id(o) in kij else szin_all.get(all_, Z["szoveg"]),
                                  font=TM.BETU["felkover"] if all_ != "valtozatlan" else TM.BETU["kicsi"])
                elif o.tipus == "ALRESZLETEK" and gy and R["alreszlet"].get() and (bb[2] - bb[0]) * m > 60:
                    c = GE.poligon(gy).representative_point()
                    x, y = self._kep(c.x, c.y)
                    v.create_text(x, y + 14, text=f"{o.get('ALATORES') or ''} {K.MUVAG_ROVID.get(o.szam('MUVEL_AG'), '')}".strip(),
                                  fill=Z["halvany"], font=("Segoe UI", 7))
        if R["reszletpont"].get() and m > 0.8:
            for o, gy, bb in tetel:
                if o.tipus != "RESZLETPONTOK":
                    continue
                x, y = self._kep(bb[0], bb[1])
                szin = Z["ok"] if a.allapot(o) == "uj" else Z["halvany"]
                v.create_oval(x - 2, y - 2, x + 2, y + 2, fill=szin, outline="")
                if R["pontszam"].get() and m > 7:
                    v.create_text(x + 4, y - 6, text=o.get("PONTSZAM") or "", anchor="w", fill=szin, font=("Segoe UI", 7))
        if R["cimkoord"].get():
            for o, gy, bb in tetel:
                if o.tipus == "CIMKOORDINATA":
                    x, y = self._kep(bb[0], bb[1])
                    v.create_oval(x - 3, y - 3, x + 3, y + 3, fill=Z["szoveg"] if a.allapot(o) != "valtozatlan" else "",
                                  outline=Z["szoveg"])
        if R["segedpont"].get():
            for nev, (pe, pn) in list(getattr(self.g, "kulso_pontok", {}).items()) + list(self.g._geo_pontok().items()):
                if e0 <= pe <= e1 and n0 <= pn <= n1:
                    x, y = self._kep(pe, pn)
                    v.create_rectangle(x - 3, y - 3, x + 3, y + 3, outline=Z["figyelem"])
                    if m > 3:
                        v.create_text(x + 5, y + 7, text=nev, anchor="w", fill=Z["figyelem"], font=("Segoe UI", 7))

    def _felirat_hely(self, o, gy, bb):
        hely = self._gyors().setdefault("felirat", {})
        if id(o) not in hely:
            p = GE.poligon(gy)
            ep = [GE.poligon(g2) for o2, g2, b2 in self._gyors()["tetel"] if o2.tipus == "EPULETEK" and g2
                  and not (b2[2] < bb[0] or b2[0] > bb[2] or b2[3] < bb[1] or b2[1] > bb[3])]
            szabad = p.difference(GE.egyesit(ep)) if ep else p
            if szabad.is_empty or szabad.area < 0.2 * p.area:
                szabad = p
            hely[id(o)] = max(GE.darabok(szabad), key=lambda d: d.area).representative_point() \
                if szabad.geom_type == "MultiPolygon" else szabad.representative_point()
        return hely[id(o)]

    def _meretarany(self, w, h, m):
        cel = 120 / m
        lep = 10 ** math.floor(math.log10(cel))
        for k in (1, 2, 5, 10):
            if k * lep * m >= 60:
                lep *= k
                break
        x0, y0 = 14, h - 14
        hossz = lep * m
        v = self.vaszon
        v.create_line(x0, y0, x0 + hossz, y0, fill=Z["szoveg"], width=2)
        v.create_line(x0, y0 - 4, x0, y0 + 2, fill=Z["szoveg"])
        v.create_line(x0 + hossz, y0 - 4, x0 + hossz, y0 + 2, fill=Z["szoveg"])
        v.create_text(x0 + hossz / 2, y0 - 9, text=f"{lep:g} m", fill=Z["szoveg"], font=("Segoe UI", 8))

    def dinamikus(self):
        """Előnézet, gumivonal, illesztési jel – teljes újrarajzolás nélkül."""
        v = self.vaszon
        v.delete("din")
        if self.kurzor is None or self.nezet is None:
            return
        x, y = self._kep(*self.kurzor)
        alap = self._alap()
        if self.pa is not None:
            try:
                for e in self.pa.elonezet(self.kurzor):
                    self._ent_rajz(e, Z["kiemelo"], 1.2, dash=(4, 3), tag="din")
            except (ValueError, ZeroDivisionError):
                pass
        if self.fogo is not None:
            e = copy.deepcopy(self.fogo[0])
            C.fogo_mozgat(e, self.fogo[1], self.kurzor)
            self._ent_rajz(e, Z["figyelem"], 1.2, dash=(4, 3), tag="din")
        if alap is not None:
            ax, ay = self._kep(*alap)
            d = math.dist(alap, self.kurzor)
            if d > 0:
                v.create_line(ax, ay, x, y, fill=Z["halvany"], dash=(1, 3), tags="din")
                v.create_text(x + 14, y + 14, anchor="nw", tags="din", fill=Z["kiemelo"], font=("Segoe UI", 8),
                              text=f"{d:.3f} m  {dms(iranyszog(alap, self.kurzor))}")
        tip, nev = self.illeszt_info or (None, "")
        if tip:
            s, f = 6, Z["figyelem"]
            if tip == "toresp":
                v.create_rectangle(x - s, y - s, x + s, y + s, outline=f, width=2, tags="din")
            elif tip == "felezo":
                v.create_polygon(x, y - s, x + s, y + s, x - s, y + s, fill="", outline=f, width=2, tags="din")
            elif tip == "kozep":
                v.create_oval(x - s, y - s, x + s, y + s, outline=f, width=2, tags="din")
                v.create_line(x - 2, y, x + 2, y, fill=f, tags="din")
            elif tip == "negyed":
                v.create_polygon(x, y - s, x + s, y, x, y + s, x - s, y, fill="", outline=f, width=2, tags="din")
            elif tip == "metszes":
                v.create_line(x - s, y - s, x + s, y + s, fill=f, width=2, tags="din")
                v.create_line(x - s, y + s, x + s, y - s, fill=f, width=2, tags="din")
            elif tip == "meroleges":
                v.create_line(x - s, y + s, x + s, y + s, fill=f, width=2, tags="din")
                v.create_line(x, y + s, x, y - s, fill=f, width=2, tags="din")
            else:
                v.create_line(x - s, y - s, x + s, y + s, fill=f, width=2, tags="din")
                v.create_line(x - s, y + s, x + s, y - s, fill=f, width=2, tags="din")
                v.create_line(x - s, y - s, x + s, y - s, fill=f, width=2, tags="din")
                v.create_line(x - s, y + s, x + s, y + s, fill=f, width=2, tags="din")
            v.create_text(x + 10, y - 12, text=nev, anchor="w", fill=f, font=("Segoe UI", 8), tags="din")


# ---------------------------------------------------------------- geometriai segédek
def _vetit(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    l2 = dx * dx + dy * dy
    if l2 == 0:
        return a
    t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / l2))
    return (round(a[0] + t * dx, 3), round(a[1] + t * dy, 3))


def _talppont(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    l2 = dx * dx + dy * dy
    if l2 == 0:
        return None
    t = ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / l2
    if not 0 < t < 1:
        return None
    return (round(a[0] + t * dx, 3), round(a[1] + t * dy, 3))
