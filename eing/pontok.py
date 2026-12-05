# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Pontok: a mért és az új pontszám azonosítása, az új részletpontok átszámozása, pontkódolás és a pontszám-
feliratok automatikus (ütközésmentes) elhelyezése.

A gyakorlat szerint (földmérői fórumok, meglévő programok):
- az adatszolgáltatásban kapott pontokhoz nem nyúlunk – csak a változásban felvett (új) pontokat számozzuk át;
- a terepen mért pont megtartja a mért pontszámát az azonosítási táblában (új pontszám ↔ mért pontszám), a
  koordinátajegyzék és a mérési vázlat ezt követi;
- a szerkesztett (nem mért) pont csak új pontszámot kap.

A pontkód (PONTKOD) és az objektumféleség (OBJ_FELS) jelentését itt nem találjuk ki: a javaslat a kapott
adatszolgáltatásból tanulja meg, milyen kódot kapnak a földrészlethatár-, az épület- és a közös pontok; a felhasználó
a javaslatot átírhatja."""
import math
import re
from collections import Counter, defaultdict

from . import geom as GE

TUR = 0.02                       # mért pont ↔ töréspont azonosítási tűrés (m)
SZEREPEK = (("hatar", "Földrészlethatár töréspontja"), ("epulet", "Épület töréspontja"),
            ("kozos", "Határ és épület közös pontja"), ("egyeb", "Egyéb (alrészlet, más objektum)"))


def _kulcs(p, n=2):
    return (round(p[0], n), round(p[1], n))


def uj_pontok(a):
    return [o for o in a.tipusu("RESZLETPONTOK") if a.allapot(o) == "uj" and isinstance(o.geometria, tuple)]


# ---------------------------------------------------------------- azonosítás: új pontszám ↔ mért pontszám
def azonositas(a, mert, tur=TUR, pontok=None):
    """[{obj, pontszam, mert, d}] az új részletpontokra: a legközelebbi mért pont (tűrésen belül) neve, vagy None
    (szerkesztett pont). mert: {név: (Y, X)} – a betöltött koordinátajegyzék."""
    racs = defaultdict(list)
    for nev, g in (mert or {}).items():
        racs[(int(g[0] // 1), int(g[1] // 1))].append((nev, g))
    ki = []
    for o in (pontok if pontok is not None else uj_pontok(a)):
        e, n = o.geometria
        best = None
        for de in (-1, 0, 1):
            for dn in (-1, 0, 1):
                for nev, g in racs.get((int(e // 1) + de, int(n // 1) + dn), []):
                    d = math.dist((e, n), g[:2])
                    if d <= tur and (best is None or d < best[1]):
                        best = (nev, d)
        ki.append({"obj": o, "pontszam": o.get("PONTSZAM") or "", "mert": best[0] if best else None,
                   "d": round(best[1], 3) if best else None})
    return ki


# ---------------------------------------------------------------- átszámozás
def _sorrend(pontok, mod):
    if mod == "eszak":            # északról délre 20 m-es sávokban, a sávon belül nyugatról keletre
        return sorted(pontok, key=lambda o: (-int(o.geometria[1] // 20), o.geometria[0]))
    if mod == "nyugat":
        return sorted(pontok, key=lambda o: (int(o.geometria[0] // 20), -o.geometria[1]))
    return sorted(pontok, key=lambda o: _szamkulcs(o.get("PONTSZAM")))


def _szamkulcs(p):
    return [(0, int(x)) if x.isdigit() else (1, x) for x in re.split(r"(\d+)", str(p or "")) if x]


def atszamoz(a, kezdo=1, mod="eszak", mert=None, mert_pontszam=False, tur=TUR):
    """Az új részletpontok átszámozása kezdo-tól, a mod szerinti sorrendben; a kapott (nem új) pontok
    pontszámát kihagyja. mert_pontszam: a mért pont a mért pontszámát kapja, ha az szám és szabad.
    Vissza: [(régi, új, mért)] – a változás naplójához és az azonosítási táblához."""
    uj = uj_pontok(a)
    if not uj:
        return []
    foglalt = {o.get("PONTSZAM") for o in a.tipusu("RESZLETPONTOK") if a.allapot(o) != "uj"}
    foglalt |= {o.get("PONTSZAM") for o in a.tipusu("VIZSZINTES_ALAPPONTOK", "MAGASSAGI_ALAPPONTOK")}
    az = {id(x["obj"]): x["mert"] for x in azonositas(a, mert or {}, tur, uj)}
    sor = _sorrend(uj, mod)
    kiosztott = {}
    if mert_pontszam:
        for o in sor:
            m = az.get(id(o))
            if m and re.fullmatch(r"\d+", str(m)) and str(m) not in foglalt and str(m) not in kiosztott.values():
                kiosztott[id(o)] = str(m)
    kov = int(kezdo)
    ki = []
    for o in sor:
        if id(o) not in kiosztott:
            while str(kov) in foglalt or str(kov) in kiosztott.values():
                kov += 1
            kiosztott[id(o)] = str(kov)
            kov += 1
    for o in sor:
        regi = o.get("PONTSZAM") or ""
        o.set("PONTSZAM", kiosztott[id(o)])
        ki.append((regi, kiosztott[id(o)], az.get(id(o))))
    return ki


# ---------------------------------------------------------------- pontkódolás
def szerepek(a, pontok):
    """{id(pont): szerep} – a pont földrészlethatár, épület vagy mindkettő töréspontja."""
    hatar, epulet = set(), set()
    for o in a.tipusu("FOLDRESZLETEK"):
        for p in GE.toresponotok(o.geometria or []):
            hatar.add(_kulcs(p))
    for o in a.tipusu("EPULETEK"):
        for p in GE.toresponotok(o.geometria or []):
            epulet.add(_kulcs(p))
    ki = {}
    for o in pontok:
        k = _kulcs(o.geometria)
        h, e = k in hatar, k in epulet
        ki[id(o)] = "kozos" if h and e else "hatar" if h else "epulet" if e else "egyeb"
    return ki


def kod_javaslat(a, alap=("AC07", None)):
    """{szerep: (OBJ_FELS, PONTKOD)} – a kapott (változatlan) pontok leggyakoribb kódja szerepenként; ahol nincs
    minta, az alap (a szerkesztő beállítása)."""
    kapott = [o for o in a.tipusu("RESZLETPONTOK") if a.allapot(o) == "valtozatlan" and isinstance(o.geometria, tuple)]
    sz = szerepek(a, kapott)
    db = defaultdict(Counter)
    for o in kapott:
        db[sz[id(o)]][(o.get("OBJ_FELS") or "", o.get("PONTKOD") or "")] += 1
    ki = {}
    for k, _ in SZEREPEK:
        ki[k] = db[k].most_common(1)[0][0] if db[k] else (alap[0] or "", alap[1] or "")
    return ki


def pontkodolas(a, szabaly, csak_ures=False):
    """Az új részletpontok OBJ_FELS / PONTKOD mezője a szerepük szerint. Vissza: a módosított pontok száma."""
    uj = uj_pontok(a)
    sz = szerepek(a, uj)
    n = 0
    for o in uj:
        of, pk = szabaly.get(sz[id(o)], ("", ""))
        if csak_ures and o.get("PONTKOD"):
            continue
        valt = False
        if of and o.get("OBJ_FELS") != of:
            o.set("OBJ_FELS", of)
            valt = True
        if pk and o.get("PONTKOD") != pk:
            o.set("PONTKOD", pk)
            valt = True
        n += valt
    return n


# ---------------------------------------------------------------- feliratok automatikus elhelyezése
# a jelölt helyek a pont körül (dx, dy egységvektor, y felfelé) – a sorrend a preferencia (jobbra fent az első)
JELOLTEK = ((1, 1), (1, -1), (-1, 1), (-1, -1), (1, 0), (-1, 0), (0, 1), (0, -1))


def _metsz(sz, d):
    """Szakasz és téglalap metszése (Liang–Barsky)."""
    (x0, y0), (x1, y1) = sz
    bx0, by0, bx1, by1 = d
    dx, dy = x1 - x0, y1 - y0
    t0, t1 = 0.0, 1.0
    for p, q in ((-dx, x0 - bx0), (dx, bx1 - x0), (-dy, y0 - by0), (dy, by1 - y0)):
        if p == 0:
            if q < 0:
                return False
        else:
            t = q / p
            if p < 0:
                if t > t1:
                    return False
                t0 = max(t0, t)
            else:
                if t < t0:
                    return False
                t1 = min(t1, t)
    return True


def felirat_helyek(cimkek, szakaszok=(), r=1.0, y_fel=True, cella=None):
    """Ütközésmentes feliratelhelyezés. cimkek: [(x, y, szélesség, magasság)] – a pont és a felirat mérete
    (bármely egységben: rajzi m, papír mm, képernyő px); szakaszok: [((x0, y0), (x1, y1))] – vonalak, amelyeket
    a felirat lehetőleg ne takarjon. r: a felirat távolsága a ponttól. y_fel: az y tengely felfelé nő (rajz,
    PDF); képernyőn False. Vissza: [(cx, cy)] – a feliratok középpontja, a cimkek sorrendjében.

    Mohó eljárás: a legzsúfoltabb pontok kapnak előbb helyet; minden jelölt helyet pontoz (átfedés a már
    elhelyezett feliratokkal és a többi ponttal, metszett vonalak, preferencia), és a legjobbat választja."""
    if not cimkek:
        return []
    if cella is None:
        cella = max(max(w for _, _, w, _ in cimkek), max(h for _, _, _, h in cimkek)) * 2 + 2 * r
    sy = 1 if y_fel else -1
    pontracs = defaultdict(list)
    for i, (x, y, _, _) in enumerate(cimkek):
        pontracs[(int(x // cella), int(y // cella))].append((x, y))
    szracs = defaultdict(list)
    for s in szakaszok:
        (x0, y0), (x1, y1) = s
        for cx in range(int(min(x0, x1) // cella), int(max(x0, x1) // cella) + 1):
            for cy in range(int(min(y0, y1) // cella), int(max(y0, y1) // cella) + 1):
                szracs[(cx, cy)].append(s)
                if len(szracs) > 400000:          # túl sok cella (nagyon hosszú szakaszok): a vonalakat elhagyjuk
                    szracs.clear()
                    break

    def szomszed(x, y):
        cx, cy = int(x // cella), int(y // cella)
        return sum(len(pontracs.get((cx + a, cy + b), ())) for a in (-1, 0, 1) for b in (-1, 0, 1))

    sorrend = sorted(range(len(cimkek)), key=lambda i: -szomszed(cimkek[i][0], cimkek[i][1]))
    elhelyezett = defaultdict(list)
    ki = [None] * len(cimkek)
    for i in sorrend:
        x, y, w, h = cimkek[i]
        legjobb = None
        for rang, (ux, uy) in enumerate(JELOLTEK):
            cx = x + ux * (r + w / 2)
            cy = y + uy * sy * (r + h / 2)
            d = (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)
            pont = rang * 0.05
            kx0, ky0, kx1, ky1 = (int(d[0] // cella), int(d[1] // cella), int(d[2] // cella), int(d[3] // cella))
            for gx in range(kx0, kx1 + 1):
                for gy in range(ky0, ky1 + 1):
                    for (ax0, ay0, ax1, ay1) in elhelyezett.get((gx, gy), ()):
                        ox = min(d[2], ax1) - max(d[0], ax0)
                        oy = min(d[3], ay1) - max(d[1], ay0)
                        if ox > 0 and oy > 0:
                            pont += 10 * ox * oy / (w * h)
                    for (px, py) in pontracs.get((gx, gy), ()):
                        if (px, py) != (x, y) and d[0] - r / 2 <= px <= d[2] + r / 2 and d[1] - r / 2 <= py <= d[3] + r / 2:
                            pont += 3
                    for s in szracs.get((gx, gy), ()):
                        if _metsz(s, d):
                            pont += 1
            if legjobb is None or pont < legjobb[0]:
                legjobb = (pont, cx, cy, d)
            if pont < 0.01:
                break
        _, cx, cy, d = legjobb
        ki[i] = (cx, cy)
        for gx in range(int(d[0] // cella), int(d[2] // cella) + 1):
            for gy in range(int(d[1] // cella), int(d[3] // cella) + 1):
                elhelyezett[(gx, gy)].append(d)
    return ki
