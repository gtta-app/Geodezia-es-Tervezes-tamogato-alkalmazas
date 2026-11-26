# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Stabilitás + találati arány: a kódbesorolás rövid kérdései és az AI-segéd kérdésformája, sorban, újraindítás nélkül."""
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import json, urllib.request, urllib.error, time
def chat(prompt, system, mt=8):
    r = urllib.request.Request('http://127.0.0.1:8766/chat', json.dumps({'prompt': prompt, 'system': system, 'max_tokens': mt, 'temperature': 0}).encode('utf-8'),
                               {'Content-Type': 'application/json'})
    try:
        j = json.loads(urllib.request.urlopen(r, timeout=120).read()); return j['text'].strip(), j.get('prompt_tokens')
    except urllib.error.HTTPError as e:
        return f'HIBA {e.code} ' + e.read().decode('utf-8', 'replace')[:80], None
    except Exception as e:
        return f'HIBA {e}', None
SZAVAK = ['sokszögvonal', 'kiegyenlítés', 'terület', 'térfogat', 'kitűzés', 'transzformáció', 'részletpont', 'ellenőrzés']
tesztek = [('a birtok mérete érdekel', 3), ('van-e elírás a mérésekben', 8), ('mennyi anyag fér a gödörbe', 4), ('vigyük át a másik vetületbe', 6),
           ('ki kell rakni a ház sarkait', 5), ('a mért pontok koordinátái kellenek', 7), ('zárt poligont mértem', 1), ('legkisebb négyzetek szerint', 2),
           ('hány hektár a szántó', 3), ('mennyi földet kell kitermelni', 4), ('jelöljük ki a kerítés vonalát a terepen', 5), ('hibás lehet valamelyik irány', 8)]
jo = hib = 0
for kor in range(2):
    for k, v in tesztek:
        a, pt = chat('Kérés: ' + k[:40] + '\nLista: ' + ', '.join(SZAVAK) + '\nVálasz:', 'Egy szóval válaszolj a listából.')
        t = next((i + 1 for i, s in enumerate(SZAVAK) if s[:5] in a.lower()), 0)
        hib += a.startswith('HIBA'); jo += t == v
        if kor == 0: print(f'{k!r:44} -> {a[:34]!r:36} [{pt} tok] {"OK" if t == v else "–"}')
print(f'találat: {jo}/{2 * len(tesztek)}, hibás kérés: {hib}')
print('health:', urllib.request.urlopen('http://127.0.0.1:8766/health', timeout=5).read().decode())
