# -*- coding: utf-8 -*-
# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""
bemeres.py – Geodéziai bemérési dokumentáció generátor a mintadokumentáció (geodminta) szerint.

GNSS mérési txt-ből (Point Name,E,N,Elev,Code) egy lépésben elkészíti:
  - szakag_<Település>.dxf  – a szakági rajz rétegrendjében: ALEP_CSO nyomvonal szekrénytől szekrényig + megírás,
                              NUM_PONT pontszám/magasság, szekrények, védőcső + megírás, markerek,
                              1:500 A1 álló lapok a nyomvonal mentén elforgatva (papírtér + modelltéri keretek)
  - <Település>_koordináta_jegyzék.docx, _Bemérési_jegyzőkönyv.docx, _Bemérési_nyilatkozat.docx, _Műszaki_leírás.docx
  - szakag_<Település>_koordináta lista.xlsx
  - <Település>_ellenorzes.txt – szakaszhosszak, duplikátumok, gyanús magasságok, figyelmeztetések

Használat:
  python bemeres.py meres.txt --telepules Mintafalva --munkaszam 40/2025 --alapterkep szakagi_terv.dxf

Mérési kódok (ékezet és kis/nagybetű nem számít):
  nyomvonal | vedocso | vedocso+marker | marker | n1 (új N1 szekrény) | n2 (meglévő N2 szekrény)
  több pontból mért objektum: oszlop / vilanyoszlop (kerület), akna (4 sarok), aknab (külső körvonal)
