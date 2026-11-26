# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""A test1 mintaállomány végigszámolása és összevetése az oktatóanyagban kinyomtatott eredményekkel."""
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import sys, math
sys.path.insert(0, PROJ)
import geo_mag as G, geo_io as IO
ok = True
def chk(nev, elt, tur, info=''):
    global ok
    j = elt <= tur; ok = ok and j
    print(('OK   ' if j else 'ELTÉR ') + f'{nev}: {elt:.4f} (tűrés {tur})', info)
d = G.szog_olvas
ad = IO.geo_olvas(PROJ + r'\geo_minta\kulso_minta1.geo')
print(ad.statisztika())
P = G.Param()
# C. tájékozások
jk = G.Jk(P); G.tajekozas_mind(ad, jk)
for s, v in (('11', '276-35-48'), ('12', '58-10-16'), ('231', '240-20-08'), ('16', '120-25-01')):
    a = ad.allas_keres(s)[0]
    chk(f'tájékozás {s} ["]', abs(G.kis(a['ori'] - d(v))) * G.RO, 1.0, G.szog_ir(a['ori']))
# D. előmetszés 5004 a 11 és 12 állásról
a11, a12 = ad.allas_keres('11')[0], ad.allas_keres('12')[0]
m = lambda a, c: next(x for x in a['mer'] if x['id'] == c)
e = G.elometszes(ad.coo['11'], a11['ori'] + m(a11, '5004')['hz'], ad.coo['12'], a12['ori'] + m(a12, '5004')['hz'])
chk('előmetszés 5004', math.hypot(e[0] - 90246.207, e[1] - 2195.193), 0.002, e); ad.beallit('5004', *e)
# F. ívmetszés 5002
iv = G.ivmetszes(ad.coo['11'], G._kozeptav(ad, '11', '5002'), ad.coo['12'], G._kozeptav(ad, '12', '5002'))
chk('ívmetszés 5002', min(math.hypot(x[0] - 90587.628, x[1] - 2590.110) for x in iv), 0.002)
ad.beallit('5002', 90587.628, 2590.110)
# E. hátrametszés 5003 (14, 12, 13)
a = ad.allas_keres('5003')[0]
e = G.hatrametszes(ad.coo['14'], ad.coo['12'], ad.coo['13'], m(a, '14')['hz'], m(a, '12')['hz'], m(a, '13')['hz'])
chk('hátrametszés 5003', math.hypot(e[0] - 89398.550, e[1] - 2775.210), 0.002, e); ad.beallit('5003', *e)
# G. magasság 5003
z = G.magassag_szamitas(ad, '5003', P)
chk('magasság 5003', abs(z - 118.425), 0.0015, z)
# 5001: az oktatóanyagban külön lépésben számított koordináta (hátrametszés/kiegyenlítés) – itt hátrametszéssel ellenőrzöm
a = ad.allas_keres('5001')[0]
e = G.hatrametszes(ad.coo['14'], ad.coo['12'], ad.coo['13'], m(a, '14')['hz'], m(a, '12')['hz'], m(a, '13')['hz'])
print('   5001 hátrametszéssel:', e, ' referencia (sokszögvonal kezdőpontja): 89562.497, 3587.526')
chk('5001 (hátrametszés ↔ referencia)', math.hypot(e[0] - 89562.497, e[1] - 3587.526), 0.05)
ad.beallit('5001', 89562.497, 3587.526)
# H. sokszögvonal
jk = G.Jk(P)
er = G.sokszogvonal(ad, ['5001', '1_sp', '2_sp', '3_sp', '5002'], P, jk)
print(str(jk))
ge = {'1_sp': (89929.872, 3250.011), '2_sp': (90260.032, 3267.535), '3_sp': (90589.913, 2934.936)}
for p, (E, N) in ge.items():
    chk(f'sokszögvonal {p}', math.hypot(ad.coo[p]['E'] - E, ad.coo[p]['N'] - N), 0.003, (round(ad.coo[p]['E'], 3), round(ad.coo[p]['N'], 3)))
chk('sokszögvonal vonalas záróhiba', abs(er['vonalas'] - 0.140), 0.002, er['vonalas'])
chk('szögzáróhiba ["]', abs(abs(er['szog_zaro'] * G.RO) - 25), 1.5, er['szog_zaro'] * G.RO)
# I. trigonometriai vonal
jk = G.Jk(P); tr = G.trig_vonal(ad, ['5001', '1_sp', '2_sp', '3_sp', '5002'], P, jk); print(str(jk))
for p, Z in (('1_sp', 123.932), ('2_sp', 124.233), ('3_sp', 136.881)):
    chk(f'trig vonal {p}', abs(ad.coo[p]['Z'] - Z), 0.002, ad.coo[p]['Z'])
