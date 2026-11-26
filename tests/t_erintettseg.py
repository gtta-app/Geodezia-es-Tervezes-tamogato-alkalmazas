# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Hrsz-érintettség: telekrács, résillesztés, hibás sokszögek, OSM-utcai lezárás (hálózat nélkül), átszámítás, kimenetek."""
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import math, os, sys, tempfile, zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, PROJ)
os.environ.setdefault("EZDXF_DISABLE_C_EXT", "1")
TMP = Path(tempfile.mkdtemp(prefix="t_erintett_"))
import ezdxf
import openpyxl
import geo_io
import erintettseg as E

hibak = []


def ell(felt, szoveg):
    print(("ok   " if felt else "HIBA ") + szoveg)
    if not felt:
        hibak.append(szoveg)


X0, Y0 = 650000.0, 200000.0                 # DXF x = EOV Y, y = EOV X
PROFIL = {"telek_retegek": ["TELEK*"], "hrsz_retegek": ["hrsz"], "nyomvonal_retegek": ["NYOMVONAL"]}


def p(x, y):
    return (X0 + x, Y0 + y)


def uj_rajz():
    doc = ezdxf.new("R2010")
    for n in ("TELEKHATAR", "HRSZ", "NYOMVONAL"):
        doc.layers.add(n)
    return doc, doc.modelspace()


def vonal(msp, a, b, reteg="TELEKHATAR"):
    msp.add_line(p(*a), p(*b), dxfattribs={"layer": reteg})


def felirat(msp, s, x, y):
    msp.add_text(s, height=1.0, dxfattribs={"layer": "HRSZ", "insert": p(x, y)})


def ment(doc, nev):
    ut = TMP / nev
    doc.saveas(ut)
    return ut


def kozel(a, b, t=0.01):
    return abs(a - b) <= t


def nem_halozat(bbox):
    raise AssertionError("a teszt nem használhat hálózatot")


# ---- hrsz-minta
ell(all(E.hrsz_szoveg(s) for s in ("123", "123/4", "0123/45", "123/4/A", " 12 / 3 ")), "hrsz-alakok felismerve")
ell(not any(E.hrsz_szoveg(s) for s in ("Fő utca", "12.5", "A/12", "", "kút")), "nem hrsz szövegek kiszűrve")

# ---- (a) 3×1 telekrács, ferde nyomvonal
doc, msp = uj_rajz()
msp.add_lwpolyline([p(0, 0), p(60, 0), p(60, 30), p(0, 30)], close=True, dxfattribs={"layer": "TELEKHATAR"})
vonal(msp, (20, 0), (20, 30))
vonal(msp, (40, 0), (40, 30))
felirat(msp, "Fő utca", 30, 2)                                     # nem hrsz: figyelmen kívül
msp.add_mtext("102/1", dxfattribs={"layer": "HRSZ", "insert": p(30, 27), "char_height": 1.0})
blokk = doc.blocks.new("HRSZBLK")
blokk.add_attdef("HRSZ", (0, 0), dxfattribs={"height": 1.0})
ins = msp.add_blockref("HRSZBLK", p(50, 5), dxfattribs={"layer": "HRSZ"})
ins.add_attrib("HRSZ", "103/2/A", p(50, 5), dxfattribs={"layer": "HRSZ"})
felirat(msp, "101", 10, 25)
msp.add_lwpolyline([p(-10, 5), p(70, 25)], dxfattribs={"layer": "NYOMVONAL"})
ut_a = ment(doc, "racs.dxf")
r = E.szamol(ut_a, PROFIL, osm=False)
L = 20 * math.sqrt(1 + 0.25 ** 2)
s0 = 10 * math.sqrt(1 + 0.25 ** 2)
ell([t["hrsz"] for t in r["telkek"]] == ["101", "102/1", "103/2/A"], f"sorrend: {[t['hrsz'] for t in r['telkek']]}")
ell(all(kozel(t["hossz"], L) for t in r["telkek"]), f"hosszak {L:.3f}: {[t['hossz'] for t in r['telkek']]}")
ell(all(kozel(t["terulet"], 2 * L, 0.02) for t in r["telkek"]),
    f"területek {2 * L:.3f}: {[t['terulet'] for t in r['telkek']]}")
