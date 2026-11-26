# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Összevetés egy geodéziai oktatóanyag (step_by_step.rst) kinyomtatott eredményeivel."""
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import sys, math
sys.path.insert(0, PROJ)
import geo_mag as G
ok = True
def chk(nev, elt, tur, info=''):
    global ok
    j = elt <= tur; ok = ok and j
    print(('OK   ' if j else 'HIBA ') + f'{nev}: eltérés {elt:.4f} (tűrés {tur})', info)
P = lambda e, n: {'E': e, 'N': n}
d = G.szog_olvas
p11, p12, p13, p14 = P(91515.440, 2815.220), P(90661.580, 1475.280), P(84862.540, 3865.360), P(91164.160, 4415.080)
# B. irányszög és távolság 12 -> 11
chk('irányszög 12→11', abs(G.kis(G.irsz(p12, p11) - d('32-30-25'))) * G.RO, 0.6, G.szog_ir(G.irsz(p12, p11)))
chk('távolság 12–11', abs(G.tav(p12, p11) - 1588.873), 0.001)
# D. előmetszés 5004
e = G.elometszes(p11, d('243-57-51'), p12, d('330-00-58'))
chk('előmetszés 5004', math.hypot(e[0] - 90246.207, e[1] - 2195.193), 0.012, e)     # az irányszögek 1"-re kerekítve: ~1 cm
# E. hátrametszés 5003
e = G.hatrametszes(p14, p12, p13, d('99-10-24'), d('187-53-01'), d('335-34-21'))
chk('hátrametszés 5003', math.hypot(e[0] - 89398.550, e[1] - 2775.210), 0.03, e)
# F. ívmetszés 5002
m = G.ivmetszes(p11, 954.730, p12, 1117.280)
chk('ívmetszés 5002', min(math.hypot(x[0] - 90587.628, x[1] - 2590.110) for x in m), 0.002, m)
# G. magasság súlyozott közép
ad = G.Adat(); ad.beallit('14', 0, 0, 0.0); ad.beallit('11', 0, 0, 0.0); ad.beallit('5003', 1, 1)
for s, z, t in (('14', 118.414, 2409.679), ('11', 118.433, 2117.268)):
    a = ad.uj_allas(s, 0.0); a['mer'].append({'id': '5003', 'vt': t, 'dm': z})
Pm = G.Param(refrakcio=False)
chk('magasság 5003', abs(G.magassag_szamitas(ad, '5003', Pm) - 118.425), 0.0006, G.magassag_szamitas(ad, '5003', Pm))
# K. poláris pontok
all_ = {'1_sp': P(89929.872, 3250.011), '2_sp': P(90260.032, 3267.535), '3_sp': P(90589.913, 2934.936)}
pol = [('101', '1_sp', '221-46-44', 168.468, 89817.629, 3124.380), ('102', '1_sp', '196-52-47', 143.505, 89888.203, 3112.688),
       ('103', '1_sp', '121-09-48', 132.631, 90043.364, 3181.377), ('201', '2_sp', '181-00-59', 133.142, 90257.670, 3134.414),
       ('202', '2_sp', '247-25-22', 159.272, 90112.966, 3206.386), ('301', '3_sp', '206-38-08', 103.440, 90543.540, 2842.474),
       ('302', '3_sp', '256-08-47', 126.578, 90467.017, 2904.628), ('303', '3_sp', '279-07-41', 148.611, 90443.184, 2958.512)]
ad = G.Adat(); legn = 0
for pid, s, de, t, E, N in pol:
    ad.beallit(s, all_[s]['E'], all_[s]['N'])
    a = ad.uj_allas(s); a['ori'] = 0.0; mm = {'id': pid, 'hz': d(de), 'vt': t}; a['mer'].append(mm)
    e = G.polaris(ad, a, mm); legn = max(legn, math.hypot(e[0] - E, e[1] - N)); ad.beallit(pid, E, N)
chk('poláris pontok (8 db)', legn, 0.002)
# M. terület
T, K = G.terulet([ad.coo[p] for p in ('101', '102', '103', '202', '201', '303', '302', '301')])
chk('terület', abs(T - 78674.14098), 0.6, (T, K))     # a koordináták mm-re kerekítettek
l, s = G.hossz([ad.coo[p] for p in ('101', '102', '103', '202', '201', '303', '302', '301')])
print('   szakaszok:', [round(x, 3) for x in l], ' referencia: 71.536, 169.685, 73.959, 161.615, 255.650, 58.919, 98.584')
chk('szakaszhosszak', max(abs(a - b) for a, b in zip(l, (71.536, 169.685, 73.959, 161.615, 255.650, 58.919, 98.584))), 0.002)
# L. hossz a sokszögvonal mentén (koordinátákból; a referencia mért távolságai 498.879…)
# O. szintezési hálózat (szabad hálózat)
# (az oktatóanyag eredménytáblájában szereplő, 3 tizedesre kerekített mérési értékekkel)
mer = [('B', 'H', 232, 0.45), ('H', 'I', 240, -0.074), ('I', 'J', 416, 0.064), ('I', 'N', 186, -0.105), ('K', 'B', 90, -0.269),
       ('K', 'N', 215, 0.002), ('J', 'K', 806, -0.171), ('N', 'H', 408, 0.178), ('N', 'J', 634, 0.169)]
ad = G.Adat(); ad.beallit('B', Z=100.0)
for a_, c, t, dh in mer:
    ad.coo.setdefault(a_, {}); ad.coo.setdefault(c, {})
    a = ad.uj_allas(a_); a['mer'].append({'id': c, 'szint': dh, 'vt': float(t)})
er = G.kiegyenlites_magassagi(ad, G.Param(std_szint=0.7), ismeretlenek=['B', 'H', 'I', 'J', 'N', 'K'])
ge = {'B': 99.99998, 'H': 100.44987, 'I': 100.37601, 'J': 100.44003, 'N': 100.27110, 'K': 100.26900}
z = {p: ad.coo[p]['Z'] for p in ge}
print('   saját :', {p: round(v, 5) for p, v in z.items()}); print('   referencia:', ge)
chk('szintezési hálózat – magasságok', max(abs(z[p] - ge[p]) for p in ge), 0.00006)
kie = [0.44989, -0.07386, 0.06402, -0.10492, -0.26902, 0.00210, -0.17103, 0.17877, 0.16894]
chk('szintezési hálózat – kiegyenlített mérések', max(abs((z[c] - z[a_]) - k) for (a_, c, _, _), k in zip(mer, kie)), 0.00002)
print('MINDEN EGYEZIK' if ok else 'VAN ELTÉRÉS')
