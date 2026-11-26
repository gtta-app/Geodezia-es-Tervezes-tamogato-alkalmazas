# -*- coding: utf-8 -*-
# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Mérőállomás-formátumok beolvasása a „Geodéziai számítások” fülhöz.

A beolvasók a formátumok elterjedt értelmezését követik; ahol ez hibás vagy hiányos (pl. FOIF É/K felcserélése,
Nikon RAW CP/SO rekord, RW5 láb/gon egység, Sokkia magassági szög), ott a formátum leírása szerinti helyes
értelmezést használom.

  Trimble M5 (.m5) · Trimble JobXML (.jxl – a formátum ismerete alapján, minta nélkül) ·
  Topcon GTS-700 (.gts7, .700) + koordináták (.yxz) · Topcon GTS-210/310 (.210) ·
  Carlson SurvCE / TDS (.rw5) · FOIF (.mes) · Sokkia SDR (.sdr, .crd) · Sokkia SET (.scr, .set) ·
  Nikon (.nik, .raw) · Geodimeter (.job, .are) · Geodat 124 (.gdt)

Minden függvény Adat objektumot ad vissza (geo_mag). Kétfekvéses mérésnél a két távcsőállás közepelődik."""
import math, re
from pathlib import Path
from geo_mag import Adat, Hiba, kis, norm, PI2

# LandXML-író programok azonosítója (az <Application> elemben), amelyek a CgPoint-ot „x y z” sorrendben írják
_XYZ_IRO = re.compile(r"total\s*open\s*station|tops", re.I)

LAB = 0.3048


def _sorok(ut):
    b = Path(ut).read_bytes()
    for k in ("utf-8-sig", "cp1250", "latin-1"):
        try:
            return b.decode(k).splitlines()
        except UnicodeDecodeError:
            pass
    return b.decode("latin-1", "replace").splitlines()


def _f(s):
    s = str(s).strip().replace(",", ".")
    return float(s) if s not in ("", "+", "-") else None


def dms(s):
    """DDD.MMSSttt (ál-tizedes fok-perc-másodperc) → radián. Kevesebb tizedesnél jobbról nullákkal egészül ki."""
    s = str(s).strip()
    if not s:
        return None
    neg = s.startswith("-")
    eg, _, tz = s.lstrip("+-").partition(".")
    tz = (tz + "0000")[:max(4, len(tz))]
    v = math.radians(int(eg or 0) + int(tz[:2]) / 60 + float(tz[2:4] + "." + (tz[4:] or "0")) / 3600)
    return -v if neg else v


def gon(s):
    v = _f(s)
    return None if v is None else v * math.pi / 200


def fok(s):
    v = _f(s)
    return None if v is None else math.radians(v)


def _uj(nev, ut):
    ad = Adat(Path(ut).stem)
    ad.utvonal = str(ut)
    ad.par[55] = nev
    return ad


def hozzaad(a, m):
    """Mérés felvétele az álláspontra; ha ugyanarra a pontra már van I. távcsőállású mérés, és ez a II. távcsőállás
    (az irány ~180°-kal tér el, a két zenitszög összege ~360°), a kettő közepe kerül a jegyzőkönyvbe."""
    m = {k: v for k, v in m.items() if v is not None and v != ""}
    if not m.get("id") or len(m) < 2:                  # pontszám nélküli irányzás (pl. Nikon F1 üres ponttal) kimarad
        return
    for e in a["mer"]:
        if e["id"] != m["id"] or e.get("hz") is None or m.get("hz") is None or e.get("_ket"):
            continue
        if abs(kis(m["hz"] - e["hz"] - math.pi)) < 0.01 and \
                (e.get("v") is None or m.get("v") is None or abs(e["v"] + m["v"] - PI2) < 0.01):
            e["hz"] = norm(e["hz"] + kis(m["hz"] - math.pi - e["hz"]) / 2)
            if e.get("v") is not None and m.get("v") is not None:
                e["v"] = (e["v"] + PI2 - m["v"]) / 2
            for k in ("ft", "vt", "dm"):
                if e.get(k) is not None and m.get(k) is not None:
                    e[k] = (e[k] + (m[k] if k != "dm" else m[k])) / 2
                elif m.get(k) is not None:
                    e[k] = m[k]
            e["_ket"] = True
            return
    a["mer"].append(m)


def _veg(ad):
    for a in ad.allasok:
        for m in a["mer"]:
            m.pop("_ket", None)
    if not ad.allasok and not ad.coo:
        raise Hiba("A fájlban nem találtam értelmezhető mérést vagy koordinátát.")
    return ad


def _eov(a, b):
    """Két vízszintes koordinátából (E, N): EOV-ben a 400 000 fölötti a keleti (Y); egyébként az adott sorrend marad."""
    if a is not None and b is not None and b > 400000 > a:
        return b, a
    return a, b


# ------------------------------------------------------------------ Trimble
def trimble_m5(ut):
    """Trimble (Zeiss) M5: 119 karakteres, oszlophelyes sorok, „For M5” kezdettel; soronként 3 értékblokk."""
    ad = _uj("Trimble M5", ut)
    a = None
    ih = th = None
    blk, p_ix, c_ix, kiosztas = "", 15, 10, False
    for n, sor in enumerate(_sorok(ut), 1):
        if not sor.strip() or sor.startswith("END"):
            continue
        if sor[:6] not in ("For M5", "For_M5"):
            raise Hiba(f"{n}. sor: nem Trimble M5 formátum.")
        sor = sor.ljust(119)
        tip = sor[17:19]
        pn = kod = ""
        if tip == "TI":
            info = sor[21:48].strip()
            if info:
                blk = "POLAR" if info == "POLAR" else (info if re.fullmatch(r"[KU]N STAT", info) else "")
        elif tip == "PI":
            if not kiosztas and sor[47] == " " and sor[21:48].strip():
                # gyakori változat (pl. Trimble/Zeiss Elta): a pontszám a 40. oszlopig jobbra igazítva, utána a kód
                pn, kod = sor[21:40].strip(), sor[40:48].strip()
            else:
                pn, kod = sor[21 + p_ix:33 + p_ix].strip(), sor[21 + c_ix:26 + c_ix].strip()
        m, E, N, Z = {}, None, None, None
        for pos in (49, 72, 95):
            t, ert, egys = sor[pos:pos + 2].strip(), sor[pos + 3:pos + 17].strip(), sor[pos + 18:pos + 22].strip().lower()
            if not t or not ert:
                continue
            if t in ("20", "21", "22"):
                kiosztas = True
                with_ix = int(float(ert)) - 1
                if t == "21":
                    c_ix = with_ix
                elif t == "22":
                    p_ix = with_ix
                continue
            if t in ("01", "02", "03", "04", "05", "06"):
                continue
            if t in ("Hz", "V1", "V3"):
                sz = {"dms": dms, "gon": gon, "deg": fok, "grad": gon}.get(egys)
                if sz is None:
                    raise Hiba(f"{n}. sor: ismeretlen szögegység ({egys}).")
                v = sz(ert)
                if t == "Hz":
                    m["hz"] = v
                else:
                    m["v"] = v if t == "V1" else norm(math.pi / 2 - v)
                continue
            try:
                v = _f(ert)
            except ValueError:
                continue
            if v is None:
                continue
            if egys == "ft":
                v *= LAB
            if t == "SD" and v > 0.001:
                m["ft"] = v
            elif t == "HD" and v > 0.001:
                m["vt"] = v
            elif t == "h":
                m["dm"] = v
            elif t == "ih":
                ih = v
                if a is not None and not a["mer"]:
                    a["ih"] = v
            elif t == "th":
                th = v
            elif t in ("X", "N_"):
                N = v
            elif t in ("Y", "E_"):
                E = v
            elif t in ("Z", "Z_"):
                Z = v
        if not pn:
            continue
        if E is not None or N is not None or Z is not None:
            ad.beallit(pn, E if N is not None else None, N if E is not None else None, Z,
                       kod if kod and kod != "S" else None)
        if kod == "S":
            a = ad.uj_allas(pn, ih)
            ih = None
        elif m and (not re.fullmatch(r"[A-J]", kod) or blk == "POLAR"):
            if a is None:
                a = ad.uj_allas("ALL1")
            hozzaad(a, {"id": pn, **m, "jm": th, "kod": kod or None})
    return _veg(ad)


def trimble_jxl(ut):
    """Trimble JobXML (.jxl): StationRecord / TargetRecord / PointRecord. A szögek tizedes fokban vannak."""
    import xml.etree.ElementTree as ET
    try:
        gy = ET.parse(str(ut)).getroot()
    except ET.ParseError as e:
        raise Hiba(f"Hibás XML: {e}")
    ad = _uj("Trimble JobXML", ut)

    def sz(el, nev):
        if el is None:
            return None
        x = el.find(nev)
        return x.text.strip() if x is not None and x.text and x.text.strip() else None
    allas, cel = {}, {}
    for r in gy.iter():
        t = r.tag.split("}")[-1]
        if t == "StationRecord":
            nev = sz(r, "StationName")
            if nev:
                allas[r.get("ID")] = ad.uj_allas(nev, _f(sz(r, "TheodoliteHeight") or ""))
        elif t == "TargetRecord":
            cel[r.get("ID")] = _f(sz(r, "TargetHeight") or "")
        elif t == "PointRecord":
            nev = sz(r, "Name")
            if not nev or sz(r, "Deleted") == "true":
                continue
            kod = sz(r, "Code")
            for g in ("Grid", "ComputedGrid"):
                e = r.find(g)
                if e is not None and sz(e, "North") and sz(e, "East"):
                    c = ad.coo.get(nev)
                    if not c or c.get("E") is None or g == "Grid":
                        ad.beallit(nev, _f(sz(e, "East")), _f(sz(e, "North")), _f(sz(e, "Elevation") or ""), kod)
                    break
            k = r.find("Circle")
            a = allas.get(sz(r, "StationID"))
            if k is not None and a is not None and sz(k, "HorizontalCircle"):
                m = {"id": nev, "hz": fok(sz(k, "HorizontalCircle")), "v": fok(sz(k, "VerticalCircle") or ""),
                     "ft": _f(sz(k, "EDMDistance") or ""), "jm": cel.get(sz(r, "TargetID")), "kod": kod}
                if m["ft"] is not None and m["ft"] <= 0.001:
                    m["ft"] = None
                hozzaad(a, m)
    return _veg(ad)


# ------------------------------------------------------------------ Topcon
def topcon_gts700(ut):
    """Topcon GTS-700 / GTS-7 nyers fájl: kulcsszó az 1–7. oszlopban, az adatok a 9. oszloptól vesszővel.
    STN (álláspont), XYZ, BKB, BS/FS/SS (irányzott pont) + HV / SD / HD (mérés). Szög: DDD.MMSS vagy gon (UNITS)."""
    ad = _uj("Topcon GTS-700", ut)
    a = None
    szog, lab = dms, 1.0
    pn = kod = jm = None
    for sor in _sorok(ut):
        sor = sor.strip()
        if not sor:
            continue
        ksz = sor[:7].upper().strip()
        d = [x.strip() for x in sor[8:].split(",")]
        g = lambda i: d[i] if i < len(d) and d[i] != "" else None
        if ksz == "UNITS":
            lab = LAB if (g(0) or "M").upper().startswith("F") else 1.0
            szog = gon if (g(1) or "D").upper().startswith("G") else dms
        elif ksz == "STN":
            pn, kod, jm = g(0), g(2), None
            a = ad.uj_allas(pn, _f(g(1) or ""))
            if kod:
                ad.beallit(pn, kod=kod)
        elif ksz == "XYZ" and pn:
            ad.beallit(pn, _f(g(0) or ""), _f(g(1) or ""), _f(g(2) or ""), kod)
        elif ksz == "BKB" and a is not None and g(0):
            hozzaad(a, {"id": g(0), "hz": szog(g(2) or "")})
            pn = None
        elif ksz in ("BS", "FS", "SS", "RES_OBS"):
            pn, jm, kod = g(0), _f(g(1) or ""), g(2)
            if jm is not None:
                jm *= lab
        elif ksz in ("HV", "SD", "HD") and a is not None and pn and pn != a["id"]:
            m = {"id": pn, "hz": szog(g(0) or ""), "jm": jm, "kod": kod}
            if ksz == "HV":
                m["v"] = szog(g(1) or "")
            elif ksz == "SD":
                m["v"] = szog(g(1) or "")
                t = _f(g(2) or "")
                if t is not None and t > 0.001:
                    m["ft"] = t * lab
            else:
                t, dh = _f(g(1) or ""), _f(g(2) or "")
                m["vt"] = t * lab if t is not None else None
                m["dm"] = dh * lab if dh is not None else None
            hozzaad(a, m)
    return _veg(ad)


def topcon_coo(ut, ad=None):
    """Topcon koordinátafájl (.yxz): pontszám, koordináta, koordináta, magasság, kód."""
    ad = ad or _uj("Topcon koordináták", ut)
    for sor in _sorok(ut):
        d = [x.strip() for x in sor.split(",")]
        if len(d) < 3 or not d[0]:
            continue
        try:
            y, x = _f(d[1]), _f(d[2])
        except ValueError:
            continue
        z = _f(d[3]) if len(d) > 3 and d[3] else None
        # szokás szerint az első érték az északi, a második a keleti; EOV-nél a nagyságrend dönt
        E, N = _eov(x, y) if (x or 0) > 400000 > (y or 0) or (y or 0) > 400000 > (x or 0) else (x, y)
        if d[0] not in ad.coo or ad.coo[d[0]].get("E") is None:
            ad.beallit(d[0], E, N, z, d[4] if len(d) > 4 and d[4] else None)
    return _veg(ad)


def _txt2(s, d):
    """Előjeles, bevezető nullás egész → szám d tizedessel (pl. +000200250, 3 → 200.250)."""
    s = s.strip(" +")
    neg = s.startswith("-")
    s = s.lstrip("0-+")
    if not s.isdigit() and s != "":
        return None
    v = int(s or 0) / 10 ** d
    return -v if neg else v


def topcon_210(ut):
    """Topcon GTS-210/310 soros adatfolyam (.210): STX…ETX rekordok; álláspontok ' jellel, irányzott pontok _+ jellel."""
    ad = _uj("Topcon GTS-210", ut)
    buf = ""
    for sor in _sorok(ut):
        if sor[:1] == "\x02":
            buf += sor[1:129]
        elif sor[:1] == "_":
            buf += sor
    buf = buf.rstrip("\x04 ")
    a = None
    for resz in buf.split("'"):
        if resz in ("_", ""):
            continue
        p = resz.find("_+")
        if not resz.startswith("_+"):
            stbuf = (resz if p == -1 else resz[:p]).strip()
            e = re.match(r"^(.*?)_?\((.*?)\)_?\s*([-+0-9.]*)", stbuf)   # „állópont_(kód)műszermagasság”
            if e:
                nev, kod, mag = e.group(1).strip("_ "), e.group(2).strip("_ "), e.group(3)
            else:
                st = stbuf.split("_")
                nev, kod, mag = st[0].strip("_()"), "", st[-1].strip("_()") if len(st) > 1 else ""
            try:
                ih = _f(mag)
            except ValueError:
                ih = None
            if not nev:                                      # név nélküli (gyors) álláspont
                nev = f"ALL{sum(1 for x in ad.allasok if x['id'].startswith('ALL')) + 1}"
            a = ad.uj_allas(nev, ih)
            if kod:
                ad.beallit(nev, kod=kod)
        while p != -1:
            q = resz.find("_+", p + 2)
            t = resz[p + 2:] if q == -1 else resz[p + 2:q]
            p = q
            m = None
            if re.search("x.*y.*z", t):
                r = t.split("_")
                if len(r) >= 4:
                    x, y, z = (_txt2(r[i].strip().lstrip("xyz"), 3) for i in (1, 2, 3))
                    ad.beallit(r[0].strip(), y, x, z if z else None)          # x = északi, y = keleti
                continue
            # a vízszintes irány utáni betű a szögegység: d = fok-perc-másodperc, g = újfok (gon)
            szog = lambda s, e: gon(f"{_txt2(s, 4):.4f}") if e == "g" and _txt2(s, 4) is not None else fok(_dms4(s))
            if re.search(r"_ \?\+", t):
                nev, r = t.split("?", 1)
                r = r.strip("_")
                m = {"id": nev.strip("_+ "), "ft": _txt2(r[1:9], 3), "v": szog(r[10:17], r[25:26]),
                     "hz": szog(r[18:25], r[25:26])}
                kp = 47
            elif re.search(r"_ <", t):
                nev, r = t.split("<", 1)
                r = r.strip("_")
                m = {"id": nev.strip("_+ "), "v": szog(r[0:7], r[15:16]), "hz": szog(r[8:15], r[15:16])}
                kp = 24
            elif re.search(r"_ W\+", t):
                nev, r = t.split("W", 1)
                r = r.strip("_")
                m = {"id": nev.strip("_+ "), "ft": _txt2(r[1:9], 3), "v": szog(r[11:18], r[27:28]),
                     "hz": szog(r[20:27], r[27:28])}
                N, E, Z = _txt2(r[29:39], 3), _txt2(r[40:50], 3), _txt2(r[51:61], 3)
                if N is not None and E is not None:
                    ad.beallit(m["id"], E, N, Z)
                kp = 77
            if m is None or a is None:
                continue
            v = r.rfind(",")
            if v != -1:
                kod = r[kp:v].strip("_*,")
                m["kod"] = kod or None
                try:
                    m["jm"] = _f(r[v + 1:])
                except ValueError:
                    pass
            if m.get("ft") is not None and m["ft"] <= 0.001:
                m["ft"] = None
            hozzaad(a, m)
    return _veg(ad)


