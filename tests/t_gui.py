# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""A Geodéziai számítások fül végigpróbálása párbeszédablakok nélkül (a ker() és a fájlablakok helyettesítve)."""
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import sys, os, time, json, traceback
sys.path.insert(0, PROJ); os.environ['EZDXF_DISABLE_C_EXT'] = '1'
import bemeres_app as A, geo_lap as L, geo_mag as G
from tkinter import messagebox, filedialog
S = os.path.dirname(os.path.abspath(__file__)); KI = S + r'\geo_gui'; os.makedirs(KI, exist_ok=True)
M = PROJ + r'\geo_minta'
uzenetek = []
for n in ('showinfo', 'showwarning', 'showerror'):
    setattr(messagebox, n, lambda *a, _n=n, **k: uzenetek.append((_n, a[1] if len(a) > 1 else a)))
messagebox.askyesno = lambda *a, **k: True
app = A.App(); g = app.geo
app.folap.select(1)
def pump(s=0.3):
    t = time.time()
    while time.time() - t < s: app.update(); time.sleep(0.02)
valasz = {}
def ker(cim, mezok, sugo=None):
    v = valasz.get('v')
    if v is None: raise RuntimeError('nincs előkészített válasz: ' + cim)
    ki = {}
    for m in mezok:
        k = m[1]
        if k in v: ki[k] = v[k]
        elif m[0] == 'igen': ki[k] = bool(m[3]) if len(m) > 3 else False
        elif m[0] == 'szam': ki[k] = m[3] if len(m) > 3 else None
        elif m[0] == 'pontok': ki[k] = L._szamok(m[3]) if len(m) > 3 else []
        elif m[0] == 'valaszt': ki[k] = m[3][0]
        else: ki[k] = m[3] if len(m) > 3 else ''
    return ki
g.ker = ker
hibak = []
def lep(nev, fn, v=None, elv=None):
    valasz['v'] = v if v is not None else {}
    n0 = len(uzenetek)
    try:
        fn(); pump(0.05)
    except Exception:
        hibak.append(nev); print('KIVÉTEL', nev); traceback.print_exc(); return
    uj = uzenetek[n0:]
    rendben = (not uj) if elv is None else elv()
    if uj and elv is None: print('   üzenet:', uj)
    if not rendben: hibak.append(nev)
    print(('OK   ' if rendben else 'HIBA ') + nev)

