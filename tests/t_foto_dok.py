# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Georeferált fényképes dokumentáció: EXIF GPS, EOV-inverz, párosítás, PDF / DOCX / DXF kimenet."""
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import os, sys, tempfile, zipfile
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, PROJ)
os.environ.setdefault("EZDXF_DISABLE_C_EXT", "1")
TMP = Path(tempfile.mkdtemp(prefix="t_foto_"))
import xml.etree.ElementTree as ET
from PIL import Image, ExifTags
from PIL.TiffImagePlugin import IFDRational
import geo_io
import foto_dok as F

hibak = []


def ell(felt, szoveg):
    print(("ok   " if felt else "HIBA ") + szoveg)
    if not felt:
        hibak.append(szoveg)


# ---- EOV → WGS84 → EOV oda-vissza
maxd = 0.0
for y, x in ((650000.0, 240000.0), (450123.456, 90321.789), (925000.0, 330000.0), (580000.5, 120000.25)):
    lat, lon, _h = geo_io.eov_wgs84(y, x)
    y2, x2 = F.wgs84_eov(lat, lon)
    maxd = max(maxd, abs(y2 - y), abs(x2 - x))
ell(maxd < 0.001, f"oda-vissza eltérés < 1 mm ({maxd * 1000:.4f} mm)")


# ---- tesztképek EXIF GPS-szel
def dms(v):
    d = int(v); m = int((v - d) * 60); s = (v - d - m / 60) * 3600
    return (IFDRational(d, 1), IFDRational(m, 1), IFDRational(round(s * 1e6), 1000000))


def kep(nev, y=None, x=None, irany=None, datum=None, orient=None, meret=(400, 300), szin=(200, 120, 40)):
    im = Image.new("RGB", meret, szin)
    exif = Image.Exif()
    if orient:
        exif[274] = orient
    if datum:
        exif[ExifTags.IFD.Exif] = {36867: datum}
    if y is not None:
        lat, lon, _h = geo_io.eov_wgs84(y, x)
        g = {1: "N", 2: dms(lat), 3: "E", 4: dms(lon), 5: b"\x00", 6: IFDRational(15250, 100)}
        if irany is not None:
            g[16], g[17] = "T", IFDRational(round(irany * 100), 100)
        exif[ExifTags.IFD.GPSInfo] = g
    ut = TMP / nev
    im.save(ut, "JPEG", exif=exif.tobytes(), quality=90)
    return ut


P = {"P1": (650000.0, 240000.0), "P2": (650030.0, 240000.0), "P3": (650000.0, 240020.0), "P4": (650100.0, 240100.0)}
k1 = kep("IMG_0001.jpg", 650001.0, 240001.0, irany=45.0, datum="2026:05:01 10:05:00", orient=6)
k2 = kep("IMG_0002.jpg", 650036.0, 240000.0, datum="2026:05:01 10:09:00")
k3 = kep("IMG_0003.jpg", 650000.0, 240010.0, irany=270.0, datum="2026:05:01 10:01:00", szin=(40, 90, 200))
k4 = kep("IMG_0004.jpg", datum="2026:05:01 10:20:00")                  # GPS nélkül

a = F.exif_adatok(k1)
ell(a is not None and a["irany"] == 45.0 and a["datum"] == "2026-05-01 10:05:00" and a["orientacio"] == 6,
    f"EXIF: irány, dátum, tájolás ({a and (a['irany'], a['datum'], a['orientacio'])})")
ell(a is not None and abs(a["mag"] - 152.5) < 1e-6, "EXIF: magasság")
ell(F.exif_adatok(k4) is None, "GPS nélküli kép: None")
ell(F.irany_betu(45) == "ÉK" and F.irany_betu(270) == "Ny" and F.irany_betu(359) == "É", "égtáj-betű")

# ---- vonatkozási pontok: koordinátajegyzék (tizedesvessző, pontosvessző)
jegyz = TMP / "pontok.csv"
jegyz.write_text("Pont;Y;X;Z;Kód\n" + "".join(f"{k};{y:.3f};{x:.3f};120,5;akna\n".replace(".", ",")
                                              for k, (y, x) in P.items()), encoding="utf-8")