chk('trig záróhiba', abs(tr['zaro'] - (-0.042)), 0.002, tr['zaro'])
# J. tájékozás a sokszögpontokon, K. részletpontok
G.tajekozas_mind(ad)
for s, v in (('1_sp', '312-34-21'), ('3_sp', '36-22-35'), ('2_sp', '143-12-47')):
    chk(f'tájékozás {s} ["]', abs(G.kis(ad.allas_keres(s)[0]['ori'] - d(v))) * G.RO, 1.0, G.szog_ir(ad.allas_keres(s)[0]['ori']))
G.reszletpontok(ad, P)
for p, E, N, Z in (('101', 89817.629, 3124.380, 125.301), ('102', 89888.203, 3112.688, 126.819), ('103', 90043.364, 3181.377, 126.988),
                   ('201', 90257.670, 3134.414, 124.353), ('202', 90112.966, 3206.386, 120.740), ('301', 90543.540, 2842.474, 139.235),
                   ('302', 90467.017, 2904.628, 137.424), ('303', 90443.184, 2958.512, 139.836)):
    c = ad.coo[p]
    chk(f'részletpont {p}', max(math.hypot(c['E'] - E, c['N'] - N), abs(c['Z'] - Z)), 0.003, (round(c['E'], 3), round(c['N'], 3), round(c['Z'], 3)))
# N. transzformáció
cel = IO.geo_olvas(PROJ + r'\geo_minta\kulso_minta_trafo.coo')
tr = G.transzformacio_adat(ad, cel, '4')
E0, N0, C, D, F, Gg = tr['prm']
print('   prm:', tr['prm'], 'méretarány', tr['meretarany'], 'közös:', tr['kozos'])
chk('Helmert méretarány', abs(tr['meretarany'] - 0.99999767), 2e-8)
chk('Helmert E0', abs(E0 - 561684.477), 0.002, E0); chk('Helmert N0', abs(N0 - 246411.178), 0.002, N0)
chk('Helmert középhiba', abs(tr['kozephiba'] - 0.008), 0.001, tr['kozephiba'])
gh = {'11': (-0.007, 0.007), '12': (0.001, -0.007), '13': (0.002, -0.003), '14': (-0.001, -0.006), '15': (-0.004, -0.001), '16': (0.009, 0.010)}
chk('Helmert maradék hibák', max(max(abs(abs(h[0]) - abs(gh[p][0])), abs(abs(h[1]) - abs(gh[p][1]))) for p, h in zip(tr['kozos'], tr['hibak'])), 0.0011,
    [(p, round(h[0], 3), round(h[1], 3)) for p, h in zip(tr['kozos'], tr['hibak'])])
e = tr['fv'](ad.coo['1_sp']['E'], ad.coo['1_sp']['N'])
chk('transzformált 1_sp', math.hypot(e[0] - 651614.150, e[1] - 249660.872), 0.004, e)
# O. szintezés: súlyozási változatok
mer = [('B', 'H', 232, 0.44982), ('H', 'I', 240, -0.07392), ('I', 'J', 416, 0.06413), ('I', 'N', 186, -0.10494), ('K', 'B', 90, -0.26894),
       ('K', 'N', 215, 0.00234), ('J', 'K', 806, -0.17131), ('N', 'H', 408, 0.17836), ('N', 'J', 634, 0.1686)]
kie = [0.44989, -0.07386, 0.06402, -0.10492, -0.26902, 0.00210, -0.17103, 0.17877, 0.16894]
pts = ['B', 'H', 'I', 'J', 'N', 'K']
for nev, suly in (('1/t', lambda t: 1 / t), ('1/t²', lambda t: 1 / t ** 2), ('egyenlő', lambda t: 1.0), ('1/gyök t', lambda t: t ** -0.5)):
    A = [[(1.0 if p == c else -1.0 if p == a_ else 0.0) for p in pts[1:]] for a_, c, _, _ in mer]
    x, v, Q = G.lkn(A, [dh for *_, dh in mer], [suly(t) for _, _, t, _ in mer])
    z = dict(zip(pts, [0.0] + x))
    print(f'   súly {nev:8}: legnagyobb eltérés a referencia kiegyenlített méréseitől:',
          round(max(abs((z[c] - z[a_]) - k) for (a_, c, _, _), k in zip(mer, kie)) * 1000, 3), 'mm')
print('MINDEN EGYEZIK' if ok else 'VAN ELTÉRÉS')
