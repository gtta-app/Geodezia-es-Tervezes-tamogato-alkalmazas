# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import sys, os, math
sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, PROJ); os.environ['EZDXF_DISABLE_C_EXT'] = '1'
import geo_io as IO, geo_mag as G
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'muszer_formatumok')
for f in sys.argv[1:]:
    ad = IO.betolt(os.path.join(D, f))[0]
    print('==', f, [(a['id'], len(a['mer']), a.get('ih')) for a in ad.allasok][:12])
    for a in ad.allasok:
        S = ad.pont(a['id'])
        for m in a['mer']:
            T = ad.pont(m['id'])
            if not S or not T or m['id'] == a['id']: continue
            d = G.tav(S, T); hd = G.vtav(m)
            dh = G.magkul(a, m, G.Param())
            ez = dh - (T['Z'] - S['Z']) if dh is not None and S.get('Z') is not None and T.get('Z') is not None else None
            if hd is not None and (abs(hd - d) > 0.01 or (ez is not None and abs(ez) > 0.02)):
                print(f"   {a['id']}→{m['id']}: mért vt {hd:.3f}, koord. {d:.3f}, dz-hiba {ez if ez is None else round(ez, 3)}, hz {G.szog_ir(m.get('hz'), 'GON')}, ft {m.get('ft')}, v {G.szog_ir(m.get('v'), 'GON')}, jm {m.get('jm')}")
