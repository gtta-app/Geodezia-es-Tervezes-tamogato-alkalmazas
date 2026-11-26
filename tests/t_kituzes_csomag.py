# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Kitűzési csomag: kategóriánként sorszámozott pontkódok (KIT_OSZLOP_01 …), a csomag fájljai és a terepi vázlat."""
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import os, sys, tempfile
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, PROJ)
os.environ.setdefault("EZDXF_DISABLE_C_EXT", "1")
TMP = Path(tempfile.mkdtemp(prefix="t_kitcs_"))
import ezdxf
import kituzes as K
import kituzes_csomag as KC

hibak = []


def ell(felt, szoveg):
    print(("ok   " if felt else "HIBA ") + szoveg)
    if not felt:
        hibak.append(szoveg)


doc = ezdxf.new("R2010")
doc.blocks.new("OSZLOP_FA").add_circle((0, 0), 0.5)
doc.blocks.new("AKNA_D40").add_lwpolyline([(-.5, -.5), (.5, -.5), (.5, .5), (-.5, .5)], close=True)
m = doc.modelspace()
Y0, X0 = 650000.0, 240000.0
m.add_lwpolyline([(Y0, X0), (Y0 + 120, X0), (Y0 + 120, X0 + 60)], dxfattribs={"layer": "T_nyomvonal"})
for i in range(3):
    m.add_blockref("OSZLOP_FA", (Y0 + 40 * i + 20, X0), dxfattribs={"layer": "T_oszlop"})
m.add_blockref("AKNA_D40", (Y0 + 120, X0 + 30), dxfattribs={"layer": "T_akna"})
rajz = TMP / "terv.dxf"
doc.saveas(rajz)
d = K.megnyit(str(rajz))
beall = {"T_nyomvonal": {"kod": "nyomvonal"}, "T_oszlop": {"kod": "OSZLOP_FA"}, "T_akna": {"kod": "AKNA_D40"}}
pts = K.szamoz(K.sorrend(K.pontok(d, beall), "rajz"), 100)
pts.append({"E": Y0 + 60, "N": X0, "Z": 0.0, "kod": "GAZ_1", "reteg": "gaz", "forras": "keresztezés", "fajta": "GAZ",
            "psz": "GAZ_1"})
pts.append({"E": Y0 + 58, "N": X0, "Z": 0.0, "kod": "GAZ_VT_1", "reteg": "gaz", "forras": "védőtávolság", "fajta": "GAZ",
            "psz": "GAZ_VT_1"})
kodolt = KC.kodszamoz([dict(p) for p in pts])
kodok = [p["kod"] for p in kodolt]
ell([k for k in kodok if "OSZLOP" in k] == ["KIT_OSZLOP_01", "KIT_OSZLOP_02", "KIT_OSZLOP_03"], f"oszlopok: {kodok}")
ell("KIT_AKNA_01" in kodok and "KIT_KERESZT_GAZ_01" in kodok and "KIT_VT_GAZ_01" in kodok, "akna, keresztezés, védőtávolság")
ell(sum(1 for k in kodok if k.startswith("KIT_TORES_")) == 3 and "KIT_TORES_03" in kodok, "nyomvonal-töréspontok")
ell([p["psz"] for p in kodolt] == [p["psz"] for p in pts], "a pontszámok nem változnak")

ny = KC.vonalak(d, beall)
ell(len(ny) == 1 and len(ny[0]) == 3, "a vázlat nyomvonala a kijelölt vonalas rétegből")
r = KC.csomag(pts, str(TMP / "csomag"), "terv_kituzes", rajz_nev="terv.dxf", nyomvonal=ny)
f = r["fajlok"]
ell(all(Path(u).exists() and Path(u).stat().st_size > 0 for u in f.values()), f"a csomag fájljai: {sorted(f)}")
csv = Path(f["vezerlo_csv"]).read_text(encoding="utf-8").splitlines()
ell(csv[0].startswith("Point Name,E,N") and any(",KIT_OSZLOP_01" in s for s in csv), "vezérlő-CSV a pontkódokkal")
ell("KIT_AKNA_01" in Path(f["lista_txt"]).read_text(encoding="utf-8-sig"), "TXT pontlista")
from pypdf import PdfReader
pdf = PdfReader(f["vazlat"])
szoveg = "".join(p.extract_text() or "" for p in pdf.pages)
ell(len(pdf.pages) == 2 and "Jelmagyarázat" in szoveg and "KIT_OSZLOP_01" in szoveg and "1:" in szoveg,
    "terepi vázlat: rajzlap + pontlista, jelmagyarázat, méretarány")
ell(not pdf.metadata or not any("python" in str(v).lower() or "ezdxf" in str(v).lower() for v in pdf.metadata.values()),
    "a vázlatban nincs programjelölés")
try:
    KC.csomag([], str(TMP / "ures"), "x")
    ell(False, "üres pontlista: hiba")
except K.Hiba:
    ell(True, "üres pontlista: érthető hiba")
print("HIBÁS LÉPÉSEK:", ", ".join(hibak) if hibak else "nincs")
