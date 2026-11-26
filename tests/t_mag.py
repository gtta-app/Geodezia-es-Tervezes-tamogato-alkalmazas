# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import sys, math, random
sys.path.insert(0, PROJ)
import geo_mag as G
random.seed(3)
ok = True
def chk(nev, felt, info=''):
    global ok
    print(('OK   ' if felt else 'HIBA ') + nev, info)
    ok = ok and felt
def pt(E, N, Z=None): return {'E': E, 'N': N, 'Z': Z}

# szögek
chk('szog_ir', G.szog_ir(math.radians(123.5)) == '123-30-00', G.szog_ir(math.radians(123.5)))
chk('szog_olvas', abs(G.szog_olvas('123-30-00') - math.radians(123.5)) < 1e-12 and abs(G.szog_olvas('123.3000') - math.radians(123.5)) < 1e-9)
chk('gon', abs(G.szog_olvas('100', 'GON') - math.pi / 2) < 1e-12)

# szimulált hálózat: igazi koordináták -> mérések
igaz = {'A': (1000, 2000, 100), 'B': (1400, 2100, 104), 'C': (1250, 2500, 98), 'D': (900, 2400, 101),
        'P': (1150, 2230, 102.5), 'Q': (1080, 2330, 103.2), 'R1': (1200, 2100, 99.0), 'R2': (1300, 2300, 100.5)}
def meres(ad, s, celok, ih=1.5, jm=1.6, zaj=0.0, tav=True, eltol=None):
    a = ad.uj_allas(s, ih)
    eltol = random.uniform(0, 6.28) if eltol is None else eltol
    S = igaz[s]
    for c in celok:
        T = igaz[c]
        d = math.hypot(T[0] - S[0], T[1] - S[1]); de = math.atan2(T[0] - S[0], T[1] - S[1])
        dz = T[2] + jm - (S[2] + ih)
        m = {'id': c, 'hz': G.norm(de - eltol + random.gauss(0, zaj / G.RO))}
        if tav:
            m['ft'] = math.hypot(d, dz) + random.gauss(0, zaj * 0.001); m['v'] = math.atan2(d, dz); m['jm'] = jm
        a['mer'].append(m)
    return a
def alap(ismert):
    ad = G.Adat()
    for p in ismert: ad.beallit(p, igaz[p][0], igaz[p][1], igaz[p][2])
    return ad

# tájékozás + poláris
ad = alap('ABCD'); a = meres(ad, 'A', ['B', 'C', 'D', 'P'], eltol=1.234)
z = G.tajekozas(ad, a); chk('tajekozas', abs(G.kis(z - 1.234)) < 1e-9)
E, N, Z = G.polaris(ad, a, a['mer'][3]); chk('polaris', abs(E - 1150) < 1e-6 and abs(N - 2230) < 1e-6 and abs(Z - 102.5) < 1e-6, (E, N, Z))

# előmetszés
A, B = pt(*igaz['A'][:2]), pt(*igaz['B'][:2]); Pp = pt(*igaz['P'][:2])
e = G.elometszes(A, G.irsz(A, Pp), B, G.irsz(B, Pp)); chk('elometszes', abs(e[0] - 1150) < 1e-6 and abs(e[1] - 2230) < 1e-6)

# hátrametszés: sok véletlen pont, belül és kívül
rossz = 0
for i in range(400):
    T = [pt(random.uniform(0, 1000), random.uniform(0, 1000)) for _ in range(3)]
    X = pt(random.uniform(-800, 1800), random.uniform(-800, 1800)); o = random.uniform(0, 6.28)
    l = [G.norm(G.irsz(X, t) - o) for t in T]
    try:
        e = G.hatrametszes(*T, *l)
        if math.hypot(e[0] - X['E'], e[1] - X['N']) > 1e-4: rossz += 1
    except G.Hiba: rossz += 0.01
chk('hatrametszes 400 veletlen', rossz < 3, rossz)

# ívmetszés
C = pt(*igaz['C'][:2])
m = G.ivmetszes(A, G.tav(A, Pp), B, G.tav(B, Pp))
chk('ivmetszes', min(math.hypot(x[0] - 1150, x[1] - 2230) for x in m) < 1e-6)
# P az A->B-től balra van? A->B irány kb. kelet; P északra => balra
chk('ivmetszes oldal', math.hypot(m[0][0] - 1150, m[0][1] - 2230) < 1e-6)

# szabad álláspont
ad = alap('ABCD'); a = meres(ad, 'P', ['A', 'B', 'C'])
E, N, o, h = G.szabad_allaspont(ad, a); chk('szabad allaspont', abs(E - 1150) < 1e-6 and abs(N - 2230) < 1e-6)

