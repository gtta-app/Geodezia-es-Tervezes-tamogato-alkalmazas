# -*- coding: utf-8 -*-
# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Kitűzés előkészítése: tervrajzból (DXF, DWG) a kitűzendő pontok koordinátalistája.

A rajz rétegeiből a kijelöltek elemei adnak pontot:
  blokk (INSERT)             → a beszúrási pont (pl. tervezett oszlop, akna, szekrény)
  pont (POINT)               → a hely
  kör, ív                    → a középpont
  vonal, vonallánc, 3D-vonal → a töréspontok (kérésre adott távolságonként sűrítve)
Az egybeeső pontok (tűrésen belül) összevonódnak; a blokk elsőbbséget kap a vonal töréspontjával szemben.
Kimenet: CSV a GNSS-vezérlőnek (több elterjedt formában), xlsx, és CAD-ellenőrző szkript (.scr).

DWG-t a gépen lévő CAD-program alakít DXF-fé (csak olvasásra nyitva, ideiglenes mappába)."""
import math, os, re, subprocess, tempfile, threading, time
from pathlib import Path

os.environ.setdefault("EZDXF_DISABLE_C_EXT", "1")


class Hiba(Exception):
    pass


# --------------------------------------------------------------------------- DWG → DXF
# a DWG-átalakításhoz használható CAD-programok technikai azonosítói: COM-azonosítók (ebben a sorrendben próbálja;
# az első, amelyik a gépen indítható, végzi az átalakítást) és folyamatnevek (a felugró ablakok és a beragadt példány kezeléséhez)
CAD_COM_IDK = ("ZWCAD.Application", "AutoCAD.Application", "BricscadApp.AcadApplication", "GCAD.Application",
               "ICAD.Application")
CAD_EXEK = ("ZWCAD.exe", "acad.exe", "bricscad.exe", "gcad.exe", "icad.exe")


def _cad_pidek():
    """A futó CAD-programok folyamatazonosítói (bármelyik ismert folyamatnévvel)."""
    nevek = {n.lower() for n in CAD_EXEK}
    try:
        r = subprocess.run(["tasklist", "/FO", "CSV", "/NH"], capture_output=True, text=True,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except OSError:
        return set()
    ki = set()
    for s in r.stdout.splitlines():
        t = s.strip().strip('"').split('","')
        if len(t) > 1 and t[0].lower() in nevek:
            try:
                ki.add(int(t[1]))
            except ValueError:
                pass
    return ki


# a megnyitáskor felugró CAD-ablakok és a gomb, amellyel a megnyitás folytatható
_PARBESZED = {"Missing SHX Files": ("Ignore missing SHX",), "Proxy Info": ("OK",), "Proxy Information": ("OK",),
              "Hiányzó SHX-fájlok": ("Hiányzó SHX",)}


def _parbeszed_figyelo(elotte, allj):
    """Amíg az átalakítás fut, az általunk indított CAD-program felugró ablakait (pl. hiányzó SHX-betűkészlet) a „folytatás”
    gombbal átlépi – különben a láthatatlan CAD-program örökké várna rájuk."""
    try:
        import ctypes
        from ctypes import wintypes
        u = ctypes.windll.user32
        PROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

        def szoveg(h):
            b = ctypes.create_unicode_buffer(512)
            u.GetWindowTextW(h, b, 512)
            return b.value
        while not allj.wait(1.0):
            uj = _cad_pidek() - elotte
            if not uj:
                continue
            talalt = []

            def ablak(h, _):
                pid = wintypes.DWORD()
                u.GetWindowThreadProcessId(h, ctypes.byref(pid))
                if pid.value in uj and szoveg(h) in _PARBESZED:
                    talalt.append(h)
                return True
            u.EnumWindows(PROC(ablak), 0)
            for h in talalt:
                cel = _PARBESZED[szoveg(h)]

                def gomb(c, _):
                    if szoveg(c).startswith(cel):
                        u.SendMessageW(c, 0x00F5, 0, 0)          # BM_CLICK
                        return False
                    return True
                u.EnumChildWindows(h, PROC(gomb), 0)
    except Exception:
        pass


def dwg_dxf(dwg, idotullepes=300):
    """DWG átalakítása DXF-fé a CAD-programmal (COM, láthatatlan példány). Vissza: az ideiglenes DXF útvonala."""
    cel = Path(tempfile.mkdtemp(prefix="kituzes_")) / (Path(dwg).stem + ".dxf")
    szkript = f"""
