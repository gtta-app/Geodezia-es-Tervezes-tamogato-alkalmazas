# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Georeferált fényképes dokumentáció: a fényképek EXIF GPS-adataiból EOV-helyzet, párosítás a legközelebbi
vonatkozási ponttal (koordinátajegyzék vagy DXF), és kimenet PDF-be, DOCX-be és DXF-be.

A telefon GPS-e 3–10 m pontos, ezért a párosítás csak javaslat: bizonytalan, ha a távolság 5 m-nél nagyobb, vagy ha a
második legközelebbi pont a legközelebbinek legfeljebb 1,5-szerese. Az EOV-átszámítás a geo_io.eov_wgs84 Newton-
iterációs inverze (kb. 1 m abszolút pontosság – fényképek helyéhez bőven elég)."""
import fnmatch, io, math, os, re, zipfile
from pathlib import Path
from xml.sax.saxutils import escape

os.environ.setdefault("EZDXF_DISABLE_C_EXT", "1")

import geo_io
import koordinata_olvaso as KO

KOZELI_SUGAR = 40.0                      # m – a térképkivágaton megjelenő pontok köre
IRANYOK = ["É", "ÉK", "K", "DK", "D", "DNy", "Ny", "ÉNy"]


# ------------------------------------------------------------------ koordináták
def wgs84_eov(lat, lon, Z=0.0):
    """WGS84 (szélesség°, hosszúság°) → EOV (Y, X) a geo_io.eov_wgs84 Newton-iterációs inverzével
    (numerikus Jacobi-mátrix). Az oda-vissza számítás eltérése 1 mm alatti."""
    y = 650000.0 + (lon - 19.04857) * 75400.0       # kezdőérték: közelítő lineáris vetület
    x = 200000.0 + (lat - 47.14439) * 111200.0
    d = 1.0
    for _ in range(30):
        f_lat, f_lon, _h = geo_io.eov_wgs84(y, x, Z)
        r1, r2 = f_lat - lat, f_lon - lon
        if abs(r1) < 1e-11 and abs(r2) < 1e-11:
            break
        a_lat, a_lon, _ = geo_io.eov_wgs84(y + d, x, Z)
        b_lat, b_lon, _ = geo_io.eov_wgs84(y, x + d, Z)
        j11, j12 = (a_lat - f_lat) / d, (b_lat - f_lat) / d      # ∂lat/∂Y, ∂lat/∂X
        j21, j22 = (a_lon - f_lon) / d, (b_lon - f_lon) / d      # ∂lon/∂Y, ∂lon/∂X
        det = j11 * j22 - j12 * j21
        if det == 0:
            break
        dy = (j22 * r1 - j12 * r2) / det
        dx = (-j21 * r1 + j11 * r2) / det
        y -= dy
        x -= dx
        if abs(dy) < 1e-5 and abs(dx) < 1e-5:
            break
    return y, x


# ------------------------------------------------------------------ EXIF
def _racio(v):
    """EXIF-racionális szám (IFDRational, (számláló, nevező) pár vagy szám) → float."""
    if v is None:
        return None
    if isinstance(v, (tuple, list)) and len(v) == 2 and all(isinstance(a, (int, float)) for a in v):
        return v[0] / v[1] if v[1] else None
    try:
        f = float(v)
    except (TypeError, ValueError, ZeroDivisionError):
        return None
    return None if math.isnan(f) else f


def _fok(v):
    """Fok-perc-másodperc hármas → tizedes fok."""
    if v is None:
        return None
    if isinstance(v, (tuple, list)) and len(v) == 3:
        r = [_racio(a) for a in v]
        if any(a is None for a in r):
            return None
        return r[0] + r[1] / 60 + r[2] / 3600
    return _racio(v)


def _szoveg(v):
    if isinstance(v, bytes):
        v = v.decode("ascii", "ignore")
    return str(v).strip("\x00 ").upper() if v is not None else ""


def exif_adatok(ut):
    """A fénykép EXIF-adatai. Vissza: {lat, lon, mag, irany, datum, orientacio, szel_px, mag_px} vagy None,
    ha nincs GPS-helyzet. irany: a felvétel iránya fokban (0 = észak), ha a kép tartalmazza; datum: „ÉÉÉÉ-HH-NN óó:pp:mm”."""
    from PIL import Image, ExifTags
    try:
        with Image.open(ut) as im:
            exif = im.getexif()
            meret = im.size
            gps = dict(exif.get_ifd(ExifTags.IFD.GPSInfo) or {})
            try:
                ex = dict(exif.get_ifd(ExifTags.IFD.Exif) or {})
            except Exception:
                ex = {}
    except Exception:
        return None
    lat, lon = _fok(gps.get(2)), _fok(gps.get(4))
    if lat is None or lon is None or (lat == 0 and lon == 0):
        return None
    if _szoveg(gps.get(1)).startswith("S"):
        lat = -lat
    if _szoveg(gps.get(3)).startswith("W"):
        lon = -lon
    mag = _racio(gps.get(6))
    ref = gps.get(5)
    if mag is not None and ref is not None:
        r = ref[0] if isinstance(ref, (bytes, bytearray)) and ref else ref
        if r in (1, "1", b"\x01"):
            mag = -mag
    irany = _racio(gps.get(17))
    if irany is not None:
        irany %= 360.0
    datum = ex.get(36867) or ex.get(36868) or exif.get(306)
    if isinstance(datum, bytes):
        datum = datum.decode("ascii", "ignore")
    datum = str(datum).strip("\x00 ") if datum else None
    m = re.match(r"^(\d{4})[:\-.](\d{2})[:\-.](\d{2})[ T](\d{2}):(\d{2}):(\d{2})", datum or "")
    if m:
        datum = f"{m[1]}-{m[2]}-{m[3]} {m[4]}:{m[5]}:{m[6]}"
    return {"lat": lat, "lon": lon, "mag": mag, "irany": irany, "datum": datum or None,
            "orientacio": int(exif.get(274) or 1), "szel_px": meret[0], "mag_px": meret[1]}


def irany_betu(irany):
    """Égtáj-jelölés a felvétel irányához (É, ÉK, K …)."""
    if irany is None:
        return ""
    return IRANYOK[int(((irany % 360) + 22.5) // 45) % 8]


# ------------------------------------------------------------------ vonatkozási pontok
_AZON = re.compile(r"^[A-Za-z0-9ÁÉÍÓÖŐÚÜŰáéíóöőúüű_./\-]{1,24}$")
_AZON_CIMKE = ("PSZ", "PONT", "PONTSZAM", "PONTSZÁM", "ID", "NEV", "NÉV", "NAME", "AZON", "SZAM", "SZÁM")


def pontok_olvas(ut, retegek=None, elvalaszto="auto", tizedes="auto"):
    """Vonatkozási pontok koordinátajegyzékből (pontszám, Y, X[, Z][, kód]) vagy DXF-ből (POINT és blokkbeszúrás).
    retegek: DXF-rétegszűrő minták (fnmatch, kis-nagybetű független), pl. ["*AKNA*", "OSZLOP"].
    Vissza: [{psz, y, x, z, kod}]."""
    ut = str(ut)
    if ut.lower().endswith(".dxf"):
        return _dxf_pontok(ut, retegek)
    sorok, _e, t = KO.tablazat(KO.szoveg_olvas(ut), elvalaszto, tizedes)
    ki = []
    for s in sorok:
        if len(s) < 3 or s[0].startswith(("#", "//")):
            continue
        try:
            y, x = KO.szam(s[1], t), KO.szam(s[2], t)
        except ValueError:
            continue                                          # fejléc vagy hibás sor
        z, kod = None, ""
        if len(s) > 3:
            try:
                z = KO.szam(s[3], t)
                kod = " ".join(s[4:])
            except ValueError:
                kod = " ".join(s[3:])
        if y < x:                                             # EOV-ban Y > X: felcserélt oszlopok
            y, x = x, y
        ki.append({"psz": s[0], "y": y, "x": x, "z": z, "kod": kod})
    return ki


def _reteg_jo(reteg, retegek):
    if not retegek:
        return True
    return any(fnmatch.fnmatch(reteg.upper(), m.upper()) for m in retegek)


def _dxf_pontok(ut, retegek):
    import ezdxf
    doc = ezdxf.readfile(ut)
    ki, db = [], {}
    for e in doc.modelspace():
        tip = e.dxftype()
        if tip not in ("POINT", "INSERT") or not _reteg_jo(e.dxf.layer, retegek):
            continue
        if tip == "POINT":
            p = e.dxf.location
            db["POINT"] = db.get("POINT", 0) + 1
            ki.append({"psz": f"pont_{db['POINT']}", "y": p[0], "x": p[1], "z": p[2], "kod": e.dxf.layer})
            continue
        p = e.dxf.insert
        nev = None
        attr = [(a.dxf.tag.upper(), a.dxf.text.strip()) for a in getattr(e, "attribs", [])]
        for tag, sz in sorted(attr, key=lambda a: a[0] not in _AZON_CIMKE):
            if sz and _AZON.match(sz) and re.search(r"\d", sz):
                nev = sz
                break
        if nev is None:
            db[e.dxf.name] = db.get(e.dxf.name, 0) + 1
            nev = f"{e.dxf.name}_{db[e.dxf.name]}"
        ki.append({"psz": nev, "y": p[0], "x": p[1], "z": p[2], "kod": e.dxf.name})
    return ki


# ------------------------------------------------------------------ párosítás
def parosit(fotok, pontok, max_tav=15.0):
    """Minden fényképhez a legközelebbi vonatkozási pont max_tav méteren belül (a fotó dict-jét kiegészíti:
    pont, tav, bizonytalan). Bizonytalan: távolság > 5 m, vagy a második legközelebbi ≤ 1,5 × a legközelebbi."""
    for f in fotok:
        f["pont"], f["tav"], f["bizonytalan"] = None, None, False
        if f.get("y") is None or not pontok:
            continue
        tav = sorted((math.hypot(p["y"] - f["y"], p["x"] - f["x"]), i) for i, p in enumerate(pontok))
        d1, i1 = tav[0]
        if d1 > max_tav:
            continue
        f["pont"], f["tav"] = pontok[i1]["psz"], d1
        f["bizonytalan"] = d1 > 5.0 or (len(tav) > 1 and tav[1][0] <= 1.5 * d1)
    return fotok


# ------------------------------------------------------------------ feldolgozás
def feldolgoz(kepek, pontok_ut=None, max_tav=15.0, naplo=None, retegek=None):
    """Fényképek beolvasása, EOV-helyzet, párosítás. Vissza: {elemek, gps_nelkul, figyelmeztetesek, pontok}.
    elemek: időrendben, kulcsok: sorszam, ut, nev, lat, lon, y, x, irany, datum, pont, tav, bizonytalan, kozeli."""
    naplo = naplo or (lambda *_: None)
    elemek, nelkul, figy = [], [], []
    for k in kepek:
        a = exif_adatok(k)
        if a is None:
            nelkul.append(Path(k).name)
            naplo(f"{Path(k).name}: nincs GPS-helyzet a képben")
            continue
        y, x = wgs84_eov(a["lat"], a["lon"])
        elemek.append({"ut": str(k), "nev": Path(k).name, "lat": a["lat"], "lon": a["lon"], "y": y, "x": x,
                       "irany": a["irany"], "datum": a["datum"], "orientacio": a["orientacio"],
                       "pont": None, "tav": None, "bizonytalan": False, "kozeli": []})
    elemek.sort(key=lambda e: (e["datum"] is None, e["datum"] or "", e["nev"].lower()))
    for i, e in enumerate(elemek, 1):
        e["sorszam"] = i
    pontok = []
    if pontok_ut:
        try:
            pontok = pontok_olvas(pontok_ut, retegek)
        except Exception as h:
            figy.append(f"A vonatkozási pontok nem olvashatók: {h}")
        if not pontok and not figy:
            figy.append("A vonatkozási pontok fájljában nincs pont.")
        naplo(f"{len(pontok)} vonatkozási pont beolvasva")
    parosit(elemek, pontok, max_tav)
    for e in elemek:
        e["kozeli"] = [(p["psz"], p["y"], p["x"]) for p in pontok
                       if math.hypot(p["y"] - e["y"], p["x"] - e["x"]) <= KOZELI_SUGAR]
        if pontok and e["pont"] is None:
            figy.append(f"{e['nev']}: nincs vonatkozási pont {_szam(max_tav, 0)} m-en belül")
        elif e["bizonytalan"]:
            figy.append(f"{e['nev']}: bizonytalan párosítás ({e['pont']}, {_szam(e['tav'], 1)} m) – ellenőrizze")
    if nelkul:
        figy.append(f"{len(nelkul)} képben nincs GPS-helyzet: {', '.join(nelkul)}")
    nincs_irany = [e["nev"] for e in elemek if e["irany"] is None]
    if nincs_irany:
        figy.append(f"{len(nincs_irany)} képben nincs felvételi irány")
    naplo(f"{len(elemek)} georeferált kép, {len(nelkul)} GPS nélkül")
    return {"elemek": elemek, "gps_nelkul": nelkul, "figyelmeztetesek": figy, "pontok": pontok}


# ------------------------------------------------------------------ közös segédek
def _szam(v, tized=2):
    if v is None:
        return "–"
    return f"{v:,.{tized}f}".replace(",", " ").replace(".", ",")


def felirat_sorok(e):
    """A kép alatti adatsorok (PDF és DOCX közös)."""
    sorok = [f"{e.get('sorszam', '')}. kép – {e['nev']}"]
    if e.get("pont"):
        s = f"Vonatkozási pont: {e['pont']} ({_szam(e['tav'], 1)} m)"
        if e.get("bizonytalan"):
            s += " – bizonytalan párosítás"
        sorok.append(s)
    else:
        sorok.append("Vonatkozási pont: –")
    sorok.append(f"EOV Y: {_szam(e['y'])} m   X: {_szam(e['x'])} m")
    if e.get("irany") is not None:
        sorok.append(f"Felvételi irány: {e['irany']:.0f}° ({irany_betu(e['irany'])})")
    else:
        sorok.append("Felvételi irány: nincs adat")
    sorok.append(f"Készült: {e.get('datum') or 'nincs adat'}")
    return sorok


def kep_jpeg(ut, max_px=1600, minoseg=85):
    """A fénykép újrakódolva: RGB JPEG, EXIF-tájolás szerint elforgatva, a hosszabbik oldal legfeljebb max_px.
    Vissza: (bájtok, szélesség px, magasság px)."""
    from PIL import Image, ImageOps
    with Image.open(ut) as im:
        im = ImageOps.exif_transpose(im)
        im = im.convert("RGB")
        im.thumbnail((max_px, max_px))
        b = io.BytesIO()
        im.save(b, "JPEG", quality=minoseg)
        return b.getvalue(), im.size[0], im.size[1]


# ------------------------------------------------------------------ PDF
def _terkep(lap, e, x0, y0, meret):
    """Kis térképkivágat: a környező pontok, a fénykép helye iránynyíllal, méretarányvonal."""
    k = meret / (2 * KOZELI_SUGAR)                                # mm / m
    cx, cy = x0 + meret / 2, y0 + meret / 2
    lap.teglalap(x0, y0, meret, meret, vastag=0.3, szin=(0.3, 0.3, 0.3), kitolt=(0.97, 0.97, 0.97))
    lap.vag(x0, y0, meret, meret)
    for psz, py, px in e.get("kozeli") or []:
        u, v = cx + (py - e["y"]) * k, cy + (px - e["x"]) * k
        if psz == e.get("pont"):
            lap.vonal([(cx, cy), (u, v)], vastag=0.2, szin=(0.2, 0.4, 0.8), szaggatas=[1, 0.8])
        lap.kor(u, v, 0.8, vastag=0.25, szin=(0.1, 0.1, 0.1),
                kitolt=(0.2, 0.4, 0.8) if psz == e.get("pont") else (1, 1, 1))
        lap.szoveg(u + 1.2, v + 0.6, psz, meret=6)
    lap.kor(cx, cy, 1.1, vastag=0.2, szin=(0.7, 0, 0), kitolt=(0.85, 0.1, 0.1))
    if e.get("irany") is not None:
        a = math.radians(e["irany"])
        h = 9.0
        vx, vy = cx + h * math.sin(a), cy + h * math.cos(a)
        lap.vonal([(cx, cy), (vx, vy)], vastag=0.4, szin=(0.7, 0, 0))
        for d in (150, -150):
            b = a + math.radians(d)
            lap.vonal([(vx, vy), (vx + 2.2 * math.sin(b), vy + 2.2 * math.cos(b))], vastag=0.4, szin=(0.7, 0, 0))
    lap.vissza()
    hossz = 20.0 * k                                              # 20 m-es méretarányvonal
    lap.vonal([(x0 + 3, y0 + 3), (x0 + 3 + hossz, y0 + 3)], vastag=0.5)
    for xx in (x0 + 3, x0 + 3 + hossz):
        lap.vonal([(xx, y0 + 2.2), (xx, y0 + 3.8)], vastag=0.3)
    lap.szoveg(x0 + 3 + hossz / 2, y0 + 4.6, "20 m", meret=6, igazit="kozep")
    lap.vonal([(x0 + meret - 4, y0 + meret - 9), (x0 + meret - 4, y0 + meret - 4)], vastag=0.4)
    lap.vonal([(x0 + meret - 5.2, y0 + meret - 6), (x0 + meret - 4, y0 + meret - 4),
               (x0 + meret - 2.8, y0 + meret - 6)], vastag=0.4)
    lap.szoveg(x0 + meret - 4, y0 + meret - 12, "É", meret=7, igazit="kozep", felkover=True)


def pdf_ment(elemek, ut, cim="Fényképes melléklet", projekt="", kepek_laponkent=2):
    """Fényképes melléklet PDF-ben (A4, laponként 1 vagy 2 kép, adatsorok és térképkivágat)."""
    from eing import pdf_iro
    pdf = pdf_iro.Pdf(cim=cim)
    n = max(1, min(2, int(kepek_laponkent)))
    csoportok = [elemek[i:i + n] for i in range(0, len(elemek), n)] or [[]]
    for li, csop in enumerate(csoportok, 1):
        lap = pdf.lap(210, 297)
        lap.szoveg(15, 285, cim, meret=12, felkover=True)
        if projekt:
            lap.szoveg(195, 285, projekt, meret=9, igazit="jobb")
        lap.vonal([(15, 282), (195, 282)], vastag=0.3)
        lap.szoveg(105, 8, f"{li} / {len(csoportok)}. oldal", meret=8, igazit="kozep")
        if not csop:
            lap.szoveg(15, 270, "Nincs georeferált fénykép.", meret=10)
        hely = 260.0 / n
        for si, e in enumerate(csop):
            fent = 277 - si * hely
            kep_w, kep_h = (115.0, 92.0) if n == 2 else (180.0, 150.0)
            adat, pw, ph = kep_jpeg(e["ut"])
            ar = min(kep_w / pw, kep_h / ph)
            w, h = pw * ar, ph * ar
            lap.kep(15, fent - h, w, h, adat, pw, ph)
            lap.teglalap(15, fent - h, w, h, vastag=0.2, szin=(0.5, 0.5, 0.5))
            yy = fent - h - 5
            for i, s in enumerate(felirat_sorok(e)):
                lap.szoveg(15, yy - i * 4.4, s, meret=9 if i == 0 else 8.5, felkover=i == 0,
                           szin=(0.75, 0.2, 0) if "bizonytalan" in s else (0, 0, 0))
            if n == 2:
                lap.szoveg(138, fent - 3, "Helyszínrajz", meret=8, felkover=True)
                _terkep(lap, e, 138, fent - 63, 57)
            else:
                _terkep(lap, e, 138, yy - 4 * 4.4 - 62, 57)
    pdf.ment(str(ut))
    return str(ut)


# ------------------------------------------------------------------ DOCX
_NS = {
    "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    "wp": "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing",
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "pic": "http://schemas.openxmlformats.org/drawingml/2006/picture",
}
EMU_CM = 360000


def _bekezdes(szoveg, felkover=False, meret=None, kozep=False):
    rpr = ("<w:b/>" if felkover else "") + (f'<w:sz w:val="{meret}"/>' if meret else "")
    ppr = '<w:pPr><w:jc w:val="center"/></w:pPr>' if kozep else ""
    return (f"<w:p>{ppr}<w:r>{f'<w:rPr>{rpr}</w:rPr>' if rpr else ''}"
            f'<w:t xml:space="preserve">{escape(szoveg)}</w:t></w:r></w:p>')


def _rajz(n, rid, cx, cy):
    return (f'<w:p><w:pPr><w:jc w:val="center"/></w:pPr><w:r><w:drawing>'
            f'<wp:inline distT="0" distB="0" distL="0" distR="0"><wp:extent cx="{cx}" cy="{cy}"/>'
            f'<wp:docPr id="{n}" name="Kép {n}"/><wp:cNvGraphicFramePr><a:graphicFrameLocks noChangeAspect="1"/>'
            f'</wp:cNvGraphicFramePr><a:graphic><a:graphicData uri="{_NS["pic"]}"><pic:pic>'
            f'<pic:nvPicPr><pic:cNvPr id="{n}" name="image{n}.jpeg"/><pic:cNvPicPr/></pic:nvPicPr>'
            f'<pic:blipFill><a:blip r:embed="{rid}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
            f'<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
            f'<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic></a:graphicData></a:graphic>'
            f'</wp:inline></w:drawing></w:r></w:p>')


def docx_ment(elemek, ut, cim="Fényképes melléklet", projekt="", szel_cm=15.0):
    """Fényképes melléklet DOCX-ben (kézzel összeállított, minimális szerkezet): képenként egy beágyazott kép
    szel_cm szélességben és alatta az adatsorok. Program- vagy készítőjelölés nincs a fájlban."""
    test = [_bekezdes(cim, felkover=True, meret=32)]
    if projekt:
        test.append(_bekezdes(projekt, meret=22))
    kapcs, media = [], []
    for n, e in enumerate(elemek, 1):
        adat, pw, ph = kep_jpeg(e["ut"])
        cx = int(szel_cm * EMU_CM)
        cy = int(cx * ph / pw)
        if cy > 20 * EMU_CM:                                  # nagyon álló kép: legfeljebb 20 cm magas
            cx, cy = int(cx * 20 * EMU_CM / cy), 20 * EMU_CM
        rid = f"rIdKep{n}"
        media.append((f"word/media/image{n}.jpeg", adat))
        kapcs.append(f'<Relationship Id="{rid}" Type="{_NS["r"]}/image" Target="media/image{n}.jpeg"/>')
        test.append(_rajz(n, rid, cx, cy))
        sorok = felirat_sorok(e)
        futamok = [f'<w:r><w:rPr><w:b/></w:rPr><w:t xml:space="preserve">{escape(sorok[0])}</w:t></w:r>']
        for s in sorok[1:]:
            szin = '<w:rPr><w:color w:val="B03000"/></w:rPr>' if "bizonytalan" in s else ""
            futamok.append(f'<w:r>{szin}<w:br/><w:t xml:space="preserve">{escape(s)}</w:t></w:r>')
        test.append('<w:p><w:pPr><w:spacing w:after="360"/></w:pPr>' + "".join(futamok) + "</w:p>")
    if not elemek:
        test.append(_bekezdes("Nincs georeferált fénykép."))
    nsz = " ".join(f'xmlns:{k}="{v}"' for k, v in _NS.items())
    dokumentum = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<w:document {nsz}><w:body>'
                  + "".join(test)
                  + '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1134" w:right="1134" '
                    'w:bottom="1134" w:left="1134" w:header="567" w:footer="567" w:gutter="0"/></w:sectPr>'
                    "</w:body></w:document>")
    tipusok = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
               '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
               '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
               '<Default Extension="xml" ContentType="application/xml"/>'
               '<Default Extension="jpeg" ContentType="image/jpeg"/>'
               '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-'
               'officedocument.wordprocessingml.document.main+xml"/></Types>')
    gyoker = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
              '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
              f'<Relationship Id="rId1" Type="{_NS["r"]}/officeDocument" Target="word/document.xml"/>'
              '</Relationships>')
    dok_kapcs = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
                 '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                 + "".join(kapcs) + "</Relationships>")
    with zipfile.ZipFile(str(ut), "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", tipusok)
        z.writestr("_rels/.rels", gyoker)
        z.writestr("word/document.xml", dokumentum)
        z.writestr("word/_rels/document.xml.rels", dok_kapcs)
        for nev, adat in media:
            z.writestr(nev, adat, compress_type=zipfile.ZIP_STORED)
    return str(ut)


# ------------------------------------------------------------------ DXF
def _foto_blokk(doc):
    if "FOTO" in doc.blocks:
        return
    b = doc.blocks.new("FOTO")
    # fényképezőgép-jel, a lencse a +x irányba néz (a beszúrás forgatása adja a felvételi irányt)
    b.add_lwpolyline([(-0.75, -0.5), (0.75, -0.5), (0.75, 0.5), (-0.75, 0.5)], close=True, dxfattribs={"layer": "0"})
    b.add_circle((0, 0), 0.32, dxfattribs={"layer": "0"})
    b.add_lwpolyline([(0.75, -0.25), (1.0, -0.25), (1.0, 0.25), (0.75, 0.25)], close=True,
                     dxfattribs={"layer": "0"})
    b.add_lwpolyline([(-0.5, 0.5), (-0.5, 0.7), (-0.1, 0.7), (-0.1, 0.5)], dxfattribs={"layer": "0"})


def dxf_ment(elemek, ut, forras_dxf=None, szoveg_mag=1.0):
    """A fényképek helye DXF-ben: FOTO blokk a FOTO rétegen (a felvételi irány szerint forgatva; 0° = észak),
    sorszám + fájlnév szöveg a FOTO_FELIRAT rétegen. forras_dxf esetén annak másolatába kerül."""
    import ezdxf
    from sablonok import dxf_semleges
    doc = ezdxf.readfile(str(forras_dxf)) if forras_dxf else ezdxf.new("R2010")
    for nev, szin in (("FOTO", 6), ("FOTO_FELIRAT", 6)):
        if nev not in doc.layers:
            doc.layers.add(nev, color=szin)
    _foto_blokk(doc)
    msp = doc.modelspace()
    for e in elemek:
        if e.get("y") is None:
            continue
        forg = (90.0 - e["irany"]) % 360.0 if e.get("irany") is not None else 0.0
        msp.add_blockref("FOTO", (e["y"], e["x"]), dxfattribs={"layer": "FOTO", "rotation": forg})
        msp.add_text(f"{e.get('sorszam', '')}. {e['nev']}", height=szoveg_mag,
                     dxfattribs={"layer": "FOTO_FELIRAT", "insert": (e["y"] + 1.3, e["x"] + 1.0)})
    dxf_semleges(doc)
    doc.saveas(str(ut))
    return str(ut)
