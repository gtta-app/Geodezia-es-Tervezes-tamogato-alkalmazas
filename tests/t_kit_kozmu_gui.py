# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Kitűzés fül + keresztező közművek – Szentgál-mintán, a felületen át, mentéssel és képernyőképpel."""
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import sys, os, time, math, glob, shutil
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, PROJ); os.environ["EZDXF_DISABLE_C_EXT"] = "1"
S = os.path.dirname(os.path.abspath(__file__)); KI = os.path.join(S, "kitkozmu_ki")
shutil.rmtree(KI, ignore_errors=True); os.makedirs(KI)
ok = True
def chk(n, f, i=""):
    global ok
    print(("OK   " if f else "HIBA ") + n, i); ok = ok and bool(f)
import bemeres_app as A, tema as T
from tkinter import messagebox, filedialog
messagebox.askyesno = lambda *a, **k: False
for n in ("showinfo", "showwarning"): setattr(messagebox, n, lambda *a, **k: print("   üzenet:", a[1] if len(a) > 1 else a))
app = A.App()
app.geometry(f"{T.P(1320)}x{T.P(840)}+20+10"); app.lift(); app.attributes("-topmost", True)
def pump(s):
    t = time.time()
    while time.time() - t < s: app.update(); time.sleep(0.02)
kl = app.kit; app.folap.select(2); pump(0.5)
kl.betolt(os.path.join(S, "dwg_dxf", "szentgal.dxf"))
t0 = time.time()
while not kl.rt and time.time() - t0 < 120: pump(0.5)
pump(1)
chk("közműrétegek felismerve", len(kl.kozmu) >= 8, len(kl.kozmu))
chk("FGSZ hírközlő kábel = távközlés", kl.kozmu.get("FGSZ hírközlő kábel", {}).get("fajta") == "tavkozles")
chk("AT_GAZDASÁGI ÉPÜLET nem közmű", "AT_GAZDASÁGI ÉPÜLET" not in kl.kozmu)
# a Szentgál-mintában a kitűzés a T_ALEP_CSO (nyomvonal) és a T_VEDELEM pontjai
kl.egyik_sem()
for r in ("T_ALEP_CSO", "T_VEDELEM"):
    kl.beall[r]["ki"] = True
kl.frissit(); pump(0.5)
nevek = {p["psz"]: p for p in kl.pts}
print("   közműpontok:", [p["psz"] for p in kl.pts if p.get("fajta")])
minta = {"GAZ_VT_1": (551260.414, 198772.286), "GAZ_VT_2": (551276.139, 198809.058), "GAZ_1": (551268.294, 198790.662)}
for nev, (E, N) in minta.items():
    leg = min((p for p in kl.pts if p.get("fajta") == "gaz"), key=lambda p: math.hypot(p["E"] - E, p["N"] - N))
    chk(f"minta {nev} ≈ {leg['psz']}", math.hypot(leg["E"] - E, leg["N"] - N) < 0.05, f"{math.hypot(leg['E'] - E, leg['N'] - N) * 100:.1f} cm")
chk("a főpontok számozása 100-tól marad", kl.pts[0]["psz"] == "100")
filedialog.asksaveasfilename = lambda **k: os.path.join(KI, "szentgal_kituzes.csv")
kl.ment(); pump(0.3)
lst = os.path.join(KI, "szentgal_kituzes_kozmu_koord_list.txt")
chk("külön közműlista", os.path.isfile(lst))
if os.path.isfile(lst):
    print("   " + open(lst, encoding="utf-8").read().replace("\r\n", "\n   ")[:400])
chk("jelentés", os.path.isfile(os.path.join(KI, "szentgal_kituzes_kozmu_jelentes.txt")))
import ezdxf
L = {e.dxf.layer for e in ezdxf.readfile(os.path.join(KI, "szentgal_kituzes_pontok.dxf")).modelspace()}
chk("pont-DXF: közműrétegek", "KITUZES_KOZMU_GAZ" in L, sorted(L))
# szerkesztés: a gáz-elosztóvezetékre is 20 m → több VT-pont
kl.kozmu["GAZ_NYOMVONAL"]["vt"] = 20.0; kl.frissit(); pump(0.3)
chk("védőtáv átírása hat", len(kl.kk["vt"]) >= 6, len(kl.kk["vt"]))
kl.kozmu["GAZ_NYOMVONAL"]["vt"] = 0.0; kl.frissit()
# nézet a gázkeresztezésre
g = next(p for p in kl.pts if p["psz"] == "GAZ_2" or (p.get("fajta") == "gaz" and "Saját" in p["reteg"]))
kl.nezet = (g["E"], g["N"], 4.0); kl.rajzol(); pump(1)
from PIL import ImageGrab
ImageGrab.grab().save(os.path.join(S, "kit_kozmu.png"))
app.destroy()
print("MINDEN OK" if ok else "VAN HIBA")