ell(all(kozel(t["tol"], s0 + k * L) and kozel(t["ig"], s0 + (k + 1) * L) for k, t in enumerate(r["telkek"])),
    f"szelvények: {[(t['tol'], t['ig']) for t in r['telkek']]}")
ell(kozel(r["nyomvonal_hossz"], 80 * math.sqrt(1.0625)), "nyomvonal hossza")
ell(len(r["ellenorzendo"]) == 2 and all("zárt telken kívül" in e["ok"] for e in r["ellenorzendo"]),
    "a rácson kívüli két szakasz ellenőrizendő")
ell(not r["osm_hasznalva"] and r["forras"] == "", "OSM kikapcsolva")
rl = dict(E.retegek(ut_a))
ell(rl["TELEKHATAR"].get("LINE") == 2 and rl["NYOMVONAL"].get("LWPOLYLINE") == 1, "rétegek listája")
jp = E.javasolt_profil(ut_a)
ell(jp["telek_retegek"] == ["TELEKHATAR"] and jp["hrsz_retegek"] == ["HRSZ"] and jp["nyomvonal_retegek"] == ["NYOMVONAL"],
    f"javasolt profil: {jp}")
try:
    E.szamol(ut_a, {"telek_retegek": ["TELEKHATAR"], "hrsz_retegek": ["HRSZ"], "nyomvonal_retegek": ["NINCS"]}, osm=False)
    ell(False, "nyomvonal nélkül ValueError")
except ValueError as ex:
    ell("nyomvonal" in str(ex), f"nyomvonal nélkül ValueError: {ex}")

# ---- (b) 2 cm-es rések bezárása
doc, msp = uj_rajz()
vonal(msp, (0, 0), (40, 0))
vonal(msp, (40, 0), (40, 30))
vonal(msp, (0, 30), (39.985, 30.01))                               # végponti rés ~1,8 cm
vonal(msp, (0, 0), (0, 30))
vonal(msp, (20, 0.02), (20, 30))                                   # T-rés 2 cm
felirat(msp, "201", 10, 15)
felirat(msp, "202", 30, 15)
vonal(msp, (-5, 10), (45, 10), "NYOMVONAL")
ut_b = ment(doc, "res.dxf")
r = E.szamol(ut_b, PROFIL, osm=False)
ell([(t["hrsz"], round(t["hossz"], 2)) for t in r["telkek"]] == [("201", 20.0), ("202", 20.0)],
    f"rések bezárva: {[(t['hrsz'], t['hossz']) for t in r['telkek']]}")
r2 = E.szamol(ut_b, PROFIL, osm=False, tures=0.001)
ell(len([t for t in r2["telkek"] if t["hrsz"]]) < 2 and r2["figyelmeztetesek"], "tűrés nélkül a rés nyitva marad")

# ---- (c) két felirat egy telekben, felirat nélküli telek: jelentés, nem találgatás
doc, msp = uj_rajz()
msp.add_lwpolyline([p(0, 0), p(60, 0), p(60, 30), p(0, 30)], close=True, dxfattribs={"layer": "TELEKHATAR"})
vonal(msp, (20, 0), (20, 30))
vonal(msp, (40, 0), (40, 30))
felirat(msp, "301", 5, 25)
felirat(msp, "302", 12, 5)
felirat(msp, "303", 50, 25)
vonal(msp, (-5, 15), (65, 15), "NYOMVONAL")
ut_c = ment(doc, "hibas.dxf")
r_c = E.szamol(ut_c, PROFIL, osm=False)
ell([t["hrsz"] for t in r_c["telkek"]] == ["303"], f"csak a biztos telek: {[t['hrsz'] for t in r_c['telkek']]}")
okok = [e["ok"] for e in r_c["ellenorzendo"]]
ell("több helyrajzi szám: 301, 302" in okok, "két hrsz egy sokszögben jelentve")
ell("nincs helyrajzi szám" in okok, "hrsz nélküli sokszög jelentve")
e2 = [e for e in r_c["ellenorzendo"] if e["ok"] == "nincs helyrajzi szám"][0]
ell(kozel(e2["szelveny"], 25.0) and 20 < e2["y"] - X0 < 40, f"hiba helye/szelvénye: {e2}")

