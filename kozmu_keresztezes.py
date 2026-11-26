# -*- coding: utf-8 -*-
# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Kitűzés-előkészítés: a tervezett nyomvonalat keresztező közművek és a gáz-védőtávolság pontjai.

- Közműrétegek felismerése a rétegnévből (gáz, elektromos, víz, csatorna, távközlés, távhő) – a kezelő módosíthatja.
- Keresztezések: a kitűzendő vonalas rétegek (a nyomvonal) metszése a közművek vonalaival; közmű-fajtánként sorszámozva
  (GAZ_1, ELEKTR_1, VIZ_1 …), metszési szöggel és nyomvonal-szelvénnyel.
- Védőtávolság (a felhasználó Szentgál-mintája szerint): a keresztezéstől a nyomvonal mentén ±d méterre egy-egy pont
  (GAZ_VT_1, GAZ_VT_2 …); ha a nyomvonal keresztezés nélkül halad d-n belül a vezeték mellett, a sáv eleje és vége.
  Az egymásba érő sávok összevonódnak. A d értéket rétegenként a kezelő adja meg (alapból gáznál 20 m, a minta szerint) –
  a vonatkozó előírás / üzemeltetői nyilatkozat szerint ellenőrizendő."""
import math
import re
from collections import defaultdict

# fajta: (pontnév-előtag, megnevezés, felismerő minta, alap védőtávolság [m]) – a felismerés ebben a sorrendben megy
# (a távközlés előbb: pl. „FGSZ hírközlő kábel” távközlési, nem gáz)
FAJTAK = {
    "tavkozles": ("TAVK", "Távközlés", r"(^|_)hi\d|telekom|vodafone|invitel|invitech|(^|_)digi|(^|_)upc|t[aá]vk|h[ií]rk|"
                                       r"antenna|k[aá]belt|ktv|2con|(^|_)mta_|optik", 0.0),
    "gaz": ("GAZ", "Gáz", r"g[aá]z(?!das)|fgsz|(^|_)sz\d", 20.0),
    "elektromos": ("ELEKTR", "Elektromos", r"(^|_)el\d|e\.?on|elm[uü]|émász|emasz|démász|demasz|edász|edasz|mavir|villam|"
                                           r"elektr|(^|[_ -])ele([_ -]|$)|k[iö]f|kof|kzv|kif|20 ?kv|közvil|kozvil|nkf", 0.0),
    "viz": ("VIZ", "Víz", r"(^|_)vi\d|v[ií]z(?!el)|ivóv|ivov|vizm[uű]|vízm[uű]", 0.0),
    "csatorna": ("CSAT", "Csatorna", r"(^|_)ve\d|csatorn|szennyv|csapad|vízelv|vizelv", 0.0),
    "tavho": ("TAVHO", "Távhő", r"t[aá]vh[oő]|(^|_)th\d", 0.0),
}
KIZAR = re.compile(r"^(t_|at_)|felir|megír|megir|jelkulcs|m[uű]t[aá]rgy|mutargy|szerelv|bizt|övezet|ovezet|elz[aá]r|szagl|"
                   r"ir[aá]nyjel|nyom[aá]sszab|csatl$|kifcsatl|megszak|szimb|keresztez|v[eé]d[oő]cs|v[eé]d[oő]t[aá]v|vedotav|"
                   r"m[eé]retez|keret|jelmagy|hrsz|f[oö]ldr[eé]szlet|epulet|épület|kerítés|kerites|^0$", re.I)


def fajta(reteg):
    """A réteg közmű-fajtája a nevéből (vagy None)."""
    n = reteg.lower()
    if KIZAR.search(n):
        return None
    for k, (_, _, minta, _) in FAJTAK.items():
        if re.search(minta, n, re.I):
            return k
    return None


# a védőtávolság alapból minden gázrétegre 20 m (a Szentgál-minta szerint; a felhasználó döntése 2026-11-18 – az
# elosztóvezetékre is). A többi közműnél 0: csak keresztezési pont készül. Rétegenként átírható.
def alap_vt(reteg, f):
    return FAJTAK[f][3]


def kozmu_retegek(rt):
    """rt: kituzes.retegek() eredménye. Vissza: {réteg: {'fajta', 'vt', 'vonal'}} a vonalas közműrétegekre."""
    ki = {}
    for nev, a in rt.items():
        if not a.get("vonal"):
            continue
        f = fajta(nev)
        if f:
            ki[nev] = {"fajta": f, "vt": alap_vt(nev, f), "vonal": a["vonal"]}
    return ki


# ------------------------------------------------------------------ geometria
def _vonal_pontok(e):
    t = e.dxftype()
    if t == "LINE":
        return [tuple(e.dxf.start)[:3], tuple(e.dxf.end)[:3]]
    if t == "LWPOLYLINE":
        z = e.dxf.elevation
        v = [(x, y, z) for x, y in e.get_points("xy")]
        if e.closed and v:
            v.append(v[0])
        return v
    if t == "POLYLINE":
        v = [tuple(x.dxf.location)[:3] for x in e.vertices]
        if e.is_closed and v:
            v.append(v[0])
        return v
    return None


def _xadat(e):
    """Az e-közmű kapcsolt adatai (EKOZMU_T0…) röviden – a jelentéshez."""
    try:
        s = "".join(str(e.get_xdata(f"EKOZMU_T{i}")[0][1]) for i in range(5) if e.has_xdata(f"EKOZMU_T{i}"))
        return re.sub(r";+", "; ", s).strip("; ")[:120]
    except Exception:
        return ""


def vonalak(doc, retegek):
    """{réteg: [(pontlista, kapcsolt adat)]} a megadott rétegek vonalaiból."""
    ki = defaultdict(list)
    for e in doc.modelspace():
        if e.dxf.layer not in retegek:
            continue
        try:
            v = _vonal_pontok(e)
        except Exception:
            v = None
        if v and len(v) >= 2:
            ki[e.dxf.layer].append((v, _xadat(e)))
    return ki


def lancok(darabok, tures=0.05):
    """A nyomvonal vonaldarabjainak összefűzése folytonos láncokká (a végpontok tűrésen belül egyeznek)."""
    marad = [list(d) for d in darabok if len(d) >= 2]
    ki = []
    while marad:
        lanc = marad.pop(0)
        valtozott = True
        while valtozott:
            valtozott = False
            for i, d in enumerate(marad):
                if math.dist(lanc[-1][:2], d[0][:2]) <= tures:
                    lanc += d[1:]
                elif math.dist(lanc[-1][:2], d[-1][:2]) <= tures:
                    lanc += d[-2::-1]
                elif math.dist(lanc[0][:2], d[-1][:2]) <= tures:
                    lanc = d[:-1] + lanc
                elif math.dist(lanc[0][:2], d[0][:2]) <= tures:
                    lanc = d[:0:-1] + lanc
                else:
                    continue
                marad.pop(i)
                valtozott = True
                break
        ki.append(lanc)
    return ki


def _metszes(a, b, c, d):
    """Két szakasz metszéspontja: (t a-b mentén, u c-d mentén) vagy None."""
    r = (b[0] - a[0], b[1] - a[1])
    s = (d[0] - c[0], d[1] - c[1])
    rxs = r[0] * s[1] - r[1] * s[0]
    if abs(rxs) < 1e-12:
        return None
    q = (c[0] - a[0], c[1] - a[1])
    t = (q[0] * s[1] - q[1] * s[0]) / rxs
    u = (q[0] * r[1] - q[1] * r[0]) / rxs
    if -1e-9 <= t <= 1 + 1e-9 and -1e-9 <= u <= 1 + 1e-9:
        return t, u
    return None


def _szakasz_tav(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    L = dx * dx + dy * dy
    u = 0.0 if L == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L))
    return math.hypot(a[0] + u * dx - p[0], a[1] + u * dy - p[1])


class _Racs:
    """Egyszerű rácsindex a közműszakaszokhoz (gyors keresés a nyomvonal környezetében)."""

    def __init__(self, meret=25.0):
        self.m, self.c = meret, defaultdict(list)

    def tesz(self, szakasz):
        (a, b) = szakasz[0], szakasz[1]
        for i in range(int(min(a[0], b[0]) // self.m), int(max(a[0], b[0]) // self.m) + 1):
            for j in range(int(min(a[1], b[1]) // self.m), int(max(a[1], b[1]) // self.m) + 1):
                self.c[(i, j)].append(szakasz)

    def kozel(self, a, b, r=0.0):
        latott, ki = set(), []
        for i in range(int((min(a[0], b[0]) - r) // self.m), int((max(a[0], b[0]) + r) // self.m) + 1):
            for j in range(int((min(a[1], b[1]) - r) // self.m), int((max(a[1], b[1]) + r) // self.m) + 1):
                for sz in self.c.get((i, j), ()):
                    if id(sz) not in latott:
                        latott.add(id(sz))
                        ki.append(sz)
        return ki


def _hossz_menti(lanc):
    s = [0.0]
    for a, b in zip(lanc, lanc[1:]):
        s.append(s[-1] + math.dist(a[:2], b[:2]))
    return s


def _pont_szelvenyen(lanc, sz, s):
    """A lánc pontja az s szelvénynél (Z is lineárisan)."""
    s = max(0.0, min(s, sz[-1]))
    for i in range(len(lanc) - 1):
        if sz[i + 1] >= s - 1e-9:
            L = sz[i + 1] - sz[i]
            f = 0.0 if L <= 0 else (s - sz[i]) / L
            a, b = lanc[i], lanc[i + 1]
            za, zb = (a[2] if len(a) > 2 else 0.0), (b[2] if len(b) > 2 else 0.0)
            return a[0] + f * (b[0] - a[0]), a[1] + f * (b[1] - a[1]), za + f * (zb - za)
    a = lanc[-1]
    return a[0], a[1], a[2] if len(a) > 2 else 0.0


def keres(doc, nyomvonal_retegek, kozmu_beall, osszevon=1.0, mintavetel=0.5, kezdo=None):
    """nyomvonal_retegek: a kitűzendő vonalas rétegek; kozmu_beall: {réteg: {'fajta', 'vt', 'ki'}};
    kezdo: (E, N) – a kitűzés első pontja: a nyomvonal-láncok ettől a végüktől számozódnak (a minta szerint).
    Vissza: {'keresztezesek': [...], 'vt': [...], 'pontok': [kitűzési pont-dictek], 'lancok': n, 'hossz': m}."""
    ut = vonalak(doc, set(nyomvonal_retegek))
    lanc_lista = lancok([v for darabok in ut.values() for v, _ in darabok])
    if kezdo:                                         # irány és sorrend: a kitűzés első pontjától
        lanc_lista = [l if math.dist(l[0][:2], kezdo) <= math.dist(l[-1][:2], kezdo) else l[::-1] for l in lanc_lista]
        lanc_lista.sort(key=lambda l: math.dist(l[0][:2], kezdo))
    aktiv = {r: b for r, b in kozmu_beall.items() if b.get("ki", True) and b.get("fajta") in FAJTAK}
    kozmuvek = vonalak(doc, set(aktiv))
    racs = _Racs()
    for reteg, darabok in kozmuvek.items():
        for v, adat in darabok:
            for a, b in zip(v, v[1:]):
                if math.dist(a[:2], b[:2]) > 1e-9:
                    racs.tesz((a, b, reteg, adat))
    keresztezesek = []
    for li, lanc in enumerate(lanc_lista):
        sz = _hossz_menti(lanc)
        for i, (a, b) in enumerate(zip(lanc, lanc[1:])):
            for c, d, reteg, adat in racs.kozel(a, b):
                m = _metszes(a, b, c, d)
                if not m:
                    continue
                t, _ = m
                x, y = a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])
                s = sz[i] + t * (sz[i + 1] - sz[i])
                v1 = math.atan2(b[1] - a[1], b[0] - a[0])
                v2 = math.atan2(d[1] - c[1], d[0] - c[0])
                szog = abs(math.degrees(v1 - v2)) % 180
                szog = min(szog, 180 - szog)
                keresztezesek.append({"lanc": li, "s": s, "E": x, "N": y, "Z": _pont_szelvenyen(lanc, sz, s)[2],
                                      "reteg": reteg, "fajta": aktiv[reteg]["fajta"], "szog": szog,
                                      "vt": float(aktiv[reteg].get("vt") or 0), "adat": adat})
    # ugyanazon fajta egymáshoz közeli metszései (pl. több vonaldarab, védőcső + vezeték) egy pontként
    keresztezesek.sort(key=lambda k: (k["lanc"], k["s"]))
    egyedi = []
    for k in keresztezesek:
        if any(e["lanc"] == k["lanc"] and e["fajta"] == k["fajta"] and abs(e["s"] - k["s"]) <= osszevon for e in egyedi[-6:]):
            continue
        egyedi.append(k)
    szamlalo = defaultdict(int)
    for k in egyedi:
        szamlalo[k["fajta"]] += 1
        k["nev"] = f"{FAJTAK[k['fajta']][0]}_{szamlalo[k['fajta']]}"

    # védőtávolság-sávok a nyomvonal mentén
    vt_pontok = []
    for li, lanc in enumerate(lanc_lista):
        sz = _hossz_menti(lanc)
        L = sz[-1]
        savok = defaultdict(list)                      # fajta -> [(eleje, vége, ok)]
        for k in egyedi:
            if k["lanc"] == li and k["vt"] > 0:
                savok[k["fajta"]].append([k["s"] - k["vt"], k["s"] + k["vt"], k["nev"]])
        # közelség keresztezés nélkül (mintavételezés, majd a határ finomítása)
        vt_retegek = {r: b for r, b in aktiv.items() if float(b.get("vt") or 0) > 0}
        if vt_retegek:
            def zonaban(s):
                p = _pont_szelvenyen(lanc, sz, s)
                for c, d, reteg, _ in racs.kozel(p, p, max(float(b.get("vt") or 0) for b in vt_retegek.values())):
                    if reteg in vt_retegek and _szakasz_tav(p, c, d) <= float(vt_retegek[reteg]["vt"]):
                        return vt_retegek[reteg]["fajta"]
                return None
            n = max(2, int(L / mintavetel) + 1)
            lepes = L / (n - 1) if n > 1 else 0
            elozo, kezd = None, None
            for j in range(n + 1):
                s = j * lepes if j < n else None
                f = zonaban(s) if s is not None else None
                if f != elozo:
                    if elozo is not None:                # a sáv vége: finomítás felezéssel
                        lo, hi = (j - 1) * lepes, min(j * lepes, L)
                        for _ in range(20):
                            mid = (lo + hi) / 2
                            lo, hi = (mid, hi) if zonaban(mid) == elozo else (lo, mid)
                        veg = lo if s is not None else L
                        if not any(a <= v <= b for a, b, _ in savok[elozo] for v in ((kezd + veg) / 2,)) and \
                                not any(kezd <= k["s"] <= veg for k in egyedi if k["lanc"] == li and k["fajta"] == elozo):
                            savok[elozo].append([kezd, veg, "közelség"])
                    if f is not None:
                        lo, hi = max(0.0, (j - 1) * lepes), j * lepes
                        if j > 0:
                            for _ in range(20):
                                mid = (lo + hi) / 2
                                lo, hi = (lo, mid) if zonaban(mid) == f else (mid, hi)
                        kezd = hi if j > 0 else 0.0
                    elozo = f
        for f, lista in savok.items():
            lista.sort()
            osszes = []
            for a, b, ok in lista:                       # egymásba érő sávok összevonása
                if osszes and a <= osszes[-1][1]:
                    osszes[-1][1] = max(osszes[-1][1], b)
                    osszes[-1][2].append(ok)
                else:
                    osszes.append([a, b, [ok]])
            for a, b, okok in osszes:
                for s in (max(0.0, a), min(L, b)):
                    x, y, z = _pont_szelvenyen(lanc, sz, s)
                    vt_pontok.append({"lanc": li, "s": s, "E": x, "N": y, "Z": z, "fajta": f, "okok": okok,
                                      "veg": s <= 1e-6 or s >= L - 1e-6})
    vt_pontok.sort(key=lambda p: (p["lanc"], p["s"]))
    szamlalo = defaultdict(int)
    for p in vt_pontok:
        szamlalo[p["fajta"]] += 1
        p["nev"] = f"{FAJTAK[p['fajta']][0]}_VT_{szamlalo[p['fajta']]}"

    pontok = []
    for k in egyedi:
        pontok.append({"E": k["E"], "N": k["N"], "Z": k["Z"], "kod": f"{FAJTAK[k['fajta']][0]}_KERESZT", "reteg": k["reteg"],
                       "forras": f"keresztezés ({k['szog']:.0f}°)", "nev": k["nev"], "fajta": k["fajta"], "s": k["s"]})
    for p in vt_pontok:
        pontok.append({"E": p["E"], "N": p["N"], "Z": p["Z"], "kod": f"{FAJTAK[p['fajta']][0]}_VT", "reteg": "védőtávolság",
                       "forras": "védőtávolság: " + ", ".join(p["okok"]) + (" (a nyomvonal vége)" if p["veg"] else ""),
                       "nev": p["nev"], "fajta": p["fajta"], "s": p["s"]})
    return {"keresztezesek": egyedi, "vt": vt_pontok, "pontok": pontok, "lancok": len(lanc_lista),
            "hossz": sum(_hossz_menti(l)[-1] for l in lanc_lista)}


def jelentes(eredmeny, rajz=""):
    """Szöveges összesítő a keresztezésekről és a védőtávolság-pontokról."""
    k, v = eredmeny["keresztezesek"], eredmeny["vt"]
    sor = [f"Keresztező közművek – {rajz}".rstrip(" –"), "",
           f"Nyomvonal: {eredmeny['lancok']} folytonos szakasz, {eredmeny['hossz']:.1f} m",
           f"Keresztezések: {len(k)} db" + (" (" + ", ".join(f"{FAJTAK[f][1]}: {n}" for f, n in
                                                         sorted(_db(k).items())) + ")" if k else ""), ""]
    if k:
        sor.append(f"{'Pont':<10}{'Közmű':<12}{'Szelvény':>10}{'Szög':>7}  {'EOV Y':>12}{'EOV X':>12}  Réteg / adat")
        for x in k:
            sor.append(f"{x['nev']:<10}{FAJTAK[x['fajta']][1]:<12}{x['s']:>10.2f}{x['szog']:>6.0f}°  {x['E']:>12.3f}{x['N']:>12.3f}  "
                       f"{x['reteg']}" + (f" – {x['adat']}" if x["adat"] else ""))
        laposak = [x["nev"] for x in k if x["szog"] < 45]
        if laposak:
            sor += ["", "Figyelem: 45°-nál laposabb keresztezés: " + ", ".join(laposak)]
    if v:
        sor += ["", f"Védőtávolság-pontok: {len(v)} db (a sávok eleje és vége a nyomvonal mentén)"]
        for x in v:
            sor.append(f"{x['nev']:<10}{FAJTAK[x['fajta']][1]:<12}{x['s']:>10.2f}          {x['E']:>12.3f}{x['N']:>12.3f}  "
                       + ", ".join(x["okok"]) + (" – a nyomvonal vége" if x["veg"] else ""))
        sor += ["", "A védőtávolságot a vonatkozó előírás / az üzemeltető nyilatkozata szerint ellenőrizd."]
    return "\n".join(sor)


def _db(lista):
    d = defaultdict(int)
    for x in lista:
        d[x["fajta"]] += 1
    return d
