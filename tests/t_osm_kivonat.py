# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Helyi OSM-kivonat (internet nélkül): importálás a letöltött ZIP-ből (csak az úthálózat-réteg), terület szerinti
lekérdezés az indexből, és az utcai lezárás az érintettség-számításban élő lekérdezés nélkül."""
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import os, struct, sys, tempfile, zipfile
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, PROJ)
os.environ.setdefault("EZDXF_DISABLE_C_EXT", "1")
TMP = Path(tempfile.mkdtemp(prefix="t_osmkiv_"))
import geo_io
import osm_kivonat as OK
import erintettseg as E

hibak = []


def ell(felt, szoveg):
    print(("ok   " if felt else "HIBA ") + szoveg)
    if not felt:
        hibak.append(szoveg)


def shp_ir(alap, vonalak):
    """Minimális POLYLINE shapefile (.shp, .shx, .dbf) – vonalak: [(fclass, [(lon, lat), …]), …]."""
    rek, idx = b"", b""
    eltolas = 50                                          # 16 bites szavakban (100 bájtos fej)
    xs = [p[0] for _, v in vonalak for p in v]
    ys = [p[1] for _, v in vonalak for p in v]
    for i, (_, v) in enumerate(vonalak, 1):
        bx = (min(p[0] for p in v), min(p[1] for p in v), max(p[0] for p in v), max(p[1] for p in v))
        tart = struct.pack("<i4dii", 3, *bx, 1, len(v)) + struct.pack("<i", 0) + b"".join(struct.pack("<2d", *p) for p in v)
        rek += struct.pack(">ii", i, len(tart) // 2) + tart
        idx += struct.pack(">ii", eltolas, len(tart) // 2)
        eltolas += 4 + len(tart) // 2

    def fej(hossz):
        return (struct.pack(">i5ii", 9994, 0, 0, 0, 0, 0, hossz // 2) + struct.pack("<ii", 1000, 3)
                + struct.pack("<4d", min(xs), min(ys), max(xs), max(ys)) + struct.pack("<4d", 0, 0, 0, 0))
    Path(alap + ".shp").write_bytes(fej(100 + len(rek)) + rek)
    Path(alap + ".shx").write_bytes(fej(100 + len(idx)) + idx)
    mezok = [(b"osm_id", 10), (b"fclass", 28), (b"name", 30)]
    fejh = 32 + 32 * len(mezok) + 1
    rekh = 1 + sum(h for _, h in mezok)
    d = struct.pack("<BBBBIHH20x", 3, 126, 11, 26, len(vonalak), fejh, rekh)
    for n, h in mezok:
        d += n.ljust(11, b"\0") + b"C" + b"\0" * 4 + bytes([h, 0]) + b"\0" * 14
    d += b"\r"
    for i, (fc, _) in enumerate(vonalak):
        d += b" " + str(i).encode().ljust(10) + fc.encode().ljust(28) + b"utca".ljust(30)
    Path(alap + ".dbf").write_bytes(d + b"\x1a")


def ll(y, x):
    lat, lon, _ = geo_io.eov_wgs84(y, x)
    return (lon, lat)


Y0, X0 = 650000.0, 240000.0
utak = [("residential", [ll(Y0 - 2, X0 - 20), ll(Y0 - 2, X0 + 50)]),
        ("residential", [ll(Y0 + 63, X0 - 20), ll(Y0 + 63, X0 + 50)]),
        ("footway", [ll(Y0 + 10, X0 - 20), ll(Y0 + 10, X0 - 10)]),
        ("primary", [ll(Y0 + 30000, X0 + 30000), ll(Y0 + 30100, X0 + 30000)])]     # messze: nem kerülhet be
nyers = TMP / "nyers"
nyers.mkdir()
shp_ir(str(nyers / "gis_osm_roads_free_1"), utak)
(nyers / "gis_osm_roads_free_1.cpg").write_text("UTF-8")
zipu = TMP / "orszag-latest-free.shp.zip"
with zipfile.ZipFile(zipu, "w") as z:
    for p in nyers.iterdir():
        z.write(p, p.name)
    z.writestr("gis_osm_buildings_a_free_1.shp", b"nem kell")               # más réteg: nem csomagolja ki
mappa = TMP / "kivonat"
meta = OK.importal(zipu, mappa)
ell(meta["rekordok"] == 4 and sorted(p.name for p in mappa.iterdir()) ==
    sorted(["bbox.npy", "meta.json", "gis_osm_roads_free_1.shp", "gis_osm_roads_free_1.shx", "gis_osm_roads_free_1.dbf",
            "gis_osm_roads_free_1.cpg"]), "importálás: csak az úthálózat-réteg és az index")
ell(OK.allapot(mappa)["forras"] == zipu.name, "állapot: importált kivonat")
la0, lo0 = ll(Y0, X0)[1], ll(Y0, X0)[0]
talalt = OK.utak((la0 - 0.002, lo0 - 0.002, la0 + 0.002, lo0 + 0.002), mappa)
ell(sorted(t for t, _ in talalt) == ["footway", "residential", "residential"], f"terület szerinti lekérdezés ({len(talalt)} út)")
ell(abs(talalt[0][1][0][0] - ll(Y0 - 2, X0 - 20)[1]) < 1e-9, "a töréspontok (szélesség, hosszúság) sorrendben")

# ---- érintettség: utcai lezárás a helyi kivonatból, élő lekérdezés nélkül
import ezdxf
doc = ezdxf.new("R2010")
m = doc.modelspace()
for y in (X0, X0 + 30):
    m.add_line((Y0 - 5, y), (Y0 + 60, y), dxfattribs={"layer": "TELEK"})
m.add_line((Y0 + 30, X0), (Y0 + 30, X0 + 30), dxfattribs={"layer": "TELEK"})
m.add_text("201", dxfattribs={"layer": "HRSZ", "height": 1, "insert": (Y0 + 10, X0 + 15)})
m.add_text("202", dxfattribs={"layer": "HRSZ", "height": 1, "insert": (Y0 + 45, X0 + 15)})
m.add_line((Y0 - 10, X0 + 15), (Y0 + 70, X0 + 15), dxfattribs={"layer": "NYOMVONAL"})
d = TMP / "terv.dxf"
doc.saveas(d)
prof = {"telek_retegek": ["TELEK"], "hrsz_retegek": ["HRSZ"], "nyomvonal_retegek": ["NYOMVONAL"]}
elo = []
E_eredeti = E.osm_letoltes
E.osm_letoltes = lambda b, **k: elo.append(b) or {"elements": []}
try:
    r = E.szamol(str(d), prof, osm=True, osm_elo=True, utca_fel_szelesseg=3.0, kivonat_mappa=str(mappa))
finally:
    E.osm_letoltes = E_eredeti
ell(sorted(t["hrsz"] for t in r["telkek"] if t["hrsz"]) == ["201", "202"], "a helyi kivonattal lezárt telkek")
ell(not elo and r["osm_hasznalva"] and "helyi kivonat" in r["forras"], f"élő lekérdezés nélkül; forrás: {r['forras']}")
r2 = E.szamol(str(d), prof, osm=True, osm_elo=False, kivonat_mappa=str(TMP / "nincs"))
ell(not r2["osm_hasznalva"] and any("nincs importált helyi kivonat" in f for f in r2["figyelmeztetesek"]),
    "kivonat és élő lekérdezés nélkül: érthető figyelmeztetés, nincs hálózati kérés")
print("HIBÁS LÉPÉSEK:", ", ".join(hibak) if hibak else "nincs")