# ---- (d) utcafronton nyitott tömb, lezárás hamis OSM-utcával
doc, msp = uj_rajz()
vonal(msp, (0, -2), (0, 30))
vonal(msp, (0, 30), (20, 30))
vonal(msp, (20, 30), (20, -2))
felirat(msp, "401", 5, 20)
vonal(msp, (10, -15), (10, 40), "NYOMVONAL")
ut_d = ment(doc, "utca.dxf")
csucsok = []
for i, (x, y) in enumerate(((-30, -6), (10, -6), (50, -6)), 1):
    lat, lon, _h = geo_io.eov_wgs84(*p(x, y))
    csucsok.append({"type": "node", "id": i, "lat": lat, "lon": lon})
lekert = []


def hamis_osm(bbox):
    lekert.append(bbox)
    return {"elements": csucsok + [{"type": "way", "id": 10, "nodes": [1, 2, 3], "tags": {"highway": "residential"}},
                                   {"type": "way", "id": 11, "nodes": [1, 3], "tags": {"highway": "footway"}}]}


r_d = E.szamol(ut_d, PROFIL, osm=True, osm_letolto=hamis_osm)
ell(len(lekert) == 1 and lekert[0][0] < csucsok[1]["lat"] < lekert[0][2] and lekert[0][1] < csucsok[1]["lon"] < lekert[0][3],
    f"bbox WGS84-ben: {lekert[0] if lekert else None}")
ell(r_d["osm_hasznalva"] and r_d["forras"] == "© OpenStreetMap-közreműködők (ODbL)", "OSM-forrás rögzítve")
t401 = [t for t in r_d["telkek"] if t["hrsz"] == "401"]
ell(len(t401) == 1 and kozel(t401[0]["hossz"], 31.0) and kozel(t401[0]["terulet"], 62.0, 0.02)
    and kozel(t401[0]["tol"], 14.0), f"OSM-mel lezárt telek: {t401}")
kt = [t for t in r_d["telkek"] if t.get("kozterulet")]
ell(len(kt) == 1 and kt[0]["hrsz"] == "" and "közterület (OSM)" in kt[0]["megjegyzes"] and kozel(kt[0]["hossz"], 10.0),
    f"utcasokszög közterület: {kt}")
ell(not any("nincs helyrajzi" in e["ok"] for e in r_d["ellenorzendo"]), "utcasokszög nem hiba")
r_d0 = E.szamol(ut_d, PROFIL, osm=False)
ell(not r_d0["telkek"] and any("401" in f for f in r_d0["figyelmeztetesek"]), "OSM nélkül a nyitott tömb jelezve")

# ---- (e) WGS84 → EOV oda-vissza
for y, x in ((650000.0, 200000.0), (450123.456, 120456.789), (900000.0, 300000.0), (550000.0, 80000.0)):
    lat, lon, _h = geo_io.eov_wgs84(y, x)
    y2, x2 = E.wgs84_eov(lat, lon)
    ell(math.hypot(y2 - y, x2 - x) < 0.001, f"oda-vissza {y:.0f}/{x:.0f}: {math.hypot(y2 - y, x2 - x) * 1000:.4f} mm")

