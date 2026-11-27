# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Nyomtatási nézet: a nyomvonal színes és vastagabb, minden más fekete-fehér (egyedi színek, valós színek, szövegbe
ágyazott színkódok is), kitöltés világosszürke, jelmagyarázat a papírterekre / a modelltérbe; a geometria nem változik."""
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import os, sys, tempfile
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, PROJ)
os.environ.setdefault("EZDXF_DISABLE_C_EXT", "1")
TMP = Path(tempfile.mkdtemp(prefix="t_nyomt_"))
import ezdxf
import nyomtatasi_nezet as NY

hibak = []


def ell(felt, szoveg):
    print(("ok   " if felt else "HIBA ") + szoveg)
    if not felt:
        hibak.append(szoveg)


doc = ezdxf.new("R2010")
doc.layers.add("T_GERINC", color=7)                     # fekete nyomvonal-réteg: színt kap
doc.layers.add("T_LEGKABEL", color=30)                  # színes: marad
doc.layers.add("Telekhatar", color=5)
doc.layers.add("Epulet", color=3)
doc.layers.add("Kikapcsolt", color=1).off()
oszlop = doc.blocks.new("OSZLOP")
oszlop.add_circle((0, 0), 0.5, dxfattribs={"layer": "0", "color": 1})
m = doc.modelspace()
m.add_lwpolyline([(0, 0), (100, 0)], dxfattribs={"layer": "T_GERINC", "color": 1, "lineweight": 13})
m.add_lwpolyline([(0, 10), (100, 10)], dxfattribs={"layer": "T_LEGKABEL"})
m.add_blockref("OSZLOP", (50, 10), dxfattribs={"layer": "T_LEGKABEL"})
m.add_line((0, -20), (100, -20), dxfattribs={"layer": "Telekhatar", "color": 2})
v = m.add_line((0, -30), (100, -30), dxfattribs={"layer": "Epulet"})
v.rgb = (200, 30, 30)
h = m.add_hatch(color=3, dxfattribs={"layer": "Epulet"})
h.paths.add_polyline_path([(0, -40), (10, -40), (10, -35), (0, -35)], is_closed=True)
m.add_mtext(r"\C1;Piros felirat", dxfattribs={"layer": "Epulet", "insert": (0, -50)})
m.add_line((0, -60), (5, -60), dxfattribs={"layer": "Kikapcsolt"})
doc.linetypes.add("SZAGGATOTT", pattern=[1.5, 1.0, -0.5])
doc.layers.add("EL1_Vezeték_földkábel", color=1, linetype="SZAGGATOTT")
m.add_line((0, -70), (100, -70), dxfattribs={"layer": "EL1_Vezeték_földkábel"})
m.add_line((0, -75), (100, -75), dxfattribs={"layer": "KOZMU_gaz", "color": 2})
m.add_text("12 kV", dxfattribs={"layer": "EL1_Vezeték_földkábel_felirat", "insert": (0, -72)})
m.add_text("Próba Áramhálózati Zrt.", dxfattribs={"layer": "EL1_Vezeték_földkábel_üzemeltető_felirat", "insert": (0, -73)})
lap = doc.layouts.new("L01")
lap.page_setup(size=(420, 297), margins=(0, 0, 0, 0), units="mm")
lap.add_viewport(center=(210, 160), size=(380, 240), view_center_point=(50, -20), view_height=120)
rajz = TMP / "terv.dxf"
doc.saveas(rajz)

ki = TMP / "nyomtatas.dxf"
r = NY.keszit(str(rajz), str(ki), "T_*", feliratok={"T_GERINC": "Tervezett {szolgáltató} gerinc saját oszlopsoron"},
             vastag_mm=0.7, szolgaltato="Minta Hálózat Kft.")
d = ezdxf.readfile(ki)
L = d.layers
ell(L.get("T_LEGKABEL").color == 30 and L.get("T_GERINC").color not in NY.SEMLEGES, "nyomvonal: színes (az eredeti, ha színes)")
ell(L.get("T_GERINC").dxf.lineweight == 70 and L.get("T_LEGKABEL").dxf.lineweight == 70, "nyomvonal: 0,70 mm vonalvastagság")
ell(L.get("Telekhatar").color == 7 and L.get("Epulet").color == 7, "minden más réteg fekete")
ell(L.get("Kikapcsolt").is_off(), "a kikapcsolt réteg kikapcsolva marad")
ms = d.modelspace()
g = ms.query('LWPOLYLINE[layer=="T_GERINC"]')[0]
ell(g.dxf.color == 256 and g.dxf.lineweight == -1, "a nyomvonal elemei rétegszerintiek (szín, vastagság)")
ell(ms.query('LINE[layer=="Telekhatar"]')[0].dxf.color == 256, "egyedi szín törölve (ACI)")
ell(not ms.query('LINE[layer=="Epulet"]')[0].dxf.hasattr("true_color"), "valós szín törölve")
ell(ms.query("HATCH")[0].dxf.color == 254, "tömör kitöltés világosszürke")
ell("\\C1;" not in ms.query("MTEXT")[0].text, "szövegbe ágyazott színkód törölve")
ell(d.blocks.get("OSZLOP").query("CIRCLE")[0].dxf.color == 256, "blokkon belüli egyedi szín törölve")
ell(abs(g.get_points("xy")[1][0] - 100) < 1e-9, "a geometria nem változik")
ell(d.header["$LWDISPLAY"] == 1, "vonalvastagság megjelenítése bekapcsolva")
jm = d.blocks.get(NY.BLOKK_JM)
szovegek = [t.dxf.text for t in jm.query("TEXT")]
egyben = " ".join(szovegek)
ell(jm is not None and "Jelmagyarázat:" in szovegek and "Tervezett Minta Hálózat Kft. gerinc saját oszlopsoron" in egyben
    and "Tervezett Minta Hálózat Kft. LEGKABEL" in egyben and "OSZLOP (1 db)" in szovegek,
    f"jelmagyarázat: cím, a szolgáltató a feliratokban, jel darabszámmal ({szovegek})")
ell(all(t_.dxf.style == "JM_DOLT" for t_ in jm.query("TEXT")) and d.styles.get("JM_DOLT").dxf.oblique == 15,
    "jelmagyarázat: dőlt betűstílus")
mintak = [l for l in jm.query("LINE") if l.dxf.lineweight == 70]
ell(len(mintak) == 2 and {l.dxf.color for l in mintak} == {r_[1] for r_ in r["retegek"]}, "jelmagyarázat: vonalminták a nyomvonal színével, vastagságával")
ell("Próba Áramhálózati Zrt. - elektromos föld" in szovegek and "Gáz" in szovegek
    and not any("Telekhatar" in s for s in szovegek), f"jelmagyarázat: a meglévő közművek üzemeltetővel ({szovegek})")
kozm = [l for l in jm.query("LINE") if l.dxf.get("linetype", "") == "SZAGGATOTT"]
ell(len(kozm) == 1 and kozm[0].dxf.color == 7, "meglévő közmű a jelmagyarázatban: fekete, a saját vonaltípusával")
ell(d.layers.get("EL1_Vezeték_földkábel").color == 7 and len(ms.query('LINE[layer=="EL1_Vezeték_földkábel"]')) == 1,
    "a meglévő közmű a rajzon marad, feketén")
ell(r["elrendezesek"] == ["L01"] and len(d.layouts.get("L01").query(f'INSERT[name=="{NY.BLOKK_JM}"]')) == 1,
    "jelmagyarázat a papírtéren")
ell(d.layouts.get("L01").dxf.plot_layout_flags & 128, "a lap vonalvastagsággal nyomtat")
# papírtér nélkül: a modelltérbe
doc2 = ezdxf.readfile(rajz)
doc2.layouts.delete("L01")
doc2.saveas(TMP / "papir_nelkul.dxf")
r2 = NY.keszit(str(TMP / "papir_nelkul.dxf"), str(TMP / "ki2.dxf"), ["T_*"])
d2 = ezdxf.readfile(TMP / "ki2.dxf")
ell(r2["elrendezesek"] == ["Model"] and len(d2.modelspace().query(f'INSERT[name=="{NY.BLOKK_JM}"]')) == 1,
    "papírtér nélkül a jelmagyarázat a modelltérbe kerül")
ell(NY.vastagsag(0.72) == 70 and NY.vastagsag(1.0) == 100, "vonalvastagság a szabványos értékekre")
try:
    NY.keszit(str(rajz), str(TMP / "x.dxf"), "NINCS_*")
    ell(False, "hiányzó nyomvonal: hiba")
except NY.Hiba:
    ell(True, "hiányzó nyomvonal-réteg: érthető hiba")
print("HIBÁS LÉPÉSEK:", ", ".join(hibak) if hibak else "nincs")
