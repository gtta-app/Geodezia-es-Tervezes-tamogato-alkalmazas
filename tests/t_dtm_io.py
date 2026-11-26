# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import sys, math, random, os, time
sys.path.insert(0, PROJ)
os.environ['EZDXF_DISABLE_C_EXT'] = '1'
import geo_mag as G, geo_dtm as D, geo_io as IO
random.seed(5)
T = os.path.dirname(os.path.abspath(__file__)) + r'\geo_t'
os.makedirs(T, exist_ok=True)
ok = True
def chk(nev, felt, info=''):
    global ok
    print(('OK   ' if felt else 'HIBA ') + nev, info); ok = ok and felt

# sík: z = 100 + 0.01E + 0.02N egy 100x60-as téglalapon
pts = [('s%d' % i, e, n, 100 + 0.01 * e + 0.02 * n) for i, (e, n) in enumerate([(0, 0), (100, 0), (100, 60), (0, 60)])]
pts += [('p%d' % i, random.uniform(1, 99), random.uniform(1, 59), 0) for i in range(300)]
pts = [(a, e + 650000, n + 240000, 100 + 0.01 * e + 0.02 * n) for a, e, n, _ in pts]
t0 = time.time(); d = D.Dtm(pts); s = d.statisztika()
chk('delaunay terulet', abs(s['terulet'] - 6000) < 1e-6 and s['haromszogek'] == 2 * 304 - 2 - 4, (s['haromszogek'], s['terulet'], round(time.time() - t0, 2)))
chk('magassag', abs(d.magassag(650050, 240030) - (100 + .5 + .6)) < 1e-6 and d.magassag(649000, 240030) is None)
v = d.terfogat(100.0)   # átlagmagasság a sík felett: 0.5+0.6 = 1.1 -> 6600
chk('terfogat', abs(v['fent'] - 6600) < 1e-4 and v['lent'] < 1e-9, v['fent'])
v = d.terfogat(101.1)   # a középsíkon: fent = lent
chk('terfogat vegyes', abs(v['terfogat']) < 1e-4 and v['fent'] > 100 and abs(v['fent'] - v['lent']) < 1e-4, (v['fent'], v['lent']))
# analitikus: z-101.1 = 0.01(e-50)+0.02(n-30); fent térfogat numerikusan
num = sum(max(0, 0.01 * (e + .5 - 50) + 0.02 * (n + .5 - 30)) for e in range(100) for n in range(60))
chk('terfogat fent ertek', abs(v['fent'] - num) / num < 2e-3, (v['fent'], num))
sv = d.szintvonalak(0.5)
hossz = {h: sum(math.hypot(l[i + 1][0] - l[i][0], l[i + 1][1] - l[i][1]) for l in v_ for i in range(len(l) - 1)) for h, v_ in sv.items()}
# a 101.0 szintvonal: 0.01e+0.02n = 1 -> (100,0)-(0,50): hossz = sqrt(100^2+50^2)
chk('szintvonal', abs(hossz[101.0] - math.hypot(100, 50)) < 1e-4 and len(sv[101.0]) == 1, (hossz.get(101.0), len(sv[101.0])))
m = d.metszet((650000, 240000), (650100, 240060), 10)
chk('metszet', abs(m[-1][0] - math.hypot(100, 60)) < 1e-9 and abs(m[-1][3] - 102.2) < 1e-6 and len(m) == 13, len(m))
pts2 = [(a, e, n, z + 0.5) for a, e, n, z in pts]
k = D.terfogat_kulonbseg(d, D.Dtm(pts2), 2.0)
chk('terfogat kulonbseg', abs(k['feltoltes'] - 3000) < 1 and k['bevagas'] == 0, k['feltoltes'])
# nagyobb pontszám sebesség
big = [(str(i), random.uniform(0, 1000), random.uniform(0, 1000), random.uniform(90, 110)) for i in range(3000)]
t0 = time.time(); db = D.Dtm(big); chk('3000 pont', len(db.t) > 5900, (len(db.t), round(time.time() - t0, 1), 's'))
# Delaunay-feltétel szúrópróba
import itertools
rossz = 0
for t in random.sample(db.t, 150):
    (ax, ay), (bx, by), (cx, cy) = (db.xy[i] for i in t)
    dd = 2 * (ax * (by - cy) + bx * (cy - ay) + cx * (ay - by))
    ux = ((ax * ax + ay * ay) * (by - cy) + (bx * bx + by * by) * (cy - ay) + (cx * cx + cy * cy) * (ay - by)) / dd
    uy = ((ax * ax + ay * ay) * (cx - bx) + (bx * bx + by * by) * (ax - cx) + (cx * cx + cy * cy) * (bx - ax)) / dd
    r2 = (ax - ux) ** 2 + (ay - uy) ** 2
    if any((x - ux) ** 2 + (y - uy) ** 2 < r2 * (1 - 1e-9) for x, y in db.xy): rossz += 1