# ---- (f) kimenetek
for nev, r_, forras in (("utca", r_d, ut_d), ("hibas", r_c, ut_c)):
    xl = E.excel_ment(r_, TMP / f"{nev}.xlsx")
    wb = openpyxl.load_workbook(xl)
    ws = wb["Érintettség"]
    sorok = list(ws.iter_rows(values_only=True))
    ell(sorok[0] == ("Sorszám", "Szelvény-tól (m)", "Szelvény-ig (m)", "Hrsz", "Hossz (m)", "Terület (m²)", "Megjegyzés"),
        f"{nev}.xlsx fejléc")
    ell(any(s[3] == "Összesen" for s in sorok), f"{nev}.xlsx összesítő sor")
    ell(len(list(wb["Ellenőrizendő"].iter_rows())) >= 1 + len(r_["ellenorzendo"]), f"{nev}.xlsx Ellenőrizendő lap")
    with zipfile.ZipFile(xl) as z:
        ell(not any(b"openpyxl" in z.read(n).lower() for n in z.namelist() if n.startswith("docProps/")),
            f"{nev}.xlsx semleges")
    if r_["osm_hasznalva"]:
        ell(any(s[0] and "OpenStreetMap" in str(s[0]) for s in sorok), f"{nev}.xlsx OSM-forrás")
    dx = E.dxf_ment(r_, forras, TMP / f"{nev}_ki.dxf")
    d2 = ezdxf.readfile(dx)
    db = {}
    for e in d2.modelspace():
        db[e.dxf.layer] = db.get(e.dxf.layer, 0) + 1
    ell(db.get("ERINTETT_TELEK", 0) >= 1, f"{nev}_ki.dxf ERINTETT_TELEK")
    ell(db.get("ELLENORZENDO_HRSZ", 0) == 2 * len(r_["ellenorzendo"]), f"{nev}_ki.dxf ELLENORZENDO_HRSZ")
    ell(("KOZTERULET_OSM" in d2.layers) == r_["osm_hasznalva"], f"{nev}_ki.dxf KOZTERULET_OSM réteg")
    ell(db.get("TELEKHATAR", 0) >= 1, f"{nev}_ki.dxf az eredeti rajzzal")
    km = E.kmz_ment(r_, TMP / f"{nev}.kmz")
    with zipfile.ZipFile(km) as z:
        ell(z.namelist() == ["doc.kml"], f"{nev}.kmz tartalma")
        kml = z.read("doc.kml").decode("utf-8")
    gy = ET.fromstring(kml)
    ns = {"k": "http://www.opengis.net/kml/2.2"}
    pm = gy.findall(".//k:Placemark", ns)
    ell(len(pm) == 1 + len(r_["telkek"]) + len(r_["ellenorzendo"]), f"{nev}.kmz helyjelek: {len(pm)}")
    koord = gy.find(".//k:LineString/k:coordinates", ns).text.split()[0].split(",")
    ell(18 < float(koord[0]) < 20 and 46 < float(koord[1]) < 48, f"{nev}.kmz lon,lat sorrend: {koord[:2]}")
    ell(("OpenStreetMap" in kml) == r_["osm_hasznalva"], f"{nev}.kmz OSM-forrás")

# ---- (g) OSM-hiba: figyelmeztetés, nincs kivétel
def rossz_osm(bbox):
    raise OSError("nincs hálózat")


for letolto, cim in ((rossz_osm, "hálózati hiba"), (lambda b: {"x": 1}, "értelmezhetetlen válasz")):
    try:
        r_g = E.szamol(ut_d, PROFIL, osm=True, osm_letolto=letolto)
        ell(not r_g["osm_hasznalva"] and r_g["forras"] == "" and any("OSM" in f for f in r_g["figyelmeztetesek"]),
            f"OSM {cim}: figyelmeztetés")
    except Exception as ex:
        ell(False, f"OSM {cim}: kivétel {ex!r}")

# ---- semlegesség: a modulban nincs más termékre utaló név
forras_szoveg = Path(PROJ, "erintettseg.py").read_text(encoding="utf-8").lower()
ell(not any(n in forras_szoveg for n in ("autocad", "zwcad", "google")), "semleges modul")

print("HIBÁS LÉPÉSEK:", ", ".join(hibak) if hibak else "nincs")
