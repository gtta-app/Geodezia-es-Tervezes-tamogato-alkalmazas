# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Ajánlott jelkulcsok a minta-dokumentációban: szekrények, marker, akna; kivágott kép egy szekrény és egy marker környékéről."""
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import sys, os, types, datetime, io, contextlib, collections
sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, PROJ); os.environ['EZDXF_DISABLE_C_EXT'] = '1'
import bemeres as B, ezdxf
from ezdxf.disassemble import recursive_decompose
from ezdxf import path as dxfpath
from PIL import Image, ImageDraw
S = os.path.dirname(os.path.abspath(__file__)); KI = os.path.join(S, 'ggt_ki')
with contextlib.redirect_stdout(io.StringIO()):
    r = B.keszit(types.SimpleNamespace(meres=PROJ + r'\proba_Papa\papa_meres_visszaallitott.txt', telepules='Pápa', projekt=None, hely=None,
        munkaszam='1/2026', kelt=datetime.date(2026, 7, 13), kezdes=None, befejezes=None, alapterkep=None, kezdo_pontszam=2001,
        cso='2,LPE,40', vedocso='KPE,110,26', csatl_tav=2.5, sablon=PROJ + r'\sablon', ki=KI, kod_extra={}))
doc = ezdxf.readfile(r['dxf'])
msp = doc.modelspace()
print('audit hibák:', len(doc.audit().errors))
db = collections.Counter((e.dxf.name, e.dxf.layer) for e in msp.query('INSERT') if e.dxf.name != '1106')
print('beszúrt jelek:', dict(db))
fel = collections.Counter(e.dxf.text for e in msp.query('TEXT') if e.dxf.layer == 'ALEP_MEGIRAS')
print('típusfeliratok:', dict(fel))
jel = 'hiányzó blokk' in r['jelentes'] or 'nincs' in r['jelentes'] and 'blokk' in r['jelentes']
print('figyelmeztetés hiányzó blokkra:', jel)
def kep(kozep, nev, m=8):
    k = Image.new('RGB', (700, 700), 'white'); d = ImageDraw.Draw(k)
    sk = 700 / (2 * m); ox, oy = kozep[0] - m, kozep[1] - m
    T = lambda x, y: ((x - ox) * sk, 700 - (y - oy) * sk)
    for e in recursive_decompose(msp):
        try: p = dxfpath.make_path(e)
        except Exception:
            if e.dxftype() == 'TEXT':
                x, y = e.dxf.insert.x, e.dxf.insert.y
                if abs(x - kozep[0]) < m and abs(y - kozep[1]) < m: d.text(T(x, y), e.dxf.text, fill=(0, 0, 0))
            continue
        pts = [T(v.x, v.y) for v in p.flattening(0.02)]
        if len(pts) > 1 and any(0 <= a <= 700 and 0 <= b <= 700 for a, b in pts):
            d.line(pts, fill={'ALEP_CSO': (0, 90, 200), 'ALEP_MEGSZAKITO': (200, 0, 0), 'VEDELEM': (0, 150, 0)}.get(e.dxf.layer, (90, 90, 90)), width=2)
    k.save(os.path.join(S, nev))
sz = next(e for e in msp.query('INSERT') if e.dxf.name == 'TelefonSzekrenyEgyes')
mk = next(e for e in msp.query('INSERT') if e.dxf.name == 'TelefonMarker')
kep((sz.dxf.insert.x, sz.dxf.insert.y), 'ggt_szekreny.png'); kep((mk.dxf.insert.x, mk.dxf.insert.y), 'ggt_marker.png')
ok = db[('TelefonSzekrenyEgyes', 'ALEP_MEGSZAKITO')] == 15 and db[('TelefonSzekrenyKettes', 'ALEP_MEGSZAKITO')] == 1 \
    and db[('TelefonMarker', 'VEDELEM')] == 22 and not any(n in ('0128', '0135', '0602') for n, _ in db) and fel['N1'] == 15 and fel['N2'] == 1
print('MINDEN OK' if ok else 'VAN HIBA')
