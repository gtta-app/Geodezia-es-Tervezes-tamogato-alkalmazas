# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Import-összesítő: a megnyitott adatszolgáltatás áttekintése rögtön a beolvasás után – rétegenként a darabszámok,
és a térképi adat hibái, amelyek miatt a szerkesztés vagy a leadás elakadhat:
- árva részletpont: egyetlen felület vagy vonal töréspontja sem;
- ismétlődő pont: ugyanazon a helyen két részletpont, vagy ugyanaz a pontszám két helyen;
- töréspont részletpont nélkül;
- nem csatlakozó határ: egy földrészlet töréspontja a szomszéd határára esik, de ott nincs töréspont (T-csatlakozás),
  vagy két töréspont 1–20 cm-re van egymástól (nem illeszkedik);
- majdnem egyenes töréspont: hosszú egyenesen néhány mm-rel elcsúszott pont (területeltérést okoz);
- földrészletek átfedése, földrészletek közötti hézag;
- címkoordináta a hozzá tartozó földrészleten kívül;
- geometria nélküli objektum.
Minden tételhez hely (EOV Y, X) tartozik, a felületen kijelölhető."""
import math
from collections import Counter, defaultdict

from shapely.geometry import Point
from shapely.strtree import STRtree

from . import geom as GE
from . import leiras as L
from .allomany import REtEG_TIPUS

PONT_TURES = 0.01           # m – ennyin belül egy pont
ILLESZTES_MAX = 0.20        # m – ennyin belül, de 1 cm-en túl: nem illeszkedő töréspont
ATFEDES_MIN = 0.05          # m² – ennél kisebb átfedés / hézag kerekítés
PONTSZAM_KOZEL = 5.0       # m – ennyin belül gyanús a két azonos pontszám
HEZAG_MAX = 50.0            # m² – ennél nagyobb „lyuk” már nem hézag (pl. a kivágat széle, közterület)

ARVA, ISMETLODO, PONTSZAM_DUPLA, TORES = "Árva részletpont", "Ismétlődő pont", "Ugyanaz a pontszám két helyen", \
    "Töréspont részletpont nélkül"
T_CSATLAKOZAS, NEM_ILLESZKEDO, ATFEDES, HEZAG = "Nem csatlakozó határ (töréspont hiányzik a szomszédon)", \
    "Nem illeszkedő töréspont", "Földrészletek átfedése", "Hézag a földrészletek között"
CIM_KIVUL, GEOM_NELKUL = "Címkoordináta a földrészleten kívül", "Geometria nélküli objektum"
MAJDNEM_EGYENES = "Majdnem egyenes töréspont"
FAJTAK = (ARVA, ISMETLODO, PONTSZAM_DUPLA, TORES, T_CSATLAKOZAS, NEM_ILLESZKEDO, MAJDNEM_EGYENES, ATFEDES, HEZAG,
          CIM_KIVUL, GEOM_NELKUL)


class Racs:
    """Pontok rácsos kereséshez (1 m-es cellák)."""

    def __init__(self):
        self.c = defaultdict(list)

    def tesz(self, p, adat=None):
        self.c[(math.floor(p[0]), math.floor(p[1]))].append((p, adat))

    def kozel(self, p, r):
        x0, y0 = math.floor(p[0] - r), math.floor(p[1] - r)
        for i in range(x0, math.floor(p[0] + r) + 1):
            for j in range(y0, math.floor(p[1] + r) + 1):
                for q, adat in self.c.get((i, j), ()):
                    if math.hypot(q[0] - p[0], q[1] - p[1]) <= r:
                        yield q, adat


MEGOLDAS = {
    ARVA: "Ha a pont nem kell, töröld; ha egy határ vagy épület töréspontja lenne, illeszd a határt a pontra "
          "(Töréspont mozgatása, OSNAP: végpont). A kapott adatban maradhat, ha a változás nem érinti.",
    ISMETLODO: "Két pont ugyanazon a helyen: a fölöslegeset töröld, a határok töréspontjai a megmaradóra mutassanak.",
    PONTSZAM_DUPLA: "Két közeli pont azonos pontszámmal: az egyiket számozd át (adatlap), hogy egyértelmű legyen.",
    TORES: "Vegyél fel részletpontot a töréspontba, vagy illeszd a töréspontot egy meglévő részletpontra.",
    T_CSATLAKOZAS: "Szúrj be töréspontot a szomszéd határába ugyanebbe a pontba (Töréspont beszúrása, TB), hogy a két "
                   "határ csatlakozzon.",
    NEM_ILLESZKEDO: "A két töréspontot vond egy pontba: Töréspont mozgatása (TM) a másikra, bekapcsolt OSNAP mellett.",
    MAJDNEM_EGYENES: "Ha a határ itt egyenes, és a változás érinti: Ellenőrzés, majd dupla kattintás a sorra – a program "
                     "az egyenesre vetíti vagy törli a töréspontot. Ha a törés valódi, vagy a változás nem érinti, hagyd.",
    ATFEDES: "Igazítsd a két földrészlet közös határát (Töréspont mozgatása), hogy ne fedjék egymást.",
    HEZAG: "Zárd a hézagot: a határ töréspontjait illeszd a szomszéd töréspontjaira (Töréspont mozgatása).",
    CIM_KIVUL: "Mozgasd a címkoordinátát a saját földrészletére, vagy javítsd a hrsz-ét az adatlapon.",
    GEOM_NELKUL: "Az objektumnak nincs térképi helye: töröld, vagy rajzold meg a geometriáját.",
}


def _tetel(fajta, o, hely, megj, pontszam=""):
    return {"fajta": fajta, "megoldas": MEGOLDAS.get(fajta, ""), "reteg": L.tipus(o.tipus) if o is not None else "", "objektum": L.objektum(o),
            "pontszam": pontszam or (o.get("PONTSZAM") or "" if o is not None else ""),
            "geobj_id": o.geobj_id if o is not None else "", "y": round(hely[0], 3) if hely else None,
            "x": round(hely[1], 3) if hely else None, "megjegyzes": megj, "obj": o}


def keszit(a):
    """Vissza: {retegek: [(rétegnév, típus, darab)], tetelek: [dict], osszegzes: str, stat: Counter}."""
    from . import kodok as K
    rnev = K.retegek()
    db = Counter(o.tipus for o in a.objektumok)
    retegek = sorted(((rnev.get(REtEG_TIPUS.get(t), "") or L.tipus(t), L.tipus(t), n) for t, n in db.items()),
                     key=lambda x: -x[2])
    tetelek = []

    # ---- töréspontok és részletpontok
    pontok = [o for o in a.tipusu("RESZLETPONTOK") if isinstance(o.geometria, tuple)]
    toresek = Racs()
    feluletek, vonalak = [], []
    for o in a.objektumok:
        g = o.geometria
        if not g:
            if o.tipus not in ("FELIRATOK",) and o.t is not None and o.t.geom:
                tetelek.append(_tetel(GEOM_NELKUL, o, None, "Az objektumnak nincs geometriája."))
            continue
        if isinstance(g, tuple):
            continue
        for gyuru in g:
            for p in gyuru:
                toresek.tesz(tuple(p[:2]), o)
        (feluletek if o.t is not None and o.t.geom == "felulet" else vonalak).append(o)
    rp = Racs()
    for o in pontok:
        rp.tesz(o.geometria[:2], o)
    for o in pontok:
        p = o.geometria[:2]
        if not any(True for _ in toresek.kozel(p, PONT_TURES)):
            tetelek.append(_tetel(ARVA, o, p, "Egyetlen vonallánc vagy felület sem használja töréspontként."))
    # ismétlődés
    latott = set()
    for o in pontok:
        p = o.geometria[:2]
        for q, m in rp.kozel(p, PONT_TURES):
            if m is o or id(m) in latott:
                continue
            tetelek.append(_tetel(ISMETLODO, o, p, f"Ugyanitt a(z) {m.get('PONTSZAM') or '?'} pontszámú pont is "
                                                   f"({math.hypot(q[0] - p[0], q[1] - p[1]) * 100:.1f} cm)."))
        latott.add(id(o))
    szerint = defaultdict(list)
    for o in pontok:
        if o.get("PONTSZAM"):
            szerint[o.get("PONTSZAM")].append(o)
    for ps, lista in szerint.items():
        if len(lista) > 1:
            p0 = lista[0].geometria[:2]
            tav = max(math.hypot(x.geometria[0] - p0[0], x.geometria[1] - p0[1]) for x in lista[1:])
            # a pontszám nem országosan egyedi: távoli (más számozási körzetbe eső) azonos pontszám nem hiba
            if PONT_TURES < tav <= PONTSZAM_KOZEL:
                tetelek.append(_tetel(PONTSZAM_DUPLA, lista[0], p0, f"{len(lista)} pont viseli ezt a pontszámot, "
                                                                    f"{tav:.2f} m-re egymástól.", ps))
    # töréspont részletpont nélkül (földrészlet, épület)
    hianyzo = 0
    for o in feluletek:
        if o.tipus not in ("FOLDRESZLETEK", "EPULETEK"):
            continue
        for gyuru in o.geometria:
            for p in gyuru[:-1] if len(gyuru) > 1 and tuple(gyuru[0]) == tuple(gyuru[-1]) else gyuru:
                if not any(True for _ in rp.kozel(p[:2], PONT_TURES)):
                    hianyzo += 1
                    tetelek.append(_tetel(TORES, o, p[:2], "Ebben a töréspontban nincs részletpont."))

    # ---- földrészletek: csatlakozás, átfedés, hézag
    frsz = [o for o in a.tipusu("FOLDRESZLETEK") if o.geometria and not isinstance(o.geometria, tuple)]
    pol = []
    for o in frsz:
        try:
            pol.append(GE.poligon(o.geometria).buffer(0))
        except Exception:
            pol.append(None)
    jo = [(o, p) for o, p in zip(frsz, pol) if p is not None and not p.is_empty]
    if jo:
        fa = STRtree([p for _, p in jo])
        frsz_tores = Racs()
        for o, _ in jo:
            for gyuru in o.geometria:
                for p in gyuru:
                    frsz_tores.tesz(tuple(p[:2]), o)
        jelzett = set()
        for o, p in jo:
            for gyuru in o.geometria:
                for q in gyuru:
                    q = tuple(q[:2])
                    pt = Point(q)
                    # T-csatlakozás: a szomszéd határán van, de ott nincs töréspontja
                    for i in fa.query(pt.buffer(PONT_TURES), predicate="intersects"):
                        m, mp = jo[int(i)]
                        if m is o or mp.exterior.distance(pt) > PONT_TURES:
                            continue
                        if any(x is m for _, x in frsz_tores.kozel(q, PONT_TURES)):
                            continue
                        k = (T_CSATLAKOZAS, round(q[0], 2), round(q[1], 2))
                        if k not in jelzett:
                            jelzett.add(k)
                            tetelek.append(_tetel(T_CSATLAKOZAS, o, q, f"A pont a(z) {L.objektum(m)} határára esik, "
                                                                       "de annak itt nincs töréspontja."))
                    # nem illeszkedő töréspont: 1–20 cm-re egy másik földrészlet töréspontja
                    for r, m in frsz_tores.kozel(q, ILLESZTES_MAX):
                        d = math.hypot(r[0] - q[0], r[1] - q[1])
                        if m is o or d <= PONT_TURES:
                            continue
                        k = (NEM_ILLESZKEDO, tuple(sorted((round(q[0], 2), round(r[0], 2)))),
                             tuple(sorted((round(q[1], 2), round(r[1], 2)))))
                        if k not in jelzett:
                            jelzett.add(k)
                            tetelek.append(_tetel(NEM_ILLESZKEDO, o, q, f"A(z) {L.objektum(m)} töréspontja {d * 100:.1f} "
                                                                        "cm-re van – a két határ nem illeszkedik."))
        for i, (o, p) in enumerate(jo):
            for j in fa.query(p, predicate="intersects"):
                j = int(j)
                if j <= i:
                    continue
                m, mp = jo[j]
                try:
                    x = p.intersection(mp).area
                except Exception:
                    continue
                if x > ATFEDES_MIN:
                    c = p.intersection(mp).representative_point()
                    tetelek.append(_tetel(ATFEDES, o, (c.x, c.y), f"{L.objektum(m)}-tel {x:.2f} m²-en fedik egymást."))
        try:
            egyutt = GE.egyesit([p for _, p in jo])
            for g in getattr(egyutt, "geoms", [egyutt]):
                for belso in getattr(g, "interiors", []):
                    from shapely.geometry import Polygon
                    lyuk = Polygon(belso)
                    if ATFEDES_MIN < lyuk.area <= HEZAG_MAX:
                        c = lyuk.representative_point()
                        tetelek.append(_tetel(HEZAG, None, (c.x, c.y), f"{lyuk.area:.2f} m² földrészlet nélküli terület "
                                                                       "a földrészletek között."))
        except Exception:
            pass
        # címkoordináta a saját földrészletén kívül
        hrsz_pol = {}
        for o, p in jo:
            hrsz_pol.setdefault(o.teljes_hrsz, []).append(p)
        for c in a.tipusu("CIMKOORDINATA"):
            g = c.geometria
            if not isinstance(g, tuple):
                continue
            sajat = hrsz_pol.get(c.teljes_hrsz)
            if sajat and not any(p.buffer(PONT_TURES).contains(Point(g[:2])) for p in sajat):
                tetelek.append(_tetel(CIM_KIVUL, c, g[:2], f"Nem a(z) {c.get('HRSZ')} hrsz-ű földrészleten van."))

    # ---- majdnem egyenes töréspont (földrészlet, épület)
    from .ellenor import majdnem_egyenes_pontok
    for x in majdnem_egyenes_pontok(a, [o for o in feluletek if o.tipus in ("FOLDRESZLETEK", "EPULETEK")]):
        tetelek.append(_tetel(MAJDNEM_EGYENES, x["obj"], x["pont"],
                              f"{x['elteres'] * 100:.1f} cm-re a {x['hossz']:.1f} m-es egyenestől; ha a határ egyenes, "
                              f"kb. {x['terulet']:.2f} m² területeltérés."))

    stat = Counter(t["fajta"] for t in tetelek)
    resz = [f"Beolvasva: {len(a.objektumok)} objektum"] + [f"{L.tipus(t).lower()}: {n}" for t, n in db.most_common(6)]
    osszegzes = "; ".join(resz) + "."
    if stat:
        osszegzes += " Ellenőrizendő: " + "; ".join(f"{k.lower()}: {v}" for k, v in stat.most_common()) + "."
    else:
        osszegzes += " Az import-ellenőrzés nem talált hibát."
    return {"retegek": retegek, "tetelek": tetelek, "osszegzes": osszegzes, "stat": stat}
