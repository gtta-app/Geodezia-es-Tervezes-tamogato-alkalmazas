# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Szelvényezett tervlapok: teljes nyomvonal és csak a közutas szakaszok, lapkiosztás, papírterek nézetablakkal,
szelvényjelek; ha van CAD-program, a kimenetet meg is nyitja vele (láthatatlan példány)."""
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import math, os, subprocess, sys, tempfile
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, PROJ)
os.environ.setdefault("EZDXF_DISABLE_C_EXT", "1")
TMP = Path(tempfile.mkdtemp(prefix="t_tervlap_"))
import ezdxf
import tervlap as TL

hibak = []


def ell(felt, szoveg):
    print(("ok   " if felt else "HIBA ") + szoveg)
    if not felt:
        hibak.append(szoveg)


Y0, X0 = 650000.0, 240000.0
doc = ezdxf.new("R2010")
m = doc.modelspace()
# 600 m kelet felé, majd 400 m észak felé (két részletben, 3 cm-es hézaggal)
m.add_lwpolyline([(Y0, X0), (Y0 + 600, X0)], dxfattribs={"layer": "TERV_nyomvonal"})
m.add_lwpolyline([(Y0 + 600.03, X0), (Y0 + 600, X0 + 400)], dxfattribs={"layer": "TERV_nyomvonal"})
# közút: egy észak–déli út a 100. méternél, és egy kelet–nyugati a 900. méternél (zárt burkolatfelület)
m.add_line((Y0 + 100, X0 - 50), (Y0 + 100, X0 + 50), dxfattribs={"layer": "KOZUT_tengely"})
m.add_lwpolyline([(Y0 + 550, X0 + 295), (Y0 + 650, X0 + 295), (Y0 + 650, X0 + 305), (Y0 + 550, X0 + 305)],
                 close=True, dxfattribs={"layer": "KOZUT_burkolat"})
m.add_line((Y0, X0 + 200), (Y0 + 50, X0 + 200), dxfattribs={"layer": "egyeb"})
rajz = TMP / "terv.dxf"
doc.saveas(rajz)

ell(TL.szelveny(0) == "0+000" and TL.szelveny(1234.4) == "1+234" and TL.szelveny(999.7) == "1+000", "szelvényszám")
ki = TMP / "tervlap_teljes.dxf"
r = TL.keszit(str(rajz), str(ki), ["TERV_*"], mod="teljes", papir="A3 fekvő", meretarany=500, atfedes=10)
ell(abs(r["nyomvonal_hossz"] - 1000) < 0.2 and r["reszek"] == 1, f"a hézagos nyomvonal egy lánc ({r['nyomvonal_hossz']:.2f} m)")
lapok = r["lapok"]
ell(len(lapok) >= 5 and lapok[0]["tol"] == 0 and abs(lapok[-1]["ig"] - r["nyomvonal_hossz"]) < 0.01,
    f"teljes mód: a lapok lefedik a nyomvonalat ({len(lapok)} lap)")
ell(all(b["tol"] <= a["ig"] for a, b in zip(lapok, lapok[1:])), "a lapok folytonosak")
ell(abs(lapok[0]["szog"]) < 1 and abs(abs(lapok[-1]["szog"]) - 90) < 1, "a lapok a nyomvonal irányába forgatva")
d = ezdxf.readfile(ki)
nevek = [l.name for l in d.layouts if l.name != "Model"]
ell(nevek[:len(lapok)] == [f"L{i:02d}" for i in range(1, len(lapok) + 1)] or
    sorted(nevek) == [f"L{i:02d}" for i in range(1, len(lapok) + 1)] or set(f"L{i:02d}" for i in range(1, len(lapok) + 1)) <= set(nevek),
    f"papírterek: {nevek}")
vp = [e for e in d.layouts.get("L01").query("VIEWPORT") if e.dxf.id > 1]
ell(len(vp) == 1 and abs(vp[0].dxf.view_height - 249 * 0.5) < 0.01, "nézetablak a méretarány szerint")
# a nézet közepe visszaforgatva a lap keretének közepe
v = vp[0]
tw = math.radians(v.dxf.view_twist_angle)
cx, cy = v.dxf.view_center_point.x, v.dxf.view_center_point.y
wx, wy = cx * math.cos(-tw) - cy * math.sin(-tw), cx * math.sin(-tw) + cy * math.cos(-tw)
ell(math.dist((wx, wy), lapok[0]["kozep"]) < 0.01, "a nézetablak a lap keretére mutat")
utolso = [e for e in d.layouts.get(f"L{len(lapok):02d}").query("VIEWPORT") if e.dxf.id > 1][0]
ell(abs((utolso.dxf.view_twist_angle % 360) - 270) < 1 or abs((utolso.dxf.view_twist_angle % 360) - 90) < 1,
    "az északi szakasz lapja elforgatott nézettel")
ms = d.modelspace()
ell(len(ms.query('LWPOLYLINE[layer=="TERVLAP_KERET"]')) == len(lapok), "lapkeretek a modelltérben")
szt = [t.dxf.text for t in ms.query('TEXT[layer=="SZELVENY"]')]
ell("0+000" in szt and "0+500" in szt and "1+000" in szt, f"szelvényjelek 100 m-enként ({len(szt)} db)")
ell(len(ms.query('LINE[layer=="KOZUT_tengely"]')) == 1, "a meglévő rajz érintetlen")

# ---- csak a közutas szakaszok
ki2 = TMP / "tervlap_kozut.dxf"
r2 = TL.keszit(str(rajz), str(ki2), "TERV_*", kozut_retegek="KOZUT_*", mod="kozut", meretarany=500, kozut_tav=10,
               raahagyas=20)
sz = r2["szakaszok"]
ell(len(sz) == 2 and sz[0][0] < 100 < sz[0][1] and sz[1][0] < 900 < sz[1][1] and sz[0][1] < 200,
    f"közutas szakaszok: {sz}")
ell(len(r2["lapok"]) == 2 and all(any(a <= l["tol"] and l["ig"] <= b + 0.01 for a, b in sz) for l in r2["lapok"]),
    "közutas mód: csak a közúti szakaszok kapnak lapot")
ell(len(ezdxf.readfile(ki2).modelspace().query('LWPOLYLINE[layer=="TERVLAP_KOZUT_SZAKASZ"]')) == 2,
    "a közutas szakaszok jelölve")
try:
    TL.keszit(str(rajz), str(TMP / "x.dxf"), "TERV_*", kozut_retegek="NINCS_*", mod="kozut")
    ell(False, "hiányzó közút-réteg: hiba")
except TL.Hiba:
    ell(True, "hiányzó közút-réteg: érthető hiba")
try:
    TL.keszit(str(rajz), str(TMP / "y.dxf"), "NINCS_*")
    ell(False, "hiányzó nyomvonal: hiba")
except TL.Hiba:
    ell(True, "hiányzó nyomvonal: érthető hiba")

# ---- több különálló rész: külön szelvényezés, a hézag nem számít bele
d3 = ezdxf.readfile(rajz)
d3.modelspace().add_line((Y0 + 2000, X0), (Y0 + 2150, X0), dxfattribs={"layer": "TERV_nyomvonal"})
rajz3 = TMP / "terv_ket_resz.dxf"
d3.saveas(rajz3)
r3 = TL.keszit(str(rajz3), str(TMP / "ket_resz.dxf"), "TERV_*")
ell(r3["reszek"] == 2 and abs(r3["nyomvonal_hossz"] - 1150) < 0.2, f"két rész: hossz a hézag nélkül ({r3['nyomvonal_hossz']:.1f} m)")
ell({l["resz"] for l in r3["lapok"]} == {1, 2} and min(l["tol"] for l in r3["lapok"] if l["resz"] == 2) == 0,
    "a második rész saját lapokat és 0+000-tól szelvényezést kap")
szt3 = [t.dxf.text for t in ezdxf.readfile(TMP / "ket_resz.dxf").modelspace().query('TEXT[layer=="SZELVENY"]')]
ell("2. rész 0+000" in szt3 and "2. rész 0+150" in szt3, "a második rész szelvényjelei")

# ---- a kimenet megnyitható a CAD-programmal (ha van)
import cad_kapcsolat as CK
cad_van = subprocess.run(["powershell", "-NoProfile", "-Command", f"[type]::GetTypeFromProgID('{CK.CAD_COM_IDK[0]}') -ne $null"],
                         capture_output=True, text=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout.strip() == "True"
if cad_van and os.environ.get("CAD_TESZT") != "1":     # a CAD-programot csak kérésre indítjuk el
    print("megjegyzés: az élő CAD-rész kimaradt (a CAD-program megnyitásához: CAD_TESZT=1)")
    cad_van = False
if cad_van:
    f = TMP / "elrendezesek.txt"
    try:
        CK._futtat("$n = @(); foreach ($l in $d.Layouts) { $n += $l.Name }; [IO.File]::WriteAllText('" + str(f) +
                   "', ($n -join ';'))\n", fajl=str(ki), idotullepes=300)
        lista = f.read_text(encoding="utf-8-sig").split(";")
        ell(all(f"L{i:02d}" in lista for i in range(1, len(lapok) + 1)), f"a CAD-program megnyitja: {len(lista)} elrendezés")
    except CK.Hiba as e:
        ell(False, f"CAD-programmal megnyitás: {e}")
print("HIBÁS LÉPÉSEK:", ", ".join(hibak) if hibak else "nincs")