pp = F.pontok_olvas(jegyz)
ell(len(pp) == 4 and pp[0]["psz"] == "P1" and abs(pp[1]["y"] - 650030) < 1e-6 and pp[0]["z"] == 120.5
    and pp[0]["kod"] == "akna", f"koordinátajegyzék: {len(pp)} pont")

# ---- feldolgozás és párosítás
naplo = []
r = F.feldolgoz([k1, k2, k3, k4], jegyz, naplo=naplo.append)
el = r["elemek"]
ell([e["nev"] for e in el] == ["IMG_0003.jpg", "IMG_0001.jpg", "IMG_0002.jpg"], "időrend")
ell(r["gps_nelkul"] == ["IMG_0004.jpg"], "GPS nélküli kép listázva")
e1 = el[1]
ell(abs(e1["y"] - 650001) < 0.01 and abs(e1["x"] - 240001) < 0.01, f"EOV-helyzet a GPS-ből ({e1['y']:.3f}, {e1['x']:.3f})")
ell(e1["pont"] == "P1" and abs(e1["tav"] - 2 ** 0.5) < 0.01 and not e1["bizonytalan"], "párosítás: P1, biztos")
e2 = el[2]
ell(e2["pont"] == "P2" and e2["bizonytalan"], "6 m-es távolság: bizonytalan")
e3 = el[0]
ell(e3["pont"] in ("P1", "P3") and e3["bizonytalan"], "két egyforma közeli pont: bizonytalan")
ell(any("bizonytalan" in f for f in r["figyelmeztetesek"]) and any("GPS" in f for f in r["figyelmeztetesek"]),
    "figyelmeztetések")
ell(len(e1["kozeli"]) == 3, f"térképkivágat pontjai 40 m-en belül ({len(e1['kozeli'])})")
ell(F.parosit([{"y": 651000.0, "x": 240000.0}], pp)[0]["pont"] is None, "max_tav-on kívül nincs párosítás")
jp, jw, jh = F.kep_jpeg(k1)
ell(jp[:2] == b"\xff\xd8" and (jw, jh) == (300, 400), f"újrakódolás EXIF-tájolással ({jw}×{jh})")

# ---- PDF
from pypdf import PdfReader
pdf = TMP / "melleklet.pdf"
F.pdf_ment(el, pdf, projekt="Teszt munka 01/2026")
ell(pdf.read_bytes()[:4] == b"%PDF", "PDF fejléc")
rd = PdfReader(str(pdf))
ell(len(rd.pages) == 2, f"PDF: 2 oldal ({len(rd.pages)})")
xo = rd.pages[0]["/Resources"]["/XObject"]
kepdb = sum(1 for k in xo if xo[k].get_object()["/Subtype"] == "/Image")
ell(kepdb == 2 and xo[list(xo)[0]].get_object()["/Filter"] == "/DCTDecode", f"PDF: 2 JPEG-képobjektum az 1. oldalon ({kepdb})")
szov = rd.pages[0].extract_text()
ell("1. kép" in szov and "IMG_0003.jpg" in szov and "1 / 2. oldal" in szov, "PDF: adatsorok, oldalszám")
F.pdf_ment(el, TMP / "egy.pdf", kepek_laponkent=1)
ell(len(PdfReader(str(TMP / "egy.pdf")).pages) == 3, "PDF: laponként egy kép")

