# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Beadási csomag és kitűzési dokumentáció.

Beadási csomag (egy mappába, egy kattintással): változási állomány (GML – csak ha van változás), változási vázrajz
területkimutatással (PDF), mérési vázlat (PDF) és zippelt DXF-je, koordinátajegyzék (PDF: alappontok, új és megszűnő
részletpontok pontszám szerint, cm élességgel; címkoordináták méter élességgel), műszaki leírás (PDF – csak az
állományból kiolvasott és a megadott adatokból). A program ellenőrzi a fájlméretet (E-ING-feltöltés: legfeljebb 25 MB).

Kitűzési dokumentáció: a kitűzendő (új) határpontok listája CSV-ben a terepi kézivezérlőhöz, kitűzési vázlat
kitűzési méretekkel (PDF), kitűzési jegyzőkönyv kitöltendő rovatokkal (PDF)."""
import csv, datetime, os

from . import geom as GE
from . import kodok as K
from .pdf_iro import Pdf

MAX_MB = 25.0
A4 = (210, 297)


def _pontkulcs(p):
    from .vazrajz import _pontkulcs as pk
    return pk(p)


def _telepules(a):
    f0 = next(iter(a.tipusu("FOLDRESZLETEK")), None)
    if f0 is None:
        return "", ""
    return (K.telepules_nev(f0.szam("TELEPULES_ID")) or "", K.fekvesek().get(f0.szam("FEKVES"), ""))


def _erintett_hrsz(a):
    v = a.valtozasok()
    h = {o.get("HRSZ") for o in v["uj"] + v["modositott"] if o.get("HRSZ")}
    h |= {m.get("HRSZ") for _, m, _ in v["torolt"] if m.get("HRSZ")}
    return sorted(h, key=_pontkulcs)


def _datum(ad):
    return (ad or {}).get("datum") or datetime.date.today().strftime("%Y. %m. %d.")


# ------------------------------------------------------------------ koordinátajegyzék
def koord_adatok(a, mert=None):
    """{"alappont", "uj", "megszuno": [(pontszám, (Y, X), kód, mért pontszám)], "cimek": [(hrsz, sorszám, (Y, X))]}"""
    from . import pontok as PO
    mert_psz = {id(x["obj"]): x["mert"] for x in PO.azonositas(a, mert)} if mert else {}
    v = a.valtozasok()

    def uj(tipus):
        return sorted(((o.get("PONTSZAM") or "", o.geometria, o.get("PONTKOD") or "", mert_psz.get(id(o)) or "")
                       for o in v["uj"] if o.tipus == tipus and isinstance(o.geometria, tuple)),
                      key=lambda x: _pontkulcs(x[0]))
    megszuno = sorted(((m.get("PONTSZAM") or "", g, m.get("PONTKOD") or "", "") for t, m, g in v["torolt"]
                       if t == "RESZLETPONTOK" and isinstance(g, tuple)), key=lambda x: _pontkulcs(x[0]))
    cimek = sorted(((o.get("HRSZ") or "", o.get("FELIRAT") or "", o.geometria) for o in v["uj"]
                    if o.tipus == "CIMKOORDINATA" and isinstance(o.geometria, tuple)),
                   key=lambda x: (_pontkulcs(x[0]), _pontkulcs(x[1])))
    return {"alappont": uj("VIZSZINTES_ALAPPONTOK"), "uj": uj("RESZLETPONTOK"), "megszuno": megszuno, "cimek": cimek}


class _Iro:
    """Egyszerű, lapozó A4-es szövegíró (y felfelé nő, mm)."""
    def __init__(self, cim, alcim=""):
        self.pdf = Pdf(cim, "")
        self.cim, self.alcim = cim, alcim
        self.oldal = 0
        self._uj_lap()

    def _uj_lap(self):
        self.l = self.pdf.lap(*A4)
        self.oldal += 1
        self.l.szoveg(20, 280, self.cim, 13, True)
        if self.alcim:
            self.l.szoveg(20, 274, self.alcim, 8.5)
        self.l.vonal([(20, 271), (190, 271)], 0.3)
        self.l.szoveg(190, 10, f"{self.oldal}. oldal", 7.5, igazit="jobb")
        self.y = 264

    def hely(self, mm):
        if self.y - mm < 18:
            self._uj_lap()

    def cimsor(self, s):
        self.hely(14)
        self.y -= 3
        self.l.szoveg(20, self.y, s, 10, True)
        self.y -= 6

    def bekezdes(self, s, meret=9):
        self.hely(10)
        self.y = self.l.tordel(20, self.y, s, 170, meret) - 1.5

    def tabla(self, fej, sorok, szelek, igazit=None, sor_mm=4.8, ures_sorok=0):
        igazit = igazit or ["bal"] * len(fej)
        xs = [20]
        for w in szelek:
            xs.append(xs[-1] + w)

        def sor(ertekek, felkover=False):
            self.hely(sor_mm + 1)
            for i, v in enumerate(ertekek):
                x = xs[i] + 1.5 if igazit[i] == "bal" else (xs[i + 1] - 1.5 if igazit[i] == "jobb" else (xs[i] + xs[i + 1]) / 2)
                self.l.szoveg(x, self.y - sor_mm + 1.4, "" if v is None else str(v), 8.5, felkover, igazit[i])
            self.l.vonal([(xs[0], self.y - sor_mm), (xs[-1], self.y - sor_mm)], 0.15)
            self.y -= sor_mm
        self.hely(sor_mm * 2 + 1)
        self.l.vonal([(xs[0], self.y), (xs[-1], self.y)], 0.3)
        sor(fej, True)
        for r in sorok:
            sor(r)
        for _ in range(ures_sorok):
            sor([""] * len(fej))
        self.y -= 3

    def ment(self, ut):
        self.pdf.ment(ut)
        return ut


def koordinatajegyzek_pdf(a, ut, mert=None, ad=None):
    """A koordinátajegyzék PDF-ben. Vissza: (új pontok száma, megszűnők száma)."""
    d = koord_adatok(a, mert)
    tel, fek = _telepules(a)
    hrsz = _erintett_hrsz(a)
    ad = ad or {}
    alcim = " · ".join(x for x in (tel and f"{tel} ({fek.lower()})" if fek else tel,
                                   hrsz and "hrsz " + ", ".join(hrsz[:12]) + (" …" if len(hrsz) > 12 else ""),
                                   ad.get("munkaszam") and f"Munkaszám: {ad['munkaszam']}", _datum(ad)) if x)
    w = _Iro("KOORDINÁTAJEGYZÉK (EOV)", alcim)
    fej = ("Pontszám", "Mért pontszám", "Y (m)", "X (m)", "Pontkód")
    sz = (30, 30, 40, 40, 30)
    ig = ("bal", "bal", "jobb", "jobb", "bal")
    for cim, kulcs in (("Alappontok", "alappont"), ("Új részletpontok", "uj"), ("Megszűnő részletpontok", "megszuno")):
        lista = d[kulcs]
        if not lista and kulcs == "alappont":
            continue
        w.cimsor(f"{cim} ({len(lista)} db)")
        if lista:
            w.tabla(fej, [(p, m, f"{g[0]:.2f}", f"{g[1]:.2f}", k) for p, g, k, m in lista], sz, ig)
        else:
            w.bekezdes("Nincs.")
    if d["cimek"]:
        w.cimsor(f"Új címkoordináták ({len(d['cimek'])} db, méter élességgel)")
        w.tabla(("Hrsz", "Sorszám", "Y (m)", "X (m)"), [(h, s, f"{g[0]:.0f}", f"{g[1]:.0f}") for h, s, g in d["cimek"]],
                (40, 30, 40, 40), ("bal", "bal", "jobb", "jobb"))
    w.bekezdes("A koordináták az Egységes Országos Vetületi rendszerben (EOV) értendők.", 8)
    w.ment(ut)
    return len(d["uj"]), len(d["megszuno"])


# ------------------------------------------------------------------ műszaki leírás
def muszaki_leiras_pdf(a, ut, ad=None, mert=None, ellenorzes=None):
    """Műszaki leírás – csak az állományból kiolvasható és a megadott (ad) adatokból; ami nincs megadva, az kimarad.
    ellenorzes: (hibák száma, figyelmeztetések száma) vagy None."""
    from . import vazrajz as EZ
    ad = ad or {}
    tel, fek = _telepules(a)
    hrsz = _erintett_hrsz(a)
    d = koord_adatok(a, mert)
    w = _Iro("MŰSZAKI LEÍRÁS", " · ".join(x for x in (ad.get("munkaszam") and f"Munkaszám: {ad['munkaszam']}",
                                                       _datum(ad)) if x))
    szam = [0]

    def fej(cim):
        szam[0] += 1
        w.cimsor(f"{szam[0]}. {cim}")
    fej("Általános adatok")
    sorok = [("Település", tel), ("Fekvés", fek), ("Érintett helyrajzi számok", ", ".join(hrsz)),
             ("A változás jellege", ad.get("valtozas")), ("Munkaszám", ad.get("munkaszam")),
             ("Adatszolgáltatás iktatószáma", ad.get("iktatoszam")),
             ("Készítő", " – ".join(x for x in (ad.get("keszito"), ad.get("szekhely")) if x))]
    for k, v in sorok:
        if v:
            w.bekezdes(f"{k}: {v}")
    try:
        elotte, utana = EZ.allapotok(a)
    except Exception:
        elotte, utana = [], []
    if elotte or utana:
        fej("A változás")
        for cim, lista in (("A változás előtti állapot", elotte), ("A változás utáni állapot", utana)):
            if lista:
                w.bekezdes(f"{cim}: " + "; ".join(f"{x['hrsz']} – {x['terulet']} m²" if x.get("terulet") is not None
                                                     else x["hrsz"] for x in lista) + ".")
    vj = [o for o in a.valtozasok()["uj"] if o.tipus == "SZOLGALMI_JOG_TERULET"]
    if vj:
        fej("Szolgalmi jog")
        w.bekezdes("Szolgalmi jogi terület: " + "; ".join(f"{o.get('HRSZ')} – {o.get('JOGI_TERULET')} m²" for o in vj)
                   + ".")
    fej("Felhasznált adatok, vonatkoztatási rendszer")
    w.bekezdes("Kiinduló adat: az E-ING földmérési adatszolgáltatás"
               + (f" (iktatószám: {ad['iktatoszam']})" if ad.get("iktatoszam") else "")
               + ". A koordináták az Egységes Országos Vetületi rendszerben (EOV) értendők.")
    if ad.get("meres_modszer") or ad.get("muszer"):
        fej("Mérés")
        if ad.get("meres_modszer"):
            w.bekezdes(f"Mérési módszer: {ad['meres_modszer']}")
        if ad.get("muszer"):
            w.bekezdes(f"Műszer: {ad['muszer']}")
    fej("Pontok")
    t = f"Új részletpontok: {len(d['uj'])} db"
    if d["uj"]:
        t += f" ({d['uj'][0][0]} – {d['uj'][-1][0]})"
    t += f"; megszűnő részletpontok: {len(d['megszuno'])} db"
    if d["alappont"]:
        t += f"; új alappontok: {len(d['alappont'])} db"
    if d["cimek"]:
        t += f"; új címkoordináták: {len(d['cimek'])} db"
    w.bekezdes(t + ". A koordinátákat a koordinátajegyzék tartalmazza.")
    if mert and any(m for *_, m in d["uj"]):
        w.bekezdes("Az új pontok mért pontszámát a koordinátajegyzék „Mért pontszám” oszlopa és a mérési vázlat "
                   "tartalmazza.")
    if ellenorzes is not None:
        fej("Ellenőrzés")
        h, f = ellenorzes
        w.bekezdes(f"A változási állomány ellenőrzésének eredménye: {h} hiba, {f} figyelmeztetés.")
    w.hely(40)
    w.y -= 10
    w.l.szoveg(20, w.y, f"{ad.get('hely') + ', ' if ad.get('hely') else ''}{_datum(ad)}", 9)
    w.l.vonal([(120, w.y - 12), (185, w.y - 12)], 0.2)
    nev = ad.get("keszito_szemely") or "földmérő"
    w.l.szoveg(152.5, w.y - 16, nev, 9, igazit="kozep")
    if ad.get("igazolvany"):
        w.l.szoveg(152.5, w.y - 20.5, f"földmérő igazolvány: {ad['igazolvany']}", 8, igazit="kozep")
    w.ment(ut)
    return ut


# ------------------------------------------------------------------ beadási csomag
# Az E-ING 2026. 11. 14-i tájékoztatója szerint (lásd vezetekjog.BEADAS_FORRAS) a régi rendszerben előzetesen
# nyilvántartásba vett vázrajz újrazáradékolása a rendelet hatálybalépéséig a régi úton megy. Ha a rendelet hatályba
# lép, ezt a szöveget kell átírni (vagy üresre tenni).
REGI_ZARADEK_FIGYELMEZTETES = (
    "Régi rendszerben már záradékolt vázrajz: az E-ING tájékoztatása (2026. 11. 14.) szerint az előzetesen "
    "nyilvántartásba vett vázrajz újrazáradékolását az új miniszteri rendelet hatálybalépéséig nem az E-ING-ben, hanem "
    "a régi módon (postán, e-papíron, ügyfélszolgálaton) kell benyújtani.")
NEM_SZAMOLT = ("RESZLETPONTOK", "FELIRATOK")


def objektum_darabok(a):
    """A változó objektumok fajtánként (objektumféleség, ha van, különben réteg): [(név, {uj, modositott, torolt})].
    Tájékoztató a díjhoz: a vizsgálati díj objektumonként számíthat, a díjat a földhivatal állapítja meg."""
    from . import kodok as K, leiras as L
    nevek = K.obj_fels()
    db = {}

    def szamol(tipus, of, allapot):
        if tipus in NEM_SZAMOLT:
            return
        nev = nevek.get(of) if of else None
        nev = nev or L.tipus(tipus)
        db.setdefault(nev, {"uj": 0, "modositott": 0, "torolt": 0})[allapot] += 1
    v = a.valtozasok()
    for k in ("uj", "modositott"):
        for o in v[k]:
            szamol(o.tipus, o.get("OBJ_FELS"), k)
    for tipus, mezok, _g in v["torolt"]:
        szamol(tipus, (mezok or {}).get("OBJ_FELS"), "torolt")
    return sorted(db.items(), key=lambda x: (-sum(x[1].values()), x[0]))


DARABOK_CIM = ("Változó objektumok fajtánként (tájékoztató a vizsgálati díjhoz – az épületelemek, pl. terasz, lépcső, "
               "pillér külön tételként számíthatnak; a díjat a földhivatal állapítja meg)")


def darabok_szoveg(darabok):
    nev = {"uj": "új", "modositott": "módosított", "torolt": "törölt"}
    return "; ".join(f"{n}: " + ", ".join(f"{d[k]} {nev[k]}" for k in ("uj", "modositott", "torolt") if d[k])
                     for n, d in darabok)


def csomag(lap_obj, mappa, ad, mert=None, ellenorzes=None):
    """A beadási csomag a mappába. ad: a vázrajz adatai (+ alapnev, meres_modszer, muszer).
    Vissza: (fájlok [(leírás, út)], megjegyzések [str], összméret MB)."""
    from . import vazlat as VL, vazrajz as EZ
    a = lap_obj.a
    os.makedirs(mappa, exist_ok=True)
    alap = ad.get("alapnev") or "valtozas"
    ki, megj = [], []
    v = a.valtozasok()
    if v["uj"] or v["modositott"] or v["torolt"]:
        u = os.path.join(mappa, f"{alap}_valtozas.gml")
        a.ment(u)
        ki.append(("Változási állomány (GML)", u))
    else:
        megj.append("Nincs változás az állományban: változási GML nem készült (nem változtató munkánál nem is kell).")
    from . import vezetekjog as VJ
    if VJ.BEADAS_FIGYELMEZTETES and VJ.uj_szolgalmi(a):
        megj.append("Új szolgalmi jogi terület van az állományban. " + VJ.BEADAS_FIGYELMEZTETES)
    if ad.get("regi_zaradek") and REGI_ZARADEK_FIGYELMEZTETES:
        megj.append(REGI_ZARADEK_FIGYELMEZTETES)

    u = os.path.join(mappa, f"{alap}_vazrajz.pdf")
    try:
        EZ.keszit(a, u, ad)
        ki.append(("Változási vázrajz és területkimutatás (PDF)", u))
    except ValueError as e:
        megj.append(f"Változási vázrajz nem készült: {e}")
    r = VL.keszit(lap_obj, os.path.join(mappa, f"{alap}_meresi_vazlat.pdf"), ad, mert)
    ki.append((f"Mérési vázlat (PDF, {r['lap']}, 1:{r['M']})", r["pdf"]))
    ki.append(("Mérési vázlat DXF-ben, tömörítve (ZIP)", r["zip"]))
    u = os.path.join(mappa, f"{alap}_koordinatajegyzek.pdf")
    koordinatajegyzek_pdf(a, u, mert, ad)
    ki.append(("Koordinátajegyzék (PDF)", u))
    u = os.path.join(mappa, f"{alap}_muszaki_leiras.pdf")
    muszaki_leiras_pdf(a, u, ad, mert, ellenorzes)
    ki.append(("Műszaki leírás (PDF)", u))
    osszes = 0.0
    for nev, u in ki:
        mb = os.path.getsize(u) / 1048576
        osszes += mb
        if mb > MAX_MB:
            megj.append(f"{os.path.basename(u)}: {mb:.1f} MB – nagyobb, mint {MAX_MB:.0f} MB, az E-ING nem fogadja el.")
    if osszes > MAX_MB:
        megj.append(f"A csomag együtt {osszes:.1f} MB (több, mint {MAX_MB:.0f} MB) – ha egyben töltenéd fel, "
                    "a mérési vázlatot kisebb területre készítsd.")
    return ki, megj, osszes


# ------------------------------------------------------------------ kitűzés
def kituzendo_pontok(a):
    """Az új részletpontok, amelyek földrészlet-töréspontok (határpontok): [(pontszám, (Y, X), kód)]."""
    tores = set()
    for f in a.tipusu("FOLDRESZLETEK"):
        for e, n in GE.toresponotok(f.geometria or []):
            tores.add((round(e, 2), round(n, 2)))
    ki = [(o.get("PONTSZAM") or "", o.geometria, o.get("PONTKOD") or "") for o in a.tipusu("RESZLETPONTOK")
          if a.allapot(o) == "uj" and isinstance(o.geometria, tuple)
          and (round(o.geometria[0], 2), round(o.geometria[1], 2)) in tores]
    return sorted(ki, key=lambda x: _pontkulcs(x[0]))


def kituzesi_meretek(a, d=1.0):
    """Kitűzési méretek: a változott földrészletek azon határszakaszai, amelyeknek legalább egyik vége új pont."""
    from . import cad as C
    uj = {(round(g[0], 2), round(g[1], 2)) for _, g, _ in kituzendo_pontok(a)}
    lat, ki = set(), []
    for f in a.tipusu("FOLDRESZLETEK"):
        if a.allapot(f) == "valtozatlan" or not f.geometria:
            continue
        for r in f.geometria:
            for p, q in zip(r, r[1:] + r[:1]):
                kp, kq = (round(p[0], 2), round(p[1], 2)), (round(q[0], 2), round(q[1], 2))
                if kp == kq or not (kp in uj or kq in uj):
                    continue
                k = tuple(sorted((kp, kq)))
                if k in lat:
                    continue
                lat.add(k)
                ki.append(C.meret(p, q, d, fajta="kituzesi"))
    return ki


def kituzes_csv(pontok, ut):
    with open(ut, "w", encoding="utf-8", newline="") as g:
        w = csv.writer(g, delimiter=";", lineterminator="\r\n")
        w.writerow(("Pontszám", "Y", "X", "Kód"))
        for p, gg, k in pontok:
            w.writerow((p, f"{gg[0]:.2f}", f"{gg[1]:.2f}", k))
    return ut


def kituzesi_jegyzokonyv_pdf(a, pontok, ut, ad=None):
    """Kitűzési jegyzőkönyv kitöltendő rovatokkal (a kitűzés helye és ideje, a jelenlévők, az állandósítás módja,
    észrevételek, aláírások). Az adatokat a program csak az állományból és a megadott adatokból írja be."""
    ad = ad or {}
    tel, fek = _telepules(a)
    hrsz = _erintett_hrsz(a)
    w = _Iro("KITŰZÉSI JEGYZŐKÖNYV", " · ".join(x for x in (ad.get("munkaszam") and f"Munkaszám: {ad['munkaszam']}",
                                                             ad.get("iktatoszam") and f"Adatszolgáltatás: {ad['iktatoszam']}")
                                                 if x))
    for k, v in (("Település", f"{tel} ({fek.lower()})" if fek else tel), ("Helyrajzi szám(ok)", ", ".join(hrsz)),
                 ("A munka jellege", ad.get("valtozas")),
                 ("Kitűzést végezte", " – ".join(x for x in (ad.get("keszito_szemely"), ad.get("keszito")) if x))):
        w.bekezdes(f"{k}: {v or ''}")
    w.bekezdes("A kitűzés helye és ideje: ............................................................................")
    w.cimsor(f"Kitűzött pontok ({len(pontok)} db)")
    w.tabla(("Pontszám", "Y (m)", "X (m)", "Állandósítás módja", "Megjegyzés"),
            [(p, f"{g[0]:.2f}", f"{g[1]:.2f}", "", "") for p, g, _ in pontok], (24, 32, 32, 42, 40),
            ("bal", "jobb", "jobb", "bal", "bal"), sor_mm=6)
    w.cimsor("Jelen voltak")
    w.tabla(("Név", "Minőség (tulajdonos, meghatalmazott …)", "Aláírás"), [], (60, 60, 50), sor_mm=8, ures_sorok=5)
    w.cimsor("Észrevételek, nyilatkozatok")
    for _ in range(4):
        w.hely(8)
        w.y -= 8
        w.l.vonal([(20, w.y), (190, w.y)], 0.15)
    w.hely(30)
    w.y -= 14
    w.l.szoveg(20, w.y, f"{ad.get('hely') + ', ' if ad.get('hely') else ''}{_datum(ad)}", 9)
    w.l.vonal([(120, w.y - 10), (185, w.y - 10)], 0.2)
    w.l.szoveg(152.5, w.y - 14, ad.get("keszito_szemely") or "földmérő", 9, igazit="kozep")
    w.ment(ut)
    return ut


JELMAGYARAZAT_KITUZES = (("vonal_uj", "új határ"), ("pont_uj", "kitűzendő új pont"), ("pont", "meglévő részletpont"),
                         ("meret_kituzesi", "kitűzési méret (m): álló, aláhúzott, piros"))


def kituzes(lap_obj, alap_ut, ad=None, mert=None):
    """A kitűzési dokumentáció az alap_ut mellé: _kituzes_pontok.csv, _kituzesi_vazlat.pdf,
    _kituzesi_jegyzokonyv.pdf. Vissza: {"csv", "vazlat", "jegyzokonyv", "pontok", "lap", "M"}."""
    from . import vazlat as VL
    a = lap_obj.a
    pontok = kituzendo_pontok(a)
    if not pontok:
        raise ValueError("Nincs kitűzendő új határpont. Megoldás: a kitűzési dokumentáció telekalakítás, "
                         "határrendezés vagy kitűzés után készíthető (az új határpontokból).")
    _, m = VL.lap_es_arany(VL.terjedelem(a, mert))
    meretek = kituzesi_meretek(a, d=0.004 * m)
    ki = {"pontok": len(pontok)}
    ki["csv"] = kituzes_csv(pontok, alap_ut + "_kituzes_pontok.csv")
    r = VL.keszit(lap_obj, alap_ut + "_kituzesi_vazlat.pdf", ad, None, dxf=False, cimszo="KITŰZÉSI VÁZLAT",
                  extra_ents=meretek, jelmagyarazat=JELMAGYARAZAT_KITUZES)
    ki.update(vazlat=r["pdf"], lap=r["lap"], M=r["M"], meretek=len(meretek))
    ki["jegyzokonyv"] = kituzesi_jegyzokonyv_pdf(a, pontok, alap_ut + "_kituzesi_jegyzokonyv.pdf", ad)
    return ki
