# -*- coding: utf-8 -*-
# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Geodéziai számítómag (a terepi mérések feldolgozásának szokásos számításai), tiszta Pythonban – külső csomag nélkül.

Jelölések: E = keleti (EOV Y), N = északi (EOV X), Z = magasság. A szögek belül radiánban vannak, az irányszög
északtól az óramutató járása szerint nő: δ = atan2(ΔE, ΔN).

Adatmodell (Adat): coo = {pontszám: {'E','N','Z','kod','elozetes','mE','mN','mZ'}},
allasok = [{'id','ih','ori','mer': [{'id','hz','v','ft','vt','dm','szint','jm','kod'}]}]
"""
import math, re

PI2 = 2 * math.pi
RO = 180 * 3600 / math.pi          # ρ" – radián → másodperc
R_FOLD = 6378000.0


class Hiba(Exception):
    pass


class Param:
    """Számítási és kiegyenlítési paraméterek."""
    def __init__(self, **kw):
        self.szog = "DMS"          # DMS | GON | DEG – a kiírás szögegysége
        self.tizedes = 3
        self.std_irany = 3.0       # iránymérés középhibája ["]
        self.std_tav1 = 3.0        # távmérés középhibája, állandó tag [mm]
        self.std_tav2 = 3.0        # távmérés középhibája, szorzó [mm/km]
        self.std_szint = 0.7       # szintezés középhibája [mm/km]
        self.refrakcio = False     # földgörbület + refrakció 400 m fölött (alapértelmezésben kikapcsolva)
        self.vet_red = 0.0         # vetületi redukció [mm/km]
        self.atl_mag = 0.0         # átlagos tengerszint feletti magasság a redukcióhoz [m] (0 = nincs)
        self.tav_hatar = 200.0     # ennél rövidebb irány középhibája arányosan nő [m] (0 = nincs)
        self.konf = 0.95           # megbízhatósági szint a durvahiba-jelzéshez
        self.__dict__.update(kw)


# ------------------------------------------------------------------ szögek, alapok
def norm(a):
    return a % PI2


def kis(a):
    """Szögkülönbség a (-π, π] tartományba."""
    return (a + math.pi) % PI2 - math.pi


def szog_ir(a, egys="DMS", mp=0):
    """Szög szöveggé: DMS → ddd-mm-ss, GON → ggg.cccc, DEG → fok tizedesekkel."""
    if a is None:
        return ""
    if egys == "GON":
        return f"{norm(a) * 200 / math.pi:.4f}"
    if egys == "DEG":
        return f"{math.degrees(norm(a)):.5f}"
    s = round(math.degrees(norm(a)) * 3600, mp)
    if s >= 360 * 3600:
        s -= 360 * 3600
    d, s = divmod(s, 3600)
    m, s = divmod(s, 60)
    return f"{int(d)}-{int(m):02d}-{s:0{3 + mp if mp else 2}.{mp}f}"


def szog_olvas(s, egys="DMS"):
    """Szöveg → radián. DMS: ddd-mm-ss vagy ddd.mmss; GON: tizedes gon; DEG: tizedes fok."""
    s = str(s).strip().replace(",", ".")
    if not s:
        return None
    if egys == "GON":
        return float(s) * math.pi / 200
    if egys == "DEG":
        return math.radians(float(s))
    r = re.split(r"[-°'\" :]+", s.strip("-"))
    r = [x for x in r if x]
    if len(r) >= 2:
        d, m = float(r[0]), float(r[1])
        sec = float(r[2]) if len(r) > 2 else 0.0
    else:                                   # ddd.mmss alak
        x = float(r[0]) + 1e-9
        d = int(x); m = int((x - d) * 100); sec = ((x - d) * 100 - m) * 100
    return math.radians(d + m / 60 + sec / 3600) * (-1 if s.startswith("-") else 1)


def irsz(A, B):
    """Irányszög A-ból B-re."""
    return norm(math.atan2(B["E"] - A["E"], B["N"] - A["N"]))


def tav(A, B):
    return math.hypot(B["E"] - A["E"], B["N"] - A["N"])


def megold(Nm, b):
    """Lineáris egyenletrendszer Gauss-eliminációval, részleges főelem-kiválasztással. b lehet vektorok listája is."""
    n = len(Nm)
    tobb = bool(b) and isinstance(b[0], (list, tuple))
    M = [list(Nm[i]) + (list(b[i]) if tobb else [b[i]]) for i in range(n)]
    for k in range(n):
        p = max(range(k, n), key=lambda i: abs(M[i][k]))
        if abs(M[p][k]) < 1e-13:
            raise Hiba("Az egyenletrendszer szinguláris – kevés vagy rossz elrendezésű adat.")
        M[k], M[p] = M[p], M[k]
        piv = M[k][k]
        for i in range(k + 1, n):
            f = M[i][k] / piv
            if f:
                Mi, Mk = M[i], M[k]
                for j in range(k, len(Mi)):
                    Mi[j] -= f * Mk[j]
    m = len(M[0]) - n
    X = [[0.0] * m for _ in range(n)]
    for c in range(m):
        for i in range(n - 1, -1, -1):
            s = M[i][n + c] - sum(M[i][j] * X[j][c] for j in range(i + 1, n))
            X[i][c] = s / M[i][i]
    return X if tobb else [r[0] for r in X]


def inverz(Nm):
    n = len(Nm)
    return megold(Nm, [[1.0 if i == j else 0.0 for j in range(n)] for i in range(n)])


def lkn(A, l, p=None):
    """Legkisebb négyzetek: min Σ p·(A·x − l)². Vissza: x, javítások v = A·x − l, Qxx."""
    n, u = len(A), len(A[0])
    p = p or [1.0] * n
    Nm = [[0.0] * u for _ in range(u)]
    b = [0.0] * u
    for r in range(n):
        Ar, pr, lr = A[r], p[r], l[r]
        nz = [(j, Ar[j]) for j in range(u) if Ar[j]]
        for j, aj in nz:
            b[j] += pr * aj * lr
            Nj = Nm[j]
            for k, ak in nz:
                Nj[k] += pr * aj * ak
    Q = inverz(Nm)
    x = [sum(Q[i][j] * b[j] for j in range(u)) for i in range(u)]
    v = [sum(A[r][j] * x[j] for j in range(u)) - l[r] for r in range(n)]
    return x, v, Q


# ------------------------------------------------------------------ adatállomány
class Adat:
    def __init__(self, nev="új"):
        self.nev, self.utvonal = nev, None
        self.coo, self.allasok, self.par = {}, [], {}

    def pont(self, pid, elozetes=True):
        """A pont, ha van vízszintes koordinátája (elozetes=False: csak végleges)."""
        c = self.coo.get(str(pid))
        if c and c.get("E") is not None and c.get("N") is not None and (elozetes or not c.get("elozetes")):
            return c
        return None

    def kell(self, pid):
        c = self.pont(pid)
        if not c:
            raise Hiba(f"A(z) {pid} pontnak nincs vízszintes koordinátája.")
        return c

    def beallit(self, pid, E=None, N=None, Z=None, kod=None, elozetes=False):
        c = self.coo.setdefault(str(pid), {})
        if E is not None:
            c["E"], c["N"] = E, N
            c["elozetes"] = elozetes
        if Z is not None:
            c["Z"] = Z
        if kod is not None:
            c["kod"] = kod
        return c

    def uj_allas(self, pid, ih=None):
        a = {"id": str(pid), "ih": ih, "mer": []}
        self.allasok.append(a)
        return a

    def pontok(self):
        s = set(self.coo)
        for a in self.allasok:
            s.add(a["id"])
            s.update(m["id"] for m in a["mer"])
        return sorted(s, key=rendez_kulcs)

    def allas_keres(self, pid, cel=None):
        """Álláspont-rekordok a pid ponton (ha cel adott: amelyikben van irány a célra)."""
        return [a for a in self.allasok if a["id"] == str(pid)
                and (cel is None or any(m["id"] == str(cel) for m in a["mer"]))]

    def statisztika(self):
        allt = {a["id"] for a in self.allasok}
        ism = [p for p in self.pontok() if self.pont(p)]
        return {"pontok": len(self.pontok()), "ismert": len(ism), "ismeretlen": len(self.pontok()) - len(ism),
                "magassag": sum(1 for c in self.coo.values() if c.get("Z") is not None),
                "allaspontok": len(allt), "ismert_allaspont": sum(1 for a in allt if self.pont(a)),
                "allas_rekord": len(self.allasok), "tajekozott": sum(1 for a in self.allasok if a.get("ori") is not None),
                "meresek": sum(len(a["mer"]) for a in self.allasok)}


def rendez_kulcs(s):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", str(s))]


def vtav(m, P=None):
    """A mérés vízszintes távolsága (redukciókkal), vagy None."""
    d = m.get("vt")
    if d is None and m.get("ft") is not None:
        d = m["ft"] * math.sin(m["v"]) if m.get("v") is not None else m["ft"]
    if d is None:
        return None
    if P:
        if P.atl_mag:
            d *= R_FOLD / (R_FOLD + P.atl_mag)
        if P.vet_red:
            d *= 1 + P.vet_red * 1e-6
    return d


def magkul(a, m, P=None, ad=None):
    """Magasságkülönbség álláspont → célpont (műszer- és jelmagassággal), vagy None.
    Ha csak zenitszög van (távolság nélkül) és ad adott, a távolságot a koordinátákból veszi."""
    if m.get("szint") is not None:
        return m["szint"]
    if m.get("dm") is not None:
        return m["dm"] + (a.get("ih") or 0.0) - (m.get("jm") or 0.0)
    if m.get("v") is None:
        return None
    if m.get("ft") is not None:
        dh, d = m["ft"] * math.cos(m["v"]), m["ft"] * math.sin(m["v"])
    elif m.get("vt") is not None:
        d = m["vt"]; dh = d / math.tan(m["v"])
    elif ad is not None and ad.pont(a["id"]) and ad.pont(m["id"]):
        d = tav(ad.coo[a["id"]], ad.coo[m["id"]]); dh = d / math.tan(m["v"])
    else:
        return None
    if P is not None and P.refrakcio and d > 400:
        dh += (1 - 0.13) * d * d / (2 * R_FOLD)
    return dh + (a.get("ih") or 0.0) - (m.get("jm") or 0.0)


# ------------------------------------------------------------------ jegyzőkönyv-szöveg
class Jk:
    """Számítási jegyzőkönyv gyűjtése."""
    def __init__(self, P=None):
        self.P, self.sorok = P or Param(), []

    def __call__(self, *s):
        self.sorok.append(" ".join(str(x) for x in s))

    def cim(self, s):
        self.sorok += ["", s, "-" * max(20, len(s))]

    def k(self, x, w=12):
        return "" .rjust(w) if x is None else f"{x:{w}.{self.P.tizedes}f}"

    def sz(self, a, mp=0):
        return szog_ir(a, self.P.szog, mp).rjust(12)

    def __str__(self):
        return "\n".join(self.sorok)


# ------------------------------------------------------------------ tájékozás, poláris pont
def tajekozas(ad, a, jk=None, elozetes=False):
    """Álláspont tájékozása az ismert pontokra menő irányokból (súly: távolság). Beírja az a['ori'] értéket."""
    S = ad.pont(a["id"], elozetes)
    if not S:
        raise Hiba(f"A(z) {a['id']} álláspontnak nincs koordinátája.")
    sor = []
    for m in a["mer"]:
        T = ad.pont(m["id"], elozetes)
        if m.get("hz") is None or not T or m["id"] == a["id"] or T.get("reszlet"):
            continue                                   # a számított részletpontok nem tájékozó irányok
        d = tav(S, T)
        if d < 1e-4:
            continue
        de = irsz(S, T)
        sor.append((m["id"], de, m["hz"], norm(de - m["hz"]), d))
    if not sor:
        raise Hiba(f"A(z) {a['id']} állásponton nincs irány ismert pontra – nem tájékozható.")
    z0 = sor[0][3]
    zk = norm(z0 + sum(kis(s[3] - z0) * s[4] for s in sor) / sum(s[4] for s in sor))
    a["ori"] = zk
    if jk:
        jk.cim(f"Végleges tájékozás [{a['id']}]" if not elozetes else f"Előzetes tájékozás [{a['id']}]")
        jk("  Irányzott      Irányszög    Irányérték   Táj. szög    Távolság    e\"     E(m)")
        for pid, de, hz, z, d in sor:
            e = kis(z - zk)
            jk(f"  {pid:<10}{jk.sz(de)} {jk.sz(hz)} {jk.sz(z)} {jk.k(d)} {e * RO:6.0f} {e * d:8.3f}")
        jk(f"  Zk[{a['id']}] = {jk.sz(zk).strip()}   (középtájékozási szög, {len(sor)} irányból)")
    return zk


def tajekozas_mind(ad, jk=None, elozetes=False):
    """Minden tájékozható álláspont tájékozása. Vissza: a tájékozott rekordok száma."""
    n = 0
    for a in ad.allasok:
        try:
            tajekozas(ad, a, jk, elozetes)
            n += 1
        except Hiba:
            pass
    return n


def polaris(ad, a, m, P=None):
    """Poláris pont: (E, N, Z) – Z None, ha nem számítható. Az álláspontnak tájékozottnak kell lennie."""
    S = ad.kell(a["id"])
    if a.get("ori") is None:
        raise Hiba(f"A(z) {a['id']} álláspont nincs tájékozva.")
    d = vtav(m, P)
    if d is None or m.get("hz") is None:
        raise Hiba(f"A(z) {m['id']} pontra nincs irány vagy távolság.")
    de = a["ori"] + m["hz"]
    dh = magkul(a, m, P, ad)
    Z = S["Z"] + dh if S.get("Z") is not None and dh is not None else None
    return S["E"] + d * math.sin(de), S["N"] + d * math.cos(de), Z


def reszletpontok(ad, P=None, jk=None, mind=False):
    """Poláris (részlet)pontok számítása minden tájékozott álláspontról. mind=False: csak a koordináta nélküliek.
    Több meghatározás esetén átlag. Vissza: a számított pontok száma."""
    tajekozas_mind(ad)
    gy = {}
    allaspont = {a["id"] for a in ad.allasok}
    for a in ad.allasok:
        if a.get("ori") is None or not ad.pont(a["id"]):
            continue
        for m in a["mer"]:
            c = ad.coo.get(m["id"])
            van = ad.pont(m["id"], False)
            # meglévő (adott vagy korábban máshogy számított) pontot nem írunk felül; „mind” esetén csak a korábban
            # is részletpontként számítottakat számoljuk újra
            if van and not (mind and c.get("reszlet") and m["id"] not in allaspont):
                if c.get("Z") is None:                     # csak a magasság hiányzik
                    try:
                        z = polaris(ad, a, m, P)[2]
                        if z is not None:
                            gy.setdefault(m["id"], []).append((None, None, z))
                    except Hiba:
                        pass
                continue
            try:
                gy.setdefault(m["id"], []).append((*polaris(ad, a, m, P), a["id"]))
            except Hiba:
                pass
    if jk and gy:
        jk.cim("Polárisan bemért pont(ok) számítása")
        jk("  Pontszám             Y            X            M   meghat.")
    for pid, l in gy.items():
        vz = [x for x in l if x[0] is not None]
        zs = [x[2] for x in l if x[2] is not None]
        E = sum(x[0] for x in vz) / len(vz) if vz else None
        N = sum(x[1] for x in vz) / len(vz) if vz else None
        Z = sum(zs) / len(zs) if zs else None
        ad.beallit(pid, E, N, Z)
        if pid not in allaspont and vz:
            ad.coo[pid]["reszlet"] = True              # számított részletpont: nem vesz részt tájékozásban, kiegyenlítésben
            if len(vz) > 1:                            # többször mért részletpont: a meghatározások a kimutatáshoz
                ad.coo[pid]["tobb"] = [(x[3], x[0], x[1], x[2]) for x in vz]
            else:
                ad.coo[pid].pop("tobb", None)
        if jk:
            c = ad.coo[pid]
            jk(f"  {pid:<12}{jk.k(c.get('E'))} {jk.k(c.get('N'))} {jk.k(c.get('Z'))}   {len(l)}")
    return len(gy)


# ------------------------------------------------------------------ metszések
def elometszes(A, dA, B, dB):
    """Előmetszés két ismert pontból, irányszögekkel."""
    s = math.sin(dA - dB)
    if abs(s) < 1e-9:
        raise Hiba("A két irány párhuzamos – nincs metszéspont.")
    t = ((B["E"] - A["E"]) * math.cos(dB) - (B["N"] - A["N"]) * math.sin(dB)) / s
    return A["E"] + t * math.sin(dA), A["N"] + t * math.cos(dA)


def hatrametszes(A, B, C, la, lb, lc):
    """Hátrametszés három ismert pontra mért irányértékből (Tienstra, irányított szögekkel)."""
    def ctg(x):
        s = math.sin(x)
        if abs(s) < 1e-10:
            raise Hiba("A hátrametszés határozatlan (a pontok egy egyenesen vagy a veszélyes körön vannak).")
        return math.cos(x) / s
    szA, szB, szC = irsz(A, C) - irsz(A, B), irsz(B, A) - irsz(B, C), irsz(C, B) - irsz(C, A)
    al, be, ga = lc - lb, la - lc, lb - la            # P-ből látott szögek: BPC, CPA, APB
    nev = [ctg(szA) - ctg(al), ctg(szB) - ctg(be), ctg(szC) - ctg(ga)]
    if any(abs(x) < 1e-10 for x in nev):
        raise Hiba("A hátrametszés határozatlan (veszélyes kör).")
    k = [1 / x for x in nev]
    s = sum(k)
    if abs(s) < 1e-12:
        raise Hiba("A hátrametszés határozatlan (veszélyes kör).")
    E = (k[0] * A["E"] + k[1] * B["E"] + k[2] * C["E"]) / s
    N = (k[0] * A["N"] + k[1] * B["N"] + k[2] * C["N"]) / s
    Pt = {"E": E, "N": N}
    for X, Y, lx, ly in ((A, B, la, lb), (B, C, lb, lc)):          # ellenőrzés: a számított szögek egyeznek-e
        if abs(kis((irsz(Pt, Y) - irsz(Pt, X)) - (ly - lx))) > 1e-6:
            raise Hiba("A hátrametszés nem adott egyértelmű megoldást (veszélyes kör közelében).")
    return E, N


def ivmetszes(A, tA, B, tB):
    """Ívmetszés: két megoldás [(E,N) az A→B iránytól balra, (E,N) jobbra]."""
    d = tav(A, B)
    if d < 1e-6 or d > tA + tB or d < abs(tA - tB):
        raise Hiba("A két távolság nem metszi egymást.")
    x = (tA * tA - tB * tB + d * d) / (2 * d)
    h = math.sqrt(max(0.0, tA * tA - x * x))
    ue, un = (B["E"] - A["E"]) / d, (B["N"] - A["N"]) / d
    pe, pn = A["E"] + x * ue, A["N"] + x * un
    return [(pe - h * un, pn + h * ue), (pe + h * un, pn - h * ue)]


def szabad_allaspont(ad, a, P=None):
    """Szabad álláspont: legalább két ismert pontra mért irány+távolságból (hasonlósági illesztés, méretarány nélkül).
    Vissza: (E, N, tájékozási szög, maradék ellentmondások listája)."""
    hely, cel = [], []
    for m in a["mer"]:
        T, d = ad.pont(m["id"]), vtav(m, P)
        if T and d is not None and m.get("hz") is not None:
            hely.append((d * math.sin(m["hz"]), d * math.cos(m["hz"])))
            cel.append((T["E"], T["N"]))
    if len(hely) < 2:
        raise Hiba("Szabad állásponthoz legalább két ismert pontra kell irány és távolság.")
    tr = transzformacio(hely, cel, "3")
    E, N = tr["fv"](0.0, 0.0)
    return E, N, norm(tr["forgatas"]), tr["hibak"]


def magassag_szamitas(ad, pid, P=None, jk=None):
    """Pont magassága trigonometriai/szintezett magasságkülönbségekből, súlyozott középpel (súly 1/t²)."""
    pid, l = str(pid), []
    for a in ad.allasok:
        for m in a["mer"]:
            dh = magkul(a, m, P, ad)
            if dh is None:
                continue
            d = vtav(m, P)
            if d is None and ad.pont(a["id"]) and ad.pont(m["id"]):
                d = tav(ad.coo[a["id"]], ad.coo[m["id"]])          # csak zenitszög: a távolság a koordinátákból
            d = d or 100.0
            if a["id"] == pid and (ad.coo.get(m["id"]) or {}).get("Z") is not None:
                l.append((m["id"], ad.coo[m["id"]]["Z"] - dh, d))
            elif m["id"] == pid and (ad.coo.get(a["id"]) or {}).get("Z") is not None:
                l.append((a["id"], ad.coo[a["id"]]["Z"] + dh, d))
    if not l:
        raise Hiba(f"A(z) {pid} pont magasságához nincs mérés ismert magasságú pontról/pontra.")
    s = sum(1 / max(d, 1) ** 2 for _, _, d in l)
    Z = sum(z / max(d, 1) ** 2 for _, z, d in l) / s
    if jk:
        jk.cim(f"Magasság számítása súlyozott középpel [{pid}]")
        jk("  Ismert pont      Távolság     Magasság   eltérés")
        for q, z, d in l:
            jk(f"  {q:<12}{jk.k(d)} {jk.k(z)} {z - Z:9.3f}")
        jk(f"  Súlyozott közép: {Z:.{jk.P.tizedes}f}")
        _refr_megj(jk, P, max(d for _, _, d in l))
    return Z


def _refr_megj(jk, P, leghosszabb):
    """Figyelmeztetés, ha hosszú irányzásból számolunk magasságot a földgörbület–refrakció javítás nélkül."""
    if leghosszabb > 400 and not (P and P.refrakcio):
        jk(f"  Megjegyzés: {leghosszabb:.0f} m-es irányzás is van, a földgörbület és refrakció javítása ki van kapcsolva "
           f"(ekkora távolságon kb. {(1 - 0.13) * leghosszabb ** 2 / (2 * R_FOLD) * 1000:.0f} mm). "
           "Bekapcsolás: Fájl → Számítási paraméterek.")


# ------------------------------------------------------------------ előzetes koordináták
def elozetes_koordinatak(ad, P=None, jk=None):
    """Előzetes koordináták iteratív számítása (tájékozás → poláris pont → szabad álláspont → metszések).
    Vissza: az új (előzetes) pontok listája."""
    uj = []
    for _ in range(50):
        valt = False
        for a in ad.allasok:
            if ad.pont(a["id"]):
                try:
                    tajekozas(ad, a, elozetes=True)
                except Hiba:
                    continue
                for m in a["mer"]:
                    if not ad.pont(m["id"]):
                        try:
                            E, N, Z = polaris(ad, a, m, P)
                        except Hiba:
                            continue
                        ad.beallit(m["id"], E, N, Z if (ad.coo.get(m["id"]) or {}).get("Z") is None else None, elozetes=True)
                        uj.append(m["id"]); valt = True
            else:
                ism = [m for m in a["mer"] if ad.pont(m["id"]) and m.get("hz") is not None]
                try:
                    if sum(1 for m in ism if vtav(m, P) is not None) >= 2:
                        E, N, _, _ = szabad_allaspont(ad, a, P)
                    elif len(ism) >= 3:
                        E, N = hatrametszes(ad.pont(ism[0]["id"]), ad.pont(ism[1]["id"]), ad.pont(ism[2]["id"]),
                                            ism[0]["hz"], ism[1]["hz"], ism[2]["hz"])
                    else:
                        continue
                except Hiba:
                    continue
                ad.beallit(a["id"], E, N, elozetes=True)
                uj.append(a["id"]); valt = True
        # előmetszés: két tájékozott ismert álláspontról irányzott, távolság nélküli pont
        ir = {}
        for a in ad.allasok:
            if a.get("ori") is not None and ad.pont(a["id"]):
                for m in a["mer"]:
                    if not ad.pont(m["id"]) and m.get("hz") is not None:
                        ir.setdefault(m["id"], []).append((ad.pont(a["id"]), a["ori"] + m["hz"]))
        for pid, l in ir.items():
            for i in range(len(l)):
                for j in range(i + 1, len(l)):
                    if abs(math.sin(l[i][1] - l[j][1])) > 0.15 and not ad.pont(pid):
                        E, N = elometszes(l[i][0], l[i][1], l[j][0], l[j][1])
                        ad.beallit(pid, E, N, elozetes=True)
                        uj.append(pid); valt = True
        # magasságok továbbvitele
        for a in ad.allasok:
            za = (ad.coo.get(a["id"]) or {}).get("Z")
            for m in a["mer"]:
                dh, zm = magkul(a, m, P, ad), (ad.coo.get(m["id"]) or {}).get("Z")
                if dh is None:
                    continue
                if za is not None and zm is None and ad.coo.get(m["id"]) is not None:
                    ad.coo[m["id"]]["Z"] = za + dh; valt = True
                elif za is None and zm is not None and ad.coo.get(a["id"]) is not None:
                    ad.coo[a["id"]]["Z"] = za = zm - dh; valt = True
        if not valt:
            break
    uj = sorted(set(uj), key=rendez_kulcs)
    if jk:
        jk.cim("Előzetes koordináták")
        for pid in uj:
            c = ad.coo[pid]
            jk(f"  {pid:<12}{jk.k(c.get('E'))} {jk.k(c.get('N'))} {jk.k(c.get('Z'))}")
        jk(f"  {len(uj)} pont kapott előzetes koordinátát.")
    return uj


# ------------------------------------------------------------------ sokszögelés
def _irany(ad, honnan, hova):
    for a in ad.allas_keres(honnan, hova):
        for m in a["mer"]:
            if m["id"] == str(hova) and m.get("hz") is not None:
                return a, m
    raise Hiba(f"Nincs irányérték a(z) {honnan} pontról a(z) {hova} pontra.")


def _kozeptav(ad, p, q, P=None):
    l = []
    for x, y in ((p, q), (q, p)):
        for a in ad.allas_keres(x, y):
            l += [vtav(m, P) for m in a["mer"] if m["id"] == str(y) and vtav(m, P) is not None]
    if not l:
        raise Hiba(f"Nincs mért távolság a(z) {p} – {q} oldalon.")
    return sum(l) / len(l)


def sokszogvonal(ad, pontok, P=None, jk=None, tarol=True):
    """Sokszögvonal számítása a pontok sorrendjében. A típust az adatokból állapítja meg:
    mindkét végén tájékozott, egyik végén tájékozott (csatlakozó), beillesztett, szabad, zárt (hurok).
    Vissza: dict (típus, koordináták, záróhibák)."""
    p = [str(x) for x in pontok]
    n = len(p)
    if n < 2:
        raise Hiba("A sokszögvonalhoz legalább két pont kell.")
    hurok = n > 3 and p[0] == p[-1]
    K = ad.kell(p[0])
    V = ad.pont(p[-1], False) if not hurok else K
    t = [_kozeptav(ad, p[i], p[i + 1], P) for i in range(n - 1)]
    beta = [None] * n
    for i in range(1, n - 1):
        beta[i] = norm(_irany(ad, p[i], p[i + 1])[1]["hz"] - _irany(ad, p[i], p[i - 1])[1]["hz"])

    def taj(pid, szomszed):
        try:
            a, m = _irany(ad, pid, szomszed)
            return tajekozas(ad, a) + m["hz"]
        except Hiba:
            return None
    d0 = taj(p[0], p[1])
    dv = None
    if hurok:
        if d0 is None:                              # tájékozás nélküli hurok: helyi tájékozás (az első irány = 0)
            d0, tipus = _irany(ad, p[0], p[1])[1]["hz"], "zárt (hurok), helyi tájékozással"
        else:
            tipus = "zárt (hurok)"
    elif V:
        dv = taj(p[-1], p[-2])                      # a végponton a visszairány tájékozott irányszöge
        tipus = ("mindkét végén tájékozott" if d0 is not None and dv is not None else
                 "egyik végén tájékozott (csatlakozó)" if d0 is not None else "beillesztett")
    else:
        if d0 is None:
            raise Hiba("A szabad sokszögvonal kezdőpontja nem tájékozható.")
        tipus = "szabad"
    beill = d0 is None
    de = [0.0 if beill else d0]
    for i in range(1, n - 1):
        de.append(norm(de[-1] + beta[i] - math.pi))
    szog_zaro = None
    if hurok:
        b0 = norm(_irany(ad, p[0], p[1])[1]["hz"] - _irany(ad, p[0], p[-2])[1]["hz"])
        szog_zaro = kis(de[0] - (de[-1] + math.pi + b0))
        k = n - 1
        de = [norm(de[i] + i * szog_zaro / k) for i in range(n - 1)]
    elif dv is not None and not beill:
        szog_zaro = kis(dv - (de[-1] + math.pi))
        de = [norm(de[i] + (i + 1) * szog_zaro / n) for i in range(n - 1)]
    dE = [t[i] * math.sin(de[i]) for i in range(n - 1)]
    dN = [t[i] * math.cos(de[i]) for i in range(n - 1)]
    T = sum(t)
    er = {"tipus": tipus, "hossz": T, "szog_zaro": szog_zaro, "meretarany": None}
    if beill:                                       # beillesztés: forgatás + méretarány a két végpontra
        LE, LN = sum(dE), sum(dN)
        DE, DN = V["E"] - K["E"], V["N"] - K["N"]
        L, D = math.hypot(LE, LN), math.hypot(DE, DN)
        if L < 1e-6:
            raise Hiba("A beillesztett sokszögvonal kezdő- és végpontja egybeesik.")
        f, mk = math.atan2(DE, DN) - math.atan2(LE, LN), D / L
        de = [norm(x + f) for x in de]
        dE = [mk * t[i] * math.sin(de[i]) for i in range(n - 1)]
        dN = [mk * t[i] * math.cos(de[i]) for i in range(n - 1)]
        er.update(meretarany=mk, hossz_zaro=D - L, zE=0.0, zN=0.0, vonalas=abs(D - L))
    elif V:
        zE, zN = V["E"] - K["E"] - sum(dE), V["N"] - K["N"] - sum(dN)
        dE = [dE[i] + zE * t[i] / T for i in range(n - 1)]
        dN = [dN[i] + zN * t[i] / T for i in range(n - 1)]
        er.update(zE=zE, zN=zN, vonalas=math.hypot(zE, zN))
    koord = [(K["E"], K["N"])]
    for i in range(n - 1):
        koord.append((koord[-1][0] + dE[i], koord[-1][1] + dN[i]))
    er["koord"] = dict(zip(p, koord)) if not hurok else dict(zip(p[:-1], koord[:-1]))
    if tarol:
        for i in range(1, n - 1 if V else n):
            if not ad.pont(p[i], False):
                ad.beallit(p[i], *koord[i])
    if jk:
        jk.cim({"mindkét végén tájékozott": "Kétszeresen tájékozott sokszögvonal számítása",
                "egyik végén tájékozott (csatlakozó)": "Egyszeresen tájékozott sokszögvonal számítása",
                "beillesztett": "Beillesztett sokszögvonal számítása", "szabad": "Szabad sokszögvonal számítása"}
               .get(tipus, f"Zárt sokszögvonal számítása{' (helyi tájékozással)' if 'helyi' in tipus else ''}")
               + f" [{p[0]} – {p[-1]}]")
        jk("  Pont          Törésszög     Irányszög     Távolság            E            N")
        for i in range(n):
            jk(f"  {p[i]:<10}{jk.sz(beta[i]) if beta[i] is not None else ' ' * 12} "
               f"{jk.sz(de[i]) if i < n - 1 else ' ' * 12} {jk.k(t[i]) if i < n - 1 else ' ' * 12} "
               f"{jk.k(koord[i][0])} {jk.k(koord[i][1])}")
        jk(f"  Hossz: {T:.3f} m, oldalak száma: {n - 1}")
        if szog_zaro is not None:
            jk(f"  Szögzáróhiba: {szog_zaro * RO:+.0f}\"  (törésszögenként {szog_zaro * RO / (n - 1 if hurok else n):+.1f}\")")
        if er.get("meretarany"):
            jk(f"  Beillesztés méretaránya: {er['meretarany']:.6f}, hosszeltérés: {er['hossz_zaro']:+.3f} m")
        elif "vonalas" in er:
            jk(f"  Koordináta-záróhiba: dE = {er['zE']:+.3f}, dN = {er['zN']:+.3f}, vonalas = {er['vonalas']:.3f} m"
               + (f"  (1:{T / er['vonalas']:.0f})" if er["vonalas"] > 1e-6 else ""))
    return er


def sokszog_csomopont(ad, vonalak, P=None, jk=None):
    """Sokszögelési csomópont: legalább 3, ismert pontból induló szabad vonal közös végpontja – a hossz
    reciprokával súlyozott közép, majd a vonalak beillesztése a csomópontra."""
    if len(vonalak) < 3:
        raise Hiba("Csomóponthoz legalább három sokszögvonal kell.")
    cs = str(vonalak[0][-1])
    if any(str(v[-1]) != cs for v in vonalak):
        raise Hiba("Minden vonalnak ugyanabban a csomópontban kell végződnie.")
    er = [sokszogvonal(ad, v, P, tarol=False) for v in vonalak]
    s = sum(1 / e["hossz"] for e in er)
    E = sum(e["koord"][cs][0] / e["hossz"] for e in er) / s
    N = sum(e["koord"][cs][1] / e["hossz"] for e in er) / s
    if jk:
        jk.cim(f"Sokszögelési csomópont – {cs}")
        for v, e in zip(vonalak, er):
            jk(f"  {v[0]:<10} hossz {e['hossz']:9.3f}   E = {e['koord'][cs][0]:.3f}   N = {e['koord'][cs][1]:.3f}")
        jk(f"  Súlyozott közép: E = {E:.3f}, N = {N:.3f}")
    ad.beallit(cs, E, N)
    return [sokszogvonal(ad, v, P, jk) for v in vonalak]


def trig_vonal(ad, pontok, P=None, jk=None, tarol=True):
    """Trigonometriai magassági vonal: oda-vissza magasságkülönbségek közepe, a záróhiba távolságarányos elosztása."""
    p = [str(x) for x in pontok]
    zk = (ad.coo.get(p[0]) or {}).get("Z")
    if zk is None:
        raise Hiba(f"A(z) {p[0]} kezdőpontnak nincs magassága.")
    zv = (ad.coo.get(p[-1]) or {}).get("Z") if not ad.coo.get(p[-1], {}).get("_uj") else None
    dh, t = [], []
    for i in range(len(p) - 1):
        l = []
        for x, y, e in ((p[i], p[i + 1], 1), (p[i + 1], p[i], -1)):
            for a in ad.allas_keres(x, y):
                l += [e * magkul(a, m, P, ad) for m in a["mer"] if m["id"] == y and magkul(a, m, P, ad) is not None]
        if not l:
            raise Hiba(f"Nincs magasságkülönbség a(z) {p[i]} – {p[i + 1]} oldalon.")
        dh.append(sum(l) / len(l))
        try:
            t.append(_kozeptav(ad, p[i], p[i + 1], P))
        except Hiba:
            t.append(100.0)
    T, T2 = sum(t), sum(x * x for x in t)
    zaro = zv - zk - sum(dh) if zv is not None else None
    Z = [zk]
    for i in range(len(dh)):                       # a záróhiba elosztása a távolság négyzetével arányos
        Z.append(Z[-1] + dh[i] + (zaro * t[i] ** 2 / T2 if zaro is not None else 0.0))
    if tarol:
        for i in range(1, len(p) - (1 if zv is not None else 0)):
            ad.beallit(p[i], Z=Z[i])
    if jk:
        jk.cim(f"Magassági sokszögvonal (trigonometriai) [{p[0]} – {p[-1]}]")
        jk("  Pont           Távolság    Mag.kül.     Magasság")
        for i in range(len(p)):
            jk(f"  {p[i]:<10}{jk.k(t[i]) if i < len(t) else ' ' * 12} {jk.k(dh[i]) if i < len(dh) else ' ' * 12} {jk.k(Z[i])}")
        if zaro is not None:
            jk(f"  Magassági záróhiba: {zaro:+.3f} m  ({T:.1f} m hosszon)")
        _refr_megj(jk, P, max(t))
    return {"Z": dict(zip(p, Z)), "zaro": zaro, "hossz": T}


def trig_csomopont(ad, vonalak, P=None, jk=None):
    """Magassági csomópont: legalább 3 szabad trigonometriai vonal közös végpontja, 1/hossz súllyal."""
    if len(vonalak) < 3:
        raise Hiba("Csomóponthoz legalább három vonal kell.")
    cs = str(vonalak[0][-1])
    regi = ad.coo.get(cs, {}).pop("Z", None)
    er = [trig_vonal(ad, v, P, tarol=False) for v in vonalak]
    s = sum(1 / e["hossz"] for e in er)
    Z = sum(e["Z"][cs] / e["hossz"] for e in er) / s
    ad.beallit(cs, Z=Z)
    if jk:
        jk.cim(f"Magassági csomópont – {cs}")
        for v, e in zip(vonalak, er):
            jk(f"  {v[0]:<10} hossz {e['hossz']:9.1f}   Z = {e['Z'][cs]:.3f}")
        jk(f"  Súlyozott közép: Z = {Z:.3f}" + (f"   (korábbi érték: {regi:.3f})" if regi is not None else ""))
    return [trig_vonal(ad, v, P, jk) for v in vonalak]


# ------------------------------------------------------------------ egyszerű koordinátageometria
def egyenes_metszes(A, B, C, D):
    """Az AB és CD egyenesek metszéspontja."""
    return elometszes(A, irsz(A, B), C, irsz(C, D))


def pont_egyenesen(A, B, tavolsag, meroleges=0.0, mert_hossz=None):
    """Pont az AB egyenesen az A-tól mért távolságra (és merőlegesen jobbra +). mert_hossz: az AB mért hossza → méretarány."""
    d = tav(A, B)
    if d < 1e-9:
        raise Hiba("A két pont egybeesik.")
    k = d / mert_hossz if mert_hossz else 1.0
    ue, un = (B["E"] - A["E"]) / d, (B["N"] - A["N"]) / d
    return A["E"] + k * (tavolsag * ue + meroleges * un), A["N"] + k * (tavolsag * un - meroleges * ue)


def hossz(pontlista):
    """Törtvonal hossza: (szakaszhosszak, összeg). pontlista: koordináta-dictek."""
    l = [tav(pontlista[i], pontlista[i + 1]) for i in range(len(pontlista) - 1)]
    return l, sum(l)


def terulet(pontlista):
    """Sokszög területe (Gauss-képlet) és kerülete."""
    n = len(pontlista)
    if n < 3:
        raise Hiba("A területhez legalább három pont kell.")
    T = sum(pontlista[i]["E"] * (pontlista[(i + 1) % n]["N"] - pontlista[i - 1]["N"]) for i in range(n)) / 2
    K = sum(tav(pontlista[i], pontlista[(i + 1) % n]) for i in range(n))
    return abs(T), K


def kituzes_polaris(ad, allas, tajekozo, pontok):
    """Poláris kitűzési adatok: [(pont, irányszög, a tájékozó iránytól mért szög, vízszintes távolság, Δmagasság)]."""
    S, T = ad.kell(allas), ad.kell(tajekozo)
    d0, ki = irsz(S, T), []
    for pid in pontok:
        Q = ad.kell(pid)
        dz = Q["Z"] - S["Z"] if Q.get("Z") is not None and S.get("Z") is not None else None
        ki.append((str(pid), irsz(S, Q), norm(irsz(S, Q) - d0), tav(S, Q), dz))
    return ki


def kituzes_derekszogu(ad, kezdo, veg, pontok):
    """Derékszögű kitűzési adatok az alapvonalra: [(pont, abszcissza, ordináta (jobbra +))]."""
    A, B = ad.kell(kezdo), ad.kell(veg)
    d = tav(A, B)
    if d < 1e-9:
        raise Hiba("Az alapvonal két pontja egybeesik.")
    ue, un = (B["E"] - A["E"]) / d, (B["N"] - A["N"]) / d
    ki = []
    for pid in pontok:
        Q = ad.kell(pid)
        de, dn = Q["E"] - A["E"], Q["N"] - A["N"]
        ki.append((str(pid), de * ue + dn * un, de * un - dn * ue))
    return ki


def ivkituzes(A, S, B, R, atmeneti=None, koz=None, db=None):
    """Ívkitűzés: S a sarokpont (érintők metszéspontja), A az első, B a második érintőn lévő pont, R a sugár.
    atmeneti: a klotoid paramétere (None = tiszta körív). koz / db: részletpontok távolsága vagy száma.
    Vissza: dict főpontokkal és részletpontokkal: {'fo': [(név, E, N)], 'reszlet': [(szelvény, E, N)], ...}."""
    d1, d2 = irsz(A, S), irsz(S, B)
    al = kis(d2 - d1)                       # a középponti (irányváltozási) szög, + = jobbra
    if abs(al) < 1e-6 or abs(abs(al) - math.pi) < 1e-6:
        raise Hiba("Az érintők párhuzamosak – nincs ív.")
    j, a = (1 if al > 0 else -1), abs(al)
    L = atmeneti ** 2 / R if atmeneti else 0.0
    tau = L / (2 * R)
    if a - 2 * tau < -1e-9:
        raise Hiba("Az átmeneti ívek túl hosszúak ehhez a sarokszöghöz.")

    def klot(l):                            # a klotoid pontja az érintő irányú (x) és merőleges (y) tengelyen
        if not atmeneti:
            return 0.0, 0.0
        A2 = atmeneti ** 2
        return (l - l ** 5 / (40 * A2 ** 2) + l ** 9 / (3456 * A2 ** 4),
                l ** 3 / (6 * A2) - l ** 7 / (336 * A2 ** 3) + l ** 11 / (42240 * A2 ** 5))
    xL, yL = klot(L)
    dR, x0 = yL - R * (1 - math.cos(tau)), xL - R * math.sin(tau)
    T = (R + dR) * math.tan(a / 2) + x0
    iv = R * (a - 2 * tau)                  # a körív hossza
    ossz = iv + 2 * L

    def hely(s):                            # az ív s szelvényű pontja (az átmeneti ív elejétől)
        if s <= L:
            x, y = klot(s)
        elif s <= L + iv:
            f = tau + (s - L) / R
            x, y = x0 + R * math.sin(f), dR + R * (1 - math.cos(f))
        else:                               # a második átmeneti ív: tükrözve a végpontból visszafelé
            x, y = klot(ossz - s)
            ve, vn = S["E"] + T * math.sin(d2), S["N"] + T * math.cos(d2)
            return ve - x * math.sin(d2) + j * y * math.cos(d2), vn - x * math.cos(d2) - j * y * math.sin(d2)
        ke, kn = S["E"] - T * math.sin(d1), S["N"] - T * math.cos(d1)
        return ke + x * math.sin(d1) + j * y * math.cos(d1), kn + x * math.cos(d1) - j * y * math.sin(d1)
    fo = [("ÁE" if atmeneti else "IE", *hely(0.0))]
    if atmeneti:
        fo.append(("ÁV=IE", *hely(L)))
    fo.append(("IK", *hely(ossz / 2)))
    if atmeneti:
        fo.append(("IV=ÁV", *hely(L + iv)))
    fo.append(("ÁE'" if atmeneti else "IV", *hely(ossz)))
    if db:
        koz = ossz / (db + 1)
    reszlet = []
    if koz and koz > 0:
        s = koz
        while s < ossz - 1e-6:
            reszlet.append((s, *hely(s)))
            s += koz
    kp = (S["E"] + (R + dR) / math.cos(a / 2) * math.sin(d1 + j * (math.pi / 2 + a / 2)),
          S["N"] + (R + dR) / math.cos(a / 2) * math.cos(d1 + j * (math.pi / 2 + a / 2)))
    return {"fo": fo, "reszlet": reszlet, "alfa": al, "erinto": T, "ivhossz": iv, "atm_hossz": L, "teljes": ossz,
            "kozeppont": kp, "kulso": (R + dR) / math.cos(a / 2) - R}


# ------------------------------------------------------------------ transzformációk
def transzformacio(forras, cel, tipus="4"):
    """Síkbeli transzformáció közös pontokból, legkisebb négyzetekkel.
    tipus: '4' Helmert (eltolás, forgatás, méretarány), '3' (méretarány nélkül), 'affin', 'poli2', 'poli3'.
    forras, cel: [(E, N)]. Vissza: dict – 'fv'(E,N)→(E',N'), 'hibak' [(dE,dN,d)], 'kozephiba', paraméterek."""
    n = len(forras)
    kell = {"4": 2, "3": 2, "affin": 3, "poli2": 6, "poli3": 10}[tipus]
    if n < kell or n != len(cel):
        raise Hiba(f"Ehhez a transzformációhoz legalább {kell} közös pont kell (van: {n}).")
    se, sn = sum(p[0] for p in forras) / n, sum(p[1] for p in forras) / n
    te, tn = sum(p[0] for p in cel) / n, sum(p[1] for p in cel) / n
    x = [(p[0] - se, p[1] - sn) for p in forras]
    y = [(p[0] - te, p[1] - tn) for p in cel]
    er = {"tipus": tipus, "sulypont": (se, sn)}
    if tipus in ("4", "3"):
        sxx = sum(a * a + b * b for a, b in x)
        if sxx < 1e-12:
            raise Hiba("A közös pontok egybeesnek.")
        ca = sum(x[i][0] * y[i][0] + x[i][1] * y[i][1] for i in range(n))
        cb = sum(x[i][0] * y[i][1] - x[i][1] * y[i][0] for i in range(n))
        if tipus == "4":
            a, b = ca / sxx, cb / sxx
        else:
            h = math.hypot(ca, cb)
            a, b = ca / h, cb / h
        C, D, F, G = a, -b, b, a                         # E' = E0 + C·E + D·N ; N' = N0 + F·E + G·N
        er.update(meretarany=math.hypot(a, b), forgatas=math.atan2(-b, a))
    elif tipus == "affin":
        A = [[p[0], p[1], 1.0] for p in x]
        (C, D, e0), _, _ = lkn(A, [q[0] for q in y])
        (F, G, n0), _, _ = lkn(A, [q[1] for q in y])
        te, tn = te + e0, tn + n0
    if tipus in ("4", "3", "affin"):
        E0, N0 = te - C * se - D * sn, tn - F * se - G * sn
        er["prm"] = (E0, N0, C, D, F, G)
        fv = lambda E, N: (E0 + C * E + D * N, N0 + F * E + G * N)
    else:
        fok = 2 if tipus == "poli2" else 3
        kit = [(i, j) for s in range(fok + 1) for i in range(s, -1, -1) for j in [s - i]]
        A = [[p[0] ** i * p[1] ** j for i, j in kit] for p in x]
        ce, _, _ = lkn(A, [q[0] for q in y])
        cn, _, _ = lkn(A, [q[1] for q in y])
        er["egyutthatok"] = (ce, cn, kit, (te, tn))

        def fv(E, N):
            u, v = E - se, N - sn
            return (te + sum(c * u ** i * v ** j for c, (i, j) in zip(ce, kit)),
                    tn + sum(c * u ** i * v ** j for c, (i, j) in zip(cn, kit)))
    er["fv"] = fv
    hib = []
    for p, q in zip(forras, cel):
        e, nn = fv(*p)
        hib.append((q[0] - e, q[1] - nn, math.hypot(q[0] - e, q[1] - nn)))
    er["hibak"] = hib
    f = 2 * n - {"4": 4, "3": 3, "affin": 6, "poli2": 12, "poli3": 20}[tipus]
    vv = sum(h[0] ** 2 + h[1] ** 2 for h in hib)
    er["kozephiba"] = math.sqrt(vv / n)                       # pontonkénti középhiba (RMS)
    er["m0"] = math.sqrt(vv / f) if f > 0 else 0.0             # a fölös mérések számával számított középhiba
    return er


def prm_fv(prm):
    E0, N0, C, D, F, G = prm
    return lambda E, N: (E0 + C * E + D * N, N0 + F * E + G * N)


def transzformacio_adat(ad, cel_ad, tipus="4", jk=None, alkalmaz=False):
    """A betöltött állomány transzformálása a célállomány rendszerébe a közös pontszámok alapján."""
    kozos = [p for p in ad.pontok() if ad.pont(p) and cel_ad.pont(p)]
    tr = transzformacio([(ad.coo[p]["E"], ad.coo[p]["N"]) for p in kozos],
                        [(cel_ad.coo[p]["E"], cel_ad.coo[p]["N"]) for p in kozos], tipus)
    tr["kozos"] = kozos
    if jk:
        nev = {"4": "Helmert transzformáció", "3": "Hasonlósági transzformáció méretarány nélkül", "affin": "Affin transzformáció",
               "poli2": "Másodfokú polinomos transzformáció", "poli3": "Harmadfokú polinomos transzformáció"}[tipus]
        jk.cim(nev)
        if "prm" in tr:
            E0, N0, C, D, F, G = tr["prm"]
            jk(f"  E' = {E0:.4f} + {C:.9f}·E + {D:.9f}·N")
            jk(f"  N' = {N0:.4f} + {F:.9f}·E + {G:.9f}·N")
        if "meretarany" in tr:
            jk(f"  Méretarány: {tr['meretarany']:.8f}   Forgatás: {jk.sz(norm(tr['forgatas']), 1).strip()}")
        jk("  Pont                dE         dN      lineáris")
        for p, h in zip(kozos, tr["hibak"]):
            jk(f"  {p:<12}{h[0]:10.3f} {h[1]:10.3f} {h[2]:10.3f}")
        jk(f"  Középhiba (pontonként): {tr['kozephiba']:.3f} m,  a fölös mérésekkel: {tr['m0']:.3f} m   ({len(kozos)} közös pont)")
    if alkalmaz:
        for c in ad.coo.values():
            if c.get("E") is not None:
                c["E"], c["N"] = tr["fv"](c["E"], c["N"])
    return tr


def magassagi_transzformacio(ad, cel_ad, jk=None, alkalmaz=False):
    """Magassági eltolás a közös pontokból (átlag)."""
    kozos = [p for p in ad.coo if ad.coo[p].get("Z") is not None and (cel_ad.coo.get(p) or {}).get("Z") is not None]
    if not kozos:
        raise Hiba("Nincs közös, magassággal rendelkező pont.")
    d = [cel_ad.coo[p]["Z"] - ad.coo[p]["Z"] for p in kozos]
    dz = sum(d) / len(d)
    if jk:
        jk.cim("Magassági transzformáció")
        for p, x in zip(kozos, d):
            jk(f"  {p:<12} eltérés {x:9.3f}   maradék {x - dz:8.3f}")
        jk(f"  Eltolás: {dz:+.4f} m   ({len(kozos)} közös pont)")
    if alkalmaz:
        for c in ad.coo.values():
            if c.get("Z") is not None:
                c["Z"] += dz
    return dz


def koordinata_elteresek(ad, masik):
    """Koordináta-különbségek a közös pontokon: [(pont, dE, dN, dZ, vízszintes)]."""
    ki = []
    for p in ad.pontok():
        a, b = ad.coo.get(p), masik.coo.get(p)
        if not a or not b:
            continue
        de = b["E"] - a["E"] if a.get("E") is not None and b.get("E") is not None else None
        dn = b["N"] - a["N"] if de is not None else None
        dz = b["Z"] - a["Z"] if a.get("Z") is not None and b.get("Z") is not None else None
        if de is not None or dz is not None:
            ki.append((p, de, dn, dz, math.hypot(de, dn) if de is not None else None))
    return ki


# ------------------------------------------------------------------ regresszió
def _sajat3(S):
    """3×3 szimmetrikus mátrix sajátértékei és -vektorai (Jacobi-forgatások)."""
    A = [list(r) for r in S]
    V = [[1.0 if i == j else 0.0 for j in range(3)] for i in range(3)]
    for _ in range(60):
        p, q = max(((0, 1), (0, 2), (1, 2)), key=lambda ij: abs(A[ij[0]][ij[1]]))
        if abs(A[p][q]) < 1e-18:
            break
        th = 0.5 * math.atan2(2 * A[p][q], A[q][q] - A[p][p])
        c, s = math.cos(th), math.sin(th)
        for k in range(3):
            A[k][p], A[k][q] = c * A[k][p] - s * A[k][q], s * A[k][p] + c * A[k][q]
        for k in range(3):
            A[p][k], A[q][k] = c * A[p][k] - s * A[q][k], s * A[p][k] + c * A[q][k]
        for k in range(3):
            V[k][p], V[k][q] = c * V[k][p] - s * V[k][q], s * V[k][p] + c * V[k][q]
    return [A[i][i] for i in range(3)], [[V[k][i] for k in range(3)] for i in range(3)]


def regresszio(pontok, fajta, pontok2=None):
    """Kiegyenlítő idomok. pontok: [(név, E, N, Z)]. fajta:
    'egyenes' (merőleges távolságok), 'kor', 'sik' (általános, merőleges távolságok), 'vizszintes_sik',
    'fuggoleges_sik', 'gomb', 'parhuzamos' (két pontcsoport közös irányú egyenese – pontok2 kell).
    Vissza: dict paraméterekkel, 'elteresek' [(név, eltérés)], 'kozephiba', 'szoveg' (jegyzőkönyv-sorok)."""
    n = len(pontok)
    er, sz = {"fajta": fajta}, []

    def sulypont(l):
        return sum(p[1] for p in l) / len(l), sum(p[2] for p in l) / len(l)

    def irany(l, c):
        sxx = sum((p[1] - c[0]) ** 2 for p in l); syy = sum((p[2] - c[1]) ** 2 for p in l)
        sxy = sum((p[1] - c[0]) * (p[2] - c[1]) for p in l)
        return sxx, syy, sxy
    if fajta in ("egyenes", "fuggoleges_sik"):
        if n < 2:
            raise Hiba("Az egyeneshez legalább két pont kell.")
        c = sulypont(pontok)
        sxx, syy, sxy = irany(pontok, c)
        th = 0.5 * math.atan2(2 * sxy, sxx - syy)            # az egyenes iránya az E tengelytől
        ue, un = math.cos(th), math.sin(th)
        er.update(pont=c, iranyszog=norm(math.atan2(ue, un)))
        er["elteresek"] = [(p[0], (p[1] - c[0]) * un - (p[2] - c[1]) * ue) for p in pontok]
        f = n - 2
        sz += [f"  Az egyenes egy pontja: E = {c[0]:.3f}, N = {c[1]:.3f}",
               f"  Irányszög: {szog_ir(er['iranyszog'], 'DMS')}   ({math.degrees(er['iranyszog']):.4f}°)"]
    elif fajta == "parhuzamos":
        if not pontok2 or n < 2 or len(pontok2) < 2:
            raise Hiba("Párhuzamos egyenesekhez mindkét csoportban legalább két pont kell.")
        c1, c2 = sulypont(pontok), sulypont(pontok2)
        a, b = irany(pontok, c1), irany(pontok2, c2)
        th = 0.5 * math.atan2(2 * (a[2] + b[2]), (a[0] + b[0]) - (a[1] + b[1]))
        ue, un = math.cos(th), math.sin(th)
        er.update(pont=c1, pont2=c2, iranyszog=norm(math.atan2(ue, un)),
                  tavolsag=abs((c2[0] - c1[0]) * un - (c2[1] - c1[1]) * ue))
        er["elteresek"] = [(p[0], (p[1] - c1[0]) * un - (p[2] - c1[1]) * ue) for p in pontok] + \
                          [(p[0], (p[1] - c2[0]) * un - (p[2] - c2[1]) * ue) for p in pontok2]
        f = n + len(pontok2) - 3
        sz += [f"  Közös irányszög: {szog_ir(er['iranyszog'], 'DMS')}",
               f"  1. egyenes pontja: E = {c1[0]:.3f}, N = {c1[1]:.3f}",
               f"  2. egyenes pontja: E = {c2[0]:.3f}, N = {c2[1]:.3f}",
               f"  A két egyenes távolsága: {er['tavolsag']:.3f} m"]
    elif fajta == "kor":
        if n < 3:
            raise Hiba("A körhöz legalább három pont kell.")
        c = sulypont(pontok)
        A = [[p[1] - c[0], p[2] - c[1], 1.0] for p in pontok]
        x, _, _ = lkn(A, [(p[1] - c[0]) ** 2 + (p[2] - c[1]) ** 2 for p in pontok])
        e0, n0 = x[0] / 2, x[1] / 2
        R = math.sqrt(max(0.0, x[2] + e0 * e0 + n0 * n0))
        for _ in range(30):                                   # Gauss–Newton a geometriai távolságokra
            A, l = [], []
            for p in pontok:
                dx, dy = p[1] - c[0] - e0, p[2] - c[1] - n0
                d = math.hypot(dx, dy) or 1e-12
                A.append([-dx / d, -dy / d, -1.0]); l.append(-(d - R))
            if n == 3:
                break
            dxx, _, _ = lkn(A, l)
            e0 += dxx[0]; n0 += dxx[1]; R += dxx[2]
            if max(abs(v) for v in dxx) < 1e-9:
                break
        er.update(kozeppont=(c[0] + e0, c[1] + n0), sugar=R)
        er["elteresek"] = [(p[0], math.hypot(p[1] - c[0] - e0, p[2] - c[1] - n0) - R) for p in pontok]
        f = n - 3
        sz += [f"  Középpont: E = {c[0] + e0:.3f}, N = {c[1] + n0:.3f}", f"  Sugár: {R:.3f} m"]
    elif fajta == "vizszintes_sik":
        zs = [p[3] for p in pontok if p[3] is not None]
        if not zs:
            raise Hiba("A pontoknak nincs magasságuk.")
        z0 = sum(zs) / len(zs)
        er.update(magassag=z0)
        er["elteresek"] = [(p[0], p[3] - z0) for p in pontok if p[3] is not None]
        f = len(zs) - 1
        sz += [f"  A sík magassága: {z0:.3f} m"]
    elif fajta == "sik":
        l3 = [p for p in pontok if p[3] is not None]
        if len(l3) < 3:
            raise Hiba("A síkhoz legalább három, magassággal rendelkező pont kell.")
        c = [sum(p[k] for p in l3) / len(l3) for k in (1, 2, 3)]
        S = [[sum((p[i + 1] - c[i]) * (p[j + 1] - c[j]) for p in l3) for j in range(3)] for i in range(3)]
        ert, vek = _sajat3(S)
        nv = vek[min(range(3), key=lambda i: ert[i])]
        if nv[2] < 0:
            nv = [-x for x in nv]
        er.update(pont=tuple(c), normalis=tuple(nv),
                  doles=math.acos(max(-1.0, min(1.0, nv[2]))), esesirany=norm(math.atan2(nv[0], nv[1])))
        er["elteresek"] = [(p[0], sum((p[i + 1] - c[i]) * nv[i] for i in range(3))) for p in l3]
        f = len(l3) - 3
        sz += [f"  A sík egy pontja: E = {c[0]:.3f}, N = {c[1]:.3f}, Z = {c[2]:.3f}",
               f"  Normálvektor: ({nv[0]:.6f}, {nv[1]:.6f}, {nv[2]:.6f})",
               f"  Dőlés: {math.degrees(er['doles']):.4f}°  ({math.tan(er['doles']) * 100:.2f} %),"
               f" esésirány: {szog_ir(er['esesirany'], 'DMS')}"]
        if abs(nv[2]) > 1e-9:
            sz.append(f"  Z = {c[2]:.3f} + {-nv[0] / nv[2]:.6f}·(E − {c[0]:.3f}) + {-nv[1] / nv[2]:.6f}·(N − {c[1]:.3f})")
    elif fajta == "gomb":
        l3 = [p for p in pontok if p[3] is not None]
        if len(l3) < 4:
            raise Hiba("A gömbhöz legalább négy, magassággal rendelkező pont kell.")
        c = [sum(p[k] for p in l3) / len(l3) for k in (1, 2, 3)]
        A = [[p[1] - c[0], p[2] - c[1], p[3] - c[2], 1.0] for p in l3]
        x, _, _ = lkn(A, [sum((p[i + 1] - c[i]) ** 2 for i in range(3)) for p in l3])
        k0 = [x[0] / 2, x[1] / 2, x[2] / 2]
        R = math.sqrt(max(0.0, x[3] + sum(v * v for v in k0)))
        kp = tuple(c[i] + k0[i] for i in range(3))
        er.update(kozeppont=kp, sugar=R)
        er["elteresek"] = [(p[0], math.sqrt(sum((p[i + 1] - kp[i]) ** 2 for i in range(3))) - R) for p in l3]
        f = len(l3) - 4
        sz += [f"  Középpont: E = {kp[0]:.3f}, N = {kp[1]:.3f}, Z = {kp[2]:.3f}", f"  Sugár: {R:.3f} m"]
    else:
        raise Hiba(f"Ismeretlen regresszió: {fajta}")
    vv = sum(e * e for _, e in er["elteresek"])
    er["kozephiba"] = math.sqrt(vv / f) if f > 0 else 0.0
    sz.append("  Pont            eltérés")
    sz += [f"  {nev:<12}{e:10.3f}" for nev, e in er["elteresek"]]
    er["rms"] = math.sqrt(vv / len(er["elteresek"]))          # RMS (pontszámmal osztva)
    sz.append(f"  Középhiba: {er['kozephiba']:.3f} m  (RMS: {er['rms']:.3f} m),  legnagyobb eltérés: "
              f"{max(abs(e) for _, e in er['elteresek']):.3f} m")
    er["szoveg"] = sz
    return er


# ------------------------------------------------------------------ hálózatkiegyenlítés
def _chi_hatar(konf):
    """Standardizált javítás határértéke a megbízhatósági szinthez (normális eloszlás, kétoldali)."""
    for k, h in ((0.999, 3.29), (0.99, 2.58), (0.95, 1.96), (0.9, 1.64)):
        if konf >= k:
            return h
    return 1.64


def _f_hatar(f, konf):
    """Az F(f, ∞) eloszlás felső határa (= χ²(f)/f) a megbízhatósági szinthez, Wilson–Hilferty közelítéssel."""
    z = {0.9: 1.2816, 0.95: 1.6449, 0.99: 2.3263, 0.999: 3.0902}.get(round(konf, 3), 1.6449)
    return (1 - 2 / (9 * f) + z * math.sqrt(2 / (9 * f))) ** 3


def kiegyenlites_vizszintes(ad, P=None, jk=None, ismeretlenek=None, fix=None):
    """Vízszintes hálózat kiegyenlítése (irányok + távolságok) a legkisebb négyzetek módszerével, iterációval.
    Ismeretlen: az előzetes koordinátájú pontok (vagy a megadottak); adott: a végleges koordinátájúak (vagy 'fix').
    Adott pont nélkül szabad hálózatként (belső kényszerekkel) számol. Az eredmény beíródik az állományba."""
    P = P or Param()
    if any(not ad.pont(a["id"]) for a in ad.allasok):          # csak a hálózati (állás)pontokhoz kell előzetes koordináta
        elozetes_koordinatak(ad, P)
    resztvevo = set()
    kert = {str(p) for p in (ismeretlenek or [])}
    for a in ad.allasok:
        for m in a["mer"]:
            if (m.get("hz") is not None or vtav(m, P) is not None) and ad.pont(a["id"]) and ad.pont(m["id"]) \
                    and (not ad.coo[m["id"]].get("reszlet") or m["id"] in kert):
                resztvevo.update((a["id"], m["id"]))
    if ismeretlenek is not None:
        ism = [str(p) for p in ismeretlenek if str(p) in resztvevo]
    elif fix is not None:
        ism = [p for p in resztvevo if p not in {str(f) for f in fix}]
    else:
        ism = [p for p in resztvevo if ad.coo[p].get("elozetes")]
    ism = sorted(ism, key=rendez_kulcs)
    if not ism:
        raise Hiba("Nincs kiegyenlítendő (előzetes koordinátájú) pont. Számíts előzetes koordinátákat, "
                   "vagy jelöld ki az ismeretlen pontokat.")
    szabad = all(p in ism for p in resztvevo)
    ix = {p: 2 * i for i, p in enumerate(ism)}
    allasix, u = {}, 2 * len(ism)
    for k, a in enumerate(ad.allasok):
        if ad.pont(a["id"]) and sum(1 for m in a["mer"] if m.get("hz") is not None and ad.pont(m["id"])) >= 1:
            allasix[k] = u; u += 1
    X = {p: [ad.coo[p]["E"], ad.coo[p]["N"]] for p in resztvevo}
    ori = {}
    for k in allasix:                                           # kezdő tájékozási szögek
        a, S = ad.allasok[k], X[ad.allasok[k]["id"]]
        z = [norm(math.atan2(X[m["id"]][0] - S[0], X[m["id"]][1] - S[1]) - m["hz"])
             for m in a["mer"] if m.get("hz") is not None and m["id"] in X and m["id"] != a["id"]]
        ori[k] = norm(z[0] + sum(kis(x - z[0]) for x in z) / len(z)) if z else 0.0
    van_tav = False
    for it in range(30):
        sorok = []                                              # (együtthatók {index: érték}, tisztatag, súly, leírás)
        for k, a in enumerate(ad.allasok):
            if a["id"] not in X:
                continue
            S = X[a["id"]]
            for m in a["mer"]:
                if m["id"] not in X or m["id"] == a["id"]:
                    continue
                T = X[m["id"]]
                de, dn = T[0] - S[0], T[1] - S[1]
                d = math.hypot(de, dn)
                if d < 1e-6:
                    continue
                if m.get("hz") is not None and k in allasix:
                    e = {allasix[k]: -1.0}
                    if a["id"] in ix:
                        e[ix[a["id"]]] = -dn / d / d; e[ix[a["id"]] + 1] = de / d / d
                    if m["id"] in ix:
                        e[ix[m["id"]]] = dn / d / d; e[ix[m["id"]] + 1] = -de / d / d
                    sig = P.std_irany / RO * (max(1.0, P.tav_hatar / d) if P.tav_hatar else 1.0)
                    sorok.append((e, kis(m["hz"] + ori[k] - math.atan2(de, dn)), 1 / sig ** 2, ("irány", a["id"], m["id"], sig, d)))
                dm = vtav(m, P)
                if dm is not None:
                    van_tav = True
                    e = {}
                    if a["id"] in ix:
                        e[ix[a["id"]]] = -de / d; e[ix[a["id"]] + 1] = -dn / d
                    if m["id"] in ix:
                        e[ix[m["id"]]] = de / d; e[ix[m["id"]] + 1] = dn / d
                    sig = (P.std_tav1 + P.std_tav2 * d / 1000) / 1000
                    sorok.append((e, dm - d, 1 / sig ** 2, ("távolság", a["id"], m["id"], sig, d)))
        kenyszer = []
        if szabad:                                              # belső kényszerek: eltolás, forgatás (és méretarány)
            ce = sum(X[p][0] for p in ism) / len(ism); cn = sum(X[p][1] for p in ism) / len(ism)
            kenyszer = [{ix[p]: 1.0 for p in ism}, {ix[p] + 1: 1.0 for p in ism},
                        {**{ix[p]: -(X[p][1] - cn) for p in ism}, **{ix[p] + 1: X[p][0] - ce for p in ism}}]
            if not van_tav:
                kenyszer.append({**{ix[p]: X[p][0] - ce for p in ism}, **{ix[p] + 1: X[p][1] - cn for p in ism}})
        f = len(sorok) - u + len(kenyszer)
        if f < 0:
            raise Hiba(f"Kevés a mérés: {len(sorok)} mérés, {u} ismeretlen.")
        m_ = u + len(kenyszer)
        Nm = [[0.0] * m_ for _ in range(m_)]
        b = [0.0] * m_
        for e, l, p, _ in sorok:
            it_ = list(e.items())
            for i, ai in it_:
                b[i] += p * ai * l
                Ni = Nm[i]
                for j, aj in it_:
                    Ni[j] += p * ai * aj
        for c, g in enumerate(kenyszer):
            for i, gi in g.items():
                Nm[u + c][i] = gi; Nm[i][u + c] = gi
        Q = inverz(Nm)
        dx = [sum(Q[i][j] * b[j] for j in range(m_)) for i in range(u)]
        for p in ism:
            X[p][0] += dx[ix[p]]; X[p][1] += dx[ix[p] + 1]
        for k, i in allasix.items():
            ori[k] = norm(ori[k] + dx[i])
        if max(abs(dx[i]) for i in range(2 * len(ism))) < 1e-5:
            break
    v = [sum(a * dx[i] for i, a in e.items()) - l for e, l, _, _ in sorok]
    vpv = sum(p * x * x for x, (_, _, p, _) in zip(v, sorok))
    m0 = math.sqrt(vpv / f) if f > 0 else 1.0
    hatar, durva = _chi_hatar(P.konf), []
    er = {"m0": m0, "f": f, "meresek": len(sorok), "ismeretlenek": u, "szabad": szabad, "pontok": {}, "javitasok": []}
    for x, (e, l, p, le) in zip(v, sorok):
        st = abs(x) * math.sqrt(p) / (m0 if f > 0 and m0 > 1e-9 else 1.0)
        er["javitasok"].append((*le[:3], x, st))
        if st > max(hatar, 2.5) and f > 0:
            durva.append((*le[:3], x, st))
    er["durva"] = durva
    for p in ism:
        i = ix[p]
        qee, qnn, qen = Q[i][i], Q[i + 1][i + 1], Q[i][i + 1]
        k = math.sqrt(max(0.0, ((qee - qnn) / 2) ** 2 + qen ** 2))
        a_, b_ = m0 * math.sqrt(max(0.0, (qee + qnn) / 2 + k)), m0 * math.sqrt(max(0.0, (qee + qnn) / 2 - k))
        th = norm(0.5 * math.atan2(2 * qen, qnn - qee))
        er["pontok"][p] = {"E": X[p][0], "N": X[p][1], "mE": m0 * math.sqrt(max(0.0, qee)), "mN": m0 * math.sqrt(max(0.0, qnn)),
                           "a": a_, "b": b_, "theta": th, "dE": X[p][0] - ad.coo[p]["E"], "dN": X[p][1] - ad.coo[p]["N"]}
    for p, r in er["pontok"].items():
        ad.coo[p].update(E=r["E"], N=r["N"], mE=r["mE"], mN=r["mN"], elozetes=False)
    for k in allasix:
        ad.allasok[k]["ori"] = ori[k]
    if jk:
        jk.cim("Vízszintes hálózat kiegyenlítése" + (" – szabad hálózat" if szabad else ""))
        nir = sum(1 for s in sorok if s[3][0] == "irány")
        jk("  A hálózat jellemző adatai")
        jk(f"    Összes pont száma ................................ {len(resztvevo)}")
        jk(f"    Új (meghatározandó) pontok száma ................. {len(ism)}")
        jk(f"    Mért irányok száma ............................... {nir}")
        jk(f"    Mért távolságok száma ............................ {len(sorok) - nir}")
        jk(f"    Ismeretlenek száma (koordináták + tájékozások) ... {u}")
        jk(f"    Fölös mérések száma .............................. {f}")
        jk(f"    Javítások súlyozott négyzetösszege ............... {vpv:.3f}")
        jk(f"    Súlyegység középhibája kiegyenlítés után (m0) .... {m0:.3f}")
        jk(f"    Iterációk száma .................................. {it + 1}")
        if f > 0:
            fk = _f_hatar(f, P.konf)
            jk(f"  Globális teszt – F-próba ({P.konf:.0%}):  m0² = {m0 * m0:.3f},  határérték {fk:.3f}  →  "
               + ("megfelel" if m0 * m0 <= fk else "NEM FELEL MEG (a mérések pontossága gyengébb a feltételezettnél, "
                                                     "vagy durva hiba van)"))
            jk(f"  Lokális teszt – u-próba: határérték {max(hatar, 2.5):.2f};  gyanús mérés: {len(durva)} db")
        for tip in ("irány", "távolság"):
            l = sorted((x for x, s in zip(er["javitasok"], sorok) if x[0] == tip), key=lambda x: -abs(x[3]))[:3]
            if l:
                jk(f"  Maximális javítások kimutatása – {tip}")
                jk("    Álláspont   Ir. pont         Jav.     Hibahatár")
                for t, a_, c, x, st in l:
                    sig = next(s[3][3] for s in sorok if s[3][:3] == (t, a_, c))
                    hh = max(hatar, 2.5) * sig * (m0 if m0 > 1 else 1)
                    jk(f"    {a_:<11} {c:<11}" + (f"{x * RO:8.1f}\"   {hh * RO:8.1f}\"" if t == "irány"
                                                   else f"{x * 1000:7.1f}mm  {hh * 1000:7.1f}mm"))
        jk("  Pont                    E            N    mE[mm]  mN[mm]   ellipszis a/b [mm]   θ")
        for p, r in er["pontok"].items():
            jk(f"  {p:<12}{jk.k(r['E'])} {jk.k(r['N'])} {r['mE'] * 1000:8.1f}{r['mN'] * 1000:8.1f}"
               f"   {r['a'] * 1000:7.1f} /{r['b'] * 1000:6.1f}   {jk.sz(r['theta']).strip()}")
        jk("  Javítások:")
        jk("  Mérés      Álláspont   Irányzott      javítás    stand.")
        for t, a, c, x, st in er["javitasok"]:
            jv = f"{x * RO:9.1f}\"" if t == "irány" else f"{x * 1000:8.1f}mm"
            jk(f"  {t:<10} {a:<11} {c:<11} {jv}   {st:6.2f}" + ("   <-- gyanús" if (t, a, c, x, st) in durva else ""))
        if durva:
            jk(f"  Figyelem: {len(durva)} mérés javítása meghaladja a határértéket – durva hiba gyanúja.")
    return er


def kiegyenlites_magassagi(ad, P=None, jk=None, ismeretlenek=None, fix=None):
    """Magassági hálózat kiegyenlítése (szintezett és trigonometriai magasságkülönbségek)."""
    P = P or Param()
    meres = []
    for a in ad.allasok:
        for m in a["mer"]:
            dh = magkul(a, m, P, ad)
            if dh is None or a["id"] == m["id"]:
                continue
            if (ad.coo.get(m["id"]) or {}).get("reszlet") and m["id"] not in {str(p) for p in (ismeretlenek or [])}:
                continue
            d = vtav(m, P)
            if d is None and ad.pont(a["id"]) and ad.pont(m["id"]):
                d = tav(ad.coo[a["id"]], ad.coo[m["id"]])
            d = d or 100.0
            if m.get("szint") is not None:
                sig = P.std_szint * max(d, 10.0) / 1000 / 1000      # súly ~ 1/t² – így egyezik a referencia-kiegyenlítés eredményével
            else:
                sv = math.sin(m["v"]) if m.get("v") is not None else 1.0
                sig = math.hypot((P.std_tav1 + P.std_tav2 * d / 1000) / 1000 * abs(math.cos(m.get("v") or math.pi / 2)),
                                 d / max(sv, 0.1) * P.std_irany / RO) + 0.002
            meres.append((a["id"], m["id"], dh, sig))
    if not meres:
        raise Hiba("Nincs magasságkülönbség a mérések között.")
    resztvevo = {x for mm in meres for x in mm[:2]}
    Z = {p: ad.coo[p]["Z"] for p in resztvevo if (ad.coo.get(p) or {}).get("Z") is not None}
    if ismeretlenek is not None:
        ism = [str(p) for p in ismeretlenek if str(p) in resztvevo]
    elif fix is not None:
        ism = [p for p in resztvevo if p not in {str(f) for f in fix}]
    else:
        ism = [p for p in resztvevo if p not in Z or ad.coo[p].get("_zuj") or ad.coo[p].get("elozetes")]
    # akinek nincs ismert magassága, az nem lehet adott pont: ismeretlenként vesz részt (különben az előzetes
    # értékén rögzülne, és torzítaná a hálózatot)
    ism = sorted(set(ism) | {p for p in resztvevo if p not in Z}, key=rendez_kulcs)
    if not ism:
        raise Hiba("Nincs kiegyenlítendő magasságú pont (minden pont magassága adott).")
    szabad = all(p in ism for p in resztvevo)
    Z0 = dict(Z)
    for _ in range(len(resztvevo) + 2):                         # előzetes magasságok
        for a, c, dh, _s in meres:
            if a in Z0 and c not in Z0:
                Z0[c] = Z0[a] + dh
            elif c in Z0 and a not in Z0:
                Z0[a] = Z0[c] - dh
    if szabad and not Z0:
        Z0[ism[0]] = 0.0
        for _ in range(len(resztvevo) + 2):
            for a, c, dh, _s in meres:
                if a in Z0 and c not in Z0:
                    Z0[c] = Z0[a] + dh
                elif c in Z0 and a not in Z0:
                    Z0[a] = Z0[c] - dh
    hiany = [p for p in resztvevo if p not in Z0]
    if hiany:
        raise Hiba("Nem kapcsolódik ismert magasságú ponthoz: " + ", ".join(hiany[:8]))
    ix = {p: i for i, p in enumerate(ism)}
    u = len(ism)
    m_ = u + (1 if szabad else 0)
    Nm = [[0.0] * m_ for _ in range(m_)]
    b = [0.0] * m_
    sor = []
    for a, c, dh, sig in meres:
        e = {}
        if a in ix:
            e[ix[a]] = -1.0
        if c in ix:
            e[ix[c]] = 1.0
        if not e:
            continue
        l, p = dh - (Z0[c] - Z0[a]), 1 / sig ** 2
        sor.append((e, l, p, a, c))
        for i, ai in e.items():
            b[i] += p * ai * l
            for j, aj in e.items():
                Nm[i][j] += p * ai * aj
    if szabad:
        for i in range(u):
            Nm[u][i] = Nm[i][u] = 1.0
    f = len(sor) - u + (1 if szabad else 0)
    if f < 0:
        raise Hiba(f"Kevés a mérés: {len(sor)} mérés, {u} ismeretlen.")
    Q = inverz(Nm)
    dx = [sum(Q[i][j] * b[j] for j in range(m_)) for i in range(u)]
    v = [sum(a * dx[i] for i, a in e.items()) - l for e, l, _, _, _ in sor]
    m0 = math.sqrt(sum(p * x * x for x, (_, _, p, _, _) in zip(v, sor)) / f) if f > 0 else 1.0
    er = {"m0": m0, "f": f, "pontok": {}, "javitasok": [(a, c, x, abs(x) * math.sqrt(p) / (m0 if f > 0 and m0 > 1e-9 else 1))
                                                         for x, (_, _, p, a, c) in zip(v, sor)], "szabad": szabad}
    for p in ism:
        er["pontok"][p] = {"Z": Z0[p] + dx[ix[p]], "mZ": m0 * math.sqrt(max(0.0, Q[ix[p]][ix[p]]))}
        ad.beallit(p, Z=er["pontok"][p]["Z"])
        ad.coo[p]["mZ"] = er["pontok"][p]["mZ"]
    if jk:
        jk.cim("Magassági hálózat kiegyenlítése" + (" – szabad hálózat" if szabad else ""))
        jk(f"  Mérések: {len(sor)}, ismeretlenek: {u}, fölös mérések: {f},  m0 = {m0:.3f}")
        jk("  Pont                  Z     mZ[mm]")
        for p, r in er["pontok"].items():
            jk(f"  {p:<12}{jk.k(r['Z'])} {r['mZ'] * 1000:8.1f}")
        jk("  Javítások [mm]:")
        for a, c, x, st in er["javitasok"]:
            jk(f"  {a:<11} {c:<11} {x * 1000:8.1f}   {st:6.2f}" + ("   <-- gyanús" if st > 2.5 and f > 0 else ""))
    return er


def kiegyenlites_3d(ad, P=None, jk=None, ismeretlenek=None, fix=None):
    """Térbeli hálózat: a vízszintes és a magassági kiegyenlítés egymás után (külön-külön legkisebb négyzetekkel)."""
    v = kiegyenlites_vizszintes(ad, P, jk, ismeretlenek, fix)
    try:
        m = kiegyenlites_magassagi(ad, P, jk, ismeretlenek, fix)
    except Hiba as e:
        m = None
        if jk:
            jk(f"  Magassági kiegyenlítés nem készült: {e}")
    return v, m


def pont_kiegyenlites(ad, pid, P=None, jk=None, magassag=True):
    """Egyetlen pont (pl. szabad álláspont) kiegyenlítése az összes rá vonatkozó mérésből."""
    pid = str(pid)
    if not ad.pont(pid):
        elozetes_koordinatak(ad, P)
    if not ad.pont(pid):
        raise Hiba(f"A(z) {pid} pontra nem számítható előzetes koordináta.")
    er = kiegyenlites_vizszintes(ad, P, jk, ismeretlenek=[pid])
    if magassag:
        try:
            kiegyenlites_magassagi(ad, P, jk, ismeretlenek=[pid])
        except Hiba:
            pass
    return er


# ------------------------------------------------------------------ ellenőrzések
def jegyzokonyv_ellenorzes(ad):
    """A mérési jegyzőkönyv ellenőrzése: hiányzó, összetartozó és egymást kizáró értékek."""
    h = []
    for a in ad.allasok:
        if not a["mer"]:
            h.append(f"{a['id']} álláspont: nincs mérés.")
        latott = {}
        for m in a["mer"]:
            hol = f"{a['id']} → {m['id']}"
            if all(m.get(k) is None for k in ("hz", "v", "ft", "vt", "dm", "szint")):
                h.append(f"{hol}: üres mérés.")
            if m.get("ft") is not None and m.get("v") is None and m.get("vt") is None:
                h.append(f"{hol}: ferde távolság zenitszög nélkül (vízszintesnek veszem).")
            if m.get("v") is not None and not 0 < m["v"] < math.pi and not math.pi < m["v"] < PI2:
                h.append(f"{hol}: a zenitszög kívül esik a tartományon.")
            if m.get("ft") is not None and m["ft"] <= 0 or m.get("vt") is not None and m["vt"] <= 0:
                h.append(f"{hol}: nem pozitív távolság.")
            if m.get("v") is not None and m.get("ft") is None and m.get("vt") is None and m.get("jm") is not None:
                h.append(f"{hol}: jelmagasság távolság nélkül.")
            if m["id"] == a["id"]:
                h.append(f"{hol}: az álláspont önmagát irányozza.")
            if m.get("hz") is not None:
                if m["id"] in latott and abs(kis(latott[m["id"]] - m["hz"])) > 60 / RO \
                        and abs(abs(kis(latott[m["id"]] - m["hz"])) - math.pi) > 60 / RO:
                    h.append(f"{hol}: ismételt irány eltérése nagyobb 1'-nél.")
                latott[m["id"]] = m["hz"]
    return h


def koordinata_ellenorzes(ad):
    h = []
    for p, c in ad.coo.items():
        if (c.get("E") is None) != (c.get("N") is None):
            h.append(f"{p}: csak az egyik vízszintes koordináta van megadva.")
        if c.get("E") is None and c.get("Z") is None:
            h.append(f"{p}: nincs koordinátája.")
    l = [(p, c) for p, c in ad.coo.items() if c.get("E") is not None]
    racs = {}
    for p, c in l:
        racs.setdefault((round(c["E"], 2), round(c["N"], 2)), []).append(p)
    h += [f"Azonos helyen lévő pontok: {', '.join(v)}" for v in racs.values() if len(v) > 1]
    return h


def osszevon(adatok, nev="összevont"):
    """Állományok összevonása: azonos pontszámnál az első talált koordináta marad."""
    uj = Adat(nev)
    for ad in adatok:
        for p, c in ad.coo.items():
            if p not in uj.coo:
                uj.coo[p] = dict(c)
            else:
                for k, v in c.items():
                    uj.coo[p].setdefault(k, v)
        uj.allasok += [{**a, "mer": [dict(m) for m in a["mer"]]} for a in ad.allasok]
    return uj
