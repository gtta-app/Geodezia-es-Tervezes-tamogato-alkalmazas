# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""A rajzlap CAD-motorja (eing/cad.py): rajzelemek és geometriai műveletek."""
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import math, sys
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, PROJ)
from eing import cad as C

hibak = []


def ell(felt, szoveg):
    print(("ok   " if felt else "HIBA ") + szoveg)
    if not felt:
        hibak.append(szoveg)


def kozel(p, q, t=1e-6):
    return math.dist(p, q) < t


# ---- alap
r = C.teglalap((0, 0), (10, 5))
ell(abs(C.terulet(r) - 50) < 1e-9 and abs(C.hossz(r) - 30) < 1e-9, "téglalap: terület 50, kerület 30")
k = C.kor((0, 0), 2)
ell(abs(C.terulet(k) - math.pi * 4) < 1e-9, "kör területe")
i = C.iv_3pontbol((2, 0), (0, 2), (-2, 0))
ell(abs(i["r"] - 2) < 1e-9 and abs(i["a0"] - 0) < 1e-9 and abs(i["a1"] - 180) < 1e-9, f"ív 3 pontból ({i['a0']}, {i['a1']})")
i2 = C.iv_3pontbol((-2, 0), (0, 2), (2, 0))
ell(abs(i2["a0"] - 0) < 1e-9 and abs(i2["a1"] - 180) < 1e-9, "ív 3 pontból (fordított sorrend)")
try:
    C.iv_3pontbol((0, 0), (1, 1), (2, 2))
    ell(False, "egy egyenesen lévő pontok elutasítása")
except ValueError:
    ell(True, "egy egyenesen lévő pontok elutasítása")

# ---- transzformációk
v = C.vonal([(0, 0), (10, 0)])
C.transzformal(v, C.forgato((0, 0), 90))
ell(kozel(v["p"][1], (0, 10)), "forgatás 90°")
C.transzformal(v, C.mozgato(5, 1))
ell(kozel(v["p"][0], (5, 1)) and kozel(v["p"][1], (5, 11)), "mozgatás")
t = C.vonal([(1, 1), (3, 1)])
C.transzformal(t, C.tukrozo((0, 0), (0, 10)), tukor=True)
ell(kozel(t["p"][0], (-1, 1)) and kozel(t["p"][1], (-3, 1)), "tükrözés az É-D tengelyre")
kk = C.kor((2, 0), 1)
C.transzformal(kk, C.leptekezo((0, 0), 2), k=2)
ell(kozel(kk["c"], (4, 0)) and abs(kk["r"] - 2) < 1e-9, "lépték (kör)")
ii = C.iv((0, 0), 1, 0, 90)
C.transzformal(ii, C.tukrozo((0, 0), (0, 1)), tukor=True)
ell(abs(ii["a0"] - 90) < 1e-6 and abs(ii["a1"] - 180) < 1e-6, f"ív tükrözése ({ii['a0']}, {ii['a1']})")

# ---- párhuzamos eltolás
v = C.vonal([(0, 0), (10, 0)])
e = C.eltol(v, 2, (5, 3))
ell(kozel(e["p"][0], (0, 2)) and kozel(e["p"][1], (10, 2)), "eltolás balra (északra) 2 m")
e = C.eltol(v, 2, (5, -3))
ell(kozel(e["p"][0], (0, -2)) and kozel(e["p"][1], (10, -2)), "eltolás jobbra, az eredeti iránnyal")
e = C.eltol(C.teglalap((0, 0), (10, 10)), 1, (5, 5))
ell(abs(C.terulet(e) - 64) < 1e-6, "zárt alakzat befelé 1 m (64 m²)")
e = C.eltol(C.teglalap((0, 0), (10, 10)), 1, (20, 5))
ell(abs(C.terulet(e) - 144) < 1e-6, "zárt alakzat kifelé 1 m (144 m², éles sarok)")
e = C.eltol(C.kor((0, 0), 5), 1, (0, 0))
ell(abs(e["r"] - 4) < 1e-9, "kör befelé")

