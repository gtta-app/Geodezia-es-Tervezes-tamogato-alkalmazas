# -*- coding: utf-8 -*-
# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Mintaadatok a „Geodéziai számítások” fülhöz (szimulált, de valószerű mérések EOV-ben).
  halozat.geo/.coo – 4 adott pont, 3 új álláspont (sokszögvonal + hálózat), 40 részletpont, kis mérési zajjal
  terep.csv        – 250 terepi pont magassággal (domborzatmodellhez)
  terep_utan.csv   – ugyanaz a terület földmunka után (térfogat-különbséghez)
  helyi.csv        – a hálózat pontjai egy elforgatott helyi rendszerben (transzformációhoz)
Futtatás:  python minta_keszit.py"""
import math, os, random, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import geo_mag as G, geo_io as IO

random.seed(11)
ITT = os.path.dirname(os.path.abspath(__file__))
E0, N0 = 601200.0, 248300.0
igaz = {"A1": (0, 0, 152.30), "A2": (410, 60, 156.10), "A3": (380, 420, 149.85), "A4": (-40, 390, 151.20),
        "S1": (120, 110, 153.40), "S2": (230, 215, 154.75), "S3": (300, 330, 151.90)}
igaz = {k: (E0 + e, N0 + n, z) for k, (e, n, z) in igaz.items()}
for i in range(1, 41):
    s = random.choice(("S1", "S2", "S3"))
    r, f = random.uniform(8, 70), random.uniform(0, 2 * math.pi)
    igaz[f"{100 + i}"] = (igaz[s][0] + r * math.sin(f), igaz[s][1] + r * math.cos(f), igaz[s][2] + random.uniform(-1.5, 1.5))
reszlet = {}
for p in list(igaz):
    if p.isdigit():
        reszlet.setdefault(min(("S1", "S2", "S3"), key=lambda s: math.hypot(igaz[s][0] - igaz[p][0], igaz[s][1] - igaz[p][1])), []).append(p)

ad = G.Adat("halozat")
for p in ("A1", "A2", "A3", "A4"):
    ad.beallit(p, *igaz[p], kod="alappont")


def allas(s, celok, ih, kod=None):
    a = ad.uj_allas(s, ih)
    eltol = random.uniform(0, 2 * math.pi)
    S = igaz[s]
    for c in celok:
        T = igaz[c]
        jm = 1.60 if not c.isdigit() else random.choice((1.60, 1.80, 2.00))
        d = math.hypot(T[0] - S[0], T[1] - S[1])
        dz = T[2] + jm - (S[2] + ih)
        a["mer"].append({"id": c, "hz": G.norm(math.atan2(T[0] - S[0], T[1] - S[1]) - eltol + random.gauss(0, 3 / G.RO)),
                         "v": math.atan2(d, dz) + random.gauss(0, 4 / G.RO), "ft": round(math.hypot(d, dz) + random.gauss(0, 0.003), 3),
                         "jm": jm, **({"kod": random.choice(("kerites", "epulet", "ut", "fa", "akna"))} if c.isdigit() else {})})


allas("A1", ["A2", "A4", "S1"], 1.52)
allas("S1", ["A1", "S2", "A2"] + reszlet.get("S1", []), 1.48)
allas("S2", ["S1", "S3", "A2", "A4"] + reszlet.get("S2", []), 1.55)
allas("S3", ["S2", "A3", "A4"] + reszlet.get("S3", []), 1.50)
allas("A3", ["S3", "A4", "A2"], 1.57)
ad.par = {51: "2026-11-16", 55: "szimulált mérőállomás", 114: 3, 115: 3, 116: 3}
IO.geo_ir(ad, os.path.join(ITT, "halozat.geo"))

# terep: lejtő + domb
def z(e, n, plusz=0.0):
    return 150 + 0.012 * e - 0.008 * n + 3.5 * math.exp(-((e - 90) ** 2 + (n - 70) ** 2) / 1800) + plusz
pts = [(0, 0), (160, 0), (160, 120), (0, 120)] + [(random.uniform(2, 158), random.uniform(2, 118)) for _ in range(246)]
with open(os.path.join(ITT, "terep.csv"), "w", encoding="utf-8") as f:
    f.write("pont;Y;X;Z;kod\n")
    for i, (e, n) in enumerate(pts, 1):
        f.write(f"T{i};{E0 + e:.3f};{N0 + n:.3f};{z(e, n) + random.gauss(0, 0.01):.3f};terep\n")
with open(os.path.join(ITT, "terep_utan.csv"), "w", encoding="utf-8") as f:
    f.write("pont;Y;X;Z;kod\n")
    for i, (e, n) in enumerate(pts, 1):
        tukor = min(z(e, n), 152.0) if 50 < e < 130 and 30 < n < 110 else z(e, n)      # a domb levágva 152,0 m-en
        f.write(f"U{i};{E0 + e:.3f};{N0 + n:.3f};{tukor:.3f};terep\n")
with open(os.path.join(ITT, "helyi.csv"), "w", encoding="utf-8") as f:
    f.write("pont;Y;X;Z\n")
    for p in ("A1", "A2", "A3", "A4", "S1", "S2", "S3"):
        e, n = igaz[p][0] - E0, igaz[p][1] - N0
        f.write(f"{p};{1000 + e * math.cos(0.4) - n * math.sin(0.4):.3f};{5000 + e * math.sin(0.4) + n * math.cos(0.4):.3f};{igaz[p][2] - 100:.3f}\n")
print("kész:", ITT)
