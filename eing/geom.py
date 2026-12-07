# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Geometriai segédfüggvények (EOV, méter): terület, körüljárás, osztás, egyesítés, topológia – shapely-vel."""
import math
from shapely.geometry import LineString, MultiPolygon, Point, Polygon
from shapely.ops import split, unary_union

TURES = 0.001           # 1 mm: ennél közelebbi pontok azonosak


def poligon(gyuruk):
    return Polygon(gyuruk[0], gyuruk[1:]).buffer(0) if gyuruk else Polygon()


def gyuruk(p, oramutato=True):
    """shapely felület → [külső, belsők] zárt gyűrűk; a külső gyűrű óramutató járása szerint (E-ING szabály),
    a belsők ellenkezőleg. EOV-ban (E kelet, N észak) az „óramutató szerint” a térképi nézetben értendő."""
    if isinstance(p, MultiPolygon):
        p = max(p.geoms, key=lambda g: g.area)
    k = list(p.exterior.coords)
    if (_elojeles(_nyitott(k)) > 0) == oramutato:      # pozitív = óramutatóval ellentétes → megfordítjuk
        k = k[::-1]
    ki = [_kerek(k)]
    for b in p.interiors:
        bk = list(b.coords)
        if (_elojeles(_nyitott(bk)) < 0) == oramutato:
            bk = bk[::-1]
        ki.append(_kerek(bk))
    return ki


def _kerek(pontok, tized=3):
    return [(round(x, tized), round(y, tized)) for x, y in pontok]


def _elojeles(pontok):
    """Előjeles terület (shoelace): pozitív = óramutatóval ellentétes (E jobbra, N felfelé)."""
    s = 0.0
    for (x1, y1), (x2, y2) in zip(pontok, pontok[1:] + pontok[:1]):
        s += x1 * y2 - x2 * y1
    return s / 2


def terulet(gyuruk_):
    if not gyuruk_:
        return 0.0
    return abs(_elojeles(_nyitott(gyuruk_[0]))) - sum(abs(_elojeles(_nyitott(b))) for b in gyuruk_[1:])


def oramutato_szerinti(gyuru):
    return _elojeles(_nyitott(gyuru)) < 0


def _nyitott(g):
    g = list(g)
    return g[:-1] if len(g) > 1 and g[0] == g[-1] else g


def jogi_terulet(m2):
    """Az ingatlan-nyilvántartásban egész m² (kerekítés: fél felfelé)."""
    return int(math.floor(m2 + 0.5))


def toresponotok(gyuruk_):
    ki = []
    for g in gyuruk_:
        ki += _nyitott(g)
    return ki


EGYENES_MIN = 0.008       # m – ennél kisebb eltérés a cm-es koordinátakerekítés zaja
EGYENES_MAX = 0.02        # m – ennél nagyobb eltérés már szándékos törés
EGYENES_HOSSZ = 10.0      # m – a két szomszéd távolsága legalább ennyi (hosszú egyenes)


def majdnem_egyenes(gyuruk_, min_elteres=EGYENES_MIN, max_elteres=EGYENES_MAX, min_hossz=EGYENES_HOSSZ):
    """A két szomszédját összekötő egyenestől kicsit (alapból 8 mm – 2 cm) eltérő töréspontok hosszú szakaszon.
    Vissza: [{pont, vetulet, elteres (m), hossz (m), terulet (m², a háromszög területe: ennyit változik a felület)}]."""
    ki = []
    for g in gyuruk_:
        p = _nyitott(g)
        n = len(p)
        if n < 4:
            continue
        for i in range(n):
            a, b, c = p[i - 1], p[i], p[(i + 1) % n]
            hossz = math.dist(a[:2], c[:2])
            if hossz < min_hossz:
                continue
            ux, uy = (c[0] - a[0]) / hossz, (c[1] - a[1]) / hossz
            t = (b[0] - a[0]) * ux + (b[1] - a[1]) * uy
            if not 0 < t < hossz:
                continue
            d = abs((b[0] - a[0]) * uy - (b[1] - a[1]) * ux)
            if min_elteres <= d < max_elteres:
                ki.append({"pont": (b[0], b[1]), "vetulet": (a[0] + ux * t, a[1] + uy * t), "elteres": d,
                           "hossz": hossz, "terulet": d * hossz / 2})
    return ki