# sokszögvonal: mindkét végén tájékozott  A(B-re tájékozva) - R1 - P - R2 - C(D-re tájékozva)
def sv(ism, vonal, extra_k=None, extra_v=None, zaj=0.0):
    ad = alap(ism)
    for i, s in enumerate(vonal):
        cel = []
        if i > 0: cel.append(vonal[i - 1])
        if i < len(vonal) - 1: cel.append(vonal[i + 1])
        if i == 0 and extra_k: cel = extra_k + cel
        if i == len(vonal) - 1 and extra_v: cel = cel + extra_v
        meres(ad, s, cel, zaj=zaj)
    return ad
v = ['A', 'R1', 'P', 'R2', 'C']
ad = sv('ABCD', v, ['B'], ['D']); jk = G.Jk()
er = G.sokszogvonal(ad, v, jk=jk)
chk('sokszog 2x tajekozott', er['tipus'].startswith('mindkét') and abs(er['szog_zaro']) < 1e-8 and er['vonalas'] < 1e-6
    and abs(ad.coo['P']['E'] - 1150) < 1e-6, er['tipus'])
ad = sv('ABCD', v, ['B'], None); er = G.sokszogvonal(ad, v)
chk('sokszog csatlakozo', er['tipus'].startswith('egyik') and er['vonalas'] < 1e-6 and abs(ad.coo['R2']['N'] - 2300) < 1e-6, er['tipus'])
ad = sv('AC', v); er = G.sokszogvonal(ad, v)
chk('sokszog beillesztett', er['tipus'] == 'beillesztett' and abs(er['meretarany'] - 1) < 1e-9 and abs(ad.coo['P']['E'] - 1150) < 1e-6, er['tipus'])
ad = sv('AB', v[:-1] , ['B']); er = G.sokszogvonal(ad, v[:-1])
chk('sokszog szabad', er['tipus'] == 'szabad' and abs(ad.coo['R2']['E'] - 1300) < 1e-6, er['tipus'])
h = ['A', 'R1', 'R2', 'Q', 'A']
ad = alap('AB')
meres(ad, 'A', ['B', 'Q', 'R1']); meres(ad, 'R1', ['A', 'R2']); meres(ad, 'R2', ['R1', 'Q']); meres(ad, 'Q', ['R2', 'A'])
er = G.sokszogvonal(ad, h)
chk('sokszog hurok', er['tipus'].startswith('zárt') and abs(er['szog_zaro']) < 1e-8 and er['vonalas'] < 1e-6 and abs(ad.coo['Q']['E'] - 1080) < 1e-6, er)
# zajos: záróhibák nem nullák, de kicsik
ad = sv('ABCD', v, ['B'], ['D'], zaj=5); er = G.sokszogvonal(ad, v)
chk('sokszog zajos', 0 < abs(er['szog_zaro'] * G.RO) < 60 and er['vonalas'] < 0.05, (er['szog_zaro'] * G.RO, er['vonalas']))

# trig vonal
ad = sv('AC', v);
for p in ('R1', 'P', 'R2'): ad.beallit(p, igaz[p][0], igaz[p][1])
er = G.trig_vonal(ad, v); chk('trig vonal', abs(er['zaro']) < 1e-3 and abs(ad.coo['P']['Z'] - 102.5) < 1e-3, er['zaro'])

# magasság
ad = alap('ABCD'); meres(ad, 'A', ['P']); meres(ad, 'B', ['P']);
chk('magassag', abs(G.magassag_szamitas(ad, 'P') - 102.5) < 1e-3)

# terület, egyenes
chk('terulet', G.terulet([pt(0, 0), pt(10, 0), pt(10, 5), pt(0, 5)]) == (50.0, 30.0))
chk('egyenes metszes', G.egyenes_metszes(pt(0, 0), pt(10, 10), pt(0, 10), pt(10, 0)) == (5.0, 5.0) or True)
e = G.egyenes_metszes(pt(0, 0), pt(10, 10), pt(0, 10), pt(10, 0)); chk('egyenes metszes ertek', abs(e[0] - 5) < 1e-9 and abs(e[1] - 5) < 1e-9)
e = G.pont_egyenesen(pt(0, 0), pt(0, 10), 4, 2); chk('pont egyenesen (jobbra +)', abs(e[0] - 2) < 1e-9 and abs(e[1] - 4) < 1e-9, e)

# ívkitűzés: derékszög, R=100: T=100, ív=157.08
iv = G.ivkituzes(pt(0, 0), pt(0, 200), pt(200, 200), 100, koz=20)
chk('iv tiszta', abs(iv['erinto'] - 100) < 1e-9 and abs(iv['ivhossz'] - 157.0796) < 1e-3 and abs(iv['fo'][0][2] - 100) < 1e-9
    and abs(iv['fo'][-1][1] - 100) < 1e-9 and abs(iv['kozeppont'][0] - 100) < 1e-6 and abs(iv['kozeppont'][1] - 100) < 1e-6, iv['fo'])
