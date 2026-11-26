# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Műszaki leírás tervrajzból: kinyerés (hosszak, darabszámok, hrsz, utcák, keresztezések), a három leírástípus, saját
Word-minta kitöltése (bekezdés- és szöveges helyőrzők), mintából sablon."""
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import os, sys, tempfile, zipfile
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, PROJ)
os.environ.setdefault("EZDXF_DISABLE_C_EXT", "1")
TMP = Path(tempfile.mkdtemp(prefix="t_ml_"))
import ezdxf
import muszaki_leiras as ML
import sablonok as SB

hibak = []


def ell(felt, szoveg):
    print(("ok   " if felt else "HIBA ") + szoveg)
    if not felt:
        hibak.append(szoveg)


# ---- próbarajz
doc = ezdxf.new("R2010")
doc.blocks.new("OSZLOP_FA").add_circle((0, 0), 0.5)
m = doc.modelspace()
Y0, X0 = 650000.0, 240000.0
m.add_lwpolyline([(Y0, X0), (Y0 + 300, X0), (Y0 + 300, X0 + 100)], dxfattribs={"layer": "Terv_legkabel"})  # 400 m
m.add_line((Y0 + 100, X0), (Y0 + 100, X0 + 40), dxfattribs={"layer": "terv_leagazas"})                     # 40 m
m.add_line((Y0 + 50, X0 - 20), (Y0 + 50, X0 + 20), dxfattribs={"layer": "KOZMU_gaz"})                      # keresztez
m.add_line((Y0 + 200, X0 - 20), (Y0 + 200, X0 + 20), dxfattribs={"layer": "utburkolat_szel"})              # keresztez
m.add_line((Y0 + 400, X0 - 20), (Y0 + 400, X0 + 20), dxfattribs={"layer": "KOZMU_viz"})                    # nem
for i in range(4):
    m.add_blockref("OSZLOP_FA", (Y0 + i * 100, X0), dxfattribs={"layer": "OSZLOP_terv"})
for h in ("123", "124/2", "0125/3"):
    m.add_text(h, dxfattribs={"layer": "HRSZ", "height": 1.5, "insert": (Y0 + 10, X0 + 10)})
m.add_text("Petőfi utca", dxfattribs={"layer": "utcanev", "height": 2, "insert": (Y0 + 20, X0 + 5)})
m.add_text("nem hrsz szöveg", dxfattribs={"layer": "HRSZ", "height": 1.5, "insert": (Y0, X0)})
rajz = TMP / "terv.dxf"
doc.saveas(rajz)

a = ML.kinyer(str(rajz))
ell(abs(a["hossz"]["legkabel"] - 400) < 1e-6 and abs(a["hossz"]["leagazas"] - 40) < 1e-6, "hosszak rétegprofil szerint")
ell(a["darab"]["oszlop"] == 4, "oszlopok száma (blokk)")
ell(a["hrsz"] == ["123", "124/2", "0125/3"], f"helyrajzi számok, rendezve ({a['hrsz']})")
ell(a["utcak"] == ["Petőfi utca"], "utcanév")
kk = a["keresztezesek"]
ell(len([q for q in kk if q["fajta"] == "közmű"]) == 1 and len([q for q in kk if q["fajta"] == "közút"]) == 1,
    f"keresztezések: 1 közmű, 1 közút ({[(q['fajta'], q['mit']) for q in kk]})")
ell(a["kiterjedes"] and abs(a["kiterjedes"][2] - a["kiterjedes"][0] - 400) < 1e-6, "kiterjedés")

# saját profil: más rétegnév
p = dict(ML.ALAP_PROFIL, legkabel=["Terv_*"])
ell(abs(ML.kinyer(str(rajz), p)["hossz"]["legkabel"] - 400) < 1e-6, "saját rétegprofil")

# ---- leírástípusok, alapforma
mezok = {"projekt": "Optikai hálózat kiépítése", "megrendelo": "Minta Megbízó Kft.", "telepules": "Mintafalva",
         "tervezo": "Teszt Elek", "jogosultsag": "HT-1234"}
for tipus in ML.TIPUSOK:
    ki = TMP / f"leiras_{tipus}.docx"
    r = ML.keszit(a, tipus, mezok, ki, ceg={"ceg": "Tervező Bt.", "ceg_cim": "1111 Budapest, Fő u. 1."})
    szoveg = " ".join(SB.docx_bekezdesek(ki))
    with zipfile.ZipFile(ki) as z:
        import xml.etree.ElementTree as ET
        ET.fromstring(z.read("word/document.xml"))
    ell(not r["hianyzo_mezok"] and "Mintafalva" in szoveg and "400" in szoveg, f"{ML.TIPUSOK[tipus]}: elkészült, kitöltve")
szoveg = " ".join(SB.docx_bekezdesek(TMP / "leiras_tervezes.docx"))
ell("440 m" in szoveg and "4 db" in szoveg and "1 helyen keresztez meglévő közművet" in szoveg
    and "1 helyen keresztez közutat" in szoveg and "124/2" in szoveg and "TERVEZŐ BT." in szoveg,
    "tervezési leírás: hossz, oszlop, keresztezések, hrsz, cég")
ell("EOV" in " ".join(SB.docx_bekezdesek(TMP / "leiras_geodezia.docx")), "geodéziai leírás: vetületi rendszer")

# ---- saját Word-minta helyőrzőkkel
minta = TMP / "sajat_minta.docx"
SB.alap_docx("Műszaki_leírás", minta)
with zipfile.ZipFile(minta) as z:
    reszek = {n: z.read(n) for n in z.namelist()}
x = reszek["word/document.xml"].decode("utf-8")
i = x.index("<w:body>") + len("<w:body>")
x = x[:i] + SB._p("SAJÁT FEJLÉC – {{projekt}}", True) + SB._p("Hossz: {{osszes_hossz}}, oszlop: {{db_oszlop}}") + \
    SB._p("{{tartalom}}") + SB._p("{{mennyisegek}}") + SB._p("Ismeretlen: {{valami_mas}}") + x[x.index("<w:sectPr"):]
reszek["word/document.xml"] = x.encode("utf-8")
with zipfile.ZipFile(minta, "w") as z:
    for n, d in reszek.items():
        z.writestr(n, d)
ki = TMP / "sajat_kitoltve.docx"
r = ML.keszit(a, "tervezes", mezok, ki, sablon=str(minta))
szoveg = " ".join(SB.docx_bekezdesek(ki))
ell("SAJÁT FEJLÉC – Optikai hálózat kiépítése" in szoveg and "Hossz: 440 m, oszlop: 4 db" in szoveg,
    "saját minta: szöveges helyőrzők")
ell("Tervezett műszaki megoldás" in szoveg and "Légkábel" in szoveg and "{{tartalom}}" not in szoveg,
    "saját minta: a {{tartalom}} helyén a fejezetek, a {{mennyisegek}} helyén a táblázat")
ell(r["hianyzo_mezok"] == ["valami_mas"], f"kitöltetlen helyőrző jelezve ({r['hianyzo_mezok']})")

# ---- mintából sablon
kesz = TMP / "kesz_leiras.docx"
SB.alap_docx("Műszaki_leírás", kesz)
with zipfile.ZipFile(kesz) as z:
    reszek = {n: z.read(n) for n in z.namelist()}
x = reszek["word/document.xml"].decode("utf-8")
i = x.index("<w:body>") + len("<w:body>")
reszek["word/document.xml"] = (x[:i] + SB._p("Projekt: Régi Projekt Neve, hossz 1 234 m") + x[i:]).encode("utf-8")
with zipfile.ZipFile(kesz, "w") as z:
    for n, d in reszek.items():
        z.writestr(n, d)
sab = TMP / "mintabol.docx"
db = ML.mintabol_sablon(str(kesz), str(sab), {"projekt": "Régi Projekt Neve", "osszes_hossz": "1 234 m"})
ell(db == {"projekt": 1, "osszes_hossz": 1} and "{{projekt}}" in " ".join(SB.docx_bekezdesek(sab)), "mintából sablon")
ell(any(k == "tartalom" for k, _ in ML.elerheto_mezok()), "helyőrző-lista")
print("HIBÁS LÉPÉSEK:", ", ".join(hibak) if hibak else "nincs")
