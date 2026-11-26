# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""E-ING-kapcsolat: igénylési adatok a kijelölésből, munkaterület (GML, DXF), igénylési csomag, napló, a letöltési
mappa figyelése és a kapott adatszolgáltatás (ZIP) átvétele."""
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import json, os, sys, tempfile, time, zipfile
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, PROJ)
os.environ.setdefault("EZDXF_DISABLE_C_EXT", "1")
TMP = Path(tempfile.mkdtemp(prefix="t_eing_kapcs_"))
os.environ["BEMERES_ALLAPOT"] = str(TMP / "allapot.json")
from tkinter import messagebox
messagebox.showinfo = messagebox.showwarning = messagebox.showerror = lambda *a, **k: None
from eing import adatigenyles as AI_, allomany as EA, minta as EM

hibak = []


def ell(felt, szoveg):
    print(("ok   " if felt else "HIBA ") + szoveg)
    if not felt:
        hibak.append(szoveg)


a = EA.Allomany.bajtokbol(EM.keszit())
kij = [a.foldreszlet("102"), a.foldreszlet("103")]
ad = AI_.igenyles_adatai(a, kij, munkaszam="12/2026", megbizo="Minta Béla")
ell(ad["hrsz"] == "102, 103" and ad["telepules"] and ad["munkaszam"] == "12/2026", f"igénylési adatok ({ad['telepules']}, {ad['hrsz']})")
poli = AI_.munkaterulet(kij)
ell(abs(poli.area - 2250) < 1, f"munkaterület a kijelölésből ({poli.area:.0f} m²)")
poli2 = AI_.munkaterulet(kij, [[(553100, 186000), (553110, 186000), (553110, 186010)]], puffer=1)
ell(poli2.area > poli.area + 50, "munkaterület: rajzolt alakzat és ráhagyás")
(TMP / "megbizo.pdf").write_bytes(b"%PDF-1.4\n%%EOF\n")
m = AI_.csomag(ad, poli, TMP / "csomag", [str(TMP / "megbizo.pdf")])
ell(sorted(p.name for p in m.iterdir()) == ["igenyles.json", "megbizo.pdf", "munkaterulet.dxf", "munkaterulet.gml",
                                            "osszefoglalo.txt"], "igénylési csomag")
gml = (m / "munkaterulet.gml").read_text(encoding="utf-8")
import re
ell("EPSG:23700" in gml and re.search(r"<gml:posList[^>]*>5530\d\d\.\d\d 1860\d\d\.\d\d", gml) is not None,
    "munkaterület GML (EOV, Y X)")
from lxml import etree
etree.fromstring(gml.encode("utf-8"))
ell(True, "a munkaterület GML jól formált")
import ezdxf
d = ezdxf.readfile(m / "munkaterulet.dxf")
ell(len(d.modelspace().query("LWPOLYLINE")) == 1 and "ezdxf" not in (m / "munkaterulet.dxf").read_text(errors="ignore").lower(),
    "munkaterület DXF, jelölés nélkül")
ell("Helyrajzi szám(ok): 102, 103" in (m / "osszefoglalo.txt").read_text(encoding="utf-8"), "összefoglaló mezőnként")

# adatszolgáltatás felismerése és átvétele
le = TMP / "letoltes"
le.mkdir()
fg = AI_.Figyelo(le)
(le / "mas.zip").write_bytes(b"")
with zipfile.ZipFile(le / "mas.zip", "w") as z:
    z.writestr("x.txt", "semmi")
zip_ut = le / "eing_adatszolgaltatas_123.zip"
with zipfile.ZipFile(zip_ut, "w") as z:
    z.writestr("adat/export.gml", EM.keszit())
    z.writestr("adat/kisebb.gml", b"<x/>")
    z.writestr("../kifele.txt", "nem írhat ki")
ell(fg.uj() == [], "figyelő: az első körben a méret még nem stabil")
ell(fg.uj() == [zip_ut], f"figyelő: az új adatszolgáltatás felismerve, a más ZIP nem")
ell(fg.uj() == [], "figyelő: egyszer jelez")
g = AI_.kicsomagol(zip_ut, TMP / "ki")
ell(g.name == "export.gml" and not (TMP / "kifele.txt").exists(), "kicsomagolás: a fő GML, mappán kívülre nem ír")

# felület
import bemeres_app as BA
app = BA.App()


def pump(s):
    t0 = time.time()
    while time.time() - t0 < s:
        app.update()
        time.sleep(0.02)


app.folap.select(8)
L = app.eing
pump(0.3)
ell("E-ING" in L._menuk, "E-ING menü")
L.adatszolgaltatas_be(str(zip_ut))
pump(0.3)
ell(L.a is not None and len(L.a.tipusu("FOLDRESZLETEK")) == 5, "a kapott adatszolgáltatás megnyílt")
L._eing_all().setdefault("igenylesek", []).append(AI_.naplo_bejegyzes(ad, m))
L.igenyles_naplo()
pump(0.2)
ablakok = [w for w in L.winfo_children() if w.winfo_class() == "Toplevel"]
ell(len(ablakok) == 1, "igénylések naplója")
for w in ablakok:
    w.destroy()
app.destroy()
print("HIBÁS LÉPÉSEK:", ", ".join(hibak) if hibak else "nincs")