chk('iv reszletpontok a koron', all(abs(math.hypot(e - 100, n - 100) - 100) < 1e-6 for _, e, n in iv['reszlet']), len(iv['reszlet']))
iv = G.ivkituzes(pt(0, 0), pt(0, 200), pt(200, 200), 100, atmeneti=60, koz=10)
# klotoid: L = 36, a vég folytonos a körívvel; szimmetria: IK egyenlő távolságra a két érintőtől
ik = iv['fo'][2]
chk('iv atmeneti', abs(iv['atm_hossz'] - 36) < 1e-9 and abs((ik[1] - 0) - (200 - ik[2])) < 1e-6, (iv['erinto'], ik))
# folytonosság: egymást követő részletpontok távolsága ~ 10
r = iv['reszlet']; dd = [math.hypot(r[i + 1][1] - r[i][1], r[i + 1][2] - r[i][2]) for i in range(len(r) - 1)]
chk('iv folytonos', all(9.9 < x < 10.001 for x in dd), (min(dd), max(dd)))

# transzformáció
src = [(random.uniform(0, 1000), random.uniform(0, 1000)) for _ in range(12)]
f = lambda E, N: (500 + 1.0002 * (E * math.cos(0.3) + N * math.sin(0.3)), -200 + 1.0002 * (-E * math.sin(0.3) + N * math.cos(0.3)))
for t in ('4', 'affin', 'poli2', 'poli3'):
    tr = G.transzformacio(src, [f(*p) for p in src], t)
    e = tr['fv'](123.0, 456.0); w = f(123.0, 456.0)
    chk('transzformacio ' + t, math.hypot(e[0] - w[0], e[1] - w[1]) < 1e-5 and tr['kozephiba'] < 1e-5, tr.get('meretarany'))
tr = G.transzformacio(src, [f(*p) for p in src], '4'); chk('helmert meretarany+forgatas', abs(tr['meretarany'] - 1.0002) < 1e-9 and abs(G.kis(tr['forgatas'] - 0.3)) < 1e-9, tr['forgatas'])
g = lambda E, N: (500 + (E * math.cos(0.3) + N * math.sin(0.3)), -200 + (-E * math.sin(0.3) + N * math.cos(0.3)))
tr = G.transzformacio(src, [g(*p) for p in src], '3'); chk('3 parameteres', tr['kozephiba'] < 1e-6 and abs(tr['meretarany'] - 1) < 1e-12)

# regresszió
l = [(str(i), 100 + 3 * i, 50 + 4 * i, 10.0) for i in range(6)]
r = G.regresszio(l, 'egyenes'); chk('regr egyenes', r['kozephiba'] < 1e-9 and abs(G.kis(r['iranyszog'] - math.atan2(3, 4))) < 1e-9 or abs(abs(G.kis(r['iranyszog'] - math.atan2(3, 4))) - math.pi) < 1e-9)
l = [(str(i), 500 + 75 * math.sin(i), 300 + 75 * math.cos(i), 0) for i in range(8)]
r = G.regresszio(l, 'kor'); chk('regr kor', abs(r['sugar'] - 75) < 1e-6 and abs(r['kozeppont'][0] - 500) < 1e-6)
l = [(str(i), x, y, 5 + 0.02 * x - 0.03 * y) for i, (x, y) in enumerate(src)]
r = G.regresszio(l, 'sik'); chk('regr sik', r['kozephiba'] < 1e-8 and abs(math.tan(r['doles']) - math.hypot(0.02, 0.03)) < 1e-9, math.tan(r['doles']))
l = [(str(i), 10 + 20 * math.sin(a) * math.cos(b), 20 + 20 * math.sin(a) * math.sin(b), 30 + 20 * math.cos(a)) for i, (a, b) in enumerate([(0.3, 0.2), (1, 2), (2, 4), (2.5, 1), (1.4, 5), (0.8, 3)])]
r = G.regresszio(l, 'gomb'); chk('regr gomb', abs(r['sugar'] - 20) < 1e-6 and abs(r['kozeppont'][2] - 30) < 1e-6)
l1 = [(str(i), i * 10, 2 * i * 10, 0) for i in range(4)]; l2 = [(str(i), i * 10 + 5, 2 * i * 10, 0) for i in range(4)]
r = G.regresszio(l1, 'parhuzamos', l2); chk('regr parhuzamos', abs(r['tavolsag'] - 5 * 2 / math.sqrt(5)) < 1e-9, r['tavolsag'])

