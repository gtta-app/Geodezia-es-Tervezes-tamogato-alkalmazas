# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import sys
sys.path.insert(0, PROJ)
import geo_mag as G
mer = [('B', 'H', 232, 0.44982), ('H', 'I', 240, -0.07392), ('I', 'J', 416, 0.06413), ('I', 'N', 186, -0.10494), ('K', 'B', 90, -0.26894),
       ('K', 'N', 215, 0.00234), ('J', 'K', 806, -0.17131), ('N', 'H', 408, 0.17836), ('N', 'J', 634, 0.1686)]
kie = [0.44989, -0.07386, 0.06402, -0.10492, -0.26902, 0.00210, -0.17103, 0.17877, 0.16894]
ge = {'B': 99.99998, 'H': 100.44987, 'I': 100.37601, 'J': 100.44003, 'N': 100.27110, 'K': 100.26900}
pts = ['B', 'H', 'I', 'J', 'N', 'K']
print('Referencia-javítások [mm]:', [round((k - m[3]) * 1000, 2) for k, m in zip(kie, mer)])
print('Referencia-magasságokból számolt mérések − közölt kiegyenlített mérések [mm]:', [round((ge[c] - ge[a] - k) * 1000, 2) for (a, c, _, _), k in zip(mer, kie)])
# hurokzárások a nyers mérésekből
print('hurok B-H-N-K-B:', round((0.44982 - 0.17836 - 0.00234 - 0.26894) * 1000, 2), 'mm')
def szamol(suly):
    A = [[(1.0 if p == c else -1.0 if p == a_ else 0.0) for p in pts[1:]] for a_, c, _, _ in mer]
    x, v, Q = G.lkn(A, [dh for *_, dh in mer], [suly(t) for _, _, t, _ in mer])
    z = dict(zip(pts, [0.0] + x))
    return max(abs((z[c] - z[a_]) - k) for (a_, c, _, _), k in zip(mer, kie)) * 1000, [round(x * 1000, 2) for x in v]
for k in (0, 0.5, 1, 1.5, 2, 3, -1):
    e, v = szamol(lambda t: t ** -k); print(f'súly t^-{k}: max eltérés {e:.3f} mm, javítások {v}')
