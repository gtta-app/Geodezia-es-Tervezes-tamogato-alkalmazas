# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""A rajzlap szalagjának ikonjai – a program rajzolja őket (képfájl nélkül), a téma színével, élsimítással.

ikon(nev, meret, szin) → ImageTk.PhotoImage (gyorsítótárazva). A rajz egy 24×24-es rácson van megadva; a kép 4×-es
felbontásban készül és kicsinyítve lesz éles."""
import math

_CACHE = {}
NAGY, KICSI = 28, 16


def _rajzolok():
    """Ikonnév → rajzoló függvény (d: ImageDraw, k: lépték, s: szín, a: kiemelő szín)."""
    def vonal(d, k, s, a, pts, w=1.6, zart=False):
        p = [(x * k, y * k) for x, y in pts]
        if zart:
            p = p + [p[0]]
        d.line(p, fill=s, width=max(1, int(w * k)), joint="curve")

    def pont(d, k, s, x, y, r=1.6):
        d.ellipse([(x - r) * k, (y - r) * k, (x + r) * k, (y + r) * k], fill=s)

    def kor(d, k, s, x, y, r, w=1.6):
        d.ellipse([(x - r) * k, (y - r) * k, (x + r) * k, (y + r) * k], outline=s, width=max(1, int(w * k)))

    def iv(d, k, s, x, y, r, a0, a1, w=1.6):
        d.arc([(x - r) * k, (y - r) * k, (x + r) * k, (y + r) * k], a0, a1, fill=s, width=max(1, int(w * k)))

    def nyil(d, k, s, x0, y0, x1, y1, w=1.5):
        vonal(d, k, s, None, [(x0, y0), (x1, y1)], w)
        sz = math.atan2(y1 - y0, x1 - x0)
        for e in (2.6, -2.6):
            vonal(d, k, s, None, [(x1, y1), (x1 - 4 * math.cos(sz + e / 6), y1 - 4 * math.sin(sz + e / 6))], w)

    R = {}
    R["vonal"] = lambda d, k, s, a: (vonal(d, k, s, a, [(4, 20), (20, 4)], 2), pont(d, k, a, 4, 20, 2.2), pont(d, k, a, 20, 4, 2.2))
    R["tortvonal"] = lambda d, k, s, a: (vonal(d, k, s, a, [(3, 19), (9, 7), (15, 15), (21, 5)], 1.8),
                                         [pont(d, k, a, x, y, 1.9) for x, y in ((3, 19), (9, 7), (15, 15), (21, 5))])
    R["sokszog"] = lambda d, k, s, a: (vonal(d, k, s, a, [(5, 20), (3, 10), (12, 3), (21, 9), (18, 20)], 1.8, True),)
    R["teglalap"] = lambda d, k, s, a: (vonal(d, k, s, a, [(3, 6), (21, 6), (21, 18), (3, 18)], 1.8, True),
                                        pont(d, k, a, 3, 6, 2), pont(d, k, a, 21, 18, 2))
    R["kor"] = lambda d, k, s, a: (kor(d, k, s, 12, 12, 8.5, 1.8), pont(d, k, a, 12, 12, 1.6))
    R["iv"] = lambda d, k, s, a: (iv(d, k, s, 12, 15, 9, 180, 360, 1.8), pont(d, k, a, 3, 15, 2), pont(d, k, a, 21, 15, 2))
    R["pont"] = lambda d, k, s, a: (kor(d, k, s, 12, 12, 5, 1.4), pont(d, k, a, 12, 12, 2.2))
    R["szoveg"] = lambda d, k, s, a: (vonal(d, k, s, a, [(5, 20), (12, 4), (19, 20)], 2.2), vonal(d, k, s, a, [(8, 14), (16, 14)], 1.8))
    R["meret"] = lambda d, k, s, a: (vonal(d, k, s, a, [(3, 14), (21, 14)], 1.4), vonal(d, k, s, a, [(3, 8), (3, 20)], 1.2),
                                     vonal(d, k, s, a, [(21, 8), (21, 20)], 1.2), vonal(d, k, a, a, [(8, 9), (16, 9)], 1.4))
    R["torol"] = lambda d, k, s, a: (vonal(d, k, s, a, [(6, 7), (18, 7), (17, 21), (7, 21)], 1.6, True),
                                     vonal(d, k, s, a, [(4, 7), (20, 7)], 1.8), vonal(d, k, s, a, [(9, 4), (15, 4)], 1.8),
                                     vonal(d, k, a, a, [(10, 11), (10, 18)], 1.4), vonal(d, k, a, a, [(14, 11), (14, 18)], 1.4))
    R["mozgat"] = lambda d, k, s, a: (nyil(d, k, s, 12, 12, 12, 3), nyil(d, k, s, 12, 12, 12, 21), nyil(d, k, s, 12, 12, 3, 12),
                                      nyil(d, k, s, 12, 12, 21, 12), pont(d, k, a, 12, 12, 2))
    R["masol"] = lambda d, k, s, a: (vonal(d, k, s, a, [(3, 3), (14, 3), (14, 14), (3, 14)], 1.6, True),
                                     vonal(d, k, a, a, [(9, 9), (21, 9), (21, 21), (9, 21)], 1.6, True))
    R["forgat"] = lambda d, k, s, a: (iv(d, k, s, 12, 12, 8, 40, 330, 1.8), nyil(d, k, a, 18, 5, 19.5, 7.5), pont(d, k, a, 12, 12, 1.6))
    R["tukroz"] = lambda d, k, s, a: (vonal(d, k, a, a, [(12, 2), (12, 22)], 1.2),
                                      vonal(d, k, s, a, [(3, 18), (9, 6), (9, 18)], 1.6, True),
                                      vonal(d, k, s, a, [(21, 18), (15, 6), (15, 18)], 1.6, True))
    R["leptek"] = lambda d, k, s, a: (vonal(d, k, s, a, [(3, 13), (11, 13), (11, 21), (3, 21)], 1.4, True),
                                      vonal(d, k, a, a, [(3, 3), (21, 3), (21, 21)], 1.6), nyil(d, k, s, 9, 15, 18, 6))
    R["eltol"] = lambda d, k, s, a: (vonal(d, k, s, a, [(3, 20), (20, 3)], 1.8), vonal(d, k, a, a, [(7, 22), (22, 7)], 1.6))
    R["vag"] = lambda d, k, s, a: (vonal(d, k, s, a, [(12, 2), (12, 22)], 1.6), vonal(d, k, s, a, [(2, 12), (12, 12)], 1.8),
                                   vonal(d, k, a, a, [(14, 12), (22, 12)], 1.2))
    R["hosszabbit"] = lambda d, k, s, a: (vonal(d, k, s, a, [(20, 2), (20, 22)], 1.6), vonal(d, k, s, a, [(2, 12), (11, 12)], 1.8),
                                          nyil(d, k, a, 11, 12, 19, 12))
    R["letor"] = lambda d, k, s, a: (vonal(d, k, s, a, [(4, 21), (4, 11)], 1.8), iv(d, k, a, 14, 11, 10, 180, 270, 1.8),
                                     vonal(d, k, s, a, [(14, 1), (21, 1)], 1.8))
    R["felbont"] = lambda d, k, s, a: (vonal(d, k, s, a, [(3, 20), (8, 8)], 1.8), vonal(d, k, s, a, [(11, 6), (18, 6)], 1.8),
                                       vonal(d, k, s, a, [(20, 9), (20, 20)], 1.8), pont(d, k, a, 9, 7, 1.6), pont(d, k, a, 19, 7, 1.6))
    R["tm"] = lambda d, k, s, a: (vonal(d, k, s, a, [(3, 20), (12, 12), (21, 20)], 1.6), pont(d, k, a, 12, 12, 2.4),
                                  nyil(d, k, a, 12, 12, 12, 3))
    R["tb"] = lambda d, k, s, a: (vonal(d, k, s, a, [(3, 18), (21, 18)], 1.6), pont(d, k, a, 12, 18, 2.4),
                                  vonal(d, k, a, a, [(12, 3), (12, 11)], 1.8), vonal(d, k, a, a, [(8, 7), (16, 7)], 1.8))
    R["tt"] = lambda d, k, s, a: (vonal(d, k, s, a, [(3, 18), (21, 18)], 1.6), pont(d, k, s, 12, 18, 2.4),
                                  vonal(d, k, a, a, [(8, 4), (16, 12)], 1.8), vonal(d, k, a, a, [(16, 4), (8, 12)], 1.8))
    R["tavolsag"] = lambda d, k, s, a: (vonal(d, k, s, a, [(3, 16), (21, 16)], 1.6), pont(d, k, a, 3, 16, 2.2), pont(d, k, a, 21, 16, 2.2),
                                        [vonal(d, k, s, a, [(x, 16), (x, 12)], 1.1) for x in (7, 11, 15, 19)])
    R["terulet"] = lambda d, k, s, a: (vonal(d, k, s, a, [(4, 19), (6, 6), (18, 4), (20, 18)], 1.6, True),
                                       vonal(d, k, a, a, [(8, 16), (16, 8)], 1.2), vonal(d, k, a, a, [(8, 11), (11, 8)], 1.2),
                                       vonal(d, k, a, a, [(13, 16), (17, 12)], 1.2))
    R["azonosit"] = lambda d, k, s, a: (pont(d, k, a, 9, 15, 2.4), vonal(d, k, s, a, [(9, 3), (9, 21)], 1.1),
                                        vonal(d, k, s, a, [(2, 15), (21, 15)], 1.1), vonal(d, k, s, a, [(13, 5), (21, 5)], 1.6),
                                        vonal(d, k, s, a, [(13, 9), (19, 9)], 1.6))
    R["lista"] = lambda d, k, s, a: ([vonal(d, k, s, a, [(8, y), (21, y)], 1.6) for y in (6, 12, 18)],
                                     [pont(d, k, a, 4, y, 1.8) for y in (6, 12, 18)])
    R["ablak"] = lambda d, k, s, a: (kor(d, k, s, 10, 10, 6.5, 1.8), vonal(d, k, s, a, [(15, 15), (21, 21)], 2.4),
                                     vonal(d, k, a, a, [(7, 10), (13, 10)], 1.4), vonal(d, k, a, a, [(10, 7), (10, 13)], 1.4))
    R["_teljes"] = lambda d, k, s, a: ([vonal(d, k, s, a, pts, 1.8) for pts in (((3, 8), (3, 3), (8, 3)), ((16, 3), (21, 3), (21, 8)),
                                                                                  ((21, 16), (21, 21), (16, 21)), ((8, 21), (3, 21), (3, 16)))],
                                       vonal(d, k, a, a, [(8, 8), (16, 8), (16, 16), (8, 16)], 1.4, True))
    R["_elozo"] = lambda d, k, s, a: (iv(d, k, s, 13, 13, 8, 200, 450, 1.8), nyil(d, k, a, 6, 9, 5, 14))
    R["_retegek"] = lambda d, k, s, a: (vonal(d, k, a, a, [(12, 4), (21, 9), (12, 14), (3, 9)], 1.5, True),
                                        vonal(d, k, s, a, [(3, 13), (12, 18), (21, 13)], 1.5),
                                        vonal(d, k, s, a, [(3, 17), (12, 22), (21, 17)], 1.5))
    R["_tulajdonsag"] = lambda d, k, s, a: (vonal(d, k, s, a, [(4, 3), (20, 3), (20, 21), (4, 21)], 1.5, True),
                                            [vonal(d, k, s, a, [(7, y), (11, y)], 1.4) for y in (8, 12, 16)],
                                            [vonal(d, k, a, a, [(13, y), (17, y)], 1.4) for y in (8, 12, 16)])
    R["_nyomtat"] = lambda d, k, s, a: (vonal(d, k, s, a, [(3, 9), (21, 9), (21, 17), (3, 17)], 1.6, True),
                                        vonal(d, k, s, a, [(7, 9), (7, 3), (17, 3), (17, 9)], 1.4),
                                        vonal(d, k, a, a, [(7, 14), (17, 14), (17, 21), (7, 21)], 1.4, True))
    R["_kepernyo"] = lambda d, k, s, a: (nyil(d, k, s, 9, 9, 3, 3), nyil(d, k, s, 15, 9, 21, 3), nyil(d, k, s, 9, 15, 3, 21),
                                         nyil(d, k, s, 15, 15, 21, 21), vonal(d, k, a, a, [(9, 9), (15, 9), (15, 15), (9, 15)], 1.3, True))
    # ---- E-ING műveletek
    def telek(d, k, s, a, x0=3, y0=4, x1=21, y1=20):
        vonal(d, k, s, a, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], 1.6, True)
    R["@felosztas"] = lambda d, k, s, a: (telek(d, k, s, a), vonal(d, k, a, a, [(12, 2), (12, 22)], 2))
    R["@egyesites"] = lambda d, k, s, a: (telek(d, k, s, a), vonal(d, k, a, a, [(12, 4), (12, 20)], 1.2),
                                          vonal(d, k, a, a, [(9, 12), (15, 12)], 2), vonal(d, k, a, a, [(12, 9), (12, 15)], 2))
    R["@hatarrendezes"] = lambda d, k, s, a: (telek(d, k, s, a), vonal(d, k, a, a, [(10, 4), (14, 20)], 2),
                                              nyil(d, k, s, 6, 12, 10, 12, 1.2))
    R["@osztas"] = lambda d, k, s, a: (telek(d, k, s, a), vonal(d, k, a, a, [(9, 4), (9, 20)], 1.4),
                                       vonal(d, k, a, a, [(15, 4), (15, 20)], 1.4))
    R["@muvelesi_ag"] = lambda d, k, s, a: (telek(d, k, s, a), [vonal(d, k, a, a, [(x, 20), (x + 6, 13)], 1.1) for x in (5, 10, 15)],
                                            vonal(d, k, s, a, [(3, 12), (21, 12)], 1.2))
    R["@hrsz"] = lambda d, k, s, a: (telek(d, k, s, a), vonal(d, k, a, a, [(7, 15), (17, 9)], 1.8),
                                     vonal(d, k, a, a, [(7, 9), (11, 9)], 1.6), vonal(d, k, a, a, [(13, 15), (17, 15)], 1.6))
    R["@adatok"] = lambda d, k, s, a: (vonal(d, k, s, a, [(4, 3), (20, 3), (20, 21), (4, 21)], 1.5, True),
                                       [vonal(d, k, s, a, [(7, y), (10, y)], 1.4) for y in (8, 12, 16)],
                                       [vonal(d, k, a, a, [(12, y), (17, y)], 1.4) for y in (8, 12, 16)])
    R["@epulet"] = lambda d, k, s, a: (vonal(d, k, s, a, [(4, 11), (12, 4), (20, 11), (20, 20), (4, 20)], 1.6, True),
                                       vonal(d, k, a, a, [(12, 11), (12, 18)], 1.8), vonal(d, k, a, a, [(8.5, 14.5), (15.5, 14.5)], 1.8))
    R["@epulet_torol"] = lambda d, k, s, a: (vonal(d, k, s, a, [(4, 11), (12, 4), (20, 11), (20, 20), (4, 20)], 1.6, True),
                                             vonal(d, k, a, a, [(9, 12), (15, 18)], 1.8), vonal(d, k, a, a, [(15, 12), (9, 18)], 1.8))
    R["ck"] = lambda d, k, s, a: (kor(d, k, s, 12, 11, 6, 1.6), pont(d, k, a, 12, 11, 2), vonal(d, k, s, a, [(12, 17), (12, 22)], 1.4),
                                  vonal(d, k, a, a, [(17, 19), (23, 19)], 1.6), vonal(d, k, a, a, [(20, 16), (20, 22)], 1.6))
    R["ckm"] = lambda d, k, s, a: (kor(d, k, s, 7, 8, 4.5, 1.4), pont(d, k, a, 7, 8, 1.6), nyil(d, k, a, 10, 12, 19, 20, 1.6))
    R["@vezetekjog"] = lambda d, k, s, a: (vonal(d, k, s, a, [(2, 8), (22, 8)], 1.0), vonal(d, k, s, a, [(2, 16), (22, 16)], 1.0),
                                           vonal(d, k, a, a, [(2, 12), (22, 12)], 1.8),
                                           vonal(d, k, s, a, [(9, 3), (9, 21)], 1.2), vonal(d, k, s, a, [(16, 3), (16, 21)], 1.2))
    R["@vj_attekinto"] = lambda d, k, s, a: (vonal(d, k, s, a, [(3, 3), (13, 3), (13, 13), (3, 13)], 1.3, True),
                                             vonal(d, k, s, a, [(11, 11), (21, 11), (21, 21), (11, 21)], 1.3, True),
                                             vonal(d, k, a, a, [(4, 19), (20, 5)], 1.6))
    R["@vj_szetoszt"] = lambda d, k, s, a: (vonal(d, k, a, a, [(3, 12), (21, 12)], 1.6),
                                            vonal(d, k, s, a, [(3, 3), (10, 3), (10, 9), (3, 9)], 1.2, True),
                                            vonal(d, k, s, a, [(14, 15), (21, 15), (21, 21), (14, 21)], 1.2, True))
    R["@ck_torol"] = lambda d, k, s, a: (kor(d, k, s, 11, 11, 6, 1.6), pont(d, k, s, 11, 11, 1.8),
                                         vonal(d, k, a, a, [(16, 16), (22, 22)], 1.8), vonal(d, k, a, a, [(22, 16), (16, 22)], 1.8))
    R["@arva"] = lambda d, k, s, a: (vonal(d, k, s, a, [(3, 18), (12, 18)], 1.4), pont(d, k, s, 3, 18, 2), pont(d, k, s, 12, 18, 2),
                                     kor(d, k, a, 18, 8, 3.5, 1.6), vonal(d, k, a, a, [(14, 4), (22, 12)], 1.4))
    R["@ellenoriz"] = lambda d, k, s, a: (kor(d, k, s, 12, 12, 9, 1.6), vonal(d, k, a, a, [(7, 12), (11, 16), (17, 8)], 2.2))
    R["@kovetkezo"] = lambda d, k, s, a: (vonal(d, k, s, a, [(5, 5), (5, 19)], 1.6), nyil(d, k, a, 8, 12, 20, 12, 2),
                                          pont(d, k, s, 5, 12, 2))
    R["@import"] = lambda d, k, s, a: (vonal(d, k, s, a, [(4, 10), (4, 20), (20, 20), (20, 10)], 1.6), nyil(d, k, a, 12, 3, 12, 15, 1.8))
    R["@rt_terkep"] = lambda d, k, s, a: (vonal(d, k, s, a, [(3, 6), (9, 3), (15, 6), (21, 3), (21, 18), (15, 21), (9, 18), (3, 21)], 1.4, True),
                                          vonal(d, k, a, a, [(9, 3), (9, 18)], 1.1), vonal(d, k, a, a, [(15, 6), (15, 21)], 1.1))
    R["@rt_vazrajz"] = lambda d, k, s, a: (telek(d, k, s, a), vonal(d, k, a, a, [(12, 4), (12, 20)], 1.4),
                                           [pont(d, k, a, x, y, 1.6) for x, y in ((3, 4), (21, 4), (21, 20), (3, 20), (12, 4), (12, 20))])
    R["@rt_vazlat"] = lambda d, k, s, a: (telek(d, k, s, a), vonal(d, k, a, a, [(6, 15), (18, 15)], 1.1),
                                          vonal(d, k, a, a, [(6, 13), (6, 17)], 1.1), vonal(d, k, a, a, [(18, 13), (18, 17)], 1.1),
                                          vonal(d, k, a, a, [(9, 9), (15, 9)], 1.4))
    R["@vazrajz"] = lambda d, k, s, a: (vonal(d, k, s, a, [(5, 2), (15, 2), (20, 7), (20, 22), (5, 22)], 1.5, True),
                                        vonal(d, k, s, a, [(15, 2), (15, 7), (20, 7)], 1.2), vonal(d, k, a, a, [(8, 12), (17, 12)], 1.4),
                                        vonal(d, k, a, a, [(8, 16), (17, 16)], 1.4), vonal(d, k, a, a, [(12, 9), (12, 19)], 1.4))
    R["@vazlat"] = lambda d, k, s, a: (vonal(d, k, s, a, [(3, 4), (21, 4), (21, 20), (3, 20)], 1.5, True),
                                       vonal(d, k, s, a, [(6, 16), (11, 8), (18, 11), (15, 17), (6, 16)], 1.2),
                                       kor(d, k, a, 11, 8, 1.6, 1.4), kor(d, k, a, 18, 11, 1.6, 1.4),
                                       vonal(d, k, a, a, [(6, 16), (18, 11)], 1.0))
    R["@beadas"] = lambda d, k, s, a: (vonal(d, k, s, a, [(3, 8), (21, 8), (21, 21), (3, 21)], 1.5, True),
                                       vonal(d, k, s, a, [(3, 8), (7, 3), (17, 3), (21, 8)], 1.3),
                                       vonal(d, k, a, a, [(12, 11), (12, 18)], 1.6), vonal(d, k, a, a, [(9, 15), (12, 18), (15, 15)], 1.6))
    R["@kituzes"] = lambda d, k, s, a: (vonal(d, k, s, a, [(12, 3), (12, 15)], 1.6), vonal(d, k, s, a, [(9, 15), (12, 21), (15, 15), (9, 15)], 1.3),
                                        kor(d, k, a, 12, 6, 3, 1.4), vonal(d, k, a, a, [(3, 21), (21, 21)], 1.2))
    R["@koord"] = lambda d, k, s, a: (vonal(d, k, s, a, [(4, 3), (20, 3), (20, 21), (4, 21)], 1.5, True),
                                      vonal(d, k, s, a, [(9, 3), (9, 21)], 1.1),
                                      [vonal(d, k, a, a, [(11, y), (18, y)], 1.3) for y in (7, 11, 15, 19)],
                                      [vonal(d, k, a, a, [(6, y), (7.5, y)], 1.3) for y in (7, 11, 15, 19)])
    R["@ment"] = lambda d, k, s, a: (vonal(d, k, s, a, [(3, 3), (18, 3), (21, 6), (21, 21), (3, 21)], 1.6, True),
                                     vonal(d, k, a, a, [(7, 3), (7, 9), (16, 9), (16, 3)], 1.4),
                                     vonal(d, k, s, a, [(7, 21), (7, 14), (17, 14), (17, 21)], 1.4))
    R["@dxf"] = lambda d, k, s, a: (vonal(d, k, s, a, [(5, 2), (15, 2), (20, 7), (20, 22), (5, 22)], 1.5, True),
                                    vonal(d, k, a, a, [(8, 18), (11, 11), (14, 15), (17, 9)], 1.6))
    # ---- pontok és méretek
    def meretjel(d, k, s, a, szin2):
        vonal(d, k, s, a, [(3, 16), (21, 16)], 1.3)
        vonal(d, k, s, a, [(3, 11), (3, 21)], 1.1)
        vonal(d, k, s, a, [(21, 11), (21, 21)], 1.1)
        return szin2
    R["meret_mert"] = lambda d, k, s, a: (meretjel(d, k, s, a, a), vonal(d, k, a, a, [(7, 10), (17, 10)], 1.6),
                                          pont(d, k, a, 12, 5, 1.8))
    R["meret_atvett"] = lambda d, k, s, a: (meretjel(d, k, s, a, a), vonal(d, k, a, a, [(8, 4), (7, 4), (7, 12), (8, 12)], 1.4),
                                            vonal(d, k, a, a, [(16, 4), (17, 4), (17, 12), (16, 12)], 1.4),
                                            vonal(d, k, a, a, [(10, 8), (14, 8)], 1.4))
    R["meret_kit"] = lambda d, k, s, a: (meretjel(d, k, s, a, a), vonal(d, k, a, a, [(12, 2), (12, 11)], 1.6),
                                         vonal(d, k, a, a, [(8, 5), (12, 11), (16, 5)], 1.4))
    R["@hatarok"] = lambda d, k, s, a: (vonal(d, k, s, a, [(3, 20), (3, 9), (21, 9), (21, 20)], 1.6),
                                        vonal(d, k, a, a, [(3, 4), (21, 4)], 1.3), vonal(d, k, a, a, [(3, 2), (3, 6)], 1.1),
                                        vonal(d, k, a, a, [(21, 2), (21, 6)], 1.1))
    R["@ortogonalis"] = lambda d, k, s, a: (vonal(d, k, s, a, [(2, 19), (22, 19)], 1.6), pont(d, k, a, 15, 7, 2.2),
                                            vonal(d, k, a, a, [(15, 7), (15, 19)], 1.2), vonal(d, k, a, a, [(15, 16), (12, 16), (12, 19)], 1.0))
    R["@meretforma"] = lambda d, k, s, a: (vonal(d, k, s, a, [(3, 19), (21, 19)], 1.3), vonal(d, k, a, a, [(6, 4), (4, 9), (6, 14)], 1.5),
                                           vonal(d, k, a, a, [(18, 4), (20, 9), (18, 14)], 1.5), vonal(d, k, s, a, [(9, 9), (15, 9)], 1.5))
    R["@mert_be"] = lambda d, k, s, a: ([pont(d, k, a, x, y, 1.8) for x, y in ((5, 6), (13, 9), (8, 15), (18, 17))],
                                        nyil(d, k, s, 19, 3, 19, 11, 1.4), vonal(d, k, s, a, [(15, 21), (23, 21)], 1.2))
    R["@azonositas"] = lambda d, k, s, a: (vonal(d, k, s, a, [(3, 4), (21, 4), (21, 20), (3, 20)], 1.4, True),
                                           vonal(d, k, s, a, [(12, 4), (12, 20)], 1.1),
                                           [vonal(d, k, a, a, [(5, y), (10, y)], 1.3) for y in (9, 14)],
                                           [vonal(d, k, a, a, [(14, y), (19, y)], 1.3) for y in (9, 14)])
    R["@atszamoz"] = lambda d, k, s, a: (vonal(d, k, s, a, [(4, 5), (4, 11)], 1.6), vonal(d, k, s, a, [(2.5, 6.5), (4, 5)], 1.4),
                                         nyil(d, k, a, 8, 8, 15, 8, 1.4), vonal(d, k, a, a, [(17, 6), (20, 5), (20, 11)], 1.6),
                                         vonal(d, k, s, a, [(3, 17), (21, 17)], 1.1), pont(d, k, a, 12, 17, 2))
    R["@pontkod"] = lambda d, k, s, a: (pont(d, k, a, 6, 17, 2.4), vonal(d, k, s, a, [(10, 7), (21, 7), (21, 13), (10, 13)], 1.3, True),
                                        vonal(d, k, a, a, [(12, 10), (19, 10)], 1.2), vonal(d, k, s, a, [(6, 17), (10, 13)], 1.1))
    R["@felirat_auto"] = lambda d, k, s, a: (pont(d, k, s, 7, 15, 2), pont(d, k, s, 15, 12, 2),
                                             vonal(d, k, a, a, [(9, 9), (13, 9)], 1.5), vonal(d, k, a, a, [(17, 7), (21, 7)], 1.5),
                                             vonal(d, k, a, a, [(9, 20), (14, 20)], 1.5))
    R["_visszavon"] = lambda d, k, s, a: (iv(d, k, s, 13, 13, 7, 180, 420, 1.8), nyil(d, k, a, 7, 13, 6, 17))
    R["_ujra"] = lambda d, k, s, a: (iv(d, k, s, 11, 13, 7, 120, 360, 1.8), nyil(d, k, a, 17, 13, 18, 17))
    return R


_R = None


def nevek():
    global _R
    if _R is None:
        _R = _rajzolok()
    return list(_R)


def kep(nev, meret=NAGY, szin="#1b1b1b", kiemelo="#005fb8"):
    """PIL RGBA kép (teszthez, exporthoz)."""
    global _R
    if _R is None:
        _R = _rajzolok()
    from PIL import Image, ImageDraw
    n = 4
    im = Image.new("RGBA", (24 * n, 24 * n), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    f = _R.get(nev)
    if f is None:                                       # ismeretlen parancs: üres négyzet
        d.rectangle([3 * n, 3 * n, 21 * n, 21 * n], outline=szin, width=2 * n)
    else:
        f(d, n, szin, kiemelo)
    return im.resize((meret, meret), Image.LANCZOS)


def ikon(nev, meret=NAGY, szin="#1b1b1b", kiemelo="#005fb8"):
    """Tk-kép (gyorsítótárazva; témaváltáskor más színnel új kép készül)."""
    import tkinter as tk
    gyoker = tk._default_root                        # a kép a Tk-példányhoz tartozik: új ablaknál (pl. újraindítás) új kép
    k = (id(gyoker), nev, meret, szin, kiemelo)
    kep_ = _CACHE.get(k)
    try:
        if kep_ is not None and str(kep_) in gyoker.image_names():
            return kep_
    except Exception:
        pass
    from PIL import ImageTk
    _CACHE[k] = ImageTk.PhotoImage(kep(nev, meret, szin, kiemelo))
    return _CACHE[k]
