# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""A műszer-beolvasók próbája valódi mintafájlokon."""
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import sys, os, traceback
sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, PROJ); os.environ['EZDXF_DISABLE_C_EXT'] = '1'
import geo_io as IO, geo_muszer as M, geo_mag as G
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'muszer_formatumok')
for f in sorted(os.listdir(D)):
    if f.endswith('.csv'):
        continue
    ut = os.path.join(D, f)
    fv = M.felismer(ut)
    try:
        ad, megj = IO.betolt(ut)
        s = ad.statisztika()
        a = next((a for a in ad.allasok if a['mer']), None)
        m = a['mer'][0] if a else None
        pelda = (f"első mérés: {a['id']}→{m['id']} hz={G.szog_ir(m.get('hz'), 'GON')} v={G.szog_ir(m.get('v'), 'GON')} "
                 f"ft={m.get('ft')} vt={m.get('vt')} jm={m.get('jm')} kód={m.get('kod')}") if m else ''
        k = next(iter(ad.coo.items()), None)
        print(f"{f:42} [{fv.__name__ if fv else '-'}] {megj[:30]:30} pont {s['pontok']:4}, koord {s['ismert']:4}, áll {s['allas_rekord']:3}, mérés {s['meresek']:4}")
        if pelda: print('      ', pelda)
        if k: print('       első koordináta:', k[0], {x: k[1].get(x) for x in ('E', 'N', 'Z', 'kod')})
    except Exception as e:
        print(f"{f:42} [{fv.__name__ if fv else '-'}] HIBA: {type(e).__name__}: {str(e)[:120]}")