lep('megnyit geo', lambda: g.megnyit([M + r'\halozat.geo']), elv=lambda: len(g.ad.allasok) == 5 and len(g.ad.coo) == 4)
lep('statisztika', g.statisztika); lep('ell meres', g.ell_meres); lep('ell coo', g.ell_coo)
lep('automatikus', g.automatikus, elv=lambda: all(g.ad.pont(p, False) for p in g.ad.pontok()) and len(g.ad.coo) == 47)
import math
igaz_s2 = (601200 + 230, 248300 + 215)
c = g.ad.coo['S2']; print('   S2 hiba [mm]:', round(math.hypot(c['E'] - igaz_s2[0], c['N'] - igaz_s2[1]) * 1000, 1), ' mE', round(c.get('mE', 0) * 1000, 1), 'Z', round(c['Z'], 3))
lep('S2 pontos', lambda: None, elv=lambda: math.hypot(c['E'] - igaz_s2[0], c['N'] - igaz_s2[1]) < 0.01 and abs(c['Z'] - 154.75) < 0.02)
lep('tajekozas', g.sz_tajekozas)
lep('irsz', g.sz_irsz, {'a': 'A1', 'b': ['A2', 'S1']})
# új állomány ugyanabból: külön számítások
lep('megnyit ujra', lambda: g.megnyit([M + r'\halozat.geo']))
lep('sokszogvonal', g.sz_sokszog, {'p': ['A1', 'S1', 'S2', 'S3', 'A3']}, elv=lambda: g.ad.pont('S2', False) is not None)
c2 = g.ad.coo['S2']; print('   sokszög S2 hiba [mm]:', round(math.hypot(c2['E'] - igaz_s2[0], c2['N'] - igaz_s2[1]) * 1000, 1))
lep('trig vonal', g.sz_trig, {'p': ['A1', 'S1', 'S2', 'S3', 'A3']}, elv=lambda: abs(g.ad.coo['S2']['Z'] - 154.75) < 0.03)
lep('reszlet uj', lambda: g.sz_reszlet(False), elv=lambda: g.ad.pont('101', False) is not None)
lep('reszlet mind', lambda: g.sz_reszlet(True))
lep('magassag', g.sz_magassag, {'p': ['S2']})
lep('kiegy egy pont', lambda: g.sz_kiegy('p'), {'p': 'S2'})
lep('kiegy vizszintes (S1 S2 S3)', lambda: g.sz_kiegy('v'), {'ism': ['S1', 'S2', 'S3'], 'fix': []})
lep('kiegy magassagi', lambda: g.sz_kiegy('m'), {'ism': ['S1', 'S2', 'S3'], 'fix': []})
lep('kiegy 3d', lambda: g.sz_kiegy('3'), {'ism': ['S1', 'S2', 'S3'], 'fix': []})
lep('szabad allaspont', g.sz_szabad, {'p': 'S2'})
lep('hatrametszes', g.sz_hatrametszes, {'p': 'S2', 'c': []}, elv=lambda: math.hypot(g.ad.coo['S2']['E'] - igaz_s2[0], g.ad.coo['S2']['N'] - igaz_s2[1]) < 0.05)
lep('elometszes', g.sz_elometszes, {'p': 'S2', 'a': 'S1', 'b': 'S3'}, elv=lambda: math.hypot(g.ad.coo['S2']['E'] - igaz_s2[0], g.ad.coo['S2']['N'] - igaz_s2[1]) < 0.05)
lep('elometszes 3d', lambda: g.sz_elometszes(True), {'p': 'S2', 'a': 'S1', 'b': 'S3'}, elv=lambda: abs(g.ad.coo['S2']['Z'] - 154.75) < 0.05)
lep('ivmetszes', g.sz_ivmetszes, {'p': 'S2', 'a': 'S1', 'b': 'S3', 'ta': None, 'tb': None, 'o': 'balra'})
print('   ivmetszes S2 hiba:', round(math.hypot(g.ad.coo['S2']['E'] - igaz_s2[0], g.ad.coo['S2']['N'] - igaz_s2[1]), 3))
if math.hypot(g.ad.coo['S2']['E'] - igaz_s2[0], g.ad.coo['S2']['N'] - igaz_s2[1]) > 0.05:
    lep('ivmetszes jobbra', g.sz_ivmetszes, {'p': 'S2', 'a': 'S1', 'b': 'S3', 'ta': None, 'tb': None, 'o': 'jobbra'},
        elv=lambda: math.hypot(g.ad.coo['S2']['E'] - igaz_s2[0], g.ad.coo['S2']['N'] - igaz_s2[1]) < 0.05)
lep('elozetes', g.sz_elozetes)
lep('egyenes metszes', g.sz_egyenes, {'a': 'A1', 'b': 'A3', 'c': 'A2', 'd': 'A4', 'n': 'M1'}, elv=lambda: 'M1' in g.ad.coo)
lep('pont egyenesen', g.sz_pont_egyenesen, {'a': 'A1', 'b': 'A2', 't': 50, 'm': 5, 'h': None, 'n': 'PE1'}, elv=lambda: 'PE1' in g.ad.coo)
lep('hossz', g.sz_hossz, {'p': ['A1', 'A2', 'A3', 'A4']})
lep('terulet', g.sz_terulet, {'p': ['A1', 'A2', 'A3', 'A4']})
lep('ivkituzes', g.sz_iv, {'a': 'A1', 's': 'A2', 'b': 'A3', 'R': 80, 'A': 40, 'koz': 20, 'db': None, 'n': 'IV'}, elv=lambda: 'IVIK' in g.ad.coo and 'IV1' in g.ad.coo)
lep('kituzes polaris', lambda: g.sz_kituzes(True), {'a': 'S1', 'b': 'A1', 'p': ['101', '102', '103']})
lep('kituzes derekszogu', lambda: g.sz_kituzes(False), {'a': 'A1', 'b': 'A2', 'p': ['101', '102']})
for f in ('egyenes', 'kor', 'sik', 'vizszintes_sik', 'fuggoleges_sik', 'gomb'):
    lep('regresszio ' + f, lambda f=f: g.regresszio(f), {'p': ['101', '102', '103', '104', '105', '106']})
