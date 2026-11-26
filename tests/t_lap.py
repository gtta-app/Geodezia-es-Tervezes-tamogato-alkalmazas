# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import sys, os, glob
sys.path.insert(0, PROJ); os.environ['EZDXF_DISABLE_C_EXT'] = '1'
import bemeres as B
for f in (PROJ + r'\proba_Papa\papa_meres_visszaallitott.txt', *glob.glob(PROJ + r'\proba_Tatabanya\*.txt')):
    try:
        pts, a, figy = B.elemez(f)
    except Exception as e:
        print(os.path.basename(f), 'kihagyva:', str(e)[:80]); continue
    if not a or not a.get('csomopontok'):
        print(os.path.basename(f), 'nincs nyomvonal'); continue
    p = [B.yx(c) for c in a['csomopontok']]
    lapok = B.lapkiosztas(p)
    surun = []
    for u, v in zip(p, p[1:]):
        k = max(1, int(B.dist(u, v) // 5)); surun += [(u[0] + (v[0] - u[0]) * t / k, u[1] + (v[1] - u[1]) * t / k) for t in range(k)]
    surun.append(p[-1])
    # minden pont rajta van-e valamelyik lapon
    def rajta(q):
        for c, al in lapok:
            u, v = B.forgat((q[0] - c[0], q[1] - c[1]), -al)
            if abs(u) <= B.LAP_W / 2 and abs(v) <= B.LAP_H / 2: return True
        return False
    print(os.path.basename(f), len(lapok), 'lap; címke alatti mintapontok laponként:', [B.cimke_utkozes(surun, c, al) for c, al in lapok],
          '| lapon kívüli mintapont:', sum(1 for q in surun if not rajta(q)))
