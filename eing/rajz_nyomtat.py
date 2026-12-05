# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""A rajzlap nyomtatása PDF-be (a CAD-programok PLOT parancsának megfelelője): az aktuális nézet szabványos lapméretre (A4–A1, álló vagy
fekvő), megadott vagy a nézethez igazított méretarányban, kerettel, szövegmezővel, északjellel, léptékvonallal.
Az E-ING objektumok (földrészlet, alrészlet, épület, megszűnő határ, részletpont, felirat) és a segédrajz (a rétegek
színével) kerül a lapra."""
import datetime, math, os, re

from . import cad as C
from . import geom as GE
from .pdf_iro import Pdf

LAPOK = {"A4": (210, 297), "A3": (297, 420), "A2": (420, 594), "A1": (594, 841), "A0": (841, 1189)}
MERETARANYOK = (100, 200, 250, 500, 1000, 1250, 2000, 2500, 4000, 5000, 10000, 20000, 25000, 50000)
FEKETE, SZURKE, PIROS, ZOLD, NARANCS = (0, 0, 0), (0.55, 0.55, 0.55), (0.85, 0.1, 0.1), (0.1, 0.55, 0.2), (0.9, 0.45, 0.05)


def _rgb(hexa):
    if not hexa:
        return FEKETE
    h = hexa.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def ertelmez(spec):
    s = spec.lower()
    lap = next((k for k in LAPOK if k.lower() in s), "A3")
    w, h = LAPOK[lap]
    if "fekv" in s or "land" in s:
        w, h = h, w
    m = re.search(r"1\s*:\s*(\d+)", s)
    return lap, w, h, int(m.group(1)) if m else None


ATVETT_SOR = "A........ sz. záradékolt munkából átvett méretek."


def _szovege(t):
    return "".join(s for s, _ in t) if isinstance(t, (list, tuple)) else str(t)


def _felirat(l, x, y, t, meret, igazit="bal"):
    """Pontfelirat: sima szöveg, vagy [(szöveg, stílus)] szakaszok (stílus: szin, dolt, alahuz – vagy None)."""
    if not isinstance(t, (list, tuple)):
        l.szoveg(x, y, t, meret, igazit=igazit)
        return
    w = sum(l.szoveg_szel(s, meret) for s, _ in t)
    x -= {"bal": 0, "kozep": w / 2, "jobb": w}[igazit]
    for s, st in t:
        st = st or {}
        l.szoveg(x, y, s, meret, szin=st.get("szin", (0, 0, 0)), alahuz=bool(st.get("alahuz")) and bool(s.strip()),
                 dolt=bool(st.get("dolt")))
        x += l.szoveg_szel(s, meret)


def nyomtat(lap_obj, ut, spec="A3 fekvő", cim="", alcim="", keret=None, pont_felirat=None, extra_pontok=None,
            jelmagyarazat=None):
    """cim, alcim: a felhasználó szövegmezője (nem kötelező); a lapra más szöveg nem kerül, csak a rajz, az északjel,
    a léptékvonal és a méretarány.
    keret: (e0, n0, e1, n1) – a nyomtatandó terület (alapból a képernyő nézete);
    pont_felirat: {id(részletpont): szöveg} – a pontszám helyett ez kerül a pont mellé (pl. „1001 (501)”);
    extra_pontok: [(név, (Y, X))] – további pontok kereszttel és névvel (pl. mért, nem E-ING pontok);
    jelmagyarazat: [(jel, szöveg)] – jelek: vonal_uj, vonal_megszuno, pont_uj, pont, kereszt, szoveg."""
    rl = lap_obj.rl
    a = lap_obj.a
    nev, W, H, M = ertelmez(spec)
    BAL, LENT, JOBB, FENT = 10, 10, W - 10, H - 10
    SZM_H = 24 if (cim or alcim) else 0                  # szövegmező magassága (csak ha a felhasználó ad címet)
    rx0, ry0, rx1, ry1 = BAL + 2, LENT + SZM_H + 2, JOBB - 2, FENT - 2
    if keret:
        e0, n0, e1, n1 = keret
    else:
        vw, vh = max(rl.vaszon.winfo_width(), 50), max(rl.vaszon.winfo_height(), 50)
        e0, n1 = rl._vilag(0, 0)
        e1, n0 = rl._vilag(vw, vh)
    pont_felirat = pont_felirat or {}
    ke, kn = (e0 + e1) / 2, (n0 + n1) / 2
    if M is None:
        kell = max((e1 - e0) * 1000 / (rx1 - rx0), (n1 - n0) * 1000 / (ry1 - ry0))
        M = next((m for m in MERETARANYOK if m >= kell), MERETARANYOK[-1])
    sk = 1000 / M                                        # mm / m
    cx, cy = (rx0 + rx1) / 2, (ry0 + ry1) / 2

    def p(e, n):
        return (cx + (e - ke) * sk, cy + (n - kn) * sk)
    pdf = Pdf(cim or "", "")
    l = pdf.lap(W, H)
    l.teglalap(BAL, LENT, JOBB - BAL, FENT - LENT, 0.5)
    l.vag(rx0, ry0, rx1 - rx0, ry1 - ry0)
    # ---- E-ING állomány
    if a is not None:
        R = rl.reteg
        for o in a.objektumok:
            g = o.geometria
            if not g or o.t is None or isinstance(g, tuple):
                continue
            if o.tipus == "ALRESZLETEK" and R["alreszlet"].get():
                for r in g:
                    l.vonal([p(*q) for q in r], 0.13, SZURKE, szaggatas=[1.5, 1])
            elif o.tipus == "EPULETEK" and R["epulet"].get():
                all_ = a.allapot(o)
                l.felulet([[p(*q) for q in r] for r in g], (0.9, 0.9, 0.9),
                          ZOLD if all_ == "uj" else (NARANCS if all_ == "modositott" else FEKETE), 0.35 if all_ != "valtozatlan" else 0.18)
        if R["megszuno"].get():
            for t, m, g in a.torolt:
                if t in ("FOLDRESZLETEK", "EPULETEK") and g:
                    for r in g:
                        l.vonal([p(*q) for q in r], 0.25, PIROS, szaggatas=[2, 1])
        if R["foldreszlet"].get():
            for o in a.tipusu("FOLDRESZLETEK"):
                if not o.geometria:
                    continue
                all_ = a.allapot(o)
                szin = ZOLD if all_ == "uj" else (NARANCS if all_ == "modositott" else FEKETE)
                for r in o.geometria:
                    l.vonal([p(*q) for q in r], 0.5 if all_ != "valtozatlan" else 0.25, szin)
                if R["felirat"].get():
                    c = GE.poligon(o.geometria).representative_point()
                    l.szoveg(*p(c.x, c.y), o.get("FELIRAT") or o.get("HRSZ"), 9 if all_ != "valtozatlan" else 7.5,
                             all_ != "valtozatlan", "kozep", szin)
        if R["reszletpont"].get() and M <= 2000:
            cimkek = []
            for o in a.tipusu("RESZLETPONTOK"):
                g = o.geometria
                if g:
                    x, y = p(*g)
                    if a.allapot(o) == "uj":
                        l.kor(x, y, 0.45, 0.15, ZOLD, kitolt=ZOLD)
                    else:
                        l.kor(x, y, 0.35, 0.12)
                    if R["pontszam"].get() and M <= 1000 and o.get("PONTSZAM") and rx0 <= x <= rx1 and ry0 <= y <= ry1:
                        cimkek.append((x, y, pont_felirat.get(id(o)) or o.get("PONTSZAM")))
            auto = getattr(rl, "felirat_auto", None)
            if cimkek and auto is not None and auto.get():
                from . import pontok as PO
                szak = []
                for o in a.tipusu("FOLDRESZLETEK", "EPULETEK"):
                    for r_ in (o.geometria or []) if not isinstance(o.geometria, tuple) else []:
                        q = [p(*p_) for p_ in r_]
                        szak += [(u, w) for u, w in zip(q, q[1:] + q[:1])
                                 if not (max(u[0], w[0]) < rx0 or min(u[0], w[0]) > rx1 or max(u[1], w[1]) < ry0
                                         or min(u[1], w[1]) > ry1)]
                helyek = PO.felirat_helyek([(x, y, 0.95 * len(_szovege(t)) + 0.3, 1.8) for x, y, t in cimkek], szak,
                                           r=0.5)
                for (x, y, t), (cx, cy) in zip(cimkek, helyek):
                    _felirat(l, cx, cy - 0.65, t, 5, "kozep")
            else:
                for x, y, t in cimkek:
                    _felirat(l, x + 0.6, y + 0.4, t, 5)
    # ---- segédrajz
    for e in rl.ent:
        if not rl.lathato(e):
            continue
        szin = _rgb(rl.retegek.get(e["reteg"], {}).get("szin"))
        t = e["t"]
        if t == "vonal":
            pts = e["p"] + ([e["p"][0]] if e.get("zart") else [])
            l.vonal([p(*q) for q in pts], 0.35, szin)
        elif t in ("kor", "iv"):
            pts = C.iv_pontok(e["c"], e["r"], 0 if t == "kor" else e["a0"], 360 if t == "kor" else e["a1"])
            l.vonal([p(*q) for q in pts], 0.35, szin)
        elif t == "pont":
            x, y = p(*e["p"])
            l.vonal([(x - 1, y), (x + 1, y)], 0.2, szin)
            l.vonal([(x, y - 1), (x, y + 1)], 0.2, szin)
            if e.get("nev"):
                l.szoveg(x + 1.2, y + 0.8, e["nev"], 6, szin=szin)
        elif t == "szoveg":
            x, y = p(*e["p"])
            l.szoveg(x, y, e["s"], max(4, e["h"] * sk * 72 / 25.4), szin=szin, forgas=e["forg"])
        elif t == "meret":
            a_, b_ = C.meret_vonal(e)
            for q1, q2 in ((e["p1"], a_), (e["p2"], b_), (a_, b_)):
                l.vonal([p(*q1), p(*q2)], 0.18, szin)
            c = ((a_[0] + b_[0]) / 2, (a_[1] + b_[1]) / 2)
            ang = math.degrees(math.atan2(b_[1] - a_[1], b_[0] - a_[0]))
            if ang > 90 or ang < -90:
                ang += 180
            x, y = p(*c)
            st = C.meret_stilus(e)
            l.szoveg(x, y + 0.8, C.meret_szoveg(e), 7, igazit="kozep", szin=st["szin"], forgas=ang,
                     alahuz=st["alahuz"], dolt=st["dolt"])
    # ---- további pontok (pl. a terepi koordinátajegyzék nem E-ING pontjai)
    for nev_, g in extra_pontok or ():
        x, y = p(*g[:2])
        if rx0 <= x <= rx1 and ry0 <= y <= ry1:
            l.vonal([(x - 0.8, y - 0.8), (x + 0.8, y + 0.8)], 0.2, NARANCS)
            l.vonal([(x - 0.8, y + 0.8), (x + 0.8, y - 0.8)], 0.2, NARANCS)
            l.szoveg(x + 1.1, y + 0.6, str(nev_), 5, szin=NARANCS)
    l.vissza()
    # ---- jelmagyarázat (a rajzterület jobb alsó sarkában)
    if jelmagyarazat:
        sor = 4.2
        jw = max(l.szoveg_szel(t, 6.5) for _, t in jelmagyarazat) + 14 if hasattr(l, "szoveg_szel") else 60
        jh = sor * len(jelmagyarazat) + 7
        jx, jy = rx1 - jw - 2, ry0 + 2
        l.teglalap(jx, jy, jw, jh, 0.2, kitolt=(1, 1, 1))
        l.szoveg(jx + 2, jy + jh - 4, "Jelmagyarázat", 7, True)
        for i, (jel, t) in enumerate(jelmagyarazat):
            y = jy + jh - 7 - (i + 1) * sor + 1.5
            x = jx + 2
            if jel == "vonal_uj":
                l.vonal([(x, y), (x + 8, y)], 0.5, ZOLD)
            elif jel == "vonal_megszuno":
                l.vonal([(x, y), (x + 8, y)], 0.25, PIROS, szaggatas=[2, 1])
            elif jel == "pont_uj":
                l.kor(x + 4, y, 0.45, 0.15, ZOLD, kitolt=ZOLD)
            elif jel == "pont":
                l.kor(x + 4, y, 0.35, 0.12)
            elif jel == "kereszt":
                l.vonal([(x + 3.2, y - 0.8), (x + 4.8, y + 0.8)], 0.2, NARANCS)
                l.vonal([(x + 3.2, y + 0.8), (x + 4.8, y - 0.8)], 0.2, NARANCS)
            elif jel == "szoveg":
                l.szoveg(x + 4, y - 0.8, "123", 5, igazit="kozep")
            elif jel.startswith("pontszam_"):
                _felirat(l, x + 4, y - 0.8, [("123", C.PONT_STILUS[jel[9:]])], 5, "kozep")
            elif jel == "meret" or jel.startswith("meret_"):
                st = C.MERET_STILUS.get(jel[6:], C.MERET_STILUS["terkepi"])
                l.vonal([(x, y - 0.9), (x + 8, y - 0.9)], 0.18)
                l.szoveg(x + 4, y - 0.4, "12.34", 5, igazit="kozep", szin=st["szin"], alahuz=st["alahuz"],
                         dolt=st["dolt"])
            l.szoveg(x + 11, y - 0.9, t, 6.5)
    # ---- északjel, léptékvonal, szövegmező
    ex, ey = rx1 - 10, ry1 - 18
    l.felulet([[(ex, ey + 12), (ex - 3, ey), (ex, ey + 3)]], FEKETE)
    l.vonal([(ex, ey + 12), (ex + 3, ey), (ex, ey + 3), (ex, ey + 12)], 0.25)
    l.szoveg(ex, ey + 13.5, "É", 9, True, "kozep")
    lep = 10 ** math.floor(math.log10(40 / sk))
    for k in (1, 2, 5, 10):
        if k * lep * sk >= 30:
            lep *= k
            break
    lx, ly = rx0 + 4, ry0 + 4
    l.vonal([(lx, ly), (lx + lep * sk, ly)], 0.6)
    for q in (lx, lx + lep * sk):
        l.vonal([(q, ly - 1), (q, ly + 1)], 0.25)
    l.szoveg(lx + lep * sk / 2, ly + 1.8, f"{lep:g} m", 7, igazit="kozep")
    # 8/2018. AM r. 10. melléklet A.3 d): átvett méreteknél a forrás megjelölése
    atvett = any(e.get("t") == "meret" and e.get("fajta") == "atvett" and rl.lathato(e) for e in rl.ent)
    if SZM_H:
        l.vonal([(BAL, LENT + SZM_H), (JOBB, LENT + SZM_H)], 0.35)
        l.szoveg(BAL + 4, LENT + SZM_H - 9, cim or "", 11, True)
        l.szoveg(BAL + 4, LENT + SZM_H - 16, alcim or "", 8)
        if atvett:
            l.szoveg(BAL + 4, LENT + SZM_H - 21.5, ATVETT_SOR, 7, szin=C.MERET_STILUS["atvett"]["szin"], dolt=True)
    elif atvett:
        l.szoveg(rx0 + 4, ry0 + 9, ATVETT_SOR, 7, szin=C.MERET_STILUS["atvett"]["szin"], dolt=True)
    if SZM_H:
        l.szoveg(JOBB - 4, LENT + SZM_H - 9, f"M = 1:{M}", 11, True, "jobb")
    else:
        l.szoveg(rx1 - 2, ry0 + 2, f"M = 1:{M}", 8, True, "jobb")
    pdf.ment(ut)
    return M
