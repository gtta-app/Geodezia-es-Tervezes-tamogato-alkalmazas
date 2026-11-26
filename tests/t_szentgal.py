# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import sys, os, math
sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, PROJ); os.environ['EZDXF_DISABLE_C_EXT'] = '1'
import kituzes as K
S = os.path.dirname(os.path.abspath(__file__))
doc = K.megnyit(os.path.join(S, 'dwg_dxf', 'szentgal.dxf'))
rt = K.retegek(doc)
print('javasolt:', [r for r, a in rt.items() if K.javasolt(r, a)])
print('T_ rétegek:', {r: {k: v for k, v in a.items() if v and k != 'blokknevek'} for r, a in rt.items() if r.upper().startswith('T_')})
vart = [tuple(map(float, s.split(',')[1:3])) for s in open(os.path.expanduser(r'~\Downloads\gaz_kit-20261117T070621Z-1-001\gaz_kit\Szentgal_kituzes_koord_list.txt'))
        if s.strip()]
for retegek in (['T_ALEP_CSO', 'T_VEDELEM'], [r for r, a in rt.items() if K.javasolt(r, a)]):
    pts = K.pontok(doc, {r: {'kod': K.alap_kod(r, rt[r])} for r in retegek})
    talalt = [min(math.hypot(p['E'] - y, p['N'] - x) for p in pts) for y, x in vart]
    print(f'\nrétegek {retegek}: {len(pts)} pont; a 45 kitűzött pontból 5 cm-en belül: {sum(1 for d in talalt if d < 0.05)}, '
          f'50 cm-en belül: {sum(1 for d in talalt if d < 0.5)}; legnagyobb eltérés {max(talalt):.2f} m')
    print('   magasságok:', sorted({round(p['Z'], 3) for p in pts})[:5])
    tavol = [(i + 100, round(d, 2)) for i, d in enumerate(talalt) if d >= 0.05]
    print('   5 cm-nél távolabbi kitűzött pontok:', tavol[:12])
