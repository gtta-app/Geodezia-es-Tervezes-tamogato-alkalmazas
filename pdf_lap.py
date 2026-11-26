# -*- coding: utf-8 -*-
# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""„PDF-szerkesztő” rész (ingyenes, megengedő licencű motorral: pdf_motor.py).
Megtekintés bélyegképekkel és nagyítással, keresés kiemeléssel, szövegkinyerés, valamint csoportokba rendezett eszközök:
- Oldalak: forgatás, sorrend (gombokkal vagy a bélyegképek húzásával), másolat, törlés, kinyerés, beszúrás (üres oldal,
  másik PDF), összefűzés, felosztás, vágás, lapméret, több oldal egy lapra;
- Átalakítás: képekből PDF, oldalak képként, szürkeárnyalatos változat;
- Tartalom: saját szöveg és kép (aláírás, bélyegző) elhelyezése, oldalszámozás, fej- és lábléc, űrlap kitöltése,
  lapítás, kitakarás;
- Védelem: jelszavas (AES-256) másolat, védelem feloldása; Tömörítés: célméretre;
- Adatok: tulajdonságok, lapméret-felismerés (A0–A5, mm), metaadatok, két PDF összevetése, javítás.
A megnyitott dokumentum módosításai a memóriában történnek (visszavonhatók), a fájl csak „Mentés másként” után
változik; az új fájlt készítő műveletek mindig rákérdeznek a mentés helyére. A hosszabb műveletek háttérszálon futnak."""
import os, queue, re, threading
import tkinter as tk
from tkinter import colorchooser, filedialog, messagebox, simpledialog, ttk

import hibauzenet
import tema as TM

Z = TM.SZ
try:
    import pdf_motor as PM
except ImportError:                       # a PDF-könyvtárak (pypdfium2, pypdf, Pillow) hiányoznak
    PM = None

LAPOK = {"A0": (841, 1189), "A1": (594, 841), "A2": (420, 594), "A3": (297, 420), "A4": (210, 297), "A5": (148, 210)}
PT_MM = 25.4 / 72
HELY_NEVEK = [("bal_fent", "bal felső sarok"), ("kozep_fent", "fent középen"), ("jobb_fent", "jobb felső sarok"),
              ("bal_kozep", "balra középen"), ("kozep", "középen"), ("jobb_kozep", "jobbra középen"),
              ("bal_lent", "bal alsó sarok"), ("kozep_lent", "lent középen"), ("jobb_lent", "jobb alsó sarok"),
              ("egyedi", "megadott helyre (mm)")]
SZAM_FORMATUMOK = ("{n}", "{n}/{ossz}", "{n}. oldal", "– {n} –", "{n}. oldal / {ossz}")
CSOPORTOK = ("Keresés", "Szöveg", "Oldalak", "Átalakítás", "Tartalom", "Védelem", "Tömörítés", "Adatok")


def lapmeret(w_pt, h_pt):
    """(szélesség mm, magasság mm, megnevezés) – A-sorozat ±3 mm, egyébként „egyedi” (pl. A1 hosszított)."""
    w, h = w_pt * PT_MM, h_pt * PT_MM
    a, b = sorted((w, h))
    for n, (x, y) in LAPOK.items():
        if abs(a - x) <= 3 and abs(b - y) <= 3:
            return w, h, f"{n} {'fekvő' if w > h else 'álló'}"
    for n, (x, y) in LAPOK.items():
        if abs(a - x) <= 3 and b > y:
            return w, h, f"{n} hosszított ({b / y:.2f}×)"
    return w, h, "egyedi"


def oldal_tartomany(szoveg, n):
    """„1-3, 5, 8-” → [0, 1, 2, 4, 7, …] (0-tól számozva, n oldalnál)."""
    ki = []
    for resz in re.split(r"[,; ]+", szoveg.strip()):
        if not resz:
            continue
        m = re.fullmatch(r"(\d*)\s*-\s*(\d*)", resz)
        if m:
            a = int(m.group(1) or 1)
            b = int(m.group(2) or n)
        else:
            a = b = int(resz)
        if a < 1 or b > n or a > b:
            raise ValueError(f"Érvénytelen oldaltartomány: {resz} (1–{n})")
        ki.extend(range(a - 1, b))
    if not ki:
        raise ValueError("Üres oldaltartomány.")
    return list(dict.fromkeys(ki))


def tartomany_szoveg(oldalak):
    """[0, 1, 2, 4] → „1-3, 5” (a kijelölés rövid alakja)."""
    l = sorted(set(oldalak))
    ki, i = [], 0
    while i < len(l):
        j = i
        while j + 1 < len(l) and l[j + 1] == l[j] + 1:
            j += 1
        ki.append(f"{l[i] + 1}" if i == j else f"{l[i] + 1}-{l[j] + 1}")
        i = j + 1
    return ", ".join(ki)


def csoportok_szovegbol(szoveg, n):
    """„1-3; 4-6; 7-” → [[0, 1, 2], [3, 4, 5], [6, …]] (pontosvesszővel vagy | jellel elválasztott részek)."""
    ki = [oldal_tartomany(r, n) for r in re.split(r"[;|]", szoveg) if r.strip()]
    if not ki:
        raise ValueError("Adj meg legalább egy részt, pl. 1-3; 4-6.")
    return ki


# veszteséges lépcsők a legkisebb veszteségtől: (cél dpi, JPEG-minőség)
LEPCSOK = [(300, 90), (300, 80), (220, 80), (200, 75), (150, 75), (150, 65), (120, 60), (100, 55), (85, 50), (72, 45),
           (60, 40)]


def kep_elemzes(forras):
    return PM.kep_elemzes(forras)


def tomoritett(be, lepcso=None):
    """A PDF tömörített változata bájtokban (lásd pdf_motor.tomoritett)."""
    return PM.tomoritett(be, lepcso)


def veszteseg_leiras(kepek, lepcso):
    """Mi vész el az adott lépcsőnél – a felhasználónak szóló, konkrét leírás."""
    dpi, q = lepcso
    if not kepek:
        return "A fájlban nincs raszterkép, így veszteséges tömörítésre nincs lehetőség."
    lecsokken = [e for e in kepek.values() if e["dpi"] > dpi * 1.1]
    sorok = []
    if lecsokken:
        a, b = min(e["dpi"] for e in lecsokken), max(e["dpi"] for e in lecsokken)
        honnan = f"{a:.0f}–{b:.0f}" if round(a) != round(b) else f"{a:.0f}"
        sorok.append(f"• {len(lecsokken)} kép felbontása (összesen {len(kepek)} képből) {honnan} dpi-ről {dpi} dpi-re csökken.")
    sorok.append(f"• A képek JPEG-ként, {q}%-os minőséggel tömörülnek újra.")
    if q >= 85:
        sorok.append("  Hatás: szabad szemmel alig észrevehető.")
    elif q >= 70:
        sorok.append("  Hatás: normál nézetben nem látszik, erős nagyításnál a finom részletek kissé elmosódnak.")
    elif q >= 55:
        sorok.append("  Hatás: nagyításnál látható tömörítési hibák (kockásodás, elmosódott élek) a képeken.")
    else:
        sorok.append("  Hatás: erős minőségromlás – a képek kockásak, a finom részletek elvesznek.")
    if dpi < 150 and lecsokken:
        sorok.append("• 150 dpi alatt a beszkennelt rajzokon a vékony vonalak és apró feliratok olvashatatlanná válhatnak; "
                     "nyomtatásra már nem ajánlott.")
    sorok.append("• A vektoros rajz, a szövegek és a kereshetőség NEM változik; az eredeti fájl megmarad.")
    return "\n".join(sorok)


def osszefuz(fajlok, ki):
    return PM.osszefuz(fajlok, ki)


def meret_szoveg(b):
    return f"{b / 1048576:.2f} MB" if b >= 1048576 else f"{b / 1024:.0f} kB"


def _szam(ertek, nev, also=None, felso=None, egesz=False):
    """A beviteli mező értéke számként (tizedesvessző is); hibánál ValueError érthető üzenettel."""
    try:
        v = float(str(ertek).strip().replace(",", "."))
        if egesz:
            v = int(round(v))
    except ValueError:
        raise ValueError(f"{nev}: számot adj meg.") from None
    if (also is not None and v < also) or (felso is not None and v > felso):
        raise ValueError(f"{nev}: {also}–{felso} közötti érték legyen.")
    return v


class PdfLap(ttk.Frame):
    def __init__(self, szulo, app=None, adatmappa=None):
        super().__init__(szulo, padding=(0, 0, 0, 12))
        self.app = app
        self.doc, self.ut, self.oldal, self.nagyitas, self.modosult = None, None, 0, 1.0, False
        self.illeszt = "szelesseg"          # szelesseg | oldal | None (kézi nagyítás)
        self.kepek, self.talalatok, self.kiemel = {}, [], []
        self._vissza, self._mentett_szint = [], 0          # visszavonás: [(bájtok, oldal, művelet)]
        self._fut = False                                  # fut-e háttérművelet
        self._q = queue.Queue()          # háttérszál → fő szál (a tkinter nem szálbiztos)
        self._huz = None                 # bélyegkép-húzás állapota
        self._rajz = None                # kitakarási terület rajzolása a nézőben
        self._kep_x0 = 12
        self.stamp_kep = None
        self._felulet()
        self._q_figyel()

    def _q_figyel(self):
        try:
            while True:
                self._q.get_nowait()()
        except queue.Empty:
            pass
        if self.winfo_exists():
            self.after(100, self._q_figyel)

    # ------------------------------------------------------------------ felület
    def _felulet(self):
        sav = ttk.Frame(self)
        sav.pack(fill="x", pady=(0, 10))
        ttk.Button(sav, text="PDF megnyitása…", style="Accent.TButton", command=self.megnyit).pack(side="left")
        ttk.Button(sav, text="Mentés másként…", command=self.ment).pack(side="left", padx=6)
        self.g_vissza = ttk.Button(sav, text="↶ Visszavonás", command=self.visszavon, state="disabled")
        self.g_vissza.pack(side="left")
        self.fajl = ttk.Label(sav, text="Nincs megnyitott fájl.", style="Muted.TLabel")
        self.fajl.pack(side="left", padx=8)
        if PM is None:
            self.fajl.config(text="A PDF-kezelő (pypdfium2, pypdf, Pillow) nem érhető el ezen a gépen.", style="HHiba.TLabel")
        self.bind_all("<Control-z>", lambda e: self.visszavon() if self.winfo_ismapped() else None, add="+")

        pw = ttk.Panedwindow(self, orient="horizontal")
        pw.pack(fill="both", expand=True)
        bal, kozep, jobb = ttk.Frame(pw), ttk.Frame(pw), ttk.Frame(pw)
        pw.add(bal, weight=0)
        pw.add(kozep, weight=4)
        pw.add(jobb, weight=2)

        # bélyegképek (kattintás: ugrás; Ctrl / Shift: kijelölés; húzás: áthelyezés)
        self.belyeg = TM.regisztral(tk.Canvas(bal, width=130, highlightthickness=1), "vaszon")
        sb = ttk.Scrollbar(bal, command=self.belyeg.yview)
        self.belyeg.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.belyeg.pack(side="left", fill="y", expand=True)
        self.belyeg.bind("<ButtonPress-1>", self._belyeg_nyom)
        self.belyeg.bind("<B1-Motion>", self._belyeg_huz)
        self.belyeg.bind("<ButtonRelease-1>", self._belyeg_enged)
        self.belyeg.bind("<Control-Button-1>", lambda e: self._belyeg_kijelol(e, "ctrl"))
        self.belyeg.bind("<Shift-Button-1>", lambda e: self._belyeg_kijelol(e, "shift"))
        self.belyeg.bind("<MouseWheel>", lambda e: self.belyeg.yview_scroll(-1 if e.delta > 0 else 1, "units"))

        # néző
        nav = ttk.Frame(kozep)
        nav.pack(fill="x", padx=(8, 8), pady=(0, 6))
        ttk.Button(nav, text="◀", width=3, padding=(4, 4), command=lambda: self.lapoz(-1)).pack(side="left")
        self.oldal_v = tk.StringVar()
        e = ttk.Entry(nav, textvariable=self.oldal_v, width=5, justify="center")
        e.pack(side="left", padx=4)
        e.bind("<Return>", lambda ev: self._oldalra())
        self.oldalszam = ttk.Label(nav, text="/ 0", style="Muted.TLabel")
        self.oldalszam.pack(side="left")
        ttk.Button(nav, text="▶", width=3, padding=(4, 4), command=lambda: self.lapoz(1)).pack(side="left", padx=(4, 12))
        ttk.Button(nav, text="Szélesség", padding=(8, 4), command=lambda: self._illeszt("szelesseg")).pack(side="left")
        ttk.Button(nav, text="Oldal", padding=(8, 4), command=lambda: self._illeszt("oldal")).pack(side="left", padx=4)
        ttk.Button(nav, text="−", width=3, padding=(4, 4), command=lambda: self.nagyit(1 / 1.25)).pack(side="right")
        self.nagy_cimke = ttk.Label(nav, text="100%", style="Muted.TLabel", width=6, anchor="center")
        self.nagy_cimke.pack(side="right")
        ttk.Button(nav, text="+", width=3, padding=(4, 4), command=lambda: self.nagyit(1.25)).pack(side="right")
        vf = ttk.Frame(kozep)
        vf.pack(fill="both", expand=True, padx=(8, 8))
        self.vaszon = tk.Canvas(vf, highlightthickness=0)
        self.vaszon.configure(bg=Z["hatter"])
        TM.ujrarajzolo(lambda: self.vaszon.configure(bg=Z["hatter"]))
        sy = ttk.Scrollbar(vf, command=self.vaszon.yview)
        sx = ttk.Scrollbar(vf, orient="horizontal", command=self.vaszon.xview)
        self.vaszon.configure(yscrollcommand=sy.set, xscrollcommand=sx.set)
        sy.pack(side="right", fill="y")
        sx.pack(side="bottom", fill="x")
        self.vaszon.pack(fill="both", expand=True)
        self.vaszon.bind("<Configure>", lambda e: self._ujra_illeszt())
        self.vaszon.bind("<MouseWheel>", self._gorget)
        self.vaszon.bind("<Control-MouseWheel>", lambda e: self.nagyit(1.15 if e.delta > 0 else 1 / 1.15))
        self.vaszon.bind("<ButtonPress-1>", self._vaszon_nyom)
        self.vaszon.bind("<B1-Motion>", self._vaszon_huz)
        self.vaszon.bind("<ButtonRelease-1>", self._vaszon_enged)

        # eszközök: érintett oldalak, csoportválasztó, a csoport lapja, állapotsor
        kij = ttk.Frame(jobb, padding=(12, 10), style="Card.TFrame")
        kij.pack(fill="x", pady=(0, 6))
        ttk.Label(kij, text="Érintett oldalak", style="CardFej.TLabel").pack(anchor="w")
        sor = ttk.Frame(kij, style="Card.TFrame")
        sor.pack(fill="x", pady=(4, 0))
        self.oldal_mod = tk.StringVar(value="aktualis")
        ttk.Radiobutton(sor, text="aktuális", value="aktualis", variable=self.oldal_mod).pack(side="left")
        ttk.Radiobutton(sor, text="mind", value="mind", variable=self.oldal_mod).pack(side="left", padx=8)
        ttk.Radiobutton(sor, text="tartomány:", value="tartomany", variable=self.oldal_mod).pack(side="left")
        self.tart = tk.StringVar()
        ttk.Entry(sor, textvariable=self.tart, width=12).pack(side="left", fill="x", expand=True, padx=(4, 0))
        self.tart.trace_add("write", lambda *a: self._tart_valt())
        self.oldal_mod.trace_add("write", lambda *a: self._belyeg_jelol() if hasattr(self, "_belyeg_y") else None)
        ttk.Label(kij, text="pl. 1-3, 5, 8-  ·  a bélyegképeken Ctrl / Shift + kattintás is kijelöl", style="CardMuted.TLabel",
                  wraplength=320).pack(anchor="w", pady=(4, 0))

        csop = ttk.Frame(jobb, style="Card.TFrame", padding=(8, 6))
        csop.pack(fill="x")
        self.csoport_v = tk.StringVar(value="Keresés")
        for i, nev in enumerate(CSOPORTOK):
            ttk.Radiobutton(csop, text=nev, value=nev, variable=self.csoport_v, style="Eszkoz.Toolbutton",
                            command=self._csoport_valt).grid(row=i // 4, column=i % 4, sticky="ew", padx=2, pady=2)
        for c in range(4):
            csop.columnconfigure(c, weight=1, uniform="csop")
        self.tartalom = ttk.Frame(jobb, style="Card.TFrame")
        self.tartalom.pack(fill="both", expand=True, pady=(6, 0))
        self.allapot = ttk.Label(jobb, text="", style="Muted.TLabel", wraplength=340, justify="left")
        self.allapot.pack(fill="x", pady=(6, 0))
        self._csoport_lapok = {}
        for nev, epit in (("Keresés", self._kereses_ful), ("Szöveg", self._szoveg_ful), ("Oldalak", self._oldalak_ful),
                          ("Átalakítás", self._atalakitas_ful), ("Tartalom", self._tartalom_ful),
                          ("Védelem", self._vedelem_ful), ("Tömörítés", self._tomorites_ful), ("Adatok", self._adatok_ful)):
            f = ttk.Frame(self.tartalom, padding=12, style="Card.TFrame")
            self._csoport_lapok[nev] = f
            epit(f)
        self._csoport_valt()
        TM.ujrarajzolo(self._rajzol_oldal)
        TM.ujrarajzolo(self._belyegek)

    def _tart_valt(self):
        """A tartomány beírása a „tartomány” módot választja; kiürítése visszaáll az aktuális oldalra."""
        if self.tart.get().strip():
            self.oldal_mod.set("tartomany")
        elif self.oldal_mod.get() == "tartomany":
            self.oldal_mod.set("aktualis")
        if hasattr(self, "_belyeg_y"):
            self._belyeg_jelol()

    def _csoport_valt(self):
        for nev, f in self._csoport_lapok.items():
            if nev == self.csoport_v.get():
                f.pack(fill="both", expand=True)
            else:
                f.pack_forget()

    def _muveletek(self, f, lista, leiras=""):
        """Egy csoporton belüli műveletek: választó (lenyíló lista) és alatta a kiválasztott művelet beállításai."""
        if leiras:
            ttk.Label(f, text=leiras, style="CardMuted.TLabel", wraplength=320, justify="left").pack(anchor="w")
        sor = ttk.Frame(f, style="Card.TFrame")
        sor.pack(fill="x", pady=(4, 8))
        ttk.Label(sor, text="Művelet").pack(side="left")
        v = tk.StringVar(value=lista[0][0])
        cb = ttk.Combobox(sor, textvariable=v, values=[n for n, _ in lista], state="readonly", width=30)
        cb.pack(side="left", padx=(8, 0), fill="x", expand=True)
        ttk.Separator(f).pack(fill="x", pady=(0, 8))
        keretek = {}
        for nev, epit in lista:
            k = ttk.Frame(f, style="Card.TFrame")
            epit(k)
            keretek[nev] = k

        def valt(*_):
            for n, k in keretek.items():
                (k.pack(fill="both", expand=True) if n == v.get() else k.pack_forget())
            if v.get() == "Űrlap kitöltése":
                self._mezok_beolvas()
        cb.bind("<<ComboboxSelected>>", valt)
        valt()
        return v

    @staticmethod
    def _fej(f, szoveg, elso=False):
        ttk.Label(f, text=szoveg, style="CardFej.TLabel").pack(anchor="w", pady=(0 if elso else 12, 0))

    @staticmethod
    def _megj(f, szoveg):
        l = ttk.Label(f, text=szoveg, style="CardMuted.TLabel", wraplength=320, justify="left")
        l.pack(anchor="w", pady=(4, 0))
        return l

    @staticmethod
    def _sor(f, pady=(6, 0)):
        s = ttk.Frame(f, style="Card.TFrame")
        s.pack(fill="x", pady=pady)
        return s

    def _mezo(self, sor, cimke, ertek, szel=6, **kw):
        if cimke:
            ttk.Label(sor, text=cimke).pack(side="left", padx=(0, 4))
        v = tk.StringVar(value=str(ertek))
        ttk.Entry(sor, textvariable=v, width=szel, justify="right", **kw).pack(side="left", padx=(0, 10))
        return v

    def _hely_valaszto(self, f, alap):
        """Helyválasztó: kilenc kezdőhely vagy megadott hely mm-ben (a megjelenő oldal bal felső sarkától)."""
        s = self._sor(f)
        ttk.Label(s, text="Hely").pack(side="left", padx=(0, 4))
        v = tk.StringVar(value=dict(HELY_NEVEK)[alap])
        ttk.Combobox(s, textvariable=v, values=[n for _, n in HELY_NEVEK], state="readonly", width=20).pack(side="left")
        s = self._sor(f, (4, 0))
        x = self._mezo(s, "x [mm]", "20", 5)
        y = self._mezo(s, "y [mm]", "20", 5)
        ttk.Label(s, text="(csak megadott helynél)", style="CardMuted.TLabel").pack(side="left")
        m = self._mezo(self._sor(f, (4, 0)), "Szélektől [mm]", "15", 5)

        def ertek():
            kulcs = {n: k for k, n in HELY_NEVEK}.get(v.get(), alap)
            margo = _szam(m.get(), "Szélektől", 0, 500)
            if kulcs == "egyedi":
                return (_szam(x.get(), "x", 0, 5000), _szam(y.get(), "y", 0, 5000)), margo
            return kulcs, margo
        return ertek

    def _szin_valaszto(self, sor, alap="#000000"):
        v = tk.StringVar(value=alap)
        minta = tk.Label(sor, width=3, bg=alap, relief="solid", borderwidth=1)

        def valaszt():
            s = colorchooser.askcolor(color=v.get(), parent=self, title="Szín")
            if s and s[1]:
                v.set(s[1])
                minta.configure(bg=s[1])
        ttk.Label(sor, text="Szín").pack(side="left", padx=(0, 4))
        minta.pack(side="left")
        ttk.Button(sor, text="…", width=3, padding=(2, 1), command=valaszt).pack(side="left", padx=(4, 10))
        return v

    # ---------- Keresés, Szöveg
    def _kereses_ful(self, f):
        sor = ttk.Frame(f, style="Card.TFrame")
        sor.pack(fill="x")
        self.keres_v = tk.StringVar()
        e = ttk.Entry(sor, textvariable=self.keres_v)
        e.pack(side="left", fill="x", expand=True)
        e.bind("<Return>", lambda ev: self.keres())
        ttk.Button(sor, text="Keresés", style="Accent.TButton", command=self.keres).pack(side="left", padx=(6, 0))
        self.keres_info = ttk.Label(f, style="CardMuted.TLabel", text="Kis- és nagybetűtől független; pl. hrsz., utcanév, KPE.")
        self.keres_info.pack(anchor="w", pady=(8, 6))
        tf = ttk.Frame(f, style="Card.TFrame")
        tf.pack(fill="both", expand=True)
        self.tal = ttk.Treeview(tf, columns=("o", "sz"), show="headings")
        self.tal.heading("o", text="Oldal")
        self.tal.heading("sz", text="Környezet")
        self.tal.column("o", width=50, anchor="center", stretch=False)
        self.tal.column("sz", width=260)
        sb = ttk.Scrollbar(tf, command=self.tal.yview)
        self.tal.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.tal.pack(fill="both", expand=True)
        self.tal.bind("<<TreeviewSelect>>", lambda e: self._talalatra())

    def _szoveg_ful(self, f):
        sor = ttk.Frame(f, style="Card.TFrame")
        sor.pack(fill="x")
        ttk.Button(sor, text="Aktuális oldal", command=lambda: self.szoveg(False)).pack(side="left")
        ttk.Button(sor, text="Minden oldal", command=lambda: self.szoveg(True)).pack(side="left", padx=6)
        ttk.Button(sor, text="Másolás", command=self._szoveg_masol).pack(side="left")
        ttk.Button(sor, text="Mentés .txt…", command=self._szoveg_ment).pack(side="left", padx=6)
        self.szoveg_t = TM.regisztral(tk.Text(f, wrap="word", font=("Consolas", 9), relief="flat", padx=10, pady=8,
                                              highlightthickness=1), "szoveg")
        self.szoveg_t.pack(fill="both", expand=True, pady=(8, 0))

    # ---------- Oldalak
    def _oldalak_ful(self, f):
        def forgatas(k):
            s = self._sor(k, (0, 0))
            ttk.Button(s, text="↺ 90°", command=lambda: self.forgat(-90)).pack(side="left")
            ttk.Button(s, text="↻ 90°", command=lambda: self.forgat(90)).pack(side="left", padx=6)
            ttk.Button(s, text="180°", command=lambda: self.forgat(180)).pack(side="left")
            self._megj(k, "Az érintett oldalak (fent) forgatása. A fájl csak „Mentés másként” után változik.")

        def sorrend(k):
            s = self._sor(k, (0, 0))
            ttk.Button(s, text="▲ Előbbre", command=self.mozgat_fel).pack(side="left")
            ttk.Button(s, text="▼ Hátrébb", command=self.mozgat_le).pack(side="left", padx=6)
            s = self._sor(k)
            ttk.Label(s, text="Áthelyezés a(z)").pack(side="left")
            self.hova_v = tk.StringVar(value="1")
            ttk.Entry(s, textvariable=self.hova_v, width=5, justify="right").pack(side="left", padx=4)
            ttk.Label(s, text=". oldal elé").pack(side="left")
            ttk.Button(s, text="Áthelyez", command=self.mozgat_ide).pack(side="left", padx=(8, 0))
            s = self._sor(k, (10, 0))
            ttk.Button(s, text="Másolat az oldal után", command=self.duplikal).pack(side="left")
            ttk.Button(s, text="Fordított sorrend", command=self.megfordit).pack(side="left", padx=6)
            self._megj(k, "A bélyegképek egérrel is áthúzhatók az új helyükre (a kijelöltek együtt mozognak).")

        def torles(k):
            s = self._sor(k, (0, 0))
            ttk.Button(s, text="Kinyerés új PDF-be…", command=self.kinyer).pack(side="left")
            ttk.Button(s, text="Törlés", command=self.oldal_torol).pack(side="left", padx=6)
            self._megj(k, "A kinyerés az érintett oldalakat új fájlba menti; a törlés a megnyitott dokumentumból töröl.")

        def beszuras(k):
            self._fej(k, "Üres oldal", True)
            s = self._sor(k)
            self.ures_hely = tk.StringVar(value="utana")
            ttk.Radiobutton(s, text="az aktuális elé", value="ele", variable=self.ures_hely).pack(side="left")
            ttk.Radiobutton(s, text="után", value="utana", variable=self.ures_hely).pack(side="left", padx=8)
            ttk.Button(s, text="Beszúrás", command=self.ures_oldal).pack(side="left")
            self._fej(k, "Másik PDF oldalai")
            ttk.Button(k, text="PDF beszúrása az aktuális oldal után…", command=self.beszur).pack(anchor="w", pady=(6, 0))
            self._megj(k, "A kiválasztott PDF minden oldala bekerül; az első oldal elé: előbb lapozz az 1. oldalra, "
                          "és jelöld be: „az aktuális elé”.")
            self._fej(k, "Összefűzés")
            ttk.Button(k, text="Több PDF összefűzése egy fájlba…", command=self.osszefuz).pack(anchor="w", pady=(6, 0))

        def felosztas(k):
            self.feloszt_mod = tk.StringVar(value="n")
            s = self._sor(k, (0, 0))
            ttk.Radiobutton(s, text="minden", value="n", variable=self.feloszt_mod).pack(side="left")
            self.feloszt_n = tk.StringVar(value="1")
            ttk.Entry(s, textvariable=self.feloszt_n, width=4, justify="right").pack(side="left", padx=4)
            ttk.Label(s, text="oldal után új fájl").pack(side="left")
            s = self._sor(k)
            ttk.Radiobutton(s, text="részek:", value="reszek", variable=self.feloszt_mod).pack(side="left")
            self.feloszt_reszek = tk.StringVar(value="1-3; 4-")
            ttk.Entry(s, textvariable=self.feloszt_reszek).pack(side="left", fill="x", expand=True, padx=4)
            s = self._sor(k)
            ttk.Radiobutton(s, text="minden oldal külön fájlba", value="egyenkent", variable=self.feloszt_mod).pack(side="left")
            ttk.Button(k, text="Felosztás mappába…", command=self.feloszt).pack(anchor="w", pady=(10, 0))
            self._megj(k, "A részeket pontosvessző választja el, pl. „1-3; 4-6; 7-”.")

        def vagas(k):
            ttk.Label(k, text="Levágandó margó a látható oldal széleitől [mm]").pack(anchor="w")
            s = self._sor(k)
            self.vag_v = {n: self._mezo(s, c, "0", 4) for n, c in (("bal", "bal"), ("fent", "fent"), ("jobb", "jobb"),
                                                                    ("lent", "lent"))}
            ttk.Button(k, text="Vágás", command=self.vag).pack(anchor="w", pady=(10, 0))

        def lapmeret_(k):
            s = self._sor(k, (0, 0))
            ttk.Label(s, text="Új lapméret").pack(side="left")
            self.atmeret_v = tk.StringVar(value="A4")
            ttk.Combobox(s, textvariable=self.atmeret_v, values=list(PM.LAPMERETEK) if PM else [], state="readonly",
                         width=8).pack(side="left", padx=6)
            ttk.Button(s, text="Átméretezés", command=self.atmeretez).pack(side="left")
            self._megj(k, "A tartalom arányosan nagyítódik vagy kicsinyül, középre kerül; az oldal tájolása marad.")

        def nup(k):
            s = self._sor(k, (0, 0))
            self.nup_v = tk.StringVar(value="2")
            ttk.Radiobutton(s, text="2 oldal egy lapra", value="2", variable=self.nup_v).pack(side="left")
            ttk.Radiobutton(s, text="4 oldal egy lapra", value="4", variable=self.nup_v).pack(side="left", padx=8)
            s = self._sor(k)
            ttk.Label(s, text="Lapméret").pack(side="left")
            self.nup_lap = tk.StringVar(value="A4")
            ttk.Combobox(s, textvariable=self.nup_lap, values=("A4", "A3", "A5"), state="readonly", width=6).pack(
                side="left", padx=6)
            ttk.Button(s, text="Összevonás", command=self.tobb_oldal).pack(side="left")
            self._megj(k, "Az egész dokumentumra vonatkozik (pl. nyomtatáshoz). Visszavonható.")
        self._muveletek(f, [("Forgatás", forgatas), ("Sorrend és másolat", sorrend), ("Kinyerés és törlés", torles),
                            ("Beszúrás és összefűzés", beszuras), ("Felosztás", felosztas), ("Vágás (margók)", vagas),
                            ("Lapméret", lapmeret_), ("Több oldal egy lapra", nup)])

    # ---------- Átalakítás
    def _atalakitas_ful(self, f):
        def kepbol(k):
            s = self._sor(k, (0, 0))
            ttk.Label(s, text="Oldalméret").pack(side="left")
            self.kpdf_meret = tk.StringVar(value="a kép mérete")
            ttk.Combobox(s, textvariable=self.kpdf_meret, values=("a kép mérete", "A4", "A3", "A5"), state="readonly",
                         width=12).pack(side="left", padx=6)
            self.kpdf_margo = self._mezo(s, "margó [mm]", "10", 4)
            ttk.Button(k, text="Képek kiválasztása és PDF készítése…", command=self.kepekbol_pdf).pack(anchor="w", pady=(10, 0))
            self._megj(k, "JPG, PNG, TIFF (a többoldalas TIFF minden lapja), BMP, GIF; a kijelölés sorrendjében, "
                          "fájlnév szerint. A JPEG-képek minőségvesztés nélkül kerülnek be.")

        def kepkent(k):
            s = self._sor(k, (0, 0))
            ttk.Label(s, text="Felbontás [dpi]").pack(side="left")
            self.png_dpi = tk.IntVar(value=200)
            ttk.Combobox(s, textvariable=self.png_dpi, values=(72, 96, 150, 200, 300, 600), width=6).pack(side="left", padx=6)
            self.kep_formatum = tk.StringVar(value="PNG")
            ttk.Combobox(s, textvariable=self.kep_formatum, values=("PNG", "JPG"), state="readonly", width=5).pack(side="left")
            ttk.Button(k, text="Mentés mappába…", command=self.png).pack(anchor="w", pady=(10, 0))
            self._megj(k, "Az érintett oldalak (fent) képként; a fájlnév végén az oldalszám.")

        def szurke(k):
            s = self._sor(k, (0, 0))
            ttk.Label(s, text="Felbontás [dpi]").pack(side="left")
            self.szurke_dpi = tk.StringVar(value="200")
            ttk.Combobox(s, textvariable=self.szurke_dpi, values=(150, 200, 300), width=6).pack(side="left", padx=6)
            ttk.Button(s, text="Átalakítás", command=self.szurkearnyalatos).pack(side="left")
            self._megj(k, "Az érintett oldalak szürke képpé alakulnak: a szöveg utána nem kereshető, nem másolható.")
        self._muveletek(f, [("Képekből PDF", kepbol), ("Oldalak képként", kepkent), ("Szürkeárnyalatos", szurke)],
                        "A szöveg kinyerése a „Szöveg” csoportban van.")

    # ---------- Tartalom
    def _tartalom_ful(self, f):
        def szoveg_(k):
            ttk.Label(k, text="Szöveg (több sor is lehet)").pack(anchor="w")
            self.szov_szoveg = TM.regisztral(tk.Text(k, height=3, wrap="word", relief="flat", padx=6, pady=4,
                                                     highlightthickness=1, font=TM.BETU["alap"]), "szoveg")
            self.szov_szoveg.pack(fill="x", pady=(4, 0))
            self.szov_hely = self._hely_valaszto(k, "kozep")
            s = self._sor(k)
            self.szov_meret = self._mezo(s, "Betűméret [pt]", "24", 4)
            self.szov_szin = self._szin_valaszto(s, "#c00000")
            s = self._sor(k)
            self.szov_atl = self._mezo(s, "Átlátszóság [%]", "0", 4)
            self.szov_forg = self._mezo(s, "Forgatás [°]", "0", 4)
            ttk.Button(k, text="Elhelyezés", style="Accent.TButton", command=self.szoveg_elhelyez).pack(anchor="w", pady=(10, 0))

        def kep_(k):
            s = self._sor(k, (0, 0))
            ttk.Button(s, text="Kép kiválasztása…", command=self._stamp_valaszt).pack(side="left")
            self.stamp_cimke = ttk.Label(s, text="nincs kiválasztva", style="CardMuted.TLabel")
            self.stamp_cimke.pack(side="left", padx=8)
            self.kep_hely = self._hely_valaszto(k, "jobb_lent")
            s = self._sor(k)
            self.kep_szel = self._mezo(s, "Szélesség [mm]", "40", 4)
            self.kep_atl = self._mezo(s, "Átlátszóság [%]", "0", 4)
            ttk.Button(k, text="Elhelyezés", style="Accent.TButton", command=self.kep_elhelyez).pack(anchor="w", pady=(10, 0))
            self._megj(k, "Átlátszó hátterű PNG-t érdemes használni (pl. beszkennelt aláírás, bélyegző).")

        def szamozas(k):
            s = self._sor(k, (0, 0))
            ttk.Label(s, text="Formátum").pack(side="left", padx=(0, 4))
            self.szam_formatum = tk.StringVar(value="{n}/{ossz}")
            ttk.Combobox(s, textvariable=self.szam_formatum, values=SZAM_FORMATUMOK, width=16).pack(side="left")
            self._megj(k, "{n} = az oldal száma, {ossz} = az utolsó szám; a formátum szabadon átírható.")
            self.szam_hely = self._hely_valaszto(k, "kozep_lent")
            s = self._sor(k)
            self.szam_kezdo = self._mezo(s, "Kezdőszám", "1", 4)
            self.szam_meret = self._mezo(s, "Betűméret [pt]", "10", 4)
            ttk.Button(k, text="Számozás", style="Accent.TButton", command=self.oldalszamoz).pack(anchor="w", pady=(10, 0))

        def fejlec(k):
            ttk.Label(k, text="Fejléc").pack(anchor="w")
            self.fej_v = tk.StringVar()
            ttk.Entry(k, textvariable=self.fej_v).pack(fill="x", pady=(2, 6))
            ttk.Label(k, text="Lábléc").pack(anchor="w")
            self.lab_v = tk.StringVar()
            ttk.Entry(k, textvariable=self.lab_v).pack(fill="x", pady=(2, 0))
            s = self._sor(k)
            ttk.Label(s, text="Igazítás").pack(side="left", padx=(0, 4))
            self.fl_igaz = tk.StringVar(value="középre")
            ttk.Combobox(s, textvariable=self.fl_igaz, values=("balra", "középre", "jobbra"), state="readonly",
                         width=8).pack(side="left", padx=(0, 10))
            self.fl_meret = self._mezo(s, "Betűméret", "9", 4)
            self.fl_margo = self._mezo(self._sor(k, (4, 0)), "Szélektől [mm]", "10", 4)
            ttk.Button(k, text="Elhelyezés", style="Accent.TButton", command=self.fejlec_lablec).pack(anchor="w", pady=(10, 0))
            self._megj(k, "A szövegben {n} az oldal száma, {ossz} az oldalak száma.")

        def urlap(k):
            tf = ttk.Frame(k, style="Card.TFrame")
            tf.pack(fill="both", expand=True)
            self.mezok = ttk.Treeview(tf, columns=("n", "t", "e"), show="headings", height=6)
            for c, t, w in (("n", "Mező", 120), ("t", "Típus", 60), ("e", "Érték", 120)):
                self.mezok.heading(c, text=t)
                self.mezok.column(c, width=w)
            sb = ttk.Scrollbar(tf, command=self.mezok.yview)
            self.mezok.configure(yscrollcommand=sb.set)
            sb.pack(side="right", fill="y")
            self.mezok.pack(fill="both", expand=True)
            self.mezok.bind("<<TreeviewSelect>>", lambda e: self._mezo_valaszt())
            s = self._sor(k)
            self.mezo_ertek = tk.StringVar()
            self.mezo_cb = ttk.Combobox(s, textvariable=self.mezo_ertek)
            self.mezo_cb.pack(side="left", fill="x", expand=True)
            self.mezo_cb.bind("<Return>", lambda e: self._mezo_beallit())
            ttk.Button(s, text="Beállít", command=self._mezo_beallit).pack(side="left", padx=(6, 0))
            s = self._sor(k)
            self.urlap_lapit = tk.BooleanVar(value=False)
            ttk.Checkbutton(s, text="lapítás (a mezők tartalma beég, az űrlap megszűnik)", variable=self.urlap_lapit).pack(side="left")
            s = self._sor(k)
            ttk.Button(s, text="Kitöltés alkalmazása", style="Accent.TButton", command=self.urlap_kitolt).pack(side="left")
            ttk.Button(s, text="Mezők újraolvasása", command=self._mezok_beolvas).pack(side="left", padx=6)
            self.urlap_info = self._megj(k, "")
            self._urlap_ertekek = {}

        def lapitas(k):
            ttk.Button(k, text="Megjegyzések és mezők beégetése", command=self.lapit).pack(anchor="w")
            self._megj(k, "A megjegyzések, kiemelések, bélyegzők és űrlapmezők megjelenése az oldal része lesz, "
                          "többé nem szerkeszthetők. A hivatkozások megmaradnak.")

        def kitakaras(k):
            self.rajz_mod = tk.BooleanVar(value=False)
            ttk.Checkbutton(k, text="Terület kijelölése egérrel a nézőben (húzással)", variable=self.rajz_mod).pack(anchor="w")
            s = self._sor(k)
            self.kt_v = {n: self._mezo(s, n, "", 4) for n in ("x", "y", "sz", "m")}
            self._megj(k, "x, y: a látható oldal bal felső sarkától; sz, m: szélesség, magasság [mm].")
            s = self._sor(k)
            ttk.Button(s, text="Hozzáadás az érintett oldalakhoz", command=self._kt_hozzaad).pack(side="left")
            ttk.Button(s, text="Lista törlése", command=self._kt_torol).pack(side="left", padx=6)
            self.kt_lista = ttk.Treeview(k, columns=("o", "t"), show="headings", height=4)
            self.kt_lista.heading("o", text="Oldal")
            self.kt_lista.heading("t", text="Terület [mm]")
            self.kt_lista.column("o", width=50, anchor="center", stretch=False)
            self.kt_lista.column("t", width=220)
            self.kt_lista.pack(fill="x", pady=(6, 0))
            self.kt_raszter = tk.BooleanVar(value=True)
            ttk.Checkbutton(k, text="Valódi eltávolítás: az érintett oldalak képpé alakulnak", variable=self.kt_raszter).pack(
                anchor="w", pady=(6, 0))
            ttk.Button(k, text="Kitakarás", style="Accent.TButton", command=self.kitakar).pack(anchor="w", pady=(8, 0))
            self._megj(k, "Képpé alakítás nélkül csak fekete téglalap kerül a tartalom fölé: az alatta lévő szöveg "
                          "a fájlban megmarad, kijelölhető és kimásolható!")
            self._kt_teruletek = []
        self._muveletek(f, [("Szöveg elhelyezése", szoveg_), ("Kép elhelyezése (aláírás, bélyegző)", kep_),
                            ("Oldalszámozás", szamozas), ("Fej- és lábléc", fejlec), ("Űrlap kitöltése", urlap),
                            ("Lapítás", lapitas), ("Kitakarás", kitakaras)],
                        "Az érintett oldalakon (fent). „Mind” esetén minden oldalon.")

    # ---------- Védelem
    def _vedelem_ful(self, f):
        self._fej(f, "Jelszavas másolat (AES-256)", True)
        s = self._sor(f)
        ttk.Label(s, text="Jelszó", width=14).pack(side="left")
        self.jelszo1 = tk.StringVar()
        ttk.Entry(s, textvariable=self.jelszo1, show="•").pack(side="left", fill="x", expand=True)
        s = self._sor(f, (4, 0))
        ttk.Label(s, text="Még egyszer", width=14).pack(side="left")
        self.jelszo2 = tk.StringVar()
        ttk.Entry(s, textvariable=self.jelszo2, show="•").pack(side="left", fill="x", expand=True)
        s = self._sor(f, (4, 0))
        ttk.Label(s, text="Tulajdonosi", width=14).pack(side="left")
        self.jelszo_tul = tk.StringVar()
        ttk.Entry(s, textvariable=self.jelszo_tul, show="•").pack(side="left", fill="x", expand=True)
        self._megj(f, "A tulajdonosi jelszóval oldhatók fel a korlátozások; ha üres, a korlátozások véglegesek.")
        self.jog_v = {}
        ttk.Label(f, text="Engedélyezett műveletek (tulajdonosi jelszó nélkül):").pack(anchor="w", pady=(8, 0))
        s = self._sor(f, (2, 0))
        for k, t in (("nyomtatas", "nyomtatás"), ("masolas", "másolás")):
            self.jog_v[k] = tk.BooleanVar(value=True)
            ttk.Checkbutton(s, text=t, variable=self.jog_v[k]).pack(side="left", padx=(0, 10))
        s = self._sor(f, (2, 0))
        for k, t in (("modositas", "módosítás"), ("megjegyzes", "megjegyzés, űrlap")):
            self.jog_v[k] = tk.BooleanVar(value=k == "megjegyzes")
            ttk.Checkbutton(s, text=t, variable=self.jog_v[k]).pack(side="left", padx=(0, 10))
        ttk.Button(f, text="Védett másolat mentése…", style="Accent.TButton", command=self.titkosit).pack(anchor="w", pady=(10, 0))
        self._megj(f, "A jelszót a program sehol nem tárolja – ha elfelejted, a fájl nem nyitható meg.")
        self._fej(f, "Védelem feloldása")
        self._megj(f, "Jelszóval védett PDF megnyitásakor a program elkéri a jelszót; a megnyitott dokumentum már "
                      "védelem nélküli, „Mentés másként” után így marad.")
        ttk.Button(f, text="Védett fájl feloldása és mentése…", command=self.feloldas).pack(anchor="w", pady=(8, 0))

    # ---------- Tömörítés
    def _tomorites_ful(self, f):
        ttk.Label(f, text="Add meg, mekkora legyen a fájl. Először veszteségmentesen tömörítek; ha ez nem elég, "
                          "a legkisebb veszteséggel járó beállítást keresem meg, és előtte megkérdezem, mi veszne el.",
                  style="CardMuted.TLabel", wraplength=300).pack(anchor="w")
        sor = ttk.Frame(f, style="Card.TFrame")
        sor.pack(fill="x", pady=(10, 0))
        ttk.Label(sor, text="Kívánt méret").pack(side="left")
        self.cel_meret = tk.StringVar(value="")
        ttk.Entry(sor, textvariable=self.cel_meret, width=8, justify="right").pack(side="left", padx=6)
        self.cel_egyseg = tk.StringVar(value="MB")
        ttk.Combobox(sor, textvariable=self.cel_egyseg, values=("MB", "kB"), width=4, state="readonly").pack(side="left")
        ttk.Label(f, text="üresen: a lehető legkisebb veszteségmentes méret", style="CardMuted.TLabel").pack(anchor="w",
                                                                                                          pady=(4, 0))
        self.g_tom = ttk.Button(f, text="Tömörítés…", style="Accent.TButton", command=self.tomorites)
        self.g_tom.pack(anchor="w", pady=(12, 0))
        self.tom_info = ttk.Label(f, style="CardMuted.TLabel", wraplength=300, justify="left")
        self.tom_info.pack(anchor="w", pady=(10, 0))
        self.kep_info = ttk.Label(f, style="CardMuted.TLabel", wraplength=300, justify="left")
        self.kep_info.pack(anchor="w", pady=(10, 0))

    # ---------- Adatok
    def _adatok_ful(self, f):
        def tulajdonsag(k):
            self.adat_t = TM.regisztral(tk.Text(k, wrap="word", font=("Consolas", 9), relief="flat", padx=10, pady=8,
                                                highlightthickness=1, height=12), "szoveg")
            self.adat_t.pack(fill="both", expand=True)

        def meta(k):
            self.meta_v = {}
            for kulcs, cim in (PM.METAMEZOK if PM else ()):
                s = self._sor(k, (0, 4))
                ttk.Label(s, text=cim, width=12).pack(side="left")
                self.meta_v[kulcs] = tk.StringVar()
                ttk.Entry(s, textvariable=self.meta_v[kulcs]).pack(side="left", fill="x", expand=True)
            s = self._sor(k)
            ttk.Button(s, text="Alkalmaz", style="Accent.TButton", command=self.metaadat_ment).pack(side="left")
            ttk.Button(s, text="Minden metaadat törlése", command=self.metaadat_torol).pack(side="left", padx=6)
            self._megj(k, "Üres mező: az adat törlődik. A program a saját nevét nem írja a fájlba.")

        def osszevet(k):
            ttk.Button(k, text="Összevetés egy másik PDF-fel…", command=self.osszehasonlit).pack(anchor="w")
            self.elt_info = self._megj(k, "Oldalanként a szöveget hasonlítja össze (a rajzot, képeket nem).")
            tf = ttk.Frame(k, style="Card.TFrame")
            tf.pack(fill="both", expand=True, pady=(6, 0))
            self.elt = ttk.Treeview(tf, columns=("o", "l"), show="headings", height=8)
            self.elt.heading("o", text="Oldal")
            self.elt.heading("l", text="Eltérés")
            self.elt.column("o", width=50, anchor="center", stretch=False)
            self.elt.column("l", width=260)
            sb = ttk.Scrollbar(tf, command=self.elt.yview)
            self.elt.configure(yscrollcommand=sb.set)
            sb.pack(side="right", fill="y")
            self.elt.pack(fill="both", expand=True)
            self.elt.bind("<<TreeviewSelect>>", lambda e: self._elteresre())

        def javitas(k):
            ttk.Button(k, text="Újraírás és javítás", command=self.javit).pack(anchor="w")
            self._megj(k, "Kisebb szerkezeti hibák (sérült hivatkozástábla, hibás hosszak, felesleges objektumok) "
                          "javítása újraírással. Az eredmény a megnyitott dokumentum lesz; mentsd másként.")
        self._muveletek(f, [("Tulajdonságok", tulajdonsag), ("Metaadatok", meta), ("Összehasonlítás", osszevet),
                            ("Javítás", javitas)])

    # ------------------------------------------------------------------ közös: állapot, háttérszál, visszavonás
    def _allapotsor(self, szoveg, stilus="Muted.TLabel"):
        self.allapot.config(text=szoveg, style=stilus)

    def _jelzo(self, cim):
        return lambda k, n: self._q.put(lambda: self._allapotsor(f"{cim}: {k}/{n} oldal…"))

    def _hatter(self, cim, munka, kesz):
        """A munka háttérszálon fut (csak bájtokon / fájlokon dolgozik), a kész-függvény a fő szálon kapja az eredményt."""
        if self._fut:
            messagebox.showinfo("PDF", "Egy művelet még fut, várd meg a végét.", parent=self)
            return False
        self._fut = True
        self._allapotsor(f"{cim}…")
        self.config(cursor="watch")

        def fut():
            try:
                e = munka()
                self._q.put(lambda: self._hatter_vege(cim, kesz, e, None))
            except Exception as ex:
                self._q.put(lambda ex=ex: self._hatter_vege(cim, kesz, None, ex))
        threading.Thread(target=fut, daemon=True).start()
        return True

    def _hatter_vege(self, cim, kesz, eredmeny, hiba):
        self._fut = False
        self.config(cursor="")
        if hiba is not None:
            self._allapotsor(f"{cim}: nem sikerült – {hiba}", "HHiba.TLabel")
            messagebox.showwarning(cim, f"Nem sikerült:\n{hiba}", parent=self)
            return
        kesz(eredmeny)

    def _szerkeszt(self, cim, fn, oldal=None):
        """A megnyitott dokumentum módosítása: fn(bájtok) → új bájtok a háttérben, utána frissítés (visszavonható)."""
        if not self.doc or PM is None:
            return
        adat = PM.bajtok(self.doc)

        def kesz(uj):
            if isinstance(uj, tuple):
                uj, megj = uj
            else:
                megj = ""
            self._alkalmaz(uj, cim, adat, oldal() if callable(oldal) else oldal)
            self._allapotsor(f"{cim}: kész{megj}. Visszavonható; a fájl csak „Mentés másként” után változik.", "HOk.TLabel")
        self._hatter(cim, lambda: fn(adat), kesz)

    def _alkalmaz(self, uj, cim, elozo, oldal=None):
        self._vissza.append((elozo, self.oldal, cim))
        if len(self._vissza) > 20:
            del self._vissza[0]
            self._mentett_szint -= 1
        self.doc = PM.megnyit(uj)
        if oldal is not None:
            self.oldal = oldal
        self.oldal = max(0, min(self.oldal, len(self.doc) - 1))
        self.kiemel = []
        self._modosit()

    def _pillanatkep(self, cim):
        """A helyben (PDFium-mal) módosító műveletek előtt: visszavonási pont."""
        self._vissza.append((PM.bajtok(self.doc), self.oldal, cim))
        if len(self._vissza) > 20:
            del self._vissza[0]
            self._mentett_szint -= 1

    def visszavon(self):
        if not self._vissza or self._fut:
            return
        adat, oldal, cim = self._vissza.pop()
        self.doc = PM.megnyit(adat)
        self.oldal = max(0, min(oldal, len(self.doc) - 1))
        self.kiemel = []
        self._modosit()
        self._allapotsor(f"Visszavonva: {cim}.")

    def _modosit(self):
        self.modosult = len(self._vissza) != self._mentett_szint
        self.g_vissza.state(["!disabled"] if self._vissza else ["disabled"])
        self._fajl_cimke()
        self._belyegek()
        self._adatok()
        self._ujra_illeszt()

    def _oldalak(self):
        """Az érintett oldalak (0-tól): aktuális / mind / tartomány."""
        mod, t = self.oldal_mod.get(), self.tart.get().strip()
        if mod == "mind":
            return list(range(len(self.doc)))
        if mod == "tartomany" and t:
            return oldal_tartomany(t, len(self.doc))
        return [self.oldal]

    def _tartomany(self, alap_aktualis=True):
        return self._oldalak()

    def _kerdez_ut(self, utotag, cim="Mentés", tipus=("PDF", "*.pdf"), kit=".pdf"):
        alap = os.path.splitext(os.path.basename(self.ut or "dokumentum"))[0]
        f = filedialog.asksaveasfilename(parent=self, title=cim, defaultextension=kit, filetypes=[tipus],
                                         initialfile=alap + utotag + kit,
                                         initialdir=os.path.dirname(self.ut) if self.ut else None)
        if f and self.ut and os.path.normcase(os.path.abspath(f)) == os.path.normcase(os.path.abspath(self.ut)):
            messagebox.showwarning(cim, "Más néven mentsd, az eredeti maradjon meg.", parent=self)
            return None
        return f or None

    def _kesz_fajl(self, cim, ut, szoveg, megnyithato=True):
        self._allapotsor(f"{cim}: kész – {ut}", "HOk.TLabel")
        if megnyithato and messagebox.askyesno(cim, f"{szoveg}\n{ut}\n\nMegnyissam?", parent=self):
            self.megnyit(ut)

    @staticmethod
    def _ir(ut, adat):
        with open(ut, "wb") as g:
            g.write(adat)

    def _hiba(self, cim, e):
        messagebox.showwarning(cim, str(e), parent=self)

    # ------------------------------------------------------------------ megnyitás, mentés
    def megnyit(self, ut=None):
        if PM is None:
            return
        if self.modosult and not messagebox.askyesno("PDF", "A módosítások nincsenek mentve. Eldobod őket?", parent=self):
            return
        ut = ut or filedialog.askopenfilename(parent=self, filetypes=[("PDF", "*.pdf"), ("Minden fájl", "*.*")])
        if not ut:
            return
        vedett = False
        try:
            doc = PM.megnyit(ut)
        except PM.JelszoHiba:
            doc, vedett = None, True
            for _ in range(3):
                j = simpledialog.askstring("Jelszóval védett PDF", f"{os.path.basename(ut)}\nA megnyitáshoz add meg a jelszót:",
                                           show="•", parent=self)
                if j is None:
                    return
                try:
                    doc = PM.megnyit(ut, jelszo=j)
                    break
                except PM.JelszoHiba:
                    messagebox.showwarning("PDF", "Hibás jelszó.", parent=self)
                except Exception as e:
                    messagebox.showwarning("PDF", f"Nem nyitható meg:\n{e}", parent=self)
                    return
            if doc is None:
                return
        except Exception as e:
            messagebox.showwarning("PDF", f"Nem nyitható meg:\n{e}", parent=self)
            return
        self.doc, self.ut, self.oldal, self.modosult, self.illeszt = doc, ut, 0, False, "szelesseg"
        self._vissza, self._mentett_szint = [], 0
        self.g_vissza.state(["disabled"])
        self.talalatok = []
        self.tal.delete(*self.tal.get_children())
        self.tart.set("")
        self._fajl_cimke()
        self._belyegek()
        self._adatok()
        self._meta_frissit()
        self._ujra_illeszt()
        self._allapotsor("A jelszóvédelem feloldva: a megnyitott dokumentum védelem nélküli (mentéskor is az marad)."
                         if vedett else "")

    def _fajl_cimke(self):
        if self.doc:
            try:
                meret = meret_szoveg(os.path.getsize(self.ut))
            except OSError:
                meret = "?"
            self.fajl.config(text=f"{os.path.basename(self.ut)} · {len(self.doc)} oldal · {meret}"
                                  + ("  · módosítva" if self.modosult else ""), style="Muted.TLabel")

    def ment(self):
        if not self.doc:
            return
        f = filedialog.asksaveasfilename(parent=self, defaultextension=".pdf", filetypes=[("PDF", "*.pdf")],
                                         initialfile=os.path.splitext(os.path.basename(self.ut))[0] + "_mod.pdf",
                                         initialdir=os.path.dirname(self.ut))
        if not f:
            return
        try:
            PM.ment(self.doc, f)
        except Exception as e:
            messagebox.showwarning("PDF", f"Nem sikerült menteni:\n{e}", parent=self)
            return
        self.ut = f
        self._mentett_szint = len(self._vissza)
        self.modosult = False
        self._fajl_cimke()
        self._allapotsor(f"Mentve: {f}", "HOk.TLabel")
        messagebox.showinfo("PDF", f"Mentve:\n{f}", parent=self)

    # ------------------------------------------------------------------ megjelenítés
    def _oldal_kep(self, n, z, fo=False):
        ppm, _, _, posconv = PM.kep(self.doc, n, z)
        if fo:
            self._posconv = posconv            # a kiemelésekhez: oldalkoordináta → kép
        return tk.PhotoImage(data=ppm)

    def _ujra_illeszt(self):
        if not self.doc:
            self._rajzol_oldal()
            return
        if self.illeszt:
            pw, ph = PM.meret(self.doc, self.oldal)
            w, h = max(self.vaszon.winfo_width(), 100) - 24, max(self.vaszon.winfo_height(), 100) - 24
            z = w / pw if self.illeszt == "szelesseg" else min(w / pw, h / ph)
            self.nagyitas = max(0.05, min(z, 8.0))
        self._rajzol_oldal()

    def _illeszt(self, mod):
        self.illeszt = mod
        self._ujra_illeszt()

    def nagyit(self, f):
        if not self.doc:
            return
        self.illeszt = None
        self.nagyitas = max(0.05, min(self.nagyitas * f, 8.0))
        self._rajzol_oldal()

    def _rajzol_oldal(self):
        c = self.vaszon
        c.delete("all")
        if not self.doc:
            c.create_text(max(c.winfo_width(), 200) / 2, max(c.winfo_height(), 200) / 2, fill=Z["halvany"],
                          font=TM.BETU["alap"], text="Nyiss meg egy PDF-et (pl. nyomvonalrajzot).")
            self.oldalszam.config(text="/ 0")
            return
        z = self.nagyitas
        try:
            self.kepek["fo"] = kep = self._oldal_kep(self.oldal, z, fo=True)
        except Exception as e:
            c.create_text(20, 20, anchor="nw", text=f"Az oldal nem jeleníthető meg: {e}", fill=Z["hiba"])
            return
        x0 = max(12, (c.winfo_width() - kep.width()) / 2)
        self._kep_x0 = x0
        c.create_rectangle(x0 + 3, 15, x0 + kep.width() + 3, 15 + kep.height(), fill=Z["keret"], outline="")
        c.create_image(x0, 12, image=kep, anchor="nw")
        for r in self.kiemel:
            qx0, qy0, qx1, qy1 = PM.teglalap_kepen(self._posconv, r)
            c.create_rectangle(x0 + qx0 - 2, 12 + qy0 - 2, x0 + qx1 + 2, 12 + qy1 + 2, outline="#f59e0b", width=2,
                               fill="#fde68a", stipple="gray25")
        f = z / PT_MM                                   # mm → képpont
        for o, x, y, sz, m in getattr(self, "_kt_teruletek", []):
            if o == self.oldal:
                c.create_rectangle(x0 + x * f, 12 + y * f, x0 + (x + sz) * f, 12 + (y + m) * f, outline="#dc2626",
                                   width=2, fill="#000000", stipple="gray50")
        c.configure(scrollregion=(0, 0, max(c.winfo_width(), x0 + kep.width() + 12), kep.height() + 24))
        self.oldal_v.set(str(self.oldal + 1))
        self.oldalszam.config(text=f"/ {len(self.doc)}")
        self.nagy_cimke.config(text=f"{z * 100:.0f}%")
        self._belyeg_jelol()

    def _vaszon_mm(self, ev):
        """A néző egérpozíciója mm-ben a látható oldal bal felső sarkától."""
        x, y = self.vaszon.canvasx(ev.x), self.vaszon.canvasy(ev.y)
        f = self.nagyitas / PT_MM
        return (x - self._kep_x0) / f, (y - 12) / f

    def _vaszon_nyom(self, ev):
        if self.doc and getattr(self, "rajz_mod", None) is not None and self.rajz_mod.get():
            self._rajz = (self._vaszon_mm(ev), self.vaszon.canvasx(ev.x), self.vaszon.canvasy(ev.y))
            self.vaszon.delete("rajz")
        else:
            self._rajz = None
            self.vaszon.scan_mark(ev.x, ev.y)

    def _vaszon_huz(self, ev):
        if self._rajz is None:
            self.vaszon.scan_dragto(ev.x, ev.y, gain=1)
            return
        _, cx, cy = self._rajz
        self.vaszon.delete("rajz")
        self.vaszon.create_rectangle(cx, cy, self.vaszon.canvasx(ev.x), self.vaszon.canvasy(ev.y), outline="#dc2626",
                                     width=2, dash=(4, 2), tags="rajz")

    def _vaszon_enged(self, ev):
        if self._rajz is None:
            return
        (x0, y0), _, _ = self._rajz
        x1, y1 = self._vaszon_mm(ev)
        self._rajz = None
        x, y, sz, m = min(x0, x1), min(y0, y1), abs(x1 - x0), abs(y1 - y0)
        if sz < 1 or m < 1:
            return
        for k, v in zip(("x", "y", "sz", "m"), (x, y, sz, m)):
            self.kt_v[k].set(f"{v:.1f}")
        self._allapotsor("Terület kijelölve – „Hozzáadás az érintett oldalakhoz”, majd „Kitakarás”.")

    def _belyegek(self):
        c = self.belyeg
        c.delete("all")
        self.kepek = {k: v for k, v in self.kepek.items() if k == "fo"}
        if not self.doc:
            return
        y = 8
        self._belyeg_y = []
        for n in range(min(len(self.doc), 300)):
            pw, ph = PM.meret(self.doc, n)
            z = 100 / max(pw, ph)
            try:
                k = self._oldal_kep(n, z)
            except Exception:
                continue
            self.kepek[n] = k
            x = (126 - k.width()) / 2
            c.create_rectangle(x - 3, y - 3, x + k.width() + 3, y + k.height() + 3, outline="", width=2,
                               tags=(f"keret{n}", "keret"))
            c.create_image(x, y, image=k, anchor="nw")
            c.create_text(63, y + k.height() + 10, text=str(n + 1), fill=Z["halvany"], font=TM.BETU["kicsi"])
            self._belyeg_y.append((y, y + k.height() + 20, n))
            y += k.height() + 28
        c.configure(scrollregion=(0, 0, 126, y))
        self._belyeg_jelol()

    def _kijelolt_oldalak(self):
        try:
            return set(self._oldalak()) if self.doc and self.oldal_mod.get() == "tartomany" else set()
        except ValueError:
            return set()

    def _belyeg_jelol(self):
        self.belyeg.itemconfigure("keret", fill="", outline="")
        for n in self._kijelolt_oldalak():
            self.belyeg.itemconfigure(f"keret{n}", outline=Z["kiemelo"])
        self.belyeg.itemconfigure(f"keret{self.oldal}", fill=Z["kiemelo"])

    def _belyeg_n(self, ev):
        y = self.belyeg.canvasy(ev.y)
        for a, b, n in getattr(self, "_belyeg_y", []):
            if a - 4 <= y <= b + 4:
                return n
        return None

    def _belyeg_katt(self, ev):
        n = self._belyeg_n(ev)
        if n is not None:
            self.ugras(n)

    def _belyeg_kijelol(self, ev, mod):
        n = self._belyeg_n(ev)
        if n is None or not self.doc:
            return "break"
        kij = self._kijelolt_oldalak() or {self.oldal}
        if mod == "ctrl":
            kij ^= {n}
        else:
            kij = set(range(min(self.oldal, n), max(self.oldal, n) + 1))
        self.tart.set(tartomany_szoveg(kij) if kij else "")
        self._belyeg_jelol()
        return "break"

    def _belyeg_nyom(self, ev):
        n = self._belyeg_n(ev)
        self._huz = (n, self.belyeg.canvasy(ev.y), False) if n is not None else None

    def _belyeg_huz(self, ev):
        if not self._huz:
            return
        n, y0, _ = self._huz
        y = self.belyeg.canvasy(ev.y)
        if abs(y - y0) < 8 and not self._huz[2]:
            return
        self._huz = (n, y0, True)
        self.belyeg.delete("beszur")
        hely = self._beszuras_hely(y)
        ly = (self._belyeg_y[hely][0] - 14) if hely < len(self._belyeg_y) else self._belyeg_y[-1][1] + 4
        self.belyeg.create_line(4, ly, 122, ly, fill=Z["kiemelo"], width=3, tags="beszur")
        h = self.belyeg.winfo_height()
        if ev.y < 20:
            self.belyeg.yview_scroll(-1, "units")
        elif ev.y > h - 20:
            self.belyeg.yview_scroll(1, "units")

    def _beszuras_hely(self, y):
        for i, (a, b, n) in enumerate(self._belyeg_y):
            if y < (a + b) / 2:
                return n
        return len(self._belyeg_y)

    def _belyeg_enged(self, ev):
        h, self._huz = self._huz, None
        self.belyeg.delete("beszur")
        if not h:
            return
        n, _, huzott = h
        if not huzott:
            self.ugras(n)
            return
        hova = self._beszuras_hely(self.belyeg.canvasy(ev.y))
        kij = self._kijelolt_oldalak()
        mozgo = sorted(kij) if n in kij else [n]
        if hova in mozgo or (len(mozgo) == 1 and hova == mozgo[0] + 1):
            return
        self._mozgat(mozgo, hova)

    def ugras(self, n, kiemel=None):
        if not self.doc:
            return
        self.oldal = max(0, min(n, len(self.doc) - 1))
        self.kiemel = kiemel or []
        self._ujra_illeszt() if self.illeszt else self._rajzol_oldal()
        self.vaszon.yview_moveto(0)

    def lapoz(self, d):
        self.ugras(self.oldal + d)

    def _oldalra(self):
        try:
            self.ugras(int(self.oldal_v.get()) - 1)
        except ValueError:
            pass

    def _gorget(self, ev):
        teteje, alja = self.vaszon.yview()
        if ev.delta < 0 and alja >= 0.999 and self.doc and self.oldal < len(self.doc) - 1:
            self.lapoz(1)
        elif ev.delta > 0 and teteje <= 0.001 and self.oldal > 0:
            self.lapoz(-1)
            self.vaszon.yview_moveto(1)
        else:
            self.vaszon.yview_scroll(-2 if ev.delta > 0 else 2, "units")

    # ------------------------------------------------------------------ keresés, szöveg
    def keres(self):
        q = self.keres_v.get().strip()
        self.tal.delete(*self.tal.get_children())
        self.talalatok = []
        if not self.doc or not q:
            return
        for n in range(len(self.doc)):
            talalt = PM.keres(self.doc, n, q)
            rects = [r for r, _ in talalt]
            for r, kornyezet in talalt:
                self.talalatok.append((n, r, rects))
                self.tal.insert("", "end", iid=str(len(self.talalatok) - 1), values=(n + 1, kornyezet[:120]))
        oldalak = len({t[0] for t in self.talalatok})
        self.keres_info.config(text=f"{len(self.talalatok)} találat {oldalak} oldalon." if self.talalatok else "Nincs találat.")
        if self.talalatok:
            self.tal.selection_set("0")

    def _talalatra(self):
        s = self.tal.selection()
        if s:
            n, r, rects = self.talalatok[int(s[0])]
            self.ugras(n, rects)
            qy0 = PM.teglalap_kepen(self._posconv, r)[1]
            teljes = max(float(self.vaszon.cget("scrollregion").split()[3]) if self.vaszon.cget("scrollregion") else 1, 1)
            self.vaszon.yview_moveto(max(0, (qy0 - 150) / teljes))

    def szoveg(self, mind):
        if not self.doc:
            return
        oldalak = range(len(self.doc)) if mind else [self.oldal]
        self.szoveg_t.delete("1.0", "end")
        for n in oldalak:
            if mind:
                self.szoveg_t.insert("end", f"──── {n + 1}. oldal ────\n")
            self.szoveg_t.insert("end", PM.szoveg(self.doc, n) + "\n")

    def _szoveg_masol(self):
        self.clipboard_clear()
        self.clipboard_append(self.szoveg_t.get("1.0", "end-1c"))

    def _szoveg_ment(self):
        t = self.szoveg_t.get("1.0", "end-1c")
        if not t.strip():
            return
        f = filedialog.asksaveasfilename(parent=self, defaultextension=".txt", filetypes=[("Szöveg", "*.txt")],
                                         initialfile=os.path.splitext(os.path.basename(self.ut or "szoveg"))[0] + ".txt")
        if f:
            with open(f, "w", encoding="utf-8-sig") as g:
                g.write(t)

    # ------------------------------------------------------------------ oldalak
    def _oldalak_vagy_hiba(self, cim):
        if not self.doc:
            return None
        try:
            return self._oldalak()
        except ValueError as e:
            messagebox.showwarning(cim, str(e), parent=self)
            return None

    def forgat(self, fok):
        l = self._oldalak_vagy_hiba("Forgatás")
        if not l:
            return
        self._pillanatkep("Forgatás")
        for n in l:
            PM.forgat(self.doc, n, fok)
        self.kiemel = []
        self._modosit()

    def _mozgat(self, oldalak, hova):
        """Áthelyezés a „hova” (0-tól, a régi számozás szerinti) oldal elé; utána a mozgatott első oldal látszik."""
        maradek = [i for i in range(len(self.doc)) if i not in oldalak]
        uj_hely = len([i for i in maradek if i < hova])
        if self.oldal_mod.get() == "tartomany":
            self.tart.set(tartomany_szoveg(range(uj_hely, uj_hely + len(oldalak))))
        self._szerkeszt("Áthelyezés", lambda a: PM.mozgat(a, oldalak, hova), uj_hely)

    def mozgat_fel(self):
        l = self._oldalak_vagy_hiba("Áthelyezés")
        if l and min(l) > 0:
            self._mozgat(sorted(l), min(l) - 1)

    def mozgat_le(self):
        l = self._oldalak_vagy_hiba("Áthelyezés")
        if l and max(l) < len(self.doc) - 1:
            self._mozgat(sorted(l), max(l) + 2)

    def mozgat_ide(self):
        l = self._oldalak_vagy_hiba("Áthelyezés")
        if not l:
            return
        try:
            hova = int(_szam(self.hova_v.get(), "Cél oldal", 1, len(self.doc) + 1, egesz=True)) - 1
        except ValueError as e:
            return self._hiba("Áthelyezés", e)
        self._mozgat(sorted(l), hova)

    def duplikal(self):
        l = self._oldalak_vagy_hiba("Másolat")
        if l:
            self._szerkeszt("Másolat", lambda a: PM.duplikal(a, l), self.oldal + 1)

    def megfordit(self):
        if self.doc:
            self._szerkeszt("Fordított sorrend", PM.megfordit, 0)

    def kinyer(self):
        l = self._oldalak_vagy_hiba("Kinyerés")
        if not l:
            return
        f = self._kerdez_ut("_kivonat", "Kinyerés")
        if not f:
            return
        adat = PM.bajtok(self.doc)

        def munka():
            uj = PM.atrendez(adat, l)
            self._ir(f, uj)
            return len(l)
        self._hatter("Kinyerés", munka, lambda n: self._kesz_fajl("Kinyerés", f, f"{n} oldal mentve:"))

    def oldal_torol(self):
        l = self._oldalak_vagy_hiba("Törlés")
        if not l:
            return
        if len(l) >= len(self.doc):
            messagebox.showwarning("Törlés", "Minden oldalt nem lehet törölni.", parent=self)
            return
        if not messagebox.askyesno("Törlés", f"{len(l)} oldal törlése a megnyitott dokumentumból?\n"
                                   "(Visszavonható; a fájl csak „Mentés másként” után változik.)", parent=self):
            return
        self._pillanatkep("Törlés")
        PM.torol(self.doc, l)
        self.oldal = min(self.oldal, len(self.doc) - 1)
        self.tart.set("")
        self.kiemel = []
        self._modosit()

    def ures_oldal(self):
        if not self.doc:
            return
        hely = self.oldal + (1 if self.ures_hely.get() == "utana" else 0)
        self._szerkeszt("Üres oldal", lambda a: PM.ures_oldal(a, hely), hely)

    def beszur(self):
        if not self.doc:
            return
        g = filedialog.askopenfilename(parent=self, title="A beszúrandó PDF", filetypes=[("PDF", "*.pdf")])
        if not g:
            return
        jelszo = None
        if PM.titkositott(g):
            jelszo = simpledialog.askstring("Jelszóval védett PDF", "A beszúrandó fájl jelszava:", show="•", parent=self)
            if jelszo is None:
                return
        hely = self.oldal + (1 if self.ures_hely.get() == "utana" else 0)
        self._szerkeszt("Beszúrás", lambda a: PM.beszur(a, g, hely, jelszo=jelszo), hely)

    def osszefuz(self):
        if PM is None:
            return
        fajlok = filedialog.askopenfilenames(parent=self, title="Az összefűzendő PDF-ek", filetypes=[("PDF", "*.pdf")])
        if not fajlok:
            return
        fajlok = sorted(fajlok, key=lambda x: os.path.basename(x).lower())
        f = filedialog.asksaveasfilename(parent=self, defaultextension=".pdf", filetypes=[("PDF", "*.pdf")],
                                         initialfile="osszefuzott.pdf", initialdir=os.path.dirname(fajlok[0]))
        if not f:
            return
        if os.path.normcase(os.path.abspath(f)) in {os.path.normcase(os.path.abspath(x)) for x in fajlok}:
            messagebox.showwarning("Összefűzés", "Más néven mentsd, a bemenő fájlok maradjanak meg.", parent=self)
            return
        self._hatter("Összefűzés", lambda: osszefuz(fajlok, f), lambda n: self._kesz_fajl(
            "Összefűzés", f, f"{len(fajlok)} fájl, {n} oldal (fájlnév szerinti sorrendben):"))

    def feloszt(self):
        if not self.doc:
            return
        n = len(self.doc)
        try:
            mod = self.feloszt_mod.get()
            if mod == "egyenkent":
                cs = PM.csoportok_n(n, 1)
            elif mod == "n":
                cs = PM.csoportok_n(n, int(_szam(self.feloszt_n.get(), "Oldalszám", 1, n, egesz=True)))
            else:
                cs = csoportok_szovegbol(self.feloszt_reszek.get(), n)
        except ValueError as e:
            return self._hiba("Felosztás", e)
        d = filedialog.askdirectory(parent=self, title="A részek mappája", initialdir=os.path.dirname(self.ut))
        if not d:
            return
        alap = os.path.splitext(os.path.basename(self.ut))[0]
        meglevo = [os.path.join(d, f"{alap}_{k:03d}.pdf") for k in range(1, len(cs) + 1)]
        if any(os.path.exists(x) for x in meglevo) and not messagebox.askyesno(
                "Felosztás", "A mappában már vannak azonos nevű részek. Felülírjam őket?", parent=self):
            return
        if os.path.normcase(os.path.abspath(self.ut)) in {os.path.normcase(os.path.abspath(x)) for x in meglevo}:
            return self._hiba("Felosztás", "A részek neve egyezne az eredetivel; válassz másik mappát.")
        adat = PM.bajtok(self.doc)
        self._hatter("Felosztás", lambda: PM.feloszt(adat, d, cs, alap), lambda l: (
            self._allapotsor(f"Felosztás: {len(l)} fájl – {d}", "HOk.TLabel"),
            messagebox.showinfo("Felosztás", f"{len(l)} fájl mentve:\n{d}", parent=self)))

    def vag(self):
        l = self._oldalak_vagy_hiba("Vágás")
        if not l:
            return
        try:
            m = {k: _szam(v.get() or 0, k, 0, 2000) for k, v in self.vag_v.items()}
        except ValueError as e:
            return self._hiba("Vágás", e)
        if not any(m.values()):
            return self._hiba("Vágás", "Adj meg legalább egy margót.")
        self._szerkeszt("Vágás", lambda a: PM.vag(a, l, m["bal"], m["fent"], m["jobb"], m["lent"]))

    def atmeretez(self):
        l = self._oldalak_vagy_hiba("Lapméret")
        if l:
            cel = PM.LAPMERETEK[self.atmeret_v.get()]
            self._szerkeszt("Átméretezés", lambda a: PM.atmeretez(a, l, cel))

    def tobb_oldal(self):
        if self.doc:
            n, lap = int(self.nup_v.get()), PM.LAPMERETEK[self.nup_lap.get()]
            self._szerkeszt(f"{n} oldal egy lapra", lambda a: PM.tobb_oldal_egy_lapra(a, n, lap), 0)

    # ------------------------------------------------------------------ átalakítás
    def kepekbol_pdf(self):
        if PM is None:
            return
        fajlok = filedialog.askopenfilenames(parent=self, title="A képek", filetypes=[
            ("Képek", "*.jpg *.jpeg *.png *.tif *.tiff *.bmp *.gif"), ("Minden fájl", "*.*")])
        if not fajlok:
            return
        fajlok = sorted(fajlok, key=lambda x: os.path.basename(x).lower())
        try:
            margo = _szam(self.kpdf_margo.get(), "Margó", 0, 100)
        except ValueError as e:
            return self._hiba("Képekből PDF", e)
        meret = None if self.kpdf_meret.get() == "a kép mérete" else PM.LAPMERETEK[self.kpdf_meret.get()]
        f = filedialog.asksaveasfilename(parent=self, defaultextension=".pdf", filetypes=[("PDF", "*.pdf")],
                                         initialfile=os.path.splitext(os.path.basename(fajlok[0]))[0] + ".pdf",
                                         initialdir=os.path.dirname(fajlok[0]))
        if not f:
            return

        def munka():
            adat = PM.kepekbol_pdf(fajlok, meret, margo)
            self._ir(f, adat)
            return PM.oldalszam(adat)
        self._hatter("Képekből PDF", munka, lambda n: self._kesz_fajl("Képekből PDF", f, f"{len(fajlok)} kép, {n} oldal:"))

    def png(self):
        l = self._oldalak_vagy_hiba("Képként")
        if not l:
            return
        d = filedialog.askdirectory(parent=self, title="A képek mappája", initialdir=os.path.dirname(self.ut))
        if not d:
            return
        try:
            dpi = int(_szam(self.png_dpi.get() or 200, "Felbontás", 30, 1200, egesz=True))
        except (ValueError, tk.TclError) as e:
            return self._hiba("Képként", e)
        fmt = self.kep_formatum.get()
        alap = os.path.splitext(os.path.basename(self.ut))[0]
        adat = PM.bajtok(self.doc)
        self._hatter("Képként", lambda: PM.kepekbe(adat, d, dpi, fmt, l, alap, self._jelzo("Képként")),
                     lambda k: (self._allapotsor(f"{len(k)} kép mentve ({dpi} dpi): {d}", "HOk.TLabel"),
                                messagebox.showinfo("Képként", f"{len(k)} kép mentve ({dpi} dpi):\n{d}", parent=self)))

    def szurkearnyalatos(self):
        l = self._oldalak_vagy_hiba("Szürkeárnyalatos")
        if not l:
            return
        try:
            dpi = int(_szam(self.szurke_dpi.get(), "Felbontás", 50, 600, egesz=True))
        except ValueError as e:
            return self._hiba("Szürkeárnyalatos", e)
        if not messagebox.askyesno("Szürkeárnyalatos", f"{len(l)} oldal szürke képpé alakul ({dpi} dpi): a szöveg "
                                   "utána nem kereshető és nem másolható. Folytatod? (Visszavonható.)", parent=self):
            return
        jel = self._jelzo("Szürkeárnyalatos")
        self._szerkeszt("Szürkeárnyalatos", lambda a: PM.szurkearnyalatos(a, dpi, l, jel))

    # ------------------------------------------------------------------ tartalom
    def szoveg_elhelyez(self):
        l = self._oldalak_vagy_hiba("Szöveg elhelyezése")
        if not l:
            return
        szoveg = self.szov_szoveg.get("1.0", "end-1c").strip("\n")
        if not szoveg.strip():
            return self._hiba("Szöveg elhelyezése", "Írd be az elhelyezendő szöveget.")
        try:
            hely, margo = self.szov_hely()
            meret = _szam(self.szov_meret.get(), "Betűméret", 2, 500)
            atl = _szam(self.szov_atl.get() or 0, "Átlátszóság", 0, 95) / 100
            forg = _szam(self.szov_forg.get() or 0, "Forgatás", -360, 360)
            szin = PM.szin_ertek(self.szov_szin.get())
        except (ValueError, PM.Hiba) as e:
            return self._hiba("Szöveg elhelyezése", e)
        self._szerkeszt("Szöveg elhelyezése", lambda a: PM.szoveg_elhelyez(a, szoveg, l, hely, meret, szin, atl, forg, margo))

    def _stamp_valaszt(self):
        f = filedialog.askopenfilename(parent=self, title="Az elhelyezendő kép (aláírás, bélyegző)", filetypes=[
            ("Képek", "*.png *.jpg *.jpeg *.tif *.tiff *.bmp *.gif"), ("Minden fájl", "*.*")])
        if f:
            self.stamp_kep = f
            self.stamp_cimke.config(text=os.path.basename(f))

    def kep_elhelyez(self):
        l = self._oldalak_vagy_hiba("Kép elhelyezése")
        if not l:
            return
        if not self.stamp_kep:
            self._stamp_valaszt()
            if not self.stamp_kep:
                return
        try:
            hely, margo = self.kep_hely()
            szel = _szam(self.kep_szel.get(), "Szélesség", 1, 2000)
            atl = _szam(self.kep_atl.get() or 0, "Átlátszóság", 0, 95) / 100
        except ValueError as e:
            return self._hiba("Kép elhelyezése", e)
        kep = self.stamp_kep
        self._szerkeszt("Kép elhelyezése", lambda a: PM.kep_elhelyez(a, kep, l, hely, szel, atl, margo))

    def oldalszamoz(self):
        l = self._oldalak_vagy_hiba("Oldalszámozás")
        if not l:
            return
        try:
            hely, margo = self.szam_hely()
            kezdo = int(_szam(self.szam_kezdo.get(), "Kezdőszám", 0, 100000, egesz=True))
            meret = _szam(self.szam_meret.get(), "Betűméret", 2, 200)
        except ValueError as e:
            return self._hiba("Oldalszámozás", e)
        fmt = self.szam_formatum.get().strip() or "{n}"
        self._szerkeszt("Oldalszámozás", lambda a: PM.oldalszamoz(a, fmt, hely, kezdo, meret, l, margo))

    def fejlec_lablec(self):
        l = self._oldalak_vagy_hiba("Fej- és lábléc")
        if not l:
            return
        try:
            meret = _szam(self.fl_meret.get(), "Betűméret", 2, 200)
            margo = _szam(self.fl_margo.get(), "Szélektől", 0, 500)
        except ValueError as e:
            return self._hiba("Fej- és lábléc", e)
        fej, lab = self.fej_v.get(), self.lab_v.get()
        if not fej.strip() and not lab.strip():
            return self._hiba("Fej- és lábléc", "Írj be fejlécet vagy láblécet.")
        igaz = {"balra": "bal", "középre": "kozep", "jobbra": "jobb"}[self.fl_igaz.get()]
        self._szerkeszt("Fej- és lábléc", lambda a: PM.fejlec_lablec(a, fej, lab, igaz, meret, l, margo))

    def _mezok_beolvas(self):
        self.mezok.delete(*self.mezok.get_children())
        self._urlap_ertekek, self._urlap_mezok = {}, {}
        if not self.doc:
            self.urlap_info.config(text="Nincs megnyitott dokumentum.")
            return
        try:
            mezok = PM.urlap_mezok(PM.bajtok(self.doc))
        except Exception as e:
            self.urlap_info.config(text=f"Az űrlap nem olvasható: {e}")
            return
        for i, m in enumerate(mezok):
            self._urlap_mezok[str(i)] = m
            self.mezok.insert("", "end", iid=str(i), values=(m["nev"], m["tipus"], m["ertek"]))
        self.urlap_info.config(text=f"{len(mezok)} mező. Válassz egy mezőt, írd be az értékét, majd „Beállít”."
                               if mezok else "A dokumentumban nincs kitölthető űrlapmező.")

    def _mezo_valaszt(self):
        s = self.mezok.selection()
        if not s:
            return
        m = self._urlap_mezok[s[0]]
        lehet = [x.lstrip("/") for x in m["lehetosegek"]]
        self.mezo_cb.configure(values=(lehet + ["Off"]) if m["tipus"] == "jelölő" else lehet)
        self.mezo_ertek.set(self._urlap_ertekek.get(m["nev"], m["ertek"].lstrip("/") if m["tipus"] == "jelölő" else m["ertek"]))

    def _mezo_beallit(self):
        s = self.mezok.selection()
        if not s:
            return
        m = self._urlap_mezok[s[0]]
        self._urlap_ertekek[m["nev"]] = self.mezo_ertek.get()
        self.mezok.item(s[0], values=(m["nev"], m["tipus"], self.mezo_ertek.get() + "  ✎"))

    def urlap_kitolt(self):
        if not self.doc:
            return
        if not self._urlap_ertekek and not self.urlap_lapit.get():
            return self._hiba("Űrlap", "Nincs megváltoztatott mező.")
        ertekek, lapit = dict(self._urlap_ertekek), self.urlap_lapit.get()

        def kesz():
            self._mezok_beolvas()
        self._szerkeszt("Űrlap kitöltése", lambda a: PM.urlap_kitolt(a, ertekek, lapit))
        self.after(50, lambda: self._var_utana(kesz))

    def _var_utana(self, fn):
        if self._fut:
            self.after(100, lambda: self._var_utana(fn))
        else:
            fn()

    def lapit(self):
        if not self.doc:
            return

        def munka(a):
            uj, db = PM.megjegyzesek_lapitasa(a)
            return uj, f" ({db} elem)"
        self._szerkeszt("Lapítás", munka)

    def _kt_hozzaad(self):
        l = self._oldalak_vagy_hiba("Kitakarás")
        if not l:
            return
        try:
            x, y, sz, m = (_szam(self.kt_v[k].get(), n, 0, 5000) for k, n in
                           (("x", "x"), ("y", "y"), ("sz", "Szélesség"), ("m", "Magasság")))
            if sz <= 0 or m <= 0:
                raise ValueError("A szélesség és a magasság pozitív legyen.")
        except ValueError as e:
            return self._hiba("Kitakarás", e)
        for o in l:
            self._kt_teruletek.append((o, x, y, sz, m))
            self.kt_lista.insert("", "end", values=(o + 1, f"x {x:.1f}, y {y:.1f}, {sz:.1f} × {m:.1f}"))
        self._rajzol_oldal()

    def _kt_torol(self):
        self._kt_teruletek = []
        self.kt_lista.delete(*self.kt_lista.get_children())
        self._rajzol_oldal()

    def kitakar(self):
        if not self.doc:
            return
        if not self._kt_teruletek:
            return self._hiba("Kitakarás", "Előbb adj hozzá legalább egy területet.")
        raszter = self.kt_raszter.get()
        if not raszter and not messagebox.askyesno(
                "Kitakarás", "Képpé alakítás nélkül csak fekete téglalap kerül a tartalom fölé: az alatta lévő szöveg a "
                "fájlban MEGMARAD, kijelölhető és kimásolható.\n\nÍgy is folytatod?", icon="warning", parent=self):
            return
        ter, jel = list(self._kt_teruletek), self._jelzo("Kitakarás")
        self._kt_torol()
        self._szerkeszt("Kitakarás", lambda a: PM.kitakar(a, ter, raszter, 200, jel))

    # ------------------------------------------------------------------ védelem
    def titkosit(self):
        if not self.doc:
            return
        j1, j2, tul = self.jelszo1.get(), self.jelszo2.get(), self.jelszo_tul.get()
        if j1 != j2:
            return self._hiba("Védelem", "A két jelszó nem egyezik.")
        jog = {k: v.get() for k, v in self.jog_v.items()}
        if not j1 and not tul and all(jog.values()):
            return self._hiba("Védelem", "Adj meg jelszót, vagy tilts le legalább egy jogot.")
        if j1 and len(j1) < 6 and not messagebox.askyesno("Védelem", "A jelszó 6 karakternél rövidebb, könnyen "
                                                          "kitalálható. Így is használod?", parent=self):
            return
        f = self._kerdez_ut("_vedett", "Védett másolat")
        if not f:
            return
        adat = PM.bajtok(self.doc)
        for v in (self.jelszo1, self.jelszo2, self.jelszo_tul):
            v.set("")                                   # a jelszó nem marad a felületen

        def munka():
            self._ir(f, PM.titkosit(adat, j1, tul or None, **jog))
        self._hatter("Védelem", munka, lambda _: (
            self._allapotsor(f"Védett másolat mentve: {f}", "HOk.TLabel"),
            messagebox.showinfo("Védelem", f"A jelszóval védett másolat elkészült:\n{f}\n\nA megnyitott dokumentum "
                                "védelem nélküli maradt.", parent=self)))

    def feloldas(self):
        if PM is None:
            return
        g = filedialog.askopenfilename(parent=self, title="A jelszóval védett PDF", filetypes=[("PDF", "*.pdf")])
        if not g:
            return
        if not PM.titkositott(g):
            return self._hiba("Védelem", "Ez a PDF nincs jelszóval védve.")
        j = simpledialog.askstring("Védelem feloldása", "A fájl jelszava (megnyitó vagy tulajdonosi):", show="•", parent=self)
        if j is None:
            return
        try:
            adat = PM.jelszo_eltavolit(g, j)
        except PM.JelszoHiba:
            return self._hiba("Védelem", "Hibás jelszó.")
        except Exception as e:
            return self._hiba("Védelem", e)
        alap = os.path.splitext(os.path.basename(g))[0]
        f = filedialog.asksaveasfilename(parent=self, defaultextension=".pdf", filetypes=[("PDF", "*.pdf")],
                                         initialfile=alap + "_feloldott.pdf", initialdir=os.path.dirname(g))
        if not f:
            return
        if os.path.normcase(os.path.abspath(f)) == os.path.normcase(os.path.abspath(g)):
            return self._hiba("Védelem", "Más néven mentsd, az eredeti maradjon meg.")
        self._ir(f, adat)
        self._kesz_fajl("Védelem feloldása", f, "A védelem nélküli másolat elkészült:")

    # ------------------------------------------------------------------ tömörítés
    def tomorites(self):
        if not self.doc:
            return
        if self.modosult:
            messagebox.showinfo("Tömörítés", "Előbb mentsd a módosításokat („Mentés másként”).", parent=self)
            return
        szoveg = self.cel_meret.get().strip().replace(",", ".")
        try:
            cel = float(szoveg) * (1048576 if self.cel_egyseg.get() == "MB" else 1024) if szoveg else None
            if cel is not None and cel <= 0:
                raise ValueError
        except ValueError:
            messagebox.showwarning("Tömörítés", "A kívánt méret egy pozitív szám legyen (pl. 2 vagy 1,5).", parent=self)
            return
        be, eredeti = self.ut, os.path.getsize(self.ut)
        if cel is not None and cel >= eredeti:
            messagebox.showinfo("Tömörítés", f"A fájl már most is kisebb ({meret_szoveg(eredeti)}), mint a kívánt méret.",
                                parent=self)
            return
        if PM.titkositott(be):
            messagebox.showinfo("Tömörítés", "A fájl jelszóval védett: előbb mentsd másként (védelem nélkül), "
                                "és azt tömörítsd.", parent=self)
            return
        self.g_tom.state(["disabled"])
        self.tom_info.config(text="Veszteségmentes tömörítés…", style="CardMuted.TLabel")

        def jelez(t):
            self._q.put(lambda: self.tom_info.config(text=t, style="CardMuted.TLabel"))

        def munka():
            try:
                adat = tomoritett(be)
                if cel is None or len(adat) <= cel:
                    self._q.put(lambda: self._tom_kesz(adat, None, None, cel, eredeti))
                    return
                kepek = kep_elemzes(be)
                if not kepek:
                    self._q.put(lambda: self._tom_kesz(adat, None, kepek, cel, eredeti, elerheto=False))
                    return
                legjobb = (adat, None)
                for n, l in enumerate(LEPCSOK, 1):
                    jelez(f"A cél veszteségmentesen nem érhető el ({meret_szoveg(len(adat))}). "
                          f"Veszteséges lépcső {n}/{len(LEPCSOK)}: {l[0]} dpi, {l[1]}% …")
                    b = tomoritett(be, l)
                    if len(b) < len(legjobb[0]):
                        legjobb = (b, l)
                    if len(b) <= cel:
                        self._q.put(lambda b=b, l=l: self._tom_kesz(b, l, kepek, cel, eredeti))
                        return
                self._q.put(lambda: self._tom_kesz(legjobb[0], legjobb[1], kepek, cel, eredeti, elerheto=False))
            except Exception as e:
                self._q.put(lambda e=e: (self.g_tom.state(["!disabled"]),
                                         self.tom_info.config(text=f"Nem sikerült: {hibauzenet.szoveg(e)}", style="Hiba.TLabel")))
        threading.Thread(target=munka, daemon=True).start()

    def _tom_kesz(self, adat, lepcso, kepek, cel, eredeti, elerheto=True):
        """A tömörítés eredménye: veszteség esetén kérdés, majd mentés."""
        self.g_tom.state(["!disabled"])
        uj = len(adat)
        cel_sz = meret_szoveg(cel) if cel else ""
        if lepcso is None and not elerheto:
            if not messagebox.askyesno("Tömörítés", f"A kívánt {cel_sz} nem érhető el: a fájlban nincs raszterkép, "
                                       f"veszteségmentesen legfeljebb {meret_szoveg(uj)} lesz (most {meret_szoveg(eredeti)}).\n\n"
                                       "Mentsem így?", parent=self):
                self.tom_info.config(text="A tömörítés megszakítva.", style="CardMuted.TLabel")
                return
        elif lepcso is not None:
            fej = (f"A kívánt {cel_sz} csak VESZTESÉGES tömörítéssel érhető el.\n"
                   f"Eredmény: {meret_szoveg(eredeti)} → {meret_szoveg(uj)}.\n\n" if elerheto else
                   f"A kívánt {cel_sz} még a legerősebb tömörítéssel sem érhető el.\n"
                   f"A legkisebb elérhető méret: {meret_szoveg(uj)} (most {meret_szoveg(eredeti)}).\n\n")
            if not messagebox.askyesno("Veszteséges tömörítés", fej + "Ami elvész:\n" + veszteseg_leiras(kepek, lepcso) +
                                       "\n\nÍgy is tömörítsem?", icon="warning", parent=self):
                self.tom_info.config(text="A veszteséges tömörítés elutasítva – a fájl nem változott.", style="CardMuted.TLabel")
                return
        f = filedialog.asksaveasfilename(parent=self, defaultextension=".pdf", filetypes=[("PDF", "*.pdf")],
                                         initialfile=os.path.splitext(os.path.basename(self.ut))[0] + "_tomoritett.pdf",
                                         initialdir=os.path.dirname(self.ut))
        if not f:
            return
        if os.path.normcase(os.path.abspath(f)) == os.path.normcase(os.path.abspath(self.ut)):
            messagebox.showwarning("Tömörítés", "Más néven mentsd, az eredeti maradjon meg.", parent=self)
            return
        with open(f, "wb") as g:
            g.write(adat)
        mod = "veszteségmentes" if lepcso is None else f"veszteséges ({lepcso[0]} dpi, {lepcso[1]}%)"
        self.tom_info.config(text=f"{meret_szoveg(eredeti)} → {meret_szoveg(uj)}  ({(1 - uj / eredeti) * 100:.0f}% "
                                  f"megtakarítás, {mod})\n{f}", style="Ok.TLabel")

    # ------------------------------------------------------------------ adatok
    def _adatok(self):
        t = self.adat_t
        t.delete("1.0", "end")
        if not self.doc:
            return
        m = PM.metaadat(self.doc)
        try:
            meret = meret_szoveg(os.path.getsize(self.ut))
        except OSError:
            meret = "?"
        t.insert("end", f"Fájl: {self.ut}\nMéret: {meret}" + (" (a mentett fájlé)" if self.modosult else "") +
                 f"\nOldalak: {len(self.doc)}\n")
        for k, cim in (("Title", "Cím"), ("Author", "Szerző"), ("Subject", "Tárgy"), ("Keywords", "Kulcsszavak"),
                       ("Creator", "Létrehozó"), ("Producer", "Előállító"), ("CreationDate", "Létrehozva"),
                       ("ModDate", "Módosítva")):
            if m.get(k):
                t.insert("end", f"{cim}: {m[k]}\n")
        try:
            kepek = kep_elemzes(self.doc)
        except Exception:
            kepek = {}
        if kepek:
            szoveg = (f"Képek: {len(kepek)} db, felbontás {min(e['dpi'] for e in kepek.values()):.0f}–"
                      f"{max(e['dpi'] for e in kepek.values()):.0f} dpi")
        else:
            szoveg = "Képek: nincs raszterkép (vektoros rajz) – csak veszteségmentesen tömöríthető."
        self.kep_info.config(text=szoveg)
        t.insert("end", szoveg + "\n")
        t.insert("end", "\nLapméretek:\n")
        for n in range(min(len(self.doc), 200)):
            w, h, nev = lapmeret(*PM.lap_meret(self.doc, n))
            t.insert("end", f"  {n + 1:>3}. oldal: {w:6.0f} × {h:4.0f} mm  {nev}\n")

    def _meta_frissit(self):
        if not self.doc:
            return
        try:
            m = PM.metaadat_olvas(PM.bajtok(self.doc))
        except Exception:
            m = {}
        for k, v in self.meta_v.items():
            v.set(m.get(k, ""))

    def metaadat_ment(self):
        if not self.doc:
            return
        adatok = {k: v.get() for k, v in self.meta_v.items()}
        self._szerkeszt("Metaadatok", lambda a: PM.metaadat_beallit(a, adatok))
        self.after(50, lambda: self._var_utana(self._meta_frissit))

    def metaadat_torol(self):
        if not self.doc:
            return
        if not messagebox.askyesno("Metaadatok", "Minden metaadat (cím, szerző, tárgy, kulcsszavak, létrehozó program, "
                                   "dátumok) törlődjön?", parent=self):
            return
        self._szerkeszt("Metaadatok törlése", PM.metaadat_torol)
        self.after(50, lambda: self._var_utana(self._meta_frissit))

    def osszehasonlit(self):
        if not self.doc:
            return
        g = filedialog.askopenfilename(parent=self, title="Az összevetendő PDF", filetypes=[("PDF", "*.pdf")],
                                       initialdir=os.path.dirname(self.ut))
        if not g:
            return
        adat = PM.bajtok(self.doc)

        def kesz(e):
            na, nb, elt = e
            self.elt.delete(*self.elt.get_children())
            self._elteresek = elt
            for i, (o, leiras) in enumerate(elt):
                self.elt.insert("", "end", iid=str(i), values=(o + 1, leiras))
            sz = (f"{len(elt)} eltérő oldal" if elt else "A két dokumentum szövege oldalanként azonos")
            self.elt_info.config(text=f"{sz} (megnyitott: {na} oldal, {os.path.basename(g)}: {nb} oldal).")
            self._allapotsor("Összehasonlítás: kész.")
        self._hatter("Összehasonlítás", lambda: PM.osszehasonlit(adat, g), kesz)

    def _elteresre(self):
        s = self.elt.selection()
        if s and self.doc:
            o = self._elteresek[int(s[0])][0]
            if o < len(self.doc):
                self.ugras(o)

    def javit(self):
        if self.doc:
            self._szerkeszt("Javítás", PM.javit)
