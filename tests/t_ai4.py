# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""AI-segéd: kulcsszó, elírástűrés, választóablak; részletpont-jelző mentése."""
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import sys, os, time
sys.path.insert(0, PROJ); os.environ['EZDXF_DISABLE_C_EXT'] = '1'
import bemeres_app as A, geo_io as IO, geo_mag as G
from tkinter import messagebox
for n in ('showinfo', 'showwarning', 'showerror'):
    setattr(messagebox, n, lambda *a, **k: None)
app = A.App(); g = app.geo; app.folap.select(1)
def pump(s, amig=None):
    t = time.time()
    while time.time() - t < s:
        app.update(); time.sleep(0.02)
        if amig and amig(): break
pump(3)
hivva, valaszto = [], []
for t in g.PARANCSOK:
    setattr(g, t[2], lambda *a, _n=t[2]: hivva.append(_n))
def ker(cim, mezok, sugo=None):
    valaszto.append((cim, mezok[0][3][:3])); return {'m': mezok[0][3][0]}
g.ker = ker
ok = True
def proba(keres, vart, valasztoval=False, modell=False):
    global ok
    n0, v0 = len(hivva), len(valaszto); g.parancs.set(keres); g.ai_parancs()
    pump(45 if modell else 0.3, lambda: len(hivva) > n0 and not app.dolgozik); pump(0.2)
    kapott = hivva[n0:]; volt_v = len(valaszto) > v0
    j = (vart is None or kapott == [vart]) and volt_v == valasztoval and len(kapott) == 1
    ok = ok and j
    print(('OK   ' if j else 'HIBA ') + f'{keres!r} -> {kapott}' + (f' | választó: {valaszto[-1][1]}' if volt_v else ''))
app.ai_el_e = False                                   # a modell nélkül: kulcsszó, elírástűrés, választó
proba('mekkora a terület?', 'sz_terulet'); proba('sokszgvonal számítása', 'sz_sokszog'); proba('terulett kérek', 'sz_terulet')
proba('kiegyenltés', 'sz_kiegy'); proba('térfogatt', 'dtm_terfogat'); proba('trnszformáció', 'transzformal'); proba('hátrametszs', 'sz_hatrametszes')
proba('szintvonlak', 'dtm_szintvonal'); proba('valami egészen más dolog', None, valasztoval=True)
proba('a birtok mérete érdekel', None, valasztoval=True); proba('elometszs kell', 'sz_elometszes'); proba('ivkituzs', 'sz_iv')
proba('mérési jegyzőkönyv ellenörzése', 'ell_meres'); proba('domborzat modell', 'dtm_letrehoz'); proba('polris kitüzés', 'sz_kituzes')
print('helyi modell fut:', A.ai_el())
if A.ai_el():
    app.ai_el_e = True
    proba('a birtok mérete érdekel', None, valasztoval=True, modell=True)
# részletpont-jelző mentése és visszaolvasása
ad = IO.geo_olvas(PROJ + r'\geo_minta\halozat.geo'); G.tajekozas_mind(ad); G.elozetes_koordinatak(ad); G.reszletpontok(ad, mind=True)
ut = os.path.dirname(os.path.abspath(__file__)) + r'\geo_t\reszlet_teszt.geo'; os.makedirs(os.path.dirname(ut), exist_ok=True)
IO.geo_ir(ad, ut); b = IO.geo_olvas(ut)
n1, n2 = sum(1 for c in ad.coo.values() if c.get('reszlet')), sum(1 for c in b.coo.values() if c.get('reszlet'))
print(('OK   ' if n1 == n2 > 0 else 'HIBA ') + f'részletpont-jelző megmarad mentés után: {n1} → {n2}'); ok = ok and n1 == n2 > 0
app.destroy(); print('MINDEN OK' if ok else 'VAN HIBA')
