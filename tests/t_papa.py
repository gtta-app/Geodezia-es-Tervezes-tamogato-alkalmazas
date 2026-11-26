# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import sys, os, types, datetime, io, contextlib
sys.path.insert(0, PROJ); os.environ['EZDXF_DISABLE_C_EXT'] = '1'
import bemeres as B, ezdxf
ki = os.path.dirname(os.path.abspath(__file__)) + r'\papa_ki'
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    r = B.keszit(types.SimpleNamespace(meres=PROJ + r'\proba_Papa\papa_meres_visszaallitott.txt', telepules='Pápa', projekt=None, hely=None,
        munkaszam='1/2026', kelt=datetime.date(2026, 7, 13), kezdes=None, befejezes=None, alapterkep=None, kezdo_pontszam=2001,
        cso='2,LPE,40', vedocso='KPE,110,26', csatl_tav=2.5, sablon=PROJ + r'\sablon', ki=ki, kod_extra={}))
print(sorted(os.listdir(r['ki'])))
doc = ezdxf.readfile(r['dxf'])
print('audit hibák:', len(doc.audit().errors))
ps = next(l for l in doc.layouts if l.name != 'Model')
vp = [e for e in ps if e.dxftype() == 'VIEWPORT' and e.dxf.get('id', 0) != 1]
print('nézetablakok:', len(vp))
j = r['jelentes'] if '\n' in r['jelentes'] else open(r['jelentes'], encoding='utf-8').read()   # ma már szöveg
print(j[:900])