def _dms4(s):
    """7 jegyű DDDMMSS (4 tizedesű ál-tizedes) → tizedes fok szövegként."""
    v = _txt2(s, 4)
    if v is None:
        return ""
    r = dms(f"{v:.4f}")
    return f"{math.degrees(r):.8f}"


# ------------------------------------------------------------------ Carlson SurvCE / TDS RW5
def survce_rw5(ut):
    """SurvCE / TDS nyers fájl (.rw5): vesszővel tagolt, kétbetűs címkés mezők. OC = álláspont, SP = koordináta,
    LS = műszer- és jelmagasság, TR/SS/BD/BR/FD/FR/BK = mérés (AR irány, ZE zenit, VA magassági szög, CE Δm, SD, HD)."""
    ad = _uj("SurvCE RW5", ut)
    a = None
    ih = th = None
    szog, lab = dms, 1.0
    for sor in _sorok(ut):
        sor = sor.strip("[]; \t")
        if not sor or sor.startswith("--"):
            continue
        d = sor.split(",")
        tip = d[0].strip().upper()
        mez = {}
        for x in d[1:]:
            x = x.strip()
            if x.startswith("--"):
                mez["--"] = x[2:].strip()
            elif len(x) >= 2:
                mez[x[:2].strip().upper()] = x[2:].strip()
        sz = lambda k: _f(mez[k]) if mez.get(k) not in (None, "") else None
        if tip == "MO":
            if mez.get("UN") == "0":                    # nemzetközi láb
                lab = LAB
            elif mez.get("UN") == "2":                  # amerikai földmérő láb
                lab = 1200 / 3937
            if mez.get("AU") == "1":
                szog = gon
        elif tip == "LS":
            if sz("HI") is not None:
                ih = sz("HI") * lab
                if a is not None and not a["mer"] and a.get("ih") is None:
                    a["ih"] = ih
            if sz("HR") is not None:
                th = sz("HR") * lab
        elif tip in ("OC", "SP"):
            nev = mez.get("OP") or mez.get("PN")
            if not nev:
                continue
            if sz("N") is not None and sz("E") is not None:
                ad.beallit(nev, sz("E") * lab, sz("N") * lab, sz("EL") * lab if sz("EL") is not None else None,
                           mez.get("--") or None)
            if tip == "OC":
                a = ad.uj_allas(nev, ih)
        elif tip in ("TR", "SS", "BD", "BR", "FD", "FR", "BK"):
            nev = mez.get("FP") or mez.get("BP")
            if not nev:
                continue
            if a is None or (mez.get("OP") and mez["OP"] != a["id"]):
                a = ad.uj_allas(mez.get("OP") or "ALL1", ih)
            m = {"id": nev, "jm": th, "kod": mez.get("--") or None}
            if mez.get("AR"):
                m["hz"] = szog(mez["AR"])
            elif mez.get("BS") and tip == "BK":
                m["hz"] = szog(mez["BS"])
            elif mez.get("AL"):
                m["hz"] = norm(-szog(mez["AL"]))
            if mez.get("ZE"):
                m["v"] = szog(mez["ZE"])
            elif mez.get("VA"):
                m["v"] = norm(math.pi / 2 - szog(mez["VA"]))
            elif sz("CE") is not None:
                m["dm"] = sz("CE") * lab
            if sz("SD") is not None and sz("SD") > 0.001:
                m["ft"] = sz("SD") * lab
            if sz("HD") is not None and sz("HD") > 0.001:
                m["vt"] = sz("HD") * lab
            if m.get("hz") is not None or m.get("ft") is not None:
                hozzaad(a, m)
    return _veg(ad)


