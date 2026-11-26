# -*- coding: utf-8 -*-
# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Domborzatmodell (TIN): Delaunay-háromszögelés, szintvonal, metszet, térfogat, térfogat-különbség, exportok.
Tiszta Python, külső háromszögelő program nélkül."""
import math
from geo_mag import Hiba


class Dtm:
    def __init__(self, pontok, max_el=None, hatar=None, toresvonal=None):
        """pontok: [(név, E, N, Z)]; max_el: ennél hosszabb élű háromszögek elhagyása (homorú határ);
        hatar: [(E, N)] határoló sokszög – csak a belül eső háromszögek maradnak;
        toresvonal: [[pontnév, pontnév, ...]] – a törésvonalak szakaszai kötelezően háromszögélek lesznek."""
        lat = {}
        for p in pontok:
            if p[3] is not None:
                lat.setdefault((round(p[1], 3), round(p[2], 3)), p)
        self.p = list(lat.values())
        if len(self.p) < 3:
            raise Hiba("A domborzatmodellhez legalább három, magassággal rendelkező pont kell.")
        self.e0 = min(q[1] for q in self.p); self.n0 = min(q[2] for q in self.p)
        self.xy = [(q[1] - self.e0, q[2] - self.n0) for q in self.p]
        self.z = [q[3] for q in self.p]
        self.t = self._delaunay()
        self.kihagyott_tores = 0
        if toresvonal:
            nev = {q[0]: i for i, q in enumerate(self.p)}
            for vonal in toresvonal:
                idx = [nev[x] for x in vonal if x in nev]
                for a, b in zip(idx, idx[1:]):
                    if a != b and not self._kenyszer(a, b):
                        self.kihagyott_tores += 1
        if max_el:
            self.t = [t for t in self.t if all(self._el(t[i], t[(i + 1) % 3]) <= max_el for i in range(3))]
        if hatar and len(hatar) >= 3:
            h = [(e - self.e0, n - self.n0) for e, n in hatar]
            self.t = [t for t in self.t if _belul(sum(self.xy[i][0] for i in t) / 3, sum(self.xy[i][1] for i in t) / 3, h)]
        if not self.t:
            raise Hiba("Nem jött létre háromszög (a pontok egy egyenesen vannak, vagy a szűrés mindet elhagyta).")
        self._racs = None

    def _el(self, i, j):
        return math.hypot(self.xy[i][0] - self.xy[j][0], self.xy[i][1] - self.xy[j][1])

    def _delaunay(self):
        """Bowyer–Watson, x szerint rendezett beszúrással (a lezárt háromszögek kikerülnek a keresésből)."""
        P = self.xy
        n = len(P)
        sor = sorted(range(n), key=lambda i: P[i])
        G = -1                                           # „végtelen távoli” csúcs: a burkon kívüli szellemháromszögekhez

        def ker(a, b, c):
            return (P[b][0] - P[a][0]) * (P[c][1] - P[a][1]) - (P[c][0] - P[a][0]) * (P[b][1] - P[a][1])

        def kor(a, b, c):
            ax, ay = P[a]; bx, by = P[b]; cx, cy = P[c]
            d = 2 * (ax * (by - cy) + bx * (cy - ay) + cx * (ay - by))
            if abs(d) < 1e-12:
                return None
            a2, b2, c2 = ax * ax + ay * ay, bx * bx + by * by, cx * cx + cy * cy
            ux = (a2 * (by - cy) + b2 * (cy - ay) + c2 * (ay - by)) / d
            uy = (a2 * (cx - bx) + b2 * (ax - cx) + c2 * (bx - ax)) / d
            return ux, uy, (ax - ux) ** 2 + (ay - uy) ** 2
        k3 = next((k for k in range(2, n) if abs(ker(sor[0], sor[1], sor[k])) > 1e-9), None)
        if k3 is None:
            return []
        a, b, c = sor[0], sor[1], sor[k3]
        if ker(a, b, c) < 0:
            b, c = c, b
        nyitott = [((a, b, c), kor(a, b, c))]            # valódi háromszögek, pozitív körüljárással
        szellem = [(b, a), (c, b), (a, c)]               # (u, v): a külső oldal az u→v iránytól balra van
        kesz = []
        for i in sor[2:k3] + sor[k3 + 1:]:
            x, y = P[i]
            elek, marad, szm = set(), [], []
            for t, k in nyitott:
                dx = x - k[0]
                if dx > 0 and dx * dx > k[2] * (1 + 1e-12):
                    kesz.append(t)                       # a köre már teljesen balra van – végleges
                elif dx * dx + (y - k[1]) ** 2 < k[2]:
                    elek.update(((t[0], t[1]), (t[1], t[2]), (t[2], t[0])))
                else:
                    marad.append((t, k))
            for u, v in szellem:
                kk = ker(u, v, i)
                hossz2 = (P[v][0] - P[u][0]) ** 2 + (P[v][1] - P[u][1]) ** 2
                rajta = abs(kk) <= 1e-9 * max(1.0, hossz2) and \
                    (x - P[u][0]) * (x - P[v][0]) + (y - P[u][1]) * (y - P[v][1]) < 0
                if kk > 1e-9 * max(1.0, hossz2) or rajta:
                    elek.update(((u, v), (v, G), (G, u)))
                else:
                    szm.append((u, v))
            for u, v in elek:
                if (v, u) in elek:
                    continue
                if u == G:
                    szm.append((v, i))
                elif v == G:
                    szm.append((i, u))
                else:
                    k = kor(u, v, i)
                    if k:
                        marad.append(((u, v, i), k))
            nyitott, szellem = marad, szm
        return [t for t in kesz + [t for t, _ in nyitott] if abs(ker(*t)) > 1e-9]

    def _kenyszer(self, a, b):
        """Az a–b szakasz kikényszerítése háromszögélként: a keresztező élek átbillentése. Vissza: sikerült-e."""
        P = self.xy

        def ker(i, j, k):
            return (P[j][0] - P[i][0]) * (P[k][1] - P[i][1]) - (P[k][0] - P[i][0]) * (P[j][1] - P[i][1])

        def metszi(i, j, k, l):                       # az i–j és k–l szakasz valódi (belső) metszése
            d1, d2, d3, d4 = ker(i, j, k), ker(i, j, l), ker(k, l, i), ker(k, l, j)
            return d1 * d2 < 0 and d3 * d4 < 0
        utolso = None                                  # az előző lépésben létrejött átló (ne billentsük rögtön vissza)
        for _ in range(2000):
            elek = {}
            for n, t in enumerate(self.t):
                for i in range(3):
                    elek.setdefault((min(t[i], t[(i + 1) % 3]), max(t[i], t[(i + 1) % 3])), []).append(n)
            if (min(a, b), max(a, b)) in elek:
                return True
            jo = tartalek = None
            for (c, d), tl in elek.items():
                if len(tl) != 2 or c in (a, b) or d in (a, b) or not metszi(a, b, c, d):
                    continue
                p = next(x for x in self.t[tl[0]] if x not in (c, d))
                q = next(x for x in self.t[tl[1]] if x not in (c, d))
                if not metszi(p, q, c, d):            # a négyszög nem konvex – ez az él most nem billenthető
                    continue
                if p in (a, b) or q in (a, b) or not metszi(a, b, p, q):
                    jo = (tl, p, q, c, d)             # az új átló már nem keresztezi a törésvonalat
                    break
                if (c, d) != utolso and tartalek is None:
                    tartalek = (tl, p, q, c, d)
            valasztott = jo or tartalek
            if not valasztott:
                return False
            tl, p, q, c, d = valasztott
            utolso = (min(p, q), max(p, q))
            self.t[tl[0]], self.t[tl[1]] = [(t if ker(*t) > 0 else (t[0], t[2], t[1])) for t in ((p, q, c), (q, p, d))]
        return False

    # ------------------------------------------------------------ lekérdezések
    def _index(self):
        if self._racs is None:
            xs = [q[0] for q in self.xy]; ys = [q[1] for q in self.xy]
            self._w = max(max(xs), max(ys), 1.0) / max(1, int(math.sqrt(len(self.t)) / 2 + 1))
            self._racs = {}
            for k, t in enumerate(self.t):
                x = [self.xy[i][0] for i in t]; y = [self.xy[i][1] for i in t]
                for i in range(int(min(x) // self._w), int(max(x) // self._w) + 1):
                    for j in range(int(min(y) // self._w), int(max(y) // self._w) + 1):
                        self._racs.setdefault((i, j), []).append(k)
        return self._racs

    def magassag(self, E, N):
        """Interpolált magasság, vagy None a modellen kívül."""
        x, y = E - self.e0, N - self.n0
        racs = self._index()
        for k in racs.get((int(x // self._w), int(y // self._w)), ()):
            a, b, c = self.t[k]
            (x1, y1), (x2, y2), (x3, y3) = self.xy[a], self.xy[b], self.xy[c]
            d = (y2 - y3) * (x1 - x3) + (x3 - x2) * (y1 - y3)
            l1 = ((y2 - y3) * (x - x3) + (x3 - x2) * (y - y3)) / d
            l2 = ((y3 - y1) * (x - x3) + (x1 - x3) * (y - y3)) / d
            l3 = 1 - l1 - l2
            if l1 >= -1e-9 and l2 >= -1e-9 and l3 >= -1e-9:
                return l1 * self.z[a] + l2 * self.z[b] + l3 * self.z[c]
        return None

    def statisztika(self):
        ter = sum(self._ter(t) for t in self.t)
        fel = sum(self._ter3(t) for t in self.t)
        E = [q[1] for q in self.p]; N = [q[2] for q in self.p]
        return {"pontok": len(self.p), "haromszogek": len(self.t), "terulet": ter, "felszin": fel,
                "Emin": min(E), "Emax": max(E), "Nmin": min(N), "Nmax": max(N), "Zmin": min(self.z), "Zmax": max(self.z)}

    def _ter(self, t):
        (x1, y1), (x2, y2), (x3, y3) = (self.xy[i] for i in t)
        return abs((x2 - x1) * (y3 - y1) - (x3 - x1) * (y2 - y1)) / 2

    def _ter3(self, t):
        a, b, c = t
        u = (self.xy[b][0] - self.xy[a][0], self.xy[b][1] - self.xy[a][1], self.z[b] - self.z[a])
        v = (self.xy[c][0] - self.xy[a][0], self.xy[c][1] - self.xy[a][1], self.z[c] - self.z[a])
        return math.sqrt((u[1] * v[2] - u[2] * v[1]) ** 2 + (u[2] * v[0] - u[0] * v[2]) ** 2 + (u[0] * v[1] - u[1] * v[0]) ** 2) / 2

    def haromszogek(self):
        """[( (E,N,Z), (E,N,Z), (E,N,Z) )]"""
        return [tuple((self.p[i][1], self.p[i][2], self.z[i]) for i in t) for t in self.t]

    def szintvonalak(self, koz, alap=0.0):
        """Szintvonalak: {magasság: [törtvonal [(E, N), ...]]}."""
        if koz <= 0:
            raise Hiba("A szintvonalköz pozitív legyen.")
        ki = {}
        k0 = math.ceil((min(self.z) - alap) / koz - 1e-9)
        k1 = math.floor((max(self.z) - alap) / koz + 1e-9)
        for k in range(k0, k1 + 1):
            h = alap + k * koz
            szak = []
            for t in self.t:
                zz = [self.z[i] + (1e-7 if abs(self.z[i] - h) < 1e-9 else 0.0) for i in t]
                if min(zz) > h or max(zz) < h:
                    continue
                m = []
                for i in range(3):
                    a, b = i, (i + 1) % 3
                    if (zz[a] - h) * (zz[b] - h) < 0:
                        f = (h - zz[a]) / (zz[b] - zz[a])
                        pa, pb = self.xy[t[a]], self.xy[t[b]]
                        m.append((pa[0] + f * (pb[0] - pa[0]) + self.e0, pa[1] + f * (pb[1] - pa[1]) + self.n0))
                if len(m) == 2:
                    szak.append(m)
            if szak:
                ki[round(h, 6)] = _lancol(szak)
        return ki

    def metszet(self, A, B, koz):
        """Hossz-szelvény A=(E,N) és B=(E,N) között: [(távolság, E, N, Z vagy None)]."""
        d = math.hypot(B[0] - A[0], B[1] - A[1])
        if d < 1e-6 or koz <= 0:
            raise Hiba("A metszet két végpontja egybeesik, vagy a lépésköz nem pozitív.")
        ki = []
        for i in range(int(math.ceil(d / koz - 1e-9)) + 1):
            s = min(i * koz, d)
            E, N = A[0] + s / d * (B[0] - A[0]), A[1] + s / d * (B[1] - A[1])
            ki.append((s, E, N, self.magassag(E, N)))
        return ki

    def terfogat(self, alap):
        """Térfogat az 'alap' magasságú vízszintes sík felett és alatt. Vissza: dict."""
        fent = lent = ter = 0.0
        for t in self.t:
            A = self._ter(t)
            h = [self.z[i] - alap for i in t]
            ter += A
            if min(h) >= 0:
                fent += A * sum(h) / 3
            elif max(h) <= 0:
                lent += -A * sum(h) / 3
            else:
                poz = [x for x in h if x > 0]
                egy = (max(h) if len(poz) == 1 else min(h))          # az egyedül álló csúcs
                i = h.index(egy)
                o1, o2 = h[(i + 1) % 3], h[(i + 2) % 3]
                f1 = egy / (egy - o1) if egy != o1 else 0.0
                f2 = egy / (egy - o2) if egy != o2 else 0.0
                kis_v = A * f1 * f2 * egy / 3                         # a levágott kis gúla előjeles térfogata
                teljes = A * sum(h) / 3
                masik = teljes - kis_v
                if egy > 0:
                    fent += kis_v; lent += -masik
                else:
                    lent += -kis_v; fent += masik
        return {"alap": alap, "fent": fent, "lent": lent, "terfogat": fent - lent, "terulet": ter,
                "felszin": sum(self._ter3(t) for t in self.t)}

    def racs(self, lepes):
        """Szabályos rács a modellről: (E0, N0, oszlopok, sorok, értékek[sor][oszlop] – None a modellen kívül).
        Az első sor a legdélibb."""
        if lepes <= 0:
            raise Hiba("A rácsköz pozitív legyen.")
        s = self.statisztika()
        nc = int((s["Emax"] - s["Emin"]) / lepes) + 1
        nr = int((s["Nmax"] - s["Nmin"]) / lepes) + 1
        if nc * nr > 4_000_000:
            raise Hiba("Túl sűrű a rács – válassz nagyobb rácsközt.")
        return s["Emin"], s["Nmin"], nc, nr, [[self.magassag(s["Emin"] + c * lepes, s["Nmin"] + r * lepes)
                                                for c in range(nc)] for r in range(nr)]


def terfogat_kulonbseg(d1, d2, lepes):
    """Két modell különbsége közös rácson (d2 − d1): feltöltés (d2 magasabb), bevágás, területek."""
    a, b = d1.statisztika(), d2.statisztika()
    e0, e1 = max(a["Emin"], b["Emin"]), min(a["Emax"], b["Emax"])
    n0, n1 = max(a["Nmin"], b["Nmin"]), min(a["Nmax"], b["Nmax"])
    if e1 <= e0 or n1 <= n0 or lepes <= 0:
        raise Hiba("A két modell nem fedi egymást.")
    tolt = bev = tt = tb = ta = 0.0
    cella = lepes * lepes
    racs = []
    n = n0 + lepes / 2
    while n < n1:
        sor, e = [], e0 + lepes / 2
        while e < e1:
            z1, z2 = d1.magassag(e, n), d2.magassag(e, n)
            if z1 is None or z2 is None:
                sor.append(None)
            else:
                d = z2 - z1
                sor.append(d)
                if d > 1e-4:
                    tolt += d * cella; tt += cella
                elif d < -1e-4:
                    bev += -d * cella; tb += cella
                else:
                    ta += cella
            e += lepes
        racs.append(sor)
        n += lepes
    return {"feltoltes": tolt, "bevagas": bev, "kulonbseg": tolt - bev, "ter_feltoltes": tt, "ter_bevagas": tb,
            "ter_azonos": ta, "racs": (e0, n0, lepes, racs)}


def _belul(x, y, poly):
    b = False
    n = len(poly)
    for i in range(n):
        (x1, y1), (x2, y2) = poly[i], poly[(i + 1) % n]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            b = not b
    return b


def _lancol(szak):
    """Szakaszok összefűzése törtvonalakká."""
    kul = lambda p: (round(p[0], 4), round(p[1], 4))
    veg = {}
    for i, (a, b) in enumerate(szak):
        veg.setdefault(kul(a), []).append(i)
        veg.setdefault(kul(b), []).append(i)
    hasznalt, ki = [False] * len(szak), []

    def kovetkezo(p, akt):
        for j in veg.get(kul(p), ()):
            if not hasznalt[j] and j != akt:
                return j
        return None
    for i in range(len(szak)):
        if hasznalt[i]:
            continue
        hasznalt[i] = True
        lanc = list(szak[i])
        for eleje in (False, True):
            while True:
                p = lanc[0] if eleje else lanc[-1]
                j = kovetkezo(p, -1)
                if j is None:
                    break
                hasznalt[j] = True
                a, b = szak[j]
                q = b if kul(a) == kul(p) else a
                if eleje:
                    lanc.insert(0, q)
                else:
                    lanc.append(q)
        ki.append(lanc)
    return ki
