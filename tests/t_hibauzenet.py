# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Érthető hibaüzenetek (nyitott kimeneti fájl) és biztonságos GML-olvasás (külső entitás nem töltődik be)."""
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import os, sys, tempfile
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, PROJ)
os.environ.setdefault("EZDXF_DISABLE_C_EXT", "1")
TMP = Path(tempfile.mkdtemp(prefix="t_hibauz_"))
import hibauzenet as H

hibak = []


def ell(felt, szoveg):
    print(("ok   " if felt else "HIBA ") + szoveg)
    if not felt:
        hibak.append(szoveg)


# ---- a nyers üzenetek átírása
u = H.szoveg(PermissionError(13, "Permission denied", r"C:\Users\x\Önteszt_koordináta_jegyzék.docx"))
ell("„Önteszt_koordináta_jegyzék.docx”" in u and "nyitva van" in u and "Errno" not in u, f"Errno 13 → {u[:70]}…")
u = H.szoveg(OSError(22, "x", "y").__class__(13, "Permission denied", r"C:\a\b.xlsx"))
ell("„b.xlsx”" in u, "Excel-fájl neve az üzenetben")
w = OSError(None, "A folyamat nem fér hozzá a fájlhoz, mert egy másik folyamat használja", r"C:\a\rajz.dxf", 32)
u = H.szoveg(w)
ell("„rajz.dxf”" in u and "nyitva van" in u, f"WinError 32 → {u[:60]}…")
u = H.szoveg(RuntimeError("code=2: cannot open file 'C:\\a\\c.pdf': Permission denied"))
ell("„c.pdf”" in u and "Permission" not in u, "PDF-motor üzenete")
ell(H.barati("Nem sikerült menteni: más hiba") == "Nem sikerült menteni: más hiba", "más szöveg változatlan")
ell("nyitva van" in H.barati("Permission denied"), "fájlnév nélküli üzenet is érthető")

# ---- valódi eset: írásra zárolt fájl felülírása (mint a nyitott Word-dokumentum)
cel = TMP / "jegyzokonyv.docx"
cel.write_bytes(b"x")
os.chmod(cel, 0o444)                                  # csak olvasható: ugyanaz a hiba, mint a nyitott fájlnál
try:
    open(cel, "wb").write(b"y")
    ell(False, "zárolt fájl: hiba")
except PermissionError as e:
    ell("„jegyzokonyv.docx”" in H.szoveg(e), "zárolt fájl felülírása: érthető üzenet")
finally:
    os.chmod(cel, 0o666)

# ---- az üzenetablakok becsomagolása
from tkinter import messagebox
latott = []
messagebox.showerror = lambda title=None, message=None, **k: latott.append(message)
H._KESZ = False
H.telepit()
messagebox.showerror("Hiba", "Nem sikerült: [Errno 13] Permission denied: 'C:\\\\a\\\\x.docx'")
ell(latott and "„x.docx”" in latott[0] and "Errno" not in latott[0], "messagebox: a program minden hibaablaka érthető")
H.telepit()
messagebox.showerror("Hiba", "más")
ell(latott[-1] == "más" and len(latott) == 2, "kétszeri telepítés: egyszer csomagol")

# ---- GML: külső entitás nem töltődik be (XXE)
titok = TMP / "titok.txt"
titok.write_text("TITKOS-ADAT", encoding="utf-8")
gml = TMP / "xxe.gml"
gml.write_text(f'<?xml version="1.0"?>\n<!DOCTYPE r [<!ENTITY t SYSTEM "{titok.as_uri()}">]>\n'
               '<r xmlns="http://www.opengis.net/gml"><a>&t;</a></r>', encoding="utf-8")
from lxml import etree
from eing import allomany as EA
fa = etree.parse(str(gml), EA.biztonsagos_ertelmezo())
ell("TITKOS-ADAT" not in etree.tostring(fa).decode(), "GML: a külső entitás nem töltődik be")
print("HIBÁS LÉPÉSEK:", ", ".join(hibak) if hibak else "nincs")