# ------------------------------------------------------------------ FOIF
def foif(ut):
    """FOIF (.mes): vesszős rekordok – A álláspont (pont, N, E, Z, műszermagasság), B/H tájékozó pont,
    F/G mérés (pont, vízsz. szög, zenitszög fél másodpercben, vízsz. táv., ferde táv., Δm, jelmagasság, N, E, Z)."""
    ad = _uj("FOIF", ut)
    s = _sorok(ut)
    if not s or not s[0].startswith(" "):
        raise Hiba("Nem FOIF .mes formátum (a fejlécnek szóközzel kell kezdődnie).")
    a = None
    for sor in s[1:]:
        d = [x.strip() for x in sor.strip().split(",")]
        g = lambda i: _f(d[i]) if i < len(d) and d[i] != "" else None
        if d[0] == "A" and len(d) > 1:
            if g(2) is not None and g(3) is not None and (g(2) or g(3)):
                ad.beallit(d[1], g(3), g(2), g(4))
            a = ad.uj_allas(d[1], g(5))
        elif d[0] in ("B", "H") and len(d) > 4:
            if g(3) is not None and g(4) is not None and (g(3) or g(4)):
                ad.beallit(d[1], g(4), g(3), g(5))
        elif d[0] in ("F", "G") and len(d) > 3 and a is not None:
            m = {"id": d[1], "hz": math.radians(g(2) / 7200), "v": math.radians(g(3) / 7200), "jm": g(7)}
            if g(5) is not None and g(5) > 0.001:
                m["ft"] = g(5)
            elif g(4) is not None and g(4) > 0.001:
                m["vt"] = g(4)
            if g(8) is not None and g(9) is not None and (g(8) or g(9)) and d[1] not in ad.coo:
                ad.beallit(d[1], g(9), g(8), g(10))
            hozzaad(a, m)
    return _veg(ad)


