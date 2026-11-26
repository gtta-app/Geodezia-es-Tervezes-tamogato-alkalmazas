# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Műszerformátum-beolvasók próbája: a formátumleírás szerint összeállított mintasorok visszaolvasása."""
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import sys, os, math
sys.path.insert(0, PROJ); os.environ['EZDXF_DISABLE_C_EXT'] = '1'
import geo_io as IO, geo_muszer as M, geo_mag as G
T = os.path.dirname(os.path.abspath(__file__)) + r'\muszer_t'; os.makedirs(T, exist_ok=True)
HZ, V = G.szog_olvas('123-45-20'), G.szog_olvas('91-15-05')
HZ1, V1 = G.szog_olvas('10-30-20'), G.szog_olvas('89-30-10')
ok = True
def proba(nev, fajl, szoveg, tav=True, coo=True, kod=True, t1=True, kodolas='utf-8'):
    global ok
    ut = os.path.join(T, fajl); open(ut, 'w', encoding=kodolas, newline='\n').write(szoveg)
    try:
        ad, megj = IO.betolt(ut)
    except Exception as e:
        ok = False; print(f'HIBA {nev}: {type(e).__name__}: {e}'); return None
    h = []
    a = next((x for x in ad.allasok if x['id'] == 'S'), None)
    if a is None: h.append('nincs S álláspont')
    else:
        if a.get('ih') != 1.5: h.append(f"ih={a.get('ih')}")
        m = next((x for x in a['mer'] if x['id'] == 'T2'), None)
        if m is None: h.append('nincs T2 mérés')
        else:
            if abs(G.kis(m.get('hz', 9) - HZ)) > 1e-7: h.append(f"hz={G.szog_ir(m.get('hz'), 'DMS', 1)}")
            if abs(m.get('v', 9) - V) > 1e-7: h.append(f"v={G.szog_ir(m.get('v'), 'DMS', 1)}")
            if tav and abs((m.get('ft') or 0) - 56.789) > 1e-6: h.append(f"ft={m.get('ft')}")
            if m.get('jm') != 1.7: h.append(f"jm={m.get('jm')}")
            if kod and m.get('kod') != 'kerites': h.append(f"kod={m.get('kod')}")
        if t1:
            m1 = next((x for x in a['mer'] if x['id'] == 'T1'), None)
            if m1 is None or abs(G.kis(m1.get('hz', 9) - HZ1)) > 1e-7: h.append('T1 irány hibás: ' + str(m1))
    if coo:
        c = ad.coo.get('S', {})
        if (c.get('E'), c.get('N'), c.get('Z')) != (1000.0, 2000.0, 100.0): h.append(f"S koordináta={c}")
    ok = ok and not h
    print(('OK   ' if not h else 'HIBA ') + f'{nev:18} ({megj})' + (': ' + '; '.join(h) if h else ''))
    return ad

# --- Trimble M5 (119 karakteres sorok)
def m5(tip, info='', kod='', pn='', blokkok=()):
    s = list(' ' * 119)
    def be(p, t):
        s[p:p + len(t)] = t
    be(0, 'For M5'); be(7, 'Adr'); be(11, '00001'); be(17, tip)
    if tip == 'TI': be(21, info)
    else: be(31, kod.ljust(5)); be(36, pn.rjust(12))
    for i, (t, ert, e) in enumerate(blokkok):
        p = 49 + 23 * i; be(p, t.ljust(2)); be(p + 3, ert.rjust(14)); be(p + 18, e.ljust(4))
    return ''.join(s)
sorok = [m5('TI', 'POLAR'),
         m5('PI', kod='S', pn='S', blokkok=[('Y', '1000.000', 'm'), ('X', '2000.000', 'm'), ('Z', '100.000', 'm')]),
         m5('TI', blokkok=[('ih', '1.500', 'm')]),
         m5('TI', blokkok=[('th', '1.600', 'm')]),
         m5('PI', kod='', pn='T1', blokkok=[('Hz', '10.3020', 'DMS'), ('V1', '89.3010', 'DMS')]),
         m5('TI', blokkok=[('th', '1.700', 'm')]),
         m5('PI', kod='kerit', pn='T2', blokkok=[('SD', '56.789', 'm'), ('Hz', '123.4520', 'DMS'), ('V1', '91.1505', 'DMS')])]
ad = proba('Trimble M5', 't.m5', '\n'.join(sorok) + '\n', kod=False)
if ad: print('     kód:', ad.allasok[0]['mer'][-1].get('kod'))
# gon egységgel és magassági szöggel (V3)
sorok[-1] = m5('PI', kod='kerit', pn='T2', blokkok=[('SD', '56.789', 'm'), ('Hz', f'{math.degrees(HZ) / 0.9:.5f}', 'gon'), ('V3', f'{(90 - math.degrees(V)) / 0.9:.5f}', 'gon')])
ad = IO.betolt((lambda u: (open(u, 'w').write('\n'.join(sorok) + '\n'), u)[1])(T + r'\t2.m5'))[0]
m = ad.allasok[0]['mer'][-1]; j = abs(G.kis(m['hz'] - HZ)) < 2e-7 and abs(m['v'] - V) < 2e-7; ok = ok and j
print(('OK   ' if j else 'HIBA ') + 'Trimble M5 gon + magassági szög')

