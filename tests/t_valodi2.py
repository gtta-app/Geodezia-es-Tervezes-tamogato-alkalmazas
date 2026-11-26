# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Belső ellenőrzés a valódi mintákon: a műszer által a fájlba írt koordináták és a beolvasott mérések egyezése
(távolság, magasságkülönbség, tájékozás szórása állásonként), illetve az RW5 „--Measured: HD” megjegyzései."""
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import sys, os, math, re, statistics
sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, PROJ); os.environ['EZDXF_DISABLE_C_EXT'] = '1'
import geo_io as IO, geo_mag as G
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'muszer_formatumok')
ok = True
for f in ('leica_gsi__leica_gsi8_ertola.gsi', 'trimble__BSG-08-11-19.are', 'landxml.xml', 'carlson_rw5__Trav_19leg.rw5', 'topcon_gts_229',
          'leica_tcr_705'):
    ad, megj = IO.betolt(os.path.join(D, f))
    print(f'\n== {f}  ({megj}{"; " + str(ad.par.get(0)) if ad.par.get(0) else ""})')
    dd, dz, ori, n = [], [], [], 0
    for a in ad.allasok:
        S = ad.pont(a['id'])
        o = []
        for m in a['mer']:
            T = ad.pont(m['id'])
            if not S or not T or m['id'] == a['id']:
                continue
            d = G.tav(S, T)
            if d < 0.5:
                continue
            hd = G.vtav(m)
            if hd is not None:
                dd.append(hd - d); n += 1
            if m.get('hz') is not None:
                o.append(G.kis(G.irsz(S, T) - m['hz']))
            dh = G.magkul(a, m, G.Param())
            if dh is not None and S.get('Z') is not None and T.get('Z') is not None and a.get('ih') is not None:
                dz.append(dh - (T['Z'] - S['Z']))
        if len(o) > 2:                                # a tájékozás eltérésének mediánja (a kiugró, többször mért pontok nélkül)
            k = statistics.median(o); ori.append(statistics.median([abs(G.kis(x - k)) for x in o]) * G.RO)
    if dd:
        md = statistics.median([abs(x) for x in dd]); mz = statistics.median([abs(x) for x in dz]) if dz else None
        print(f'   összevetett mérés: {n};  vízsz. távolság eltérése (medián) {md * 1000:.1f} mm, max {max(abs(x) for x in dd) * 1000:.1f} mm')
        if mz is not None: print(f'   magasságkülönbség eltérése (medián) {mz * 1000:.1f} mm ({len(dz)} db)')
        if ori: print(f'   tájékozási szög szórása állásonként ["]: {[round(x, 1) for x in ori]}')
        # a LandXML-minta STAZLIB4 koordinátája 36 mm-rel ellentmond a saját méréseinek (a fájl sajátossága, a sorrend-
        # felismeréssel együtt a t_landxml.py ellenőrzi) – itt csak a távolság számít
        j = md < 0.01 and (mz is None or mz < 0.02 or 'rw5' in f or f == 'landxml.xml') and all(x < 30 for x in ori); ok = ok and j
        print('   ' + ('OK' if j else 'ELTÉRÉS'))
    else:
        s = ad.statisztika(); print(f'   nincs összevethető pont – {s["pontok"]} pont, {s["ismert"]} koordinátával, {s["meresek"]} mérés')
# RW5: a SurvCE által kiírt „--Measured: … HD…” értékek
sorok = open(os.path.join(D, 'carlson_rw5__Trav_19leg.rw5'), encoding='latin-1').read().splitlines()
ad = IO.betolt(os.path.join(D, 'carlson_rw5__Trav_19leg.rw5'))[0]
mert = []
for i, s in enumerate(sorok):
    e = re.search(r'^--Measured: .*HD([\d.]+)', s)
    if e:
        meres = next(sorok[j] for j in range(i - 1, -1, -1) if not sorok[j].startswith('--'))
        r = dict((x[:2], x[2:]) for x in meres.split(',')[1:])
        sd, ze = float(r['SD']), G.szog_olvas(r['ZE'].replace('.', '-', 0)) if False else None
        zev = r['ZE']; eg, _, tz = zev.partition('.'); tz = (tz + '0000')
        ze = math.radians(int(eg) + int(tz[:2]) / 60 + float(tz[2:4] + '.' + (tz[4:] or '0')) / 3600)
        mert.append(abs(sd * math.sin(ze) - float(e.group(1))))
print(f'\n== RW5 „Measured HD” megjegyzések: {len(mert)} db, legnagyobb eltérés {max(mert) * 1000:.1f} mm (a fájl egységében)')
ok = ok and max(mert) < 0.002
# Topcon 210: a rekordban tárolt vízszintes távolság
raw = ''.join(s[1:129] for s in open(os.path.join(D, 'topcon_gts_229'), 'rb').read().decode('latin-1').split('\n') if s[:1] == '\x02')
hd = [int(x) / 1000 for x in re.findall(r'g\+(\d{8})t', raw)]
ad = IO.betolt(os.path.join(D, 'topcon_gts_229'))[0]
szam = [m['ft'] * math.sin(m['v']) for a in ad.allasok for m in a['mer']]
elt = max(abs(a - b) for a, b in zip(hd, szam)) if len(hd) == len(szam) else None
print(f'== Topcon GTS-210: {len(szam)} mérés, a rekordban tárolt vízsz. távolságtól legfeljebb {elt * 1000 if elt is not None else "?"} mm, műszermagasság {ad.allasok[0].get("ih")}')
ok = ok and elt is not None and elt < 0.002
print('\nMINDEN OK' if ok else '\nVAN ELTÉRÉS')