# ------------------------------------------------------------------ Sokkia
def sokkia_sdr(ut):
    """Sokkia SDR20/SDR33 (.sdr, .crd): oszlophelyes rekordok – 00 fejléc (egységek), 02 álláspont, 03 jelmagasság,
    08 koordináta, 09F1/09F2 mérés. Szögek tizedes fokban vagy gonban."""
    ad = _uj("Sokkia SDR", ut)
    hosszu = False
    szog, lab, ne, bal = fok, 1.0, False, False
    a = None
    jm = None

    def mezo(s, k, h, fv=None):
        x = s[k:k + h].strip()
        if not x:
            return None
        if fv is None:
            return x
        try:
            return fv(x)
        except ValueError:
            return None
    tav = lambda x: _f(x) * lab

    def pont(x):
        x = (x or "").strip()
        return re.sub(r"^0*([1-9][0-9]*)$", r"\1", x) or "0"

    def koord(s, nev, k, h, kod):
        v1, v2, z = mezo(s, k, h, tav), mezo(s, k + h, h, tav), mezo(s, k + 2 * h, h, tav)
        if kod and set(kod) <= {"."}:
            kod = None
        if (v1 is not None and v2 is not None) or z is not None:
            N, E = (v1, v2) if ne else (v2, v1)
            ad.beallit(nev, E if N is not None else None, N if E is not None else None, z, kod)
    for sor in _sorok(ut):
        t = sor[:2]
        if t == "00":
            hosszu = sor[4:9] == "SDR33"
            e = sor.rstrip()[-6:]
            if len(e) == 6 and e.isdigit():
                szog = gon if e[0] == "2" else fok
                lab = LAB if e[1] == "2" else 1.0
                ne, bal = e[4] == "1", e[5] == "2"
        elif t == "01" and "Ruide R2" in sor:
            hosszu = True
        elif t == "10":
            hosszu = sor[20:21] == "1"
        elif t == "02":
            if hosszu:
                nev, ih, kod, k, h = pont(sor[4:20]), mezo(sor, 68, 16, tav), mezo(sor, 84, 16), 20, 16
            else:
                nev, ih, kod, k, h = pont(sor[4:8]), mezo(sor, 38, 10, tav), mezo(sor, 48, 16), 8, 10
            a = ad.uj_allas(nev, ih)
            koord(sor, nev, k, h, kod)
        elif t == "03":
            jm = mezo(sor, 4, 16 if hosszu else 10, tav)
        elif t == "08":
            if hosszu:
                koord(sor, pont(sor[4:20]), 20, 16, mezo(sor, 68, 16))
            else:
                koord(sor, sor[4:8].strip(), 8, 10, mezo(sor, 38, 16))
        elif t == "09" and sor[2:4] in ("F1", "F2"):
            if hosszu:
                st, nev = pont(sor[4:20]), pont(sor[20:36])
                ft, v, hz, kod = mezo(sor, 36, 16, tav), mezo(sor, 52, 16, szog), mezo(sor, 68, 16, szog), mezo(sor, 84, 16)
            else:
                st, nev = pont(sor[4:8]), sor[8:12].strip()
                ft, v, hz, kod = mezo(sor, 12, 10, tav), mezo(sor, 22, 10, szog), mezo(sor, 32, 10, szog), mezo(sor, 42, 16)
            if a is None or a["id"] != st:
                a = ad.uj_allas(st)
            if hz is not None and bal:
                hz = norm(PI2 - hz)
            hozzaad(a, {"id": nev, "hz": hz, "v": v, "ft": ft if ft and ft > 0.001 else None, "jm": jm,
                        "kod": kod if kod and not set(kod) <= {"."} else None})
    return _veg(ad)