def kettevag(p, vonal):
    """A felület kettévágása egy (szükség szerint meghosszabbított) törtvonallal. Vissza: darabok listája."""
    v = LineString(vonal)
    v = _hosszabbit(v, p)
    d = split(p, v)
    return [g for g in d.geoms if g.area > 1e-6]


def _hosszabbit(v, p, ennyivel=None):
    """A vágóvonal két végét kicsit meghosszabbítja, hogy biztosan átmetssze a határt."""
    ennyivel = ennyivel or 0.05
    c = list(v.coords)

    def ki(a, b):
        dx, dy = a[0] - b[0], a[1] - b[1]
        h = math.hypot(dx, dy) or 1
        return (a[0] + dx / h * ennyivel, a[1] + dy / h * ennyivel)
    return LineString([ki(c[0], c[1])] + c[1:-1] + [ki(c[-1], c[-2])])


def egyesit(poligonok):
    return unary_union(poligonok).buffer(0)


def resz(p, keret):
    """p metszete a kerettel (csak felület)."""
    m = p.intersection(keret)
    if isinstance(m, (Polygon, MultiPolygon)):
        return m
    darabok = [g for g in getattr(m, "geoms", []) if isinstance(g, (Polygon, MultiPolygon))]
    return unary_union(darabok) if darabok else Polygon()


def darabok(g):
    if isinstance(g, MultiPolygon):
        return list(g.geoms)
    return [g] if not g.is_empty else []


def atfedes(a, b):
    return a.intersection(b).area


def benne(pont, p, tures=0.01):
    return p.buffer(tures).contains(Point(pont))


def pontok_hatara(p):
    return [(x, y) for g in [p.exterior, *p.interiors] for x, y in list(g.coords)[:-1]]


# ================================================================ terület szerinti osztás (adott területű rész leválasztása)
def _vonal_irannyal(pont, irany, hossz):
    dx, dy = irany
    return [(pont[0] - dx * hossz, pont[1] - dy * hossz), (pont[0] + dx * hossz, pont[1] + dy * hossz)]


def _bal_oldal(p, a, b):
    """A felület azon része, amely az a→b egyenestől balra esik."""
    nagy = max(p.bounds[2] - p.bounds[0], p.bounds[3] - p.bounds[1]) * 4 + 100
    dx, dy = b[0] - a[0], b[1] - a[1]
    h = math.hypot(dx, dy) or 1
    ux, uy = dx / h, dy / h
    nx, ny = -uy, ux                                     # bal normális
    felsik = Polygon([(a[0] - ux * nagy, a[1] - uy * nagy), (a[0] + ux * nagy, a[1] + uy * nagy),
                      (a[0] + ux * nagy + nx * nagy, a[1] + uy * nagy + ny * nagy),
                      (a[0] - ux * nagy + nx * nagy, a[1] - uy * nagy + ny * nagy)])
    return p.intersection(felsik)


