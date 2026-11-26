# -*- coding: utf-8 -*-
# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""„e-közmű SHP → DXF” rész – az átalakítás az alkalmazáson BELÜL fut (ekozmu.py: a beépített átalakító motor,
alapbeállítással a mintarajzzal elemre egyező kimenettel; a szabályok és a sablon a kozmu_szabalyok mappából).
Beállítások a felületen (feliratok, réteg-átnevezés, jelmagyarázat, övezetek, kapcsolt adatok, a hírközlés
szolgáltatónként külön rétegen), plusz: kötegelt átalakítás, színezett előnézet, kereshető rétegtábla, kiemelt jelentés,
„csak hírközlés” és szolgáltatónkénti DXF-kivonat."""
import collections, os, queue, re, threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import ekozmu
import tema as TM

Z = TM.SZ
KOZMU = {"EL": ("Villamos energia", "#e53935"), "HI": ("Hírközlés", "#8e24aa"), "VI": ("Ivóvíz", "#1e88e5"),
         "VE": ("Víz- és csatornaelvezetés", "#8d6e63"), "SZ": ("Szénhidrogén (gáz)", "#f9a825"),
         "TH": ("Távhő", "#fb8c00"), "": ("Egyéb", "#9e9e9e")}
_KOD = re.compile(r"^[A-Z]{2}\d+$")


# a felületen állítható motorbeállítások: kulcs, felirat, alapérték (a hírközlés szolgáltatónként – a kérés szerint – be)
BEALLITASOK = [("hi_szolgaltatonkent", "Hírközlés szolgáltatónként külön rétegen (minden elem)", True),
               ("felirat_hossz", "Felirat: hossz", True), ("felirat_adat_neve", "Felirat: adat neve", True),
               ("felirat_tulajdonos", "Felirat: tulajdonos", True), ("felirat_üzemeltető", "Felirat: üzemeltető", True),
               ("felirat_anyag", "Felirat: anyag", True),
               ("felirat_magasság", "Felirat: magasság", True),
               ("reteg_atnevezes", "Réteg-átnevezés (fólianevek)", False),
               ("jelmagyarazat", "Jelmagyarázat", False),
               ("biztonsagi_ovezet_kihagyasa", "Övezetek kihagyása", False),
               ("adatok_xdata", "Kapcsolt adatok (XDATA)", True)]


def reteg_bontas(nev):
    """Rétegnév → (szolgáltató-előtag, közműkód pl. 'HI1', felirat-e)."""
    t = nev.split("_")
    if t and _KOD.match(t[0]):
        return "", t[0], nev.endswith("_felirat")
    if len(t) > 1 and _KOD.match(t[1]):
        return t[0], t[1], nev.endswith("_felirat")
    return "", "", nev.endswith("_felirat")


def kimenet_nev(bemenet, mappa=None):
    b = os.path.normpath(bemenet)
    alap = os.path.splitext(os.path.basename(b))[0] if os.path.isfile(b) else os.path.basename(b)
    return os.path.join(mappa or os.path.dirname(b), alap + "_kozmu.dxf")


def atalakit(bemenet, kimenet, beall=None, haladas=None):
    """Egy e-közmű csomag (zip vagy mappa) átalakítása a beépített motorral. Vissza: {ok, dxf, jelentes, uzenet}."""
    os.makedirs(os.path.dirname(os.path.abspath(kimenet)), exist_ok=True)
    try:
        ekozmu.konvertal(os.path.abspath(bemenet), os.path.abspath(kimenet), beall or {}, naplo=lambda s: None,
                         haladas=haladas)
        hiba = ""
    except Exception as e:
        hiba = str(e) or type(e).__name__
    jf = os.path.splitext(os.path.abspath(kimenet))[0] + "_jelentes.txt"
    jel = ""
    for kod in ("utf-8-sig", "cp1250"):
        try:
            with open(jf, encoding=kod) as f:
                jel = f.read()
            break
        except (OSError, UnicodeDecodeError):
            continue
    return {"ok": not hiba and os.path.isfile(kimenet), "dxf": os.path.abspath(kimenet), "jelentes": "" if hiba else jel,
            "jelentes_fajl": jf if jel and not hiba else None, "uzenet": hiba}


def jelentes_osszegzes(jel):
    """A jelentés fejlécéből: (rétegek, elemek, ellenőrzés OK-e, ismeretlen kódok száma)."""
    m = re.search(r"rétegek:\s*(\d+),\s*DXF elemek:\s*(\d+)", jel)
    ism = re.search(r"ISMERETLEN kódok.*?\n((?:  .*\n?)*)", jel)
    return (int(m.group(1)) if m else None, int(m.group(2)) if m else None,
            "Ellenőrzés (shape elem = DXF elem rétegenként): OK" in jel,
            len(ism.group(1).strip().splitlines()) if ism and ism.group(1).strip() else 0)


def dxf_beolvas(ut):
    import ezdxf
    return ezdxf.readfile(ut)


def retegstat(doc):
    """[(réteg, szolgáltató, közműkód, felirat, elemszám)]"""
    c = collections.Counter(e.dxf.layer for e in doc.modelspace())
    return sorted(((n, *reteg_bontas(n), db) for n, db in c.items()), key=lambda x: (x[2], x[1], x[0]))


def geometria(doc, max_elem=80000):
    """Előnézethez: [(közmű 2 betű, [(x, y)…] vagy (x, y) pont)] – feliratok nélkül."""
    ki = []
    for e in doc.modelspace():
        if len(ki) >= max_elem:
            break
        sz, kod, fel = reteg_bontas(e.dxf.layer)
        if fel:
            continue
        t = e.dxftype()
        try:
            if t == "LWPOLYLINE":
                p = [(q[0], q[1]) for q in e.get_points("xy")]
                if e.closed and p:
                    p.append(p[0])
                ki.append((kod[:2], p))
            elif t == "INSERT":
                ki.append((kod[:2], (e.dxf.insert.x, e.dxf.insert.y)))
        except Exception:
            continue
    return ki


def kivonat(forras, cel, feltetel):
    """A forrás DXF-ből csak a feltételnek megfelelő rétegek elemei maradnak (a nem használt rétegek törlődnek)."""
    doc = dxf_beolvas(forras)
    msp = doc.modelspace()
    torol = [e for e in msp if not feltetel(e.dxf.layer)]
    for e in torol:
        msp.delete_entity(e)
    hasznalt = {e.dxf.layer for e in msp}
    for l in list(doc.layers):
        if l.dxf.name not in hasznalt and l.dxf.name not in ("0", "Defpoints"):
            try:
                doc.layers.remove(l.dxf.name)
            except Exception:
                pass
    import sablonok as SB
    SB.dxf_semleges(doc)
    doc.saveas(cel)
    return len(hasznalt), sum(1 for _ in msp)


def kivonatok(forras, hirkozles=True, szolgaltatonkent=False):
    """Vissza: [(fájl, rétegek, elemek)]."""
    alap = os.path.splitext(forras)[0]
    ki = []
    if hirkozles:
        cel = alap + "_HI.dxf"
        ki.append((cel, *kivonat(forras, cel, lambda n: reteg_bontas(n)[1].startswith("HI"))))
    if szolgaltatonkent:
        doc = dxf_beolvas(forras)
        szolg = sorted({reteg_bontas(e.dxf.layer)[0] for e in doc.modelspace()} - {""})
        del doc
        for s in szolg:
            cel = f"{alap}_HI_{re.sub(r'[^0-9A-Za-zÁÉÍÓÖŐÚÜŰáéíóöőúüű_-]', '', s)}.dxf"
            ki.append((cel, *kivonat(forras, cel, lambda n, s=s: reteg_bontas(n)[0] == s)))
    return ki


class KozmuLap(ttk.Frame):
    def __init__(self, szulo, app=None, adatmappa=None):
        super().__init__(szulo, padding=(0, 0, 0, 12))
        self.app = app
        self.alapmappa = adatmappa or os.path.dirname(os.path.abspath(__file__))
        cfg = os.path.join(self.alapmappa, "kozmu_szabalyok")
        if not os.path.isdir(cfg):                     # telepített programban a program mappájában
            import sys
            cfg = os.path.join(os.path.dirname(sys.executable) if getattr(sys, "frozen", False)
                               else os.path.dirname(os.path.abspath(__file__)), "kozmu_szabalyok")
        if os.path.isfile(os.path.join(cfg, "szabalyok.json")):
            ekozmu.CONFIG_MAPPA = cfg                  # a szabályok és a sablon az alkalmazás adatmappájából
        mentett = (getattr(app, "allapot", {}) or {}).get("kozmu", {})
        self.beall = {k: tk.BooleanVar(value=bool(mentett.get(k, alap))) for k, _, alap in BEALLITASOK}
        self.tetelek = []                # {"be", "ki", "allapot", "eredmeny"}
        self.geo, self.stat, self.nezet, self.aktiv = [], [], None, None
        self.dolgozik = False
        self._q = queue.Queue()          # háttérszál → fő szál (a tkinter nem szálbiztos)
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
        pw = ttk.Panedwindow(self, orient="horizontal")
        pw.pack(fill="both", expand=True)
        bal, jobb = ttk.Frame(pw), ttk.Frame(pw)
        pw.add(bal, weight=2)
        pw.add(jobb, weight=3)

        k = ttk.LabelFrame(bal, text="1. e-közmű csomagok", padding=10, style="Card.TLabelframe")
        k.pack(fill="both", expand=True)
        sav = ttk.Frame(k, style="Card.TFrame")
        sav.pack(fill="x")
        ttk.Button(sav, text="Zip…", command=self.zip_hozzaad).pack(side="left")
        ttk.Button(sav, text="Mappa…", command=self.mappa_hozzaad).pack(side="left", padx=6)
        ttk.Button(sav, text="Eltávolít", command=self.eltavolit).pack(side="left")
        osz = ("nev", "allapot", "reteg", "elem")
        tf = ttk.Frame(k, style="Card.TFrame")
        tf.pack(fill="both", expand=True, pady=(8, 0))
        self.lista = ttk.Treeview(tf, columns=osz, show="headings", height=3, selectmode="browse")
        for c, cim, w, a in (("nev", "Csomag", 150, "w"), ("allapot", "Állapot", 105, "w"), ("reteg", "Réteg", 50, "e"),
                             ("elem", "Elem", 55, "e")):
            self.lista.heading(c, text=cim)
            self.lista.column(c, width=w, minwidth=40, anchor=a, stretch=c == "nev")
        sb = ttk.Scrollbar(tf, command=self.lista.yview)
        self.lista.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.lista.pack(fill="both", expand=True)
        self.lista.bind("<<TreeviewSelect>>", lambda e: self._valaszt())
        TM.ujrarajzolo(self._cimkek)()
        ttk.Label(k, text="Zipet vagy kicsomagolt mappát is elfogad; több csomag egyszerre is átalakítható.",
                  style="CardMuted.TLabel", wraplength=420).pack(fill="x", pady=(6, 0))

        k = ttk.LabelFrame(bal, text="2. Kimenet", padding=10, style="Card.TLabelframe")
        k.pack(fill="x", pady=(12, 0))
        k.columnconfigure(1, weight=1)
        self.ki_mappa = tk.StringVar()
        ttk.Label(k, text="Mappa").grid(row=0, column=0, sticky="w")
        ttk.Entry(k, textvariable=self.ki_mappa).grid(row=0, column=1, sticky="we", padx=6)
        ttk.Button(k, text="…", width=3, padding=(4, 4), command=self._ki_talloz).grid(row=0, column=2)
        ttk.Label(k, text="üresen: a csomag mellé", style="CardMuted.TLabel").grid(row=1, column=1, sticky="w", padx=6)
        self.hi = tk.BooleanVar(value=True)
        self.szolg = tk.BooleanVar(value=False)
        self.megnyit = tk.BooleanVar(value=False)
        ttk.Checkbutton(k, text="„Csak hírközlés” kivonat is (_HI.dxf)", variable=self.hi).grid(row=2, column=0, columnspan=3,
                                                                                               sticky="w", pady=(8, 0))
        ttk.Checkbutton(k, text="Szolgáltatónkénti hírközlési kivonat (_HI_MTA.dxf, _HI_2CON.dxf …)",
                        variable=self.szolg).grid(row=3, column=0, columnspan=3, sticky="w")
        ttk.Checkbutton(k, text="Kész DXF megnyitása CAD-programban", variable=self.megnyit).grid(row=4, column=0, columnspan=3,
                                                                                            sticky="w")
        gs = ttk.Frame(k, style="Card.TFrame")
        gs.grid(row=5, column=0, columnspan=3, sticky="we", pady=(10, 0))
        self.g_konv = ttk.Button(gs, text="Átalakítás", style="Accent.TButton", command=self.konvertal)
        self.g_konv.pack(side="left")
        ttk.Button(gs, text="Szabályok mappája", command=self.szabalyok).pack(side="right")
        self.allapot = tk.StringVar(value="Adj hozzá egy e-közmű csomagot.")
        self.allapot_cimke = ttk.Label(k, textvariable=self.allapot, style="CardMuted.TLabel", wraplength=420)
        self.allapot_cimke.grid(row=6, column=0, columnspan=3, sticky="we", pady=(8, 0))

        k = ttk.LabelFrame(bal, text="3. Beállítások", padding=10, style="Card.TLabelframe")
        k.pack(fill="x", pady=(12, 0))
        k.columnconfigure((0, 1), weight=1, uniform="b")
        for i, (kulcs, felirat, _) in enumerate(BEALLITASOK):
            hely = dict(row=0, column=0, columnspan=2) if i == 0 else dict(row=1 + (i - 1) // 2, column=(i - 1) % 2)
            ttk.Checkbutton(k, text=felirat, variable=self.beall[kulcs], command=self._beall_ment).grid(
                sticky="w", pady=1, **hely)

        k = ttk.LabelFrame(jobb, text="Eredmény", padding=10, style="Card.TLabelframe")
        k.pack(fill="both", expand=True, padx=(12, 0))
        gs = ttk.Frame(k, style="Card.TFrame")
        gs.pack(fill="x")
        self.g_zw = ttk.Button(gs, text="Megnyitás CAD-programban", command=self.cad_megnyit, state="disabled")
        self.g_zw.pack(side="left")
        self.g_mappa = ttk.Button(gs, text="Mappa", command=self.mappa, state="disabled")
        self.g_mappa.pack(side="left", padx=6)
        self.g_kiv = ttk.Button(gs, text="Kivonat most…", command=self.kivonat_most, state="disabled")
        self.g_kiv.pack(side="left")
        self.cim = ttk.Label(gs, style="CardMuted.TLabel")
        self.cim.pack(side="right")
        self.fulek = ttk.Notebook(k)
        self.fulek.pack(fill="both", expand=True, pady=(8, 0))

        f = ttk.Frame(self.fulek, style="Card.TFrame")
        self.fulek.add(f, text="Előnézet")
        self.vaszon = TM.regisztral(tk.Canvas(f, highlightthickness=1), "vaszon")
        self.vaszon.pack(fill="both", expand=True)
        self.vaszon.bind("<Configure>", lambda e: self.rajzol())
        self.vaszon.bind("<MouseWheel>", self._gorget)
        self.vaszon.bind("<ButtonPress-1>", lambda e: setattr(self, "_fog", (e.x, e.y)))
        self.vaszon.bind("<B1-Motion>", self._huz)
        self.vaszon.bind("<Double-1>", lambda e: (setattr(self, "nezet", None), self.rajzol()))
        TM.ujrarajzolo(self.rajzol)
        self.lathato = {k: tk.BooleanVar(value=True) for k in KOZMU}
        jm = ttk.Frame(f, style="Card.TFrame")
        jm.pack(fill="x", pady=(6, 0))
        for kod, (nev, szin) in KOZMU.items():
            sor = ttk.Frame(jm, style="Card.TFrame")
            sor.pack(side="left", padx=(0, 10))
            tk.Canvas(sor, width=12, height=12, highlightthickness=0, bg=szin).pack(side="left", padx=(0, 4))
            ttk.Checkbutton(sor, text=nev, variable=self.lathato[kod], command=self.rajzol).pack(side="left")

        f = ttk.Frame(self.fulek, style="Card.TFrame", padding=(0, 6, 0, 0))
        self.fulek.add(f, text="Rétegek")
        sav = ttk.Frame(f, style="Card.TFrame")
        sav.pack(fill="x", pady=(0, 6))
        ttk.Label(sav, text="Keresés").pack(side="left")
        self.kereses = tk.StringVar()
        self.kereses.trace_add("write", lambda *a: self._retegtabla())
        ttk.Entry(sav, textvariable=self.kereses, width=28).pack(side="left", padx=6)
        self.csak_hi = tk.BooleanVar(value=False)
        ttk.Checkbutton(sav, text="csak hírközlés", variable=self.csak_hi, command=self._retegtabla).pack(side="left")
        self.feliratok = tk.BooleanVar(value=False)
        ttk.Checkbutton(sav, text="feliratrétegek is", variable=self.feliratok, command=self._retegtabla).pack(side="left",
                                                                                                             padx=6)
        self.osszeg = ttk.Label(sav, style="CardMuted.TLabel")
        self.osszeg.pack(side="right")
        osz = ("kozmu", "szolg", "reteg", "db")
        tf = ttk.Frame(f, style="Card.TFrame")
        tf.pack(fill="both", expand=True)
        self.rtabla = ttk.Treeview(tf, columns=osz, show="headings")
        for c, cim, w, a in (("kozmu", "Közmű", 130, "w"), ("szolg", "Szolgáltató", 80, "w"), ("reteg", "Réteg", 420, "w"),
                             ("db", "Elem", 60, "e")):
            self.rtabla.heading(c, text=cim)
            self.rtabla.column(c, width=w, minwidth=40, anchor=a, stretch=c == "reteg")
        sb = ttk.Scrollbar(tf, command=self.rtabla.yview)
        self.rtabla.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.rtabla.pack(fill="both", expand=True)

        f = ttk.Frame(self.fulek, style="Card.TFrame")
        self.fulek.add(f, text="Jelentés")
        self.jel = TM.regisztral(tk.Text(f, wrap="none", font=("Consolas", 9), relief="flat", padx=12, pady=10,
                                         highlightthickness=1), "szoveg")
        sb = ttk.Scrollbar(f, command=self.jel.yview)
        self.jel.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.jel.pack(fill="both", expand=True)

    def _cimkek(self):
        self.lista.tag_configure("ok", foreground=Z["ok"])
        self.lista.tag_configure("hiba", foreground=Z["hiba"])
        self.lista.tag_configure("figy", foreground=Z["figyelem"])
        if hasattr(self, "jel"):
            self.jel.tag_configure("hiba", foreground=Z["hiba"])
            self.jel.tag_configure("figy", foreground=Z["figyelem"])
            self.jel.tag_configure("ok", foreground=Z["ok"])
            self.jel.tag_configure("cim", font=("Consolas", 9, "bold"))

    # ------------------------------------------------------------------ csomagok
    def _hozzaad(self, utak):
        for u in utak:
            u = os.path.normpath(u)
            if any(t["be"] == u for t in self.tetelek):
                continue
            self.tetelek.append({"be": u, "allapot": "vár", "eredmeny": None})
        self._lista()
        if self.tetelek:
            self.allapot.set(f"{len(self.tetelek)} csomag a listán. Indítsd az átalakítást.")

    def zip_hozzaad(self):
        self._hozzaad(filedialog.askopenfilenames(parent=self, title="e-közmű csomag(ok)",
                                                  filetypes=[("Zip", "*.zip"), ("Minden fájl", "*.*")]))

    def mappa_hozzaad(self):
        d = filedialog.askdirectory(parent=self, title="Kicsomagolt e-közmű mappa")
        if d:
            self._hozzaad([d])

    def eltavolit(self):
        for s in self.lista.selection():
            del self.tetelek[int(s)]
        self._lista()

    def _lista(self):
        self.lista.delete(*self.lista.get_children())
        for i, t in enumerate(self.tetelek):
            e = t["eredmeny"] or {}
            r, el, ok, ism = jelentes_osszegzes(e.get("jelentes", "")) if e else (None, None, None, 0)
            cimke = () if t["allapot"] == "vár" else ("ok",) if t["allapot"] == "kész" and ok and not ism else \
                ("figy",) if t["allapot"] == "kész" else ("hiba",) if t["allapot"] == "hiba" else ()
            self.lista.insert("", "end", iid=str(i), tags=cimke,
                              values=(os.path.basename(t["be"]), t["allapot"] + (f" · {ism} ism. kód" if ism else ""),
                                      r if r is not None else "", el if el is not None else ""))

    def _ki_talloz(self):
        d = filedialog.askdirectory(parent=self, title="Kimeneti mappa")
        if d:
            self.ki_mappa.set(os.path.normpath(d))

    # ------------------------------------------------------------------ átalakítás
    def konvertal(self):
        varo = [t for t in self.tetelek if t["allapot"] != "kész"] or self.tetelek
        if not varo:
            messagebox.showinfo("e-közmű", "Előbb adj hozzá egy csomagot.", parent=self)
            return
        if self.dolgozik:
            return
        self.dolgozik = True
        self.g_konv.state(["disabled"])
        mappa = self.ki_mappa.get().strip() or None
        hi, szolg, megnyit = self.hi.get(), self.szolg.get(), self.megnyit.get()
        beall = {k: v.get() for k, v in self.beall.items()}

        def munka():
            for n, t in enumerate(varo, 1):
                t["allapot"] = "fut…"              # az állapotot a munkaszál írja – a fő szál csak kirajzol
                self._q.put(lambda t=t, n=n: (self._lista(),
                                              self.allapot.set(f"Átalakítás {n}/{len(varo)}: {os.path.basename(t['be'])}")))
                try:
                    nev = os.path.basename(t["be"])
                    r = atalakit(t["be"], kimenet_nev(t["be"], mappa), beall,
                                 haladas=lambda i, db, mit, n=n, nev=nev: self._q.put(lambda: self.allapot.set(
                                     f"Átalakítás {n}/{len(varo)}: {nev} – {i}/{db}: {mit}")))
                    if r["ok"] and (hi or szolg):
                        r["kivonatok"] = kivonatok(r["dxf"], hi, szolg)
                    t.update(allapot="kész" if r["ok"] else "hiba", eredmeny=r)
                except Exception as e:
                    t.update(allapot="hiba", eredmeny={"ok": False, "uzenet": str(e), "jelentes": ""})
            self._q.put(kesz)

        def kesz():
            self.dolgozik = False
            self.g_konv.state(["!disabled"])
            self._lista()
            jo = [t for t in varo if t["allapot"] == "kész"]
            self.allapot.set(f"Kész: {len(jo)}/{len(varo)} csomag." + ("" if len(jo) == len(varo) else
                                                                       " A hibás tétel kijelölésekor látszik az ok."))
            self.allapot_cimke.config(style="Ok.TLabel" if len(jo) == len(varo) else "Hiba.TLabel")
            if jo:
                i = self.tetelek.index(jo[-1])
                self.lista.selection_set(str(i))
                if megnyit:
                    self.cad_megnyit()
        self.allapot_cimke.config(style="CardMuted.TLabel")
        threading.Thread(target=munka, daemon=True).start()

    def _valaszt(self):
        s = self.lista.selection()
        if not s:
            return
        t = self.tetelek[int(s[0])]
        e = t["eredmeny"]
        self.aktiv = e if e and e.get("ok") else None
        for g in (self.g_zw, self.g_mappa, self.g_kiv):
            g.state(["!disabled"] if self.aktiv else ["disabled"])
        self.jel.delete("1.0", "end")
        if not e:
            self.cim.config(text="még nincs átalakítva")
            return
        szoveg = e.get("jelentes") or ""
        if e.get("kivonatok"):
            szoveg += "\nKivonatok:\n" + "".join(f"  {os.path.basename(f)}: {r} réteg, {n} elem\n" for f, r, n in e["kivonatok"])
        if not e.get("ok"):
            szoveg = f"Nem sikerült: {e.get('uzenet') or 'ismeretlen hiba'}\n\n" + szoveg
        self._jelentes_ir(szoveg)
        if not self.aktiv:
            self.fulek.select(2)
            self.geo, self.stat = [], []
            self._retegtabla()
            self.rajzol()
            return
        self.cim.config(text=os.path.basename(e["dxf"]) + " – betöltés…")

        def munka():
            try:
                doc = dxf_beolvas(e["dxf"])
                g, st = geometria(doc), retegstat(doc)
            except Exception as x:
                g, st = [], []
                self._q.put(lambda: self.cim.config(text=f"Az előnézet nem tölthető be: {x}"))
            self._q.put(lambda: self._betoltve(e, g, st))
        threading.Thread(target=munka, daemon=True).start()

    def _betoltve(self, e, g, st):
        if e is not self.aktiv:
            return
        self.geo, self.stat, self.nezet = g, st, None
        self.cim.config(text=os.path.basename(e["dxf"]))
        self._retegtabla()
        self.rajzol()

    def _jelentes_ir(self, szoveg):
        resz = None
        for sor in szoveg.splitlines():
            if re.match(r"^[A-ZÁÉÍÓÖŐÚÜŰ][A-ZÁÉÍÓÖŐÚÜŰ ]+ kódok|^Figyelmeztetések|^Rétegek|^Kivonatok|^Nem sikerült", sor):
                resz = "hiba" if sor.startswith(("ISMERETLEN", "Nem sikerült")) else "figy" \
                    if sor.startswith(("KÖVETKEZTETETT", "Figyelmeztetések")) else None
                self.jel.insert("end", sor + "\n", ("cim",) + ((resz,) if resz else ()))
                continue
            cimke = ()
            if "HIBA" in sor:
                cimke = ("hiba",)
            elif sor.rstrip().endswith(": OK") or sor.startswith("DXF audit: OK"):
                cimke = ("ok",)
            elif resz and sor.startswith("  "):
                cimke = (resz,)
            self.jel.insert("end", sor + "\n", cimke)

    def _retegtabla(self):
        self.rtabla.delete(*self.rtabla.get_children())
        q = self.kereses.get().strip().lower()
        n = db = 0
        for i, (nev, szolg, kod, fel, d) in enumerate(self.stat):
            if fel and not self.feliratok.get():
                continue
            if self.csak_hi.get() and not kod.startswith("HI"):
                continue
            if q and q not in nev.lower():
                continue
            self.rtabla.insert("", "end", iid=str(i), values=(KOZMU.get(kod[:2], KOZMU[""])[0] + (f" ({kod})" if kod else ""),
                                                              szolg, nev, d))
            n += 1
            db += d
        self.osszeg.config(text=f"{n} réteg · {db} elem" if self.stat else "")

    # ------------------------------------------------------------------ előnézet
    def _kep(self, x, y):
        cx, cy, m = self.nezet
        return self.vaszon.winfo_width() / 2 + (x - cx) * m, self.vaszon.winfo_height() / 2 - (y - cy) * m

    def rajzol(self):
        c = self.vaszon
        c.delete("all")
        w, h = max(c.winfo_width(), 100), max(c.winfo_height(), 100)
        if not self.geo:
            c.create_text(w / 2, h / 2, text="Az átalakított közműrajz előnézete itt jelenik meg.\n"
                                              "Görgő: nagyítás · húzás: mozgatás · dupla kattintás: teljes nézet",
                          fill=Z["halvany"], font=TM.BETU["alap"], justify="center")
            return
        if self.nezet is None:
            xs = [p[0] for _, g in self.geo for p in (g if isinstance(g, list) else [g])]
            ys = [p[1] for _, g in self.geo for p in (g if isinstance(g, list) else [g])]
            m = min((w - 40) / max(max(xs) - min(xs), 1), (h - 40) / max(max(ys) - min(ys), 1))
            self.nezet = ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, m)
        lat = {k for k, v in self.lathato.items() if v.get()}
        for kod, g in self.geo:
            k = kod if kod in KOZMU else ""
            if k not in lat:
                continue
            szin = KOZMU[k][1]
            if isinstance(g, list):
                if len(g) >= 2:
                    c.create_line(*[v for p in g for v in self._kep(*p)], fill=szin, width=2 if k == "HI" else 1)
            else:
                x, y = self._kep(*g)
                if -5 < x < w + 5 and -5 < y < h + 5:
                    c.create_rectangle(x - 2, y - 2, x + 2, y + 2, fill=szin, outline="")

    def _gorget(self, ev):
        if not self.nezet:
            return
        f = 1.25 if ev.delta > 0 else 0.8
        cx, cy, m = self.nezet
        w, h = self.vaszon.winfo_width(), self.vaszon.winfo_height()
        x0, y0 = cx + (ev.x - w / 2) / m, cy - (ev.y - h / 2) / m
        m *= f
        self.nezet = (x0 - (ev.x - w / 2) / m, y0 + (ev.y - h / 2) / m, m)
        self.rajzol()

    def _huz(self, ev):
        if not self.nezet:
            return
        x0, y0 = getattr(self, "_fog", (ev.x, ev.y))
        cx, cy, m = self.nezet
        self.nezet = (cx - (ev.x - x0) / m, cy + (ev.y - y0) / m, m)
        self._fog = (ev.x, ev.y)
        self.rajzol()

    # ------------------------------------------------------------------ műveletek
    def cad_megnyit(self):
        e = self.aktiv
        if not e and self.tetelek:
            e = next((t["eredmeny"] for t in reversed(self.tetelek) if t["eredmeny"] and t["eredmeny"].get("ok")), None)
        if e and os.path.isfile(e["dxf"]):
            try:
                os.startfile(e["dxf"])
            except OSError as x:
                messagebox.showwarning("Megnyitás", str(x), parent=self)

    def mappa(self):
        if self.aktiv:
            os.startfile(os.path.dirname(self.aktiv["dxf"]))

    def kivonat_most(self):
        if not self.aktiv:
            return
        e = self.aktiv
        self.cim.config(text="Kivonatok készülnek…")

        def munka():
            try:
                k = kivonatok(e["dxf"], True, True)
                e["kivonatok"] = k
                uz = "Kivonatok elkészültek:\n" + "\n".join(f"{os.path.basename(f)}: {r} réteg, {n} elem" for f, r, n in k)
            except Exception as x:
                uz = f"Nem sikerült: {x}"
            self._q.put(lambda: (self.cim.config(text=os.path.basename(e["dxf"])),
                                   messagebox.showinfo("Kivonat", uz, parent=self), self._valaszt()))
        threading.Thread(target=munka, daemon=True).start()

    def _beall_ment(self):
        app = self.app
        if app is not None and hasattr(app, "allapot"):
            app.allapot["kozmu"] = {k: v.get() for k, v in self.beall.items()}
            if hasattr(app, "_ment"):
                app._ment()

    def szabalyok(self):
        """A kódlisták, szolgáltató-előtagok, vonaltípusok (szabalyok.json) és a sablon mappája – szerkeszthető."""
        try:
            os.startfile(ekozmu.config_konyvtar())
        except (OSError, FileNotFoundError) as x:
            messagebox.showwarning("Szabályok", str(x), parent=self)