def sokkia_set(ut):
    """Sokkia SET (.scr, .set): vesszős rekordok – M álláspont, Ea mérés, Ee irány, Ed/Fd koordináta, Eh mérés+koordináta.
    Az állapotjelző 2. jegye a szögegység (0 = fok), a 3. a magassági szög fajtája, a 4. a vízszintes kör iránya."""
    ad = _uj("Sokkia SET", ut)
    a = None
    en = True

    def szogek(allapot, va, ha):
        fv = dms if allapot[1:2] == "0" else gon
        h, v = fv(ha), fv(va)
        if h is not None and allapot[3:4] == "1":
            h = norm(PI2 - h)
        if v is not None and allapot[2:3] in ("1", "2"):
            v = norm(math.pi / 2 - v)
        return h, v

    def koord(nev, v1, v2, z, kod):
        v1, v2 = _f(v1), _f(v2)
        if v1 or v2:
            E, N = (v1, v2) if en else (v2, v1)
            ad.beallit(nev, E, N, _f(z), kod)
    for sor in _sorok(ut):
        d = [x.strip() for x in sor.strip().split(",")]
        if not d or not d[0]:
            continue
        try:
            if d[0] == "M" and len(d) > 9:
                en = (d[20] if len(d) > 20 else "1") not in ("0", "")
                a = ad.uj_allas(d[2], _f(d[4]))
                koord(d[2], d[7], d[8], d[9], d[3] if d[3] not in ("?", "") else None)
            elif len(d) > 1 and d[1] in ("Ea", "Ee", "Eh", "Ed", "Fd"):
                kod = d[3] if len(d) > 3 and d[3] not in ("?", "") else None
                if d[1] in ("Ed", "Fd") and len(d) > 8:
                    koord(d[0], d[6], d[7], d[8], kod)
                    continue
                if a is None:
                    a = ad.uj_allas("ALL1")
                m = {"id": d[0], "jm": _f(d[4]), "kod": kod}
                if d[1] == "Ea":
                    if len(d) > 10:                      # külpontos mérés: a javított értékek a 8–10. mezőben
                        d = d[:6] + d[8:]
                    m["ft"] = _f(d[6])
                    m["hz"], m["v"] = szogek(d[2], d[7], d[8])
                elif d[1] == "Ee":
                    m["hz"], m["v"] = szogek(d[2], d[6], d[7])
                else:
                    m["ft"] = _f(d[9])
                    m["hz"], m["v"] = szogek(d[2], d[10], d[11])
                    koord(d[0], d[6], d[7], d[8], kod)
                hozzaad(a, m)
        except (ValueError, IndexError):
            continue
    return _veg(ad)


# ------------------------------------------------------------------ Nikon
def nikon_nik(ut):
    """Nikon (.nik): vesszős rekordok – állapot, típus (0 mérés, 1–3 koordináta; a 2-es „pont-műszermagasság” az
    álláspont), egység (M/F + D/G), pontszám, ferde táv./X, irány/Y, zenit/Z, jelmagasság."""
    ad = _uj("Nikon", ut)
    a = None
    for sor in _sorok(ut):
        d = [x.strip() for x in sor.split(",")]
        if len(d) < 4 or d[0] != "1":
            continue
        lab = 1.0 if d[2][:1] == "M" else LAB
        szog = gon if d[2][1:2] == "G" else dms
        g = lambda i: _f(d[i]) if i < len(d) and d[i] != "" else None
        try:
            if d[1] == "0":
                if a is None:
                    a = ad.uj_allas("ALL1")
                m = {"id": d[3], "hz": szog(d[5]) if len(d) > 5 else None, "v": szog(d[6]) if len(d) > 6 else None}
                if g(4) and g(4) > 0:
                    m["ft"] = g(4) * lab
                if g(7):
                    m["jm"] = g(7) * lab
                hozzaad(a, m)
            elif d[1] in ("1", "2", "3"):
                nev = d[3]
                if d[1] == "2" and "-" in nev:
                    r = nev.split("-")
                    nev, ih = r[0], r[-1]
                    a = ad.uj_allas(nev, (-1 if len(r) > 2 else 1) * _f(ih) * lab if ih else None)
                if len(d) > 5 and g(4) is not None and g(5) is not None:
                    ad.beallit(nev, g(4) * lab, g(5) * lab, g(6) * lab if g(6) else None)
        except ValueError:
            continue
    return _veg(ad)


