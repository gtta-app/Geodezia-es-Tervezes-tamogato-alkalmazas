# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""E-ING kiegészítők: georeferált raszteres háttér (világfájl és GeoTIFF-címkék), SVG/PNG export, területszámítási
jegyzőkönyv, ellenőrző mérés, érintett szomszédok, beépítettség, ellenőrzési beállítások, vízjelmentes nyomtatás."""
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import os, re, shutil, sys, tempfile, time
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, PROJ)
os.environ.setdefault("EZDXF_DISABLE_C_EXT", "1")
from tkinter import messagebox, simpledialog, filedialog
messagebox.askyesno = lambda *a, **k: True
messagebox.showinfo = messagebox.showwarning = messagebox.showerror = lambda *a, **k: None
TMP = Path(tempfile.mkdtemp(prefix="t_eing_extra_"))
os.environ["BEMERES_ALLAPOT"] = str(TMP / "allapot.json")

hibak = []


def ell(felt, szoveg):
    print(("ok   " if felt else "HIBA ") + szoveg)
    if not felt:
        hibak.append(szoveg)


from PIL import Image
from eing import raszter as RA, jegyzokonyv as J, vazrajz as EZ
# ---- raszter világfájllal
kep = Image.new("RGB", (200, 100), (200, 30, 30))
kep.save(TMP / "orto.png")
(TMP / "orto.pgw").write_text("0.5\n0\n0\n-0.5\n553000.25\n186049.75\n", encoding="utf-8")
r = RA.Raszter(str(TMP / "orto.png"))
ell(tuple(round(x, 3) for x in r.befoglalo()) == (553000.0, 186000.0, 553100.0, 186050.0), f"világfájl: befoglaló {r.befoglalo()}")
res = r.kivagas(553000.0, 553100.0, 186000.0, 186050.0, 400, 200)
ell(res is not None and res[0].size == (400, 200) and res[1] == 0 and res[2] == 0, "kivágás a teljes nézetre")
res = r.kivagas(553050.0, 553150.0, 186025.0, 186075.0, 100, 50)
ell(res is not None and res[0].size == (50, 25) and abs(res[2] - 25) < 1e-6, f"részleges átfedés ({res[0].size if res else None}, {res[1:] if res else None})")
ell(r.kivagas(560000, 560100, 186000, 186050, 100, 50) is None, "nézeten kívül: nincs kép")
# ---- GeoTIFF-címkék
from PIL import TiffImagePlugin
info = TiffImagePlugin.ImageFileDirectory_v2()
info[33550] = (1.0, 1.0, 0.0)
info[33922] = (0.0, 0.0, 0.0, 553000.0, 186050.0, 0.0)
Image.new("L", (100, 50), 128).save(TMP / "geo.tif", tiffinfo=info)
r2 = RA.Raszter(str(TMP / "geo.tif"))
ell(tuple(round(x, 3) for x in r2.befoglalo()) == (553000.0, 186000.0, 553100.0, 186050.0), f"GeoTIFF: befoglaló {r2.befoglalo()}")
Image.new("RGB", (10, 10)).save(TMP / "nincs.png")
try:
    RA.Raszter(str(TMP / "nincs.png"))
    ell(False, "georeferálás nélküli kép elutasítva")
except ValueError:
    ell(True, "georeferálás nélküli kép elutasítva")

# ---- felület
import bemeres_app as BA
app = BA.App()


def pump(s):
    t = time.time()
    while time.time() - t < s:
        app.update()
        time.sleep(0.02)


app.folap.select(8)
L = app.eing
L.proba()
pump(0.4)
L.raszter_be(str(TMP / "orto.png"))
pump(0.4)
kepek = [i for i in L.rl.vaszon.find_all() if L.rl.vaszon.type(i) == "image"]
ell(len(kepek) == 1, "a raszter a rajzlapon")
L.tipus_valaszt("felosztas")
L.kijelolt = [L.a.foldreszlet("102")]
L.vonalak = [[(553030.0, 185999.0), (553030.0, 186051.0)]]
L.vegrehajt()
L.rajzol()
pump(0.6)
from eing import kep_export as KE
KE.svg(L.rl.vaszon, str(TMP / "rajz.svg"))
svg = (TMP / "rajz.svg").read_text(encoding="utf-8")
ell(svg.startswith("<svg") and "<polyline" in svg and ">101<" in svg and "data:image/png;base64" in svg,
    "SVG-export: vonalak, feliratok és a háttérkép")
KE.png(L.rl.vaszon, str(TMP / "rajz.png"))
ell(Image.open(TMP / "rajz.png").size[0] > 100, "PNG-export")
n = J.teruletszamitas_xlsx(L.a, str(TMP / "tsz.xlsx"))
from openpyxl import load_workbook
ws = load_workbook(TMP / "tsz.xlsx").active
szam = [c[1] for c in ws.iter_rows(values_only=True) if c[0] == "Számított terület (m²)"]
ell(n == 2 and all(abs(x - 500) < 0.01 for x in szam), f"területszámítási jegyzőkönyv ({szam})")
import zipfile
with zipfile.ZipFile(TMP / "tsz.xlsx") as z:
    meta = "".join(z.read(n).decode("utf-8", "replace") for n in z.namelist() if n.startswith("docProps/"))
ell("openpyxl" not in meta.lower() and "<dc:creator>" not in meta.replace("<dc:creator></dc:creator>", ""),
    "a jegyzőkönyvben nincs készítő- vagy programjelölés")
sz = J.szomszedok(L.a)
ell([s[0] for s in sz] == ["101", "103", "105"] and sz[0][1] == 50.0, f"érintett szomszédok ({sz})")
L.kulso_pontok = {o.get("PONTSZAM"): (o.geometria[0] + 0.02, o.geometria[1]) for o in L.a.tipusu("RESZLETPONTOK")[:4]}
L.kulso_pontok["2"] = (L.kulso_pontok["2"][0] + 0.3, L.kulso_pontok["2"][1])
em = J.ellenorzo_meres(L.a, L.kulso_pontok, 0.10)
ell(len(em) == 4 and [s[0] for s in em if not s[4]] == ["2"], f"ellenőrző mérés ({[(s[0], round(s[3], 3)) for s in em]})")
b = EZ.beepitettseg(L.a)
ell(b.get("102/1") == (70, 14.0), f"beépítettség ({b})")
L._kikapcsolt()[:] = ["RESZLETPONT", "TERULET"]
L.ellenoriz()
ell(not any(x.kod in ("RESZLETPONT", "TERULET") for x in L.hibak), "kikapcsolt ellenőrzés üzenete nem jelenik meg")
L._kikapcsolt()[:] = []
# ---- vízjelmentes nyomtatás
from eing import rajz_nyomtat as RN
RN.nyomtat(L, str(TMP / "nyomtat.pdf"), "A4 fekvő")
pdf = (TMP / "nyomtat.pdf").read_bytes()
ell(b"munkarajz" not in pdf and b"/Producer" not in pdf, "nyomtatás: nincs saját felirat vagy készítő-jelölés")
RN.nyomtat(L, str(TMP / "nyomtat2.pdf"), "A4 fekvő", "Saját cím")
ell((TMP / "nyomtat2.pdf").stat().st_size > (TMP / "nyomtat.pdf").stat().st_size, "a felhasználó címe a lapon")
L.raszter_torol()
app.destroy()
shutil.rmtree(TMP, ignore_errors=True)
print("HIBÁS LÉPÉSEK:", ", ".join(hibak) if hibak else "nincs")
