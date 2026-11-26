# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""A geodéziai fül dokumentációkészítőjének próbája a felületen át."""
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import sys, os, time, zipfile, shutil
import xml.etree.ElementTree as ET
sys.path.insert(0, PROJ); os.environ['EZDXF_DISABLE_C_EXT'] = '1'
import bemeres_app as A, geo_lap as L
from tkinter import messagebox, filedialog
KI = os.path.dirname(os.path.abspath(__file__)) + r'\geo_dok_ki'
shutil.rmtree(KI, ignore_errors=True)
for n in ('showinfo', 'showwarning', 'showerror'):
    setattr(messagebox, n, lambda *a, **k: print('   üzenet:', a[1] if len(a) > 1 else a))
messagebox.askyesno = lambda *a, **k: False
filedialog.askdirectory = lambda **k: KI
app = A.App(); g = app.geo; app.folap.select(1)
def pump(s=0.3):
    t = time.time()
    while time.time() - t < s: app.update(); time.sleep(0.02)
valasz = {}
def ker(cim, mezok, sugo=None):
    ki = {}
    for m in mezok:
        k = m[1]
        if k in valasz: ki[k] = valasz[k]
        elif m[0] == 'igen': ki[k] = bool(m[3]) if len(m) > 3 else False
        elif m[0] == 'szam': ki[k] = m[3] if len(m) > 3 else None
        elif m[0] == 'pontok': ki[k] = L._szamok(m[3]) if len(m) > 3 else []
        elif m[0] == 'valaszt': ki[k] = m[3][0]
        else: ki[k] = m[3] if len(m) > 3 else ''
    print('   ablak:', cim, '|', {k: v for k, v in ki.items() if k in ('munka', 'hely', 'munkaszam', 'megrendelo', 'keszito', 'muszer', 'kelt')} if 'munka' in ki else '')
    return ki
g.ker = ker
g.megnyit([PROJ + r'\geo_minta\halozat.geo']); pump()
g.automatikus(); pump()
valasz.update(p=['A1', 'A2', 'A3', 'A4']); g.sz_terulet(); pump()
valasz.update(p=['101', '102', '103', '104']); g.sz_terulet(); pump()
valasz.clear(); valasz.update(munka='Próba utca – részletes felmérés', hely='Mintafalva, 1234/5 hrsz.', munkaszam='G-12/2026', megjegyzes='Ez egy próbadokumentáció szimulált mérésből.')
g.dokumentacio(); pump()
fajlok = sorted(os.listdir(KI)) if os.path.isdir(KI) else []
print('FÁJLOK:', len(fajlok))
ok = len(fajlok) >= 8
for f in fajlok:
    ut = os.path.join(KI, f); meret = os.path.getsize(ut); megj = ''
    if f.endswith('.docx'):
        with zipfile.ZipFile(ut) as z:
            rossz = z.testzip()
            for nev in z.namelist(): ET.fromstring(z.read(nev))
            doc = z.read('word/document.xml').decode('utf-8')
        megj = f"zip {'OK' if rossz is None else 'HIBÁS'}, bekezdés {doc.count('<w:p>') + doc.count('<w:p ')}, táblázatsor {doc.count('<w:tr>')}"
        ok = ok and rossz is None
    elif f.endswith('.xlsx'):
        import openpyxl; ws = openpyxl.load_workbook(ut).active; megj = f'{ws.max_row} sor, A5={ws["A5"].value}, B5={ws["B5"].value}'
    elif f.endswith('.dxf'):
        import ezdxf; d = ezdxf.readfile(ut); megj = f'{len(d.modelspace())} elem, audit hibák: {len(d.audit().errors)}'
    print(f'  {f:55} {meret:8} bájt  {megj}')
# tartalmi szúrópróba a műszaki leírásból
with zipfile.ZipFile(os.path.join(KI, next(f for f in fajlok if 'leírás' in f))) as z:
    import re
    sz = re.sub(r'<[^>]+>', ' ', z.read('word/document.xml').decode('utf-8'))
    sz = re.sub(r'\s+', ' ', sz)
print('\nMŰSZAKI LEÍRÁS (szöveg, eleje):\n', sz[:1700])
for kell in ('MŰSZAKI LEÍRÁS', 'Próba utca', 'G-12/2026', 'Vízszintes hálózat kiegyenlítése', 'Pontossági adatok', 'Mérési jegyzőkönyv', 'Területkimutatás'):
    j = kell in sz; ok = ok and j; print(('OK   ' if j else 'HIÁNYZIK ') + kell)
with zipfile.ZipFile(os.path.join(KI, next(f for f in fajlok if 'Teljes' in f))) as z:
    t = re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', z.read('word/document.xml').decode('utf-8')))
for kell in ('GEODÉZIAI MUNKARÉSZEK', 'Tartalom', 'MÉRÉSI JEGYZŐKÖNYV', '[1] sz. álláspont', 'KOORDINÁTAJEGYZÉK', 'Felhasznált alappontok',
             'Új pontok', 'Részletpontok', 'SZÁMÍTÁSI JEGYZŐKÖNYV', 'Felhasznált koordináták', 'A hálózat jellemző adatai',
             'F-próba', 'Maximális javítások kimutatása', 'TERÜLETKIMUTATÁS', 'Az előző területek összesen'):
    j = kell in t; ok = ok and j; print(('OK   ' if j else 'HIÁNYZIK ') + 'teljes: ' + kell)
# a kimenetekben nincs program-/könyvtárjelölés (metaadat, szerző, „ezdxf”, „openpyxl” stb.)
import re as _re
JEL = _re.compile(rb'ezdxf|openpyxl|pdfium|pypdf|LASTSAVEDBY\r?\n *1\r?\n[^\r\n]|Bemeres(?!i_)|<dc:creator>[^<]', _re.I)
# (a Word által készített PDF /Producer-e a felhasználó saját Wordje – az nem a program jelölése)
for f in fajlok:
    ut = os.path.join(KI, f)
    if f.endswith(('.docx', '.xlsx')):
        with zipfile.ZipFile(ut) as z:
            talalat = [n for n in z.namelist() if JEL.search(z.read(n))]
    else:
        talalat = JEL.findall(open(ut, 'rb').read())[:3]
    j = not talalat; ok = ok and j; print(('OK   ' if j else 'JELÖLÉS ') + f'jelölésmentes: {f}' + ('' if j else f' {talalat}'))
app.destroy(); print('MINDEN OK' if ok else 'VAN HIBA')
