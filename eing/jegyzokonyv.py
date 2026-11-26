# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Jegyzőkönyvek és kimutatások az E-ING változáshoz (Excel):

- területszámítási jegyzőkönyv: földrészletenként a töréspontok (pontszám, Y, X) és a koordinátákból számított
  terület (Gauss-féle trapézképlet), a jogi területtel összevetve;
- ellenőrző mérés: a mért (betöltött) pontok és az állomány részletpontjainak eltérése pontszám szerint, a megadott
  hibahatárral;
- érintett szomszédos földrészletek: a változással érintett földrészletekkel közös határú földrészletek (a
  tulajdonosok kiértesítéséhez), a közös határ hosszával.

A fájlokba csak a felhasználó adatai kerülnek (nincs program- vagy készítőjelölés)."""
import math

from . import geom as GE


def _munkafuzet():
    from openpyxl import Workbook
    wb = Workbook()
    wb.properties.creator = ""
    wb.properties.lastModifiedBy = ""
    return wb


def _fej(ws, sor, oszlopok, szelek):
    from openpyxl.styles import Font
    ws.append(oszlopok)
    for c in ws[ws.max_row]:
        c.font = Font(bold=True)
    for i, w in enumerate(szelek):
        ws.column_dimensions[chr(65 + i)].width = w


def _pontszamok(a):
    """(E, N) kerekítve → pontszám az állomány részletpontjaiból."""
    return {(round(g[0], 2), round(g[1], 2)): o.get("PONTSZAM") or ""
            for o in a.tipusu("RESZLETPONTOK") if isinstance(o.geometria, tuple) for g in [o.geometria]}


def terulet_koordinatakbol(gyuru):
    """Gauss-féle területképlet: 2T = Σ y_i (x_(i+1) − x_(i−1)); vissza: abszolút terület (m²)."""
    n = len(gyuru)
    return abs(sum(gyuru[i][0] * (gyuru[(i + 1) % n][1] - gyuru[i - 1][1]) for i in range(n))) / 2


def teruletszamitas_xlsx(a, ut, csak_valtozott=True):
    """Területszámítási jegyzőkönyv: földrészletenként a töréspontok koordinátái és a számított terület."""
    ws = (wb := _munkafuzet()).active
    ws.title = "Területszámítás"
    ps = _pontszamok(a)
    from openpyxl.styles import Font
    ws.append(["Területszámítás koordinátákból (EOV)"])
    ws["A1"].font = Font(bold=True, size=12)
    db = 0
    for f in a.tipusu("FOLDRESZLETEK"):
        if not f.geometria or (csak_valtozott and a.allapot(f) == "valtozatlan"):
            continue
        db += 1
        ws.append([])
        ws.append([f"Hrsz: {f.get('HRSZ')}", f"állapot: {a.allapot(f)}"])
        ws.cell(ws.max_row, 1).font = Font(bold=True)
        _fej(ws, 0, ["Pontszám", "Y (m)", "X (m)"], [16, 16, 16, 18])
        osszes = 0.0
        for i, gy in enumerate(f.geometria):
            if i:
                ws.append(["(belső gyűrű)"])
            for p in gy:
                ws.append([ps.get((round(p[0], 2), round(p[1], 2)), ""), round(p[0], 2), round(p[1], 2)])
            t = terulet_koordinatakbol(gy)
            osszes += t if i == 0 else -t
        ws.append(["Számított terület (m²)", round(osszes, 2)])
        ws.append(["Jogi terület (m²)", f.szam("JOGI_TERULET")])
        ws.append(["Eltérés (m²)", round((f.szam("JOGI_TERULET") or 0) - osszes, 2)])
        for r in range(ws.max_row - 2, ws.max_row + 1):
            ws.cell(r, 1).font = Font(bold=True)
    __import__("sablonok").xlsx_ment(wb, ut)
    return db


def ellenorzo_meres(a, mert, hatar=0.10):
    """Mért pontok összevetése az állomány részletpontjaival pontszám szerint.
    mert: {pontszám: (E, N)}; vissza: [(pontszám, dE, dN, d, megfelel-e)] pontszám szerint rendezve."""
    nyilv = {o.get("PONTSZAM"): o.geometria for o in a.tipusu("RESZLETPONTOK")
             if o.get("PONTSZAM") and isinstance(o.geometria, tuple)}
    ki = []
    for psz, (e, n) in mert.items():
        g = nyilv.get(str(psz))
        if g is None:
            continue
        de, dn = e - g[0], n - g[1]
        d = math.hypot(de, dn)
        ki.append((str(psz), de, dn, d, d <= hatar))
    return sorted(ki, key=lambda s: [(0, int(x)) if x.isdigit() else (1, x) for x in __import__("re").split(r"(\d+)", s[0]) if x])


def ellenorzo_meres_xlsx(a, mert, ut, hatar=0.10):
    sorok = ellenorzo_meres(a, mert, hatar)
    ws = (wb := _munkafuzet()).active
    ws.title = "Ellenőrző mérés"
    from openpyxl.styles import Font
    ws.append([f"Ellenőrző mérés – hibahatár {hatar:.2f} m"])
    ws["A1"].font = Font(bold=True, size=12)
    ws.append([])
    _fej(ws, 0, ["Pontszám", "ΔY (m)", "ΔX (m)", "Eltérés (m)", "Megfelel"], [14, 12, 12, 14, 12])
    for psz, de, dn, d, ok in sorok:
        ws.append([psz, round(de, 3), round(dn, 3), round(d, 3), "igen" if ok else "NEM"])
        if not ok:
            for c in ws[ws.max_row]:
                c.font = Font(bold=True)
    ws.append([])
    ws.append([f"Összevetett pontok: {len(sorok)}", f"hibahatáron kívül: {sum(1 for s in sorok if not s[4])}"])
    __import__("sablonok").xlsx_ment(wb, ut)
    return sorok


def szomszedok(a, minimum=0.05):
    """A változással érintett (új, módosult, megszűnt) földrészletekkel közös határú, változatlan földrészletek:
    [(hrsz, közös határ hossza m, mely érintett földrészlet(ek)hez)]."""
    erintett = []
    v = a.valtozasok()
    for o in v["uj"] + v["modositott"]:
        if o.tipus == "FOLDRESZLETEK" and o.geometria:
            erintett.append((o.get("HRSZ"), GE.poligon(o.geometria)))
    for t, m, g in v["torolt"]:
        if t == "FOLDRESZLETEK" and g:
            erintett.append((m.get("HRSZ"), GE.poligon(g)))
    if not erintett:
        return []
    from shapely.ops import unary_union
    hatar = unary_union([q.boundary for _, q in erintett]).buffer(0.001, cap_style=2)
    ki = {}
    for f in a.tipusu("FOLDRESZLETEK"):
        if not f.geometria or a.allapot(f) != "valtozatlan":
            continue
        p = GE.poligon(f.geometria)
        hossz = p.boundary.intersection(hatar).length
        if hossz < minimum:
            continue
        mely = {h for h, q in erintett if p.boundary.intersection(q.boundary.buffer(0.001, cap_style=2)).length >= minimum}
        ki[f.get("HRSZ")] = (hossz, mely)
    return sorted(((h, round(e[0], 2), ", ".join(sorted(e[1]))) for h, e in ki.items()),
                  key=lambda s: [(0, int(x)) if x.isdigit() else (1, x) for x in __import__("re").split(r"(\d+)", s[0]) if x])


def szomszedok_xlsx(a, ut):
    sorok = szomszedok(a)
    ws = (wb := _munkafuzet()).active
    ws.title = "Szomszédok"
    from openpyxl.styles import Font
    ws.append(["Érintett szomszédos földrészletek (kiértesítéshez)"])
    ws["A1"].font = Font(bold=True, size=12)
    ws.append([])
    _fej(ws, 0, ["Hrsz", "Közös határ (m)", "Érintett földrészlet", "Tulajdonos(ok)", "Értesítés módja", "Megjegyzés"],
         [14, 16, 22, 34, 18, 26])
    for h, hossz, mely in sorok:
        ws.append([h, hossz, mely, "", "", ""])
    __import__("sablonok").xlsx_ment(wb, ut)
    return sorok
