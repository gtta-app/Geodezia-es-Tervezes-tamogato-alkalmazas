# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import sys, os, time, ctypes
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, PROJ); os.environ["EZDXF_DISABLE_C_EXT"] = "1"
S = os.path.dirname(os.path.abspath(__file__))
import bemeres_app as A, utcakep_lap as SV
from PIL import ImageGrab
app = A.App()
app.geometry("1320x840+20+10"); app.lift(); app.attributes("-topmost", True)
def pump(s):
    t = time.time()
    while time.time() - t < s: app.update(); time.sleep(0.02)
pump(1)
s = app.sv; app.folap.select(4); pump(0.5)
ok = s._nyit(47.4979, 19.0402, 90)
t0 = time.time()
while not s.hwnd and time.time() - t0 < 20: pump(0.3)
pump(6)
u = ctypes.windll.user32
print("nyitás:", ok, "| hwnd:", s.hwnd, "| szülő ok:", s.hwnd and u.GetParent(s.hwnd) == s.nezo.winfo_id())
r = ctypes.wintypes.RECT(); u.GetWindowRect(s.hwnd, ctypes.byref(r)) if s.hwnd else None
print("böngésző téglalap:", r.left, r.top, r.right, r.bottom, "| keret:", s.nezo.winfo_rootx(), s.nezo.winfo_rooty(), s.nezo.winfo_width(), s.nezo.winfo_height())
k, g = s._fizikai(s.nezo.winfo_id(), False), s._fizikai(s.hwnd, True); print("FIZIKAI keret:", k, "| böngésző:", g, "| logikai:", s._logikai); ImageGrab.grab().save(os.path.join(S, "sv_beagyaz.png"))
app.folap.select(5); pump(0.8)
print("másik fülön a böngésző látható-e:", bool(u.IsWindowVisible(s.hwnd)))
ImageGrab.grab().save(os.path.join(S, "sv_masikful.png"))
app.folap.select(4); pump(0.8)
print("visszatérve látható:", bool(u.IsWindowVisible(s.hwnd)))
app.destroy()
time.sleep(1)
print("böngésző leállt:", not s.bong.fut())
