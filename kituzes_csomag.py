# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Kitűzési csomag egy kattintással: a kitűzendő pontok (töréspontok, új oszlophelyek, aknák, szekrények,
keresztezések, védőtávolság-pontok) kategóriánként sorszámozott pontkóddal (KIT_OSZLOP_01, KIT_AKNA_01 …), és egy
mappába a GNSS-vezérlőbe tölthető koordinátalista (CSV és TXT), az xlsx-táblázat, az ellenőrző DXF és CAD-szkript,
valamint a terepi kitűzési vázlat (PDF: a nyomvonal, a pontok jelekkel és pontszámmal, északjel, aránymérték, pontlista)."""
import math, os, re
from pathlib import Path

import kituzes as K

# kategória: (kódrész, felirat, jel a vázlaton, szín) – a felismerés a pont kódjából / rétegéből / forrásából
KATEGORIAK = [
    ("OSZLOP", "Oszlop", "kor", (0.10, 0.10, 0.10), r"oszlop|pole"),
    ("AKNA", "Akna", "negyzet", (0.15, 0.35, 0.75), r"akna|manhole"),
    ("SZEKRENY", "Szekrény, elosztó", "negyzet", (0.45, 0.20, 0.60), r"szekr|eloszt|cabinet"),
    ("KOTES", "Kötés, kötődoboz", "haromszog", (0.10, 0.50, 0.30), r"kötés|kotes|kötőd|kotod"),
    ("IGENYHELY", "Igényhely, végpont", "haromszog", (0.55, 0.35, 0.10), r"igenyhely|igényhely|végpont|vegpont"),
    ("MEGSZAKITO", "Megszakító", "negyzet", (0.75, 0.10, 0.45), r"megszak"),
]
KERESZT = ("KERESZT", "Közműkeresztezés", "rombusz", (0.85, 0.15, 0.10))
VEDOTAV = ("VT", "Védőtávolság határa", "rombusz", (0.95, 0.55, 0.05))
TORES = ("TORES", "Nyomvonal töréspont", "pont", (0.20, 0.20, 0.20))


def kategoria(p):
    """A pont kategóriája: (kódrész, felirat, jel, szín)."""
    if p.get("fajta"):                                  # a közműkeresztezés-számítás pontjai
        return VEDOTAV if "_VT" in str(p.get("kod", "")).upper() else KERESZT
    szoveg = " ".join(str(p.get(k) or "") for k in ("kod", "reteg", "forras")).lower()
    for kod, nev, jel, szin, minta in KATEGORIAK:
        if re.search(minta, szoveg):
            return kod, nev, jel, szin
    if str(p.get("forras", "")).startswith("vonal"):
        return TORES
    import unicodedata
    nyers = unicodedata.normalize("NFKD", str(p.get("kod") or "PONT"))
    nyers = "".join(c for c in nyers if not unicodedata.combining(c))
    kod = re.sub(r"[^A-Z0-9]+", "_", nyers.upper()).strip("_")[:12] or "PONT"
    return kod, kod.capitalize(), "pont", (0.2, 0.2, 0.2)


def kodszamoz(pts, elotag="KIT", szamjegy=2):
    """Kategóriánként sorszámozott pontkód: KIT_OSZLOP_01, KIT_AKNA_01, KIT_TORES_01 … (a sorrend a lista sorrendje;
    a keresztezésnél a közműfajta is: KIT_KERESZT_GAZ_01). A pontszám nem változik. Vissza: a pontlista."""
    db = {}
    for p in pts:
        kod, *_ = kategoria(p)
        if kod in (KERESZT[0], VEDOTAV[0]):
            faj = str(p.get("kod", "")).split("_")[0].upper()
            kod = f"{kod}_{faj}" if faj and faj not in (KERESZT[0], VEDOTAV[0]) else kod
        db[kod] = db.get(kod, 0) + 1
        n = db[kod]
        p["eredeti_kod"] = p.get("eredeti_kod", p.get("kod", ""))
        p["kod"] = f"{elotag}_{kod}_{n:0{szamjegy}d}" if elotag else f"{kod}_{n:0{szamjegy}d}"
    return pts


def vonalak(doc, beallitas):
    """A kitűzésre kijelölt vonalas rétegek vonalai (pontlisták) – a vázlat nyomvonalához."""
    ki = []
    for e in doc.modelspace():
        b = beallitas.get(e.dxf.layer)
        if not b or not b.get("vonal", True):
            continue
        t = e.dxftype()
        try:
            if t == "LINE":
                ki.append([(e.dxf.start.x, e.dxf.start.y), (e.dxf.end.x, e.dxf.end.y)])
            elif t == "LWPOLYLINE":
                v = [(x, y) for x, y in e.get_points("xy")]
                ki.append(v + ([v[0]] if e.closed and v else []))
            elif t == "POLYLINE":
                v = [(x.dxf.location.x, x.dxf.location.y) for x in e.vertices]
                ki.append(v + ([v[0]] if e.is_closed and v else []))
        except (AttributeError, ValueError):
            continue
    return [v for v in ki if len(v) >= 2]


# ------------------------------------------------------------------ terepi vázlat (PDF)
def _jel(lap, x, y, jel, szin, r=1.1):
    if jel == "kor":
        lap.kor(x, y, r, 0.3, szin, kitolt=(1, 1, 1))
    elif jel == "negyzet":
        lap.teglalap(x - r, y - r, 2 * r, 2 * r, 0.3, szin, kitolt=(1, 1, 1))
    elif jel == "haromszog":
        lap.vonal([(x, y + r * 1.2), (x - r, y - r * 0.8), (x + r, y - r * 0.8)], 0.3, szin, zart=True)
    elif jel == "rombusz":
        lap.vonal([(x, y + r * 1.3), (x + r * 1.3, y), (x, y - r * 1.3), (x - r * 1.3, y)], 0.35, szin, zart=True)
    else:
        lap.kor(x, y, r * 0.45, 0.2, szin, kitolt=szin)


def _meretarany(kiterjedes_m, papir_mm):
    nyers = kiterjedes_m * 1000 / max(papir_mm, 1)
    for m in (100, 200, 250, 500, 1000, 1250, 2000, 2500, 4000, 5000, 10000, 20000, 25000, 50000):
        if m >= nyers:
            return m
    return int(math.ceil(nyers / 10000) * 10000)


RESZLET_MERETARANY = 1000            # e fölött (pl. 1:4000) részletlapok is készülnek, hogy a pontszámok olvashatók legyenek


def _rajzlap(pdf, pts, nyomvonal, ablak, m, cim, alcim, megjegyzes=""):
    """Egy A3 fekvő rajzlap: az ablak (x0, y0, x1, y1) tartalma 1:m méretarányban, oldalsávval."""
    W, H = 420.0, 297.0
    keret = (12.0, 30.0, W - 12.0 - 70.0, H - 12.0)            # rajzmező (bal, alsó, jobb, felső) mm
    rw, rh = keret[2] - keret[0], keret[3] - keret[1]
    sk = 1000.0 / m                                            # mm a papíron / m a terepen
    cx, cy = (ablak[0] + ablak[2]) / 2, (ablak[1] + ablak[3]) / 2
    tx = lambda x: keret[0] + rw / 2 + (x - cx) * sk
    ty = lambda y: keret[1] + rh / 2 + (y - cy) * sk
    lap = pdf.lap(W, H)
    lap.teglalap(keret[0], keret[1], rw, rh, 0.35)
    lap.vag(keret[0], keret[1], rw, rh)
    for v in nyomvonal:
        lap.vonal([(tx(a), ty(b)) for a, b in v], 0.45, (0.85, 0.35, 0.05))
    racs, latott = {}, 0
    felirat = m <= RESZLET_MERETARANY or len(pts) <= 60    # áttekintő lapon sok pontnál csak a jelek
    for p in pts:
        x, y = tx(p["E"]), ty(p["N"])
        if not (keret[0] - 2 <= x <= keret[2] + 2 and keret[1] - 2 <= y <= keret[3] + 2):
            continue
        kod, nev, jel, szin = kategoria(p)
        _jel(lap, x, y, jel, szin, r=1.1 if felirat else 0.8)
        racs[(kod, nev, jel, szin)] = racs.get((kod, nev, jel, szin), 0) + 1
        latott += 1
        if felirat:
            lap.szoveg(x + 1.6, y + 0.8, str(p.get("psz", "")), 6.5, szin=szin)
    lap.vissza()
    sx = W - 12.0 - 64.0
    lap.teglalap(sx - 2, keret[1], 66.0, rh, 0.35)
    y = keret[3] - 8
    y = lap.tordel(sx, y, cim, 60, 11, felkover=True) - 2
    if alcim:
        y = lap.tordel(sx, y, alcim, 60, 8, felkover=True) - 2
    if megjegyzes:
        y = lap.tordel(sx, y, megjegyzes, 60, 7) - 2
    lap.szoveg(sx, y, f"Méretarány: 1:{m}   ·   {latott} pont", 8)
    y -= 8
    lap.szoveg(sx, y, "Jelmagyarázat", 9, felkover=True)
    y -= 6
    for (kod, nev, jel, szin), n in sorted(racs.items(), key=lambda t: t[0][1]):
        _jel(lap, sx + 2, y + 1, jel, szin)
        lap.szoveg(sx + 6, y, f"{nev} ({n} db)", 7.5)
        y -= 5.5
    if nyomvonal:
        lap.vonal([(sx, y + 1), (sx + 4, y + 1)], 0.45, (0.85, 0.35, 0.05))
        lap.szoveg(sx + 6, y, "Tervezett nyomvonal", 7.5)
        y -= 5.5
    if not felirat:
        y = lap.tordel(sx, y - 2, "Áttekintő lap: a pontszámok a részletlapokon olvashatók.", 60, 7)
    # aránymérték (kb. 40 mm) bal alul, északjel jobb alul – nem fedik egymást
    hossz_k = 1
    for kerek in (1, 2, 5, 10, 20, 25, 50, 100, 200, 250, 500, 1000, 2000, 5000):
        if kerek * sk <= 40:
            hossz_k = kerek
    ay = keret[1] + 10
    lap.vonal([(sx, ay), (sx + hossz_k * sk, ay)], 0.6)
    for i in range(0, 3):
        lap.vonal([(sx + hossz_k * sk * i / 2, ay - 1), (sx + hossz_k * sk * i / 2, ay + 1)], 0.3)
    lap.szoveg(sx, ay + 2.5, "0", 7)
    lap.szoveg(sx + hossz_k * sk, ay + 2.5, f"{hossz_k} m", 7, igazit="kozep")
    ex, ey = sx + 56, keret[1] + 22
    lap.vonal([(ex, ey), (ex, ey + 12)], 0.5)
    lap.vonal([(ex - 2.5, ey + 8), (ex, ey + 12), (ex + 2.5, ey + 8)], 0.5, zart=True)
    lap.szoveg(ex, ey + 13.5, "É", 9, felkover=True, igazit="kozep")
    lap.szoveg(keret[0], 18, "A koordináták EOV-ban értendők. A kitűzés előtt ellenőrizze a pontokat a tervvel és a "
                             "helyszíni adottságokkal; a közművek helyét kutatóárokkal kell tisztázni.", 7)
    return rw, rh


def vazlat_pdf(pts, ut, cim="Kitűzési vázlat", nyomvonal=None, megjegyzes=""):
    """Terepi kitűzési vázlat: A3 fekvő áttekintő lap; ha ehhez 1:1000-nél kisebb méretarány kell, a pontokat
    tartalmazó területről 1:1000-es (vagy részletesebb) részletlapok is (csempézve, átfedéssel); utána a pontlista
    (pontszám, kód, EOV Y, X, mBf). Vissza: a lapok száma."""
    from eing.pdf_iro import Pdf
    if not pts:
        raise K.Hiba("Nincs kitűzendő pont.")
    nyomvonal = nyomvonal or []
    xs = [p["E"] for p in pts] + [q[0] for v in nyomvonal for q in v]
    ys = [p["N"] for p in pts] + [q[1] for v in nyomvonal for q in v]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    rw, rh = 420.0 - 24.0 - 70.0, 297.0 - 42.0
    m = _meretarany(max(x1 - x0, (y1 - y0) * rw / rh, 1.0) * 1.08, rw)
    pdf = Pdf(cim=cim)
    _rajzlap(pdf, pts, nyomvonal, (x0, y0, x1, y1), m, cim, "Áttekintő lap" if m > RESZLET_MERETARANY else "",
             megjegyzes)
    if m > RESZLET_MERETARANY:
        md = RESZLET_MERETARANY
        cw, ch = rw * md / 1000.0 * 0.92, rh * md / 1000.0 * 0.92     # csempe a terepen (m), kis átfedéssel
        px0, py0 = min(p["E"] for p in pts), min(p["N"] for p in pts)
        csempek = {}
        for p in pts:
            csempek.setdefault((int((p["E"] - px0) // cw), int((p["N"] - py0) // ch)), []).append(p)
        for n, (i, j) in enumerate(sorted(csempek, key=lambda t: (-t[1], t[0])), 1):
            cs = csempek[(i, j)]                               # a lap a csempe pontjaira középre igazítva
            ab = (min(p["E"] for p in cs), min(p["N"] for p in cs), max(p["E"] for p in cs), max(p["N"] for p in cs))
            _rajzlap(pdf, pts, nyomvonal, ab, md, cim, f"{n}. részletlap ({len(csempek)} közül)")
    # pontlista
    sorok = [(str(p.get("psz", "")), str(p.get("kod", "")), f"{p['E']:.3f}", f"{p['N']:.3f}",
              f"{p['Z']:.3f}" if abs(p.get("Z", 0.0)) > 1e-6 else "") for p in pts]
    van_z = K.z_ertelmes(pts)
    oszlop = [(15, "Pontszám"), (60, "Pontkód"), (125, "EOV Y"), (165, "EOV X")] + ([(205, "mBf")] if van_z else [])
    i = 0
    while i < len(sorok):
        lp = pdf.lap(210, 297)
        lp.szoveg(15, 282, f"{cim} – pontlista", 11, felkover=True)
        yy = 270
        for x, f in oszlop:
            lp.szoveg(x, yy, f, 8.5, felkover=True, igazit="bal" if x < 100 else "jobb")
        lp.vonal([(15, yy - 2), (195, yy - 2)], 0.3)
        yy -= 7
        while i < len(sorok) and yy > 15:
            s = sorok[i]
            lp.szoveg(15, yy, s[0], 8)
            lp.szoveg(60, yy, s[1], 8)
            lp.szoveg(125, yy, s[2], 8, igazit="jobb")
            lp.szoveg(165, yy, s[3], 8, igazit="jobb")
            if van_z:
                lp.szoveg(195, yy, s[4], 8, igazit="jobb")
            yy -= 5
            i += 1
    Path(ut).parent.mkdir(parents=True, exist_ok=True)
    pdf.ment(ut)
    return len(pdf.lapok)


def csomag(pts, mappa, nev, formatum="gnss", rajz_nev="", nyomvonal=None, kodszamozas=True, elotag="KIT"):
    """A teljes kitűzési csomag egy mappába. Vissza: {'fajlok': {...}, 'pontok': n, 'figyelmeztetesek': [...]}."""
    if not pts:
        raise K.Hiba("Nincs kitűzendő pont. Tölts be egy rajzot, és jelölj ki rétegeket.")
    pts = [dict(p) for p in pts]
    if kodszamozas:
        kodszamoz(pts, elotag)
    os.makedirs(mappa, exist_ok=True)
    tov = os.path.join(mappa, nev)
    fajlok = {
        "vezerlo_csv": tov + ".csv",
        "lista_txt": tov + "_koord_list.txt",
        "xlsx": tov + ".xlsx",
        "dxf": tov + "_pontok.dxf",
        "scr": tov + "_ellenorzes.scr",
        "vazlat": tov + "_vazlat.pdf",
    }
    K.csv_ir(pts, fajlok["vezerlo_csv"], "meres" if formatum in ("gnss", "meres") else formatum)
    K.csv_ir(pts, fajlok["lista_txt"], "tabla")
    K.xlsx_ir(pts, fajlok["xlsx"], rajz_nev)
    K.dxf_ir(pts, fajlok["dxf"])
    K.scr_ir(pts, fajlok["scr"])
    vazlat_pdf(pts, fajlok["vazlat"], f"Kitűzési vázlat – {rajz_nev}" if rajz_nev else "Kitűzési vázlat", nyomvonal)
    return {"fajlok": fajlok, "pontok": len(pts), "figyelmeztetesek": K.ellenoriz(pts), "lista": pts}