chk('delaunay ures kor', rossz == 0, rossz)

# --- IO
ad = G.Adat('teszt')
ad.beallit('1', 650100.123, 240200.456, 123.45, 'ap'); ad.beallit('2', 650300.0, 240250.0, 125.0); ad.beallit('3', 650200.5, 240400.25, elozetes=True)
a = ad.uj_allas('1', 1.52); a['mer'] += [{'id': '2', 'hz': 0.5, 'v': 1.55, 'ft': 206.2, 'jm': 1.6}, {'id': '3', 'hz': 1.5, 'vt': 223.5, 'kod': 'kerites'}]
IO.geo_ir(ad, T + r'\teszt.geo'); b = IO.geo_olvas(T + r'\teszt.coo')
chk('geo oda-vissza', b.coo['1']['E'] == 650100.123 and b.coo['3']['elozetes'] and b.allasok[0]['ih'] == 1.52
    and abs(b.allasok[0]['mer'][0]['v'] - 1.55) < 1e-9 and b.allasok[0]['mer'][1]['kod'] == 'kerites' and b.coo['1']['kod'] == 'ap')
# a formátumleírás mintája
open(T + r'\minta.geo', 'w').write('{2 11} {3 1.45}\n{62 12} {21 5.164598941}\n{5 5004} {7 5.713640739}\n{5 5002} {7 5.930037326} {11 954.73} {6 1.30}\n')
open(T + r'\minta.coo', 'w').write('{5 1_sp} {139 123.94770} {38 89929.8365} {37 3249.9968}\n')
b = IO.geo_olvas(T + r'\minta.geo')
chk('geo/coo minta', len(b.allasok[0]['mer']) == 3 and abs(b.allasok[0]['mer'][0]['hz'] - 5.164598941) < 1e-12 and b.coo['1_sp']['E'] == 89929.8365 and b.coo['1_sp']['Z'] == 123.9477)
# a bemérés GNSS txt-je
b, megj = IO.betolt(PROJ + r'\proba_Tatabanya\teszt_ismeretlen_kodok.txt')
print('   ', megj, len(b.coo), list(b.coo.items())[:1])
chk('gnss txt', len(b.coo) > 5 and all(c['E'] > 400000 > c['N'] for c in b.coo.values()))
open(T + r'\xy.csv', 'w').write('1;240200.45;650100.12;123.4;ap\n2;240250.00;650300.00;125.0;\n')
b, megj = IO.betolt(T + r'\xy.csv'); chk('csv X,Y sorrend', b.coo['1']['E'] == 650100.12 and b.coo['1']['N'] == 240200.45, megj)
open(T + r'\m.dmp', 'w').write('1;2;10-20-30;89-30-00;206.20;1.60;1.52;\n1;3;95-00-00;90-10-00;223.50;1.60;1.52;kerites\n2;1;190-20-30;90-30-00;206.21;1.60;1.48;\n')
b, megj = IO.betolt(T + r'\m.dmp'); chk('dmp', len(b.allasok) == 2 and abs(b.allasok[0]['mer'][0]['hz'] - math.radians(10 + 20 / 60 + 30 / 3600)) < 1e-12 and b.allasok[1]['ih'] == 1.48)
# GSI-8: állás + két mérés (gon, mm)
open(T + r'\m.gsi', 'w').write('110001+00000100 84..10+00100000 85..10+00200000 86..10+00050000 88..10+00001500\n'
                               '110002+00000101 21.322+10000000 22.322+09950000 31..00+00123456 87..10+00001600\n'
                               '*110003+0000000000000102 21.324+0000000012345670 22.324+0000000009000000 31..06+0000000001234567 87..16+0000000000016000\n')