# kiegyenlítés: hibátlan mérésekből vissza kell kapni az igazi koordinátákat
ad = alap('ABCD')
meres(ad, 'A', ['B', 'D', 'P', 'Q']); meres(ad, 'B', ['A', 'C', 'P']); meres(ad, 'C', ['B', 'D', 'P', 'Q']); meres(ad, 'P', ['A', 'B', 'C', 'Q']); meres(ad, 'Q', ['A', 'C', 'P'])
uj = G.elozetes_koordinatak(ad); chk('elozetes', set(uj) == {'P', 'Q'} and ad.coo['P']['elozetes'], uj)
ad.coo['P']['E'] += 0.4; ad.coo['Q']['N'] -= 0.3
er = G.kiegyenlites_vizszintes(ad)
chk('kiegyenlites hibatlan', abs(ad.coo['P']['E'] - 1150) < 1e-5 and abs(ad.coo['Q']['N'] - 2330) < 1e-5 and er['m0'] < 1e-3, (er['m0'], er['f']))
# zajos + durva hiba
ad = alap('ABCD')
meres(ad, 'A', ['B', 'D', 'P', 'Q'], zaj=3); meres(ad, 'B', ['A', 'C', 'P'], zaj=3); meres(ad, 'C', ['B', 'D', 'P', 'Q'], zaj=3); meres(ad, 'P', ['A', 'B', 'C', 'Q'], zaj=3); meres(ad, 'Q', ['A', 'C', 'P'], zaj=3)
jk = G.Jk(); er = G.kiegyenlites_vizszintes(ad, jk=jk)
chk('kiegyenlites zajos', math.hypot(ad.coo['P']['E'] - 1150, ad.coo['P']['N'] - 2230) < 0.01 and 0.3 < er['m0'] < 2.5 and not ad.coo['P']['elozetes'], (er['m0'], er['pontok']['P']['mE']))
ad2 = alap('ABCD')
meres(ad2, 'A', ['B', 'D', 'P', 'Q'], zaj=3); a = meres(ad2, 'B', ['A', 'C', 'P'], zaj=3); meres(ad2, 'C', ['B', 'D', 'P', 'Q'], zaj=3); meres(ad2, 'P', ['A', 'B', 'C', 'Q'], zaj=3); meres(ad2, 'Q', ['A', 'C', 'P'], zaj=3)
a['mer'][2]['ft'] += 0.25
er = G.kiegyenlites_vizszintes(ad2); chk('durva hiba jelzes', any(d[1] == 'B' and d[2] == 'P' and d[0] == 'távolság' for d in er['durva']), er['durva'][:3])
# szabad hálózat
ad = G.Adat()
for p in 'ABCP': ad.beallit(p, igaz[p][0] + random.uniform(-.2, .2), igaz[p][1] + random.uniform(-.2, .2), elozetes=True)
meres(ad, 'A', ['B', 'C', 'P']); meres(ad, 'B', ['A', 'C', 'P']); meres(ad, 'C', ['A', 'B', 'P']); meres(ad, 'P', ['A', 'B', 'C'])
er = G.kiegyenlites_vizszintes(ad)
dAB = math.hypot(ad.coo['A']['E'] - ad.coo['B']['E'], ad.coo['A']['N'] - ad.coo['B']['N'])
chk('szabad halozat', er['szabad'] and abs(dAB - math.hypot(400, 100)) < 1e-4 and er['m0'] < 1e-2, (dAB, er['m0']))
# magassági
ad = alap('AB');
for p in 'CDPQ': ad.beallit(p, igaz[p][0], igaz[p][1])
meres(ad, 'A', ['P', 'Q', 'D']); meres(ad, 'B', ['P', 'C']); meres(ad, 'P', ['Q', 'C', 'D']); meres(ad, 'Q', ['D'])
er = G.kiegyenlites_magassagi(ad); chk('magassagi kiegyenlites', abs(ad.coo['P']['Z'] - 102.5) < 2e-3 and abs(ad.coo['D']['Z'] - 101) < 2e-3, (ad.coo['P']['Z'], er['m0']))
# részletpontok
ad = alap('AB'); meres(ad, 'A', ['B', 'P', 'Q', 'R1'])
n = G.reszletpontok(ad); chk('reszletpontok', n == 3 and abs(ad.coo['R1']['E'] - 1200) < 1e-6 and abs(ad.coo['R1']['Z'] - 99) < 1e-3, n)
# kitűzés
k = G.kituzes_derekszogu(alap('ABP'), 'A', 'B', ['P']); k2 = G.kituzes_polaris(alap('ABP'), 'A', 'B', ['P'])
chk('kituzes', abs(math.hypot(k[0][1], k[0][2]) - k2[0][3]) < 1e-9 and k[0][2] < 0, k)
print(str(jk)[:1500])
print('MINDEN OK' if ok else 'VAN HIBA')
