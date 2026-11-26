# -*- coding: utf-8 -*-
# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Minimális, tisztán Python ESRI shapefile-olvasó (.shp + .dbf) – külső shapefile-csomag nélkül,
ugyanazzal a felülettel, amit az e-közmű átalakító használ: Reader(alap, encoding=, encodingErrors=), .fields,
.shapeType, len(), iterRecords(), records(), shapes(), iterShapeRecords() → .record / .shape
(.points, .parts, .shapeType, .shapeTypeName, .z, .m, .bbox). Írni nem tud (nem is kell)."""
import datetime
import os
import struct

NULL, POINT, POLYLINE, POLYGON, MULTIPOINT = 0, 1, 3, 5, 8
POINTZ, POLYLINEZ, POLYGONZ, MULTIPOINTZ = 11, 13, 15, 18
POINTM, POLYLINEM, POLYGONM, MULTIPOINTM, MULTIPATCH = 21, 23, 25, 28, 31
SHAPETYPE_LOOKUP = {0: "NULL", 1: "POINT", 3: "POLYLINE", 5: "POLYGON", 8: "MULTIPOINT", 11: "POINTZ", 13: "POLYLINEZ",
                    15: "POLYGONZ", 18: "MULTIPOINTZ", 21: "POINTM", 23: "POLYLINEM", 25: "POLYGONM", 28: "MULTIPOINTM",
                    31: "MULTIPATCH"}


class ShapefileException(Exception):
    pass


class Shape:
    def __init__(self, shapeType=NULL, points=None, parts=None, z=None, m=None, bbox=None, oid=None):
        self.shapeType = shapeType
        self.points = points or []
        self.parts = parts or ([0] if points else [])
        self.z = z or []
        self.m = m or []
        if bbox is not None:
            self.bbox = bbox
        self.oid = oid

    @property
    def shapeTypeName(self):
        return SHAPETYPE_LOOKUP.get(self.shapeType, str(self.shapeType))

    def __repr__(self):
        return f"Shape #{self.oid}: {self.shapeTypeName}"


class _Record(list):
    def __init__(self, ertekek, mezok, oid=None):
        super().__init__(ertekek)
        self._mezok = mezok
        self.oid = oid

    def as_dict(self):
        return dict(zip(self._mezok, self))

    def __getattr__(self, nev):
        try:
            return self[self._mezok.index(nev)]
        except (ValueError, AttributeError):
            raise AttributeError(nev)


class ShapeRecord:
    def __init__(self, shape=None, record=None):
        self.shape, self.record = shape, record


def _keres(alap, kit):
    """A fájl megkeresése kis-/nagybetűtől függetlenül."""
    for k in (kit, kit.upper()):
        if os.path.isfile(alap + k):
            return alap + k
    mappa, nev = os.path.split(alap)
    try:
        for f in os.listdir(mappa or "."):
            if f.lower() == (nev + kit).lower():
                return os.path.join(mappa, f)
    except OSError:
        pass
    return None


class Reader:
    def __init__(self, shapefile_path=None, encoding="utf-8", encodingErrors="strict", **kw):
        alap = str(shapefile_path)
        if os.path.splitext(alap)[1].lower() in (".shp", ".dbf", ".shx"):
            alap = os.path.splitext(alap)[0]
        self.encoding, self.encodingErrors = encoding, encodingErrors
        self.shp_ut, self.dbf_ut = _keres(alap, ".shp"), _keres(alap, ".dbf")
        if not self.shp_ut and not self.dbf_ut:
            raise ShapefileException(f"Nem található: {alap}.shp / .dbf")
        self.fields, self._rekordok, self._alakzatok = [("DeletionFlag", "C", 1, 0)], None, None
        self.shapeType, self.bbox = NULL, None
        if self.dbf_ut:
            self._dbf_fej()
        if self.shp_ut:
            with open(self.shp_ut, "rb") as f:
                fej = f.read(100)
            if len(fej) < 100 or struct.unpack(">i", fej[:4])[0] != 9994:
                raise ShapefileException(f"Nem shapefile: {self.shp_ut}")
            self.shapeType = struct.unpack("<i", fej[32:36])[0]
            self.bbox = list(struct.unpack("<4d", fej[36:68]))

    # ------------------------------------------------------------------ dbf
    def _dbf_fej(self):
        with open(self.dbf_ut, "rb") as f:
            fej = f.read(32)
            self._dbf_n, self._dbf_fejhossz, self._dbf_rekhossz = struct.unpack("<IHH", fej[4:12])
            mezok = []
            while True:
                d = f.read(32)
                if not d or d[0] == 0x0D:
                    break
                nev = d[:11].split(b"\0", 1)[0].decode(self.encoding, self.encodingErrors).strip()
                mezok.append((nev, chr(d[11]), d[16], d[17]))
        self.fields = [("DeletionFlag", "C", 1, 0)] + mezok

    def _ertek(self, tip, nyers, tized):
        if tip in ("N", "F"):
            s = nyers.strip(b" \0*")
            if not s:
                return None
            try:
                s = s.replace(b",", b".")
                if tip == "N" and tized == 0 and b"." not in s and b"e" not in s.lower():
                    return int(s)
                return float(s)
            except ValueError:
                return None
        if tip == "D":
            s = nyers.strip(b" \0")
            if not s or s.count(b"0") == len(s):
                return None
            try:
                return datetime.date(int(s[:4]), int(s[4:6]), int(s[6:8]))
            except ValueError:
                return s.decode("ascii", "replace")
        if tip == "L":
            s = nyers.strip()
            return True if s in b"YyTt" and s else False if s in b"NnFf" and s else None
        if tip in ("I",) and len(nyers) == 4:
            return struct.unpack("<i", nyers)[0]
        return nyers.decode(self.encoding, self.encodingErrors).strip(" \0")

    def _dbf_olvas(self):
        if self._rekordok is not None:
            return self._rekordok
        ki = []
        if not self.dbf_ut:
            self._rekordok = ki
            return ki
        mezok = self.fields[1:]
        nevek = [m[0] for m in mezok]
        with open(self.dbf_ut, "rb") as f:
            f.seek(self._dbf_fejhossz)
            for i in range(self._dbf_n):
                d = f.read(self._dbf_rekhossz)
                if len(d) < self._dbf_rekhossz:
                    break
                if d[:1] == b"*":                  # törölt rekord
                    ki.append(None)
                    continue
                p, sor = 1, []
                for nev, tip, hossz, tized in mezok:
                    sor.append(self._ertek(tip, d[p:p + hossz], tized))
                    p += hossz
                ki.append(_Record(sor, nevek, i))
        self._rekordok = ki
        return ki

    # ------------------------------------------------------------------ shp
    def _shp_olvas(self):
        if self._alakzatok is not None:
            return self._alakzatok
        ki = []
        if not self.shp_ut:
            self._alakzatok = ki
            return ki
        with open(self.shp_ut, "rb") as f:
            adat = f.read()
        p, n = 100, 0
        while p + 8 <= len(adat):
            _, hossz = struct.unpack(">2i", adat[p:p + 8])
            tartalom = adat[p + 8:p + 8 + hossz * 2]
            p += 8 + hossz * 2
            ki.append(self._alakzat(tartalom, n))
            n += 1
        self._alakzatok = ki
        return ki

    @staticmethod
    def _alakzat(b, oid):
        if len(b) < 4:
            return Shape(NULL, oid=oid)
        st = struct.unpack("<i", b[:4])[0]
        if st == NULL:
            return Shape(NULL, oid=oid)
        if st in (POINT, POINTZ, POINTM):
            x, y = struct.unpack("<2d", b[4:20])
            z = [struct.unpack("<d", b[20:28])[0]] if st == POINTZ and len(b) >= 28 else []
            mo = 28 if st == POINTZ else 20
            m = [struct.unpack("<d", b[mo:mo + 8])[0]] if st in (POINTZ, POINTM) and len(b) >= mo + 8 else []
            return Shape(st, [[x, y]], [0], z, m, oid=oid)
        bbox = list(struct.unpack("<4d", b[4:36]))
        if st in (MULTIPOINT, MULTIPOINTZ, MULTIPOINTM):
            np = struct.unpack("<i", b[36:40])[0]
            pts = [list(struct.unpack("<2d", b[40 + 16 * i:56 + 16 * i])) for i in range(np)]
            o = 40 + 16 * np
            parts = [0]
        else:
            nparts, np = struct.unpack("<2i", b[36:44])
            parts = list(struct.unpack(f"<{nparts}i", b[44:44 + 4 * nparts]))
            o = 44 + 4 * nparts
            pts = [list(struct.unpack("<2d", b[o + 16 * i:o + 16 + 16 * i])) for i in range(np)]
            o += 16 * np
        z, m = [], []
        if st in (POLYLINEZ, POLYGONZ, MULTIPOINTZ, MULTIPATCH) and len(b) >= o + 16 + 8 * np:
            z = list(struct.unpack(f"<{np}d", b[o + 16:o + 16 + 8 * np]))
            o += 16 + 8 * np
        if st in (POLYLINEZ, POLYGONZ, MULTIPOINTZ, POLYLINEM, POLYGONM, MULTIPOINTM) and len(b) >= o + 16 + 8 * np:
            m = list(struct.unpack(f"<{np}d", b[o + 16:o + 16 + 8 * np]))
        return Shape(st, pts, parts, z, m, bbox, oid)

    # ------------------------------------------------------------------ a megszokott Reader-felület
    def __len__(self):
        if self.dbf_ut:
            return sum(1 for r in self._dbf_olvas() if r is not None)
        return len(self._shp_olvas())

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()

    def close(self):
        pass

    def record(self, i=0):
        return self._dbf_olvas()[i]

    def records(self):
        return [r for r in self._dbf_olvas() if r is not None]

    def iterRecords(self):
        return iter(self.records())

    def shape(self, i=0):
        return self._shp_olvas()[i]

    def shapes(self):
        return list(self._shp_olvas())

    def iterShapes(self):
        return iter(self._shp_olvas())

    def shapeRecords(self):
        return list(self.iterShapeRecords())

    def iterShapeRecords(self):
        rek = self._dbf_olvas() if self.dbf_ut else []
        for i, sh in enumerate(self._shp_olvas()):
            r = rek[i] if i < len(rek) else None
            if self.dbf_ut and r is None:
                continue                           # törölt rekord
            yield ShapeRecord(sh, r)