lep('regresszio parhuzamos', lambda: g.regresszio('parhuzamos'), {'p': ['101', '102', '103'], 'q': ['104', '105', '106']})
# mentés, export
ment = {}
filedialog.asksaveasfilename = lambda **k: ment['ut']
for mit, kit in (('coo_csv', 'csv'), ('mer_csv', 'm.csv'), ('html', 'html'), ('rtf', 'rtf'), ('dxf', 'dxf'), ('gama', 'xml'), ('kml', 'kml'), ('gpx', 'gpx')):
    ment['ut'] = KI + r'\exp.' + kit
    lep('export ' + mit, lambda mit=mit: g.export(mit), {}, elv=lambda: os.path.getsize(ment['ut']) > 200)
ment['ut'] = KI + r'\mentett.geo'; lep('mentes', lambda: g.ment(True), elv=lambda: os.path.exists(KI + r'\mentett.coo'))
ment['ut'] = KI + r'\jk.txt'; lep('jk mentes', g.jk_ment)
# transzformáció: helyi rendszer -> EOV
lep('megnyit helyi', lambda: g.megnyit([M + r'\helyi.csv']), elv=lambda: len(g.ad.coo) == 7)
cel = g.adatok[-2].nev
g._masik = lambda cim: g.adatok[-2] if g.ad is not g.adatok[-2] else g.adatok[-1]
for t in ('4', '3', 'affin'):
    lep('transzformacio ' + t, lambda t=t: g.transzformal(t), {'alk': False, 'prm': False})
ment['ut'] = KI + r'\tr.prm'
lep('transzformacio alkalmaz + prm', lambda: g.transzformal('4'), {'alk': True, 'prm': True}, elv=lambda: abs(g.ad.coo['S2']['E'] - igaz_s2[0]) < 0.05 and os.path.exists(KI + r'\tr.prm'))
lep('magassagi transzformacio', g.transz_mag, elv=lambda: abs(g.ad.coo['S2']['Z'] - 154.75) < 0.05)
lep('elteresek', g.elteresek, {})
lep('osszevon', g.osszevon)
# szerkesztés
lep('uj allomany', g.uj_allomany)
lep('uj pont', g.uj_pont, {'p': 'X1', 'E': 100.0, 'N': 200.0, 'Z': 10.0, 'kod': 'k'}, elv=lambda: g.ad.coo['X1']['E'] == 100)
lep('uj allas', g.uj_allas, {'p': 'X1', 'ih': 1.5});
lep('uj meres', g.uj_meres, {'p': 'X2', 'hz': 0.5, 'v': 1.57, 'ft': 50.0, 'vt': None, 'dm': None, 'jm': 1.6, 'kod': ''}, elv=lambda: len(g.ad.allasok[0]['mer']) == 1)
lep('cella szerk', lambda: (g._cella(g.coo, 'X1', 'E', '101,5'), g._cella(g.mer, 'm0_0', 'hz', '10-30-00')), elv=lambda: g.ad.coo['X1']['E'] == 101.5 and abs(g.ad.allasok[0]['mer'][0]['hz'] - math.radians(10.5)) < 1e-12)
lep('csere', lambda: g.csere('E', 'N'), elv=lambda: g.ad.coo['X1']['N'] == 101.5)
lep('veglegesit', g.veglegesit); lep('taj torol', g.taj_torol); lep('koord torol', lambda: g.koord_torol('mind'))
lep('parameterek', g.parameterek, {'szog': 'GON', 'tizedes': 2.0}, elv=lambda: g.P.szog == 'GON' and g.P.tizedes == 2)
g.P.szog, g.P.tizedes = 'DMS', 3
# DTM
lep('megnyit terep', lambda: g.megnyit([M + r'\terep.csv']), elv=lambda: len(g.ad.coo) == 250)
lep('dtm letrehoz', g.dtm_letrehoz, {'p': [], 'el': None, 'h': []}, elv=lambda: g.dtm is not None and len(g.dtm.t) > 400)
lep('dtm szintvonal', g.dtm_szintvonal, {'k': 0.5}, elv=lambda: len(g.szintv) > 5)
lep('dtm metszet', g.dtm_metszet, {'a': 'T1', 'b': 'T3', 'l': 10.0, 'n': ''})
lep('dtm terfogat', g.dtm_terfogat, {'h': 150.0})
lep('dtm interpolal', g.dtm_interpolal, {'p': ['T10'], 'ir': False})
lep('dtm stat', g.dtm_stat)
terep = g.ad
lep('megnyit terep_utan', lambda: g.megnyit([M + r'\terep_utan.csv']))
g._valt(g.adatok.index(terep)); g._masik = lambda cim: g.adatok[-1]
lep('dtm letrehoz ujra', g.dtm_letrehoz, {'p': [], 'el': None, 'h': []})
ment['ut'] = KI + r'\kul.asc'
lep('dtm kulonbseg', g.dtm_kulonbseg, {'l': 1.0, 'asc': True}, elv=lambda: os.path.exists(KI + r'\kul.asc'))
for mit, kit in (('dxf', 'dxf'), ('asc', 'asc'), ('landxml', 'xml'), ('x3d', 'x3d'), ('kml', 'kml')):
    ment['ut'] = KI + r'\dtm.' + kit
    lep('dtm export ' + mit, lambda mit=mit: g.dtm_export(mit), {'k': 1.0, 'l': 2.0}, elv=lambda: os.path.getsize(ment['ut']) > 500)
