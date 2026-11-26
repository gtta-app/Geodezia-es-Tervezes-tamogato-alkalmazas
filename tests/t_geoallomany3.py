# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Regresszió a reg.coo mintaadataival + az 5003 magasság részletei."""
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import sys, math
sys.path.insert(0, PROJ)
import geo_mag as G, geo_io as IO
e1 = [('1', 223.563, 60.040), ('2', 231.684, 65.879), ('3', 239.801, 71.714), ('4', 247.926, 77.543), ('5', 256.046, 83.388), ('6', 264.161, 89.211), ('7', 272.285, 95.058)]
e2 = [('8', 218.896, 66.533), ('9', 227.017, 72.376), ('10', 235.137, 78.206), ('11', 243.254, 84.045), ('12', 251.374, 89.883), ('13', 259.496, 95.7150), ('14', 267.611, 101.5504)]
kor = [('111', 633.661, 270.152), ('112', 635.355, 269.096), ('113', 637.586, 269.966), ('121', 633.975, 269.779), ('122', 634.477, 269.404),
       ('123', 634.520, 269.378), ('124', 634.520, 269.378), ('131', 637.898, 270.468), ('132', 638.132, 271.428), ('133', 638.129, 271.655)]
p = lambda l: [(n, e, nn, 0.0) for n, e, nn in l]
r = G.regresszio(p(e1), 'egyenes')
th = math.pi / 2 - r['iranyszog']                      # szög a keleti tengelytől
m = math.tan(th); b = r['pont'][1] - m * r['pont'][0]
print(f'egyenes (merőleges): N = {m:.8f}*E {b:+.3f}   szög {G.szog_ir(G.norm(th))}  középhiba {r["kozephiba"]:.4f}   | referencia: 0.71863307*E -100.619, 35-42-08, RMS 0.003')
# közönséges (N az E függvényében) regresszió
x, v, Q = G.lkn([[e, 1.0] for _, e, _ in e1], [n for _, _, n in e1])
print(f'egyenes (N az E fv.): N = {x[0]:.8f}*E {x[1]:+.3f}   RMS(n) {math.sqrt(sum(q * q for q in v) / len(v)):.4f}  RMS(n-2) {math.sqrt(sum(q * q for q in v) / (len(v) - 2)):.4f}')
r = G.regresszio(p(e1), 'parhuzamos', p(e2))
th = math.pi / 2 - r['iranyszog']; m = math.tan(th)
print(f'párhuzamos: meredekség {m:.8f}, b1 {r["pont"][1] - m * r["pont"][0]:+.3f}, b2 {r["pont2"][1] - m * r["pont2"][0]:+.3f}, távolság {r["tavolsag"]:.3f}, szög {G.szog_ir(G.norm(th))}, középhiba {r["kozephiba"]:.4f}'
      '   | referencia: 0.71870599, -100.637, -90.785, 8.000, 35-42-18, RMS 0.004')
r = G.regresszio(p(kor), 'kor')
print(f'kör: E0 {r["kozeppont"][0]:.3f}, N0 {r["kozeppont"][1]:.3f}, R {r["sugar"]:.3f}, középhiba {r["kozephiba"]:.4f}, RMS(n) {math.sqrt(sum(e * e for _, e in r["elteresek"]) / len(kor)):.4f}   | referencia: 635.693, 271.517, 2.442, RMS 0.003')
# 5003 magasság
ad = IO.geo_olvas(PROJ + r'\geo_minta\kulso_minta1.geo'); ad.beallit('5003', 89398.550, 2775.210)
jk = G.Jk(G.Param(tizedes=4)); z = G.magassag_szamitas(ad, '5003', jk.P, jk); print(str(jk))
print('   referencia: 14-ről 118.414 (2409.679), 11-ről 118.433 (2117.268), eredmény 118.425')
