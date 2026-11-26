# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import json, urllib.request, urllib.error, time
def chat(prompt, system, mt=6):
    r = urllib.request.Request('http://127.0.0.1:8766/chat', json.dumps({'prompt': prompt, 'system': system, 'max_tokens': mt, 'temperature': 0}).encode('utf-8'),
                               {'Content-Type': 'application/json'})
    t = time.time()
    try:
        j = json.loads(urllib.request.urlopen(r, timeout=120).read())
        return j['text'].strip() + f" [{j.get('prompt_tokens')} tok]", round(time.time() - t, 1)
    except urllib.error.HTTPError as e:
        return 'HIBA ' + e.read().decode('utf-8', 'replace')[-90:].replace('\n', ' '), round(time.time() - t, 1)
SZAVAK = ['sokszög', 'kiegyenlítés', 'terület', 'térfogat', 'kitűzés', 'transzformáció', 'részletpont', 'hibakeresés']
tesztek = [('a birtok mérete érdekel', 3), ('nézd meg, van-e elírás a mérésekben', 8), ('mennyi anyag fér a gödörbe', 4),
           ('vigyük át a pontokat a másik vetületbe', 6), ('ki kell rakni a ház sarkait a terepen', 5), ('a mért pontok koordinátái kellenek', 7),
           ('zárt poligont mértem, számold ki', 1), ('a hálózat pontjait a legkisebb négyzetek szerint számold', 2),
           ('ez egy nagyon hosszú kérés, amelyben sok felesleges szó van, de a lényeg az, hogy a telek nagyságát szeretném megtudni', 3)]
for nev, sysm, minta in (('A', 'Melyik számítás kell? Egy szó.', '{k}\n(' + ' / '.join(SZAVAK) + ')'),
                         ('B', 'Egy szóval válaszolj a listából.', 'Kérés: {k}\nLista: ' + ', '.join(SZAVAK) + '\nVálasz:'),
                         ('C', 'Geodéziai számítást választasz. Csak a nevét írd.', '{k}\n' + ', '.join(SZAVAK))):
    jo = 0
    for k, v in tesztek:
        a, t = chat(minta.format(k=k[:45]), sysm)
        talalt = next((i + 1 for i, s in enumerate(SZAVAK) if s[:5] in a.lower()), 0)
        jo += talalt == v
        print(f'[{nev}] {k[:45]!r:50} -> {a[:40]!r:30} {talalt} várt {v}')
    print(nev, 'találat:', jo, '/', len(tesztek))