def nikon_raw(ut):
    """Nikon RAW (.raw): CO megjegyzés (egységek, koordinátasorrend), ST álláspont, SS/F1/F2 mérés, CP/SO mérés,
    UP/MP/MC/CC/RE koordináta."""
    ad = _uj("Nikon RAW", ut)
    a = None
    szog, nez = dms, True                              # a rekordleírás szerint északi, keleti, magasság a sorrend
    for sor in _sorok(ut):
        d = [x.strip() for x in sor.split(",")]
        t = d[0].upper()
        g = lambda i: _f(d[i]) if i < len(d) and d[i] != "" else None
        try:
            if t == "CO" and len(d) > 1:
                x = d[1]
                if x.startswith("Angle Units:"):
                    szog = gon if x.endswith("Gons") else dms
                elif x.startswith("Coord Order:"):
                    nez = x.endswith("NEZ")
                elif x.startswith("Dist Units:") and not x.endswith("Metres"):
                    raise Hiba("A Nikon RAW fájl nem méterben van – ez nincs támogatva.")
            elif t in ("UP", "MP", "MC", "CC", "RE") and len(d) > 4:
                v1, v2 = g(3), g(4)
                if v1 is not None and v2 is not None:
                    E, N = (v2, v1) if nez else (v1, v2)
                    E, N = _eov(E, N) if (E > 400000) != (N > 400000) else (E, N)
                    ad.beallit(d[1], E, N, g(5), d[6] if len(d) > 6 and d[6] else None)
            elif t == "ST" and len(d) > 1:
                a = ad.uj_allas(d[1], g(5))
            elif t in ("SS", "F1", "F2", "CP", "SO") and len(d) > 5:
                if a is None:
                    a = ad.uj_allas("ALL1")
                e = 1 if t in ("CP", "SO") else 0             # a CP/SO rekordban eggyel több mező van a mérés előtt
                kod = d[7 + e] if len(d) > 7 + e and d[7 + e] else None
                m = {"id": d[1], "jm": g(2 + e), "hz": szog(d[4 + e]), "v": szog(d[5 + e]), "kod": kod}
                if g(3 + e) and g(3 + e) > 0.001:
                    m["ft"] = g(3 + e)
                hozzaad(a, m)
        except ValueError:
            continue
    return _veg(ad)


# ------------------------------------------------------------------ Geodimeter
def _egyezes(ad):
    """Mennyire egyeznek a mért vízszintes távolságok a műszer által tárolt koordinátákkal (medián eltérés, m)?
    None, ha nincs összevethető adat. A szögegység felismeréséhez használom."""
    import statistics
    elt = []
    for a in ad.allasok:
        S = ad.pont(a["id"])
        for m in a["mer"]:
            T = ad.pont(m["id"])
            if S and T and m.get("ft") is not None and m.get("v") is not None:
                d = math.hypot(T["E"] - S["E"], T["N"] - S["N"])
                if d > 0.5:
                    elt.append(abs(m["ft"] * math.sin(m["v"]) - d))
    return statistics.median(elt) if elt else None


def geodimeter(ut, sorok=None, szogfv=None):
    """Geodimeter (.job, .are): soronként „címke=érték”. 2 álláspont, 3 műszermagasság, 5/62 irányzott pont, 4 kód,
    6 jelmagasság, 7/8 irány és zenit (I. távcsőállás), 17/18 (II. távcsőállás), 9 ferde, 11 vízszintes távolság,
    10 magasságkülönbség, 37/38/39 N/E/Z. A szögek DDD.MMSS (fok) vagy újfok alakúak: ha a fájl nem jelzi, a mért
    távolságok és a fájlban tárolt koordináták egyezése dönt."""
    if szogfv is None:
        sorok = sorok if sorok is not None else _sorok(ut)
        jelolt = [(geodimeter(ut, sorok, f), f) for f in (dms, gon)]
        pont = [(_egyezes(x), i) for i, (x, _) in enumerate(jelolt)]
        if all(p is not None for p, _ in pont) and pont[1][0] < pont[0][0]:
            ad = jelolt[1][0]
            ad.par[0] = "szögegység: újfok (a koordinátákkal való egyezés alapján)"
            return ad
        return jelolt[0][0]
    dms_ = szogfv                                     # a szögek átszámítója (fok-perc-mp vagy gon)
    ad = _uj("Geodimeter", ut)
    a = None
    m = None
    akt = None                                        # az aktuális pont (álláspont vagy irányzott pont)
    kod = None

    def lezar():
        nonlocal m
        if m is not None and a is not None:
            if m.get("hz2") is not None:
                m["hz"] = norm(m["hz"] + kis(m["hz2"] - math.pi - m["hz"]) / 2) if m.get("hz") is not None \
                    else norm(m["hz2"] - math.pi)
            if m.get("v2") is not None:
                m["v"] = (m["v"] + PI2 - m["v2"]) / 2 if m.get("v") is not None else PI2 - m["v2"]
            m.pop("hz2", None); m.pop("v2", None)
            hozzaad(a, m)
        m = None
    for n, sor in enumerate(sorok if sorok is not None else _sorok(ut), 1):
        sor = sor.strip()
        if not sor or "=" not in sor:
            continue
        c, _, v = sor.partition("=")
        c, v = c.strip(), v.strip()
        try:
            if c == "2":
                lezar()
                a = ad.uj_allas(v)
                akt, kod = v, None
            elif c in ("5", "62"):
                lezar()
                akt, kod = v, None
                if a is not None:
                    m = {"id": v}
            elif c == "3":
                if a is not None:
                    a["ih"] = _f(v)
            elif c == "4":
                kod = v
                if m is not None:
                    m["kod"] = v
                elif akt:
                    ad.beallit(akt, kod=v)
            elif m is not None and c in ("7", "21", "24"):
                m["hz"] = dms_(v)
            elif m is not None and c == "17":
                m["hz2"] = dms_(v)
            elif m is not None and c in ("8", "25"):
                m["v"] = dms_(v)
            elif m is not None and c == "18":
                m["v2"] = dms_(v)
            elif m is not None and c == "6":
                m["jm"] = _f(v)
            elif m is not None and c == "9" and _f(v) > 0.001:
                m["ft"] = _f(v)
            elif m is not None and c == "11" and _f(v) > 0.001:
                m["vt"] = _f(v)
            elif m is not None and c == "10":
                m["dm"] = _f(v)
            elif c in ("37", "38", "39") and akt:
                k = ad.coo.setdefault(akt, {})
                k[{"37": "N", "38": "E", "39": "Z"}[c]] = _f(v)
                k.setdefault("elozetes", False)
                if kod:
                    k["kod"] = kod
            elif c == "23" and len(v) > 3 and v[3] != "2":
                raise Hiba(f"{n}. sor: a Geodimeter-fájl távolságegysége nem méter (23={v}) – ez nincs támogatva.")
        except (ValueError, TypeError):
            continue
    lezar()
    for c in ad.coo.values():                         # félig megadott vízszintes koordináta nem maradhat
        if (c.get("E") is None) != (c.get("N") is None):
            c.pop("E", None); c.pop("N", None)
    return _veg(ad)


