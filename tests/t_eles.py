# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Éles próbák: törésvonal, valódi párbeszédablak (Urlap) eseményekkel, helyi modelles AI-segéd, felügyeleti kérés."""
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import sys, os, time, random, math
sys.path.insert(0, PROJ); os.environ['EZDXF_DISABLE_C_EXT'] = '1'
import geo_dtm as D, geo_mag as G
S = os.path.dirname(os.path.abspath(__file__))
ki = open(sys.argv[1] if len(sys.argv) > 1 else os.path.join(S, 't_eles.ki.txt'), 'w', encoding='utf-8')
def p(*a): print(*a, file=ki, flush=True)
# --- törésvonal
random.seed(2)
pts = [(f'p{i}', random.uniform(0, 100), random.uniform(0, 100), random.uniform(0, 5)) for i in range(400)]
pts += [('L1', 5.0, 50.0, 1.0), ('L2', 50.0, 52.0, 1.0), ('L3', 95.0, 47.0, 1.0)]
d0 = D.Dtm(pts); d = D.Dtm(pts, toresvonal=[['L1', 'L2', 'L3']])
nev = {q[0]: i for i, q in enumerate(d.p)}
def el(dd, a, b):
    return any({nev[a], nev[b]} <= set(t) for t in dd.t)
ter = lambda dd: sum(dd._ter(t) for t in dd.t)
p('TÖRÉSVONAL eredeti él volt-e:', el(d0, 'L1', 'L2'), el(d0, 'L2', 'L3'), '| kényszerítve:', el(d, 'L1', 'L2'), el(d, 'L2', 'L3'),
  '| kihagyott:', d.kihagyott_tores, '| háromszögszám azonos:', len(d.t) == len(d0.t), '| terület azonos:', abs(ter(d) - ter(d0)) < 1e-6,
  '| nincs elfajult:', all(d._ter(t) > 1e-9 for t in d.t))
# --- alkalmazás
import bemeres_app as A, geo_lap as L
from tkinter import messagebox
uz = []
for n in ('showinfo', 'showwarning', 'showerror'):
    setattr(messagebox, n, lambda *a, **k: uz.append(a[1] if len(a) > 1 else a))
messagebox.askyesno = lambda *a, **k: (uz.append(('KÉRDÉS', a[1])), True)[1]
app = A.App(); g = app.geo; app.folap.select(1)
def pump(s=0.3, amig=None):
    t = time.time()
    while time.time() - t < s:
        app.update(); time.sleep(0.02)
        if amig and amig(): break
g.megnyit([PROJ + r'\geo_minta\kulso_minta1.geo']); pump(0.5)
# valódi párbeszédablak: Irányszög és távolság – a mezőket billentyűzetről töltjük, Enterrel zárjuk
def tolt(ertekek, gomb='<Return>'):
    def f():
        u = next((w for w in g.winfo_children() if isinstance(w, L.Urlap)), None)
        if u is None: app.after(100, f); return
        for k, x in ertekek.items(): u.v[k].set(x)
        p('   ablak:', u.title(), '| mezők:', list(u.v))
        u.event_generate(gomb)
    app.after(300, f)
tolt({'a': '12', 'b': '11 231'}); g.sz_irsz(); pump(0.3)
sz = g.jk.get('1.0', 'end')
p('PÁRBESZÉD irányszög:', '32-30-25' in sz and '1588.873' in sz)
tolt({}, '<Escape>'); n0 = len(sz); g.sz_terulet(); pump(0.3)
p('PÁRBESZÉD Mégse (Esc) nem számol:', len(g.jk.get('1.0', 'end')) == n0)
tolt({'p': '5004', 'a': '11', 'b': '12'}); g.sz_elometszes(); pump(0.3)
c = g.ad.coo.get('5004', {}); p('PÁRBESZÉD előmetszés 5004:', c.get('E') is not None and math.hypot(c['E'] - 90246.207, c['N'] - 2195.193) < 0.002)
tolt({'p': 'x', 'E': 'nem szám'});
def bezar():
    for w in g.winfo_children():
        if isinstance(w, L.Urlap): w.destroy()
