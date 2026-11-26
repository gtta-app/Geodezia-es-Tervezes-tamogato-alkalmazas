# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Az OSM-lekérdezés kíméli a szervereket (hálózat nélkül, hamis szerverrel): gyorsítótár, kötelező szünet, a „túl sok
kérés” / túlterhelés utáni pihentetés, a tartalék szerverek legfeljebb egy kérése, túl nagy terület elutasítása; és
a közterületek lezárása internet nélkül, a rajz útrétegeivel."""
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import io, json, os, sys, tempfile, urllib.error
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, PROJ)
os.environ.setdefault("EZDXF_DISABLE_C_EXT", "1")
TMP = Path(tempfile.mkdtemp(prefix="t_osm_"))
import erintettseg as E

hibak = []


def ell(felt, szoveg):
    print(("ok   " if felt else "HIBA ") + szoveg)
    if not felt:
        hibak.append(szoveg)


VALASZ = json.dumps({"elements": [{"type": "way", "id": 1, "tags": {"highway": "residential"},
                                   "geometry": [{"lat": 46.9, "lon": 18.9}, {"lat": 46.901, "lon": 18.9}]}]})
hivasok = []


class _V(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def szerver(viselkedes):
    """viselkedes: {url-részlet: 'ok' | kód (int) | 'lassu'}"""
    def k(url):
        hivasok.append(url)
        for resz, mit in viselkedes.items():
            if resz in url:
                if mit == "ok":
                    return _V(VALASZ.encode())
                if mit == "lassu":
                    raise TimeoutError("The read operation timed out")
                raise urllib.error.HTTPError(url, mit, "hiba", {"Retry-After": "120"} if mit == 429 else {}, None)
        raise AssertionError(url)
    return k


B = (46.88, 18.92, 46.90, 18.94)
m1 = TMP / "a"
m1.mkdir()
v = E.osm_letoltes(B, mappa=m1, most=1000.0, _kuldo=szerver({"overpass-api.de": "ok"}))
ell(len(v["elements"]) == 1 and len(hivasok) == 1, "első lekérdezés: egy kérés a fő szerverhez")
v = E.osm_letoltes(B, mappa=m1, most=1005.0, _kuldo=szerver({"overpass-api.de": "ok"}))
ell(len(hivasok) == 1, "ugyanarra a területre a gyorsítótárból (nincs új kérés)")
try:
    E.osm_letoltes((46.0, 18.0, 46.01, 18.01), mappa=m1, most=1003.0, _kuldo=szerver({"overpass-api.de": "ok"}))
    ell(False, "kötelező szünet")
except OSError as e:
    ell(len(hivasok) == 1 and "másodpercnél kevesebb" in str(e), "két élő lekérdezés között kötelező szünet")

# 429 a fő szerveren: pihentetés, egy kérés a tartalékhoz
hivasok.clear()
m2 = TMP / "b"
m2.mkdir()
v = E.osm_letoltes(B, mappa=m2, most=2000.0, _kuldo=szerver({"overpass-api.de": 429, "kumi": "ok"}))
ell([h.split("/")[2] for h in hivasok] == ["overpass-api.de", "overpass.kumi.systems"], "429 után egy kérés a tartalékhoz")
all_ = json.loads((m2 / "allapot.json").read_text(encoding="utf-8"))
ell(all_["piheno"]["https://overpass-api.de/api/interpreter"] >= 2000.0 + 120, "a 429-et adó szerver pihentetve (Retry-After)")
hivasok.clear()
v = E.osm_letoltes((46.5, 18.5, 46.51, 18.51), mappa=m2, most=2030.0, _kuldo=szerver({"overpass-api.de": "ok", "kumi": "ok"}))
ell(not any("overpass-api.de" in h for h in hivasok), "pihentetés alatt a szerverhez nem fordul")

# minden szerver hibás: mindegyikhez legfeljebb egy kérés, utána OSError
hivasok.clear()
m3 = TMP / "c"
m3.mkdir()
try:
    E.osm_letoltes(B, mappa=m3, most=3000.0, _kuldo=szerver({"overpass-api.de": 502, "kumi": "lassu", "coffee": 503}))
    ell(False, "minden szerver hibás: OSError")
except OSError as e:
    ell(len(hivasok) == 3 and len(set(hivasok)) == 3, f"minden szerver hibás: szerverenként egy kérés, ismétlés nincs ({e})")
hivasok.clear()
try:
    E.osm_letoltes(B, mappa=m3, most=3100.0, _kuldo=szerver({"overpass-api.de": "ok", "kumi": "ok", "coffee": "ok"}))
except OSError:
    pass
ell(not hivasok, "a hibás szervereket utána sem terheli (pihentetés)")
try:
    E.osm_letoltes((45.0, 16.0, 47.0, 19.0), mappa=TMP / "a", most=9000.0, _kuldo=szerver({"overpass-api.de": "ok"}))
    ell(False, "túl nagy terület")
except OSError:
    ell(True, "túl nagy területre nem kérdez")

# ---- lezárás a rajz útrétegeivel (internet nélkül)
import ezdxf
doc = ezdxf.new("R2010")
m = doc.modelspace()
Y0, X0 = 650000.0, 240000.0
# két telek egy sorban, a sor eleje és vége nyitott (az utcánál) – az út a rajzon
for y in (X0, X0 + 30):
    m.add_line((Y0 - 5, y), (Y0 + 60, y), dxfattribs={"layer": "TELEK"})
m.add_line((Y0 + 30, X0), (Y0 + 30, X0 + 30), dxfattribs={"layer": "TELEK"})
m.add_text("201", dxfattribs={"layer": "HRSZ", "height": 1, "insert": (Y0 + 10, X0 + 15)})
m.add_text("202", dxfattribs={"layer": "HRSZ", "height": 1, "insert": (Y0 + 45, X0 + 15)})
m.add_line((Y0 - 2, X0 - 20), (Y0 - 2, X0 + 50), dxfattribs={"layer": "UT_tengely"})
m.add_line((Y0 + 63, X0 - 20), (Y0 + 63, X0 + 50), dxfattribs={"layer": "UT_tengely"})
m.add_line((Y0 - 10, X0 + 15), (Y0 + 70, X0 + 15), dxfattribs={"layer": "NYOMVONAL"})
d = TMP / "ut.dxf"
doc.saveas(d)
alap = {"telek_retegek": ["TELEK"], "hrsz_retegek": ["HRSZ"], "nyomvonal_retegek": ["NYOMVONAL"]}
r0 = E.szamol(str(d), alap, osm=False)
r1 = E.szamol(str(d), dict(alap, utca_retegek=["UT_*"]), osm=False, utca_fel_szelesseg=3.0)
h0 = sorted(t["hrsz"] for t in r0["telkek"] if t["hrsz"])
h1 = sorted(t["hrsz"] for t in r1["telkek"] if t["hrsz"])
ell(h0 == [] and h1 == ["201", "202"], f"a rajz útrétegeivel lezárt telkek: {h0} → {h1}")
ell(not r1["osm_hasznalva"] and not any("OSM" in f for f in r1["figyelmeztetesek"]), "internet nélkül, OSM-említés nélkül")
print("HIBÁS LÉPÉSEK:", ", ".join(hibak) if hibak else "nincs")