# AI-segéd: kulcsszavas
hivva = []
for nev in ('sz_terulet', 'sz_sokszog', 'dtm_terfogat', 'sz_kiegy', 'transzformal', 'dtm_kulonbseg'):
    setattr(g, nev, lambda *a, _n=nev: hivva.append(_n))
for s, var in (('mekkora a terület?', 'sz_terulet'), ('számold ki a sokszögvonalat', 'sz_sokszog'), ('térfogat 150 m felett', 'dtm_terfogat'),
               ('hálózat kiegyenlítése', 'sz_kiegy'), ('Helmert transzformáció', 'transzformal'), ('földtömeg', 'dtm_kulonbseg')):
    g.parancs.set(s); g.ai_parancs()
    lep('AI parancs: ' + s, lambda: None, elv=lambda: hivva and hivva[-1] == var)
# bemérés átvétele
app.v['meres'].set(PROJ + r'\proba_Tatabanya\teszt_ismeretlen_kodok.txt'); app.betolt(); pump(1.5)
lep('bemeres atvesz', g.bemeres_atvesz, elv=lambda: g.ad.nev.startswith('bemérés') and len(g.ad.coo) == len(app.pts))
# képernyőkép
g._valt(g.adatok.index(terep)); g.fulek.select(2); app.folap.select(1); pump(0.8)
try:
    from PIL import ImageGrab
    app.lift(); app.attributes('-topmost', True); pump(0.6)
    x, y = app.winfo_rootx(), app.winfo_rooty()
    ImageGrab.grab((x, y, x + app.winfo_width(), y + app.winfo_height())).save(S + r'\geo_kep_terkep.png')
    g._valt(0); g.fulek.select(1); pump(0.6)
    ImageGrab.grab((x, y, x + app.winfo_width(), y + app.winfo_height())).save(S + r'\geo_kep_meres.png')
    app.folap.select(0); pump(0.6)
    ImageGrab.grab((x, y, x + app.winfo_width(), y + app.winfo_height())).save(S + r'\geo_kep_bemeres.png')
except Exception as e:
    print('képernyőkép nem készült:', e)
open(S + r'\geo_jk.txt', 'w', encoding='utf-8').write(g.jk.get('1.0', 'end'))
app.destroy()
print('\nHIBÁS LÉPÉSEK:', hibak if hibak else 'nincs')
