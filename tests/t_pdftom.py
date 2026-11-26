# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""PDF célméretes tömörítés próbája: képes próba-PDF, három eset (veszteségmentes elég / veszteséges / elérhetetlen)."""
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import sys, os, time, random
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, PROJ); os.environ["EZDXF_DISABLE_C_EXT"] = "1"
S = os.path.dirname(os.path.abspath(__file__)); KI = os.path.join(S, "pdftom"); os.makedirs(KI, exist_ok=True)
import pdf_lap as PL
import pdf_motor as PM, pypdfium2 as pdfium
from PIL import Image
ok = True
def chk(n, f, i=""):
    global ok
    print(("OK   " if f else "HIBA ") + n, i); ok = ok and bool(f)

# próba-PDF: A4, vektoros szöveg + vonalak, egy 300 dpi-s "szkennelt" fénykép-szerű kép (zajos színátmenet)
pdf = os.path.join(KI, "kepes.pdf")
d = pdfium.PdfDocument.new(); p = d.new_page(595, 842)
w, h = 1650, 1100                                    # 5,5" × 3,7" 300 dpi-n
random.seed(1)
sor = bytes(v for y in range(h) for x in range(w) for v in ((x * 255 // w + random.randint(0, 40)) % 256,
                                                         (y * 255 // h + random.randint(0, 40)) % 256, random.randint(60, 120)))
kepadat = Image.frombytes("RGB", (w, h), sor)
for y0 in (60, 320):                                  # ugyanaz a kép kétszer, külön objektumként (sok PDF-író így ír):
    kep = pdfium.PdfImage.new(d)                      # a veszteségmentes tömörítés az ismétlődést összevonja
    kep.set_bitmap(pdfium.PdfBitmap.from_pil(kepadat), pages=[p])
    kep.set_matrix(pdfium.PdfMatrix().scale(w * 72 / 300, h * 72 / 300).translate(50, 842 - y0 - h * 72 / 300))
    p.insert_obj(kep)
p.gen_content()
d.save(pdf)
eredeti = os.path.getsize(pdf)
print("próba-PDF:", PL.meret_szoveg(eredeti))
k = PL.kep_elemzes(pdf)
chk("képelemzés: 2 kép ~300 dpi", len(k) == 2 and all(280 < e["dpi"] < 320 for e in k.values()), k)
vm = len(PL.tomoritett(pdf))
print("veszteségmentes:", PL.meret_szoveg(vm))
chk("veszteségmentesen kisebb (az ismétlődő kép összevonva)", vm < eredeti * 0.7, (vm, eredeti))
meretek = [(l, len(PL.tomoritett(pdf, l))) for l in PL.LEPCSOK]
print("lépcsők:", [(l, PL.meret_szoveg(b)) for l, b in meretek])
chk("a lépcsők nagyjából csökkenő méretet adnak", meretek[-1][1] < meretek[0][1] < eredeti)
leiras = PL.veszteseg_leiras(k, (150, 65))
print(leiras)
chk("veszteségleírás: dpi-csökkenés és minőség", "300 dpi-ről 150 dpi-re" in leiras and "65%" in leiras)

# felület
import bemeres_app as A
from tkinter import messagebox, filedialog
kerdesek = []
valasz = {"v": True}
def kerdez(cim, szoveg, **kw):
    kerdesek.append((cim, szoveg)); return valasz["v"]
messagebox.askyesno = kerdez
messagebox.showinfo = messagebox.showwarning = lambda *a, **k: print("   üzenet:", a[1] if len(a) > 1 else a)
app = A.App()
def pump(s):
    t = time.time()
    while time.time() - t < s: app.update(); time.sleep(0.02)
pl = app.pdf; app.folap.select(5); pl.megnyit(pdf); pump(0.5)
print("képinfó:", pl.kep_info.cget("text"))
def futtat(cel_mb, nev, egyseg="MB"):
    kerdesek.clear()
    filedialog.asksaveasfilename = lambda **kw: os.path.join(KI, nev)
    pl.cel_meret.set(cel_mb); pl.cel_egyseg.set(egyseg); pl.tomorites()
    t = time.time()
    while str(pl.g_tom.cget("state")) == "disabled" or "disabled" in pl.g_tom.state():
        pump(0.2)
        if time.time() - t > 120: break
    pump(0.3)
    return pl.tom_info.cget("text")
# 1) veszteségmentesen elérhető cél (a veszteségmentes méret fölött)
r = futtat(f"{(vm + 1024) / 1024:.0f}", "egy.pdf", "kB")
chk("1. veszteségmentes elég, nincs kérdés", not kerdesek and os.path.getsize(os.path.join(KI, "egy.pdf")) <= vm + 1024 and "veszteségmentes" in r, r)
# 2) veszteséges cél: a 150/65 lépcső mérete
cel = [b for l, b in meretek if l == (150, 65)][0]
r = futtat(f"{cel / 1024 + 1:.0f}", "ketto.pdf", "kB")
chk("2. veszteséges: kérdés a veszteségről", kerdesek and "VESZTESÉGES" in kerdesek[0][1] and "dpi" in kerdesek[0][1], kerdesek[:1])
chk("2. mentve a cél alatt", os.path.isfile(os.path.join(KI, "ketto.pdf")) and os.path.getsize(os.path.join(KI, "ketto.pdf")) <= cel + 1024, r)
print("   kérdés szövege:\n" + kerdesek[0][1] if kerdesek else "")
# 3) elutasítás: nem ment
valasz["v"] = False
if os.path.exists(os.path.join(KI, "harom.pdf")): os.remove(os.path.join(KI, "harom.pdf"))
r = futtat(f"{cel / 1024 + 1:.0f}", "harom.pdf", "kB")
chk("3. elutasítás után nincs mentés", not os.path.exists(os.path.join(KI, "harom.pdf")) and "elutasítva" in r, r)
# 4) elérhetetlen cél
valasz["v"] = True
r = futtat("1", "negy.pdf", "kB")
chk("4. elérhetetlen cél: kérdés a legkisebb méretről", kerdesek and "legerősebb" in kerdesek[0][1], kerdesek[:1])
app.destroy()
print("MINDEN OK" if ok else "VAN HIBA")
