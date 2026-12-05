# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Mérési vázlat egy kattintással: a változás környéke a megfelelő lapméreten és méretarányban (PDF), és ugyanez
vektorosan, zippelt DXF-ben (az E-ING a mérési vázlat feltöltésénél a tömörítetlen DXF-et elutasítja).

A vázlatra kerül: a változás és környéke (rajztípus: mérési vázlat – földrészletek, épületek, részletpontok,
pontszámok, feliratok, segédrajz és méretek), az új pontoknál a mért pontszám is („1001 (501)”), a betöltött terepi
koordinátajegyzék azon pontjai, amelyek nem E-ING pontok (pl. kerítés, ellenőrző pont), északjel, léptékvonal,
méretarány, fejléc (település, hrsz, munkaszám, készítő, dátum) és jelmagyarázat."""
import datetime, os, tempfile, zipfile

from . import geom as GE
from . import kodok as K
from . import pontok as PO

PAPIROK = ("A4 álló", "A4 fekvő", "A3 álló", "A3 fekvő")
ARANYOK = (200, 250, 500, 1000, 2000, 2500, 4000)
LAPMERET = {"A4 álló": (210, 297), "A4 fekvő": (297, 210), "A3 álló": (297, 420), "A3 fekvő": (420, 297)}
FEJLEC_MM = 24                        # a szövegmező magassága (rajz_nyomtat)
MARGO_MM = 12 + 4                     # keret + belső margó oldalanként


def terjedelem(a, mert=None, tartalek=12.0):
    """A vázlat területe (e0, n0, e1, n1): a változásban érintett (új, módosított, megszűnő) objektumok és az új
    pontok befoglalója, tartalékkal; a mért pontok közül a változás 30 m-es környezetébe esők is. Ha nincs
    változás, az egész állomány."""
    v = a.valtozasok()
    pts = []
    for o in v["uj"] + v["modositott"]:
        g = o.geometria
        if isinstance(g, tuple):
            pts.append(g)
        elif g:
            pts += GE.toresponotok(g)
    for t, _, g in v["torolt"]:
        if isinstance(g, tuple):
            pts.append(g)
        elif g:
            pts += [p for r in g for p in r]
    if not pts:
        pts = [p for o in a.tipusu("FOLDRESZLETEK") for p in GE.toresponotok(o.geometria or [])]
    if not pts:
        raise ValueError("Az állományban nincs rajzolható objektum (sem változás, sem földrészlet).")
    e0, n0 = min(p[0] for p in pts), min(p[1] for p in pts)
    e1, n1 = max(p[0] for p in pts), max(p[1] for p in pts)
    for g in (mert or {}).values():
        if e0 - 30 <= g[0] <= e1 + 30 and n0 - 30 <= g[1] <= n1 + 30:
            e0, n0, e1, n1 = min(e0, g[0]), min(n0, g[1]), max(e1, g[0]), max(n1, g[1])
    return e0 - tartalek, n0 - tartalek, e1 + tartalek, n1 + tartalek


def lap_es_arany(bb, papirok=PAPIROK, aranyok=ARANYOK):
    """A legnagyobb méretarány (legkisebb M), amelyben a terület A4-re vagy A3-ra kifér; azonos M-nél a kisebb lap.
    Vissza: (lapleírás, M) – pl. ("A4 fekvő", 500)."""
    w_m, h_m = bb[2] - bb[0], bb[3] - bb[1]
    for m in aranyok:
        for p in papirok:
            W, H = LAPMERET[p]
            if w_m * 1000 / m <= W - 2 * MARGO_MM and h_m * 1000 / m <= H - 2 * MARGO_MM - FEJLEC_MM:
                return p, m
    return papirok[-1], next((m for m in (5000, 10000, 20000) if w_m * 1000 / m <= 420 - 2 * MARGO_MM), 20000)


def pont_feliratok(a, mert):
    """{id(új pont): [(szöveg, stílus)]} – a 8/2018. AM r. 11. melléklete szerint az új pontszám piros aláhúzott,
    mellette (ha eltér) a mért pontszám zöld dőlt aláhúzott."""
    from . import cad as C
    ki = {}
    for o in PO.uj_pontok(a):
        if o.get("PONTSZAM"):
            ki[id(o)] = [(str(o.get("PONTSZAM")), C.PONT_STILUS["uj"])]
    for x in PO.azonositas(a, mert) if mert else ():
        if x["mert"] and str(x["mert"]) != str(x["pontszam"]) and id(x["obj"]) in ki:
            ki[id(x["obj"])] += [(" ", None), (str(x["mert"]), C.PONT_STILUS["mert"])]
    return ki


def kulso_pontok(a, mert, bb):
    """A mért pontok, amelyek nem E-ING részletpontok (2 cm-en belül nincs részletpont) és a vázlat területére
    esnek: [(név, (Y, X))]."""
    if not mert:
        return []
    racs = {}
    for o in a.tipusu("RESZLETPONTOK"):
        if isinstance(o.geometria, tuple):
            racs.setdefault((int(o.geometria[0] // 1), int(o.geometria[1] // 1)), []).append(o.geometria)
    ki = []
    for nev, g in mert.items():
        if not (bb[0] <= g[0] <= bb[2] and bb[1] <= g[1] <= bb[3]):
            continue
        ce, cn = int(g[0] // 1), int(g[1] // 1)
        kozel = any(abs(q[0] - g[0]) <= 0.02 and abs(q[1] - g[1]) <= 0.02
                    for de in (-1, 0, 1) for dn in (-1, 0, 1) for q in racs.get((ce + de, cn + dn), ()))
        if not kozel:
            ki.append((nev, g[:2]))
    return ki


def fejlec(a, adatok=None, cimszo="MÉRÉSI VÁZLAT"):
    """(cím, alcím) a vázlat szövegmezőjébe."""
    ad = adatok or {}
    v = a.valtozasok()
    hrsz = sorted({o.get("HRSZ") for o in v["uj"] + v["modositott"] if o.tipus == "FOLDRESZLETEK" and o.get("HRSZ")}
                  | {m.get("HRSZ") for t, m, _ in v["torolt"] if t == "FOLDRESZLETEK" and m.get("HRSZ")},
                  key=PO._szamkulcs)
    f0 = next(iter(a.tipusu("FOLDRESZLETEK")), None)
    tel = K.telepules_nev(f0.szam("TELEPULES_ID")) if f0 is not None and f0.szam("TELEPULES_ID") else ""
    cim = cimszo + (f" – {tel}" if tel else "") + (f", hrsz {', '.join(hrsz[:8])}" if hrsz else "") + \
        (" …" if len(hrsz) > 8 else "")
    reszek = []
    if ad.get("munkaszam"):
        reszek.append(f"Munkaszám: {ad['munkaszam']}")
    if ad.get("iktatoszam"):
        reszek.append(f"Adatszolgáltatás: {ad['iktatoszam']}")
    nev = " – ".join(x for x in (ad.get("keszito"), ad.get("keszito_szemely")) if x)
    if nev:
        reszek.append(f"Készítette: {nev}")
    reszek.append(ad.get("datum") or datetime.date.today().strftime("%Y. %m. %d."))
    return cim, " · ".join(reszek)


JELMAGYARAZAT = (("vonal_uj", "új határ, épület"), ("vonal_megszuno", "megszűnő határ"), ("pont_uj", "új részletpont"),
                 ("pont", "meglévő részletpont"), ("kereszt", "mért pont (nem E-ING pont)"),
                 ("pontszam_uj", "új pontszám"), ("pontszam_mert", "mért pontszám (ha eltér az újtól)"))


def meret_jelek(ents, jelek):
    """A rajzon lévő méretfajták jelmagyarázat-sorai (ami még nincs a listában)."""
    from . import cad as C
    van = {e.get("fajta") or "terkepi" for e in ents if e.get("t") == "meret"}
    return [("meret_" + f, C.MERET_STILUS[f]["nev"]) for f in C.MERET_STILUS
            if f in van and ("meret_" + f) not in {j for j, _ in jelek}]


def keszit(lap_obj, ut_pdf, adatok=None, mert=None, dxf=True, cimszo="MÉRÉSI VÁZLAT", extra_ents=(),
           jelmagyarazat=JELMAGYARAZAT):
    """A mérési vázlat PDF-je (és a zippelt DXF). A rajzlap rétegállapotát a végén visszaállítja.
    extra_ents: ideiglenes rajzelemek (pl. kitűzési méretek) – csak a kimenetbe kerülnek, a rajzlapon nem maradnak.
    Vissza: {"pdf", "zip" (vagy None), "lap", "M"}."""
    from . import cad as C, cad_csere as CC, rajz_nyomtat as RN
    a = lap_obj.a
    rl = lap_obj.rl
    bb = terjedelem(a, mert)
    lap, m = lap_es_arany(bb)
    cim, alcim = fejlec(a, adatok, cimszo)
    feliratok = pont_feliratok(a, mert)
    kulso = kulso_pontok(a, mert, bb)
    mentett = {k: v.get() for k, v in rl.reteg.items()}
    eredeti_ent = rl.ent
    rl.ent = list(rl.ent) + list(extra_ents)
    try:
        for k, v in getattr(lap_obj, "RAJZTIPUS", {}).get("vazlat", {}).items():
            if k in rl.reteg:
                rl.reteg[k].set(bool(v))
        if "megszuno" in rl.reteg:                           # a vázlaton a megszűnő határ is látsszon
            rl.reteg["megszuno"].set(True)
        jm = list(jelmagyarazat or ())
        if jm:
            jm += meret_jelek([e for e in rl.ent if rl.lathato(e)], jm)
        RN.nyomtat(lap_obj, ut_pdf, f"{lap} 1:{m}", cim, alcim, keret=bb, pont_felirat=feliratok,
                   extra_pontok=kulso, jelmagyarazat=jm)
        ents = list(rl.ent)
    finally:
        rl.ent = eredeti_ent
        for k, v in mentett.items():
            rl.reteg[k].set(v)
    zip_ut = None
    if dxf:
        zip_ut = os.path.splitext(ut_pdf)[0] + "_dxf.zip"
        nev = os.path.splitext(os.path.basename(ut_pdf))[0] + ".dxf"
        with tempfile.TemporaryDirectory() as tmp:
            d = os.path.join(tmp, nev)
            ents = ents + [C.pont(g, n, "MERT_PONTOK") for n, g in kulso]
            CC.dxf_export(a, d, ents=ents)
            with zipfile.ZipFile(zip_ut, "w", zipfile.ZIP_DEFLATED) as z:
                z.write(d, nev)
    return {"pdf": ut_pdf, "zip": zip_ut, "lap": lap, "M": m}
