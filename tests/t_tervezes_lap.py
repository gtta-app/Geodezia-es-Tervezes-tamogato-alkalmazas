# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""A „Tervezés” modul felülete a valódi alkalmazásablakban: műszaki leírás, hrsz-érintettség, tervlapok és
fotódokumentáció végigfuttatása (a fájlválasztók helyett megadott utakkal); a modul a kezdőlapon is megjelenik."""
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import os, sys, tempfile, time, zipfile
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, PROJ)
os.environ.setdefault("EZDXF_DISABLE_C_EXT", "1")
TMP = Path(tempfile.mkdtemp(prefix="t_tervlap_ui_"))
os.environ["BEMERES_ALLAPOT"] = str(TMP / "allapot.json")
os.environ["BEMERES_MODULOK"] = str(TMP / "modulok.json")
import ezdxf
from PIL import Image, ExifTags
from PIL.TiffImagePlugin import IFDRational
from tkinter import filedialog, messagebox
import geo_io

hibak = []


def ell(felt, szoveg):
    print(("ok   " if felt else "HIBA ") + szoveg)
    if not felt:
        hibak.append(szoveg)


messagebox.showinfo = messagebox.showwarning = messagebox.showerror = lambda *a, **k: None
messagebox.askyesno = lambda *a, **k: False
VALASZ = {}
filedialog.asksaveasfilename = lambda **k: VALASZ.pop("ment")
filedialog.askopenfilenames = lambda **k: VALASZ.pop("kepek")

# ---- próbarajz: 3 telek, hrsz, nyomvonal (légkábel), oszlopok, közút
Y0, X0 = 650000.0, 240000.0
doc = ezdxf.new("R2010")
doc.blocks.new("OSZLOP").add_circle((0, 0), 0.4)
m = doc.modelspace()
for i in range(4):
    m.add_line((Y0 + 40 * i, X0 - 30), (Y0 + 40 * i, X0 + 30), dxfattribs={"layer": "Telekhatar"})
m.add_line((Y0, X0 - 30), (Y0 + 120, X0 - 30), dxfattribs={"layer": "Telekhatar"})
m.add_line((Y0, X0 + 30), (Y0 + 120, X0 + 30), dxfattribs={"layer": "Telekhatar"})
for i, h in enumerate(("101", "102", "103")):
    m.add_text(h, dxfattribs={"layer": "Hrsz", "height": 1.5, "insert": (Y0 + 40 * i + 18, X0 + 10)})
m.add_lwpolyline([(Y0 + 5, X0), (Y0 + 115, X0)], dxfattribs={"layer": "Terv_legkabel"})
for i in range(3):
    m.add_blockref("OSZLOP", (Y0 + 5 + 50 * i, X0), dxfattribs={"layer": "oszlop_terv"})
m.add_line((Y0 + 60, X0 - 40), (Y0 + 60, X0 + 40), dxfattribs={"layer": "KOZUT_tengely"})
rajz = TMP / "terv.dxf"
doc.saveas(rajz)

import bemeres_app as BA
app = BA.App()


def pump(s=0.2):
    t0 = time.time()
    while time.time() - t0 < s:
        app.update()
        time.sleep(0.02)


def var_ra(lap, max_s=120):
    t0 = time.time()
    while (lap.dolgozik or time.time() - t0 < 0.3) and time.time() - t0 < max_s:
        app.update()
        time.sleep(0.03)


ell(app.folap.lapok[9]["cim"] == "Tervezés" and app.folap.lathato(9), "a Tervezés modul a kezdőlapon")
ell(app.folap.lapok[10]["cim"] == "Fotódokumentáció" and app.folap.lathato(10), "a Fotódokumentáció külön modul")
ell([app.tervezes.nb.tab(i, "text") for i in app.tervezes.nb.tabs()] == ["Műszaki leírás", "Hrsz-érintettség", "Tervlapok (papírtér)",
                                                                        "Nyomtatási nézet"],
    "a Tervezés fülei (a fotó már nem itt)")
app.folap.select(9)
pump(0.3)
L = app.tervezes

# ---- műszaki leírás
L.ml_rajz.set(str(rajz))
L.ml_profil["legkabel"].set("Terv_*")
L.ml_mezok["projekt"].set("Próba hálózat")
L.ml_mezok["telepules"].set("Próbafalva")
VALASZ["ment"] = str(TMP / "leiras.docx")
L.ml_keszit()                      # előbb kinyer, majd készít
var_ra(L)
var_ra(L)
ell((TMP / "leiras.docx").exists(), "műszaki leírás elkészült")
import sablonok as SB
szoveg = " ".join(SB.docx_bekezdesek(TMP / "leiras.docx")) if (TMP / "leiras.docx").exists() else ""
ell("Próbafalva" in szoveg and "110" in szoveg and "3 db" in szoveg, "a leírásban a rajz adatai")
ell("Légkábel: 110,0 m" in L.ml_info.get("1.0", "end"), "kinyert adatok a felületen")

# ---- hrsz-érintettség
L.er_rajz.set(str(rajz))
L.er_javasol()
var_ra(L)
ell("Telekhatar" in L.er_telek.get() and "Hrsz" in L.er_hrsz.get(), "rétegjavaslat (telek, hrsz)")
L.er_nyom.set("Terv_legkabel")
L.er_utca.set("KOZUT_*")
L.er_osm.set(False)
VALASZ["ment"] = str(TMP / "erint")
L.er_szamol()
var_ra(L)
sorok = [L.er_tabla.item(i, "values") for i in L.er_tabla.get_children()]
ell([s[0] for s in sorok if s[0] != "ELLENŐRIZENDŐ"] == ["101", "102", "103"], f"érintett telkek sorrendben ({[s[0] for s in sorok]})")
ell(all((TMP / f"erint.{k}").exists() for k in ("xlsx", "dxf", "kmz")), "táblázat, jelölt DXF, KMZ")

# ---- tervlapok (csak a közutas szakasz)
L.tl["rajz"].set(str(rajz))
L.tl["nyom"].set("Terv_*")
L.tl["kozut"].set("KOZUT_*")
L.tl_mod.set("kozut")
L.tl["meretarany"].set("200")
VALASZ["ment"] = str(TMP / "lapok.dxf")
L.tl_keszit()
var_ra(L)
info = L.tl_info.get("1.0", "end")
ell((TMP / "lapok.dxf").exists() and "Közutas szakaszok" in info and "L01" in info, "tervlapok a közutas szakaszra")


# ---- nyomtatási nézet
L.ny_rajz.set(str(rajz))
L.ny_nyom.set("Terv_*")
L.ny_beolvas()
var_ra(L)
ell(L.ny_tabla.get_children() == ("Terv_legkabel",), "nyomtatási nézet: a nyomvonal-réteg beolvasva")
L.ny_beall["Terv_legkabel"]["felirat"] = "Tervezett légkábel"
VALASZ["ment"] = str(TMP / "nyomtatas.dxf")
L.ny_keszit()
var_ra(L)
d_ = ezdxf.readfile(TMP / "nyomtatas.dxf")
ell(d_.layers.get("Terv_legkabel").dxf.lineweight == 70 and d_.modelspace().query('LINE[layer=="Telekhatar"]')[0].dxf.color == 256
    and "Tervezett légkábel" in [x.dxf.text for x in d_.blocks.get("JELMAGYARAZAT_NYOMTATAS").query("TEXT")],
    "nyomtatási nézet: színes, vastag nyomvonal, fekete háttér, jelmagyarázat a felirattal")

# ---- fotódokumentáció
def dms(v):
    d = int(v); mm = int((v - d) * 60); s = (v - d - mm / 60) * 3600
    return (IFDRational(d, 1), IFDRational(mm, 1), IFDRational(round(s * 1e6), 1000000))


def kep(nev, y, x):
    im = Image.new("RGB", (320, 240), (120, 160, 90))
    exif = Image.Exif()
    lat, lon, _ = geo_io.eov_wgs84(y, x)
    exif[ExifTags.IFD.GPSInfo] = {1: "N", 2: dms(lat), 3: "E", 4: dms(lon)}
    ut = TMP / nev
    im.save(ut, "JPEG", exif=exif.tobytes())
    return str(ut)


pontok = TMP / "pontok.txt"
pontok.write_text("P1 650005.000 240000.000\nP2 650055.000 240000.000\n", encoding="utf-8")
app.folap.select(10)
pump(0.3)
L = app.fotodok
VALASZ["kepek"] = [kep("a.jpg", 650006, 240001), kep("b.jpg", 650054, 240000)]
L.fo_valaszt()
L.fo_pontok.set(str(pontok))
VALASZ["ment"] = str(TMP / "melleklet")
L.fo_keszit()
var_ra(L)
fsor = [L.fo_tabla.item(i, "values") for i in L.fo_tabla.get_children()]
ell([s[2] for s in fsor] == ["P1", "P2"], f"fotók párosítva ({[s[2] for s in fsor]})")
ell(all((TMP / f).exists() for f in ("melleklet.pdf", "melleklet.docx", "melleklet_fotok.dxf")), "PDF, Word és DXF melléklet")
with zipfile.ZipFile(TMP / "melleklet.docx") as z:
    ell(sum(1 for n in z.namelist() if n.startswith("word/media/")) == 2, "a Word-mellékletben a két fénykép")
app.destroy()
print("HIBÁS LÉPÉSEK:", ", ".join(hibak) if hibak else "nincs")