def geodat124(ut):
    """Geodat 124 (.gdt): soronként több „címke=érték” szóközzel, pl. 2,4=JEL 5=6002 6=1.590 7=289.2244 8=90.2016 9=21.471"""
    ki = []
    for sor in _sorok(ut):
        sor = sor.strip(' "')
        if "," in sor:
            sor = sor.split(",", 1)[1]
        tetelek = [x for x in sor.split() if "=" in x and "----" not in x]
        # egy sor egy rekord: a pontszám (2 vagy 5) kerül előre, hogy a sor többi értéke – a kód is – hozzá tartozzon
        ki += sorted(tetelek, key=lambda x: 0 if x.split("=")[0] in ("2", "5", "62") else 1)
    ad = geodimeter(ut, ki)
    ad.par[55] = "Geodat 124"
    return ad


# ------------------------------------------------------------------ Trimble/Zeiss Elta R4, R5, REC 500
_CIMKE = re.compile(r"(?<![A-Za-z])(X|Y|Z|th|ih|Hz|V1|V2|V3|SD|HD|h|Om|E|N)\s+([-+]?\d+(?:\.\d+)?)"
                    r"(?:\s+(m|ft|grd|gon|deg|DMS|dms|mil))?")


def zeiss_elta(ut):
    """Trimble (Zeiss) Elta régebbi formátumai: R4 („For R4|…”), R5 („For R5|Adr …”) és REC 500 (sorszámos,
    oszlophelyes sorok). Pontrekord: kód + pontszám, X (északi), Y (keleti), Z; mérés: Hz, V1/V3, SD/HD; th, ih.
    Az „S” kódú pont az álláspont."""
    ad = _uj("Trimble/Zeiss Elta", ut)
    a = None
    ih = th = None
    for sor in _sorok(ut):
        if not sor.strip() or sor.strip().upper() == "END":
            continue
        if sor.startswith(("For R4|", "For R5|")):
            r = sor.split("|")
            r = r[2:] if sor.startswith("For R5|") else r[1:]
            if not r:
                continue
            fej, adat = r[0], " ".join(r[1:])
            tip, info = fej[:2], fej[3:]
            if tip == "TR" or not info.strip():
                info = ""
            e = re.match(r"^\s*(.*?)\s*(\d+)\s*$", info)
            pn, kod = (e.group(2), e.group(1).strip()) if e else ("", "")
        else:
            e = re.match(r"^\s*(\d{4})\s(.*)$", sor)
            if not e:
                continue
            torzs = e.group(2)
            c = _CIMKE.search(torzs)
            info, adat = (torzs[:c.start()] if c else torzs), (torzs[c.start():] if c else "")
            tok = info.split()
            pn = kod = ""
            if tok and not tok[0].isalpha() and not tok[0].startswith(("OR.", "POLAR", "INPUT")):
                e2 = re.match(r"^(\d+)([A-Za-z]*)$", tok[0])
                pn, kod = (e2.group(1), e2.group(2)) if e2 else (tok[0], "")
                if len(tok) > 1:
                    kod = (kod + " " + " ".join(tok[1:])).strip()
        m, E, N, Z = {}, None, None, None
        for c in _CIMKE.finditer(adat):
            t, ert, egys = c.group(1), float(c.group(2)), (c.group(3) or "").lower()
            if egys == "ft":
                ert *= LAB
            if t in ("Hz", "V1", "V2", "V3"):
                v = {"dms": dms(c.group(2)), "deg": math.radians(ert)}.get(egys, ert * math.pi / 200)
                if t == "Hz":
                    m["hz"] = v
                else:
                    m["v"] = v if t in ("V1", "V2") else norm(math.pi / 2 - v)
            elif t == "SD" and ert > 0.001:
                m["ft"] = ert
            elif t == "HD" and ert > 0.001:
                m["vt"] = ert
            elif t == "h":
                m["dm"] = ert
            elif t == "th":
                th = ert
            elif t == "ih":
                ih = ert
                if a is not None and not a["mer"]:
                    a["ih"] = ert
            elif t in ("X", "N"):
                N = ert
            elif t in ("Y", "E"):
                E = ert
            elif t == "Z":
                Z = ert
        if not pn:
            continue
        if E is not None and N is not None:
            ad.beallit(pn, E, N, Z, kod if kod and kod != "S" else None)
        elif Z is not None:
            ad.beallit(pn, Z=Z)
        if kod == "S":
            a = ad.uj_allas(pn, ih)
        elif m and a is not None:
            hozzaad(a, {"id": pn, **m, "jm": th, "kod": kod or None})
    return _veg(ad)


