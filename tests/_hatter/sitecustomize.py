# -*- coding: utf-8 -*-
"""Háttérben futó tesztek: a tesztfuttató (tests/futtat.py) ezt a mappát teszi a PYTHONPATH elejére, és
TESZT_HATTER=1-et állít. Ilyenkor minden Tk-ablak átlátszó, nincs tálcagombja, nem kerül előtérbe és nem veszi el
a billentyűzetet – a felhasználó közben zavartalanul dolgozhat. Látható futás: TESZT_LATHATO=1."""
import os

if os.environ.get("TESZT_HATTER") == "1" and os.environ.get("TESZT_LATHATO") != "1":
    try:
        import tkinter as _tk
    except ImportError:                                   # tkinter nélküli környezet: nincs teendő
        _tk = None

    if _tk is not None:
        import sys

        def _nem_aktivalhato(w):
            """Windows: WS_EX_NOACTIVATE + WS_EX_TOOLWINDOW (nem kap fókuszt, nincs a tálcán)."""
            if sys.platform != "win32":
                return
            try:
                import ctypes
                u = ctypes.windll.user32
                hwnd = int(w.wm_frame(), 16)
                st = u.GetWindowLongW(hwnd, -20)
                u.SetWindowLongW(hwnd, -20, st | 0x08000000 | 0x00000080)
            except Exception:
                pass

        def _rejt(w):
            try:
                _eredeti_attr(w, "-alpha", 0.0)
            except Exception:
                pass
            w.bind("<Map>", lambda e, w=w: _nem_aktivalhato(w) if e.widget is w else None, add="+")

        def _aktivalas_tiltasa():
            """Windows: szálszintű CBT-horog, amely a teszt minden ablakának aktiválását elutasítja – így egyik sem
            kerül előtérbe és nem veszi el a felhasználó billentyűzetét (az első megjelenítéskor sem)."""
            if sys.platform != "win32":
                return
            try:
                import ctypes
                from ctypes import wintypes as W
                u, k = ctypes.windll.user32, ctypes.windll.kernel32
                HOOKPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, ctypes.c_int, W.WPARAM, W.LPARAM)
                u.CallNextHookEx.argtypes = (W.HHOOK, ctypes.c_int, W.WPARAM, W.LPARAM)
                u.CallNextHookEx.restype = ctypes.c_ssize_t
                u.SetWindowsHookExW.argtypes = (ctypes.c_int, HOOKPROC, W.HINSTANCE, W.DWORD)
                u.SetWindowsHookExW.restype = W.HHOOK

                def horog(kod, wp, lp):
                    if kod == 5:                          # HCBT_ACTIVATE → nem aktiválható
                        return 1
                    return u.CallNextHookEx(None, kod, wp, lp)
                global _HOROG
                _HOROG = (HOOKPROC(horog),)
                h = u.SetWindowsHookExW(5, _HOROG[0], None, k.GetCurrentThreadId())   # WH_CBT, csak ez a szál
                _HOROG += (h,)
            except Exception:
                pass

        _aktivalas_tiltasa()
        _eredeti_attr = _tk.Wm.wm_attributes

        def _attr(self, *a, **k):
            # a program ne tehesse láthatóvá / legfelülre az ablakot
            if len(a) >= 2 and str(a[0]) in ("-alpha", "-topmost"):
                return ""
            return _eredeti_attr(self, *a, **k)

        _tk.Wm.wm_attributes = _tk.Wm.attributes = _attr
        _tk.Misc.focus_force = _tk.Misc.focus_set        # belső fókusz igen, az előtérbe ugrás nem

        for _osztaly in (_tk.Tk, _tk.Toplevel):
            def _csomagol(eredeti):
                def _init(self, *a, **k):
                    eredeti(self, *a, **k)
                    _rejt(self)
                return _init
            _osztaly.__init__ = _csomagol(_osztaly.__init__)