app.after(1200, bezar); g.uj_pont(); pump(0.3)
p('PÁRBESZÉD hibás szám elutasítva:', 'x' not in g.ad.coo and any('Nem értelmezhető' in str(x) for x in uz))
# táblázat-szerkesztés valódi dupla kattintással
g.fulek.select(0); pump(0.4)
x, y, w, h = g.coo.bbox('11', '#4')
import types
g._szerkeszt(types.SimpleNamespace(x=x + 5, y=y + 5), g.coo); pump(0.3)
e = next((w_ for w_ in g.coo.winfo_children() if w_.winfo_class() == 'TEntry'), None)
if e:
    e.delete(0, 'end'); e.insert(0, '112,5'); e.event_generate('<Return>'); pump(0.3)
p('SZERKESZTÉS dupla kattintással:', g.ad.coo['11'].get('Z') == 112.5)
g.ad.coo['11']['Z'] = 111.92
# térkép: kattintás pontra
g.fulek.select(2); pump(0.5); g.teljes_nezet(); pump(0.2)
X, Y = g._kep(g.ad.coo['12']['E'], g.ad.coo['12']['N'])
g.vaszon.event_generate('<Button-1>', x=int(X), y=int(Y)); pump(0.2)
p('TÉRKÉP kattintás kijelöl:', g.kijelolt == ['12'])
g.vaszon.event_generate('<MouseWheel>', x=200, y=200, delta=120); pump(0.1)
# AI-segéd: helyi modell (nincs kulcsszó a kérésben)
pump(2.5); p('helyi modell fut:', app.ai_el_e)
hivva = []
for n in ('sz_sokszog', 'sz_kiegy', 'sz_terulet', 'dtm_terfogat', 'sz_kituzes', 'transzformal', 'sz_reszlet', 'ell_meres'):
    setattr(g, n, lambda *a, _n=n: hivva.append(_n))
import json
fs = json.loads(A.FELUGYELET.read_text(encoding='utf-8')) if A.FELUGYELET.exists() else {'keresek': []}
fs['keresek'] = [q for q in fs['keresek'] if q['allapot'] != 'var']          # a korábbi, megszakadt próba kérése
A.FELUGYELET.write_text(json.dumps(fs, ensure_ascii=False, indent=1), encoding='utf-8')
for keres, vart in (('a birtok mérete érdekel', 'sz_terulet'), ('mennyi anyag fér a gödörbe', 'dtm_terfogat'),
                    ('ki kell rakni a ház sarkait a terepen', 'sz_kituzes'), ('mekkora a telek nagysága négyzetméterben?', 'sz_terulet (kulcsszó)')):
    n0 = len(hivva); g.parancs.set(keres); t0 = time.time(); g.ai_parancs()
    pump(60, lambda: len(hivva) > n0 and not app.dolgozik)
    p(f'AI helyi modell: „{keres}” → {hivva[n0:] or "nincs"}  (várt: {vart}; {time.time() - t0:.0f} s)', '| kérdés:', [x for x in uz if isinstance(x, tuple)][-1:] )
# felügyeleti kérés a geodéziai jegyzőkönyvre: valódi számítás, majd várakozás a külső ítéletre
del g.sz_sokszog, g.sz_kiegy, g.sz_reszlet, g.ell_meres
g.megnyit([PROJ + r'\geo_minta\halozat.geo']); pump(0.3); g.jk.delete('1.0', 'end'); g.automatikus(); pump(0.5)
g.felugyelet_ker(); pump(0.5)
p('FELÜGYELET kérés:', g.varo_keres, '|', g.felugy_allapot.cget('text'))
az = g.varo_keres; t0 = time.time()
pump(540, lambda: g.varo_keres is None)
p('FELÜGYELET vége', round(time.time() - t0), 's |', g.felugy_allapot.cget('text'))
i = g.jk.get('1.0', 'end').find('Külső felügyeleti ítélet'); p(g.jk.get('1.0', 'end')[i:] if i >= 0 else '(nem érkezett ítélet)')
app.destroy(); p('KÉSZ')
