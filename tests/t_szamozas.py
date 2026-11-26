# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""A tatabányai mérés a program alapértékével: a pontszámok és koordináták egyeznek-e a felhasználó saját iratával (1–15)?"""
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import sys, os, re, types, datetime, io, contextlib
sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, PROJ); os.environ['EZDXF_DISABLE_C_EXT'] = '1'
import bemeres as B, openpyxl, pdf_motor as PM
meres = r'C:\Users\user\Downloads\20261113tatabanyajo.txt'
if not os.path.exists(meres):
    meres = None
S = os.path.dirname(os.path.abspath(__file__)); KI = os.path.join(S, 'szamozas_ki')
if meres is None:                                     # a mérés a próbakimenet „Mérés” lapján is megvan
    wb = openpyxl.load_workbook(PROJ + r'\proba_Tatabanya\szakag_Tatabánya_koordináta lista.xlsx')
    ws = wb['Mérés']; os.makedirs(KI, exist_ok=True); meres = os.path.join(KI, 'tatabanya_meres.txt')
    with open(meres, 'w', encoding='utf-8') as f:
        f.write('Point Name,E,N,Elev,Code\n')
        for r in list(ws.iter_rows(values_only=True))[1:]:
            if r[0] is not None: f.write(f'{r[0]},{r[1]},{r[2]},{r[3]},{r[4]}\n')
print('mérés:', meres)
ns = types.SimpleNamespace(meres=meres, telepules='Tatabánya', projekt=None, hely=None, munkaszam='01/2026', kelt=datetime.date(2026, 11, 16),
                           kezdes=None, befejezes=None, alapterkep=None, csatl_tav=2.5, sablon=PROJ + r'\sablon', ki=KI, kod_extra={},
                           cso='2,LPE,40', vedocso='KPE,110,26')
ns.kezdo_pontszam = B.main.__defaults__ if False else 1
ap_def = [a for a in __import__('inspect').getsource(B).splitlines() if '--kezdo-pontszam' in a][0]
print('parancssori alapérték:', ap_def.strip())
with contextlib.redirect_stdout(io.StringIO()):
    r = B.keszit(ns)
wb = openpyxl.load_workbook(next(os.path.join(r['ki'], f) for f in os.listdir(r['ki']) if f.endswith('.xlsx')))
sajat = [(int(r_[0]), round(r_[1], 2), round(r_[2], 2), round(r_[3], 3), r_[4]) for r_ in list(wb['Koordináta lista'].iter_rows(values_only=True))[7:] if isinstance(r_[0], int)]
t = PM.szoveg(PM.megnyit(PROJ + r'\geodminta\elkészült\Tatabánya_koordináta_jegyzék.pdf'), 0).split('\n')
pdf = []                                              # soronként: pontszám, Y, X, M, jelleg
for sor in t:
    m = re.fullmatch(r"\s*(\d{1,4}) (\d{6},\d+) (\d{6},\d+) (\d+,\d+) (.+?)\s*", sor)
    if m:
        pdf.append((int(m.group(1)), float(m.group(2).replace(',', '.')), float(m.group(3).replace(',', '.')),
                    float(m.group(4).replace(',', '.')), m.group(5).strip()))
print('program:', [x[0] for x in sajat])
print('saját PDF:', [x[0] for x in pdf])
elt = [(a, b) for a, b in zip(sajat, pdf) if a[0] != b[0] or abs(a[1] - b[1]) > 0.005 or abs(a[2] - b[2]) > 0.005 or abs(a[3] - b[3]) > 0.0005 or a[4] != b[4]]
print('eltérő sorok:', elt if elt else 'nincs', '| sorok száma:', len(sajat), len(pdf))
print('MINDEN EGYEZIK' if not elt and len(sajat) == len(pdf) == 15 else 'VAN ELTÉRÉS')
