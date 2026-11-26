# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Hrsz-érintettség a földhivatali adatszolgáltatás (E-ING GML) földrészleteiből: zárt telkek helyrajzi számmal,
lezárás és feliratkeresés nélkül. Valódi FTTR-exporttal (tests/eing_valodi), ha megvan; és egy szintetikussal."""
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import os, sys, tempfile
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, PROJ)
os.environ.setdefault("EZDXF_DISABLE_C_EXT", "1")
TMP = Path(tempfile.mkdtemp(prefix="t_ergml_"))
import ezdxf
import erintettseg as E

hibak = []


def ell(felt, szoveg):
    print(("ok   " if felt else "HIBA ") + szoveg)
    if not felt:
        hibak.append(szoveg)


def nyomvonal_rajz(nev, pontok):
    doc = ezdxf.new("R2010")
    doc.modelspace().add_lwpolyline(pontok, dxfattribs={"layer": "NYOMVONAL"})
    ut = TMP / nev
    doc.saveas(ut)
    return str(ut)


prof = {"nyomvonal_retegek": ["NYOMVONAL"]}
peldak = [Path(PROJ) / "tests" / "eing_valodi" / n for n in ("export.gml", "Liter_bt_315.gml")]
peldak = [p for p in peldak if p.exists()] or [Path(PROJ) / "eing_forras" / "szintetikus_minta.gml"]
for gml in peldak:
    telkek = E.gml_telkek(gml)
    from shapely.geometry import LineString
    from shapely.ops import unary_union
    egesz = unary_union([p for _, p in telkek])
    x0, y0, x1, y1 = egesz.bounds
    # nyomvonal a földrészletek befoglalóján keresztül (a két hosszabb oldal közepét összekötve)
    if x1 - x0 >= y1 - y0:
        pts = [(x0 - 5, (y0 + y1) / 2), (x1 + 5, (y0 + y1) / 2)]
    else:
        pts = [((x0 + x1) / 2, y0 - 5), ((x0 + x1) / 2, y1 + 5)]
    rajz = nyomvonal_rajz(gml.stem + ".dxf", pts)
    r = E.szamol(rajz, prof, osm=False, telek_gml=str(gml), vedosav=1.0)
    vonal = LineString(pts)
    vart = sorted({h for h, p in telkek if p.intersection(vonal).length > 0.01}, key=E._hrsz_kulcs if hasattr(E, "_hrsz_kulcs") else str)
    kapott = [t["hrsz"] for t in r["telkek"] if t["hrsz"]]
    ell(sorted(kapott) == sorted(vart) and kapott, f"{gml.name}: érintett földrészletek {kapott} (várt {vart})")
    ell(all(abs(t["hossz"] - next(p for h, p in telkek if h == t["hrsz"]).intersection(vonal).length) < 0.01
            for t in r["telkek"] if t["hrsz"] and t["hossz"] > 0), f"{gml.name}: hosszak a földrészleteken belül")
    ell(not r["osm_hasznalva"] and not any("felirat" in f for f in r["figyelmeztetesek"]),
        f"{gml.name}: lezárás, feliratkeresés nélkül")
    ell(any("földrészleteken kívül" in f for f in r["figyelmeztetesek"]),
        f"{gml.name}: a nyomvonal adatszolgáltatáson kívüli része jelezve")
    E.excel_ment(r, str(TMP / (gml.stem + ".xlsx")))
    E.dxf_ment(r, rajz, str(TMP / (gml.stem + "_ki.dxf")))
    ell((TMP / (gml.stem + ".xlsx")).exists() and (TMP / (gml.stem + "_ki.dxf")).exists(), f"{gml.name}: kimenetek")
try:
    E.szamol(nyomvonal_rajz("x.dxf", [(0, 0), (1, 1)]), prof, telek_gml=str(TMP / "nincs.gml"))
    ell(False, "hiányzó GML: hiba")
except ValueError as e:
    ell("GML" in str(e), "hiányzó / olvashatatlan GML: érthető hiba")
print("HIBÁS LÉPÉSEK:", ", ".join(hibak) if hibak else "nincs")
