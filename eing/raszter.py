# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Georeferált raszteres háttér a rajzlapon (ortofotó, szkennelt térkép): TIFF / GeoTIFF, JPG, PNG, BMP.

A georeferálás a kép melletti világfájlból (.tfw, .jgw, .pgw, .bpw, .wld, vagy <kép>.<kiterjesztés>w) vagy a GeoTIFF
címkéiből (ModelPixelScale, ModelTiepoint) jön; a koordináták a rajz rendszerében (EOV: Y kelet, X észak) értendők.
Elforgatott világfájl (B, D ≠ 0) esetén a kép a befoglalójával, elforgatás nélkül jelenik meg (figyelmeztetéssel)."""
import os

VILAGFAJL = {".tif": ".tfw", ".tiff": ".tfw", ".jpg": ".jgw", ".jpeg": ".jgw", ".png": ".pgw", ".bmp": ".bpw"}


def _vilagfajl(ut):
    alap, kit = os.path.splitext(ut)
    jeloltek = [alap + VILAGFAJL.get(kit.lower(), ".wld"), alap + kit + "w", alap + ".wld"]
    for j in jeloltek:
        for v in (j, j.upper(), j.lower()):
            if os.path.isfile(v):
                return v
    return None


class Raszter:
    def __init__(self, ut):
        from PIL import Image
        Image.MAX_IMAGE_PIXELS = None                         # nagy ortofotók
        self.ut = ut
        self.kep = Image.open(ut)
        self.figyelmeztetes = ""
        vf = _vilagfajl(ut)
        if vf:
            sz = [float(x.replace(",", ".")) for x in open(vf, encoding="utf-8", errors="replace").read().split()[:6]]
            a, d, b, e, c, f = sz
            if abs(b) > 1e-12 or abs(d) > 1e-12:
                self.figyelmeztetes = "A világfájl elforgatást is tartalmaz; a kép elforgatás nélkül jelenik meg."
        else:
            tags = getattr(self.kep, "tag_v2", {}) or {}
            skala, kotes = tags.get(33550), tags.get(33922)
            if not (skala and kotes):
                raise ValueError("A képhez nem található georeferálás (világfájl vagy GeoTIFF-címke).")
            a, e = float(skala[0]), -float(skala[1])
            i, j, _, x, y, _ = [float(v) for v in kotes[:6]]
            c, f = x - i * a + a / 2, y - j * e + e / 2          # a bal felső képpont KÖZEPE, mint a világfájlban
        self.a, self.e, self.c, self.f = a, e, c, f
        w, h = self.kep.size
        # befoglaló a képpontok széleivel
        self.e0, self.n1 = c - a / 2, f - e / 2
        self.e1, self.n0 = self.e0 + w * a, self.n1 + h * e
        if self.kep.mode not in ("RGB", "RGBA", "L"):
            self.kep = self.kep.convert("RGB")
        self.lathato = True
        self.halvanyitas = 0.0                                # 0: eredeti, 1: fehér

    def befoglalo(self):
        return (min(self.e0, self.e1), min(self.n0, self.n1), max(self.e0, self.e1), max(self.n0, self.n1))

    def kivagas(self, e0, e1, n0, n1, kep_szel, kep_mag):
        """A nézet (e0..e1, n0..n1 → kep_szel × kep_mag képpont) és a kép közös része, a vászon méretére
        nagyítva: (PIL kép, bal képpont, felső képpont) vagy None."""
        be0, bn0, be1, bn1 = self.befoglalo()
        ke0, ke1, kn0, kn1 = max(e0, be0), min(e1, be1), max(n0, bn0), min(n1, bn1)
        if ke0 >= ke1 or kn0 >= kn1:
            return None
        w, h = self.kep.size
        px0 = (ke0 - self.e0) / self.a
        px1 = (ke1 - self.e0) / self.a
        py0 = (self.n1 - kn1) / -self.e
        py1 = (self.n1 - kn0) / -self.e
        box = (max(0, int(px0)), max(0, int(py0)), min(w, int(px1) + 1), min(h, int(py1) + 1))
        if box[2] <= box[0] or box[3] <= box[1]:
            return None
        sx = kep_szel / (e1 - e0)
        cel_w = max(1, int(round((ke1 - ke0) * sx)))
        cel_h = max(1, int(round((kn1 - kn0) * sx)))
        if cel_w * cel_h > 25_000_000:
            return None
        from PIL import Image
        resz = self.kep.crop(box).resize((cel_w, cel_h), Image.BILINEAR if cel_w < box[2] - box[0] else Image.NEAREST)
        if self.halvanyitas > 0:
            feher = Image.new(resz.mode, resz.size, 255 if resz.mode == "L" else (255,) * len(resz.mode))
            resz = Image.blend(resz, feher, self.halvanyitas)
        x = (ke0 - e0) * sx
        y = (n1 - kn1) * sx
        return resz, x, y
