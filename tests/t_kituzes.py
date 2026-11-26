# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Kitűzés-előkészítés próbája: felsőegerszegi terv (DXF), a felület eseményeivel; CSV-formátumok összevetése a felhasználó mintáival."""
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import sys, os, time, json, math
sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, PROJ); os.environ['EZDXF_DISABLE_C_EXT'] = '1'
import kituzes as K
S = os.path.dirname(os.path.abspath(__file__)); KI = os.path.join(S, 'kituzes_ki'); os.makedirs(KI, exist_ok=True)
DXF = os.path.join(S, 'dwg_dxf', '2026_PT_029_K_Felsoegerszeg_LEAD_0617KZ.dxf')
ok = True
def chk(n, f, i=''):
    global ok
    print(('OK   ' if f else 'HIBA ') + n, i); ok = ok and f
# 1. egylépéses (külső eszközfelület útja), javasolt rétegek
r = K.keszit(DXF, KI, None, 'tabla', 100)
print('javasolt rétegek:', r['retegek'], '| pontok:', r['pontok'], '| figy.:', r['figyelmeztetesek'])
chk('javasolt rétegek a T_ rétegek', all(x.upper().startswith('T_') for x in r['retegek']) and 'T_OSZLOP' in r['retegek'])
# 2. csak a T_OSZLOP, a felhasználó Felsőegerszeg-mintájának formátumában
r = K.keszit(DXF, KI, ['T_OSZLOP'], 'tabla', 100, nev='felsoegerszeg')
sajat = open(r['fajlok']['csv'], encoding='utf-8-sig').read().splitlines()
minta = open(os.path.expanduser(r'~\Downloads\kituzes-20261117T070622Z-1-001\kituzes\2026_PT_029_K_Felsoegerszeg_koord_list.txt'), encoding='cp1250').read().splitlines()
print('  saját:', sajat[:3]); print('  minta:', minta[:2])
chk('fejléc egyezik a mintával', sajat[0] == minta[0])
p = sajat[1].split('\t')
chk('100-as pont a kitűzött 100_STK-tól 2 cm-en belül', p[0] == '100' and math.hypot(float(p[1]) - 579259.552, float(p[2]) - 101091.827) < 0.02, p)
# 3. a többi formátum
for fmt in K.FORMATUMOK:
    ut = os.path.join(KI, f'f_{fmt}.csv'); pts = K.szamoz(K.pontok(K.megnyit(DXF), {'T_OSZLOP': {'kod': 'FAOSZLOP'}, 'T_KABEL_FVEL': {'kod': 'FVEL', 'suritas': 0}}), 100)
    K.csv_ir(pts, ut, fmt); print(f'  {fmt:13}', open(ut, encoding='utf-8-sig').read().splitlines()[:2])
# 4. sűrítés: a vonalon 25 m-enként
doc = K.megnyit(DXF)
p0 = K.pontok(doc, {'T_KABEL_FVEL': {'kod': 'x'}}); p1 = K.pontok(doc, {'T_KABEL_FVEL': {'kod': 'x', 'suritas': 25}})
chk('sűrítés több pontot ad', len(p1) > len(p0), (len(p0), len(p1)))
# 5. bejárási sorrend rövidebb utat ad
uthossz = lambda l: sum(math.hypot(a['E'] - b['E'], a['N'] - b['N']) for a, b in zip(l, l[1:]))
chk('bejárási sorrend nem hosszabb', uthossz(K.sorrend(p1, 'ut')) <= uthossz(p1) + 1e-6, (round(uthossz(p1)), round(uthossz(K.sorrend(p1, 'ut')))))
# 6. .scr a felhasználó mintája szerint
scr = open(r['fajlok']['scr'], encoding='cp1250').read().splitlines()
chk('.scr fejléce mint a mintában', scr[0] == '_PDMODE 34' and scr[2].startswith('_POINT 579259.'), scr[:3])
# 7. felület
import bemeres_app as A
from tkinter import messagebox, filedialog
messagebox.askyesno = lambda *a, **k: False
for n in ('showinfo', 'showwarning'): setattr(messagebox, n, lambda *a, **k: print('   üzenet:', a[1] if len(a) > 1 else a))
app = A.App(); kl = app.kit; app.folap.select(2)
def pump(s):
    t = time.time()
    while time.time() - t < s: app.update(); time.sleep(0.02)
kl.betolt(DXF); pump(1)
t0 = time.time()
while not kl.rt and time.time() - t0 < 120: pump(0.5)
chk('felület: rétegek betöltve', bool(kl.rt), kl.allapot.get()[:120])
chk('felület: javasolt pontok', len(kl.pts) > 0, len(kl.pts))
kl.egyik_sem(); kl.beall['T_OSZLOP']['ki'] = True; kl.beall['T_OSZLOP']['kod'] = 'FAOSZLOP'; kl.frissit(); pump(0.3)
chk('felület: T_OSZLOP → 2 pont', len(kl.pts) == 2 and kl.pts[0]['psz'] == '100', [(p['psz'], p['kod']) for p in kl.pts])
kl.ptabla.selection_set('1'); kl.torol(); pump(0.2)
chk('felület: pont törlése', len(kl.pts) == 1 and kl.pts[0]['psz'] == '100', [(p['psz'], round(p['E'])) for p in kl.pts])
kl.vissza(); pump(0.2)
chk('felület: törölt pontok vissza', len(kl.pts) == 2)
filedialog.asksaveasfilename = lambda **k: os.path.join(KI, 'felulet_kituzes.csv')
kl.ment(); pump(0.3)
chk('felület: mentés (4 fájl)', all(os.path.exists(os.path.join(KI, f)) for f in ('felulet_kituzes.csv', 'felulet_kituzes.xlsx', 'felulet_kituzes_ellenorzes.scr', 'felulet_kituzes_pontok.dxf')))
from PIL import ImageGrab
app.geometry('1320x840+20+10'); pump(1.0); app.lift(); app.attributes('-topmost', True); kl.javasolt(); pump(1.2)
print('ablak:', app.winfo_width(), 'x', app.winfo_height(), '| igényelt:', app.winfo_reqwidth(), '| képernyő:', app.winfo_screenwidth())
ImageGrab.grab().save(os.path.join(S, 'kituzes_kep.png'))
app.destroy()
# 8. külső eszközfelület (helyi modul, nincs a tárolóban – ha hiányzik, kihagyva)
try:
    import bemeres_mcp as M
except ImportError:
    M = None
    print('kihagyva: külső eszközfelület (a modul nincs meg)')
if M:
    rr = M.t_kituzes_retegek(DXF); chk('eszköz: kituzes_retegek', 'T_OSZLOP' in rr['javasolt'], rr['javasolt'])
    rr = M.t_kituzes(DXF, ['T_OSZLOP'], KI, 'gnss'); chk('eszköz: kituzes_keszit', rr['pontok'] == 2, rr['minta'][:1])
print('MINDEN OK' if ok else 'VAN HIBA')
