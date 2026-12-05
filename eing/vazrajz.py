# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Változási vázrajz (PDF) és területkimutatás (PDF + Excel) – a 8/2018. (VI. 29.) AM rendelet szerint.

Tartalom (a rendelet hivatkozott pontjai):
- fejléc: készítő neve, székhelye, munkaszám; település, fekvés; adatszolgáltatás iktatószáma; „VÁLTOZÁSI VÁZRAJZ”;
  a változás jellege; méretarány (17–28. melléklet 1. pont)
- a változás előtti és utáni állapot (11. § (1)); a szomszédos határok legalább 2 cm-es sávban, a szomszédos
  hrsz-ekkel, alrészletekkel (11. § (3)); méretadat nélkül (11. § (5))
- új földrészlethatár és megváltozott épület: 0,5 mm folytonos; megváltozott alrészlet / minőségi osztály határa:
  0,5 mm szaggatott; megszűnő határ: kettős áthúzás; régi hrsz, alrészlet, művelési ág áthúzva, új vastagon (11. § (2))
- északjel (7. § (7)); „a vázrajz méretek levételére nem alkalmas” (7. § (5)); címkoordináták: kitöltött nullkör
  (11. § (14)), táblázat hrsz, pontszám, EOV koordináták (11. § (17))
- lábrész: záradékok helye, készítő aláírása, bélyegzője, igazolvány- és minősítési száma, a készítés helye és ideje
- területkimutatás a változás előtti és utáni állapotról (12. §), a borító-szövegekkel (13. § (1)).
A záradékolást az ingatlanügyi hatóság végzi; a program a vázrajz helyét és tartalmát készíti elő.
"""
import datetime, math

from shapely.geometry import LineString, MultiLineString, Point, box
from shapely.ops import linemerge, unary_union

from . import geom as GE
from . import kodok as K
from .pdf_iro import Pdf

MERETARANYOK = (100, 200, 250, 500, 1000, 1250, 2000, 2500, 4000, 5000, 10000)
FEKETE, PIROS = (0, 0, 0), (0.85, 0.05, 0.05)


# ================================================================ adatgyűjtés
def allapotok(a):
    """A változással érintett földrészletek a változás előtt és után.
    Vissza: (elotte, utana) – [dict(hrsz, kulcs, terulet, geom, alr=[dict(betu, muv, mo=[(mo, ter)], ter)])]"""
    valt = a.valtozasok()
    ered = a.eredeti_obj                                       # geobj_id → (típus, mezők, geometria)
    erint_ut = [o for o in valt["uj"] + valt["modositott"] if o.tipus == "FOLDRESZLETEK"]
    kulcsok_ut = {o.teljes_hrsz for o in erint_ut}
    # alrészlet / minőségi változás miatt érintett (a földrészlet maga változatlan)
    for o in valt["uj"] + valt["modositott"]:
        if o.tipus in ("ALRESZLETEK", "TERMOFOLD_MINOSEGI_OSZTALYOK", "EPULETEK"):
            kulcsok_ut.add(o.teljes_hrsz)
    for t, m, g in valt["torolt"]:
        if t in ("ALRESZLETEK", "TERMOFOLD_MINOSEGI_OSZTALYOK", "EPULETEK"):
            k = (_int(m.get("TELEPULES_ID")), _int(m.get("FEKVES")), m.get("HRSZ"))
            if a.foldreszlet(k[2], k[0], k[1]) is not None:
                kulcsok_ut.add(k)
    utana_fr = [f for f in a.tipusu("FOLDRESZLETEK") if f.teljes_hrsz in kulcsok_ut]

    elotte_ids = [gid for gid, (t, m, g) in ered.items() if t == "FOLDRESZLETEK" and (
        any(gid == f.geobj_id for f in utana_fr) or gid in {_gid(m) for tt, m, _ in valt["torolt"] if tt == "FOLDRESZLETEK"})]
    elotte = []
    for gid in elotte_ids:
        t, m, g = ered[gid]
        k = (_int(m.get("TELEPULES_ID")), _int(m.get("FEKVES")), m.get("HRSZ"))
        alr = [(mm, gg) for tt, mm, gg in ered.values() if tt == "ALRESZLETEK" and _kulcs(mm) == k]
        mo = [(mm, gg) for tt, mm, gg in ered.values() if tt == "TERMOFOLD_MINOSEGI_OSZTALYOK" and _kulcs(mm) == k]
        elotte.append(_fr_adat(m, g, alr, mo))
    utana = []
    for f in utana_fr:
        alr = [(dict(x.pillanatkep()[0]), x.geometria) for x in a.hozzatartozok(f, "ALRESZLETEK")]
        mo = [(dict(x.pillanatkep()[0]), x.geometria) for x in a.hozzatartozok(f, "TERMOFOLD_MINOSEGI_OSZTALYOK")]
        d = _fr_adat(dict(f.pillanatkep()[0]), f.geometria, alr, mo)
        d["uj"] = a.allapot(f) == "uj"
        utana.append(d)
    return sorted(elotte, key=_hrsz_rend), sorted(utana, key=_hrsz_rend)


def _gid(m):
    return m.get("GEOBJ_ID")


def _int(v):
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def _kulcs(m):
    return (_int(m.get("TELEPULES_ID")), _int(m.get("FEKVES")), m.get("HRSZ"))


def _hrsz_rend(d):
    import re
    return [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", d["hrsz"])]


def _fr_adat(m, g, alr, mo):
    d = dict(hrsz=m.get("HRSZ"), kulcs=_kulcs(m), terulet=_int(m.get("JOGI_TERULET")), geom=g,
             muv=_int(m.get("MUVEL_AG")), obj_fels=m.get("OBJ_FELS"), alr=[])
    for am, ag in sorted(alr, key=lambda x: x[0].get("ALATORES") or ""):
        ap = GE.poligon(ag) if ag else None
        mos = []
        for mm, mg in mo:
            if ap is not None and mg and GE.atfedes(GE.poligon(mg), ap) > 0.01 and _int(mm.get("MUVEL_AG")) == _int(am.get("MUVEL_AG")):
                mos.append((_int(mm.get("MIN_OSZT")), _int(mm.get("JOGI_TERULET"))))
        d["alr"].append(dict(betu=am.get("ALATORES") or "", muv=_int(am.get("MUVEL_AG")), ter=_int(am.get("JOGI_TERULET")),
                             mo=mos, geom=ag))
    return d


# ================================================================ vázrajz
def keszit(a, ut, adatok, terkep_kimutatas=True):
    """adatok: keszito, szekhely, munkaszam, iktatoszam, igazolvany, minosites, minosegtanusito, hely, datum,
    valtozas (a változás jellege), fekves_nev, telepules_nev, meretarany (None = automatikus)."""
    elotte, utana = allapotok(a)
    if not elotte and not utana:
        raise ValueError("Nincs változással érintett földrészlet – előbb végezz el egy változást.")
    pdf = Pdf("", "")
    _vazrajz_lap(pdf, a, elotte, utana, adatok)
    if terkep_kimutatas:
        _kimutatas_lapok(pdf, a, elotte, utana, adatok)
    pdf.ment(ut)
    return ut


def _meretarany(kiterjedes_m, hely_mm, kert=None):
    if kert:
        return kert
    for m in MERETARANYOK:
        if kiterjedes_m[0] * 1000 / m <= hely_mm[0] and kiterjedes_m[1] * 1000 / m <= hely_mm[1]:
            return m
    return MERETARANYOK[-1]


def _vazrajz_lap(pdf, a, elotte, utana, ad):
    l = pdf.lap(210, 297)
    BAL, JOBB = 15, 195
    # ---- fejléc
    l.teglalap(BAL, 247, JOBB - BAL, 38, 0.35)
    l.szoveg(BAL + 3, 279, ad.get("keszito", ""), 9, True)
    l.szoveg(BAL + 3, 275, ad.get("szekhely", ""), 8)
    l.szoveg(BAL + 3, 271, f"Munkaszám: {ad.get('munkaszam', '')}", 8)
    l.szoveg(JOBB - 3, 279, f"{ad.get('telepules_nev', '')}, {ad.get('fekves_nev', '')}", 9, True, "jobb")
    l.szoveg(JOBB - 3, 275, f"Adatszolgáltatás iktatószáma: {ad.get('iktatoszam', '')}", 8, igazit="jobb")
    l.szoveg((BAL + JOBB) / 2, 262, "VÁLTOZÁSI VÁZRAJZ", 16, True, "kozep")
    l.szoveg((BAL + JOBB) / 2, 256, ad.get("valtozas", ""), 10, igazit="kozep")
    erint = ", ".join(sorted({d["hrsz"] for d in elotte + utana}, key=lambda h: _hrsz_rend({"hrsz": h})))
    l.tordel(BAL + 3, 251, f"Érintett helyrajzi számok: {erint}", JOBB - BAL - 6, 8)

    # ---- térképi rész
    TX, TY, TW, TH = BAL, 92, JOBB - BAL, 150
    l.teglalap(TX, TY, TW, TH, 0.35)
    geoms = [GE.poligon(d["geom"]) for d in elotte + utana if d["geom"]]
    if not geoms:
        return
    erintett = unary_union(geoms)
    minx, miny, maxx, maxy = erintett.bounds
    m = _meretarany((maxx - minx, maxy - miny), (TW - 50, TH - 50), ad.get("meretarany"))
    kx, ky = (minx + maxx) / 2, (miny + maxy) / 2
    sk = 1000 / m                                        # mm / m

    def p(e, n):
        return (TX + TW / 2 + (e - kx) * sk, TY + TH / 2 + (n - ky) * sk)
    ablak = box(kx - TW / 2 / sk, ky - TH / 2 / sk, kx + TW / 2 / sk, ky + TH / 2 / sk)
    l.vag(TX, TY, TW, TH)
    # épületek (a végső állapot), halvány kitöltés
    for e in a.tipusu("EPULETEK"):
        g = e.geometria
        if g and GE.poligon(g).intersects(ablak):
            valt = a.allapot(e) != "valtozatlan"
            l.felulet([[p(*q) for q in gy] for gy in g], (0.88, 0.88, 0.88), FEKETE, 0.5 if valt else 0.18)
            c = GE.poligon(g).representative_point()
            l.szoveg(*p(c.x, c.y - 0.2 * 1000 / sk / 1000), e.get("FELIRAT") or "", 6, valt, "kozep")
    # földrészlethatárok: a végső állapot + a megszűnő határok
    vegso = [f for f in a.tipusu("FOLDRESZLETEK") if f.geometria and GE.poligon(f.geometria).intersects(ablak.buffer(5))]
    vegso_hatar = unary_union([GE.poligon(f.geometria).boundary for f in vegso])
    regi_hatar = unary_union([GE.poligon(d["geom"]).boundary for d in elotte] +
                             [GE.poligon(f.geometria).boundary for f in vegso if a.allapot(f) == "valtozatlan"])
    uj_vonal = vegso_hatar.difference(regi_hatar.buffer(0.02))
    megszuno = regi_hatar.difference(vegso_hatar.buffer(0.02))
    for v in _vonalak(vegso_hatar.difference(uj_vonal.buffer(0.01))):
        l.vonal([p(*q) for q in v.coords], 0.25)
    for v in _vonalak(uj_vonal):
        l.vonal([p(*q) for q in v.coords], 0.5)
    for v in _vonalak(megszuno):
        l.vonal([p(*q) for q in v.coords], 0.25)
        _kettos_athuzas(l, [p(*q) for q in v.coords])
    # alrészlethatárok (a földrészlethatáron belül): új 0,5 szaggatott, megszűnő kettős áthúzással
    alr_uj = unary_union([GE.poligon(x["geom"]).boundary for d in utana for x in d["alr"] if x["geom"]] or [LineString()])
    alr_regi = unary_union([GE.poligon(x["geom"]).boundary for d in elotte for x in d["alr"] if x["geom"]] or [LineString()])
    belso_uj = alr_uj.difference(vegso_hatar.buffer(0.02)).difference(alr_regi.buffer(0.02))
    belso_meg = alr_regi.difference(alr_uj.buffer(0.02)).difference(vegso_hatar.buffer(0.02))
    belso_marad = alr_uj.difference(vegso_hatar.buffer(0.02)).difference(belso_uj.buffer(0.01))
    for v in _vonalak(belso_marad):
        l.vonal([p(*q) for q in v.coords], 0.18, szaggatas=[1.5, 1])
    for v in _vonalak(belso_uj):
        l.vonal([p(*q) for q in v.coords], 0.5, szaggatas=[2, 1.2])
    for v in _vonalak(belso_meg):
        l.vonal([p(*q) for q in v.coords], 0.18, szaggatas=[1.5, 1])
        _kettos_athuzas(l, [p(*q) for q in v.coords])
    # feliratok: hrsz – régi áthúzva, új vastagon; szomszédok normál
    uj_kulcsok = {d["kulcs"] for d in utana}
    regi_kulcsok = {d["kulcs"] for d in elotte}
    for f in vegso:
        c = GE.poligon(f.geometria).representative_point()
        erint = f.teljes_hrsz in uj_kulcsok
        uj_hrsz = erint and f.teljes_hrsz not in regi_kulcsok
        l.szoveg(*_el(p(c.x, c.y), 0, 1.5), f.get("HRSZ"), 9 if erint else 7.5, uj_hrsz or erint, "kozep")
    for d in elotte:
        if d["kulcs"] in uj_kulcsok:
            continue
        c = GE.poligon(d["geom"]).representative_point()
        l.szoveg(*_el(p(c.x, c.y), 0, -2.5), d["hrsz"], 8, False, "kozep", athuz=True)
    for d in utana:
        for x in d["alr"]:
            if not x["geom"]:
                continue
            c = GE.poligon(x["geom"]).representative_point()
            s = _alr_felirat(x)
            l.szoveg(*_el(p(c.x, c.y), 0, -1.5), s, 6.5, True, "kozep")
    for d in elotte:
        for x in d["alr"]:
            if not x["geom"] or any(_alr_felirat(x) == _alr_felirat(y) and GE.atfedes(GE.poligon(x["geom"]), GE.poligon(y["geom"])) > 1
                                    for u in utana for y in u["alr"] if y["geom"]):
                continue
            c = GE.poligon(x["geom"]).representative_point()
            l.szoveg(*_el(p(c.x, c.y), 0, -4.5), _alr_felirat(x), 6, False, "kozep", athuz=True)
    # címkoordináták: kitöltött nullkör
    for c in a.tipusu("CIMKOORDINATA"):
        g = c.geometria
        if g and ablak.contains(Point(g)):
            l.kor(*p(*g), 0.6, 0.2, kitolt=FEKETE if a.allapot(c) != "valtozatlan" else (1, 1, 1))
    l.vissza()
    # északjel, méretarány, megjegyzés
    _eszakjel(l, TX + TW - 12, TY + TH - 22)
    l.szoveg(TX + 3, TY + 3, f"M = 1:{m}", 9, True)
    l.szoveg(TX + TW - 3, TY + 3, "A vázrajz méretek levételére nem alkalmas.", 7, igazit="jobb")

    # ---- jelmagyarázat
    y = 86
    l.szoveg(BAL, y, "Jelmagyarázat:", 7.5, True)
    jm = [("vonal", 0.5, None, "új földrészlethatár, megváltozott épület"),
          ("vonal", 0.5, [2, 1.2], "új alrészlet- / minőségi osztály határ"),
          ("athuz", 0.25, None, "megszűnő határ"), ("vonal", 0.25, None, "változatlan határ"),
          ("kor", 0, None, "címkoordináta")]
    for i, (fajta, v, sz, s) in enumerate(jm):
        xx = BAL + 22 + (i % 3) * 58
        yy = y - (i // 3) * 4.5
        if fajta == "kor":
            l.kor(xx + 4, yy + 1, 0.6, 0.2, kitolt=FEKETE)
        else:
            l.vonal([(xx, yy + 1), (xx + 9, yy + 1)], v, szaggatas=sz)
            if fajta == "athuz":
                _kettos_athuzas(l, [(xx, yy + 1), (xx + 9, yy + 1)], kozte=4)
        l.szoveg(xx + 11, yy, s, 6.5)

    # ---- lábrész
    y0 = 12
    l.teglalap(BAL, y0, JOBB - BAL, 64, 0.35)
    kozep = (BAL + JOBB) / 2
    l.vonal([(kozep, y0), (kozep, y0 + 64)], 0.25)
    l.szoveg(BAL + 3, y0 + 59, "Záradék (ingatlanügyi hatóság):", 7.5, True)
    l.tordel(BAL + 3, y0 + 54, "A változási vázrajz és a területkimutatás az ingatlan-nyilvántartási átvezetésre "
                               "alkalmas. (a 8/2018. (VI. 29.) AM rendelet 51. §-a szerinti záradék helye)", kozep - BAL - 6, 6.5)
    l.szoveg(BAL + 3, y0 + 30, "Kelt: ........................................", 7)
    l.szoveg(BAL + 3, y0 + 20, "P. H.", 7)
    l.szoveg(BAL + 3, y0 + 8, "........................................", 7)
    l.szoveg(BAL + 3, y0 + 4, "záradékoló (név, ingatlanrendező minősítési szám)", 6)
    if ad.get("termofold"):
        l.tordel(BAL + 3, y0 + 42, "Termőföld érintettsége esetén a 30. § szerinti mezőgazdász-záradék helye.", kozep - BAL - 6, 6)
    xr = kozep + 3
    l.szoveg(xr, y0 + 59, "Készítette:", 7.5, True)
    l.szoveg(xr, y0 + 54, ad.get("keszito_szemely", "") or "", 8)
    l.szoveg(xr, y0 + 49, f"Földmérő igazolvány száma: {ad.get('igazolvany', '')}", 7)
    l.szoveg(xr, y0 + 45, f"Minősítési szám: {ad.get('minosites', '') or '–'}", 7)
    if ad.get("minosegtanusito"):
        l.tordel(xr, y0 + 41, f"Minőségtanúsító: {ad['minosegtanusito']}", JOBB - xr - 3, 7)
    if ad.get("hatarrendezes"):
        l.szoveg(xr, y0 + 33, "A telekhatár rendezés akaratunknak megfelelően történt:", 6.5)
    l.szoveg(xr, y0 + 20, f"{ad.get('hely', '')}, {ad.get('datum', datetime.date.today().strftime('%Y. %m. %d.'))}", 7)
    l.szoveg(xr, y0 + 8, "........................................", 7)
    l.szoveg(xr, y0 + 4, "aláírás, bélyegző", 6)
    l.szoveg(kozep, 5, "A változási vázrajz a területkimutatással együtt érvényes!", 7.5, True, "kozep")


def _el(pt, dx, dy):
    return (pt[0] + dx, pt[1] + dy)


def _alr_felirat(x):
    rov = K.MUVAG_ROVID.get(x["muv"], "")
    mo = ",".join(str(K.minoseg_szam(m) or "") for m, _ in x["mo"] if K.minoseg_szam(m))
    return f"{x['betu']} {rov}{mo}".strip()


def _vonalak(g):
    if g.is_empty:
        return []
    if isinstance(g, LineString):
        return [g]
    vs = [x for x in getattr(g, "geoms", []) if isinstance(x, LineString)]
    try:
        m = linemerge(MultiLineString(vs)) if len(vs) > 1 else (vs[0] if vs else None)
    except Exception:
        return vs
    if m is None:
        return []
    return [m] if isinstance(m, LineString) else list(m.geoms)


def _kettos_athuzas(l, pontok, kozte=8.0, hossz=1.6):
    """Kettős áthúzás: a megszűnő vonalat rövid, ferde párvonalak keresztezik (kb. 8 mm-enként)."""
    teljes = sum(math.dist(a, b) for a, b in zip(pontok, pontok[1:]))
    if teljes < 0.5:
        return
    t = min(kozte / 2, teljes / 2)
    while t < teljes:
        x, y, ir = _ponton(pontok, t)
        for d in (-0.35, 0.35):
            c, s = math.cos(ir + math.radians(60)), math.sin(ir + math.radians(60))
            cx, cy = x + d * math.cos(ir), y + d * math.sin(ir)
            l.vonal([(cx - c * hossz / 2, cy - s * hossz / 2), (cx + c * hossz / 2, cy + s * hossz / 2)], 0.25)
        t += kozte


def _ponton(pontok, t):
    for a, b in zip(pontok, pontok[1:]):
        d = math.dist(a, b)
        if t <= d and d > 0:
            r = t / d
            return a[0] + (b[0] - a[0]) * r, a[1] + (b[1] - a[1]) * r, math.atan2(b[1] - a[1], b[0] - a[0])
        t -= d
    a, b = pontok[-2], pontok[-1]
    return b[0], b[1], math.atan2(b[1] - a[1], b[0] - a[0])


def _eszakjel(l, x, y):
    l.felulet([[(x, y + 12), (x - 3, y), (x, y + 3)]], FEKETE)
    l.vonal([(x, y + 12), (x + 3, y), (x, y + 3), (x, y + 12)], 0.25)
    l.szoveg(x, y + 13.5, "É", 9, True, "kozep")


# ================================================================ területkimutatás
OSZLOPOK = (("Hrsz", 26), ("Alrészlet", 18), ("Művelési ág", 30), ("Min. o.", 15), ("Terület (m²)", 26),
            ("Kat. tiszta jöv. (AK)", 30), ("Megjegyzés", 35))


def ak_ertek(terulet, muv, mo, ak_tabla):
    """Aranykorona-érték: terület (ha) × kataszteri tiszta jövedelem (AK/ha) a művelési ág és a minőségi osztály
    szerint. ak_tabla: {"művelésiág-kód/osztály": AK/ha}; ha nincs adat (pl. kivett), None."""
    if not ak_tabla or terulet in (None, "") or muv in (None, K.KIVETT):
        return None
    sz = K.minoseg_szam(mo) if mo else None
    e = ak_tabla.get(f"{muv}/{sz}") if sz else None
    if e in (None, ""):
        return None
    return round(float(terulet) / 10000 * float(e), 2)


def _hu(x):
    return f"{x:.2f}".replace(".", ",")


def ak_parok(a):
    """A változás előtti és utáni állapotban előforduló (művelési ág, minőségi osztály) párok: [(kulcs, felirat)]."""
    elotte, utana = allapotok(a)
    ki = {}
    for d in elotte + utana:
        for x in d["alr"] or []:
            for mo, _ in x["mo"] or []:
                sz = K.minoseg_szam(mo) if mo else None
                if x["muv"] in (None, K.KIVETT) or not sz:
                    continue
                ki[f"{x['muv']}/{sz}"] = f"{K.muvelesi_agak().get(x['muv'], x['muv'])} {sz}. osztály"
    return sorted(ki.items(), key=lambda p: p[1])


def beepitettseg(a):
    """A jelenlegi (változás utáni) állapotban földrészletenként az épületek területe és a beépítettség (%):
    {hrsz: (épület m², %)} – csak ahol van épület."""
    ki = {}
    for f in a.tipusu("FOLDRESZLETEK"):
        if not f.geometria:
            continue
        fp = GE.poligon(f.geometria)
        ep = sum(GE.poligon(e.geometria).intersection(fp).area for e in a.hozzatartozok(f, "EPULETEK") if e.geometria)
        if ep > 0 and fp.area > 0:
            ki[f.get("HRSZ")] = (round(ep), round(ep / fp.area * 100, 1))
    return ki


def kimutatas_sorok(lista, ak_tabla=None, beep=None):
    """A területkimutatás sorai: (hrsz, alr, művelési ág, min.o., terület, AK, megjegyzés, összesítő-e).
    Az AK-oszlop akkor töltődik, ha meg van adva az AK/ha táblázat (ak_tabla)."""
    sorok = []
    osszes_ak = 0.0
    for d in lista:
        if not d["alr"]:
            muv = K.muvelesi_agak().get(d["muv"] or K.KIVETT, "kivett")
            sorok.append((d["hrsz"], "", muv, "", d["terulet"], "", "", False))
            continue
        fr_ak = 0.0
        for x in d["alr"]:
            muv = K.muvelesi_agak().get(x["muv"], "")
            if x["mo"] and len(x["mo"]) > 1:
                for i, (mo, t) in enumerate(x["mo"]):
                    ak = ak_ertek(t, x["muv"], mo, ak_tabla)
                    fr_ak += ak or 0
                    sorok.append((d["hrsz"] if i == 0 and x is d["alr"][0] else "", x["betu"] if i == 0 else "",
                                  muv if i == 0 else "", K.minoseg_szam(mo) or "", t,
                                  "" if ak is None else _hu(ak), "", False))
            else:
                mo = x["mo"][0][0] if x["mo"] else None
                ak = ak_ertek(x["ter"], x["muv"], mo, ak_tabla)
                fr_ak += ak or 0
                sorok.append((d["hrsz"] if x is d["alr"][0] else "", x["betu"], muv,
                              K.minoseg_szam(mo) or "" if mo else "", x["ter"], "" if ak is None else _hu(ak), "",
                              False))
        osszes_ak += fr_ak
        b = (beep or {}).get(d["hrsz"])
        sorok.append(("", "", f"{d['hrsz']} összesen", "", d["terulet"], _hu(fr_ak) if ak_tabla and fr_ak else "",
                      f"beépítettség {str(b[1]).replace('.', ',')} %" if b else "", True))
    sorok.append(("", "", "Mindösszesen", "", sum(d["terulet"] or 0 for d in lista),
                  _hu(osszes_ak) if ak_tabla and osszes_ak else "", "", True))
    return sorok


def _kimutatas_lapok(pdf, a, elotte, utana, ad):
    beep_ut = beepitettseg(a)
    for cim, lista in (("A változás előtti állapot", elotte), ("A változás utáni állapot", utana)):
        sorok = kimutatas_sorok(lista, ad.get("ak_tabla"), beep_ut if lista is utana else None)
        l = pdf.lap(210, 297)
        y = 280
        l.szoveg(105, y, "TERÜLETKIMUTATÁS", 14, True, "kozep")
        y -= 6
        l.szoveg(105, y, f"{ad.get('telepules_nev', '')}, {ad.get('fekves_nev', '')} – {ad.get('valtozas', '')}", 9,
                 igazit="kozep")
        y -= 5
        l.szoveg(105, y, f"Munkaszám: {ad.get('munkaszam', '')}    Adatszolgáltatás: {ad.get('iktatoszam', '')}", 8,
                 igazit="kozep")
        y -= 10
        l.szoveg(15, y, cim, 10, True)
        y -= 3
        x0 = 15
        l.teglalap(x0, y - 7, sum(w for _, w in OSZLOPOK), 7, 0.3, kitolt=(0.92, 0.92, 0.92))
        x = x0
        for c, w in OSZLOPOK:
            l.szoveg(x + 1.5, y - 5, c, 7, True)
            x += w
        y -= 7
        for s in sorok:
            if y < 30:
                l.szoveg(105, 15, "folytatás a következő lapon", 7, igazit="kozep")
                l = pdf.lap(210, 297)
                y = 280
            x = x0
            l.vonal([(x0, y - 6), (x0 + sum(w for _, w in OSZLOPOK), y - 6)], 0.15)
            for (c, w), v in zip(OSZLOPOK, s[:7]):
                jobb = c.startswith("Terület")
                l.szoveg(x + (w - 1.5 if jobb else 1.5), y - 4.5, _ezres(v) if jobb else v, 8, s[7], "jobb" if jobb else "bal")
                x += w
            y -= 6
        l.szoveg(105, 20, "A területkimutatás a változási vázrajzzal együtt érvényes!", 8, True, "kozep")
        l.szoveg(105, 15, "A kataszteri tiszta jövedelmet a 12. § (2)–(3) szerint az ingatlan-nyilvántartási adatok "
                          "alapján kell feltüntetni.", 6.5, igazit="kozep")
    cimek = [c for c in a.tipusu("CIMKOORDINATA") if a.allapot(c) != "valtozatlan"]
    if cimek:
        l = pdf.lap(210, 297)
        l.szoveg(105, 280, "CÍMKOORDINÁTÁK (EOV)", 12, True, "kozep")
        y = 268
        for c, w in (("Hrsz", 30), ("Pontszám", 25), ("Y (E)", 35), ("X (N)", 35), ("Épület", 25)):
            pass
        fej = (("Hrsz", 30), ("Pontszám", 25), ("Y (E)", 35), ("X (N)", 35), ("Épület", 25))
        x = 15
        for c, w in fej:
            l.szoveg(x + 1, y, c, 8, True)
            x += w
        y -= 6
        for c in sorted(cimek, key=lambda c: _hrsz_rend({"hrsz": c.get("HRSZ")})):
            g = c.geometria
            vals = (c.get("HRSZ"), c.get("PONTSZAM") or c.get("FELIRAT"), f"{g[0]:.2f}", f"{g[1]:.2f}", c.get("LEIRAS") or "")
            x = 15
            for (_, w), v in zip(fej, vals):
                l.szoveg(x + 1, y, v, 8)
                x += w
            y -= 5


def _ezres(v):
    if isinstance(v, int):
        return f"{v:,}".replace(",", " ")
    return "" if v is None else str(v)


def kimutatas_xlsx(a, ut, adatok):
    """A területkimutatás Excel-táblában is (szerkeszthető, pl. a kataszteri jövedelem kitöltéséhez)."""
    from openpyxl import Workbook
    from openpyxl.styles import Font
    elotte, utana = allapotok(a)
    wb = Workbook()
    beep_ut = beepitettseg(a)
    for i, (cim, lista) in enumerate((("Változás előtt", elotte), ("Változás után", utana))):
        ws = wb.active if i == 0 else wb.create_sheet()
        ws.title = cim
        ws.append([f"Területkimutatás – {adatok.get('telepules_nev', '')}, {adatok.get('fekves_nev', '')}"])
        ws.append([f"Munkaszám: {adatok.get('munkaszam', '')}", f"Adatszolgáltatás: {adatok.get('iktatoszam', '')}"])
        ws.append([c for c, _ in OSZLOPOK])
        for c in ws[3]:
            c.font = Font(bold=True)
        for s in kimutatas_sorok(lista, adatok.get("ak_tabla"), beep_ut if lista is utana else None):
            ws.append(list(s[:7]))
            if s[7]:
                for c in ws[ws.max_row]:
                    c.font = Font(bold=True)
        for col, (_, w) in zip("ABCDEFG", OSZLOPOK):
            ws.column_dimensions[col].width = w / 2
    __import__("sablonok").xlsx_ment(wb, ut)
    return ut


def koordinatajegyzek_xlsx(a, ut, terulet_tabla=None, mert=None):
    """Koordinátajegyzék a változáshoz: az új és a megszűnő részletpontok külön csoportban, pontszám szerinti
    sorrendben, cm élességgel (pontszám, mért pontszám, Y, X, kód), az új címkoordináták méter élességgel, és – ha
    van – a területszámítás (előzetes, javítás, végleges) külön lapon. mert: a betöltött terepi koordinátajegyzék
    ({név: (Y, X)}) – ebből az új pontok mért pontszáma (azonosítás)."""
    from . import pontok as PO
    mert_psz = {id(x["obj"]): x["mert"] for x in PO.azonositas(a, mert or {})} if mert else {}
    from openpyxl import Workbook
    from openpyxl.styles import Font
    v = a.valtozasok()
    uj = sorted(((o.get("PONTSZAM") or "", o.geometria, o.get("PONTKOD") or "", mert_psz.get(id(o)) or "")
                 for o in v["uj"] if o.tipus == "RESZLETPONTOK" and isinstance(o.geometria, tuple)),
                key=lambda x: _pontkulcs(x[0]))
    megszuno = sorted(((m.get("PONTSZAM") or "", g, m.get("PONTKOD") or "", "") for t, m, g in v["torolt"]
                       if t == "RESZLETPONTOK" and isinstance(g, tuple)), key=lambda x: _pontkulcs(x[0]))
    cimek = sorted(((o.get("HRSZ") or "", o.get("FELIRAT") or "", o.geometria) for o in v["uj"]
                    if o.tipus == "CIMKOORDINATA" and isinstance(o.geometria, tuple)),
                   key=lambda x: (_pontkulcs(x[0]), _pontkulcs(x[1])))
    wb = Workbook()
    ws = wb.active
    ws.title = "Koordinátajegyzék"
    ws.append(["Koordinátajegyzék (EOV)"])
    ws["A1"].font = Font(bold=True, size=12)
    for cim, lista in (("Új pontok", uj), ("Megszűnő pontok", megszuno)):
        ws.append([])
        ws.append([f"{cim} ({len(lista)} db)"])
        ws.cell(ws.max_row, 1).font = Font(bold=True)
        ws.append(["Pontszám", "Mért pontszám", "Y (m)", "X (m)", "Pontkód"])
        for c in ws[ws.max_row]:
            c.font = Font(bold=True)
        for psz, g, kod, mp in lista:
            ws.append([psz, mp, round(g[0], 2), round(g[1], 2), kod])
            ws.cell(ws.max_row, 3).number_format = ws.cell(ws.max_row, 4).number_format = "0.00"
    if cimek:
        ws.append([])
        ws.append([f"Új címkoordináták ({len(cimek)} db, méter élességgel)"])
        ws.cell(ws.max_row, 1).font = Font(bold=True)
        ws.append(["Hrsz", "Sorszám", "Y (m)", "X (m)"])
        for c in ws[ws.max_row]:
            c.font = Font(bold=True)
        for h, sz, g in cimek:
            ws.append([h, sz, round(g[0]), round(g[1])])
    for col, w in zip("ABCDE", (14, 14, 14, 14, 12)):
        ws.column_dimensions[col].width = w
    if terulet_tabla:
        t = wb.create_sheet("Területszámítás")
        t.append(["Hrsz", "Számított terület (m²)", "Előzetes (E)", "Javítás (J)", "Végleges (V)"])
        for c in t[1]:
            c.font = Font(bold=True)
        for s in terulet_tabla:
            t.append([s["hrsz"], s["muszaki"], s["E"], s["J"], s["V"]])
        for col, w in zip("ABCDE", (18, 22, 14, 14, 14)):
            t.column_dimensions[col].width = w
    __import__("sablonok").xlsx_ment(wb, ut)
    return len(uj), len(megszuno)


def _pontkulcs(p):
    import re
    return [(0, int(x)) if x.isdigit() else (1, x) for x in re.split(r"(\d+)", str(p)) if x]