$ErrorActionPreference = 'Stop'
$forras = '{str(dwg).replace("'", "''")}'; $cel = '{str(cel).replace("'", "''")}'
$z = $null
foreach ($a in @({", ".join("'" + a + "'" for a in CAD_COM_IDK)})) {{ try {{ $z = New-Object -ComObject $a }} catch {{ $z = $null }}; if ($z) {{ break }} }}
if (-not $z) {{ Write-Output 'NINCS_CAD'; exit 3 }}
Start-Sleep 5
$d = $null
for ($i = 0; $i -lt 4 -and -not $d; $i++) {{ try {{ $d = $z.Documents.Open($forras, $true) }} catch {{ Start-Sleep 8 }} }}
if (-not $d) {{ Start-Sleep 15; try {{ if ($z.ActiveDocument.FullName -eq $forras) {{ $d = $z.ActiveDocument }} }} catch {{}} }}
if (-not $d) {{ try {{ $z.Quit() }} catch {{}}; Write-Output 'NYITAS_HIBA'; exit 2 }}
$d.SaveAs($cel, 37); $d.Close($false)
try {{ $z.Quit() }} catch {{}}
Write-Output 'OK'
"""
    elotte = _cad_pidek()
    allj = threading.Event()
    figyelo = threading.Thread(target=_parbeszed_figyelo, args=(elotte, allj), daemon=True)
    figyelo.start()
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", szkript],
                           capture_output=True, text=True, timeout=idotullepes,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except FileNotFoundError:
        raise Hiba("A DWG átalakításához CAD-program kell, de nem indítható. Mentsd el a rajzot DXF-be, és azt add meg.")
    except subprocess.TimeoutExpired:
        for pid in _cad_pidek() - elotte:          # csak az általunk indított, beragadt CAD-programot állítjuk le
            subprocess.run(["taskkill", "/PID", str(pid), "/F"], capture_output=True,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        raise Hiba("A CAD-program nem végzett időben a DWG átalakításával. Mentsd el a rajzot DXF-be a CAD-programban, és azt add meg.")
    finally:
        allj.set()
    if not cel.exists():
        if "NINCS_CAD" in (r.stdout or ""):
            raise Hiba("A DWG átalakításához COM-felülettel elérhető CAD-program kell, de a gépen nem találtam ilyet. "
                       "Mentsd el a rajzot DXF-be, és azt add meg.")
        ok = (r.stdout or "").strip() or (r.stderr or "").strip()[:300]
        raise Hiba("A DWG-t nem sikerült DXF-fé alakítani (" + (ok or "ismeretlen hiba") + "). "
                   "Mentsd el a rajzot DXF-be a CAD-programban, és azt add meg.")
    return str(cel)


def megnyit(ut, naplo=None):
    """DXF beolvasása (DWG esetén előbb átalakítás). Vissza: ezdxf dokumentum."""
    import ezdxf
    if Path(ut).suffix.lower() == ".dwg":
        if naplo:
            naplo("DWG átalakítása DXF-fé a CAD-programmal (fél–két perc)…")
        ut = dwg_dxf(ut)
    try:
        return ezdxf.readfile(str(ut))
    except IOError as e:
        raise Hiba(f"A fájl nem olvasható: {e}")
    except ezdxf.DXFStructureError:
        from ezdxf import recover
        doc, aud = recover.readfile(str(ut))
        return doc


# --------------------------------------------------------------------------- rétegek
# alapból kijelölt: a tervrajzok „T_” (tervezett) rétegei és a kitűzés nevű rétegek; a többi tervezési réteg
# (pl. „Tervezés …” tápterület, osztó, más közművek) látszik, de a kezelő jelöli ki
TERV_MINTA = re.compile(r"(^t_|kituz|kitűz)", re.I)
NEM_MINTA = re.compile(r"(felir|megiras|megírás|szoveg|szöveg|hrsz|keret|papír|papir|defpoints|meglev|meglév|^0$|mutató|mutato|"
                       r"cimke|címke|felirat|dim|méret|meret|tápter|tapter|_osz$|oszlopk|kozutszam|közútszám|vedotav|védőtáv|metszet|"
                       r"poligon|alapterkep|alaptérkép|jelmagy|^t_me_|koord|egyeb|egyéb|erintett|érintett)", re.I)


def retegek(doc):
    """A modelltér rétegei elemszámokkal: {réteg: {'blokk', 'pont', 'kor', 'vonal', 'szoveg', 'egyeb', 'blokknevek'}}."""
    ki = {}
    for e in doc.modelspace():
        r = ki.setdefault(e.dxf.layer, {"blokk": 0, "pont": 0, "kor": 0, "vonal": 0, "szoveg": 0, "egyeb": 0, "blokknevek": {}})
        t = e.dxftype()
        if t == "INSERT":
            r["blokk"] += 1
            r["blokknevek"][e.dxf.name] = r["blokknevek"].get(e.dxf.name, 0) + 1
        elif t == "POINT":
            r["pont"] += 1
        elif t in ("CIRCLE", "ARC"):
            r["kor"] += 1
        elif t in ("LINE", "LWPOLYLINE", "POLYLINE"):
            r["vonal"] += 1
        elif t in ("TEXT", "MTEXT"):
            r["szoveg"] += 1
        else:
            r["egyeb"] += 1
    return ki


def javasolt(nev, adat):
    """Kitűzendő-e a réteg (szabály): tervezett rétegnév és van pontot adó eleme, és nem felirat/keret/meglévő."""
    van = adat["blokk"] + adat["pont"] + adat["kor"] + adat["vonal"]
    return bool(van) and bool(TERV_MINTA.search(nev)) and not NEM_MINTA.search(nev)


def alap_kod(nev, adat):
    """A réteg kódja a kimenethez: a leggyakoribb blokknév, ha csak blokk van; különben a rétegnév „T_” nélkül."""
    if adat["blokk"] and not (adat["vonal"] or adat["pont"] or adat["kor"]) and len(adat["blokknevek"]) == 1:
        return re.sub(r"[^\w\-]+", "_", next(iter(adat["blokknevek"])))[:20]
    return re.sub(r"[^\w\-]+", "_", re.sub(r"^t_", "", nev, flags=re.I)).strip("_")[:20] or "PONT"


# --------------------------------------------------------------------------- pontok
def _suritett(pts, koz):
    if not koz or koz <= 0:
        return pts
    ki = [pts[0]]
    for a, b in zip(pts, pts[1:]):
        d = math.dist(a[:2], b[:2])
        n = int(d // koz)
        for i in range(1, n + 1):
            f = i * koz / d
            if f < 1 - 1e-6:
                ki.append(tuple(a[k] + f * (b[k] - a[k]) for k in range(3)))
        ki.append(b)
    return ki


def pontok(doc, beallitas, atfedes=0.05):
    """beallitas: {réteg: {'kod': str, 'blokk': bool, 'pont': bool, 'kor': bool, 'vonal': bool, 'suritas': m vagy 0,
    'attr': blokkattribútum neve a pontszámhoz vagy ''}}.  Vissza: [{'E','N','Z','kod','reteg','forras','nev'}]."""
    ki = []
    for e in doc.modelspace():
        b = beallitas.get(e.dxf.layer)
        if not b:
            continue
        t = e.dxftype()
        lista, forras, nev = [], "", None
        try:
            if t == "INSERT" and b.get("blokk", True):
                p = e.dxf.insert
                lista, forras = [(p.x, p.y, p.z)], f"blokk {e.dxf.name}"
                if b.get("attr"):
                    nev = next((a.dxf.text.strip() for a in e.attribs if a.dxf.tag.upper() == b["attr"].upper() and a.dxf.text.strip()),
                               None)
            elif t == "POINT" and b.get("pont", True):
                p = e.dxf.location
                lista, forras = [(p.x, p.y, p.z)], "pont"
            elif t in ("CIRCLE", "ARC") and b.get("kor", True):
                p = e.dxf.center
                lista, forras = [(p.x, p.y, p.z)], "kör középpontja"
            elif t in ("LINE", "LWPOLYLINE", "POLYLINE") and b.get("vonal", True):
                if t == "LINE":
                    v = [tuple(e.dxf.start), tuple(e.dxf.end)]
                elif t == "LWPOLYLINE":
                    z = e.dxf.elevation
                    v = [(x, y, z) for x, y in e.get_points("xy")]
                    if e.closed and v:
                        v.append(v[0])
                else:
                    v = [tuple(x.dxf.location) for x in e.vertices]
                    if e.is_closed and v:
                        v.append(v[0])
                lista, forras = _suritett(v, b.get("suritas") or 0), "vonal töréspontja"
        except (AttributeError, ValueError):
            continue
        for p in lista:
            ki.append({"E": float(p[0]), "N": float(p[1]), "Z": float(p[2]) if len(p) > 2 else 0.0, "kod": b.get("kod") or "",
                       "reteg": e.dxf.layer, "forras": forras, "nev": nev})
    # egybeeső pontok összevonása (blokk > pont > kör > vonal)
    rang = lambda q: 0 if q["forras"].startswith("blokk") else 1 if q["forras"] == "pont" else 2 if q["forras"].startswith("kör") else 3
    racs, egyedi = {}, []
    for q in sorted(ki, key=rang):
        k = (round(q["E"] / atfedes), round(q["N"] / atfedes))
        szomszed = [racs.get((k[0] + i, k[1] + j)) for i in (-1, 0, 1) for j in (-1, 0, 1)]
        if any(s is not None and math.hypot(s["E"] - q["E"], s["N"] - q["N"]) <= atfedes for s in szomszed):
            continue
        racs[k] = q
        egyedi.append(q)
    return egyedi


def sorrend(pts, mod="rajz"):
    """mod: 'rajz' (a rajz sorrendje), 'ut' (legközelebbi szomszéd az első ponttól – terepi bejáráshoz),
    'kelet' / 'eszak' (koordináta szerint)."""
    if mod == "kelet":
        return sorted(pts, key=lambda p: (p["E"], p["N"]))
    if mod == "eszak":
        return sorted(pts, key=lambda p: (p["N"], p["E"]))
    if mod != "ut" or len(pts) < 3:
        return list(pts)
    marad = list(pts[1:])
    ki = [pts[0]]
    while marad:
        u = ki[-1]
        i = min(range(len(marad)), key=lambda j: (marad[j]["E"] - u["E"]) ** 2 + (marad[j]["N"] - u["N"]) ** 2)
        ki.append(marad.pop(i))
    return ki


def szamoz(pts, kezdo=100, elotag="", lepes=1, nevet_megtart=True):
    n = kezdo
    for p in pts:
        if nevet_megtart and p.get("nev"):
            p["psz"] = p["nev"]
        else:
            p["psz"] = f"{elotag}{n}"
            n += lepes
    return pts


def ellenoriz(pts):
    """Figyelmeztetések: koordináta-rendszer (EOV-tartomány), ismétlődő pontszám, nulla magasság."""
    h = []
    if not pts:
        return ["Nincs kitűzendő pont – jelölj ki legalább egy réteget."]
    kivul = [p for p in pts if not (400000 < p["E"] < 950000 and 30000 < p["N"] < 370000)]
    if kivul:
        csere = [p for p in kivul if 400000 < p["N"] < 950000 and 30000 < p["E"] < 370000]
        h.append(f"{len(kivul)} pont nem esik az EOV-tartományba (Y 400–950 ezer, X 30–370 ezer)"
                 + (" – úgy tűnik, a rajzban az Y és X fel van cserélve" if csere else " – helyi rendszerű a rajz?"))
    if len(pts) >= 5:                                  # messze eső pont: gyakran jelmagyarázat vagy rajzon kívüli segédjel
        import statistics
        me, mn = statistics.median(p["E"] for p in pts), statistics.median(p["N"] for p in pts)
        tav = [math.hypot(p["E"] - me, p["N"] - mn) for p in pts]
        hatar = max(300.0, 6 * statistics.median(tav))
        tavoli = [p["psz"] for p, d in zip(pts, tav) if d > hatar]
        if tavoli:
            h.append(f"{len(tavoli)} pont messze esik a többitől (jelmagyarázat vagy rajzon kívüli jel?): " + ", ".join(tavoli[:10])
                     + " – ellenőrizd a térképen, és ha nem kell, töröld a listából.")
    db = {}
    for p in pts:
        db[p["psz"]] = db.get(p["psz"], 0) + 1
    dupl = [k for k, v in db.items() if v > 1]
    if dupl:
        h.append("Ismétlődő pontszám: " + ", ".join(dupl[:10]))
    if not z_ertelmes(pts):
        h.append("A rajzban nincs valódi tervmagasság (0 vagy egyetlen közös érték) – a kimenetben a magasság üresen marad.")
    return h


# --------------------------------------------------------------------------- kimenetek
FORMATUMOK = {
    "gnss": "GNSS-vezérlő: pont,Y,X,Z (fejléc nélkül)",
    "meres": "Mérési formátum: Point Name,E,N,Elev,Code",
    "tabla": "Táblázat fejléccel (tabulátor): Pontszám, EOV Y, EOV X, mBf, Pontkód",
    "pontosvesszo": "Pontosvesszős (Excel), tizedesvesszővel",
    "nevyx": "Név, Y, X (magasság nélkül)",
}


def z_ertelmes(pts):
    """Valódi tervmagasság van-e: legalább három különböző, nem nulla magasság. (A vonalláncok közös „elevation”
    értéke vagy a mindenütt 0 nem az.)"""
    return len({round(p["Z"], 3) for p in pts if abs(p["Z"]) > 1e-6}) >= 3


def csv_ir(pts, ut, formatum="gnss", tizedes=3):
    van_z = z_ertelmes(pts)
    z = lambda p: f"{p['Z']:.{tizedes}f}" if van_z else ""
    sorok = []
    if formatum == "meres":
        sorok.append("Point Name,E,N,Elev,Code")
        sorok += [f"{p['psz']},{p['E']:.{tizedes}f},{p['N']:.{tizedes}f},{z(p)},{p['kod']}" for p in pts]
    elif formatum == "tabla":
        sorok.append("Pontszám\tEOV Y\tEOV X\tmBf\tPontkód")
        sorok += [f"{p['psz']}\t{p['E']:.{tizedes}f}\t{p['N']:.{tizedes}f}\t{z(p)}\t{p['kod']}" for p in pts]
    elif formatum == "pontosvesszo":
        v = lambda x: f"{x:.{tizedes}f}".replace(".", ",")
        sorok.append("Pontszám;EOV Y;EOV X;mBf;Pontkód")
        sorok += [f"{p['psz']};{v(p['E'])};{v(p['N'])};{z(p).replace('.', ',')};{p['kod']}" for p in pts]
    elif formatum == "nevyx":
        sorok += [f"{p['psz']},\t{p['E']:.{tizedes}f},\t{p['N']:.{tizedes}f}," for p in pts]
    else:
        sorok += [f"{p['psz']},{p['E']:.{tizedes}f},{p['N']:.{tizedes}f}" + (f",{z(p)}" if van_z else "") for p in pts]
    kod = "utf-8-sig" if formatum in ("tabla", "pontosvesszo") else "utf-8"
    with open(ut, "w", encoding=kod, newline="") as f:
        f.write("\r\n".join(sorok) + "\r\n")


def scr_ir(pts, ut, meret=2.0):
    """CAD-ellenőrző szkript: a pontok visszarajzolása a tervre (PDMODE 34), a felhasználó mintája szerint."""
    with open(ut, "w", encoding="cp1250", errors="replace", newline="") as f:
        f.write(f"_PDMODE 34\r\n_PDSIZE {meret}\r\n")
        for p in pts:
            f.write(f"_POINT {p['E']:.3f},{p['N']:.3f},\r\n")


def xlsx_ir(pts, ut, cim=""):
    import openpyxl
    from openpyxl.styles import Font, PatternFill
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Kitűzendő pontok"
    if cim:
        ws.append([cim])
        ws["A1"].font = Font(bold=True, size=12)
        ws.append([])
    ws.append(["Pontszám", "EOV Y", "EOV X", "mBf", "Pontkód", "Réteg", "Forrás"])
    for c in ws[ws.max_row]:
        c.font = Font(bold=True)
        c.fill = PatternFill("solid", fgColor="E5E7EB")
    van_z = z_ertelmes(pts)
    for p in pts:
        ws.append([p["psz"], round(p["E"], 3), round(p["N"], 3), round(p["Z"], 3) if van_z and abs(p["Z"]) > 1e-6 else None, p["kod"],
                   p["reteg"], p["forras"]])
    for o, w in zip("ABCDEFG", (12, 14, 14, 10, 14, 30, 20)):
        ws.column_dimensions[o].width = w
    import sablonok as SB
    SB.xlsx_ment(wb, ut)                          # szerző/alkalmazásnév („openpyxl”) nélkül


def dxf_ir(pts, ut, meret=1.0):
    """Ellenőrző DXF: a kitűzendő pontok (POINT) és a pontszámok egy külön rétegen – a tervre rátölthető."""
    import ezdxf
    doc = ezdxf.new("R2010")
    doc.header["$PDMODE"], doc.header["$PDSIZE"] = 34, meret
    doc.layers.add("KITUZES_PONT", color=1)
    doc.layers.add("KITUZES_PSZ", color=3)
    msp = doc.modelspace()
    szinek = {"GAZ": 2, "ELEKTR": 1, "VIZ": 5, "CSAT": 34, "TAVK": 6, "TAVHO": 30}
    for p in pts:
        reteg = "KITUZES_PONT"
        if p.get("fajta"):                     # keresztező közmű / védőtávolság: közműfajtánként külön rétegen
            elotag = str(p.get("kod", "KOZMU")).split("_")[0]
            reteg = f"KITUZES_KOZMU_{elotag}"
            if reteg not in doc.layers:
                doc.layers.add(reteg, color=szinek.get(elotag, 7))
        msp.add_point((p["E"], p["N"], p["Z"]), dxfattribs={"layer": reteg})
        msp.add_text(str(p["psz"]), height=meret, dxfattribs={"layer": "KITUZES_PSZ" if reteg == "KITUZES_PONT" else reteg}
                     ).set_placement((p["E"] + meret * 0.6, p["N"] + meret * 0.4))
    import sablonok as SB
    SB.dxf_semleges(doc)                       # nincs „ezdxf” mentő/létrehozó jelölés
    doc.saveas(ut)


def keszit(rajz, ki_mappa, retegek_beall=None, formatum="gnss", kezdo=100, elotag="", rend="rajz", naplo=None, nev=None):
    """Egylépéses kitűzés-előkészítés (a parancssorhoz és a külső eszközfelülethez). retegek_beall None: a javasolt rétegek.
    Vissza: dict – fájlok, pontok száma, figyelmeztetések, a használt rétegek."""
    doc = megnyit(rajz, naplo)
    rt = retegek(doc)
    if retegek_beall is None:
        retegek_beall = {r: {"kod": alap_kod(r, a)} for r, a in rt.items() if javasolt(r, a)}
    elif isinstance(retegek_beall, (list, tuple)):
        hiany = [r for r in retegek_beall if r not in rt]
        if hiany:
            raise Hiba("Nincs ilyen réteg a rajzban: " + ", ".join(hiany[:8]))
        retegek_beall = {r: {"kod": alap_kod(r, rt[r])} for r in retegek_beall}
    pts = szamoz(sorrend(pontok(doc, retegek_beall), rend), kezdo, elotag)
    os.makedirs(ki_mappa, exist_ok=True)
    nev = nev or (Path(rajz).stem + "_kituzes")
    fajlok = {"csv": os.path.join(ki_mappa, nev + ("_koord_list.txt" if formatum == "tabla" else ".csv")),
              "xlsx": os.path.join(ki_mappa, nev + ".xlsx"), "scr": os.path.join(ki_mappa, nev + "_ellenorzes.scr"),
              "dxf": os.path.join(ki_mappa, nev + "_pontok.dxf")}
    csv_ir(pts, fajlok["csv"], formatum)
    xlsx_ir(pts, fajlok["xlsx"], Path(rajz).name)
    scr_ir(pts, fajlok["scr"])
    dxf_ir(pts, fajlok["dxf"])
    return {"fajlok": fajlok, "pontok": len(pts), "retegek": sorted(retegek_beall), "figyelmeztetesek": ellenoriz(pts),
            "minta": [{k: p[k] for k in ("psz", "E", "N", "Z", "kod", "reteg")} for p in pts[:10]]}
