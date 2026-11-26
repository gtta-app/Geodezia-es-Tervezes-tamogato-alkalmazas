# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""GNSS-minőségszűrés a dokumentáció előtt: a mért pontok megoldástípusa (fix / float), PDOP-ja és középhibái
NMEA-naplóból vagy a kontroller exportjából (fejléces CSV/TXT), és a küszöbök alatti (gyenge) pontok listája.

Források:
- NMEA-napló: GGA (megoldás: 4 = RTK fix, 5 = float, 1/2 = autonóm/DGPS; HDOP; műholdszám; idő; helyzet),
  GSA (PDOP/HDOP/VDOP), GST (σszélesség, σhosszúság, σmagasság → vízszintes = √(σφ² + σλ²), magassági = σh).
  Ellenőrzőösszeg, ha van; hibás mondat kimarad. A pontokhoz a helyzet szerint párosít (0,5 m-en belüli epochák
  átlaga). Mivel a WGS84 → EOV átszámítás kb. 1 m abszolút pontosságú, a program előbb a pontok és a legközelebbi
  epochák közti szabályos eltolást (mediánt) becsli és levonja, csak utána alkalmazza a 0,5 m-es feltételt.
- Kontroller-export vagy maga a mérési fájl: a fejléc oszlopnevei alapján (kis-nagybetű és ékezet független),
  pontszám szerinti párosítással."""
import math, re, statistics, unicodedata
from pathlib import Path

import koordinata_olvaso as KO

KUSZOB = {"pdop": 3.0, "hrms": 0.05, "vrms": 0.08, "csak_fix": True}
PAROSITO_TAV = 0.5                        # m – epocha és pont max. vízszintes távolsága (eltolás-javítás után)
ELTOLAS_KERES = 5.0                       # m – a szabályos eltolás becsléséhez figyelembe vett legnagyobb távolság


# ------------------------------------------------------------------ közös segédek
def _norm(s):
    """Oszlopnév összehasonlításhoz: kisbetű, ékezet nélkül, csak betű és szám."""
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]", "", s)


def _rendez(psz):
    return [(0, int(d), "") if d.isdigit() else (1, 0, d.lower()) for d in re.findall(r"\d+|\D+", str(psz))]


def _f(v, tized=2):
    return f"{v:.{tized}f}".replace(".", ",")


def statusz_osztaly(ertek):
    """Megoldástípus szövegből vagy NMEA-kódból: 'fixed' | 'float' | 'egyéb' | None (ismeretlen)."""
    if ertek is None:
        return None
    s = _norm(ertek)
    if not s:
        return None
    if s.isdigit():
        return {"4": "fixed", "5": "float", "0": None}.get(s, "egyéb")
    if "float" in s or "lebego" in s:
        return "float"
    if ("fix" in s and "nofix" not in s and "nincsfix" not in s) or "rogzitett" in s:
        return "fixed"
    return "egyéb"                        # autonóm, single, DGPS, SBAS, kódmérés, nincs fix …


# ------------------------------------------------------------------ NMEA
def _ellenorzo_jo(mondat):
    if "*" not in mondat:
        return True
    test, cs = mondat[1:].split("*", 1)
    cs = cs.strip()[:2]
    try:
        vart = int(cs, 16)
    except ValueError:
        return False
    x = 0
    for ch in test:
        x ^= ord(ch)
    return x == vart


def _szog(ertek, felteke):
    """NMEA (d)ddmm.mmmm → tizedes fok."""
    if not ertek:
        return None
    try:
        v = float(ertek)
    except ValueError:
        return None
    fok = int(v // 100)
    f = fok + (v - fok * 100) / 60
    return -f if felteke in ("S", "W") else f


def _fl(s):
    try:
        return float(s) if s not in (None, "") else None
    except ValueError:
        return None


def nmea_olvas(ut_vagy_szoveg):
    """NMEA-napló epochái. Vissza: (epochák, hibás mondatok száma); epocha: {ido, lat, lon, h, fix, muhold,
    hdop, pdop, vdop, hrms, vrms}."""
    szoveg = ut_vagy_szoveg
    if isinstance(ut_vagy_szoveg, Path) or (isinstance(ut_vagy_szoveg, str) and "\n" not in ut_vagy_szoveg
                                             and Path(ut_vagy_szoveg).exists()):
        szoveg = KO.szoveg_olvas(ut_vagy_szoveg)
    epochak, idoszerint, rossz = [], {}, 0
    utolso, varo = None, {}

    def epocha(ido):
        nonlocal utolso
        if ido not in idoszerint:
            e = {"ido": ido, "lat": None, "lon": None, "h": None, "fix": None, "muhold": None, "hdop": None,
                 "pdop": None, "vdop": None, "hrms": None, "vrms": None}
            e.update(varo)
            varo.clear()
            idoszerint[ido] = e
            epochak.append(e)
        utolso = idoszerint[ido]
        return utolso

    for sor in szoveg.splitlines():
        i = sor.find("$")
        if i < 0:
            continue
        mondat = sor[i:].strip()
        if not _ellenorzo_jo(mondat):
            rossz += 1
            continue
        m = mondat[1:].split("*", 1)[0].split(",")
        tip = m[0][-3:].upper()
        try:
            if tip == "GGA":
                if len(m) < 10:
                    raise IndexError
                lat, lon = _szog(m[2], m[3]), _szog(m[4], m[5])
                fix = int(m[6]) if m[6].isdigit() else None
                if lat is None or lon is None or not fix:
                    continue                                   # érvénytelen helyzet
                e = epocha(m[1])
                e.update(lat=lat, lon=lon, fix=fix, muhold=int(m[7]) if m[7].isdigit() else None,
                         hdop=_fl(m[8]), h=_fl(m[9]))
            elif tip == "GSA":
                if len(m) < 18:
                    raise IndexError
                cel = utolso if utolso is not None else varo
                for k, j in (("pdop", 15), ("hdop", 16), ("vdop", 17)):
                    if _fl(m[j]) is not None:
                        cel[k] = _fl(m[j])
            elif tip == "GST":
                if len(m) < 9:
                    raise IndexError
                sl, so, sa = _fl(m[6]), _fl(m[7]), _fl(m[8])
                e = epocha(m[1]) if m[1] else (utolso if utolso is not None else epocha(""))
                if sl is not None and so is not None:
                    e["hrms"] = math.hypot(sl, so)
                if sa is not None:
                    e["vrms"] = sa
        except (IndexError, ValueError):
            rossz += 1
    return [e for e in epochak if e["lat"] is not None], rossz


def _nmea_parosit(pontok, epochak):
    """Epochák → pontok helyzet szerint. Vissza: ({psz: [epocha]}, eltolás (dy, dx))."""
    from foto_dok import wgs84_eov
    for e in epochak:
        e["y"], e["x"] = wgs84_eov(e["lat"], e["lon"])
    ervenyes = [p for p in pontok if p.get("y") is not None and p.get("x") is not None]
    # szabályos eltolás (az átszámítás abszolút hibája) a legközelebbi epochák mediánjából
    dyk, dxk = [], []
    for p in ervenyes:
        leg = min(epochak, key=lambda e: (e["y"] - p["y"]) ** 2 + (e["x"] - p["x"]) ** 2, default=None)
        if leg and math.hypot(leg["y"] - p["y"], leg["x"] - p["x"]) <= ELTOLAS_KERES:
            dyk.append(leg["y"] - p["y"])
            dxk.append(leg["x"] - p["x"])
    eltol = (statistics.median(dyk), statistics.median(dxk)) if dyk else (0.0, 0.0)
    ki = {}
    for e in epochak:
        ey, ex = e["y"] - eltol[0], e["x"] - eltol[1]
        leg, d = None, None
        for p in ervenyes:
            t = math.hypot(ey - p["y"], ex - p["x"])
            if t <= PAROSITO_TAV and (d is None or t < d):
                leg, d = p, t
        if leg is not None:
            ki.setdefault(str(leg["psz"]), []).append(e)
    return ki, eltol


def _atlag(lista):
    v = [a for a in lista if a is not None]
    return sum(v) / len(v) if v else None


def _epocha_osszeg(es):
    """Egy pont epocháinak összesítése: megoldás a legrosszabb epocha szerint, a többi átlag."""
    fixek = [e["fix"] for e in es if e["fix"] is not None]
    if fixek and all(f == 4 for f in fixek):
        st = "fixed"
    elif any(f == 5 for f in fixek) and not any(f not in (4, 5) for f in fixek):
        st = "float"
    elif fixek:
        st = "egyéb"
    else:
        st = None
    return {"statusz": st, "pdop": _atlag([e["pdop"] for e in es]), "hdop": _atlag([e["hdop"] for e in es]),
            "vdop": _atlag([e["vdop"] for e in es]), "hrms": _atlag([e["hrms"] for e in es]),
            "vrms": _atlag([e["vrms"] for e in es]), "muhold": min((e["muhold"] for e in es if e["muhold"]),
                                                                    default=None), "epochak": len(es)}


# ------------------------------------------------------------------ kontroller-export / mérési fájl
OSZLOPOK = {
    "psz": {"pont", "pontszam", "psz", "pontnev", "nev", "name", "id", "point", "pointid", "pointname", "pt", "azonosito"},
    "pdop": {"pdop"},
    "hdop": {"hdop"},
    "vdop": {"vdop"},
    "hrms": {"hrms", "hprec", "hprecision", "hzprec", "hpontossag", "vizszintespontossag", "vizszinteskozephiba",
             "horizontalprecision", "horizontalrms", "hsd", "sigmah", "hkozephiba"},
    "vrms": {"vrms", "vprec", "vprecision", "vpontossag", "magassagipontossag", "fuggolegespontossag",
             "magassagikozephiba", "verticalprecision", "verticalrms", "vsd", "sigmav", "vkozephiba"},
    "statusz": {"status", "statusz", "allapot", "solution", "solutiontype", "megoldas", "megoldastipus", "fix",
                "fixtype", "fixtipus", "rtk", "rtkstatus"},
    "muhold": {"satellites", "sats", "sat", "svs", "nsat", "numsats", "muhold", "muholdak", "muholdszam"},
    "y": {"y", "easting", "kelet", "eovy"},
    "x": {"x", "northing", "eszak", "eovx"},
}


def _oszlop_terkep(fejlec):
    t = {}
    for i, n in enumerate(fejlec):
        nn = _norm(n)
        for kulcs, nevek in OSZLOPOK.items():
            if kulcs not in t and (nn in nevek or (kulcs in ("hrms", "vrms") and nn.rstrip("m") in nevek)):
                t[kulcs] = i
                break
    return t


def _ertek(s, t):
    if s is None:
        return None
    s = re.sub(r"\s*(m|mm|cm)$", "", str(s).strip(), flags=re.I)
    try:
        return KO.szam(s, t)
    except ValueError:
        return None


def tabla_olvas(ut):
    """Fejléces CSV/TXT minőségi oszlopai. Vissza: ({psz: {statusz, pdop, hdop, vdop, hrms, vrms, muhold, y, x}},
    felismert oszlopok) – ha nincs pontszám- vagy minőségi oszlop: ({}, {})."""
    sorok, _e, t = KO.tablazat(KO.szoveg_olvas(ut))
    for i, s in enumerate(sorok[:20]):
        terkep = _oszlop_terkep(s)
        if "psz" in terkep and set(terkep) & {"pdop", "hdop", "vdop", "hrms", "vrms", "statusz"}:
            break
    else:
        return {}, {}
    ki = {}
    for s in sorok[i + 1:]:
        if len(s) <= terkep["psz"] or not s[terkep["psz"]] or s[0].startswith("#"):
            continue
        g = lambda k: s[terkep[k]] if k in terkep and terkep[k] < len(s) else None
        rek = {k: _ertek(g(k), t) for k in ("pdop", "hdop", "vdop", "hrms", "vrms", "y", "x")}
        mh = _ertek(g("muhold"), t)
        rek["muhold"] = int(mh) if mh is not None else None
        rek["statusz"] = statusz_osztaly(g("statusz"))
        if "hrms" in terkep and _norm(sorok[i][terkep["hrms"]]).endswith("mm") and rek["hrms"] is not None:
            rek["hrms"] /= 1000
        if "vrms" in terkep and _norm(sorok[i][terkep["vrms"]]).endswith("mm") and rek["vrms"] is not None:
            rek["vrms"] /= 1000
        ki[s[terkep["psz"]]] = rek
    return ki, terkep


# ------------------------------------------------------------------ ellenőrzés
def _nmea_e(ut):
    try:
        with open(ut, "rb") as f:
            eleje = f.read(200000).decode("latin-1", "ignore")
    except OSError:
        return False
    return bool(re.search(r"\$[A-Z]{2}GGA,", eleje))


def ellenoriz(pontok, minoseg_ut=None, kuszob=None, forras=None):
    """A mért pontok GNSS-minőségének ellenőrzése.
    pontok: [{psz, y, x, z[, ido]}]; minoseg_ut: NMEA-napló, kontroller-export vagy maga a mérési fájl (ha
    minőségi oszlopai vannak); kuszob: a KUSZOB felülírandó elemei; forras: a forrás megnevezésének kényszerítése.
    Vissza: {pontok: {psz: {statusz, pdop, hrms, vrms, hdop, vdop, muhold, hibak}}, gyenge, nincs_adat,
    osszegzes, forras}."""
    k = dict(KUSZOB)
    k.update(kuszob or {})
    adat, megj = {}, []
    if minoseg_ut and _nmea_e(minoseg_ut):
        forras = forras or "NMEA"
        epochak, rossz = nmea_olvas(Path(minoseg_ut))
        parok, eltol = _nmea_parosit(pontok, epochak)
        adat = {psz: _epocha_osszeg(es) for psz, es in parok.items()}
        megj.append(f"{len(epochak)} epocha")
        if rossz:
            megj.append(f"{rossz} hibás NMEA-mondat kihagyva")
        if math.hypot(*eltol) > 0.05:
            megj.append(f"átszámítási eltolás {_f(math.hypot(*eltol))} m levonva")
    elif minoseg_ut:
        adat, terkep = tabla_olvas(minoseg_ut)
        if forras is None:
            forras = "kontroller-export"
            if "y" in terkep and "x" in terkep:                    # a koordináták egyeznek: maga a mérési fájl
                egyezo = sum(1 for p in pontok if str(p["psz"]) in adat
                             and adat[str(p["psz"])]["y"] is not None and adat[str(p["psz"])]["x"] is not None
                             and abs(adat[str(p["psz"])]["y"] - p["y"]) < 0.01
                             and abs(adat[str(p["psz"])]["x"] - p["x"]) < 0.01)
                if pontok and egyezo >= 0.8 * len(pontok):
                    forras = "mérési fájl"
        if not adat:
            megj.append("a fájlban nincs felismerhető pontszám- és minőségi oszlop")
    ered, gyenge, nincs = {}, [], []
    for p in pontok:
        psz = str(p["psz"])
        a = adat.get(psz)
        if a is None or all(a.get(m) is None for m in ("statusz", "pdop", "hrms", "vrms", "hdop", "vdop")):
            nincs.append(psz)
            ered[psz] = {"statusz": None, "pdop": None, "hrms": None, "vrms": None, "hibak": []}
            continue
        hibak = []
        st = a.get("statusz")
        if k.get("csak_fix") and st in ("float", "egyéb"):
            hibak.append("float megoldás (nem fix)" if st == "float" else "nem RTK-fix megoldás (autonóm/DGPS)")
        if k.get("pdop") is not None and a.get("pdop") is not None and a["pdop"] > k["pdop"]:
            hibak.append(f"PDOP {_f(a['pdop'], 1)} > {_f(k['pdop'], 1)}")
        if k.get("hrms") is not None and a.get("hrms") is not None and a["hrms"] > k["hrms"]:
            hibak.append(f"vízszintes középhiba {_f(a['hrms'], 3)} m > {_f(k['hrms'], 3)} m")
        if k.get("vrms") is not None and a.get("vrms") is not None and a["vrms"] > k["vrms"]:
            hibak.append(f"magassági középhiba {_f(a['vrms'], 3)} m > {_f(k['vrms'], 3)} m")
        r = {"statusz": st, "pdop": a.get("pdop"), "hrms": a.get("hrms"), "vrms": a.get("vrms"),
             "hdop": a.get("hdop"), "vdop": a.get("vdop"), "muhold": a.get("muhold"), "hibak": hibak}
        if "epochak" in a:
            r["epochak"] = a["epochak"]
        ered[psz] = r
        if hibak:
            gyenge.append(psz)
    gyenge.sort(key=_rendez)
    nincs.sort(key=_rendez)
    kus = [f"PDOP ≤ {_f(k['pdop'], 1)}" if k.get("pdop") is not None else "",
           f"vízszintes középhiba ≤ {_f(k['hrms'], 3)} m" if k.get("hrms") is not None else "",
           f"magassági középhiba ≤ {_f(k['vrms'], 3)} m" if k.get("vrms") is not None else "",
           "csak fix megoldás" if k.get("csak_fix") else ""]
    if not minoseg_ut:
        osz = "GNSS-minőségi adat nincs megadva; a pontok minősége nem ellenőrizhető."
    else:
        osz = (f"A GNSS-minőség ellenőrzése {len(pontok)} ponton (forrás: {forras}"
               + (f"; {', '.join(megj)}" if megj else "") + "). "
               + f"Küszöbök: {', '.join(x for x in kus if x)}. "
               + (f"Gyenge pont: {len(gyenge)} ({', '.join(gyenge[:20])}{' …' if len(gyenge) > 20 else ''}). "
                  if gyenge else "Minden adattal rendelkező pont megfelel a küszöböknek. ")
               + (f"Minőségi adat nélkül: {len(nincs)} pont ({', '.join(nincs[:20])}{' …' if len(nincs) > 20 else ''})."
                  if nincs else "Minden ponthoz van minőségi adat."))
    return {"pontok": ered, "gyenge": gyenge, "nincs_adat": nincs, "osszegzes": osz, "forras": forras}


def jelentes_sorok(eredmeny):
    """Sorok az ellenőrzési jelentéshez."""
    sorok = [f"GNSS-minőség (forrás: {eredmeny.get('forras') or 'nincs'})"]
    for psz in eredmeny["gyenge"]:
        p = eredmeny["pontok"][psz]
        sorok.append(f"  {psz}: {'; '.join(p['hibak'])}")
    if eredmeny["nincs_adat"]:
        sorok.append(f"  Minőségi adat nélkül ({len(eredmeny['nincs_adat'])}): {', '.join(eredmeny['nincs_adat'])}")
    if not eredmeny["gyenge"] and not eredmeny["nincs_adat"]:
        sorok.append("  Minden pont megfelel a küszöböknek.")
    sorok.append(eredmeny["osszegzes"])
    return sorok
