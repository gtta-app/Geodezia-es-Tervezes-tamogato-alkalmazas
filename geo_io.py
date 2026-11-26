# -*- coding: utf-8 -*-
# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Geodéziai adatformátumok beolvasása és írása: .geo mérési, .coo koordináta- és .par paraméter-állomány, koordináta-CSV/TXT, mérési CSV (dmp),
Leica GSI; export: CSV, HTML, RTF, DXF, GNU Gama XML, KML, GPX; domborzatmodell: DXF, ASCII rács, LandXML, X3D, KML.
EOV → WGS84 átszámítás tiszta Pythonban (a KML/GPX exporthoz, kb. 1 m pontossággal)."""
import html, math, os, re
from pathlib import Path
from geo_mag import Adat, Hiba, szog_ir, szog_olvas, rendez_kulcs, vtav, RO

# a geo/coo formátum kódjai
_MER = {7: "hz", 8: "v", 9: "ft", 10: "dm", 11: "vt", 120: "szint", 6: "jm"}
_COO = {38: "E", 37: "N", 39: "Z", 138: "E", 137: "N", 139: "Z", 238: "mE", 237: "mN", 239: "mZ"}


def _szoveg(ut):
    b = Path(ut).read_bytes()
    for k in ("utf-8-sig", "cp1250", "latin-1"):
        try:
            return b.decode(k)
        except UnicodeDecodeError:
            pass
    return b.decode("latin-1", "replace")


def _parok(sor):
    return [(int(k), v.strip().strip('"')) for k, v in re.findall(r"\{\s*(\d+)\s+((?:\"[^\"]*\")|[^}]*)\}", sor)]


def _f(s):
    return float(str(s).replace(",", "."))


# ------------------------------------------------------------------ geo/coo formátum
def geo_olvas(ut):
    """geo/coo adatállomány: .geo (mérések) + .coo (koordináták) + .par (adatok). Bármelyik megadható."""
    alap = os.path.splitext(str(ut))[0]
    ad = Adat(os.path.basename(alap))
    ad.utvonal = alap + ".geo"
    if os.path.exists(alap + ".coo"):
        for sor in _szoveg(alap + ".coo").splitlines():
            p = dict(_parok(sor))
            if 5 not in p:
                continue
            c = ad.coo.setdefault(p[5], {})
            for k, v in p.items():
                if k in _COO and v != "":
                    c[_COO[k]] = _f(v)
            if 138 in p or 137 in p:
                c["elozetes"] = True
            if 4 in p:
                c["kod"] = p[4]
    if os.path.exists(alap + ".geo"):
        a = None
        for sor in _szoveg(alap + ".geo").splitlines():
            p = dict(_parok(sor))
            if 2 in p:
                a = ad.uj_allas(p[2], _f(p[3]) if p.get(3) not in (None, "") else None)
                if 101 in p:
                    a["ori"] = _f(p[101])
            elif (5 in p or 62 in p) and a is not None:
                m = {"id": p.get(5, p.get(62))}
                for k, v in p.items():
                    if k in _MER and v != "":
                        m[_MER[k]] = _f(v)
                if 21 in p and "hz" not in m:
                    m["hz"] = _f(p[21])
                if 4 in p:
                    m["kod"] = p[4]
                a["mer"].append(m)
    if os.path.exists(alap + ".par"):
        for sor in _szoveg(alap + ".par").splitlines():
            ad.par.update({k: v for k, v in _parok(sor)})
    if os.path.exists(alap + ".bem"):                    # saját kiegészítő: mely pontok számított részletpontok
        try:
            import json
            for p in json.loads(Path(alap + ".bem").read_text(encoding="utf-8-sig")).get("reszlet", []):
                if p in ad.coo:
                    ad.coo[p]["reszlet"] = True
        except (OSError, ValueError):
            pass
    if not ad.coo and not ad.allasok:
        raise Hiba("Az állomány üres, vagy nem geo/coo formátumú.")
    return ad


def geo_ir(ad, ut):
    alap = os.path.splitext(str(ut))[0]
    with open(alap + ".coo", "w", encoding="utf-8") as f:
        for p in sorted(ad.coo, key=rendez_kulcs):
            c = ad.coo[p]
            e = c.get("elozetes")
            s = [f"{{5 {p}}}"]
            if c.get("N") is not None:
                s += [f"{{{137 if e else 37} {c['N']:.4f}}}", f"{{{138 if e else 38} {c['E']:.4f}}}"]
            if c.get("Z") is not None:
                s.append(f"{{39 {c['Z']:.4f}}}")
            for k, n in (("mN", 237), ("mE", 238), ("mZ", 239)):
                if c.get(k) is not None:
                    s.append(f"{{{n} {c[k]:.4f}}}")
            if c.get("kod"):
                s.append(f"{{4 {c['kod']}}}")
            f.write(" ".join(s) + "\n")
    with open(alap + ".geo", "w", encoding="utf-8") as f:
        for a in ad.allasok:
            s = [f"{{2 {a['id']}}}"]
            if a.get("ih") is not None:
                s.append(f"{{3 {a['ih']:.4f}}}")
            if a.get("ori") is not None:
                s.append(f"{{101 {a['ori']:.10f}}}")
            f.write(" ".join(s) + "\n")
            for m in a["mer"]:
                s = [f"{{5 {m['id']}}}"]
                for n, k in ((7, "hz"), (8, "v")):
                    if m.get(k) is not None:
                        s.append(f"{{{n} {m[k]:.10f}}}")
                for n, k in ((9, "ft"), (11, "vt"), (10, "dm"), (120, "szint"), (6, "jm")):
                    if m.get(k) is not None:
                        s.append(f"{{{n} {m[k]:.4f}}}")
                if m.get("kod"):
                    s.append(f"{{4 {m['kod']}}}")
                f.write(" ".join(s) + "\n")
    if ad.par:
        with open(alap + ".par", "w", encoding="utf-8") as f:
            f.write(" ".join(f'{{{k} "{v}"}}' if " " in str(v) else f"{{{k} {v}}}" for k, v in ad.par.items()) + "\n")
    reszlet = sorted(p for p, c in ad.coo.items() if c.get("reszlet"))
    if reszlet:                                          # külön fájl: a .geo/.coo a szabványos formában marad
        import json
        Path(alap + ".bem").write_text(json.dumps({"reszlet": reszlet}, ensure_ascii=False), encoding="utf-8")
    elif os.path.exists(alap + ".bem"):
        os.remove(alap + ".bem")
    ad.utvonal = alap + ".geo"
    return alap + ".geo"


# ------------------------------------------------------------------ szöveges koordináta- és mérési listák
def _elvalaszto(sorok):
    """Az elválasztó: amelyik a sorok nagy többségében legalább kétszer szerepel (a fejléc- és megjegyzéssorok
    nem döntenek)."""
    minta = [s for s in sorok if s.strip()][:60]
    for e in (";", "\t", ","):
        if minta and sum(1 for s in minta if s.count(e) >= 2) >= max(1, 0.6 * len(minta)):
            return e
    return None                                         # szóköz


def _szam(s):
    try:
        _f(s)
        return True
    except ValueError:
        return False


# a koordinátajegyzék beolvasásának alapbeállítása (a felület módosítja): „auto” vagy a jel
OLVASAS = {"elvalaszto": "auto", "tizedes": "auto"}


def coo_szoveg_olvas(ut, sorrend=None, elvalaszto=None, tizedes=None):
    """Koordinátajegyzék szövegfájlból (CSV/TXT). sorrend: pl. 'pont,E,N,Z,kod' – ha nincs megadva, a fejlécből vagy
    az értékekből állapítja meg (EOV: a 400 000 fölötti érték az E/Y, az alatti az N/X). elvalaszto / tizedes: az
    oszlopelválasztó és a tizedesjel („auto”: felismerés; lásd koordinata_olvaso).
    Vissza: (Adat, megjegyzés)."""
    import koordinata_olvaso as KO
    sorok = [s for s in _szoveg(ut).splitlines() if s.strip() and not s.lstrip().startswith(("#", "//"))]
    if not sorok:
        raise Hiba("A fájl üres.")
    e, tiz = KO.felismer(sorok, elvalaszto or OLVASAS["elvalaszto"], tizedes or OLVASAS["tizedes"])
    resz = [KO.bont(s, e, tiz) for s in sorok]
    _f = lambda s: KO.szam(s, tiz)                     # noqa: E731 – a tizedesjel szerint
    _szam = lambda s: KO._szam_e(s, tiz)               # noqa: E731
    megj = ""
    oszl = None
    if sorrend:
        oszl = [x.strip().lower() for x in sorrend.split(",")]
    else:
        # a fejléc az első, legalább háromoszlopos sor, ha nem számok vannak benne (a fölötte lévő címsorok kimaradnak)
        i0 = next((i for i, r in enumerate(resz) if len(r) >= 3), 0)
        fej = [x.lower() for x in resz[i0]]
        nev_ok = sum(1 for x in fej if re.fullmatch(r"(point|pont|psz|name|id|sz[aá]m|code|k[oó]d|jelleg|desc|elev|z|h|mag|"
                                                   r"height|east|e|y|kelet|north|n|x|[eé]szak)\S*", x.strip()))
        if len(resz[i0]) >= 3 and not any(_szam(x) for x in resz[i0][1:4]) and nev_ok >= 2:
            resz = resz[i0:]
            nev = {"pont": ("point", "pont", "psz", "name", "id", "szam", "szám"), "kod": ("code", "kod", "kód", "jelleg", "desc"),
                   "z": ("elev", "z", "h", "mag", "height"), "e": ("east", "e", "y", "kelet"),
                   "n": ("north", "n", "x", "eszak", "észak")}
            oszl = []
            for x in fej:
                oszl.append(next((k for k, v in nev.items() if any(x == t or (len(t) > 2 and x.startswith(t)) for t in v)), "-"))
            resz = resz[1:]
            megj = "fejléc alapján: " + ",".join(oszl)
    if oszl is None:                                    # értékek alapján
        minta = next((r for r in resz if len(r) >= 3 and _szam(r[1]) and _szam(r[2])), None)
        if not minta:
            raise Hiba("Nem ismerhető fel a koordinátajegyzék oszlopsorrendje (pont, E, N, Z, kód).")
        a, b = _f(minta[1]), _f(minta[2])
        if a < b and b > 400000 > a:
            oszl = ["pont", "n", "e", "z", "kod"]; megj = "oszlopsorrend az értékekből: pont, N(X), E(Y), Z, kód"
        else:
            oszl = ["pont", "e", "n", "z", "kod"]; megj = "oszlopsorrend: pont, E(Y), N(X), Z, kód"
    ad = Adat(Path(ut).stem)
    ad.utvonal = str(ut)
    rossz = dupla = 0
    for r in resz:
        d = dict(zip(oszl, r))
        try:
            pid = d.get("pont", "").strip()
            if not pid:
                raise ValueError
            E = _f(d["e"]) if d.get("e") not in (None, "") else None
            N = _f(d["n"]) if d.get("n") not in (None, "") else None
            Z = _f(d["z"]) if d.get("z") not in (None, "") and _szam(d["z"]) else None
            if E is None and Z is None:
                raise ValueError
            if pid in ad.coo:                            # ismétlődő pontszám: az első érték marad (a formátum szokása szerint)
                dupla += 1
                continue
            ad.beallit(pid, E, N, Z, (d.get("kod") or "").strip(" -") or None)
        except (ValueError, KeyError):
            rossz += 1
    if not ad.coo:
        raise Hiba("Egyetlen pontot sem sikerült beolvasni.")
    if rossz:
        megj += f"; {rossz} nem koordinátás sor kimaradt"
    if dupla:
        megj += f"; {dupla} ismétlődő pontszám kimaradt (az első érték maradt meg)"
    megj += f"; elválasztó: {'szóköz' if e == ' ' else 'tabulátor' if e == chr(9) else e}, tizedesjel: {tiz}"
    return ad, megj


def meres_szoveg_olvas(ut, egys="DMS"):
    """Mérési jegyzőkönyv szövegfájlból (.dmp-szerű CSV).
    Oszlopok: álláspont; irányzott pont; vízszintes szög; zenitszög; ferde távolság; jelmagasság; műszermagasság; kód.
    Fejléccel az oszlopok sorrendje tetszőleges (allas, pont, hz, v, ft, vt, dm, jm, ih, kod)."""
    sorok = [s for s in _szoveg(ut).splitlines() if s.strip() and not s.lstrip().startswith("#")]
    if not sorok:
        raise Hiba("A fájl üres.")
    e = _elvalaszto(sorok)
    resz = [[x.strip() for x in (s.split(e) if e else s.split())] for s in sorok]
    oszl = ["allas", "pont", "hz", "v", "ft", "jm", "ih", "kod"]
    fej = [x.lower() for x in resz[0]]
    if any(x in ("allas", "álláspont", "station", "hz", "pont") for x in fej):
        at = {"álláspont": "allas", "station": "allas", "point": "pont", "irányzott": "pont", "zenit": "v", "ferde": "ft",
              "vizszintes": "vt", "jel": "jm", "muszer": "ih", "kód": "kod", "code": "kod"}
        oszl = [at.get(x, x) for x in fej]
        resz = resz[1:]
    ad = Adat(Path(ut).stem)
    ad.utvonal = str(ut)
    a = None
    for r in resz:
        d = dict(zip(oszl, r))
        if not d.get("allas") and not d.get("pont"):
            continue
        ih = _f(d["ih"]) if d.get("ih") else None
        if d.get("allas") and (a is None or a["id"] != d["allas"] or (ih is not None and a.get("ih") not in (None, ih))):
            a = ad.uj_allas(d["allas"], ih)
        if a is None or not d.get("pont"):
            continue
        if ih is not None and a.get("ih") is None:
            a["ih"] = ih
        m = {"id": d["pont"]}
        for k in ("hz", "v"):
            if d.get(k):
                m[k] = szog_olvas(d[k], egys)
        for k in ("ft", "vt", "dm", "jm"):
            if d.get(k):
                m[k] = _f(d[k])
        if d.get("kod"):
            m["kod"] = d["kod"]
        a["mer"].append(m)
    if not ad.allasok:
        raise Hiba("Nem található mérés a fájlban.")
    return ad


def gsi_olvas(ut):
    """Leica GSI-8 / GSI-16 állomány (mérések és koordináták)."""
    ad = Adat(Path(ut).stem)
    ad.utvonal = str(ut)
    a = None

    def ertek(szo):
        wi, adat = szo[:2], szo[7:].strip()
        egys = szo[5] if len(szo) > 5 else "0"
        elojel = -1 if szo[6:7] == "-" else 1
        if wi in ("11", "41", "71", "72", "73", "74"):
            return adat.lstrip("0") or "0"
        try:
            x = int(adat)
        except ValueError:
            return None
        if wi in ("21", "22", "23", "24", "25"):
            if egys == "2":
                return elojel * x / 1e5 * math.pi / 200
            if egys == "3":
                return elojel * math.radians(x / 1e5)
            if egys == "4":
                d, mm, ss = x // 100000, x // 1000 % 100, x % 1000 / 10
                return elojel * math.radians(d + mm / 60 + ss / 3600)
            return elojel * x / 1e5 * math.pi / 200
        oszto = {"0": 1e3, "1": 1e3, "6": 1e4, "7": 1e4, "8": 1e5}.get(egys, 1e3)
        return elojel * x / oszto
    for sor in _szoveg(ut).splitlines():
        szavak = [s.lstrip("*") for s in sor.split() if len(s) >= 8]
        w = {}
        for s in szavak:
            w[s[:2]] = ertek(s)
        pid = w.get("11")
        if pid is None:
            continue
        if any(k in w for k in ("84", "85", "86", "88")) and not any(k in w for k in ("21", "31", "32")):
            a = ad.uj_allas(pid, w.get("88"))
            if w.get("84") is not None and w.get("85") is not None:
                ad.beallit(pid, w["84"], w["85"], w.get("86"))
            continue
        if any(k in w for k in ("21", "22", "31", "32", "33")):
            if a is None:
                a = ad.uj_allas("ALL1")
            if w.get("88") is not None and a.get("ih") is None:
                a["ih"] = w["88"]
            m = {"id": pid}
            for k, n in (("21", "hz"), ("22", "v"), ("31", "ft"), ("32", "vt"), ("33", "dm"), ("87", "jm")):
                if w.get(k) is not None and not (k in ("31", "32") and w[k] <= 0.001):   # 0 = nem mért távolság
                    m[n] = w[k]
            if w.get("41"):
                m["kod"] = w["41"]
            a["mer"].append(m)
        if w.get("81") is not None and w.get("82") is not None:
            ad.beallit(pid, w["81"], w["82"], w.get("83"), w.get("41") or w.get("71"))
    if not ad.allasok and not ad.coo:
        raise Hiba("A fájlban nincs értelmezhető GSI adat.")
    return ad


def betolt(ut, egys="DMS"):
    """Betöltés a kiterjesztés és a tartalom alapján. Vissza: (Adat, megjegyzés)."""
    k = Path(ut).suffix.lower()
    if k in (".geo", ".coo", ".par"):
        return geo_olvas(ut), "geo/coo állomány"
    if k == ".gsi":
        return gsi_olvas(ut), "Leica GSI"
    if k == ".dmp":
        return meres_szoveg_olvas(ut, egys), "mérési jegyzőkönyv (dmp)"
    if k == ".dxf":
        return dxf_pontok_olvas(ut), "DXF pontok"
    import geo_muszer                                  # mérőállomás-formátumok (Trimble, Topcon, SurvCE, FOIF, Sokkia, Nikon…)
    m = geo_muszer.betolt(ut)
    if m:
        return m
    sz = _szoveg(ut)
    if re.search(r"\{\s*\d+\s+[^}]+\}", sz):
        return geo_olvas(ut), "geo/coo állomány"
    if re.search(r"^\*?11\d{4}[+-]", sz, re.M):
        return gsi_olvas(ut), "Leica GSI"
    elso = next((s for s in sz.splitlines() if s.strip()), "").lower()
    if any(x in elso for x in ("allas", "álláspont", "station")):
        return meres_szoveg_olvas(ut, egys), "mérési jegyzőkönyv"
    ad, megj = coo_szoveg_olvas(ut)
    return ad, "koordinátajegyzék – " + megj


def dxf_pontok_olvas(ut):
    """Pontok DXF-ből: POINT elemek, blokkok (INSERT) beszúrási pontja, 3D vonalláncok töréspontjai."""
    os.environ.setdefault("EZDXF_DISABLE_C_EXT", "1")
    import ezdxf
    doc = ezdxf.readfile(str(ut))
    ad = Adat(Path(ut).stem)
    n = 0
    for e in doc.modelspace():
        t = e.dxftype()
        pts = []
        if t == "POINT":
            pts = [e.dxf.location]
        elif t == "INSERT":
            pts = [e.dxf.insert]
        elif t == "POLYLINE" and e.is_3d_polyline:
            pts = [v.dxf.location for v in e.vertices]
        elif t == "LINE" and (abs(e.dxf.start.z) > 1e-6 or abs(e.dxf.end.z) > 1e-6):
            pts = [e.dxf.start, e.dxf.end]
        elif t == "3DFACE":
            pts = [e.dxf.vtx0, e.dxf.vtx1, e.dxf.vtx2]
        for p in pts:
            n += 1
            nev = None
            if t == "INSERT":
                nev = next((a.dxf.text.strip() for a in e.attribs if a.dxf.text.strip()), None)
            ad.beallit(nev if nev and nev not in ad.coo else f"dxf{n}", p.x, p.y, p.z if abs(p.z) > 1e-9 else None, e.dxf.layer)
    if not ad.coo:
        raise Hiba("A DXF-ben nincs pont, blokk vagy 3D vonal.")
    return ad


# ------------------------------------------------------------------ exportok
def _coo_sorok(ad):
    for p in sorted(ad.coo, key=rendez_kulcs):
        c = ad.coo[p]
        yield p, c.get("E"), c.get("N"), c.get("Z"), c.get("kod") or ""


def _sz(x, t=3):
    return "" if x is None else f"{x:.{t}f}"


def coo_csv_ir(ad, ut, elv=";", tiz=3):
    with open(ut, "w", encoding="utf-8-sig", newline="") as f:
        f.write(elv.join(("Pontszám", "E (Y)", "N (X)", "Z", "Kód")) + "\r\n")
        for p, E, N, Z, k in _coo_sorok(ad):
            f.write(elv.join((p, _sz(E, tiz), _sz(N, tiz), _sz(Z, tiz), k)) + "\r\n")


def geocalc_ir(ad, ut, tiz=3):
    """GeoCalc-koordinátafájl (vesszős; pontszám, Y, X, M, jelölés, 0, 0) – a GeoCalc „.eov” exportjának mintájára."""
    with open(ut, "w", encoding="cp1250", errors="replace", newline="") as f:
        for p, E, N, Z, k in _coo_sorok(ad):
            if E is None:
                continue
            f.write(f"{p} ,{E:.{tiz}f},{N:.{tiz}f},{_sz(Z, tiz)},{k or ' '},0, 0,\r\n")


def meres_tabla(ad, egys="DMS"):
    """A mérési jegyzőkönyv sorai táblázatként: fejléc + sorok."""
    fej = ["Álláspont", "Műszermag.", "Irányzott", "Vízsz. szög", "Zenitszög", "Ferde táv.", "Vízsz. táv.", "Mag.kül.",
           "Jelmag.", "Kód"]
    sorok = []
    for a in ad.allasok:
        sorok.append([a["id"], _sz(a.get("ih")), "", "", "", "", "", "", "",
                      ("táj.: " + szog_ir(a["ori"], egys)) if a.get("ori") is not None else ""])
        for m in a["mer"]:
            sorok.append(["", "", m["id"], szog_ir(m.get("hz"), egys), szog_ir(m.get("v"), egys), _sz(m.get("ft")),
                          _sz(m.get("vt")), _sz(m.get("dm") if m.get("dm") is not None else m.get("szint")),
                          _sz(m.get("jm")), m.get("kod") or ""])
    return fej, sorok


def meres_csv_ir(ad, ut, egys="DMS", elv=";"):
    with open(ut, "w", encoding="utf-8-sig", newline="") as f:
        f.write(elv.join(("allas", "pont", "hz", "v", "ft", "vt", "dm", "jm", "ih", "kod")) + "\r\n")
        for a in ad.allasok:
            for m in a["mer"]:
                f.write(elv.join((a["id"], m["id"], szog_ir(m.get("hz"), egys), szog_ir(m.get("v"), egys), _sz(m.get("ft"), 4),
                                  _sz(m.get("vt"), 4), _sz(m.get("dm"), 4), _sz(m.get("jm")), _sz(a.get("ih")),
                                  m.get("kod") or "")) + "\r\n")


def html_ir(ut, cim, tablak, szoveg=None):
    """tablak: [(alcím, fejléc, sorok)]; szoveg: előformázott jegyzőkönyv."""
    r = ["<!doctype html><html lang='hu'><head><meta charset='utf-8'><title>" + html.escape(cim) + "</title><style>"
         "body{font-family:Segoe UI,Arial,sans-serif;margin:24px;color:#1f2937}table{border-collapse:collapse;margin:8px 0 24px}"
         "th,td{border:1px solid #d1d5db;padding:4px 10px;font-size:13px}th{background:#f3f4f6}td.sz{text-align:right}"
         "pre{background:#f9fafb;border:1px solid #e5e7eb;padding:12px;font-size:12px}</style></head><body>",
         f"<h1>{html.escape(cim)}</h1>"]
    for alcim, fej, sorok in tablak:
        r.append(f"<h2>{html.escape(alcim)}</h2><table><tr>" + "".join(f"<th>{html.escape(x)}</th>" for x in fej) + "</tr>")
        for s in sorok:
            r.append("<tr>" + "".join(f"<td class='{'sz' if re.fullmatch(r'-?[0-9.,-]+', str(x)) else ''}'>"
                                      f"{html.escape(str(x))}</td>" for x in s) + "</tr>")
        r.append("</table>")
    if szoveg:
        r.append("<h2>Számítási jegyzőkönyv</h2><pre>" + html.escape(szoveg) + "</pre>")
    r.append("</body></html>")
    Path(ut).write_text("\n".join(r), encoding="utf-8")


def _rtf(s):
    return "".join(c if ord(c) < 128 and c not in "\\{}" else ("\\" + c if c in "\\{}" else f"\\u{ord(c)}?") for c in str(s))


def rtf_ir(ut, cim, tablak, szoveg=None):
    r = [r"{\rtf1\ansi\deff0{\fonttbl{\f0 Arial;}{\f1 Courier New;}}\fs20", r"{\b\fs28 " + _rtf(cim) + r"}\par\par"]
    for alcim, fej, sorok in tablak:
        r.append(r"{\b " + _rtf(alcim) + r"}\par")
        sz = 9000 // max(1, len(fej))
        for s in [fej] + list(sorok):
            r.append(r"\trowd" + "".join(rf"\cellx{sz * (i + 1)}" for i in range(len(fej))))
            r.append("".join(r"\intbl " + _rtf(x) + r"\cell " for x in s) + r"\row")
        r.append(r"\pard\par")
    if szoveg:
        r.append(r"{\f1\fs16 " + r"\line ".join(_rtf(x) for x in szoveg.splitlines()) + r"}\par")
    r.append("}")
    Path(ut).write_text("\n".join(r), encoding="ascii")


def dxf_ir(ad, ut, betu=0.5, magassag_felirat=True, kod_reteg=True, haromD=True, meresek=False, vonalak=None, dtm=None,
           szintvonal=None):
    """DXF kimenet: pontok (POINT), pontszám- és magasságfeliratok, kód szerinti réteg, mérési irányok,
    vonalak [(név-lista)], domborzatmodell 3DFACE-ként és szintvonalak."""
    os.environ.setdefault("EZDXF_DISABLE_C_EXT", "1")
    import ezdxf
    doc = ezdxf.new("R2010", setup=True)
    doc.header["$PDMODE"], doc.header["$PDSIZE"] = 34, betu / 2
    ms = doc.modelspace()
    for nev, szin in (("PONT", 7), ("PONTSZAM", 3), ("MAGASSAG", 5), ("MERES", 8), ("VONAL", 1), ("DTM", 9),
                      ("SZINTVONAL", 30), ("FOSZINTVONAL", 32)):
        doc.layers.add(nev, color=szin)
    for p, E, N, Z, kod in _coo_sorok(ad):
        if E is None:
            continue
        ret = "PONT"
        if kod_reteg and kod:
            ret = re.sub(r"[^0-9A-Za-z_\-]", "_", "P_" + kod)[:60]
            if ret not in doc.layers:
                doc.layers.add(ret, color=7)
        ms.add_point((E, N, Z if haromD and Z is not None else 0.0), dxfattribs={"layer": ret})
        ms.add_text(p, height=betu, dxfattribs={"layer": "PONTSZAM"}).set_placement((E + betu * 0.4, N + betu * 0.3))
        if magassag_felirat and Z is not None:
            ms.add_text(f"{Z:.2f}", height=betu * 0.8, dxfattribs={"layer": "MAGASSAG"}).set_placement(
                (E + betu * 0.4, N - betu * 1.0))
    if meresek:
        for a in ad.allasok:
            S = ad.pont(a["id"])
            for m in a["mer"]:
                T = ad.pont(m["id"])
                if S and T:
                    ms.add_line((S["E"], S["N"]), (T["E"], T["N"]), dxfattribs={"layer": "MERES"})
    for v in vonalak or []:
        pts = [(ad.coo[p]["E"], ad.coo[p]["N"], (ad.coo[p].get("Z") or 0.0) if haromD else 0.0) for p in v if ad.pont(p)]
        if len(pts) > 1:
            ms.add_polyline3d(pts, dxfattribs={"layer": "VONAL"})
    if dtm:
        for a, b, c in dtm.haromszogek():
            ms.add_3dface([a, b, c, c], dxfattribs={"layer": "DTM"})
    if dtm and szintvonal:
        for h, vonal in dtm.szintvonalak(szintvonal).items():
            fo = abs(h / (5 * szintvonal) - round(h / (5 * szintvonal))) < 1e-6
            for l in vonal:
                ms.add_lwpolyline(l, dxfattribs={"layer": "FOSZINTVONAL" if fo else "SZINTVONAL", "elevation": h})
    import sablonok as SB
    SB.dxf_semleges(doc)
    doc.saveas(str(ut))


def gama_xml_ir(ad, ut, P, dim=2):
    """GNU Gama (gama-local) XML bemenet."""
    allt = {a["id"] for a in ad.allasok} | {m["id"] for a in ad.allasok for m in a["mer"]}
    r = ['<?xml version="1.0" ?>', '<gama-local xmlns="http://www.gnu.org/software/gama/gama-local">',
         '<network axes-xy="en" angles="left-handed">', f'<description>{html.escape(ad.nev)}</description>',
         f'<parameters sigma-act="aposteriori" conf-pr="{P.konf}" />',
         f'<points-observations direction-stdev="{P.std_irany / 0.324:.2f}" distance-stdev="{P.std_tav1} {P.std_tav2}">']
    for p in sorted(allt, key=rendez_kulcs):
        c = ad.coo.get(p) or {}
        at = [f'id="{html.escape(p)}"']
        if c.get("E") is not None and dim != 1:
            at += [f'x="{c["N"]:.4f}"', f'y="{c["E"]:.4f}"']
        if c.get("Z") is not None and dim != 2:
            at.append(f'z="{c["Z"]:.4f}"')
        fix = c.get("E") is not None and not c.get("elozetes")
        if dim != 1:
            at.append(f'{"fix" if fix else "adj"}="xy"' if dim == 2 else f'{"fix" if fix else "adj"}="xyz"')
        else:
            at.append(f'{"fix" if c.get("Z") is not None else "adj"}="z"')
        r.append("<point " + " ".join(at) + " />")
    for a in ad.allasok:
        r.append(f'<obs from="{html.escape(a["id"])}">')
        for m in a["mer"]:
            if m.get("hz") is not None and dim != 1:
                r.append(f'<direction to="{html.escape(m["id"])}" val="{m["hz"] * 200 / math.pi:.5f}" />')
            d = vtav(m, None)
            if d is not None and dim != 1:
                r.append(f'<distance to="{html.escape(m["id"])}" val="{d:.4f}" />')
        r.append("</obs>")
    r += ["</points-observations>", "</network>", "</gama-local>"]
    Path(ut).write_text("\n".join(r), encoding="utf-8")


# ------------------------------------------------------------------ EOV → WGS84
def eov_wgs84(E, N, Z=0.0):
    """EOV (HD72) → WGS84 földrajzi koordináták: (szélesség°, hosszúság°, ellipszoidi magasság).
    Ferde tengelyű szögtartó hengervetület inverze (IUGG67), majd 7 paraméteres hasonlósági transzformáció.
    Pontossága kb. 1 m – térképi megjelenítéshez (KML, GPX) elég, geodéziai célra nem."""
    a, f = 6378160.0, 1 / 298.247167427
    es = f * (2 - f); e = math.sqrt(es); k0 = 0.99993
    phi0, lam0 = math.radians(47.14439372222222), math.radians(19.04857177777778)
    cp, sp = math.cos(phi0), math.sin(phi0)
    c = math.sqrt(1 + es * cp ** 4 / (1 - es))
    sinp0 = sp / c
    phip0 = math.asin(sinp0); cosp0 = math.cos(phip0)
    spe = sp * e
    K = math.log(math.tan(math.pi / 4 + phip0 / 2)) - c * (math.log(math.tan(math.pi / 4 + phi0 / 2))
                                                           - e / 2 * math.log((1 + spe) / (1 - spe)))
    kR = k0 * math.sqrt(1 - es) / (1 - spe * spe)
    x, y = (E - 650000.0) / a, (N - 200000.0) / a
    phipp = 2 * (math.atan(math.exp(y / kR)) - math.pi / 4)
    lampp = x / kR
    cpp = math.cos(phipp)
    phip = math.asin(cosp0 * math.sin(phipp) + sinp0 * cpp * math.cos(lampp))
    lamp = math.asin(cpp * math.sin(lampp) / math.cos(phip))
    con = (K - math.log(math.tan(math.pi / 4 + phip / 2))) / c
    phi = phip
    for _ in range(12):
        esp = e * math.sin(phi)
        delp = (con + math.log(math.tan(math.pi / 4 + phi / 2)) - e / 2 * math.log((1 + esp) / (1 - esp))) \
            * (1 - esp * esp) * math.cos(phi) / (1 - es)
        phi -= delp
        if abs(delp) < 1e-13:
            break
    lam = lam0 + lamp / c
    # HD72 földrajzi → térbeli derékszögű → WGS84
    Nn = a / math.sqrt(1 - es * math.sin(phi) ** 2)
    X = (Nn + Z) * math.cos(phi) * math.cos(lam); Y = (Nn + Z) * math.cos(phi) * math.sin(lam)
    Zc = (Nn * (1 - es) + Z) * math.sin(phi)
    rx, ry, rz = (math.radians(v / 3600) for v in (0.3129, 0.1063, 0.3729))
    s = 1 + 1.0191e-6
    X2 = 52.684 + s * (X + rz * Y - ry * Zc)
    Y2 = -71.194 + s * (-rz * X + Y + rx * Zc)
    Z2 = -13.975 + s * (ry * X - rx * Y + Zc)
    a2, f2 = 6378137.0, 1 / 298.257223563
    es2 = f2 * (2 - f2)
    lon = math.atan2(Y2, X2)
    p = math.hypot(X2, Y2)
    lat = math.atan2(Z2, p * (1 - es2))
    for _ in range(8):
        N2 = a2 / math.sqrt(1 - es2 * math.sin(lat) ** 2)
        h = p / math.cos(lat) - N2
        lat = math.atan2(Z2, p * (1 - es2 * N2 / (N2 + h)))
    return math.degrees(lat), math.degrees(lon), h


def kml_ir(ad, ut, vonalak=None):
    r = ['<?xml version="1.0" encoding="UTF-8"?>', '<kml xmlns="http://www.opengis.net/kml/2.2"><Document>',
         f"<name>{html.escape(ad.nev)}</name>"]
    for p, E, N, Z, kod in _coo_sorok(ad):
        if E is None:
            continue
        la, lo, _ = eov_wgs84(E, N, Z or 0.0)
        r.append(f"<Placemark><name>{html.escape(p)}</name><description>{html.escape(kod)}</description>"
                 f"<Point><coordinates>{lo:.7f},{la:.7f}</coordinates></Point></Placemark>")
    for v in vonalak or []:
        k = " ".join("{1:.7f},{0:.7f}".format(*eov_wgs84(ad.coo[p]["E"], ad.coo[p]["N"])[:2]) for p in v if ad.pont(p))
        r.append(f"<Placemark><name>vonal</name><LineString><coordinates>{k}</coordinates></LineString></Placemark>")
    r.append("</Document></kml>")
    Path(ut).write_text("\n".join(r), encoding="utf-8")


def gpx_ir(ad, ut):
    r = ['<?xml version="1.0" encoding="UTF-8"?>',
         '<gpx version="1.1" creator="" xmlns="http://www.topografix.com/GPX/1/1">']
    for p, E, N, Z, kod in _coo_sorok(ad):
        if E is None:
            continue
        la, lo, h = eov_wgs84(E, N, Z or 0.0)
        r.append(f'<wpt lat="{la:.7f}" lon="{lo:.7f}">' + (f"<ele>{Z:.2f}</ele>" if Z is not None else "")
                 + f"<name>{html.escape(p)}</name><desc>{html.escape(kod)}</desc></wpt>")
    r.append("</gpx>")
    Path(ut).write_text("\n".join(r), encoding="utf-8")


# ------------------------------------------------------------------ domborzatmodell-exportok
def dtm_ascii_racs(ut, e0, n0, lepes, racs):
    """ESRI ASCII GRID. racs: sorok délről északra."""
    with open(ut, "w", encoding="ascii") as f:
        f.write(f"ncols {len(racs[0])}\nnrows {len(racs)}\nxllcorner {e0:.3f}\nyllcorner {n0:.3f}\n"
                f"cellsize {lepes}\nNODATA_value -9999\n")
        for sor in reversed(racs):
            f.write(" ".join("-9999" if v is None else f"{v:.3f}" for v in sor) + "\n")


def dtm_landxml(dtm, ut, nev="DTM"):
    r = ['<?xml version="1.0" encoding="UTF-8"?>', '<LandXML xmlns="http://www.landxml.org/schema/LandXML-1.2" version="1.2">',
         '<Units><Metric areaUnit="squareMeter" linearUnit="meter" volumeUnit="cubicMeter"/></Units>',
         f'<Surfaces><Surface name="{html.escape(nev)}"><Definition surfType="TIN"><Pnts>']
    r += [f'<P id="{i + 1}">{p[2]:.4f} {p[1]:.4f} {dtm.z[i]:.4f}</P>' for i, p in enumerate(dtm.p)]
    r.append("</Pnts><Faces>")
    r += [f"<F>{a + 1} {b + 1} {c + 1}</F>" for a, b, c in dtm.t]
    r.append("</Faces></Definition></Surface></Surfaces></LandXML>")
    Path(ut).write_text("\n".join(r), encoding="utf-8")


def dtm_x3d(dtm, ut):
    pts = " ".join(f"{x:.3f} {y:.3f} {z:.3f}" for (x, y), z in zip(dtm.xy, dtm.z))
    idx = " ".join(f"{a} {b} {c} -1" for a, b, c in dtm.t)
    Path(ut).write_text('<?xml version="1.0" encoding="UTF-8"?>\n<X3D profile="Interchange" version="3.3"><Scene><Shape>'
                        '<Appearance><Material diffuseColor="0.6 0.75 0.5"/></Appearance>'
                        f'<IndexedFaceSet solid="false" coordIndex="{idx}"><Coordinate point="{pts}"/></IndexedFaceSet>'
                        "</Shape></Scene></X3D>\n", encoding="utf-8")


def dtm_kml(dtm, ut):
    r = ['<?xml version="1.0" encoding="UTF-8"?>', '<kml xmlns="http://www.opengis.net/kml/2.2"><Document>',
         '<Style id="t"><LineStyle><color>ff0000ff</color></LineStyle><PolyStyle><color>4000ff00</color></PolyStyle></Style>']
    for t in dtm.haromszogek():
        k = " ".join("{1:.7f},{0:.7f},{2:.2f}".format(*eov_wgs84(*p)[:2], p[2]) for p in (*t, t[0]))
        r.append(f"<Placemark><styleUrl>#t</styleUrl><Polygon><outerBoundaryIs><LinearRing><coordinates>{k}"
                 "</coordinates></LinearRing></outerBoundaryIs></Polygon></Placemark>")
    r.append("</Document></kml>")
    Path(ut).write_text("\n".join(r), encoding="utf-8")


def prm_ir(ut, prm):
    Path(ut).write_text("\n".join(f"{x:.12f}" for x in prm) + "\n", encoding="ascii")


def prm_olvas(ut):
    v = [_f(s) for s in _szoveg(ut).split()]
    if len(v) < 6:
        raise Hiba("A paraméterfájlnak hat sort kell tartalmaznia (E0, N0, C, D, F, G).")
    return tuple(v[:6])