# --- Trimble JobXML
jxl = f'''<?xml version="1.0" encoding="UTF-8"?><JOBFile jobName="t" version="5.6"><FieldBook>
<PointRecord ID="1"><Name>S</Name><Code>ALL</Code><Method>KeyedIn</Method><Grid><North>2000.000</North><East>1000.000</East><Elevation>100.000</Elevation></Grid></PointRecord>
<StationRecord ID="10"><StationName>S</StationName><TheodoliteHeight>1.500</TheodoliteHeight></StationRecord>
<TargetRecord ID="20"><TargetHeight>1.600</TargetHeight></TargetRecord>
<PointRecord ID="2"><Name>T1</Name><Code></Code><StationID>10</StationID><TargetID>20</TargetID><Circle><HorizontalCircle>{math.degrees(HZ1):.10f}</HorizontalCircle><VerticalCircle>{math.degrees(V1):.10f}</VerticalCircle></Circle></PointRecord>
<TargetRecord ID="21"><TargetHeight>1.700</TargetHeight></TargetRecord>
<PointRecord ID="3"><Name>T2</Name><Code>kerites</Code><StationID>10</StationID><TargetID>21</TargetID><Circle><HorizontalCircle>{math.degrees(HZ):.10f}</HorizontalCircle><VerticalCircle>{math.degrees(V):.10f}</VerticalCircle><EDMDistance>56.789</EDMDistance></Circle></PointRecord>
</FieldBook></JOBFile>'''
proba('Trimble JobXML', 't.jxl', jxl)

# --- Topcon GTS-700 (két távcsőállással a T2-re)
gts = '''GTS-700 v2.0
JOB     TESZT,proba
UNITS   M,D
STN     S,1.500,ALL
XYZ     1000.000,2000.000,100.000
BS      T1,1.600
HV      10.3020,89.3010
SS      T2,1.700,kerites
SD      123.4520,91.1505,56.789
SS      T2,1.700,kerites
SD      303.4520,268.4455,56.789
'''
ad = proba('Topcon GTS-700', 't.gts7', gts)
if ad:
    j = len(ad.allasok[0]['mer']) == 2; ok = ok and j; print(('OK   ' if j else 'HIBA ') + '  két távcsőállás közepelve (egy sor marad):', len(ad.allasok[0]['mer']))
proba('Topcon GTS-700 HD', 't2.700', gts.replace('SD      123.4520,91.1505,56.789\nSS      T2,1.700,kerites\nSD      303.4520,268.4455,56.789\n', 'HV      123.4520,91.1505\n'), tav=False)
open(T + r'\t3.yxz', 'w').write('S,2000.000,1000.000,100.000,ALL\nT9,2010.5,1020.25,101.0,fa\n')
ad = M.topcon_coo(T + r'\t3.yxz'); j = ad.coo['S']['N'] == 2000.0 and ad.coo['T9']['E'] == 1020.25; ok = ok and j
print(('OK   ' if j else 'HIBA ') + 'Topcon koordináták (.yxz)', ad.coo['T9'])

# --- Topcon GTS-210
r2 = ('+00056789m0911505+1234520' + 'd+00056700' + 't00+0000+000').ljust(47) + '_*kerites_,1.700'
r1 = '0893010+0103020d0000'.ljust(24) + '_*_,1.600'
t210 = "_'S_(ALL)1.500_+T1_ <" + r1 + "_+T2_ ?" + r2 + "_+S         _ x+002000000_ y+001000000_ z+000100000"
proba('Topcon GTS-210', 't.210', t210 + '\n')

# --- SurvCE RW5
rw5 = '''JB,NMTESZT,DT11-16-2026,TM10:00:00
MO,AD0,UN1,SF1.00000000,EC0,EO0.0,AU0
--proba
SP,PNS,N 2000.000,E 1000.000,EL100.000,--ALL
OC,OPS,N 2000.000,E 1000.000,EL100.000,--ALL
LS,HI1.500,HR1.600
BK,OPS,BPT1,BS10.3020,BC0.0000
LS,HI1.500,HR1.700
SS,OPS,FPT2,AR123.4520,ZE91.1505,SD56.789,--kerites
'''
proba('SurvCE RW5', 't.rw5', rw5)
proba('SurvCE RW5 (VA)', 't2.rw5', rw5.replace('ZE91.1505', 'VA-1.1505'))