b, megj = IO.betolt(T + r'\m.gsi'); m0, m1 = b.allasok[0]['mer']
chk('gsi', b.allasok[0]['id'] == '100' and b.allasok[0]['ih'] == 1.5 and abs(m0['hz'] - math.pi / 2) < 1e-9 and m0['ft'] == 123.456 and m0['jm'] == 1.6
    and abs(m1['hz'] - math.radians(123 + 45 / 60 + 67 / 3600)) < 1e-9 and abs(m1['ft'] - 123.4567) < 1e-9 and b.coo['100']['E'] == 100.0, (m0, m1))
# exportok
IO.coo_csv_ir(ad, T + r'\ki.csv'); IO.meres_csv_ir(ad, T + r'\ki_m.csv')
fej, sorok = IO.meres_tabla(ad)
IO.html_ir(T + r'\ki.html', 'Teszt', [('Mérések', fej, sorok)], 'jegyzőkönyv\n  sor'); IO.rtf_ir(T + r'\ki.rtf', 'Teszt – ékezetes', [('Mérések', fej, sorok)], 'jk')
IO.gama_xml_ir(ad, T + r'\ki.xml', G.Param()); IO.kml_ir(ad, T + r'\ki.kml', [['1', '2']]); IO.gpx_ir(ad, T + r'\ki.gpx')
IO.dxf_ir(ad, T + r'\ki.dxf', meresek=True, vonalak=[['1', '2', '3']], dtm=d, szintvonal=0.5)
import ezdxf
doc = ezdxf.readfile(T + r'\ki.dxf'); tip = {}
for e in doc.modelspace(): tip[e.dxftype()] = tip.get(e.dxftype(), 0) + 1
chk('dxf', tip.get('POINT') == 3 and tip.get('3DFACE') == len(d.t) and tip.get('LWPOLYLINE', 0) > 3 and len(doc.audit().errors) == 0, tip)
b = IO.dxf_pontok_olvas(T + r'\ki.dxf'); chk('dxf pontok vissza', len(b.coo) >= 3)
e0, n0, nc, nr, r = d.racs(5.0); IO.dtm_ascii_racs(T + r'\ki.asc', e0, n0, 5.0, r); IO.dtm_landxml(d, T + r'\ki_dtm.xml'); IO.dtm_x3d(d, T + r'\ki.x3d'); IO.dtm_kml(d, T + r'\ki_dtm.kml')
chk('racs', nc == 21 and nr == 13 and abs(r[0][0] - 100) < 1e-6)
import xml.dom.minidom as X
for f in ('ki.xml', 'ki.kml', 'ki.gpx', 'ki_dtm.xml', 'ki.x3d', 'ki_dtm.kml'): X.parse(T + '\\' + f)
chk('xml-ek ervenyesek', True)
# EOV -> WGS84: vetületi kezdőpont és ismert hely (Országház kb. 47.5071, 19.0456)
la, lo, h = IO.eov_wgs84(650000, 200000)
print('    kezdopont', la, lo)
la2, lo2, _ = IO.eov_wgs84(649500, 240500)
print('    649500,240500 ->', la2, lo2)
chk('eov kezdopont', abs(la - 47.1444) < 0.002 and abs(lo - 19.0486) < 0.003)
chk('eov tavolsag', abs((la2 - la) * 111200 - 40500) < 150, (la2 - la) * 111200)
print('MINDEN OK' if ok else 'VAN HIBA')