# ---- vágás
h = C.vonal([(0, 0), (10, 0)])
f1, f2 = C.vonal([(3, -1), (3, 1)]), C.vonal([(7, -1), (7, 1)])
ki = C.vag(h, [f1, f2], (5, 0.1))
ell(len(ki) == 2 and kozel(ki[0]["p"][-1], (3, 0)) and kozel(ki[1]["p"][0], (7, 0)), "vágás két él között (két darab marad)")
ki = C.vag(h, [f1, f2], (1, 0))
ell(len(ki) == 1 and kozel(ki[0]["p"][0], (3, 0)) and kozel(ki[0]["p"][-1], (10, 0)), "vágás a végén")
r = C.teglalap((0, 0), (10, 10))
vag = C.vonal([(5, -1), (5, 11)])
ki = C.vag(r, [vag], (8, 0))
ell(len(ki) == 1 and abs(C.hossz(ki[0]) - 20) < 1e-6 and not ki[0]["zart"] and kozel(ki[0]["p"][0], (5, 10))
    and kozel(ki[0]["p"][-1], (5, 0)), f"zárt alakzat vágása: a bal fele marad (20 m, {C.hossz(ki[0]) if ki else None})")
ki = C.vag(r, [vag], (2, 0))
ell(len(ki) == 1 and abs(C.hossz(ki[0]) - 20) < 1e-6 and kozel(ki[0]["p"][0], (5, 0)) and kozel(ki[0]["p"][-1], (5, 10)),
    f"zárt alakzat vágása a kezdőpont közelében: a jobb fele marad ({C.hossz(ki[0]) if ki else None})")
ki = C.vag(C.kor((0, 0), 2), [C.vonal([(-3, 0), (3, 0)])], (0, 2))
ell(len(ki) == 1 and ki[0]["t"] == "iv" and abs(ki[0]["a0"] - 180) < 1e-6 and abs(ki[0]["a1"] - 0) < 1e-6,
    f"kör vágása → alsó félív ({ki[0]['a0'] if ki else None}, {ki[0]['a1'] if ki else None})")

# ---- meghosszabbítás, letörés, felbontás
m = C.hosszabbit(C.vonal([(0, 0), (4, 0)]), [C.vonal([(10, -5), (10, 5)])], (3.5, 0))
ell(kozel(m["p"][-1], (10, 0)), "meghosszabbítás a határig")
try:
    C.hosszabbit(C.vonal([(0, 0), (4, 0)]), [C.vonal([(10, 5), (10, 15)])], (3.5, 0))
    ell(False, "nem elérhető határ elutasítása")
except ValueError:
    ell(True, "nem elérhető határ elutasítása")
a, b = C.letores(C.vonal([(0, 0), (8, 0)]), (2, 0), C.vonal([(10, 2), (10, 9)]), (10, 7))
ell(kozel(a["p"][-1], (10, 0)) and kozel(b["p"][0], (10, 0)), "letörés (sarok) – hosszabbítás")
a, b = C.letores(C.vonal([(0, 0), (12, 0)]), (2, 0), C.vonal([(10, -2), (10, 9)]), (10, 7))
ell(kozel(a["p"][-1], (10, 0)) and kozel(b["p"][0], (10, 0)) and kozel(b["p"][-1], (10, 9)), "letörés (sarok) – vágás")
ell(len(C.felbont(C.teglalap((0, 0), (1, 1)))) == 4, "felbontás: téglalap → 4 szakasz")

# ---- metszéspontok, illesztési pontok
ell(len(C.metszespontok(C.kor((0, 0), 5), C.vonal([(-10, 0), (10, 0)]))) == 2, "kör × egyenes: 2 metszéspont")
tip = {t for _, t in C.pontjai(C.iv((0, 0), 1, 0, 180))}
ell({"kozep", "negyed", "toresp", "felezo"} <= tip, f"ív illesztési pontjai ({tip})")
ell(C.tavolsag(C.vonal([(0, 0), (10, 0)]), (5, 3)) == 3, "kijelölési távolság")
print("MINDEN OK" if not hibak else f"VAN HIBA ({len(hibak)})")
