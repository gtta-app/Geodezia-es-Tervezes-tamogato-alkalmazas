# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import sys, os, time
sys.path.insert(0, PROJ); os.environ['EZDXF_DISABLE_C_EXT'] = '1'
import bemeres_app as A
from tkinter import messagebox
uz = []
for n in ('showinfo', 'showwarning', 'showerror'):
    setattr(messagebox, n, lambda *a, **k: uz.append(a))
messagebox.askyesno = lambda *a, **k: (uz.append(('KÉRDÉS', a[1])), True)[1]
app = A.App(); g = app.geo; app.folap.select(1)
def pump(s, amig=None):
    t = time.time()
    while time.time() - t < s:
        app.update(); time.sleep(0.02)
        if amig and amig(): break
pump(3); print('ai_el_e', app.ai_el_e, 'dolgozik', app.dolgozik)
hivva = []
for n in ('sz_sokszog', 'sz_kiegy', 'sz_terulet', 'dtm_terfogat', 'sz_kituzes', 'transzformal', 'sz_reszlet', 'ell_meres'):
    setattr(g, n, lambda *a, _n=n: hivva.append(_n))
for keres in ('a birtok mérete érdekel', 'mennyi anyag fér a gödörbe', 'ki kell rakni a ház sarkait a terepen', 'vigyük át a pontokat a másik vetületbe'):
    n0, u0 = len(hivva), len(uz); g.parancs.set(keres); t0 = time.time(); g.ai_parancs()
    pump(40, lambda: (len(hivva) > n0 or len(uz) > u0) and not app.dolgozik); pump(0.3)
    print(f'{keres!r} -> {hivva[n0:]}  {time.time() - t0:.0f}s | üzenetek: {uz[u0:]} | státusz: {app.statusz.get()[:80]}')
print(g.jk.get('1.0', 'end'))
app.destroy()