# --- FOIF (szögek fél másodpercben)
fs = lambda r: f'{math.degrees(r) * 7200:.0f}'
foif = f''' TESZT,2,2,2026,11,16,10,0,0,0,0,0,0,1013,20,0,0,0
A,S,2000.000,1000.000,100.000,1.500,0,2026,11,16,10,0,0
F,T1,{fs(HZ1)},{fs(V1)},0.000,0.000,0.000,1.600,0,0,0,0,0
F,T2,{fs(HZ)},{fs(V)},56.775,56.789,-1.239,1.700,0,0,0,0,0
'''
proba('FOIF', 't.mes', foif, kod=False)

# --- Sokkia SDR33 (tizedes fok)
f16 = lambda x: str(x).ljust(16)
sdr = ('00NMSDR33 V04-04.02     01-Jan-02 00:00 111121\n'
       '10NMTESZT           121111\n'
       '02TP' + f16('S') + f16('1000.000') + f16('2000.000') + f16('100.000') + f16('1.500') + f16('ALL') + '\n'
       '03NM' + f16('1.600') + '\n'
       '09F1' + f16('S') + f16('T1') + f16('') + f16(f'{math.degrees(V1):.8f}') + f16(f'{math.degrees(HZ1):.8f}') + f16('') + '\n'
       '03NM' + f16('1.700') + '\n'
       '09F1' + f16('S') + f16('T2') + f16('56.789') + f16(f'{math.degrees(V):.8f}') + f16(f'{math.degrees(HZ):.8f}') + f16('kerites') + '\n')
proba('Sokkia SDR33', 't.sdr', sdr)

# --- Sokkia SET
sset = '''A,SET4,12345
M,26.11.16,S,ALL,1.500,20,1013,1000.000,2000.000,100.000,0,0,0,0,0,0,0,0,0,0,1,0,AA
T1,Ee,0000,?,1.600,0,89.3010,10.3020,0,0,BB
T2,Ea,0000,kerites,1.700,0,56.789,91.1505,123.4520,CC
'''
proba('Sokkia SET', 't.scr', sset)

# --- Nikon
nik = '''1,2,MD,S-1.500,1000.000,2000.000,100.000
1,0,MD,T1,0,10.3020,89.3010,1.600
1,0,MD,T2,56.789,123.4520,91.1505,1.700
0,0,MD,T3,10.0,1.0000,90.0000,1.5
'''
proba('Nikon .nik', 't.nik', nik, kod=False)
raw = '''CO,Dist Units: Metres
CO,Angle Units: DDDMMSS
CO,Coord Order: NEZ
MP,S,,2000.000,1000.000,100.000,ALL
ST,S,,T1,,1.500,0.0000,0.0000
F1,T1,1.600,,10.3020,89.3010,10:00:00
SS,T2,1.700,56.789,123.4520,91.1505,10:01:00,kerites
'''
proba('Nikon RAW', 't.raw', raw)

# --- Geodimeter (két távcsőállás a T2-re: 17/18 címkék)
job = '''50=TESZT
2=S
3=1.500
37=2000.000
38=1000.000
39=100.000
62=T1
6=1.600
21=10.3020
8=89.3010
5=T2
4=kerites
6=1.700
7=123.4520
8=91.1505
17=303.4520
18=268.4455
9=56.789
'''
proba('Geodimeter .job', 't.job', job)
gdt = '''"1,2=S 3=1.500 37=2000.000 38=1000.000 39=100.000 "
"2,5=T1 6=1.600 7=10.3020 8=89.3010 "
"3,4=kerites 5=T2 6=1.700 7=123.4520 8=91.1505 9=56.789 "
'''
proba('Geodat 124', 't.gdt', gdt)
# a formátum leírásában szereplő Geodat-minta
open(T + r'\ge.gdt', 'w').write('"1,2=6001 3=1.580 "\n"2,4=JEL 5=6002 6=1.590 7=289.2244 8=90.2016 9=21.471 "\n"3,4=KER 5=6001 6=1.500 7=149.4940 8=89.5136 9=6.146 "\n')
ad = IO.betolt(T + r'\ge.gdt')[0]; m = ad.allasok[0]['mer'][0]
j = ad.allasok[0]['id'] == '6001' and ad.allasok[0]['ih'] == 1.58 and m['id'] == '6002' and G.szog_ir(m['hz']) == '289-22-44' and G.szog_ir(m['v']) == '90-20-16' and m['ft'] == 21.471 and m['kod'] == 'JEL'
ok = ok and j; print(('OK   ' if j else 'HIBA ') + 'Geodat 124 – a leírás mintasorai', m)
# a korábbi formátumok felismerése változatlan
for f, vart in ((PROJ + r'\geo_minta\halozat.geo', 'geo/coo'), (PROJ + r'\geo_minta\terep.csv', 'koordinátajegyzék'), (PROJ + r'\proba_Tatabanya\teszt_ismeretlen_kodok.txt', 'koordinátajegyzék')):
    megj = IO.betolt(f)[1]; j = megj.startswith(vart); ok = ok and j; print(('OK   ' if j else 'HIBA ') + f'{os.path.basename(f)} → {megj[:40]}')
print('MINDEN OK' if ok else 'VAN HIBA')

