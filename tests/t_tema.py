# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Modern kinézet próbája: oldalsáv, három lap, világos/sötét téma, képernyőképek."""
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import sys, os, time, json
sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, PROJ); os.environ['EZDXF_DISABLE_C_EXT'] = '1'
S = os.path.dirname(os.path.abspath(__file__))
import bemeres_app as A, tema as T
from PIL import ImageGrab
app = A.App()
tema0 = app.allapot.get("tema")
def pump(s):
    t = time.time()
    while time.time() - t < s: app.update(); time.sleep(0.02)
app.geometry('1320x840+20+10'); app.lift(); app.attributes('-topmost', True); pump(1.5)
ok = True
for i in range(3):
    app.folap.select(i); pump(0.6)
    lap = app.folap.lapok[i]['lap']
    vis = lap.winfo_ismapped()
    print(i, app.folap.lapok[i]['cim'], 'látszik' if vis else 'NEM LÁTSZIK'); ok &= bool(vis)
    ImageGrab.grab().save(os.path.join(S, f'tema_vilagos_{i}.png'))
# geo lapra minta betöltése, hogy a térkép is látsszon
app.folap.select(1); app.geo.megnyit([PROJ + r'\geo_minta\halozat.geo']); pump(1)
ImageGrab.grab().save(os.path.join(S, 'tema_vilagos_1.png'))
if T.sotet_e: app.tema_valt()
app.tema_valt(); pump(1)
print('sötét:', T.sotet_e, '| háttér:', app.cget('bg'), '| vászon:', app.geo.vaszon.cget('bg'))
ok &= T.sotet_e and app.geo.vaszon.cget('bg') == T.SOTET['kartya']
for i in range(3):
    app.folap.select(i); pump(0.6)
    ImageGrab.grab().save(os.path.join(S, f'tema_sotet_{i}.png'))
app.tema_valt(); pump(0.5)
ok &= (not T.sotet_e) and app.vaszon.cget('bg') == T.VILAGOS['kartya']
print('mentett téma:', json.load(open(A.ALLAPOT, encoding='utf-8')).get('tema'))
if tema0 == "sotet": app.tema_valt()
app.destroy()
print('MINDEN OK' if ok else 'VAN HIBA')
