# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Aknás próba: nyomvonal → 4 sarokkal mért (elforgatott) akna → nyomvonal, és egy kerek akna külső körvonallal."""
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import sys, os, math, types, datetime, io, contextlib, collections
sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, PROJ); os.environ['EZDXF_DISABLE_C_EXT'] = '1'
import bemeres as B, ezdxf
S = os.path.dirname(os.path.abspath(__file__)); KI = os.path.join(S, 'akna_ki'); os.makedirs(KI, exist_ok=True)
E0, N0 = 560200.0, 205400.0
sor, n = [], 1
def p(e, nn, kod, z=150.0):
    global n
    sor.append(f'{n},{E0 + e:.3f},{N0 + nn:.3f},{z:.3f},{kod}'); n += 1
p(0, 0, 'n1')
for i in range(1, 6): p(i * 20, i * 3, 'nyomvonal')
p(118.9, 17.4, 'nyomvonal')                          # a nyomvonal az akna faláig
# szögletes akna 1,2 x 0,9 m, 30°-kal elforgatva, középpont (120, 18)
cx, cy, a = 120.0, 18.0, math.radians(30)
for dx, dy in ((-0.6, -0.45), (0.6, -0.45), (0.6, 0.45), (-0.6, 0.45)):
    p(cx + dx * math.cos(a) - dy * math.sin(a), cy + dx * math.sin(a) + dy * math.cos(a), 'akna')
p(121.1, 18.6, 'nyomvonal')                          # az akna túloldaláról tovább
for i in range(1, 5): p(120 + i * 25, 18 + i * 2, 'nyomvonal')
p(225, 26, 'n2')
# kerek akna (külső körvonal, 8 pont, r = 0,5 m) a nyomvonal mellett
for k in range(8):
    p(60 + 0.5 * math.cos(k * math.pi / 4), 15 + 0.5 * math.sin(k * math.pi / 4), 'aknab')
ut = os.path.join(KI, 'akna_meres.txt')
open(ut, 'w', encoding='utf-8').write('Point Name,E,N,Elev,Code\n' + '\n'.join(sor) + '\n')
with contextlib.redirect_stdout(io.StringIO()):
    r = B.keszit(types.SimpleNamespace(meres=ut, telepules='Aknapróba', projekt=None, hely=None, munkaszam='A/1', kelt=datetime.date(2026, 11, 17),
        kezdes=None, befejezes=None, alapterkep=None, kezdo_pontszam=2001, cso='2,LPE,40', vedocso='KPE,110,26', csatl_tav=2.5,
        sablon=PROJ + r'\sablon', ki=KI, kod_extra={}))
doc = ezdxf.readfile(r['dxf'])
print('audit hibák:', len(doc.audit().errors))
ak = [e for e in doc.modelspace().query('INSERT') if e.dxf.name.startswith('Akna')]
for e in ak:
    print(f'  {e.dxf.name:20} @({e.dxf.insert.x - E0:.3f}, {e.dxf.insert.y - N0:.3f})  forgatás {e.dxf.rotation:.1f}°  lépték {e.dxf.xscale}  réteg {e.dxf.layer}')
print('Jelkulcs-blokkok a rajzban:', sum(1 for b in doc.blocks if b.name in ('AknaKerek', 'AknaNegyszogletes', 'TelefonMarker', 'OszlopBeton')))
j = open(r['jelentes'], encoding='utf-8').read() if os.path.exists(str(r['jelentes'])) else r['jelentes']
print('\n'.join(l for l in j.splitlines() if 'akna' in l.lower() or 'megszakító' in l.lower() or '!' in l)[:1500])
ok = len(ak) == 2 and {e.dxf.name for e in ak} == {'AknaKerek', 'AknaNegyszogletes'}
sq = next(e for e in ak if e.dxf.name == 'AknaNegyszogletes')
ok = ok and abs(sq.dxf.insert.x - E0 - 120) < 1e-4 and abs(sq.dxf.insert.y - N0 - 18) < 1e-4 and abs(sq.dxf.rotation - 30) < 0.1
print('feltételek:', len(ak) == 2, {e.dxf.name for e in ak}, sq.dxf.insert.x - E0, sq.dxf.insert.y - N0, sq.dxf.rotation, 'nincs oszlop/akna' not in j)
ok = ok and 'nincs oszlop/akna' not in j
print('MINDEN OK' if ok else 'VAN HIBA')
# kép az akna környékéről (a modelltér egy kivágása)
from PIL import Image, ImageDraw
k = Image.new('RGB', (900, 500), 'white'); d = ImageDraw.Draw(k)
sk, ox, oy = 60, E0 + 112, N0 + 13                    # 60 px/m, a (112..127, 13..21) m-es ablak
T = lambda x, y: ((x - ox) * sk, 500 - (y - oy) * sk)
from ezdxf.disassemble import recursive_decompose
from ezdxf import path as dxfpath
for e in recursive_decompose(doc.modelspace()):
    if e.dxf.layer not in ('ALEP_CSO', 'ALEP_MEGSZAKITO', 'NUM_PONT', '0'): continue
    try: pth = dxfpath.make_path(e)
    except Exception: continue
    pts = [T(v.x, v.y) for v in pth.flattening(0.01)]
    if len(pts) > 1:
        d.line(pts, fill={'ALEP_CSO': (0, 90, 200), 'ALEP_MEGSZAKITO': (200, 0, 0), '0': (0, 150, 0)}.get(e.dxf.layer, (120, 120, 120)), width=2)
k.save(os.path.join(S, 'akna_kep.png'))
