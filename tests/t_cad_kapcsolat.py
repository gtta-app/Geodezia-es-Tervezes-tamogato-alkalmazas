# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""CAD-kapcsolat: kijelölés átvétele és berajzolás egy láthatatlan, saját CAD-példányon (a felhasználó rajzához nem
nyúl). Ha a gépen nincs COM-felületű CAD-program, csak a gépfüggetlen részeket ellenőrzi."""
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import os, subprocess, sys, tempfile
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, PROJ)
os.environ.setdefault("EZDXF_DISABLE_C_EXT", "1")
TMP = Path(tempfile.mkdtemp(prefix="t_cad_"))
import ezdxf
import cad_kapcsolat as CK

hibak = []


def ell(felt, szoveg):
    print(("ok   " if felt else "HIBA ") + szoveg)
    if not felt:
        hibak.append(szoveg)


# ---- gépfüggetlen részek
e = CK._elem({"obj": "AcDbPolyline", "reteg": "NY", "koord": [0, 0, 10, 0, 10, 5], "lepes": 2, "zart": False})
ell(e["tipus"] == "vonallanc" and e["pontok"] == [(0, 0), (10, 0), (10, 5)], "vonallánc-koordináták")
e = CK._elem({"obj": "AcDbLine", "reteg": "V", "koord": [1, 2, 0, 3, 4, 0], "lepes": 3})
ell(e["tipus"] == "vonal" and e["pontok"] == [(1, 2), (3, 4)], "vonal-koordináták (3D → 2D)")
ell(CK._elem({"obj": "AcDbMText", "koord": [5, 6, 0], "lepes": 3, "szoveg": "12/3"})["tipus"] == "szoveg", "többsoros szöveg")
elemek, retegek = CK.hibajelek([(100.0, 200.0, "nincs hrsz")])
ell(len(elemek) == 2 and retegek == {"ELLENORZENDO": 1}, "hibajel: kör + felirat, piros réteg")

cad_van = any(subprocess.run(["powershell", "-NoProfile", "-Command",
                              f"[type]::GetTypeFromProgID('{a}') -ne $null"], capture_output=True, text=True,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout.strip() == "True"
              for a in CK.CAD_COM_IDK[:1])
if cad_van and os.environ.get("CAD_TESZT") != "1":     # a CAD-programot csak kérésre indítjuk el
    print("megjegyzés: az élő CAD-rész kimaradt (a CAD-program megnyitásához: CAD_TESZT=1)")
    cad_van, kihagyva = False, True
else:
    kihagyva = False
if not cad_van:
    if not kihagyva:
        print("megjegyzés: nincs COM-felületű CAD-program a gépen – az élő rész kimaradt")
else:
    # ---- élő próba láthatatlan példányon
    rajz = TMP / "proba.dxf"
    doc = ezdxf.new("R2010")
    msp = doc.modelspace()
    msp.add_lwpolyline([(650000, 240000), (650100, 240000), (650100, 240050)], dxfattribs={"layer": "NYOMVONAL"})
    msp.add_line((650000, 240010), (650020, 240030), dxfattribs={"layer": "TELEK"})
    msp.add_text("123/4", dxfattribs={"layer": "HRSZ", "height": 1.5, "insert": (650050, 240020)})
    msp.add_point((650005, 240005), dxfattribs={"layer": "PONT"})
    doc.saveas(rajz)
    try:
        el = CK.kijeloles(fajl=str(rajz))
        tip = sorted(x["tipus"] for x in el)
        ell(tip == ["pont", "szoveg", "vonal", "vonallanc"], f"kijelölés átvétele: {tip}")
        vl = next((x for x in el if x["tipus"] == "vonallanc"), {})
        ell(vl.get("reteg") == "NYOMVONAL" and vl.get("pontok") and abs(vl["pontok"][2][1] - 240050) < 1e-6,
            "vonallánc rétege és pontjai")
        sz = next((x for x in el if x["tipus"] == "szoveg"), {})
        ell(sz.get("szoveg") == "123/4", "szöveg tartalma")
        ell(len(CK.vonalak(el)) == 2, "vonalas elemek kigyűjtése")
        ki = TMP / "rajzolt.dxf"
        el2 = elemek + [{"tipus": "vonallanc", "pontok": [(650000, 240000), (650010, 240000), (650010, 240010)],
                         "zart": True, "reteg": "ERINTETT"}]
        CK.rajzol(el2, dict(retegek, ERINTETT=8), fajl=str(rajz), ment=str(ki))
        d2 = ezdxf.readfile(ki)
        m2 = d2.modelspace()
        ell(len(m2.query('CIRCLE[layer=="ELLENORZENDO"]')) == 1 and len(m2.query('TEXT[layer=="ELLENORZENDO"]')) == 1,
            "berajzolás: kör és felirat a hibarétegen")
        ell(len(m2.query('LWPOLYLINE[layer=="ERINTETT"]')) == 1 and d2.layers.get("ELLENORZENDO").color == 1,
            "berajzolás: zárt vonallánc, réteg színe")
        ell(len(m2.query('LWPOLYLINE[layer=="NYOMVONAL"]')) == 1, "a meglévő rajzelemek érintetlenek")
    except CK.Hiba as e:
        ell(False, f"élő CAD-próba: {e}")
try:
    CK._futtat("", fajl=None, idotullepes=60)       # futó példány nélkül: érthető hiba
    print("megjegyzés: fut egy CAD-program – a csatlakozás sikerült")
except CK.Hiba as e:
    ell("CAD" in str(e) or "rajz" in str(e), f"nincs futó CAD-program: érthető üzenet ({e})")
print("HIBÁS LÉPÉSEK:", ", ".join(hibak) if hibak else "nincs")
