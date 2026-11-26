# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""A PDF-szerkesztő fül az ingyenes motorral (pypdfium2, pypdf, Pillow): megnyitás, keresés kiemeléssel, szöveg, forgatás,
oldal kinyerése, PNG, összefűzés, adatok, mentés – képernyőképpel."""
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import sys, os, time, glob, shutil
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, PROJ); os.environ["EZDXF_DISABLE_C_EXT"] = "1"
S = os.path.dirname(os.path.abspath(__file__)); KI = os.path.join(S, "pdflap_ki")
shutil.rmtree(KI, ignore_errors=True); os.makedirs(KI)
ok = True


def chk(n, f, i=""):
    global ok
    print(("OK   " if f else "HIBA ") + n, i); ok = ok and bool(f)


import pdf_motor as PM
pdf = os.path.join(KI, "proba.pdf")
PM.uj_szoveges_pdf(pdf, ["Bemeresi jegyzokonyv", "Kelt: 2026. november 18.", "Munkaszam: 01/2026", "Kelt masodszor"])
pdf2 = os.path.join(KI, "proba2.pdf")
PM.uj_szoveges_pdf(pdf2, ["Masodik dokumentum"], (842, 595))

import bemeres_app as A, tema as T
from tkinter import messagebox, filedialog
for n in ("showinfo", "showwarning"):
    setattr(messagebox, n, lambda *a, **k: None)
messagebox.askyesno = lambda *a, **k: False
app = A.App()
app.geometry(f"{T.P(1320)}x{T.P(840)}+20+10"); app.lift(); app.attributes("-topmost", True)


def pump(s):
    t = time.time()
    while time.time() - t < s:
        app.update(); time.sleep(0.02)


def var():
    """A háttérszálon futó művelet (kinyerés, képek, összefűzés) végéig."""
    t = time.time()
    while p._fut and time.time() - t < 60:
        pump(0.1)
    pump(0.2)


p = app.pdf; app.folap.select(5); pump(0.5)
chk("motor elérhető (megengedő licencű könyvtárak)", A.pdf_lap.PM is not None and "pymupdf" not in sys.modules and "fitz" not in sys.modules)
p.megnyit(pdf); pump(0.8)
chk("megnyitva, oldal megjelenítve", p.doc is not None and "fo" in p.kepek and "1 oldal" in p.fajl.cget("text"), p.fajl.cget("text"))
p.keres_v.set("kelt"); p.keres(); pump(0.5)
chk("keresés: 2 találat (kis- és nagybetű)", len(p.talalatok) == 2, p.keres_info.cget("text"))
chk("a találat kiemelve a képen", len(p.kiemel) == 2 and len(p.vaszon.find_all()) >= 4)
p.szoveg(True)
chk("szövegkinyerés", "Munkaszam: 01/2026" in p.szoveg_t.get("1.0", "end"))
p.forgat(90); pump(0.3)
chk("forgatás", PM.megnyit(PM.bajtok(p.doc))[0].get_rotation() == 90 and p.modosult)
p.keres(); p.tal.selection_set("0"); p._talalatra(); pump(0.3)
chk("kiemelés elforgatott oldalon is", len(p.kiemel) == 2)
p.forgat(-90)
filedialog.asksaveasfilename = lambda **k: os.path.join(KI, "kivonat.pdf")
p.tart.set("1"); p.kinyer(); var()
chk("oldal kinyerése", len(PM.megnyit(os.path.join(KI, "kivonat.pdf"))) == 1)
filedialog.askdirectory = lambda **k: KI
p.png(); var()
chk("PNG mentés", glob.glob(os.path.join(KI, "proba_001.png")))
filedialog.askopenfilenames = lambda **k: [pdf, pdf2]
filedialog.asksaveasfilename = lambda **k: os.path.join(KI, "ossze.pdf")
p.osszefuz(); var()
chk("összefűzés", len(PM.megnyit(os.path.join(KI, "ossze.pdf"))) == 2)
chk("adatok: lapméret A4 álló", "A4 álló" in p.adat_t.get("1.0", "end"))
filedialog.asksaveasfilename = lambda **k: os.path.join(KI, "mentett.pdf")
p.ment()
chk("mentés", os.path.isfile(os.path.join(KI, "mentett.pdf")) and not p.modosult)
valodi = glob.glob(os.path.expanduser(r"~\Downloads\bemeres-*\bemeres\KÉSZ\*.pdf"))
if valodi:
    p.megnyit(valodi[0]); pump(0.5)
    p.keres_v.set("Kelt"); p.keres(); p.tal.selection_set("0"); p._talalatra(); pump(0.8)
    chk("valódi PDF: keresés", len(p.talalatok) >= 1)
p.tart.set("")
from PIL import ImageGrab
ImageGrab.grab().save(os.path.join(S, "pdf_lap.png"))
app.destroy()
print("MINDEN OK" if ok else "VAN HIBA")