# ---- DOCX
docx = TMP / "melleklet.docx"
F.docx_ment(el[:2], docx, projekt="Teszt")
with zipfile.ZipFile(docx) as z:
    nevek = z.namelist()
    jo = True
    for n in nevek:
        if n.endswith((".xml", ".rels")):
            try:
                ET.fromstring(z.read(n))
            except ET.ParseError as h:
                jo = False
                print("   ", n, h)
    ell(jo and {"[Content_Types].xml", "_rels/.rels", "word/document.xml", "word/_rels/document.xml.rels"} <= set(nevek),
        "DOCX: minden XML-rész értelmezhető")
    dok = z.read("word/document.xml").decode("utf-8")
    kapcs = ET.fromstring(z.read("word/_rels/document.xml.rels"))
    rids = {k.get("Id"): k.get("Target") for k in kapcs}
    fa = ET.fromstring(dok)
    A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
    R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
    blipek = [b.get(R + "embed") for b in fa.iter(A + "blip")]
    rajzok = list(fa.iter("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}drawing"))
    ell(len(rajzok) == 2 and all(b in rids and "word/" + rids[b] in nevek for b in blipek),
        "DOCX: 2 kép, a kapcsolat-azonosítók egyeznek")
    ell(z.read("word/media/image1.jpeg")[:2] == b"\xff\xd8", "DOCX: JPEG a media mappában")
    ext = next(fa.iter("{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}extent"))
    ell(ext.get("cx") == "5400000", "DOCX: 15 cm széles kép")
    ell("IMG_0001.jpg" in dok and "bizonytalan" in dok, "DOCX: adatsorok")
    ell(not any(n.startswith("docProps/app") for n in nevek), "DOCX: nincs alkalmazás-metaadat")

# ---- DXF
import ezdxf
dxf = TMP / "fotok.dxf"
F.dxf_ment(el, dxf)
d = ezdxf.readfile(str(dxf))
ins = [i for i in d.modelspace().query("INSERT") if i.dxf.name == "FOTO"]
ell(len(ins) == 3 and all(i.dxf.layer == "FOTO" for i in ins), f"DXF: 3 FOTO blokk a FOTO rétegen ({len(ins)})")
forg = {round(i.dxf.insert[0]): i.dxf.rotation for i in ins}
ell(abs(forg[650001] - 45.0) < 1e-6 and abs(forg[650000] - 180.0) < 1e-6, f"DXF: forgatás az irány szerint ({forg})")
ell(len(d.modelspace().query('TEXT[layer=="FOTO_FELIRAT"]')) == 3, "DXF: feliratok")
ell("ezdxf" not in str(d.header.get("$LASTSAVEDBY", "")).lower(), "DXF: semleges mentés")
# forrás-DXF másolatába, és vonatkozási pontok DXF-ből (blokk attribútummal, POINT, rétegszűrő)
src = ezdxf.new("R2010")
blk = src.blocks.new("AKNA")
blk.add_circle((0, 0), 0.5)
blk.add_attdef("PSZ", (0, 0))
m = src.modelspace()
src.layers.add("AKNA")
src.layers.add("EGYEB")
for k, (y, x) in P.items():
    b = m.add_blockref("AKNA", (y, x), dxfattribs={"layer": "AKNA"})
    b.add_attrib("PSZ", k, (y, x))
m.add_blockref("AKNA", (650200.0, 240200.0), dxfattribs={"layer": "AKNA"})
m.add_point((650300.0, 240300.0), dxfattribs={"layer": "EGYEB"})
src.saveas(TMP / "forras.dxf")
dp = F.pontok_olvas(TMP / "forras.dxf")
ell(len(dp) == 6 and {"P1", "P2", "P3", "P4", "AKNA_1", "pont_1"} == {p["psz"] for p in dp}, f"DXF-pontok ({[p['psz'] for p in dp]})")
ell(len(F.pontok_olvas(TMP / "forras.dxf", retegek=["ak*"])) == 5, "DXF rétegszűrő")
F.dxf_ment(el, TMP / "masolat.dxf", forras_dxf=TMP / "forras.dxf")
d2 = ezdxf.readfile(str(TMP / "masolat.dxf"))
ell(len(d2.modelspace().query("INSERT")) == 5 + 3 and (TMP / "forras.dxf").exists(), "DXF: a forrás másolatába")
r2 = F.feldolgoz([k1], TMP / "forras.dxf")
ell(r2["elemek"][0]["pont"] == "P1", "párosítás DXF-pontokkal")
print("HIBÁS LÉPÉSEK:", ", ".join(hibak) if hibak else "nincs")
