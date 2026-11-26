# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import sys, math
sys.path.insert(0, PROJ)
import geo_mag as G, geo_io as IO
ad = IO.geo_olvas(PROJ + r'\geo_minta\halozat.geo'); P = G.Param()
G.tajekozas_mind(ad); uj = G.elozetes_koordinatak(ad, P)
allt = {a['id'] for a in ad.allasok}
for p in uj:
    if p not in allt:
        for k in ('E', 'N', 'Z', 'elozetes'): ad.coo[p].pop(k, None)
G.kiegyenlites_vizszintes(ad, P)
igaz = {'A1': 152.30, 'A2': 156.10, 'A3': 149.85, 'A4': 151.20, 'S1': 153.40, 'S2': 154.75, 'S3': 151.90}
print('nyers magasságkülönbségek hibája (mért − igazi) [mm], zenit-zaj 4":')
for a in ad.allasok:
    for m in a['mer']:
        if m['id'] in igaz:
            dh = G.magkul(a, m, P, ad); d = G.vtav(m, P)
            print(f"  {a['id']}→{m['id']}  d={d:6.1f}  hiba={(dh - (igaz[m['id']] - igaz[a['id']])) * 1000:7.1f}  várható σ={d * 4 / G.RO * 1000:4.1f}")
jk = G.Jk(P); er = G.kiegyenlites_magassagi(ad, P, jk, ismeretlenek=['S1', 'S2', 'S3'])
print(str(jk)[:1500])