"""
import os
os.environ.setdefault("EZDXF_DISABLE_C_EXT", "1")   # a gépen az alkalmazásvezérlés tiltja az ezdxf C-kiterjesztését

import argparse, datetime, json, math, re, sys, unicodedata, zipfile
from pathlib import Path
from xml.sax.saxutils import escape, unescape

import ezdxf
from ezdxf.enums import TextEntityAlignment

HERE = Path(__file__).resolve().parent

# ----------------------------------------------------------------------------- beállítások
KODOK = {   # mérési kód (normalizálva) -> fajta
    "nyomvonal": "nyomvonal", "nyv": "nyomvonal", "alep": "nyomvonal", "alepitmeny": "nyomvonal", "arok": "nyomvonal",
    "nyomvonaltorespont": "nyomvonal",
    "vedocso": "vedocso", "vcs": "vedocso", "kpe": "vedocso",
    "vedocso+marker": "vedocso_marker", "vcs+m": "vedocso_marker", "vcsm": "vedocso_marker",
    "marker": "marker", "m": "marker",
    "n1": "n1", "ujn1": "n1", "ujn1szekreny": "n1", "szekreny": "n1", "ujszekreny": "n1",
    "n2": "n2", "megln2": "n2", "meglevon2szekreny": "n2", "meglevoszekreny": "n2",
    "oszlop": "oszlop", "vilanyoszlop": "oszlop", "villanyoszlop": "oszlop", "osz": "oszlop",
    "akna": "akna", "megszakito": "akna", "msz": "akna",
    "aknab": "aknab", "aknak": "aknab",
}
LANC = ("nyomvonal", "vedocso", "vedocso_marker", "marker", "n1", "n2")      # a nyomvonal láncába tartozó fajták
JELLEG = {"nyomvonal": "Nyomvonal töréspont", "vedocso": "Védőcső", "vedocso_marker": "Védőcső+marker",
          "marker": "Marker", "n1": "új N1 szekrény", "n2": "meglévő N2 szekrény"}
# szekrények és marker: az ajánlott jelkulcs blokkjai – (blokk, típusfelirat)
SZEKRENY = {"n1": ("TelefonSzekrenyEgyes", "N1"), "n2": ("TelefonSzekrenyKettes", "N2")}
MARKER_JEL = "TelefonMarker"
# a docx-sablonok helyőrzői ({{név}}): a projektadatok a bemérésből, a cég adatai a sablon\ceg.json-ból
SABLON = {k: "{{" + k + "}}" for k in ("projekt", "telepules", "hely", "munkaszam", "hossz", "kelt", "kezdes",
                                       "befejezes")}
# a cég és a közreműködők adatai a sablon\ceg.json-ban (gépenként; nincs a nyilvános tárolóban) – itt csak üres keret.
# ceg_fejlec: a fejlécben nagybetűs cégnév (alap: a cégnév nagybetűvel, a cégforma kisbetűvel); kelt_hely: a keltezés
# helye (alap: a székhely települése); muszer: a mérőműszer megnevezése.
CEG_ALAP = {"ceg": "", "ceg_cim": "", "megrendelo": "", "beruhazo": "", "bemero": "", "szerkeszto": "",
            "minosegtanusito": "", "ceg_fejlec": "", "kelt_hely": "", "muszer": "GNSS vevő", "igazolvany": "",
            "kamarai_szam": "", "muszer_gyariszam": ""}


def ceg_cserek(ceg):
    """A sablonok cég-helyőrzői és értékeik."""
    c = dict(CEG_ALAP)
    c.update({k: v for k, v in ceg.items() if v not in (None,)})
    if not c.get("ceg_fejlec"):
        c["ceg_fejlec"] = re.sub(r"\b(KFT|ZRT|NYRT|BT|KKT)\.", lambda m: m.group(1).capitalize() + ".", c["ceg"].upper())
    m = re.match(r"^(.*?)\s*(\d{4}\s.*)$", c.get("beruhazo") or "")
    c["beruhazo_nev"], c["beruhazo_cim"] = (m.group(1), m.group(2)) if m else (c.get("beruhazo") or "", "")
    if not c.get("kelt_hely"):
        m = re.search(r"\d{4}\s+([^,]+)", c.get("ceg_cim") or "")
        c["kelt_hely"] = m.group(1).strip() if m else ""
    return [("{{" + k + "}}", str(c.get(k) or "")) for k in ("ceg_fejlec", "ceg_cim", "ceg", "megrendelo", "beruhazo",
                                                           "bemero", "szerkeszto", "minosegtanusito", "kelt_hely",
                                                           "muszer", "beruhazo_nev", "beruhazo_cim", "igazolvany",
                                                           "kamarai_szam", "muszer_gyariszam")]
HONAP = ["január", "február", "március", "április", "május", "június", "július", "augusztus",
         "szeptember", "október", "november", "december"]

# lap: A1 álló, 1:500 (a mintarajz Layout1 méretei, mm)
VP_W, VP_H, LAP_OSZTAS, LAP_X0, LAP_Y0 = 806.65, 1098.81, 1035.45, 26.69, 9.57
M = 500
LAP_W, LAP_H = VP_W * M / 1000, VP_H * M / 1000          # 403,3 x 549,4 m
CIMKE_W, CIMKE_H = 177.62, 75.0


def norm(s):
    s = unicodedata.normalize("NFKD", s.strip().lower())
    return "".join(c for c in s if not unicodedata.combining(c) and not c.isspace())


def dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def yx(c):
    return (c["y"], c["x"])


def forgat(p, szog):
    c, s = math.cos(math.radians(szog)), math.sin(math.radians(szog))
    return (p[0] * c - p[1] * s, p[0] * s + p[1] * c)


# ----------------------------------------------------------------------------- beolvasás
class Hiba(Exception):
    """Felhasználónak szóló, a futást megállító hiba."""


def beolvas(path, warn, kod_extra=None, elvalaszto="auto", tizedes="auto"):
    """kod_extra: {mérési kód: fajta} – a beépített KODOK táblát egészíti ki / írja felül. elvalaszto / tizedes: az
    oszlopelválasztó és a tizedesjel („auto”: felismerés, lásd koordinata_olvaso)."""
    import koordinata_olvaso as KO
    kodok = dict(KODOK)
    kodok.update({norm(k): v for k, v in (kod_extra or {}).items() if v})
    raw = Path(path).read_text(encoding="utf-8-sig", errors="replace")
    elv, tiz = KO.felismer(raw.splitlines(), elvalaszto, tizedes)
    pts = []
    for ln, line in enumerate(raw.splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        parts = KO.bont(line, elv, tiz)
        try:
            y, x, z = (KO.szam(parts[i], tiz) for i in (1, 2, 3))
        except (ValueError, IndexError):
            if ln > 1:
                warn(f"{ln}. sor nem értelmezhető, kihagyva: {line}")
            continue
        kod = parts[4] if len(parts) > 4 else ""
        if y < x:                                   # EOV-ben mindig Y > X
            y, x = x, y
            warn(f"{parts[0]}. pont: Y<X volt, a két koordinátát felcseréltem")
        pts.append({"psz": parts[0], "y": y, "x": x, "z": z, "kod": kod, "fajta": kodok.get(norm(kod))})
    return pts


# ----------------------------------------------------------------------------- feldolgozás
def csoportok(pts, fajta, max_tav=3.0):
    """Egymás után mért, azonos fajtájú, térben összetartozó pontok csoportjai (oszlop, akna)."""
    out, cur = [], []
    for p in pts:
        if p["fajta"] != fajta:
            if cur:
                out.append(cur); cur = []
            continue
        if cur:
            c = (sum(q["y"] for q in cur) / len(cur), sum(q["x"] for q in cur) / len(cur))
            if dist(c, yx(p)) > max_tav:
                out.append(cur); cur = []
        cur.append(p)
    if cur:
        out.append(cur)
    return out


def kozep(g):
    n = len(g)
    return (sum(p["y"] for p in g) / n, sum(p["x"] for p in g) / n, sum(p["z"] for p in g) / n)


def korvonal(g):
    """Zárt körvonal csúcsai: mért sorrend, ha nem metszi önmagát, különben szög szerint rendezve."""
    v = [yx(p) for p in g]
    if len(v) >= 4:
        def ccw(a, b, c):
            return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        n, rossz = len(v), False
        for i in range(n):
            for j in range(i + 2, n):
                if (j + 1) % n == i:
                    continue
                a, b, c, d = v[i], v[(i + 1) % n], v[j], v[(j + 1) % n]
                if ccw(a, b, c) * ccw(a, b, d) < 0 and ccw(c, d, a) * ccw(c, d, b) < 0:
                    rossz = True
        if rossz:
            cy, cx = sum(p[0] for p in v) / n, sum(p[1] for p in v) / n
            v.sort(key=lambda p: math.atan2(p[1] - cx, p[0] - cy))
    return v


def akna_jel(g):
    """A mért akna jelkulcsa: (blokknév, középpont (y, x), forgatás fokban). Kerek, ha legalább 5 pont egy körön van
    (a középponttól mért távolságok szórása az átlag 15%-a alatt), egyébként szögletes, a leghosszabb oldal irányában."""
    v = korvonal(g)
    c = (sum(p[0] for p in v) / len(v), sum(p[1] for p in v) / len(v))
    r = [dist(c, p) for p in v]
    atl = sum(r) / len(r)
    if len(v) >= 5 and atl > 0 and math.sqrt(sum((x - atl) ** 2 for x in r) / len(r)) < 0.15 * atl:
        return "AknaKerek", c, 0.0
    if len(v) < 2:
        return "AknaNegyszogletes", c, 0.0
    oldal = max(((v[i], v[(i + 1) % len(v)]) for i in range(len(v))), key=lambda e: dist(*e))
    rot = math.degrees(math.atan2(oldal[1][1] - oldal[0][1], oldal[1][0] - oldal[0][0])) % 90
    return "AknaNegyszogletes", c, rot


def feldolgoz(pts, csatl_tav, kezdo, warn):
    oszlopok = [{"tip": "oszlop", "g": g, "c": kozep(g)} for g in csoportok(pts, "oszlop")]
    for o in oszlopok:
        o["r"] = sum(dist(o["c"], yx(p)) for p in o["g"]) / len(o["g"]) if len(o["g"]) > 1 else 0.15
        if len(o["g"]) < 3:
            warn(f"oszlop a {o['g'][0]['psz']}. pontnál csak {len(o['g'])} pontból áll – a középpont bizonytalan")
    aknak = [{"tip": "akna", "g": g, "c": kozep(g)} for g in csoportok(pts, "akna")]
    for a in aknak:
        if len(a["g"]) != 4:
            warn(f"akna a {a['g'][0]['psz']}. pontnál {len(a['g'])} pontból áll (4 sarok az elvárt)")
    kulso = csoportok(pts, "aknab")
    objektumok = oszlopok + aknak

    # láncok: egymás után mért nyomvonal/védőcső/marker/szekrény pontok
    lancok, cur = [], []
    for p in pts:
        if p["fajta"] in LANC:
            cur.append({"y": p["y"], "x": p["x"], "z": p["z"], "fajta": p["fajta"], "jelleg": JELLEG[p["fajta"]],
                        "obj": None, "meres": p["psz"], "csomo": p["fajta"] in SZEKRENY})
        elif cur:
            lancok.append(cur); cur = []
    if cur:
        lancok.append(cur)

    # a lánc két vége a közeli (több pontból mért) oszlop/akna középpontjához kötve
    obj_csp = {}
    for lanc in lancok:
        for veg in (0, -1):
            if lanc[veg]["csomo"]:
                continue
            p = yx(lanc[veg])
            jo = min(objektumok, key=lambda o: dist(o["c"], p), default=None)
            if jo and dist(jo["c"], p) <= csatl_tav:
                k = id(jo)
                if k not in obj_csp:
                    hol = "kezdete" if veg == 0 else "vége"
                    obj_csp[k] = {"y": jo["c"][0], "x": jo["c"][1], "z": jo["c"][2], "obj": jo, "meres": None,
                                  "fajta": jo["tip"], "csomo": True,
                                  "jelleg": f"Oszlop (nyomvonal {hol})" if jo["tip"] == "oszlop" else "új megszakító"}
                if veg == 0:
                    lanc.insert(0, obj_csp[k])
                else:
                    lanc.append(obj_csp[k])
            else:
                lanc[veg]["csomo"] = True
                warn(f"a nyomvonal {'eleje' if veg == 0 else 'vége'} ({lanc[veg]['meres']}. mért pont) nem szekrény, "
                     f"és {csatl_tav} m-en belül nincs oszlop/akna")

    csomopontok = []
    for lanc in lancok:
        for c in lanc:
            if not any(c is d for d in csomopontok):
                csomopontok.append(c)
    for i, c in enumerate(csomopontok):
        c["n"] = kezdo + i

    # szakaszok szekrénytől szekrényig; védőcső-szakaszok
    szakaszok, vedocsovek = [], []
    for lanc in lancok:
        s = [lanc[0]]
        for c in lanc[1:]:
            s.append(c)
            if c["csomo"]:
                szakaszok.append(s); s = [c]
        if len(s) > 1:
            szakaszok.append(s)
        v = []
        for c in lanc + [None]:
            if c is not None and c["fajta"] in ("vedocso", "vedocso_marker"):
                v.append(c)
            else:
                if len(v) > 1:
                    vedocsovek.append(v)
                elif len(v) == 1 and v[0]["fajta"] == "vedocso":
                    warn(f"{v[0]['n']}. pont: egyedülálló védőcső-pont (nincs párja) – védőcső nem rajzolható")
                v = []
    return {"oszlopok": oszlopok, "aknak": aknak, "kulso": kulso, "lancok": lancok, "csomopontok": csomopontok,
            "szakaszok": szakaszok, "vedocsovek": vedocsovek}


def hossz2d(lanc):
    return sum(dist(yx(a), yx(b)) for a, b in zip(lanc, lanc[1:]))


def hossz3d(lanc):
    return sum(math.sqrt((a["y"] - b["y"]) ** 2 + (a["x"] - b["x"]) ** 2 + (a["z"] - b["z"]) ** 2)
               for a, b in zip(lanc, lanc[1:]))


def irany(lanc, i):
    """A nyomvonal iránya (fok) a lánc i. pontjában."""
    e, u = lanc[max(i - 1, 0)], lanc[min(i + 1, len(lanc) - 1)]
    return math.degrees(math.atan2(u["x"] - e["x"], u["y"] - e["y"]))


def felezo(lanc):
    """A lánc hossz szerinti felezőpontja és az ottani irány."""
    fel, ossz = hossz2d(lanc) / 2, 0
    for p, q in zip(lanc, lanc[1:]):
        d = dist(yx(p), yx(q))
        if d > 0 and ossz + d >= fel:
            t = (fel - ossz) / d
            return ((p["y"] + t * (q["y"] - p["y"]), p["x"] + t * (q["x"] - p["x"])),
                    math.degrees(math.atan2(q["x"] - p["x"], q["y"] - p["y"])))
        ossz += d
    return yx(lanc[0]), 0.0


def olvashato(szog):
    szog = (szog + 180) % 360 - 180
    return szog + 180 if szog <= -90 else szog - 180 if szog > 90 else szog


# ----------------------------------------------------------------------------- lapkiosztás
def cimke_utkozes(surun, c, alfa):
    """Hány nyomvonal-mintapont esik a lap jobb alsó sarkában lévő címke alá."""
    x0, y1 = LAP_W / 2 - CIMKE_W * M / 1000 - 5, -LAP_H / 2 + CIMKE_H * M / 1000 + 5
    db = 0
    for p in surun:
        u, v = forgat((p[0] - c[0], p[1] - c[1]), -alfa)
        if x0 < u < LAP_W / 2 and -LAP_H / 2 < v < y1:
            db += 1
    return db


def lapkiosztas(pontok, ratak=20.0):
    """A1 álló, 1:500 lapok a nyomvonal mentén: mohó módon a lehető legtöbb pont egy lapra, 10°-onként forgatva.
    Vissza: [(középpont(y,x), a lap vízszintes tengelyének iránya fokban)]"""
    szogek = [0] + [s * k for k in range(10, 91, 10) for s in (1, -1)][:-1]
    surun = []                                      # a nyomvonal 5 m-enként mintavételezve (címke-ütközéshez)
    for p, q in zip(pontok, pontok[1:]):
        k = max(1, int(dist(p, q) // 5))
        surun += [(p[0] + (q[0] - p[0]) * t / k, p[1] + (q[1] - p[1]) * t / k) for t in range(k)]
    surun.append(pontok[-1])
    lapok, i, n = [], 0, len(pontok)
    while True:
        legjobb = None
        for a in szogek:
            umin = umax = vmin = vmax = None
            j, dobozok = i, {}
            while j < n:
                u, v = forgat(pontok[j], -a)
                nu0, nu1 = (u, u) if umin is None else (min(umin, u), max(umax, u))
                nv0, nv1 = (v, v) if vmin is None else (min(vmin, v), max(vmax, v))
                if nu1 - nu0 > LAP_W - 2 * ratak or nv1 - nv0 > LAP_H - 2 * ratak:
                    break
                umin, umax, vmin, vmax = nu0, nu1, nv0, nv1
                j += 1
                dobozok[j] = (umin, umax, vmin, vmax)
            # Jelöltek: a lehető legtöbb pont, de ha a címke alá nyomvonal kerülne, a lapot elcsúsztatjuk a tartalomhoz
            # képest (a címke sarka távolodik tőle), 180°-kal átfordítjuk, vagy néhány ponttal kevesebbet teszünk rá.
            for jj in range(j, max(i, j - 5), -1):
                u0, u1, v0, v1 = dobozok[jj]
                kozep = ((u0 + u1) / 2, (v0 + v1) / 2)
                for a2, bu, bv in ((a, u0 - ratak + LAP_W / 2, v1 + ratak - LAP_H / 2),
                                   (a + 180, u1 + ratak - LAP_W / 2, v0 - ratak + LAP_H / 2)):
                    for cu, cv in (kozep, (bu, kozep[1]), (kozep[0], bv), (bu, bv)):
                        c = forgat((cu, cv), a)
                        utk = cimke_utkozes(surun, c, a2)
                        if utk and jj < j:
                            continue                # kevesebb pontot csak ütközésmentes lapért érdemes feltenni
                        jel = (utk == 0, jj, -utk)
                        if legjobb is None or jel > legjobb[0]:
                            legjobb = (jel, a2, c, jj)
        _, a, c, j = legjobb
        lapok.append((c, a))
        if j >= n:
            return lapok
        i = max(j - 1, i + 1)             # a következő lap az utolsó ráfért ponttól indul (átfedés)


def eov_szelveny_500(y, x):
    col, row = int((y - 384000) // 48000), int((x - 32000) // 32000)
    y0, x0, w, h, d = 384000 + col * 48000, 32000 + row * 32000, 48000.0, 32000.0, ""
    for _ in range(7):
        w, h = w / 2, h / 2
        kelet, eszak = y >= y0 + w, x >= x0 + h
        d += str((1 if eszak else 3) + (1 if kelet else 0))
        y0 += w if kelet else 0
        x0 += h if eszak else 0
    return f"{row}{col}-{d[:3]}-{d[3:]}"


# ----------------------------------------------------------------------------- DXF
def blokk(msp, doc, nev, pos, layer, attr=None, rot=0.0, lepte=0.5, warn=None):
    if nev not in doc.blocks:
        if warn:
            warn(f"a sablonban nincs '{nev}' blokk – az ilyen elemek kimaradtak a rajzból")
        return None
    r = msp.add_blockref(nev, pos, dxfattribs={"layer": layer, "xscale": lepte, "yscale": lepte, "zscale": lepte,
                                               "rotation": rot})
    if attr is not None:
        r.add_auto_attribs(attr)
    return r


def szoveg(lay, t, pos, h, layer, style, align=TextEntityAlignment.LEFT, rot=0):
    e = lay.add_text(t, height=h, rotation=rot, dxfattribs={"layer": layer, "style": style})
    e.set_placement(pos, align=align)
    return e


def cimke(ps, ox, oy, adat, lap, lapdb, st):
    """Címke a lap jobb alsó sarkában (a mintarajz elrendezése, a saját cég adataival)."""
    L = "0"
    def vonal(a, b):
        ps.add_line((ox + a[0], oy + a[1]), (ox + b[0], oy + b[1]), dxfattribs={"layer": L})
    def t(s, x, y, h, al=TextEntityAlignment.LEFT):
        if s:
            szoveg(ps, s, (ox + x, oy + y), h, L, st, al)
    W, H, c = CIMKE_W, CIMKE_H, adat["ceg"]
    ps.add_lwpolyline([(ox, oy), (ox + W, oy), (ox + W, oy + H), (ox, oy + H)], close=True, dxfattribs={"layer": L})
    for y in (10, 15, 40, 56):
        vonal((0, y), (140 if y < 56 else W, y))
    vonal((140, 0), (140, 56)); vonal((45, 0), (45, 10)); vonal((90, 0), (90, 10))
    for y in (10, 26, 36, 46):
        vonal((140, y), (W, y))
    t(c["ceg"], 3, 62, 6); t(c["ceg_cim"], 3, 58, 2.5)
    t("Megrendelő:", 2.4, 52, 2.5); t(c["megrendelo"], 2.4, 46, 3.5); t(c["beruhazo"], 2.4, 41.8, 2.5)
    t(adat["telepules"], 70, 34, 3.5, TextEntityAlignment.CENTER)
    t(adat["projekt"], 70, 28, 3.5, TextEntityAlignment.CENTER)
    t("Geodéziai bemérés", 70, 22, 3.0, TextEntityAlignment.CENTER)
    t("A geodéziai bemérés a természetbeni állapotot ábrázolja és megfelel a 324/2013. (VIII. 29.) "
      "Korm. rendeletben foglalt tartalmi és pontossági előírásoknak.", 1.5, 11.6, 1.5)
    t("Bemérő:", 1.4, 6.4, 2.5); t(c["bemero"], 1.4, 2.5, 2.5)
    t("Szerkesztette:", 46.4, 6.4, 2.5); t(c["szerkeszto"], 46.4, 2.5, 2.5)
    t("Minőségtanúsító:", 91.4, 6.4, 2.5); t(c["minosegtanusito"], 91.4, 2.5, 2.5)
    t("Állománynév:", 141.6, 52.4, 2.0); t(adat["allomany"], 144, 48, 2.0)
    t("Munkaszám:", 141.6, 42.4, 2.0); t(adat["munkaszam"], 144, 38, 2.5)
    t("Méretarány:", 141.6, 32.4, 2.0); t(f"1:{M}", 144, 28, 2.5)
    t("Kelt:", 141.6, 22.4, 2.0); t(adat["kelt_d"].strftime("%Y.%m.%d."), 144, 15, 2.5)
    t("Rajzszám:", 141.6, 6.6, 2.0); t(f"{lap}/{lapdb}", 158.8, 1.6, 4.5, TextEntityAlignment.CENTER)


def dxf_keszit(a, pts, adat, sablon_dxf, alapterkep, ki, warn):
    if not Path(sablon_dxf).exists():
        raise Hiba(f"Hiányzik a rajzsablon: {sablon_dxf}  (előállítás: python sablon_keszit.py)")
    doc = ezdxf.readfile(sablon_dxf)
    msp = doc.modelspace()
    if alapterkep:
        from ezdxf import xref
        try:
            src = ezdxf.readfile(alapterkep)
            xref.load_modelspace(src, doc, conflict_policy=xref.ConflictPolicy.KEEP)
            print(f"  alaptérkép/szakági terv: {len(msp)} elem átvéve")
        except Exception as e:                      # az alaptérkép hibája ne akassza meg a dokumentációt
            warn(f"az alaptérképet nem sikerült átvenni ({type(e).__name__}: {e}) – a rajz alaptérkép nélkül készült")
    for nev, szin in (("ALEP_CSO", 110), ("ALEP_MEGIRAS", 111), ("ALEP_MEGSZAKITO", 50), ("NUM_PONT", 1),
                      ("VEDELEM", 1), ("VEDELEM_MEGIRAS", 1), ("OSZLOP", 7), ("PAPÍRTÉR", 70), ("Terv_leág", 4),
                      ("PSZ_INFO", 2)):
        if nev not in doc.layers:
            doc.layers.add(nev, color=szin)
    st = "Arial" if "Arial" in doc.styles else "Standard"

    # nyomvonal szakaszonként + megírás
    for s in a["szakaszok"]:
        msp.add_lwpolyline([yx(c) for c in s], dxfattribs={"layer": "ALEP_CSO"})
        mid, ir = felezo(s)
        ir = olvashato(ir)
        e, n = forgat((1, 0), ir), forgat((0, 1), ir)
        pos = (mid[0] - e[0] * 5 + n[0] * 0.8, mid[1] - e[1] * 5 + n[1] * 0.8)
        blokk(msp, doc, "0102", pos, "ALEP_MEGIRAS", {"V1": f"{adat['cso_db']} ", "V2": adat["cso_tip"],
              "V3": adat["cso_atm"], "V4": f"{hossz2d(s):.1f}"}, rot=ir, warn=warn)

    # számozott pontok, szekrények, markerek
    hianyzo = set()
    def w1(msg):
        if msg not in hianyzo:
            hianyzo.add(msg); warn(msg)
    for lanc in a["lancok"]:
        for i, c in enumerate(lanc):
            if c.get("rajzolva"):
                continue
            c["rajzolva"] = True
            blokk(msp, doc, "1106", yx(c), "NUM_PONT", {"V1": str(c["n"]), "V2": f"{c['z']:.3f}"}, warn=w1)
            if c["fajta"] in SZEKRENY:
                nev, tipus = SZEKRENY[c["fajta"]]
                ir = irany(lanc, i) % 360
                blokk(msp, doc, nev, yx(c), "ALEP_MEGSZAKITO", rot=ir, warn=w1)
                # a típus (N1/N2) felirata a jel mellé, olvasható irányban
                o = olvashato(ir)
                n_ = forgat((0, 1), o)
                szoveg(msp, tipus, (c["y"] + n_[0] * 1.2, c["x"] + n_[1] * 1.2), 1.0, "ALEP_MEGIRAS", st,
                       TextEntityAlignment.MIDDLE_CENTER, rot=o)
            if c["fajta"] in ("marker", "vedocso_marker"):
                blokk(msp, doc, MARKER_JEL, yx(c), "VEDELEM", warn=w1)

    # védőcsövek + megírás
    van_ml = any(nev.upper() == "VEDOCSO" for nev, _ in doc.mline_styles)
    for v in a["vedocsovek"]:
        vp = [yx(c) for c in v]
        if van_ml:
            msp.add_mline(vp, dxfattribs={"layer": "VEDELEM", "style_name": "VEDOCSO", "justification": 1})
        else:
            msp.add_lwpolyline(vp, dxfattribs={"layer": "VEDELEM", "const_width": 0.3})
        mid, ir = felezo(v)
        ir = olvashato(ir)
        e, n = forgat((1, 0), ir), forgat((0, 1), ir)
        pos = (mid[0] - e[0] * 6 - n[0] * 2.6, mid[1] - e[1] * 6 - n[1] * 2.6)
        blokk(msp, doc, "0601", pos, "VEDELEM_MEGIRAS", {"V1": adat["vcs"][0], "V2": adat["vcs"][1],
              "V3": f"{hossz2d(v):.1f}", "V4": adat["vcs"][2]}, rot=ir, warn=w1)

    # több pontból mért objektumok és a nyers sarokpontjaik
    for o in a["oszlopok"]:
        msp.add_circle(o["c"][:2], o["r"], dxfattribs={"layer": "OSZLOP"})
    for g in [ak["g"] for ak in a["aknak"]] + a["kulso"]:
        msp.add_lwpolyline(korvonal(g), close=True, dxfattribs={"layer": "ALEP_MEGSZAKITO"})
        # a mért akna helyére az ajánlott akna-jelkulcs (szögletes vagy kerek), az akna tájolásával
        nev, pos, rot = akna_jel(g)
        blokk(msp, doc, nev, pos, "ALEP_MEGSZAKITO", rot=rot, warn=w1)
    for p in pts:
        if p["fajta"] not in LANC:
            blokk(msp, doc, "PSZ_INFO", yx(p), "PSZ_INFO",
                  {"PONTSZÁM": p["psz"], "PONTKÓD": p["kod"], "MAGASSÁG": f"{p['z']:.3f}"}, lepte=0.25, warn=w1)

    # lapok: modelltéri keret + felirat + északjel, papírtéri nézetablak + keret + címke
    ps = next(l for l in doc.layouts if l.name != "Model")
    lapok = lapkiosztas([yx(c) for c in a["csomopontok"]])
    for k, (c, alfa) in enumerate(lapok):
        sarok = [(c[0] + d[0], c[1] + d[1]) for d in (forgat(q, alfa) for q in
                 ((-LAP_W / 2, -LAP_H / 2), (LAP_W / 2, -LAP_H / 2), (LAP_W / 2, LAP_H / 2), (-LAP_W / 2, LAP_H / 2)))]
        msp.add_lwpolyline(sarok, close=True, dxfattribs={"layer": "PAPÍRTÉR"})
        szoveg(msp, f"{adat['telepules']} Nyv{k + 1:02d}.", sarok[3], 20, "PAPÍRTÉR", st, rot=alfa)
        ox, oy = LAP_X0 + k * LAP_OSZTAS, LAP_Y0
        blokk(ps, doc, "Éjel", (ox + VP_W - 45, oy + VP_H - 45), "Terv_leág", rot=(-alfa) % 360, lepte=1.0, warn=w1)
        ps.add_viewport(center=(ox + VP_W / 2, oy + VP_H / 2), size=(VP_W, VP_H), view_center_point=(0, 0),
                        view_height=LAP_H, status=k + 2,
                        dxfattribs={"view_target_point": (c[0], c[1], 0), "view_twist_angle": (-alfa) % 360,
                                    "layer": "0"})
        ps.add_lwpolyline([(ox, oy), (ox + VP_W, oy), (ox + VP_W, oy + VP_H), (ox, oy + VP_H)], close=True,
                          dxfattribs={"layer": "0"})
        cimke(ps, ox + VP_W - CIMKE_W, oy, adat, k + 1, len(lapok), st)
    import sablonok as SB
    SB.dxf_semleges(doc)                          # nincs „ezdxf” mentő/létrehozó jelölés a rajzban
    doc.saveas(ki)
    return lapok


# ----------------------------------------------------------------------------- XLSX
def xlsx_keszit(a, pts, adat, ki):
    from openpyxl import Workbook
    from openpyxl.styles import Font
    wb = Workbook()
    ws = wb.active
    ws.title = "Koordináta lista"
    for i, t in enumerate((adat["telepules"], adat["projekt"], "Geodéziai bemérés – koordináta lista"), 1):
        ws.cell(i, 1, t).font = Font(bold=True, size=12)
    ws.cell(5, 1, f"Munkaszám: {adat['munkaszam']}")
    ws.cell(5, 4, f"Kelt: {adat['kelt']}")
    for j, t in enumerate(("Pontszám", "Y", "X", "M", "Jelleg"), 1):
        ws.cell(7, j, t).font = Font(bold=True)
    for i, c in enumerate(a["csomopontok"], 8):
        ws.cell(i, 1, c["n"])
        for j, k in enumerate(("y", "x"), 2):
            ws.cell(i, j, round(c[k], 2)).number_format = "0.00"
        ws.cell(i, 4, round(c["z"], 3)).number_format = "0.000"
        ws.cell(i, 5, c["jelleg"])
    for col, w in zip("ABCDE", (10, 14, 14, 10, 26)):
        ws.column_dimensions[col].width = w
    w2 = wb.create_sheet("Mérés")
    w2.append(["Pontszam", "Y (EOV)", "X (EOV)", "Z (mBf)", "Kod"])
    for p in pts:
        w2.append([int(p["psz"]) if p["psz"].isdigit() else p["psz"], p["y"], p["x"], p["z"], p["kod"]])
    import sablonok as SB
    SB.xlsx_ment(wb, ki)                          # szerző/alkalmazásnév („openpyxl”) nélkül


# ----------------------------------------------------------------------------- DOCX (sablon-kitöltés)
P_RE = re.compile(r"<w:p(?:\s[^>]*)?(?<!/)>.*?</w:p>", re.S)     # önzáró <w:p …/> nem nyit bekezdést
T_RE = re.compile(r"(<w:t)([^>]*)(>)([^<]*)(</w:t>)")


def bekezdes_szoveg(p):
    return "".join(m.group(4) for m in T_RE.finditer(p))


def bekezdes_beallit(p, uj):
    n = [0]

    def rep(m):
        n[0] += 1
        return f'<w:t xml:space="preserve">{escape(uj) if n[0] == 1 else ""}</w:t>'
    return T_RE.sub(rep, p)


def docx_kitolt(sablon, ki, cserek, sorok=None):
    """A docx-sablon kitöltése. A sablon képei (aláírás, bélyegző) helyett a sablon/kepek/<sablon>_<kép> fájl
    kerül a dokumentumba, ha van ilyen (gépenként; a nyilvános sablonban üres kép áll a helyén)."""
    zin = zipfile.ZipFile(sablon)
    kepek = Path(sablon).parent / "kepek"
    with zipfile.ZipFile(ki, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename.startswith("word/media/"):
                sajat = kepek / f"{Path(sablon).stem}_{Path(item.filename).name}"
                if sajat.is_file():
                    data = sajat.read_bytes()
            if item.filename.startswith("word/") and item.filename.endswith(".xml"):
                x = data.decode("utf-8")
                if sorok is not None and item.filename == "word/document.xml":
                    trs = list(re.finditer(r"<w:tr[ >].*?</w:tr>", x, re.S))
                    adatsor = [m for m in trs if re.fullmatch(r"\d+", bekezdes_szoveg(
                        (re.search(r"<w:tc>.*?</w:tc>", m.group(0), re.S) or m).group(0)).strip())]
                    if adatsor:
                        minta = adatsor[0].group(0)
                        ujak = []
                        for sor in sorok:
                            it = iter(sor)
                            ujak.append(re.sub(r"<w:tc>.*?</w:tc>", lambda m: P_RE.sub(
                                lambda pm, v=next(it, ""): bekezdes_beallit(pm.group(0), v), m.group(0), count=1),
                                minta, flags=re.S))
                        x = x[:adatsor[0].start()] + "".join(ujak) + x[adatsor[-1].end():]

                def futam(m):                         # előbb futamonként: a formázás, sortörés megmarad
                    s = unescape(m.group(4))
                    u = s
                    for regi, uj in cserek:
                        u = u.replace(regi, uj)
                    if u == s:
                        return m.group(0)
                    return f'{m.group(1)} xml:space="preserve"{m.group(3)}{escape(u)}{m.group(5)}'
                x = T_RE.sub(futam, x)

                def prep(m):                              # ami több futamra szakadt: bekezdés szinten
                    p = m.group(0)
                    t = bekezdes_szoveg(p)
                    u = t
                    for regi, uj in cserek:
                        u = u.replace(regi, uj)
                    return bekezdes_beallit(p, u) if u != t else p
                data = P_RE.sub(prep, x).encode("utf-8")
            zout.writestr(item, data)


def hu(v, n):
    return f"{v:.{n}f}".replace(".", ",")


def ev_honap_nap(d):
    return f"{d.year}. év {HONAP[d.month - 1]} {d.day}. nap"


def hosszu_datum(d):
    return f"{d.year}. {HONAP[d.month - 1]} {d.day}."


# ----------------------------------------------------------------------------- ellenőrzés
def ellenorzes(a, pts, adat, lapok, figy):
    cs = a["csomopontok"]
    db = {j: sum(1 for c in cs if c["jelleg"] == j) for j in dict.fromkeys(c["jelleg"] for c in cs)}
    out = [f"BEMÉRÉS ELLENŐRZÉSE – {adat['telepules']} – {adat['kelt']}", "=" * 64,
           f"Mért pontok: {len(pts)} db   |   számozott pontok: {len(cs)} db ({cs[0]['n']}–{cs[-1]['n']})",
           "Jelleg szerint: " + ", ".join(f"{k}: {v}" for k, v in db.items()),
           f"Nyomvonalhossz (vízszintes): {adat['hossz']:.1f} m   |   ferde: {sum(hossz3d(l) for l in a['lancok']):.1f} m",
           f"Védőcső: {len(a['vedocsovek'])} db, összesen {sum(hossz2d(v) for v in a['vedocsovek']):.1f} m",
           f"Lapok: {len(lapok)} db A1 álló, 1:{M}   |   EOV 1:500 szelvények: "
           + ", ".join(sorted({eov_szelveny_500(c['y'], c['x']) for c in cs}))]
    ism = sorted({p["kod"] for p in pts if not p["fajta"]})
    if ism:
        figy.append(f"ismeretlen mérési kód (nem került a rajzra és a jegyzékbe): {', '.join(ism)}")
    for p in pts:
        if not (384000 <= p["y"] <= 960000 and 32000 <= p["x"] <= 384000):
            figy.append(f"{p['psz']}. mért pont kívül esik az EOV tartományán")
        if not (70 <= p["z"] <= 1020):
            figy.append(f"{p['psz']}. mért pont magassága ({p['z']:.3f}) nem hihető balti magasság")
    racs = {}
    for p in pts:
        racs.setdefault((round(p["y"], 1), round(p["x"], 1)), []).append(p)
    for g in racs.values():
        for i, p in enumerate(g):
            for q in g[i + 1:]:
                if dist(yx(p), yx(q)) < 0.02:
                    figy.append(f"{p['psz']}. és {q['psz']}. mért pont 2 cm-en belül van (duplikátum?)")
    for o in a["oszlopok"] + a["aknak"]:
        zs = [p["z"] for p in o["g"]]
        if max(zs) - min(zs) > 0.25:
            figy.append(f"{o['tip']} ({o['g'][0]['psz']}–{o['g'][-1]['psz']}. mért pont): a magasságok "
                        f"{max(zs) - min(zs):.2f} m-t szórnak – az átlagmagasság bizonytalan")
    out += ["", "Szakaszok (szekrénytől szekrényig):", "   pontok        hossz [m]   pont db"]
    for s in a["szakaszok"]:
        out.append(f"   {s[0]['n']:>5}–{s[-1]['n']:<5} {hossz2d(s):10.1f} {len(s):8}")
    for lanc in a["lancok"]:
        for p, q in zip(lanc, lanc[1:]):
            d = dist(yx(p), yx(q))
            dz = q["z"] - p["z"]
            vcs = p["fajta"].startswith("vedocso") and q["fajta"].startswith("vedocso")
            if d < 0.05:
                figy.append(f"{p['n']}–{q['n']}. pont között a szakasz rövidebb 5 cm-nél")
            elif not (p["csomo"] or q["csomo"]) and d > 0.5 and abs(dz) / d > 0.35:
                figy.append(f"{p['n']}–{q['n']}. pont között {dz / d * 100:.0f}% a lejtés ({dz:+.2f} m / {d:.2f} m) – "
                            f"magassági hiba lehet")
            elif not (p["csomo"] or q["csomo"]) and abs(dz) > 1.5:
                figy.append(f"{p['n']}–{q['n']}. pont között {dz:+.2f} m a magasságkülönbség – magassági hiba lehet")
            if d > 60 and not vcs:
                figy.append(f"{p['n']}–{q['n']}. pont között {d:.1f} m a töréspont-távolság – hiányzó töréspont?")
    out += ["", "FIGYELMEZTETÉSEK:" if figy else "Figyelmeztetés nincs."] + [f"  ! {f}" for f in figy]
    return "\n".join(out)


# ----------------------------------------------------------------------------- main
def datum(s):
    return datetime.datetime.strptime(s.strip().rstrip("."), "%Y.%m.%d").date()


def main():
    ap = argparse.ArgumentParser(description="Geodéziai bemérési dokumentáció generátor")
    ap.add_argument("meres", help="mérési txt/csv: Point Name,E,N,Elev,Code")
    ap.add_argument("--telepules", required=True)
    ap.add_argument("--projekt", help="projekt neve (alap: '<település> – optikai alépítmény hálózat építése')")
    ap.add_argument("--hely", help="a bemérés helye (alap: '<település>, belterülete')")
    ap.add_argument("--munkaszam", default="..../" + str(datetime.date.today().year))
    ap.add_argument("--kelt", type=datum, default=datetime.date.today(), help="ÉÉÉÉ.HH.NN (alap: ma)")
    ap.add_argument("--kezdes", type=datum, help="munka kezdete ÉÉÉÉ.HH.NN (alap: kelt)")
    ap.add_argument("--befejezes", type=datum, help="munka vége ÉÉÉÉ.HH.NN (alap: kelt)")
    ap.add_argument("--alapterkep", help="szakági terv / alaptérkép DXF, amelybe a bemérés kerül")
    ap.add_argument("--kezdo-pontszam", type=int, default=1)
    ap.add_argument("--cso", default="2,LPE,40", help="alépítmény megírása: darab,típus,átmérő")
    ap.add_argument("--vedocso", default="KPE,110,26", help="védőcső megírása: típus,átmérő,utolsó mező")
    ap.add_argument("--csatl-tav", type=float, default=2.5, help="nyomvonalvég–oszlop/akna csatlakozási távolság [m]")
    ap.add_argument("--sablon", default=str(HERE / "sablon"), help="sablonmappa (alapsablonok, ceg.json)")
    ap.add_argument("--sajat-sablon", help="adatmappa, amelynek sablon_sajat almappájában a saját sablonok vannak")
    ap.add_argument("--ki", help="kimeneti mappa (alap: a mérési fájl mellett 'bemeresi_dokumentacio_<település>')")
    o = ap.parse_args()
    o.kod_extra = None
    try:
        keszit(o)
    except Hiba as e:
        sys.exit(str(e))


def hasonlo_kod(kod, kod_extra=None, kuszob=0.75):
    """Elgépelt mérési kód javaslata (pl. „OSZLPO” → „oszlop”): a legjobban hasonlító ismert kód és a fajtája,
    vagy None. Csak javaslat – a kezelő hagyja jóvá."""
    import difflib
    n = norm(kod or "")
    if not n or n in KODOK or (kod_extra and kod in kod_extra):
        return None
    ismert = {k: v for k, v in KODOK.items() if v is not None}
    for k, v in (kod_extra or {}).items():
        if v:
            ismert.setdefault(norm(k), v)
    legjobb, pont = None, 0.0
    for k in ismert:
        if len(k) < 3:
            continue
        r = difflib.SequenceMatcher(None, n, k).ratio()
        if sorted(n) == sorted(k) and len(n) >= 4:          # betűcsere (OSZLPO ↔ OSZLOP)
            r = max(r, 0.9)
        if r > pont:
            legjobb, pont = k, r
    return (legjobb, ismert[legjobb], round(pont, 2)) if legjobb and pont >= kuszob else None


def elemez(meres, kod_extra=None, csatl_tav=2.5, kezdo=1, elvalaszto="auto", tizedes="auto", kizar=None):
    """Beolvasás + feldolgozás rajz nélkül (előnézethez, ellenőrzéshez). kizar: kihagyandó pontszámok (pl. a gyenge
    GNSS-minőségűek). Vissza: pts, a, figyelmeztetések."""
    figy = []
    pts = beolvas(meres, figy.append, kod_extra, elvalaszto, tizedes)
    if kizar:
        ki = [p["psz"] for p in pts if p["psz"] in kizar]
        pts = [p for p in pts if p["psz"] not in kizar]
        if ki:
            figy.append(f"{len(ki)} gyenge GNSS-minőségű pont kihagyva: " + ", ".join(ki[:30]) + (" …" if len(ki) > 30 else ""))
    if not pts:
        raise Hiba("A mérési fájlban nem találtam pontot.")
    a = feldolgoz(pts, csatl_tav, kezdo, figy.append)
    return pts, a, figy


def keszit(o):
    """A teljes dokumentáció elkészítése. o: a parancssori kapcsolóknak megfelelő mezők (+ kod_extra).
    Vissza: {'ki': kimeneti mappa, 'dxf': rajz, 'jelentes': szöveg}"""
    pts, a, figy = elemez(o.meres, getattr(o, "kod_extra", None), o.csatl_tav, o.kezdo_pontszam,
                          getattr(o, "elvalaszto", "auto") or "auto", getattr(o, "tizedes", "auto") or "auto",
                          getattr(o, "kizar", None))
    if not a["lancok"]:
        raise Hiba("Nincs nyomvonal-pont a mérésben – kódok: " + ", ".join(sorted({p['kod'] for p in pts})))
    T, sab = o.telepules, Path(o.sablon)
    sab.mkdir(parents=True, exist_ok=True)              # friss telepítésben / klónban még nincs sablonmappa
    ceg = dict(CEG_ALAP)
    if (sab / "ceg.json").exists():
        ceg.update(json.loads((sab / "ceg.json").read_text(encoding="utf-8-sig")))
    else:
        (sab / "ceg.json").write_text(json.dumps(ceg, ensure_ascii=False, indent=2), encoding="utf-8")
    cso, vcs = [s.strip() for s in o.cso.split(",")], [s.strip() for s in o.vedocso.split(",")]
    if len(cso) != 3 or len(vcs) != 3:
        raise Hiba("A cső és a védőcső megírása három, vesszővel elválasztott mezőt vár")
    H = sum(hossz2d(l) for l in a["lancok"])
    adat = {"telepules": T, "projekt": o.projekt or f"{T} – optikai alépítmény hálózat építése",
            "hely": o.hely or f"{T}, belterülete", "munkaszam": o.munkaszam, "kelt_d": o.kelt,
            "kelt": hosszu_datum(o.kelt), "hossz": H, "ceg": ceg, "allomany": f"szakag_{T}",
            "cso_db": cso[0], "cso_tip": cso[1], "cso_atm": cso[2], "vcs": vcs}
    ki = Path(o.ki) if o.ki else Path(o.meres).resolve().parent / f"bemeresi_dokumentacio_{T}"
    ki.mkdir(parents=True, exist_ok=True)

    print(f"{len(pts)} mért pont, {len(a['csomopontok'])} számozott pont, nyomvonalhossz {H:.1f} m")
    import sablonok as SB                      # saját sablon (adatmappa\sablon_sajat), ha van; különben az alap
    sajat = getattr(o, "sajat_sablon", None)
    dxf_sab, honnan = SB.valaszt(SB.DXF, sajat, sab)
    if honnan is None:
        SB.alap_dxf(dxf_sab)
    lapok = dxf_keszit(a, pts, adat, dxf_sab, o.alapterkep, ki / f"szakag_{T}.dxf", figy.append)
    xlsx_keszit(a, pts, adat, ki / f"szakag_{T}_koordináta lista.xlsx")

    hossz_sz = (f"{H:.0f}" if H >= 100 else hu(H, 1)) + " m"
    cserek = [(SABLON["projekt"], adat["projekt"] + " – geodéziai bemérés"), (SABLON["hely"], adat["hely"]),
              (SABLON["telepules"], T), (SABLON["munkaszam"], o.munkaszam), (SABLON["hossz"], hossz_sz),
              (SABLON["kelt"], adat["kelt"]), (SABLON["kezdes"], ev_honap_nap(o.kezdes or o.kelt)),
              (SABLON["befejezes"], ev_honap_nap(o.befejezes or o.kelt))] + ceg_cserek(ceg)
    sorok = [[str(c["n"]), hu(c["y"], 2), hu(c["x"], 2), hu(c["z"], 3), c["jelleg"]] for c in a["csomopontok"]]
    for nev in ("Bemérési_jegyzőkönyv", "Bemérési_nyilatkozat", "Műszaki_leírás", "koordináta_jegyzék"):
        s, honnan = SB.valaszt(nev, sajat, sab)
        if honnan is None and nev in SB.ALAP_TARTALOM:
            SB.alap_docx(nev, s)
        if s.exists():
            docx_kitolt(s, ki / f"{T}_{nev}.docx", cserek, sorok if nev == "koordináta_jegyzék" else None)
        else:
            figy.append(f"hiányzó sablon: {s}")

    jel = ellenorzes(a, pts, adat, lapok, figy)
    (ki / f"{T}_ellenorzes.txt").write_text(jel + "\n", encoding="utf-8")
    print(jel)
    print(f"\nKész: {ki}")
    return {"ki": ki, "dxf": ki / f"szakag_{T}.dxf", "jelentes": jel}


if __name__ == "__main__":
    main()