# ------------------------------------------------------------------ LandXML
def landxml(ut):
    """LandXML 1.x: CgPoint (északi, keleti, magasság), InstrumentSetup (álláspont, műszermagasság), ObservationGroup /
    RawObservation (vízszintes szög, zenitszög, ferde/vízszintes távolság, jelmagasság). A szögegység a Units elemből."""
    import xml.etree.ElementTree as ET
    try:
        gy = ET.parse(str(ut)).getroot()
    except ET.ParseError as e:
        raise Hiba(f"Hibás XML: {e}")
    ad = _uj("LandXML", ut)
    tag = lambda el: el.tag.split("}")[-1]
    szog = gon
    for el in gy.iter():
        if tag(el) in ("Metric", "Imperial"):
            u = (el.get("angularUnit") or "").lower()
            szog = fok if "degree" in u and "dd.mm" not in u else dms if "dd.mm" in u else \
                (lambda s: _f(s)) if "radian" in u else gon

    def koord(nev, szoveg, kod=None):
        try:
            v = [float(x) for x in (szoveg or "").split()]
        except ValueError:
            return
        if nev and len(v) >= 2:
            ad.beallit(nev, v[1], v[0], v[2] if len(v) > 2 else None, kod)
    for el in gy.iter():
        if tag(el) == "CgPoint":
            koord(el.get("name") or el.get("pntRef"), el.text, el.get("code") or el.get("desc"))
    allas = {}
    for el in gy.iter():
        if tag(el) == "InstrumentSetup":
            nev = el.get("stationName") or el.get("id")
            allas[el.get("id")] = ad.uj_allas(nev, _f(el.get("instrumentHeight") or ""))
    for g in gy.iter():
        if tag(g) != "ObservationGroup":
            continue
        for o in g:
            if tag(o) != "RawObservation":
                continue
            a = allas.get(o.get("setupID") or g.get("setupID"))
            cel = next((x for x in o if tag(x) == "TargetPoint"), None)
            if a is None or cel is None:
                continue
            nev = cel.get("name") or cel.get("pntRef") or cel.get("desc")
            kod = next((p.get("value") for x in o if tag(x) == "Feature" for p in x if p.get("value")), None)
            koord(nev, cel.text, kod)
            ft, vt = _f(o.get("slopeDistance") or ""), _f(o.get("horizDistance") or "")
            hozzaad(a, {"id": nev, "hz": szog(o.get("horizAngle") or ""), "v": szog(o.get("zenithAngle") or ""),
                        "ft": ft if ft and ft > 0.001 else None, "vt": vt if vt and vt > 0.001 else None,
                        "jm": _f(o.get("targetHeight") or ""), "kod": kod})
    # A szabvány szerint a CgPoint „északi keleti magasság”, de egyes programok „x y z”
    # (keleti északi) sorrendben írják. A mérésekből döntünk: melyik sorrendnél egyeznek a mért vízszintes szögek
    # (állásonként a szögkülönbségek, illetve a megadott tájékozási szöggel az irányszögek) a koordinátákból számolttal.
    tajek = {}
    for el in gy.iter():
        if tag(el) == "InstrumentSetup" and el.get("orientationAzimuth") not in (None, ""):
            nev = el.get("stationName") or el.get("id")
            tajek[nev] = szog(el.get("orientationAzimuth"))
    hibak = []
    for csere in (False, True):
        pt = lambda p: (p["N"], p["E"]) if csere else (p["E"], p["N"])
        h, n = 0.0, 0
        for a in ad.allasok:
            S = ad.coo.get(a["id"])
            if not S or S.get("E") is None:
                continue
            ir = []
            for m in a["mer"]:
                T = ad.coo.get(m["id"])
                if m.get("hz") is None or not T or T.get("E") is None or m["id"] == a["id"]:
                    continue
                (se, sn), (te, tn) = pt(S), pt(T)
                if math.hypot(te - se, tn - sn) < 0.5:
                    continue
                ir.append((m["hz"], math.atan2(te - se, tn - sn)))
            for (h1, z1), (h2, z2) in zip(ir, ir[1:]):           # a tájékozástól független szögkülönbségek
                h += abs(math.remainder((h2 - h1) - (z2 - z1), 2 * math.pi))
                n += 1
            if a["id"] in tajek:
                for hz, az in ir:
                    h += abs(math.remainder(hz + tajek[a["id"]] - az, 2 * math.pi))
                    n += 1
        hibak.append(h / n if n else None)
    app = next((el for el in gy.iter() if tag(el) == "Application"), None)
    tops = app is not None and _XYZ_IRO.search(" ".join(filter(None, (app.get("name"), app.get("desc")))))
    csere = (hibak[1] < hibak[0]) if hibak[0] is not None and hibak[1] is not None and abs(hibak[0] - hibak[1]) > 1e-4 \
        else bool(tops)
    if csere:
        for c in ad.coo.values():
            if c.get("E") is not None:
                c["E"], c["N"] = c["N"], c["E"]
        jegyz = "pontkoordináták x y z (keleti, északi) sorrendben – a mérések szerint felcserélve"
        ad.par[0] = f"{ad.par[0]}; {jegyz}" if ad.par.get(0) else jegyz
    return _veg(ad)


# ------------------------------------------------------------------ kiválasztás
KITERJESZTES = {".m5": trimble_m5, ".jxl": trimble_jxl, ".gts7": topcon_gts700, ".700": topcon_gts700, ".210": topcon_210,
                ".yxz": topcon_coo, ".rw5": survce_rw5, ".mes": foif, ".sdr": sokkia_sdr, ".crd": sokkia_sdr,
                ".scr": sokkia_set, ".set": sokkia_set, ".nik": nikon_nik, ".job": geodimeter, ".are": geodimeter,
                ".gdt": geodat124, ".r4": zeiss_elta, ".r5": zeiss_elta, ".rec": zeiss_elta}


def felismer(ut):
    """A megfelelő beolvasó a kiterjesztés, bizonytalan esetben a tartalom alapján; None, ha nem műszerformátum."""
    k = Path(ut).suffix.lower()
    if k in KITERJESZTES:
        return KITERJESZTES[k]
    try:
        eleje = [s for s in _sorok(ut)[:40] if s.strip()]
    except OSError:
        return None
    szoveg = "\n".join(eleje)
    if any(s[:6] in ("For M5", "For_M5") for s in eleje):
        return trimble_m5
    if any(s.startswith(("For R4|", "For R5|")) for s in eleje) or \
            (sum(1 for s in eleje if re.match(r"^\s*\d{4}\s", s)) > len(eleje) * 0.7
             and re.search(r"OR\.COOR|POLAR|INPUT|\sX\s+-?\d+\.\d+\s+Y\s", szoveg)):
        return zeiss_elta
    if "<LandXML" in szoveg:
        return landxml
    if szoveg.lstrip("\x02").startswith("_'") or re.search(r"_\+[^_]*_ [?<W]\+?\d", szoveg):
        return topcon_210
    if "<JOBFile" in szoveg:
        return trimble_jxl
    if re.search(r"^(JB|MO|OC|SP|LS),(NM|AD|OP|PN|HI)", szoveg, re.M):
        return survce_rw5
    if re.search(r"^(STN|GTS-700|UNITS|JOB)\s", szoveg, re.M) and re.search(r"^(SD|HV|HD|FS|SS|BS)\s", szoveg, re.M):
        return topcon_gts700
    if re.search(r"^00NM.*SDR|^09F[12]", szoveg, re.M):
        return sokkia_sdr
    if k == ".raw" or re.search(r"^(CO,|ST,|SS,|F1,)", szoveg, re.M):
        if re.search(r"^(CO|ST|SS|F1|F2|CP|MP|UP),", szoveg, re.M):
            return nikon_raw
    if re.search(r"^\d+,E[aedh],", szoveg, re.M):
        return sokkia_set
    if eleje and len([s for s in eleje if re.fullmatch(r"\s*\d{1,3}=\S.*", s)]) > len(eleje) * 0.7:
        return geodimeter
    return None


def betolt(ut):
    """Műszerformátum betöltése. Vissza: (Adat, megnevezés) vagy None, ha a fájl nem ismert műszerformátum."""
    fv = felismer(ut)
    if fv is None:
        return None
    ad = fv(ut)
    if fv is topcon_gts700:                            # az azonos nevű .yxz koordinátafájl is betöltődik
        yxz = Path(ut).with_suffix(".yxz")
        if yxz.exists():
            topcon_coo(yxz, ad)
    if fv is geodimeter and Path(ut).suffix.lower() == ".job":
        are = Path(ut).with_suffix(".are")
        if are.exists():
            b = geodimeter(are)
            for p, c in b.coo.items():
                ad.coo.setdefault(p, c)
    return ad, ad.par.get(55, "műszerformátum")
