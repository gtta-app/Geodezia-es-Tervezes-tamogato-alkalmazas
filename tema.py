# -*- coding: utf-8 -*-
# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Az alkalmazás modern, Windows 11 (Fluent) jellegű megjelenése – külső csomag nélkül, a ttk 'clam' témájára építve.

SZ: az aktuális színek (szótár, témaváltáskor helyben frissül – a rajzoló kód mindig innen olvas).
BETU: a felület betűi. stilus(root, sotet): a ttk-stílusok beállítása. regisztral(widget, szerep): a nem-ttk elemek
(vászon, szövegdoboz, menü) színezése témaváltáskor. ujrarajzolo(fn): témaváltás után meghívandó (pl. térképrajzolás)."""
import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk

VILAGOS = {
    "hatter": "#f3f3f3", "oldalsav": "#ebebeb", "kartya": "#ffffff", "kartya2": "#fafafa", "keret": "#e0e0e0",
    "szoveg": "#1b1b1b", "halvany": "#5f5f5f", "kiemelo": "#005fb8", "kiemelo_hover": "#196ebf", "kiemelo_nyom": "#004c93",
    "kiemelo_szoveg": "#ffffff", "gomb": "#fbfbfb", "gomb_hover": "#f0f0f0", "gomb_nyom": "#e8e8e8", "mezo": "#ffffff",
    "valasztott": "#e3eefa", "nav_valasztott": "#ffffff", "nav_hover": "#e2e2e2", "fejlec": "#f7f7f7",
    "figyelem": "#9d5d00", "hiba": "#c42b1c", "ok": "#0f7b0f", "vonal": "#c4c4c4", "vonal2": "#9db9d8", "pont": "#2b2b2b",
    "kiemelt_sor": "#eef4fb", "rossz_sor": "#fdeceb",
}
SOTET = {
    "hatter": "#202020", "oldalsav": "#1a1a1a", "kartya": "#2b2b2b", "kartya2": "#272727", "keret": "#3d3d3d",
    "szoveg": "#f3f3f3", "halvany": "#a8a8a8", "kiemelo": "#4cc2ff", "kiemelo_hover": "#47b1e8", "kiemelo_nyom": "#42a1d2",
    "kiemelo_szoveg": "#000000", "gomb": "#343434", "gomb_hover": "#3b3b3b", "gomb_nyom": "#2f2f2f", "mezo": "#1f1f1f",
    "valasztott": "#28455c", "nav_valasztott": "#2d2d2d", "nav_hover": "#262626", "fejlec": "#262626",
    "figyelem": "#fce100", "hiba": "#ff99a4", "ok": "#6ccb5f", "vonal": "#5a5a5a", "vonal2": "#3f6d8c", "pont": "#e6e6e6",
    "kiemelt_sor": "#2f3b46", "rossz_sor": "#4a2a2a",
}
SZ = dict(VILAGOS)
BETU = {"alap": ("Segoe UI", 10), "kicsi": ("Segoe UI", 9), "felkover": ("Segoe UI Semibold", 10), "cim": ("Segoe UI Semibold", 20),
        "alcim": ("Segoe UI Semibold", 12), "ikon": ("Segoe MDL2 Assets", 13), "mono": ("Consolas", 10)}
_regiszter, _rajzolok = [], []
sotet_e = False


def _betuk(root):
    try:
        cs = set(tkfont.families(root))
    except tk.TclError:
        return
    if "Segoe UI Variable Text" in cs:                 # a Windows 11 betűje
        BETU.update(alap=("Segoe UI Variable Text", 10), kicsi=("Segoe UI Variable Text", 9),
                    felkover=("Segoe UI Variable Text Semibold", 10) if "Segoe UI Variable Text Semibold" in cs else ("Segoe UI Semibold", 10),
                    cim=("Segoe UI Variable Display Semibold", 20) if "Segoe UI Variable Display Semibold" in cs else ("Segoe UI Semibold", 20),
                    alcim=("Segoe UI Variable Display Semibold", 12) if "Segoe UI Variable Display Semibold" in cs else ("Segoe UI Semibold", 12))
    if "Segoe Fluent Icons" in cs:
        BETU["ikon"] = ("Segoe Fluent Icons", 13)


def stilus(root, sotet=False):
    """A ttk-stílusok (és a regisztrált tk-elemek) beállítása a választott témára."""
    global sotet_e
    sotet_e = sotet
    SZ.clear()
    SZ.update(SOTET if sotet else VILAGOS)
    _betuk(root)
    c = SZ
    root.configure(bg=c["hatter"])
    s = ttk.Style(root)
    s.theme_use("clam")
    s.configure(".", background=c["hatter"], foreground=c["szoveg"], font=BETU["alap"], bordercolor=c["keret"],
                lightcolor=c["keret"], darkcolor=c["keret"], focuscolor=c["kiemelo"], troughcolor=c["hatter"],
                selectbackground=c["valasztott"], selectforeground=c["szoveg"], insertcolor=c["szoveg"])
    s.configure("TFrame", background=c["hatter"])
    s.configure("Card.TFrame", background=c["kartya"])
    s.configure("Side.TFrame", background=c["oldalsav"])
    s.configure("Card.TLabelframe", background=c["kartya"], borderwidth=1, relief="solid", bordercolor=c["keret"],
                lightcolor=c["keret"], darkcolor=c["keret"])
    s.configure("Card.TLabelframe.Label", background=c["hatter"], foreground=c["szoveg"], font=BETU["felkover"], padding=P((0, 0, 0, 6)))
    s.configure("TLabelframe", background=c["kartya"], bordercolor=c["keret"])
    s.configure("TLabelframe.Label", background=c["kartya"], foreground=c["szoveg"])
    s.configure("TLabel", background=c["kartya"], foreground=c["szoveg"])
    s.configure("Muted.TLabel", background=c["hatter"], foreground=c["halvany"], font=BETU["kicsi"])
    s.configure("CardMuted.TLabel", background=c["kartya"], foreground=c["halvany"], font=BETU["kicsi"])
    for nev, szin in (("Ok", "ok"), ("Hiba", "hiba"), ("Figy", "figyelem")):
        s.configure(f"{nev}.TLabel", background=c["kartya"], foreground=c[szin])
        s.configure(f"H{nev}.TLabel", background=c["hatter"], foreground=c[szin], font=BETU["kicsi"])
    s.configure("Fej.TLabel", background=c["hatter"], foreground=c["szoveg"], font=BETU["felkover"])
    s.configure("CardFej.TLabel", background=c["kartya"], foreground=c["szoveg"], font=BETU["felkover"])
    s.configure("Title.TLabel",background=c["hatter"], foreground=c["szoveg"], font=BETU["cim"])
    s.configure("Subtitle.TLabel", background=c["hatter"], foreground=c["halvany"], font=BETU["alap"])
    s.configure("TCheckbutton", background=c["kartya"], foreground=c["szoveg"], font=BETU["kicsi"], indicatorbackground=c["mezo"],
                indicatorforeground=c["kiemelo"], indicatormargin=P((0, 0, 6, 0)))
    s.map("TCheckbutton", background=[("active", c["kartya"])], indicatorbackground=[("selected", c["kiemelo"])],
          indicatorforeground=[("selected", c["kiemelo_szoveg"])])
    s.configure("TRadiobutton", background=c["kartya"], foreground=c["szoveg"], indicatorbackground=c["mezo"],
                indicatorforeground=c["kiemelo"])
    s.map("TRadiobutton", background=[("active", c["kartya"])], indicatorbackground=[("selected", c["kiemelo"])],
          indicatorforeground=[("selected", c["kiemelo_szoveg"])])
    s.configure("Card.TRadiobutton", background=c["kartya"], foreground=c["szoveg"], font=BETU["alap"],
                indicatorbackground=c["mezo"], indicatorforeground=c["kiemelo"], padding=P((0, 2)))
    s.map("Card.TRadiobutton", background=[("active", c["kartya"])], indicatorbackground=[("selected", c["kiemelo"])],
          indicatorforeground=[("selected", c["kiemelo_szoveg"])])
    s.configure("TSpinbox", fieldbackground=c["mezo"], background=c["mezo"], foreground=c["szoveg"], arrowcolor=c["halvany"],
                bordercolor=c["keret"], lightcolor=c["mezo"], darkcolor=c["mezo"], padding=P((6, 4)), insertcolor=c["szoveg"])
    s.map("TSpinbox", bordercolor=[("focus", c["kiemelo"])], background=[("active", c["gomb_hover"])])
    s.configure("TButton", background=c["gomb"], foreground=c["szoveg"], borderwidth=1, bordercolor=c["keret"], lightcolor=c["gomb"],
                darkcolor=c["gomb"], padding=P((14, 7)), relief="flat", focusthickness=0, font=BETU["alap"])
    s.map("TButton", background=[("disabled", c["hatter"]), ("pressed", c["gomb_nyom"]), ("active", c["gomb_hover"])],
          lightcolor=[("pressed", c["gomb_nyom"]), ("active", c["gomb_hover"])], darkcolor=[("pressed", c["gomb_nyom"]), ("active", c["gomb_hover"])],
          foreground=[("disabled", c["halvany"])])
    s.configure("Accent.TButton", background=c["kiemelo"], foreground=c["kiemelo_szoveg"], bordercolor=c["kiemelo"],
                lightcolor=c["kiemelo"], darkcolor=c["kiemelo"], font=BETU["felkover"])
    s.map("Accent.TButton", background=[("disabled", c["keret"]), ("pressed", c["kiemelo_nyom"]), ("active", c["kiemelo_hover"])],
          lightcolor=[("pressed", c["kiemelo_nyom"]), ("active", c["kiemelo_hover"])], darkcolor=[("pressed", c["kiemelo_nyom"]), ("active", c["kiemelo_hover"])],
          bordercolor=[("pressed", c["kiemelo_nyom"]), ("active", c["kiemelo_hover"])],
          foreground=[("disabled", c["halvany"])])
    for nev, hat in (("Nav.TButton", c["oldalsav"]), ("NavSel.TButton", c["nav_valasztott"])):
        s.configure(nev, background=hat, foreground=c["szoveg"], borderwidth=0, bordercolor=hat, lightcolor=hat, darkcolor=hat,
                    padding=P((14, 9)), anchor="w", font=BETU["alap"] if nev == "Nav.TButton" else BETU["felkover"], relief="flat")
        s.map(nev, background=[("pressed", c["gomb_nyom"]), ("active", c["nav_hover"] if nev == "Nav.TButton" else hat)],
              lightcolor=[("active", c["nav_hover"] if nev == "Nav.TButton" else hat)],
              darkcolor=[("active", c["nav_hover"] if nev == "Nav.TButton" else hat)])
    s.configure("Muvelet.TButton", background=c["kartya"], foreground=c["szoveg"], borderwidth=0, bordercolor=c["kartya"],
                lightcolor=c["kartya"], darkcolor=c["kartya"], padding=P((12, 5)), anchor="w", relief="flat", font=BETU["alap"])
    s.map("Muvelet.TButton", background=[("pressed", c["gomb_nyom"]), ("active", c["gomb_hover"])],
          lightcolor=[("active", c["gomb_hover"])], darkcolor=[("active", c["gomb_hover"])],
          bordercolor=[("active", c["gomb_hover"])])
    s.configure("Csoport.TLabel", background=c["kartya"], foreground=c["halvany"], font=(BETU["felkover"][0], 9),
                padding=P((6, 2)))
    s.configure("TSeparator", background=c["keret"])
    s.configure("TEntry", fieldbackground=c["mezo"], foreground=c["szoveg"], padding=P((8, 6)), relief="flat", bordercolor=c["keret"],
                lightcolor=c["mezo"], darkcolor=c["mezo"], insertcolor=c["szoveg"])
    s.map("TEntry", bordercolor=[("focus", c["kiemelo"])], lightcolor=[("focus", c["kiemelo"])], darkcolor=[("focus", c["kiemelo"])])
    s.configure("TCombobox", fieldbackground=c["mezo"], background=c["mezo"], foreground=c["szoveg"], padding=P((6, 5)), arrowcolor=c["halvany"],
                bordercolor=c["keret"], lightcolor=c["mezo"], darkcolor=c["mezo"], arrowsize=P(14))
    s.map("TCombobox", fieldbackground=[("readonly", c["mezo"])], foreground=[("readonly", c["szoveg"])],
          selectbackground=[("readonly", c["mezo"])], selectforeground=[("readonly", c["szoveg"])],
          bordercolor=[("focus", c["kiemelo"])], background=[("active", c["gomb_hover"])])
    root.option_add("*TCombobox*Listbox.background", c["kartya"])
    root.option_add("*TCombobox*Listbox.foreground", c["szoveg"])
    root.option_add("*TCombobox*Listbox.selectBackground", c["valasztott"])
    root.option_add("*TCombobox*Listbox.selectForeground", c["szoveg"])
    root.option_add("*TCombobox*Listbox.font", BETU["alap"])
    s.configure("TNotebook", background=c["kartya"], borderwidth=0, tabmargins=(4, 4, 4, 0), bordercolor=c["keret"],
                lightcolor=c["kartya"], darkcolor=c["kartya"])
    s.configure("TNotebook.Tab", background=c["kartya"], foreground=c["halvany"], padding=P((16, 7)), borderwidth=0,
                bordercolor=c["kartya"], lightcolor=c["kartya"], darkcolor=c["kartya"], font=BETU["alap"])
    s.configure("Eszkoz.Toolbutton", background=c["gomb"], foreground=c["szoveg"], borderwidth=0, padding=P((8, 4)),
                font=BETU["kicsi"], relief="flat", bordercolor=c["gomb"], lightcolor=c["gomb"], darkcolor=c["gomb"])
    s.map("Eszkoz.Toolbutton", background=[("selected", c["kiemelo"]), ("active", c["gomb_hover"])],
          foreground=[("selected", c["kiemelo_szoveg"])], lightcolor=[("selected", c["kiemelo"])],
          darkcolor=[("selected", c["kiemelo"])], bordercolor=[("selected", c["kiemelo"])])
    s.configure("Szalag.Toolbutton", background=c["kartya"], foreground=c["halvany"], borderwidth=0, padding=P((10, 3)),
                font=BETU["felkover"], relief="flat", bordercolor=c["kartya"], lightcolor=c["kartya"], darkcolor=c["kartya"])
    s.map("Szalag.Toolbutton", background=[("selected", c["valasztott"]), ("active", c["gomb_hover"])],
          foreground=[("selected", c["kiemelo"] if not sotet else c["szoveg"])],
          lightcolor=[("selected", c["valasztott"])], darkcolor=[("selected", c["valasztott"])])
    s.configure("Kicsi.TNotebook", background=c["kartya"], borderwidth=0, tabmargins=(0, 2, 0, 0))
    s.configure("Kicsi.TNotebook.Tab", padding=P((9, 5)))
    s.map("TNotebook.Tab", background=[("selected", c["valasztott"]), ("active", c["gomb_hover"])],
          foreground=[("selected", c["kiemelo"] if not sotet else c["szoveg"])], font=[("selected", BETU["felkover"])],
          lightcolor=[("selected", c["valasztott"])], darkcolor=[("selected", c["valasztott"])])
    s.configure("Treeview", background=c["kartya"], fieldbackground=c["kartya"], foreground=c["szoveg"], rowheight=P(28), borderwidth=0,
                bordercolor=c["keret"], lightcolor=c["kartya"], darkcolor=c["kartya"], font=BETU["alap"])
    s.map("Treeview", background=[("selected", c["valasztott"])], foreground=[("selected", c["szoveg"])])
    s.configure("Treeview.Heading", background=c["kartya2"], foreground=c["halvany"], relief="flat",
                font=(BETU["felkover"][0], 9), padding=P((6, 6)), bordercolor=c["keret"], lightcolor=c["kartya2"], darkcolor=c["kartya2"])
    s.map("Treeview.Heading", background=[("active", c["gomb_hover"])])
    for o in ("Vertical", "Horizontal"):
        s.configure(f"{o}.TScrollbar", background=c["keret"], troughcolor=c["kartya"], bordercolor=c["kartya"], lightcolor=c["keret"],
                    darkcolor=c["keret"], arrowcolor=c["halvany"], arrowsize=P(11), gripcount=0, relief="flat")
        s.map(f"{o}.TScrollbar", background=[("active", c["halvany"])])
    s.configure("TPanedwindow", background=c["hatter"])
    s.configure("Sash", sashthickness=P(6), gripcount=0, background=c["hatter"], bordercolor=c["hatter"], lightcolor=c["hatter"])
    for w, szerep in list(_regiszter):
        szinez(w, szerep)
    for fn in list(_rajzolok):
        try:
            fn()
        except Exception:
            pass


def szinez(w, szerep):
    c = SZ
    try:
        if not w.winfo_exists():
            return
        if szerep == "vaszon":
            w.configure(bg=c["kartya"], highlightbackground=c["keret"], highlightcolor=c["keret"])
        elif szerep == "szoveg":
            w.configure(bg=c["kartya"], fg=c["szoveg"], insertbackground=c["szoveg"], highlightbackground=c["keret"],
                        highlightcolor=c["kiemelo"], selectbackground=c["valasztott"], selectforeground=c["szoveg"])
        elif szerep == "menu":
            w.configure(bg=c["kartya"], fg=c["szoveg"], activebackground=c["valasztott"], activeforeground=c["szoveg"])
        elif szerep == "menugomb":
            w.configure(bg=c["gomb"], fg=c["szoveg"], activebackground=c["gomb_hover"], activeforeground=c["szoveg"],
                        highlightbackground=c["keret"])
        elif szerep == "parbeszed":
            w.configure(bg=c["kartya"])
        elif szerep == "parbeszed_cim":
            w.configure(bg=c["kartya"], fg=c["szoveg"])
        elif szerep == "parbeszed_halvany":
            w.configure(bg=c["kartya"], fg=c["halvany"])
        elif szerep == "kartya_hatter":
            w.configure(bg=c["kartya"])
        elif szerep == "oldalsav":
            w.configure(bg=c["oldalsav"])
        elif szerep == "oldalsav_cim":
            w.configure(bg=c["oldalsav"], fg=c["szoveg"])
        elif szerep == "oldalsav_halvany":
            w.configure(bg=c["oldalsav"], fg=c["halvany"])
        elif szerep == "jelzo":
            w.configure(bg=c["oldalsav"], highlightthickness=0)
        elif szerep == "menusor":
            w.configure(bg=c["hatter"], fg=c["szoveg"], activebackground=c["nav_hover"], activeforeground=c["szoveg"])
        elif szerep == "hatter":
            w.configure(bg=c["hatter"])
            if isinstance(w, tk.Label):
                w.configure(fg=c["szoveg"])
        elif szerep == "halvany":
            w.configure(bg=c["hatter"], fg=c["halvany"])
        elif szerep == "keret":
            w.configure(bg=c["keret"])
    except tk.TclError:
        pass


def cimsor(root, sotet):
    """A Windows-címsor sötét/világos módja (DWM, saját ablakra) – ha nem sikerül, nincs teendő."""
    try:
        import ctypes
        root.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(root.winfo_id()) or root.winfo_id()
        ertek = ctypes.c_int(1 if sotet else 0)
        for attr in (20, 19):                       # DWMWA_USE_IMMERSIVE_DARK_MODE (új és régi Windows 10)
            if ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(ertek), ctypes.sizeof(ertek)) == 0:
                break
    except Exception:
        pass


# ------------------------------------------------------------------ éles megjelenés (DPI-tudatosság)
SKALA = 1.0                      # a képernyő nagyítása (pl. 125% → 1,25); a képpontban megadott méretek szorzója


def dpi_tudatos():
    """Az ablak létrehozása ELŐTT hívandó: a program maga méretez, így a Windows nem nagyítja fel (nem lesz homályos)."""
    import ctypes
    for fn in (lambda: ctypes.windll.shcore.SetProcessDpiAwareness(1),       # rendszerszintű DPI-tudatosság
               lambda: ctypes.windll.user32.SetProcessDPIAware()):
        try:
            fn()
            return True
        except Exception:
            continue
    return False


def P(v):
    """Képpontérték (szám vagy szám-tuple) a nagyításhoz igazítva."""
    if isinstance(v, (tuple, list)):
        return tuple(P(x) for x in v)
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return int(round(v * SKALA)) if v else v
    return v


_FOLTOZVA = False


def skala_beallit(root):
    """A gyökérablak után hívandó: a nagyítás meghatározása, és a képpontos méretek (Treeview-oszlopok, margók,
    sortörés, vászonméret, geometria-kezelők padx/pady) automatikus átszámítása – így a régi kódot nem kell átírni."""
    global SKALA, _FOLTOZVA
    try:
        SKALA = max(1.0, round(root.winfo_fpixels("1i") / 96.0, 2))
    except tk.TclError:
        SKALA = 1.0
    if _FOLTOZVA or SKALA == 1.0:
        return SKALA
    _FOLTOZVA = True

    def kw_skala(kw, kulcsok):
        for k in kulcsok:
            if k in kw:
                kw[k] = P(kw[k])
        return kw

    regi_oszlop = ttk.Treeview.column

    def oszlop(self, column, option=None, **kw):
        return regi_oszlop(self, column, option, **kw_skala(kw, ("width", "minwidth")))
    ttk.Treeview.column = oszlop

    for osztaly, kulcsok in ((ttk.Label, ("wraplength", "padding")), (tk.Label, ("wraplength", "padx", "pady")),
                             (tk.Canvas, ("width", "height")), (ttk.Frame, ("padding",)), (ttk.LabelFrame, ("padding",)),
                             (ttk.Button, ("padding",)), (tk.Menubutton, ("padx", "pady")), (tk.Text, ("padx", "pady")),
                             (tk.Frame, ("width", "height"))):
        def csomagol(osztaly=osztaly, kulcsok=kulcsok):
            regi_init, regi_conf = osztaly.__init__, osztaly.configure

            def init(self, master=None, cnf=None, **kw):
                if cnf:
                    kw = {**cnf, **kw}
                regi_init(self, master, **kw_skala(kw, kulcsok))

            def conf(self, cnf=None, **kw):
                if isinstance(cnf, dict):
                    kw = {**cnf, **kw}
                    cnf = None
                if cnf is not None:
                    return regi_conf(self, cnf)
                return regi_conf(self, **kw_skala(kw, kulcsok))
            osztaly.__init__, osztaly.configure, osztaly.config = init, conf, conf
        csomagol()

    for osztaly, nev in ((tk.Pack, "pack_configure"), (tk.Grid, "grid_configure")):
        def gk(osztaly=osztaly, nev=nev):
            regi = getattr(osztaly, nev)

            def uj(self, cnf={}, **kw):
                if cnf:
                    kw = {**cnf, **kw}
                return regi(self, **kw_skala(kw, ("padx", "pady", "ipadx", "ipady")))
            setattr(osztaly, nev, uj)
            if nev == "pack_configure":
                osztaly.pack = uj
            else:
                osztaly.grid = uj
        gk()
    return SKALA


def regisztral(w, szerep):
    """Nem-ttk elem színezése most és minden témaváltáskor."""
    _regiszter.append((w, szerep))
    szinez(w, szerep)
    return w


def ujrarajzolo(fn):
    _rajzolok.append(fn)
    return fn
