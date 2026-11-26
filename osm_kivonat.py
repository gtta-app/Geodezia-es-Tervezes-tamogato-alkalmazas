# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Helyi OpenStreetMap-úthálózat (letöltött országos kivonat) – internet és lekérdező szerver nélkül.

A felhasználó egyszer letölti az ország OSM-kivonatát shapefile-formában (ZIP), és a program importálja:
- importal(): a ZIP-ből (vagy mappából) csak az úthálózat rétegét (roads: .shp, .shx, .dbf, .prj, .cpg) csomagolja ki a
  program adatmappájába, és elkészíti a rekordok befoglaló téglalapjainak indexét (bbox.npy) – egyszeri, ~1 perc;
- utak(): egy WGS84-befoglaló téglalapba eső utak (út típusa + töréspontok) – az index alapján csak a környék
  rekordjait olvassa be, ezért pár tized másodperc;
- letolto(): az érintettség-számítás OSM-letöltőjének helyettesítője (Overpass-szerű válasz), így a lezárás logikája
  ugyanaz, mint az élő lekérdezésnél.
A kivonat koordinátái WGS84 földrajziak (fok); az EOV-ra számolást a hívó végzi. Forrásmegjelölés: OpenStreetMap-
közreműködők (ODbL)."""
import datetime, json, os, re, shutil, struct, zipfile
from pathlib import Path

import numpy as np

UT_RETEG = re.compile(r"(^|[\\/])gis_osm_roads_free_1\.(shp|shx|dbf|prj|cpg)$", re.I)
FORRAS = "© OpenStreetMap-közreműködők (ODbL)"


class Hiba(Exception):
    pass


def alap_mappa():
    m = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "GeodeziaTervezes" / "osm" / "kivonat"
    return m


def _fajlok(mappa):
    m = Path(mappa)
    shp = next(iter(sorted(m.glob("*.shp"))), None)
    if shp is None:
        return None
    return {k: shp.with_suffix("." + k) for k in ("shp", "shx", "dbf")}


def allapot(mappa=None):
    """Van-e importált kivonat; vissza: a meta (forrás, dátum, rekordok száma, befoglaló) vagy None."""
    m = Path(mappa or alap_mappa())
    try:
        meta = json.loads((m / "meta.json").read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return None
    f = _fajlok(m)
    if not f or not all(p.exists() for p in f.values()) or not (m / "bbox.npy").exists():
        return None
    return meta


def importal(forras, mappa=None, naplo=lambda s: None):
    """A letöltött kivonat (ZIP vagy kicsomagolt mappa, vagy közvetlenül a roads .shp) importálása."""
    forras = Path(forras)
    m = Path(mappa or alap_mappa())
    uj = m.with_name(m.name + ".uj")
    shutil.rmtree(uj, ignore_errors=True)
    uj.mkdir(parents=True)
    adat_datum = None
    try:
        if forras.is_file() and forras.suffix.lower() == ".zip":
            with zipfile.ZipFile(forras) as z:
                tagok = [n for n in z.namelist() if UT_RETEG.search(n)]
                if not any(n.lower().endswith(".shp") for n in tagok):
                    raise Hiba("A ZIP-ben nincs úthálózat-réteg (gis_osm_roads_free_1.shp). Az országos OSM-kivonat "
                               "shapefile-változatát adja meg.")
                for n in tagok:
                    naplo(f"Kicsomagolás: {Path(n).name}")
                    if n.lower().endswith(".shp"):
                        adat_datum = datetime.date(*z.getinfo(n).date_time[:3]).isoformat()
                    with z.open(n) as be, open(uj / Path(n).name, "wb") as ki:
                        shutil.copyfileobj(be, ki, 1 << 20)
        else:
            mappa_ = forras if forras.is_dir() else forras.parent
            talalt = [p for p in mappa_.iterdir() if UT_RETEG.search(p.name)]
            if not any(p.suffix.lower() == ".shp" for p in talalt):
                raise Hiba("A mappában nincs úthálózat-réteg (gis_osm_roads_free_1.shp).")
            for p in talalt:
                shutil.copy2(p, uj / p.name)
        f = _fajlok(uj)
        naplo("A terület-index készül…")
        bbox = _bboxok(f["shp"], f["shx"])
        np.save(uj / "bbox.npy", bbox)
        meta = {"forras": forras.name, "importalva": datetime.date.today().isoformat(),
                "datum": adat_datum or datetime.date.fromtimestamp((f["shp"]).stat().st_mtime).isoformat(),
                "rekordok": int(len(bbox)),
                "kiterjedes": [float(np.nanmin(bbox[:, 0])), float(np.nanmin(bbox[:, 1])),
                               float(np.nanmax(bbox[:, 2])), float(np.nanmax(bbox[:, 3]))]}
        (uj / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    except BaseException:
        shutil.rmtree(uj, ignore_errors=True)
        raise
    shutil.rmtree(m, ignore_errors=True)
    os.replace(uj, m)
    return meta


def _eltolasok(shx):
    s = np.fromfile(shx, dtype=">i4", offset=100).reshape(-1, 2)
    return s[:, 0].astype(np.int64) * 2, s[:, 1].astype(np.int64) * 2          # bájtban: rekordfej kezdete, tartalom


def _bboxok(shp, shx):
    """A rekordok befoglalói (xmin, ymin, xmax, ymax) float64-ben; üres alakzatnál NaN."""
    elt, _ = _eltolasok(shx)
    mm = np.memmap(shp, dtype=np.uint8, mode="r")
    tipus = mm[(elt + 8)[:, None] + np.arange(4)].copy().view("<i4").ravel()
    nyers = mm[(elt + 12)[:, None] + np.arange(32)].copy().view("<f8").reshape(-1, 4)
    nyers[tipus == 0] = np.nan
    return nyers


def _dbf_mezo(dbf, nev):
    with open(dbf, "rb") as f:
        fej = f.read(32)
        rek_db, fej_hossz, rek_hossz = struct.unpack("<IHH", fej[4:12])
        hely = 1
        while True:
            d = f.read(32)
            if not d or d[0] == 0x0D:
                break
            mnev = d[:11].split(b"\0")[0].decode("ascii", "replace")
            hossz = d[16]
            if mnev.lower() == nev.lower():
                return fej_hossz, rek_hossz, hely, hossz
            hely += hossz
    return None


def utak(bbox, mappa=None):
    """A (dél, nyugat, észak, kelet) fokban megadott téglalapot érintő utak: [(típus, [(lat, lon), …]), …]
    (többrészes alakzatnál részenként)."""
    m = Path(mappa or alap_mappa())
    if allapot(m) is None:
        raise Hiba("Nincs importált helyi OSM-úthálózat.")
    f = _fajlok(m)
    s, w, n, e = bbox
    bb = np.load(m / "bbox.npy")
    jel = np.nonzero((bb[:, 0] <= e) & (bb[:, 2] >= w) & (bb[:, 1] <= n) & (bb[:, 3] >= s))[0]
    elt, hossz = _eltolasok(f["shx"])
    dm = _dbf_mezo(f["dbf"], "fclass")
    ki = []
    with open(f["shp"], "rb") as shp, open(f["dbf"], "rb") as dbf:
        for i in jel.tolist():
            shp.seek(int(elt[i]) + 8)
            tart = shp.read(int(hossz[i]))
            if len(tart) < 44 or struct.unpack("<i", tart[:4])[0] not in (3, 13, 23):
                continue
            np_, npt = struct.unpack("<ii", tart[36:44])
            reszek = list(struct.unpack(f"<{np_}i", tart[44:44 + 4 * np_])) + [npt]
            pts = np.frombuffer(tart, dtype="<f8", count=2 * npt, offset=44 + 4 * np_).reshape(-1, 2)
            tip = ""
            if dm:
                fej_h, rek_h, hely, mh = dm
                dbf.seek(fej_h + i * rek_h + hely)
                tip = dbf.read(mh).decode("latin-1", "replace").strip()
            for a, b in zip(reszek, reszek[1:]):
                if b - a >= 2:
                    ki.append((tip, [(float(y), float(x)) for x, y in pts[a:b]]))      # (lat, lon)
    return ki


def letolto(mappa=None):
    """Az érintettség-számítás OSM-letöltőjének helyettesítője: (dél, nyugat, észak, kelet) → Overpass-szerű dict."""
    meta = allapot(mappa)

    def f(bbox):
        if meta is None:
            raise Hiba("Nincs importált helyi OSM-úthálózat.")
        kx = meta.get("kiterjedes") or [-180, -90, 180, 90]
        s, w, n, e = bbox
        if e < kx[0] or w > kx[2] or n < kx[1] or s > kx[3]:
            raise Hiba("A terület kívül esik a helyi OSM-kivonaton.")
        el = [{"type": "way", "id": i, "tags": {"highway": t},
               "geometry": [{"lat": la, "lon": lo} for la, lo in pts]} for i, (t, pts) in enumerate(utak(bbox, mappa))]
        return {"elements": el}
    return f