def parhuzamos_osztas(p, terulet, a, b):
    """Az a–b irányú (pl. utcafront) egyenessel párhuzamos vágóvonal, amely az a–b oldali részből pontosan
    `terulet` m²-t vág le. Vissza: a vágóvonal két (a felületen túlnyúló) végpontja és a levágott rész."""
    if not 0 < terulet < p.area:
        raise ValueError(f"A kért terület ({terulet:.2f} m²) 0 és a földrészlet területe ({p.area:.2f} m²) közé essen.")
    dx, dy = b[0] - a[0], b[1] - a[1]
    h = math.hypot(dx, dy)
    if h < 1e-6:
        raise ValueError("Az irányt megadó két pont egybeesik.")
    ux, uy = dx / h, dy / h
    nx, ny = -uy, ux
    # a felület a–b vonaltól mért előjeles távolságai: a levágás arra az oldalra halad, amerre a felület nagyobb része van
    tav = [(x - a[0]) * nx + (y - a[1]) * ny for x, y in p.exterior.coords]
    jel = 1 if max(tav) >= -min(tav) else -1
    lo, hi = min(t * jel for t in tav), max(t * jel for t in tav)
    lo = max(lo, -1e9)
    nagy = (p.bounds[2] - p.bounds[0]) + (p.bounds[3] - p.bounds[1]) + 100

    def resz(t):
        q = (a[0] + nx * jel * t, a[1] + ny * jel * t)
        q2 = (q[0] + ux, q[1] + uy)
        # a vonal a–b oldalán lévő rész: ha jel=1, a rész az eltolt vonaltól jobbra (a felé) van
        return _bal_oldal(p, q2, q) if jel == 1 else _bal_oldal(p, q, q2)
    for _ in range(80):
        k = (lo + hi) / 2
        if resz(k).area < terulet:
            lo = k
        else:
            hi = k
    t = (lo + hi) / 2
    q = (a[0] + nx * jel * t, a[1] + ny * jel * t)
    return _vonal_irannyal(q, (ux, uy), nagy), resz(t)


def forgo_osztas(p, terulet, kozeppont, kezdo):
    """A kozeppont körül forgó vágóvonal (a kezdo pont felől indulva), amely `terulet` m²-t vág le."""
    if not 0 < terulet < p.area:
        raise ValueError(f"A kért terület ({terulet:.2f} m²) 0 és a földrészlet területe ({p.area:.2f} m²) közé essen.")
    nagy = (p.bounds[2] - p.bounds[0]) + (p.bounds[3] - p.bounds[1]) + 100
    alap = math.atan2(kezdo[1] - kozeppont[1], kezdo[0] - kozeppont[0])

    def resz(sz):
        b = (kozeppont[0] + math.cos(alap + sz) * nagy, kozeppont[1] + math.sin(alap + sz) * nagy)
        return _bal_oldal(p, kozeppont, b)
    # a kezdő iránytól balra eső rész 0-ról indul; a szög növelésével nő (csillag-alakú környezetben monoton)
    lo, hi = 0.0, math.pi
    if resz(hi).area < terulet:
        raise ValueError("A forgatással nem érhető el a kért terület – válassz más forgáspontot vagy párhuzamos osztást.")
    for _ in range(80):
        k = (lo + hi) / 2
        if resz(k).area < terulet:
            lo = k
        else:
            hi = k
    sz = (lo + hi) / 2
    b = (kozeppont[0] + math.cos(alap + sz) * nagy, kozeppont[1] + math.sin(alap + sz) * nagy)
    a = (kozeppont[0] - math.cos(alap + sz) * nagy, kozeppont[1] - math.sin(alap + sz) * nagy)
    return [a, b], resz(sz)


def egyenlo_reszek(p, n, a, b):
    """n egyenlő területű rész az a–b iránnyal párhuzamos vonalakkal. Vissza: a vágóvonalak."""
    vonalak, marad = [], p
    for i in range(n - 1):
        v, _ = parhuzamos_osztas(marad, p.area / n, a, b)
        vonalak.append(v)
        darabok = kettevag(marad, v)
        marad = max(darabok, key=lambda d: _tav_vonaltol(d, a, b))
    return vonalak


def _tav_vonaltol(d, a, b):
    c = d.centroid
    dx, dy = b[0] - a[0], b[1] - a[1]
    h = math.hypot(dx, dy) or 1
    return abs((c.x - a[0]) * (-dy / h) + (c.y - a[1]) * (dx / h))


def hossz(pontok):
    return sum(math.dist(p, q) for p, q in zip(pontok, pontok[1:]))
