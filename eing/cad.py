# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""CAD-motor a rajzlaphoz: a segédrajz objektumai és geometriai műveletei (EOV, méter).

Objektumok (dict): közös kulcsok: id, t (típus), reteg.
- vonal:  p = [(E, N), …] (≥ 2 pont), zart (bool) – szakasz, törtvonal, sokszög, téglalap
- kor:    c, r
- iv:     c, r, a0, a1 – szögek fokban, matematikai irányban (keletről, óramutatóval ellentétesen), a0 → a1 pozitív irányban
- pont:   p, nev
- szoveg: p, s, h (betűmagasság, m), forg (fok, matematikai)
- meret:  p1, p2, d (a méretvonal eltolása a p1→p2 egyenestől, bal oldalra pozitív)
Szögek a felhasználó felé: irányszög (északtól, óramutató szerint) – az átváltást a rajzlap végzi.
"""
import copy, itertools, math

from shapely.geometry import LineString, Point, Polygon

KOR_LEPES = 72          # a kör / ív közelítése szakaszokkal (illesztéshez, metszéshez)
_id = itertools.count(1)


def uj(t, reteg="SEGED", **k):
    e = {"id": next(_id), "t": t, "reteg": reteg}
    e.update(k)
    return e


def masolat(e):
    m = copy.deepcopy(e)
    m["id"] = next(_id)
    return m


def vonal(p, zart=False, reteg="SEGED"):
    return uj("vonal", reteg, p=[tuple(map(float, q)) for q in p], zart=zart)


def kor(c, r, reteg="SEGED"):
    return uj("kor", reteg, c=tuple(c), r=float(r))


def iv(c, r, a0, a1, reteg="SEGED"):
    return uj("iv", reteg, c=tuple(c), r=float(r), a0=a0 % 360, a1=a1 % 360)


def pont(p, nev="", reteg="SEGED"):
    return uj("pont", reteg, p=tuple(p), nev=nev)


def szoveg(p, s, h=1.0, forg=0.0, reteg="SEGED"):
    return uj("szoveg", reteg, p=tuple(p), s=s, h=float(h), forg=float(forg))


# méretfajta → (megnevezés, réteg, felirat-formátum); a formátumban a {} helyére kerül az érték (2 tizedes).
# A formátum a felhasználó szerint átírható (Pontok és méretek › Formátum), pl. végméretnél „({})”,
# kihosszabbítás végméreténél „[{}]”.
MERET_FAJTAK = {"terkepi": ("Térképi (koordinátákból számított)", "MERET", "{}"),
                "mert": ("Mért (terepen mért érték)", "MERET_MERT", "{}"),
                "atvett": ("Átvett (záradékolt munkából)", "MERET_ATVETT", "{}"),
                "kituzesi": ("Kitűzési", "MERET_KITUZESI", "{}")}
MERET_FORMA = {k: v[2] for k, v in MERET_FAJTAK.items()}
# a korábbi alapformátumok (zárójel, szögletes zárójel) – a mentett beállításból ezeket nem töltjük vissza
REGI_FORMA = {"terkepi": "({})", "atvett": "[{}]"}
# 8/2018. (VI. 29.) AM rendelet 11. melléklet: a méret fajtáját a betű stílusa és színe jelzi.
# szin: PDF (0–1), hex: képernyő (None = a réteg színe), aci: DXF-szín.
MERET_STILUS = {"terkepi": {"dolt": False, "alahuz": False, "szin": (0, 0, 0), "hex": None, "aci": 7,
                            "nev": "számított (térképi) méret: álló, fekete"},
                "atvett": {"dolt": True, "alahuz": False, "szin": (0.1, 0.25, 0.85), "hex": "#2f6fe0", "aci": 5,
                           "nev": "átvett méret: dőlt, kék"},
                "mert": {"dolt": True, "alahuz": True, "szin": (0, 0.55, 0.1), "hex": "#1fa34a", "aci": 3,
                         "nev": "mért méret: dőlt, aláhúzott, zöld"},
                "kituzesi": {"dolt": False, "alahuz": True, "szin": (0.85, 0.05, 0.05), "hex": "#e03030", "aci": 1,
                             "nev": "kitűzési méret: álló, aláhúzott, piros"}}
# pontszámok a vázlatokon (11. melléklet): új / kitűzött pont piros aláhúzott, mért pont zöld dőlt aláhúzott
PONT_STILUS = {"uj": MERET_STILUS["kituzesi"], "mert": MERET_STILUS["mert"]}


def meret_stilus(e):
    return MERET_STILUS.get(e.get("fajta") or "terkepi", MERET_STILUS["terkepi"])


def meret(p1, p2, d=2.0, reteg=None, fajta="terkepi", ertek=None):
    e = uj("meret", reteg or MERET_FAJTAK.get(fajta, MERET_FAJTAK["terkepi"])[1], p1=tuple(p1), p2=tuple(p2),
           d=float(d), fajta=fajta)
    if ertek is not None:
        e["ertek"] = float(ertek)
    return e


def meret_szoveg(e):
    """A méret felirata: az érték két tizedesre (a fajtát a stílus jelzi, l. MERET_STILUS; a formátum átírható).
    A fajta nélküli (régi) méret a számított hossz."""
    v = e.get("ertek")
    v = math.dist(e["p1"], e["p2"]) if v is None else v
    forma = MERET_FORMA.get(e.get("fajta"), "{}") if e.get("fajta") else "{}"
    return forma.replace("{}", f"{v:.2f}") if "{}" in forma else f"{forma}{v:.2f}"


def teglalap(a, b, reteg="SEGED"):
    return vonal([(a[0], a[1]), (b[0], a[1]), (b[0], b[1]), (a[0], b[1])], zart=True, reteg=reteg)


# ================================================================ alapgeometria
def _ivhossz(a0, a1):
    return (a1 - a0) % 360 or 360.0


def iv_pontok(c, r, a0, a1, n=None):
    sz = _ivhossz(a0, a1)
    n = n or max(4, int(KOR_LEPES * sz / 360))
    return [(c[0] + r * math.cos(math.radians(a0 + sz * i / n)), c[1] + r * math.sin(math.radians(a0 + sz * i / n)))
            for i in range(n + 1)]


def szog(c, p):
    return math.degrees(math.atan2(p[1] - c[1], p[0] - c[0])) % 360


def iven_van(e, a):
    return (a - e["a0"]) % 360 <= _ivhossz(e["a0"], e["a1"]) + 1e-9


def kor_3pontbol(a, b, c):
    """A három ponton átmenő kör középpontja és sugara (egy egyenesen lévő pontoknál None)."""
    ax, ay = a
    bx, by = b
    cx, cy = c
    d = 2 * (ax * (by - cy) + bx * (cy - ay) + cx * (ay - by))
    if abs(d) < 1e-12:
        return None
    ux = ((ax * ax + ay * ay) * (by - cy) + (bx * bx + by * by) * (cy - ay) + (cx * cx + cy * cy) * (ay - by)) / d
    uy = ((ax * ax + ay * ay) * (cx - bx) + (bx * bx + by * by) * (ax - cx) + (cx * cx + cy * cy) * (bx - ax)) / d
    return (ux, uy), math.dist((ux, uy), a)


def iv_3pontbol(a, b, c, reteg="SEGED"):
    """Ív a kezdő-, a közbülső és a végpontjával."""
    k = kor_3pontbol(a, b, c)
    if k is None:
        raise ValueError("A három pont egy egyenesen van – ív nem rajzolható.")
    kp, r = k
    sa, sb, sc = szog(kp, a), szog(kp, b), szog(kp, c)
    if (sb - sa) % 360 <= (sc - sa) % 360:
        return iv(kp, r, sa, sc, reteg)
    return iv(kp, r, sc, sa, reteg)


def szakaszok(e):
    """Az objektum szakaszokkal közelítve (illesztéshez, metszéshez, kijelöléshez)."""
    t = e["t"]
    if t == "vonal":
        p = e["p"] + ([e["p"][0]] if e.get("zart") else [])
        return list(zip(p, p[1:]))
    if t == "kor":
        p = iv_pontok(e["c"], e["r"], 0, 360, KOR_LEPES)
        return list(zip(p, p[1:]))
    if t == "iv":
        p = iv_pontok(e["c"], e["r"], e["a0"], e["a1"])
        return list(zip(p, p[1:]))
    if t == "meret":
        a, b = meret_vonal(e)
        return [(a, b)]
    return []


def meret_vonal(e):
    p1, p2, d = e["p1"], e["p2"], e["d"]
    dx, dy = p2[0] - p1[0], p2[1] - p1[1]
    h = math.hypot(dx, dy) or 1
    nx, ny = -dy / h, dx / h
    return (p1[0] + nx * d, p1[1] + ny * d), (p2[0] + nx * d, p2[1] + ny * d)


def pontjai(e):
    """Az objektum jellemző pontjai (pont, típus) – illesztéshez és fogókhoz."""
    t = e["t"]
    ki = []
    if t == "vonal":
        ki += [(p, "toresp") for p in e["p"]]
        p = e["p"] + ([e["p"][0]] if e.get("zart") else [])
        ki += [(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), "felezo") for a, b in zip(p, p[1:])]
    elif t in ("kor", "iv"):
        c, r = e["c"], e["r"]
        ki.append((c, "kozep"))
        for a in (0, 90, 180, 270):
            if t == "kor" or iven_van(e, a):
                ki.append(((c[0] + r * math.cos(math.radians(a)), c[1] + r * math.sin(math.radians(a))), "negyed"))
        if t == "iv":
            p = iv_pontok(c, r, e["a0"], e["a1"], 2)
            ki += [(p[0], "toresp"), (p[-1], "toresp"), (p[1], "felezo")]
    elif t in ("pont", "szoveg"):
        ki.append((e["p"], "toresp"))
    elif t == "meret":
        ki += [(e["p1"], "toresp"), (e["p2"], "toresp")]
    return ki


def fogok(e):
    """Szerkeszthető pontok (fogók): (pont, kulcs) – a kulcs alapján fogo_mozgat módosít."""
    t = e["t"]
    if t == "vonal":
        return [(p, ("p", i)) for i, p in enumerate(e["p"])]
    if t == "kor":
        c, r = e["c"], e["r"]
        return [(c, ("c",)), ((c[0] + r, c[1]), ("r",))]
    if t == "iv":
        p = iv_pontok(e["c"], e["r"], e["a0"], e["a1"], 2)
        return [(e["c"], ("c",)), (p[0], ("a0",)), (p[-1], ("a1",))]
    if t in ("pont", "szoveg"):
        return [(e["p"], ("p",))]
    if t == "meret":
        return [(e["p1"], ("p1",)), (e["p2"], ("p2",))]
    return []


def fogo_mozgat(e, kulcs, uj_p):
    t = e["t"]
    if kulcs[0] == "p" and t == "vonal":
        e["p"][kulcs[1]] = tuple(uj_p)
    elif kulcs[0] == "c":
        e["c"] = tuple(uj_p)
    elif kulcs[0] == "r":
        e["r"] = math.dist(e["c"], uj_p)
    elif kulcs[0] in ("a0", "a1"):
        e[kulcs[0]] = szog(e["c"], uj_p)
    elif kulcs[0] in ("p", "p1", "p2"):
        e[kulcs[0]] = tuple(uj_p)


def befoglalo(e):
    pts = [p for s in szakaszok(e) for p in s] or [p for p, _ in pontjai(e)]
    if e["t"] == "szoveg":
        h = e["h"]
        pts = [e["p"], (e["p"][0] + h * 0.6 * max(1, len(e["s"])), e["p"][1] + h)]
    if not pts:
        return (0, 0, 0, 0)
    return (min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts))


def tavolsag(e, p):
    """A pont távolsága az objektumtól (kijelöléshez)."""
    sz = szakaszok(e)
    if sz:
        return min(_szakasz_tav(p, a, b) for a, b in sz)
    if e["t"] == "szoveg":
        bb = befoglalo(e)
        if bb[0] <= p[0] <= bb[2] and bb[1] <= p[1] <= bb[3]:
            return 0.0
    return math.dist(p, e.get("p", p))


def _szakasz_tav(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    l2 = dx * dx + dy * dy
    t = 0 if l2 == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / l2))
    return math.dist(p, (a[0] + t * dx, a[1] + t * dy))


def hossz(e):
    if e["t"] == "vonal":
        p = e["p"] + ([e["p"][0]] if e.get("zart") else [])
        return sum(math.dist(a, b) for a, b in zip(p, p[1:]))
    if e["t"] == "kor":
        return 2 * math.pi * e["r"]
    if e["t"] == "iv":
        return math.radians(_ivhossz(e["a0"], e["a1"])) * e["r"]
    if e["t"] == "meret":
        return math.dist(e["p1"], e["p2"])
    return 0.0


def terulet(e):
    if e["t"] == "vonal" and (e.get("zart") or (len(e["p"]) > 2 and math.dist(e["p"][0], e["p"][-1]) < 1e-6)):
        return Polygon(e["p"]).area
    if e["t"] == "kor":
        return math.pi * e["r"] ** 2
    return 0.0


def zart_poligon(e):
    """Zárt objektum felülete (épület, részterület felvételéhez)."""
    if e["t"] == "vonal" and len(e["p"]) >= 3:
        return [list(e["p"]) + [e["p"][0]]]
    if e["t"] == "kor":
        return [iv_pontok(e["c"], e["r"], 0, 360, KOR_LEPES)]
    return None


# ================================================================ transzformációk (mozgat, forgat, tükröz, lépték)
def transzformal(e, fn, tukor=False, k=1.0):
    """fn: pont → pont (egybevágósági vagy hasonlósági transzformáció); tukor: tükrözés (az ív iránya megfordul);
    k: méretarány (sugár, betűmagasság, méreteltolás)."""
    t = e["t"]
    if t == "vonal":
        e["p"] = [fn(p) for p in e["p"]]
    elif t in ("kor", "iv"):
        if t == "iv":
            p = iv_pontok(e["c"], e["r"], e["a0"], e["a1"], 2)
            a, b = fn(p[0]), fn(p[-1])
        e["c"] = fn(e["c"])
        e["r"] *= k
        if t == "iv":
            a0, a1 = szog(e["c"], a), szog(e["c"], b)
            e["a0"], e["a1"] = (a1, a0) if tukor else (a0, a1)
    elif t in ("pont", "szoveg"):
        if t == "szoveg":
            q = fn((e["p"][0] + math.cos(math.radians(e["forg"])), e["p"][1] + math.sin(math.radians(e["forg"]))))
            e["p"] = fn(e["p"])
            e["forg"] = szog(e["p"], q)
            e["h"] *= k
        else:
            e["p"] = fn(e["p"])
    elif t == "meret":
        e["p1"], e["p2"] = fn(e["p1"]), fn(e["p2"])
        e["d"] *= (-k if tukor else k)
    return e


def mozgato(dx, dy):
    return lambda p: (p[0] + dx, p[1] + dy)


def forgato(c, fok):
    s, co = math.sin(math.radians(fok)), math.cos(math.radians(fok))
    return lambda p: (c[0] + (p[0] - c[0]) * co - (p[1] - c[1]) * s, c[1] + (p[0] - c[0]) * s + (p[1] - c[1]) * co)


def tukrozo(a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    h2 = dx * dx + dy * dy or 1

    def fn(p):
        t = ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / h2
        f = (a[0] + t * dx, a[1] + t * dy)
        return (2 * f[0] - p[0], 2 * f[1] - p[1])
    return fn


def leptekezo(c, k):
    return lambda p: (c[0] + (p[0] - c[0]) * k, c[1] + (p[1] - c[1]) * k)


# ================================================================ párhuzamos eltolás (OFFSET)
def eltol(e, d, oldal):
    """Párhuzamos másolat d távolságra, az `oldal` pont felé. Vissza: új objektum."""
    t = e["t"]
    if t in ("kor", "iv"):
        r = e["r"] + (d if math.dist(e["c"], oldal) > e["r"] else -d)
        if r <= 0:
            raise ValueError("Az eltolás után a sugár nem lehet nulla vagy negatív.")
        m = masolat(e)
        m["r"] = r
        return m
    if t != "vonal":
        raise ValueError("Ez az objektum nem tolható el párhuzamosan.")
    if e.get("zart"):
        p = Polygon(e["p"])
        kifele = not p.contains(Point(oldal))
        g = p.buffer(d if kifele else -d, join_style=2, mitre_limit=10)
        if g.is_empty:
            raise ValueError("Befelé ekkora távolsággal nem tolható el.")
        if g.geom_type != "Polygon":
            g = max(g.geoms, key=lambda x: x.area)
        m = masolat(e)
        m["p"] = [tuple(q) for q in list(g.exterior.coords)[:-1]]
        return m
    v = LineString(e["p"])
    jelolt = []
    for s in (d, -d):
        g = v.offset_curve(s, join_style=2, mitre_limit=10)
        if g.is_empty:
            continue
        if g.geom_type != "LineString":
            g = max(g.geoms, key=lambda x: x.length)
        jelolt.append(g)
    if not jelolt:
        raise ValueError("Az eltolás nem végezhető el.")
    g = min(jelolt, key=lambda x: x.distance(Point(oldal)))
    m = masolat(e)
    m["p"] = [tuple(q) for q in g.coords]
    # a shapely a jobb oldali eltolásnál fordított irányú vonalat adhat: az eredeti iránnyal egyezzen
    if math.dist(m["p"][0], e["p"][0]) > math.dist(m["p"][-1], e["p"][0]):
        m["p"].reverse()
    return m


# ================================================================ metszéspontok
def metszespont(s1, s2, vegtelen=False):
    (x1, y1), (x2, y2) = s1
    (x3, y3), (x4, y4) = s2
    d = (x1 - x2) * (y3 - y4) - (y1 - y2) * (x3 - x4)
    if abs(d) < 1e-12:
        return None
    t = ((x1 - x3) * (y3 - y4) - (y1 - y3) * (x3 - x4)) / d
    u = -((x1 - x2) * (y1 - y3) - (y1 - y2) * (x1 - x3)) / d
    if vegtelen or (-1e-9 <= t <= 1 + 1e-9 and -1e-9 <= u <= 1 + 1e-9):
        return (x1 + t * (x2 - x1), y1 + t * (y2 - y1)), t, u
    return None


def metszespontok(e1, e2):
    ki = []
    for s1 in szakaszok(e1):
        for s2 in szakaszok(e2):
            m = metszespont(s1, s2)
            if m and all(math.dist(m[0], q) > 1e-6 for q in ki):     # szakaszhatáron ne duplán
                ki.append(m[0])
    return ki


# ================================================================ vágás (TRIM), meghosszabbítás (EXTEND), letörés
def _parameterek(e, vagok):
    """A vonal (törtvonal) menti hossz-paraméterek, ahol a vágó objektumok metszik."""
    pts = e["p"] + ([e["p"][0]] if e.get("zart") else [])
    ki, eddig = [], 0.0
    for a, b in zip(pts, pts[1:]):
        L = math.dist(a, b)
        for v in vagok:
            if v["id"] == e["id"]:
                continue
            for s in szakaszok(v):
                m = metszespont((a, b), s)
                if m:
                    ki.append(eddig + m[1] * L)
        eddig += L
    return sorted(set(round(x, 9) for x in ki)), pts, eddig


def _pont_parameter(pts, p):
    best, eddig, legj = None, 0.0, 0.0
    for a, b in zip(pts, pts[1:]):
        L = math.dist(a, b)
        dx, dy = b[0] - a[0], b[1] - a[1]
        t = 0 if L == 0 else max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (L * L)))
        d = math.dist(p, (a[0] + t * dx, a[1] + t * dy))
        if best is None or d < best:
            best, legj = d, eddig + t * L
        eddig += L
    return legj


def _resz(pts, s0, s1):
    """A törtvonal s0 és s1 hossz-paraméter közötti része."""
    ki, eddig = [], 0.0
    for a, b in zip(pts, pts[1:]):
        L = math.dist(a, b)
        if L == 0:
            continue
        if eddig + L >= s0 and eddig <= s1:
            t0 = max(0.0, (s0 - eddig) / L)
            t1 = min(1.0, (s1 - eddig) / L)
            p0 = (a[0] + t0 * (b[0] - a[0]), a[1] + t0 * (b[1] - a[1]))
            p1 = (a[0] + t1 * (b[0] - a[0]), a[1] + t1 * (b[1] - a[1]))
            if not ki or math.dist(ki[-1], p0) > 1e-9:
                ki.append(p0)
            ki.append(p1)
        eddig += L
    return ki


def vag(e, vagok, pick):
    """Az objektum vágóélek közé eső, a kattintott pontot tartalmazó részének eltávolítása.
    Vissza: a megmaradó objektumok listája (0–2 db)."""
    t = e["t"]
    if t == "vonal":
        par, pts, L = _parameterek(e, vagok)
        if not par:
            raise ValueError("Nincs vágóél, amely metszené az objektumot.")
        s = _pont_parameter(pts, pick)
        elott = [x for x in par if x < s - 1e-9]
        utan = [x for x in par if x > s + 1e-9]
        if e.get("zart"):
            if len(par) < 2:
                raise ValueError("Zárt alakzat vágásához legalább két metszéspont kell.")
            s0 = elott[-1] if elott else par[-1] - L
            s1 = utan[0] if utan else par[0] + L
            dupla = pts + pts[1:]
            kezd = s1 % L
            resz = _resz(dupla, kezd, kezd + L - (s1 - s0))       # a kivágott (s0, s1) rész kimarad
            m = masolat(e)
            m["p"], m["zart"] = resz, False
            return [m] if len(resz) >= 2 else []
        ki = []
        if elott:
            m = masolat(e)
            m["p"] = _resz(pts, 0, elott[-1])
            ki.append(m)
        if utan:
            m = masolat(e)
            m["p"] = _resz(pts, utan[0], L)
            ki.append(m)
        return [m for m in ki if len(m["p"]) >= 2 and hossz(m) > 1e-6]
    if t in ("kor", "iv"):
        sz = []
        for v in vagok:
            if v["id"] != e["id"]:
                for p in metszespontok(e, v):
                    sz.append(szog(e["c"], p))
        if t == "iv":
            sz = [a for a in sz if iven_van(e, a)]
        sz = sorted(set(round(a, 7) for a in sz))
        a = szog(e["c"], pick)
        if t == "kor":
            if len(sz) < 2:
                raise ValueError("Kör vágásához legalább két metszéspont kell.")
            k0 = max(sz, key=lambda x: -((a - x) % 360))
            k1 = min(sz, key=lambda x: (x - a) % 360)
            return [iv(e["c"], e["r"], k1, k0, e["reteg"])]
        rel = lambda x: (x - e["a0"]) % 360
        ar = rel(a)
        elott = [x for x in sz if rel(x) < ar]
        utan = [x for x in sz if rel(x) > ar]
        if not sz:
            raise ValueError("Nincs vágóél, amely metszené az ívet.")
        ki = []
        if elott:
            ki.append(iv(e["c"], e["r"], e["a0"], max(elott, key=rel), e["reteg"]))
        if utan:
            ki.append(iv(e["c"], e["r"], min(utan, key=rel), e["a1"], e["reteg"]))
        return ki
    raise ValueError("Ez az objektum nem vágható.")


def hosszabbit(e, hatarok, pick):
    """A nyitott vonal kattintáshoz közelebbi végének meghosszabbítása a legközelebbi határig."""
    if e["t"] != "vonal" or e.get("zart"):
        raise ValueError("Csak nyitott vonal hosszabbítható meg.")
    p = e["p"]
    eleje = math.dist(pick, p[0]) < math.dist(pick, p[-1])
    a, b = (p[1], p[0]) if eleje else (p[-2], p[-1])
    legj = None
    for h in hatarok:
        if h["id"] == e["id"]:
            continue
        for s in szakaszok(h):
            m = metszespont((a, b), s, vegtelen=True)
            if m is None:
                continue
            q, t, u = m
            if t > 1 + 1e-9 and -1e-9 <= u <= 1 + 1e-9:
                if legj is None or t < legj[1]:
                    legj = (q, t)
    if legj is None:
        raise ValueError("A vonal meghosszabbítása nem ér el határt.")
    m = masolat(e)
    m["id"] = e["id"]
    if eleje:
        m["p"][0] = legj[0]
    else:
        m["p"][-1] = legj[0]
    return m


def letores(e1, pick1, e2, pick2):
    """Sarok (letörés 0 sugárral): a két vonal kattintott szakaszait a metszéspontjukig vágja / hosszabbítja."""
    if e1["t"] != "vonal" or e2["t"] != "vonal":
        raise ValueError("Letörés csak vonalak között lehetséges.")

    def kozeli(e, p):
        pts = e["p"]
        i = min(range(len(pts) - 1), key=lambda i: _szakasz_tav(p, pts[i], pts[i + 1]))
        return i
    i1, i2 = kozeli(e1, pick1), kozeli(e2, pick2)
    s1 = (e1["p"][i1], e1["p"][i1 + 1])
    s2 = (e2["p"][i2], e2["p"][i2 + 1])
    m = metszespont(s1, s2, vegtelen=True)
    if m is None:
        raise ValueError("A két vonal párhuzamos.")
    x = m[0]
    ki = []
    for e, i, pick in ((e1, i1, pick1), (e2, i2, pick2)):
        u = copy.deepcopy(e)
        a, b = u["p"][i], u["p"][i + 1]
        # a kattintott oldal marad, a másik vég a sarokpontba kerül
        if _szakasz_tav(pick, a, x) <= _szakasz_tav(pick, x, b):
            u["p"] = u["p"][:i + 1] + [x]
        else:
            u["p"] = [x] + u["p"][i + 1:]
        ki.append(u)
    return ki


def felbont(e):
    if e["t"] == "vonal" and (len(e["p"]) > 2 or e.get("zart")):
        pts = e["p"] + ([e["p"][0]] if e.get("zart") else [])
        return [vonal([a, b], reteg=e["reteg"]) for a, b in zip(pts, pts[1:])]
    if e["t"] == "meret":
        a, b = meret_vonal(e)
        return [vonal([e["p1"], a], reteg=e["reteg"]), vonal([a, b], reteg=e["reteg"]),
                vonal([e["p2"], b], reteg=e["reteg"])]
    return [e]


def leiras(e):
    """Rövid magyar leírás a tulajdonságok palettához / LISTA parancshoz."""
    t = e["t"]
    if t == "vonal":
        s = f"{'Sokszög' if e.get('zart') else ('Szakasz' if len(e['p']) == 2 else 'Törtvonal')}, {len(e['p'])} pont, " \
            f"hossz {hossz(e):.3f} m"
        if terulet(e):
            s += f", terület {terulet(e):.2f} m²"
        return s
    if t == "kor":
        return f"Kör, középpont {e['c'][0]:.3f}, {e['c'][1]:.3f}, sugár {e['r']:.3f} m, terület {terulet(e):.2f} m²"
    if t == "iv":
        return f"Ív, sugár {e['r']:.3f} m, ívhossz {hossz(e):.3f} m"
    if t == "pont":
        return f"Pont {e.get('nev') or ''}: {e['p'][0]:.3f}, {e['p'][1]:.3f}"
    if t == "szoveg":
        return f"Szöveg „{e['s']}”, magasság {e['h']:.2f} m"
    if t == "meret":
        nev = MERET_FAJTAK.get(e.get("fajta") or "", ("",))[0].split(" (")[0].lower()
        return f"Méret {hossz(e):.3f} m" + (f" – {nev}: {meret_szoveg(e)}" if nev else "")
    return t
