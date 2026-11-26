# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""A program mintamappájába tett valódi műszerfájlok: mindegyik betölthető a kiterjesztése alapján, és a felület is megnyitja."""
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import sys, os
sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, PROJ); os.environ['EZDXF_DISABLE_C_EXT'] = '1'
import geo_io as IO
D = PROJ + r'\geo_minta\muszer_minta'
ok = True
vart = {'carlson_leica1200.rw5': 'SurvCE', 'carlson_sokszogvonal.rw5': 'SurvCE', 'landxml_minta.xml': 'LandXML', 'leica_rilievo.gsi': 'Leica',
        'leica_gsi8_ertola.gsi': 'Leica', 'nikon_npl352.raw': 'Nikon RAW', 'sokkia_set5f.sdr': 'Sokkia SDR', 'topcon_gts229.210': 'Topcon GTS-210',
        'trimble_m3_nikonraw.raw': 'Nikon RAW', 'trimble_geodimeter.are': 'Geodimeter', 'trimble_elta_r55.r5': 'Trimble/Zeiss',
        'trimble_elta_r55_rec500.rec': 'Trimble/Zeiss', 'trimble_elta_r55_m5.m5': 'Trimble M5'}
for f, v in vart.items():
    try:
        ad, megj = IO.betolt(os.path.join(D, f)); s = ad.statisztika()
        j = megj.startswith(v) and (s['meresek'] > 0 or s['ismert'] > 0)
        print(('OK   ' if j else 'HIBA ') + f'{f:30} {megj[:28]:28} {s["pontok"]:4} pont, {s["ismert"]:4} koord., {s["meresek"]:4} mérés')
    except Exception as e:
        j = False; print(f'HIBA {f}: {e}')
    ok = ok and j
print('MINDEN OK' if ok else 'VAN HIBA')
