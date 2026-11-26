# -*- coding: utf-8 -*-
# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""„Kitűzés előkészítés” fül: tervrajzból (DXF/DWG) a kitűzendő pontok CSV-je a GNSS-vezérlőhöz – a nyomvonalat
keresztező közművek pontjaival (GAZ_1, ELEKTR_1 …) és a gáz-védőtávolság pontjaival (GAZ_VT_1 …) együtt."""
import os, re, threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import ai_beallitas as AI
import kituzes as K
import kozmu_keresztezes as KK
import tema as TM

Z = TM.SZ                       # az aktuális téma színei (témaváltáskor helyben frissülnek)
SORREND = {"A rajz sorrendjében": "rajz", "Bejárási sorrend (legközelebbi pont)": "ut", "Keletről nyugatra (Y szerint)": "kelet",
           "Délről északra (X szerint)": "eszak"}


class KituzesLap(ttk.Frame):
    def __init__(self, szulo, app=None, ai_chat=None, adatmappa=None):
        super().__init__(szulo, padding=(0, 0, 0, 12))
        self.app, self.ai_chat, self.adatmappa = app, ai_chat, adatmappa or os.getcwd()
        self.doc = self.rt = None
        self.beall = {}                      # réteg -> {'ki': bool, 'kod': str, 'suritas': float}
        self.pts = []
        self.kizart = set()                  # a kezelő által törölt pontok (koordináta szerint)
        self.nezet = None
        self.kozmu = {}                      # közműréteg -> {'ki', 'fajta', 'vt', 'vonal'}
        self.kk = None                       # az utolsó keresztezés-számítás eredménye
        self._felulet()

    # ------------------------------------------------------------------ felület
    def _felulet(self):
        fej = ttk.LabelFrame(self, text="1. Tervrajz (DXF vagy DWG)", padding=10, style="Card.TLabelframe")
        fej.pack(fill="x")
        self.fajl = tk.StringVar()
        ttk.Entry(fej, textvariable=self.fajl, width=40).pack(side="left", fill="x", expand=True)
        ttk.Button(fej, text="Tallózás…", command=self.tallozas).pack(side="left", padx=(8, 4))
        ttk.Button(fej, text="Betöltés", style="Accent.TButton", command=self.betolt).pack(side="left")
        ok = ttk.LabelFrame(self, text="2. Számozás és kimenet", padding=(10, 6), style="Card.TLabelframe")
        ok.pack(fill="x", pady=(8, 0))
        self.v = {"kezdo": tk.StringVar(value="100"), "elotag": tk.StringVar(), "attr": tk.StringVar(),
                  "tures": tk.StringVar(value="0.05"), "sorrend": tk.StringVar(value=next(iter(SORREND))),
                  "formatum": tk.StringVar(value=K.FORMATUMOK["gnss"])}
        s1 = ttk.Frame(ok, style="Card.TFrame")
        s1.pack(fill="x")
        for cim, k, w in (("Kezdő pontszám", "kezdo", 7), ("Előtag", "elotag", 6), ("Pontszám blokk-attribútumból", "attr", 10),
                          ("Összevonási tűrés [m]", "tures", 6)):
            ttk.Label(s1, text=cim).pack(side="left", padx=(0, 4))
            ttk.Entry(s1, textvariable=self.v[k], width=w).pack(side="left", padx=(0, 12))
        ttk.Button(s1, text="Kitűzési csomag…", style="Accent.TButton", command=self.csomag).pack(side="right")
        ttk.Button(s1, text="Mentés (CSV + xlsx + ellenőrző)…", command=self.ment).pack(side="right", padx=(0, 6))
        ttk.Button(s1, text="Pontok frissítése", command=self.frissit).pack(side="right", padx=6)
        s2 = ttk.Frame(ok, style="Card.TFrame")
        s2.pack(fill="x", pady=(6, 0))
        ttk.Label(s2, text="Sorrend").pack(side="left", padx=(0, 4))
        ttk.Combobox(s2, textvariable=self.v["sorrend"], values=list(SORREND), state="readonly", width=30).pack(side="left", padx=(0, 14))
        ttk.Label(s2, text="CSV formátum").pack(side="left", padx=(0, 4))
        ttk.Combobox(s2, textvariable=self.v["formatum"], values=list(K.FORMATUMOK.values()), state="readonly", width=56).pack(side="left")
        self.kodszam = tk.BooleanVar(value=True)
        ttk.Checkbutton(s2, text="Sorszámozott pontkódok a csomagban (KIT_OSZLOP_01, KIT_AKNA_01 …)",
                        variable=self.kodszam).pack(side="left", padx=(14, 0))
        for k in ("sorrend",):
            self.v[k].trace_add("write", lambda *_: self.frissit())

        self.allapot = tk.StringVar(value="Válassz egy tervrajzot. A DWG-t a gépen lévő CAD-program alakítja át (1–2 perc).")
        al = ttk.Label(self, textvariable=self.allapot, style="Muted.TLabel", wraplength=900)
        al.pack(fill="x", pady=(6, 6))
        al.bind("<Configure>", lambda e: al.configure(wraplength=max(300, e.width - 10)))   # hosszú útvonal se szélesítse az ablakot

        pw = ttk.Panedwindow(self, orient="horizontal")
        pw.pack(fill="both", expand=True)
        bal, jobb = ttk.Frame(pw), ttk.Frame(pw)
        pw.add(bal, weight=2)
        pw.add(jobb, weight=3)

        nb = ttk.Notebook(bal)
        nb.pack(fill="both", expand=True)
        rk = ttk.Frame(nb, padding=8, style="Card.TFrame")
        nb.add(rk, text="3. Kitűzendő rétegek")
        kk = ttk.Frame(nb, padding=8, style="Card.TFrame")
        nb.add(kk, text="Keresztező közművek")
        self._kozmu_felulet(kk)
        sav = ttk.Frame(rk, style="Card.TFrame")
        sav.pack(fill="x", pady=(0, 6))
        self.szuro = tk.StringVar()
        self.szuro.trace_add("write", lambda *_: self._retegtabla())
        ttk.Label(sav, text="Keresés:").pack(side="left")
        ttk.Entry(sav, textvariable=self.szuro, width=16).pack(side="left", padx=4)
        for t, fn in (("Javasolt", self.javasolt), ("Egyik sem", self.egyik_sem), ("AI-javaslat", self.ai_javaslat)):
            gomb = ttk.Button(sav, text=t, command=fn, padding=(8, 4))
            gomb.pack(side="left", padx=2)
        AI.figyel(lambda b, g=gomb: AI.mutat(g, b))           # az utolsó: AI-javaslat
        osz = ("ki", "reteg", "blokk", "vonal", "pont", "kod", "suritas")
        self.tabla = ttk.Treeview(rk, columns=osz, show="headings", selectmode="extended", height=12)
        for c, cim, w, a in (("ki", "✓", 30, "center"), ("reteg", "Réteg", 170, "w"), ("blokk", "Blokk", 46, "e"), ("vonal", "Vonal", 46, "e"),
                             ("pont", "Pont/kör", 58, "e"), ("kod", "Kód a kimenetben", 120, "w"), ("suritas", "Sűrítés [m]", 72, "e")):
            self.tabla.heading(c, text=cim)
            self.tabla.column(c, width=w, minwidth=w if c != "reteg" else 80, anchor=a, stretch=c in ("reteg", "kod"))
        TM.ujrarajzolo(lambda: self.tabla.tag_configure("ki", background=Z["kiemelt_sor"], foreground=Z["szoveg"]))()
        sb = ttk.Scrollbar(rk, command=self.tabla.yview)
        self.tabla.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.tabla.pack(fill="both", expand=True)
        self.tabla.bind("<Button-1>", self._kattint)
        self.tabla.bind("<Double-1>", self._szerkeszt)
        self.tabla.bind("<space>", lambda e: self._valt(self.tabla.selection()))
        ttk.Label(rk, text="Kattintás a ✓ oszlopban: be/ki · dupla kattintás a Kód vagy Sűrítés cellán: szerkesztés · "
                           "a vonalak töréspontjai adnak pontot, sűrítéssel adott távolságonként is",
                  style="CardMuted.TLabel", wraplength=520).pack(side="bottom", fill="x", pady=(6, 0), before=sb)

        pk = ttk.LabelFrame(jobb, text="Kitűzendő pontok", padding=8, style="Card.TLabelframe")
        pk.pack(fill="both", expand=True, padx=(10, 0))
        self.vaszon = TM.regisztral(tk.Canvas(pk, height=300, highlightthickness=1), "vaszon")
        TM.ujrarajzolo(self.rajzol)
        self.vaszon.pack(fill="both", expand=True)
        self.vaszon.bind("<Configure>", lambda e: self.rajzol())
        self.vaszon.bind("<MouseWheel>", self._gorget)
        self.vaszon.bind("<ButtonPress-3>", lambda e: setattr(self, "_fog", (e.x, e.y)))
        self.vaszon.bind("<B3-Motion>", self._huz)
        osz = ("psz", "E", "N", "Z", "kod", "reteg")
        tf = ttk.Frame(pk, style="Card.TFrame")
        tf.pack(fill="both", expand=True, pady=(8, 0))
        self.ptabla = ttk.Treeview(tf, columns=osz, show="headings", height=9)
        for c, cim, w in (("psz", "Pontszám", 70), ("E", "EOV Y", 92), ("N", "EOV X", 92), ("Z", "mBf", 60), ("kod", "Kód", 100),
                          ("reteg", "Réteg", 120)):
            self.ptabla.heading(c, text=cim)
            self.ptabla.column(c, width=w, minwidth=50, anchor="w" if c in ("psz", "kod", "reteg") else "e", stretch=c in ("kod", "reteg"))
        sb2 = ttk.Scrollbar(tf, command=self.ptabla.yview)
        self.ptabla.configure(yscrollcommand=sb2.set)
        sb2.pack(side="right", fill="y")
        self.ptabla.pack(fill="both", expand=True)
        self.ptabla.bind("<<TreeviewSelect>>", lambda e: self.rajzol())
        self.ptabla.bind("<Delete>", lambda e: self.torol())
        ps = ttk.Frame(pk, style="Card.TFrame")
        ps.pack(fill="x", pady=(6, 0))
        ttk.Button(ps, text="Kijelölt pontok törlése (Delete)", command=self.torol, padding=(8, 4)).pack(side="left")
        ttk.Button(ps, text="Törölt pontok vissza", command=self.vissza, padding=(8, 4)).pack(side="left", padx=6)
        self.figy = tk.StringVar()
        fl = ttk.Label(pk, textvariable=self.figy, style="Figy.TLabel", wraplength=500, justify="left")
        fl.pack(fill="x", pady=(6, 0))
        fl.bind("<Configure>", lambda e: fl.configure(wraplength=max(200, e.width - 10)))

    def _kozmu_felulet(self, kk):
        self.kk_be = tk.BooleanVar(value=True)
        self.kk_listaba = tk.BooleanVar(value=True)
        self.kk_kulon = tk.BooleanVar(value=True)
        s = ttk.Frame(kk, style="Card.TFrame")
        s.pack(fill="x")
        ttk.Checkbutton(s, text="Keresztezések és védőtávolság-pontok", variable=self.kk_be,
                        command=self.frissit).pack(side="left")
        ttk.Button(s, text="Jelentés", command=self.kk_jelentes, padding=(8, 4)).pack(side="right")
        s = ttk.Frame(kk, style="Card.TFrame")
        s.pack(fill="x", pady=(4, 6))
        ttk.Checkbutton(s, text="a kitűzendő pontok közé", variable=self.kk_listaba, command=self.frissit).pack(side="left")
        ttk.Checkbutton(s, text="külön koordinátalista is", variable=self.kk_kulon).pack(side="left", padx=10)
        vk = ttk.LabelFrame(kk, text="Védőtávolság közműfajtánként [m] – 0: csak a keresztezési pont", padding=(8, 4),
                            style="Card.TLabelframe")
        vk.pack(fill="x", pady=(0, 6))
        mentett = (getattr(self.app, "allapot", {}) or {}).get("kituzes_vt", {})
        self.vt_v = {}
        sorrend = ("gaz", "elektromos", "viz", "csatorna", "tavkozles", "tavho")      # a felületen a gáz elöl
        for i, (f, (_, nev, _, alap)) in enumerate((f, KK.FAJTAK[f]) for f in sorrend if f in KK.FAJTAK):
            self.vt_v[f] = tk.StringVar(value=f"{float(mentett.get(f, alap)):g}")
            ttk.Label(vk, text=nev).grid(row=i // 3, column=(i % 3) * 2, sticky="w", padx=(0 if i % 3 == 0 else 12, 4), pady=2)
            sp = ttk.Spinbox(vk, from_=0, to=200, increment=1, width=6, textvariable=self.vt_v[f],
                             command=lambda f=f: self._vt_alkalmaz(f))
            sp.grid(row=i // 3, column=(i % 3) * 2 + 1, sticky="w", pady=2)
            sp.bind("<Return>", lambda e, f=f: self._vt_alkalmaz(f))
            sp.bind("<FocusOut>", lambda e, f=f: self._vt_alkalmaz(f))
        osz = ("ki", "reteg", "fajta", "vonal", "vt")
        self.ktabla = ttk.Treeview(kk, columns=osz, show="headings", selectmode="extended", height=8)
        for c, cim, w, a in (("ki", "✓", 30, "center"), ("reteg", "Közműréteg", 190, "w"), ("fajta", "Fajta", 90, "w"),
                             ("vonal", "Vonal", 50, "e"), ("vt", "Védőtáv [m]", 80, "e")):
            self.ktabla.heading(c, text=cim)
            self.ktabla.column(c, width=w, minwidth=30, anchor=a, stretch=c == "reteg")
        TM.ujrarajzolo(lambda: self.ktabla.tag_configure("ki", background=Z["kiemelt_sor"], foreground=Z["szoveg"]))()
        sb = ttk.Scrollbar(kk, command=self.ktabla.yview)
        self.ktabla.configure(yscrollcommand=sb.set)
        self.kk_info = tk.StringVar(value="Tölts be egy tervrajzot: a közműrétegeket a program a nevükből ismeri fel.")
        ttk.Label(kk, textvariable=self.kk_info, style="CardMuted.TLabel", wraplength=520, justify="left").pack(
            side="bottom", fill="x", pady=(6, 0))
        ttk.Label(kk, text="A nyomvonal = a kitűzendő rétegek vonalai. ✓: be/ki · dupla kattintás a Fajta vagy Védőtáv cellán: "
                           "egy rétegre szóló eltérés. Védőtávolság: a keresztezéstől a nyomvonal mentén ±d; "
                           "keresztezés nélküli megközelítésnél a sáv eleje és vége. Ellenőrizd az üzemeltetői előírással!",
                  style="CardMuted.TLabel", wraplength=520, justify="left").pack(side="bottom", fill="x", pady=(6, 0))
        sb.pack(side="right", fill="y")
        self.ktabla.pack(fill="both", expand=True)
        self.ktabla.bind("<Button-1>", self._k_kattint)
        self.ktabla.bind("<Double-1>", self._k_szerkeszt)

    FAJTA_NEV = {k: v[1] for k, v in KK.FAJTAK.items()}

    def _vt_ertek(self, f):
        try:
            return max(0.0, float(self.vt_v[f].get().replace(",", ".") or 0))
        except ValueError:
            return None

    def _vt_alkalmaz(self, f):
        """A fajta védőtávolsága minden ilyen rétegre; a beállítás megmarad a következő indításra."""
        v = self._vt_ertek(f)
        if v is None:
            messagebox.showwarning("Védőtávolság", "A védőtávolság méterben megadott szám legyen (pl. 20 vagy 1,5).",
                                   parent=self)
            return
        valtozott = False
        for b in self.kozmu.values():
            if b["fajta"] == f and b["vt"] != v:
                b["vt"] = v
                valtozott = True
        app = self.app
        if app is not None and hasattr(app, "allapot"):
            regi = dict(app.allapot.get("kituzes_vt", {}))
            app.allapot["kituzes_vt"] = {k: self._vt_ertek(k) or 0.0 for k in self.vt_v}
            if regi != app.allapot["kituzes_vt"] and hasattr(app, "_ment"):
                app._ment()
        if valtozott:
            self._ktabla()
            self.frissit()

    def _ktabla(self):
        self.ktabla.delete(*self.ktabla.get_children())
        for n in sorted(self.kozmu, key=lambda n: (not self.kozmu[n]["ki"], self.kozmu[n]["fajta"], n.lower())):
            b = self.kozmu[n]
            self.ktabla.insert("", "end", iid=n, tags=("ki",) if b["ki"] else (),
                               values=("✓" if b["ki"] else "", n, self.FAJTA_NEV[b["fajta"]], b["vonal"],
                                       f"{b['vt']:g}" if b["vt"] else "–"))

    def _k_kattint(self, ev):
        if self.ktabla.identify_region(ev.x, ev.y) == "cell" and self.ktabla.identify_column(ev.x) == "#1":
            sor = self.ktabla.identify_row(ev.y)
            if sor:
                self.kozmu[sor]["ki"] = not self.kozmu[sor]["ki"]
                self._ktabla()
                self.frissit()
            return "break"

    def _k_szerkeszt(self, ev):
        sor, oszl = self.ktabla.identify_row(ev.y), self.ktabla.identify_column(ev.x)
        if not sor or oszl not in ("#3", "#5"):
            return
        x, y, w, h = self.ktabla.bbox(sor, oszl)
        b = self.kozmu[sor]
        if oszl == "#3":
            e = ttk.Combobox(self.ktabla, values=list(self.FAJTA_NEV.values()), state="readonly")
            e.set(self.FAJTA_NEV[b["fajta"]])
        else:
            e = ttk.Entry(self.ktabla)
            e.insert(0, f"{b['vt']:g}")
            e.select_range(0, "end")
        e.place(x=x, y=y, width=max(w, 110), height=h)
        e.focus_set()

        def kesz(_=None):
            uj = e.get().strip()
            e.destroy()
            if oszl == "#3":
                b["fajta"] = next((k for k, v in self.FAJTA_NEV.items() if v == uj), b["fajta"])
            else:
                try:
                    b["vt"] = max(0.0, float(uj.replace(",", "."))) if uj else 0.0
                except ValueError:
                    return
            self._ktabla()
            self.frissit()
        e.bind("<Return>", kesz)
        e.bind("<<ComboboxSelected>>", kesz)
        e.bind("<FocusOut>", kesz)
        e.bind("<Escape>", lambda _: e.destroy())

    def kk_jelentes(self):
        if not self.kk:
            messagebox.showinfo("Keresztező közművek", "Még nincs számítás: tölts be egy tervrajzot, jelöld ki a nyomvonal "
                                                       "rétegeit és a közműrétegeket.", parent=self)
            return
        ab = tk.Toplevel(self)
        ab.title("Keresztező közművek – jelentés")
        ab.geometry(f"{TM.P(900)}x{TM.P(520)}")
        TM.regisztral(ab, "parbeszed")
        tx = TM.regisztral(tk.Text(ab, wrap="none", font=("Consolas", 10), relief="flat", padx=12, pady=10), "szoveg")
        tx.pack(fill="both", expand=True)
        tx.insert("end", KK.jelentes(self.kk, os.path.basename(self.fajl.get())))

    def _keresztezesek(self, fo_pontok):
        """A keresztezési és védőtávolság-pontok a nyomvonal mentén (a nyomvonal: a kitűzendő vonalas rétegek)."""
        self.kk = None
        if not (self.doc and self.kk_be.get() and self.kozmu):
            return []
        nyomvonal = [n for n, b in self.beall.items() if b["ki"] and self.rt.get(n, {}).get("vonal")]
        if not nyomvonal:
            self.kk_info.set("Nincs vonalas kitűzendő réteg (nyomvonal) – jelölj ki egyet a „Kitűzendő rétegek” lapon.")
            return []
        kezdo = (fo_pontok[0]["E"], fo_pontok[0]["N"]) if fo_pontok else None
        try:
            self.kk = KK.keres(self.doc, nyomvonal, self.kozmu, kezdo=kezdo)
        except Exception as e:
            self.kk_info.set(f"A keresztezések számítása nem sikerült: {e}")
            return []
        k, v = self.kk["keresztezesek"], self.kk["vt"]
        db = {}
        for x in k:
            db[x["fajta"]] = db.get(x["fajta"], 0) + 1
        self.kk_info.set(f"Nyomvonal: {self.kk['hossz']:.0f} m ({', '.join(nyomvonal[:3])}{'…' if len(nyomvonal) > 3 else ''}) · "
                         f"keresztezés: {len(k)} db" + (" (" + ", ".join(f"{self.FAJTA_NEV[f]}: {n}" for f, n in db.items()) + ")"
                                                         if k else "") + f" · védőtávolság-pont: {len(v)} db")
        return [dict(p, psz=p["nev"]) for p in sorted(self.kk["pontok"], key=lambda p: p["s"])]

    # ------------------------------------------------------------------ betöltés
    def tallozas(self):
        p = filedialog.askopenfilename(parent=self, initialdir=os.path.dirname(self.fajl.get()) or self.adatmappa,
                                       filetypes=[("Tervrajz", "*.dxf *.dwg"), ("DXF", "*.dxf"), ("DWG", "*.dwg"), ("Minden fájl", "*.*")])
        if p:
            self.fajl.set(os.path.normpath(p))
            self.betolt()

    def betolt(self, ut=None):
        ut = ut or self.fajl.get().strip()
        if not ut or not os.path.exists(ut):
            messagebox.showinfo("Kitűzés", "Adj meg egy létező DXF- vagy DWG-fájlt.", parent=self)
            return
        self.fajl.set(ut)
        self.allapot.set("Betöltés…" + (" A DWG-t a CAD-program alakítja át, ez 1–2 percig tarthat." if ut.lower().endswith(".dwg") else ""))
        self.config(cursor="watch")

        def munka():
            try:
                doc = K.megnyit(ut)
                return doc, K.retegek(doc), None
            except Exception as e:                     # a hiba a fő szálon jelenik meg
                return None, None, e

        def kesz(r):
            self.config(cursor="")
            doc, rt, hiba = r
            if hiba:
                self.allapot.set("Nem sikerült betölteni.")
                messagebox.showwarning("Kitűzés", str(hiba), parent=self)
                return
            self.doc, self.rt = doc, rt
            self.kizart = set()
            self.beall = {n: {"ki": K.javasolt(n, a), "kod": K.alap_kod(n, a), "suritas": 0.0} for n, a in rt.items()}
            self.kozmu = {n: dict(b, ki=True) for n, b in KK.kozmu_retegek(rt).items()}
            for b in self.kozmu.values():                 # a lap tetején beállított, fajtánkénti védőtávolság
                v = self._vt_ertek(b["fajta"])
                if v is not None:
                    b["vt"] = v
            self._ktabla()
            jav = sum(1 for b in self.beall.values() if b["ki"])
            self.allapot.set(f"{os.path.basename(ut)}: {len(rt)} réteg, {sum(sum(a[k] for k in ('blokk', 'vonal', 'pont', 'kor')) for a in rt.values())} "
                             f"pontot adó elem. Javasolt (tervezett) réteg: {jav} – ellenőrizd a kijelölést.")
            self.nezet = None
            self._retegtabla()
            self.frissit()
        if self.app is not None and hasattr(self.app, "sor"):
            threading.Thread(target=lambda: self.app.sor.put(lambda r=munka(): kesz(r)), daemon=True).start()
        else:
            kesz(munka())

    # ------------------------------------------------------------------ rétegtábla
    def _retegtabla(self):
        self.tabla.delete(*self.tabla.get_children())
        if not self.rt:
            return
        sz = self.szuro.get().strip().lower()
        sor = sorted(self.rt, key=lambda n: (not self.beall[n]["ki"], n.lower()))
        for n in sor:
            if sz and sz not in n.lower():
                continue
            a, b = self.rt[n], self.beall[n]
            if not (a["blokk"] or a["vonal"] or a["pont"] or a["kor"]):
                continue
            self.tabla.insert("", "end", iid=n, tags=("ki",) if b["ki"] else (),
                              values=("✓" if b["ki"] else "", n, a["blokk"] or "", a["vonal"] or "", (a["pont"] + a["kor"]) or "",
                                      b["kod"], f"{b['suritas']:g}" if b["suritas"] else ""))

    def _valt(self, nevek):
        for n in nevek:
            self.beall[n]["ki"] = not self.beall[n]["ki"]
        self._retegtabla()
        self.frissit()

    def _kattint(self, ev):
        if self.tabla.identify_column(ev.x) == "#1":
            sor = self.tabla.identify_row(ev.y)
            if sor:
                self._valt([sor])
                return "break"

    def _szerkeszt(self, ev):
        sor, oszl = self.tabla.identify_row(ev.y), self.tabla.identify_column(ev.x)
        if not sor or oszl not in ("#6", "#7"):
            return
        k = "kod" if oszl == "#6" else "suritas"
        x, y, w, h = self.tabla.bbox(sor, oszl)
        e = ttk.Entry(self.tabla)
        e.insert(0, self.tabla.set(sor, "kod" if k == "kod" else "suritas"))
        e.select_range(0, "end")
        e.place(x=x, y=y, width=w, height=h)
        e.focus_set()

        def kesz(_=None):
            uj = e.get().strip()
            e.destroy()
            if k == "kod":
                self.beall[sor]["kod"] = re.sub(r"\s+", "_", uj)[:24]
            else:
                try:
                    self.beall[sor]["suritas"] = max(0.0, float(uj.replace(",", "."))) if uj else 0.0
                except ValueError:
                    return
            self._retegtabla()
            self.frissit()
        e.bind("<Return>", kesz)
        e.bind("<FocusOut>", kesz)
        e.bind("<Escape>", lambda _: e.destroy())

    def javasolt(self):
        for n, a in (self.rt or {}).items():
            self.beall[n]["ki"] = K.javasolt(n, a)
        self._retegtabla()
        self.frissit()

    def egyik_sem(self):
        for b in self.beall.values():
            b["ki"] = False
        self._retegtabla()
        self.frissit()

    def ai_javaslat(self):
        """A szabály által nem eldöntött rétegnevek besorolása a helyi modellel (rövid kérdés rétegenként); a javaslat
        csak kijelölést tesz, a kezelő ellenőrzi."""
        if not self.rt:
            return
        if not (self.ai_chat and getattr(self.app, "ai_el_e", False)):
            messagebox.showinfo("AI-javaslat", "A helyi modell nem fut. Indítsd el a Bemérési dokumentáció fülön, vagy jelöld ki a "
                                               "rétegeket kézzel.", parent=self)
            return
        kerdes = [n for n, a in self.rt.items() if (a["blokk"] or a["vonal"] or a["pont"] or a["kor"]) and not K.javasolt(n, a)
                  and not K.NEM_MINTA.search(n)][:40]
        if not kerdes:
            messagebox.showinfo("AI-javaslat", "Nincs olyan réteg, amelyről a szabály nem döntött.", parent=self)
            return
        self.allapot.set(f"A helyi modell {len(kerdes)} rétegnevet sorol be…")

        def munka():
            ki = {}
            for n in kerdes:
                try:
                    v = self.ai_chat(f"Réteg: {n[:50]}\nTervezett, terepen kitűzendő elem? Válasz: igen vagy nem.", "Egy szó: igen vagy nem.",
                                     max_tokens=3, temperature=0)
                    v = v[0] if isinstance(v, (tuple, list)) else v
                    ki[n] = (v or "").strip().lower().startswith("igen")
                except Exception:
                    break
            return ki

        def kesz(ki):
            igen = [n for n, x in ki.items() if x]
            for n in igen:
                self.beall[n]["ki"] = True
            self._retegtabla()
            self.frissit()
            self.allapot.set(f"AI-javaslat: {len(igen)} további réteg kijelölve ({', '.join(igen[:6])}{'…' if len(igen) > 6 else ''}) – "
                             "nézd át, a helyi modell tévedhet.")
        self.app._hatter("A helyi modell rétegeket sorol be…", munka, kesz)

    # ------------------------------------------------------------------ pontok
    def _beallitas(self):
        attr = self.v["attr"].get().strip()
        return {n: {"kod": b["kod"], "suritas": b["suritas"], "attr": attr} for n, b in self.beall.items() if b["ki"]}

    def frissit(self):
        if not self.doc:
            return
        try:
            tures = float(self.v["tures"].get().replace(",", ".") or 0.05)
            kezdo = int(self.v["kezdo"].get() or 100)
        except ValueError:
            messagebox.showwarning("Kitűzés", "A kezdő pontszám egész szám, a tűrés méterben megadott szám legyen.", parent=self)
            return
        pts = [p for p in K.pontok(self.doc, self._beallitas(), tures) if self._kulcs(p) not in self.kizart]
        self.pts = K.szamoz(K.sorrend(pts, SORREND[self.v["sorrend"].get()]), kezdo, self.v["elotag"].get().strip(),
                            nevet_megtart=bool(self.v["attr"].get().strip()))
        kk = [p for p in self._keresztezesek(self.pts) if self._kulcs(p) not in self.kizart]
        self.kk_pontok = kk
        if self.kk_listaba.get():
            self.pts = self.pts + kk
        self.ptabla.delete(*self.ptabla.get_children())
        van_z = K.z_ertelmes(self.pts)
        for i, p in enumerate(self.pts):
            self.ptabla.insert("", "end", iid=str(i), values=(p["psz"], f"{p['E']:.3f}", f"{p['N']:.3f}",
                                                             f"{p['Z']:.3f}" if van_z and abs(p["Z"]) > 1e-6 else "", p["kod"], p["reteg"]))
        h = K.ellenoriz(self.pts)
        self.figy.set(f"{len(self.pts)} kitűzendő pont." + ("   " + "  ·  ".join(h) if h else ""))
        self.nezet = None
        self.rajzol()

    @staticmethod
    def _kulcs(p):
        return (round(p["E"], 2), round(p["N"], 2))

    def torol(self):
        """A kijelölt pontok kihagyása (pl. jelmagyarázatban lévő jel); a számozás újraindul."""
        sel = self.ptabla.selection()
        if not sel:
            return
        for i in sel:
            self.kizart.add(self._kulcs(self.pts[int(i)]))
        self.frissit()
        self.allapot.set(f"{len(sel)} pont törölve a listából (összesen kihagyva: {len(self.kizart)}).")

    def vissza(self):
        self.kizart.clear()
        self.frissit()

    def ment(self):
        if not self.pts:
            messagebox.showinfo("Kitűzés", "Nincs kitűzendő pont. Tölts be egy rajzot, és jelölj ki rétegeket.", parent=self)
            return
        fmt = next(k for k, v in K.FORMATUMOK.items() if v == self.v["formatum"].get())
        alap = os.path.splitext(os.path.basename(self.fajl.get()))[0] + "_kituzes"
        kit = ".txt" if fmt == "tabla" else ".csv"
        ut = filedialog.asksaveasfilename(parent=self, initialdir=os.path.dirname(self.fajl.get()), initialfile=alap + kit,
                                          defaultextension=kit, filetypes=[("Koordinátalista", "*.csv *.txt")])
        if not ut:
            return
        tov = os.path.splitext(ut)[0]
        try:
            K.csv_ir(self.pts, ut, fmt)
            K.xlsx_ir(self.pts, tov + ".xlsx", os.path.basename(self.fajl.get()))
            K.scr_ir(self.pts, tov + "_ellenorzes.scr")
            K.dxf_ir(self.pts if self.kk_listaba.get() else self.pts + getattr(self, "kk_pontok", []), tov + "_pontok.dxf")
            kk_db = 0
            if self.kk and getattr(self, "kk_pontok", None) and self.kk_kulon.get():
                K.csv_ir(self.kk_pontok, tov + "_kozmu_koord_list.txt", "nevyx")
                with open(tov + "_kozmu_jelentes.txt", "w", encoding="utf-8") as g:
                    g.write(KK.jelentes(self.kk, os.path.basename(self.fajl.get())) + "\n")
                kk_db = len(self.kk_pontok)
        except OSError as e:
            messagebox.showwarning("Kitűzés", f"Nem sikerült menteni: {e}", parent=self)
            return
        self.allapot.set(f"Mentve: {ut} (+ .xlsx, _ellenorzes.scr, _pontok.dxf) – {len(self.pts)} pont."
                         + (f" Közműpontok: {kk_db} (_kozmu_koord_list.txt, _kozmu_jelentes.txt)." if kk_db else ""))
        if messagebox.askyesno("Kitűzés", f"{len(self.pts)} pont mentve:\n{ut}\n\nMellé: xlsx, CAD-ellenőrző szkript (.scr) és pont-DXF.\n\n"
                                          "Megnyissam a mappát?", parent=self):
            try:
                os.startfile(os.path.dirname(ut))
            except OSError:
                pass

    def csomag(self):
        """Kitűzési csomag egy mappába: vezérlő-CSV és TXT, xlsx, ellenőrző DXF és szkript, terepi vázlat (PDF)."""
        import kituzes_csomag as KC
        if not self.pts:
            messagebox.showinfo("Kitűzés", "Nincs kitűzendő pont. Tölts be egy rajzot, és jelölj ki rétegeket.", parent=self)
            return
        mappa = filedialog.askdirectory(parent=self, initialdir=os.path.dirname(self.fajl.get()),
                                        title="A kitűzési csomag mappája")
        if not mappa:
            return
        fmt = next(k for k, v in K.FORMATUMOK.items() if v == self.v["formatum"].get())
        pts = self.pts if self.kk_listaba.get() else self.pts + getattr(self, "kk_pontok", [])
        nev = os.path.splitext(os.path.basename(self.fajl.get()))[0] + "_kituzes"
        try:
            r = KC.csomag(pts, mappa, nev, fmt, os.path.basename(self.fajl.get()),
                          nyomvonal=KC.vonalak(self.doc, self._beallitas()), kodszamozas=self.kodszam.get())
        except (OSError, K.Hiba, RuntimeError) as e:
            messagebox.showwarning("Kitűzés", f"A csomag nem készült el: {e}", parent=self)
            return
        self.allapot.set(f"Kitűzési csomag: {mappa} – {r['pontok']} pont, {len(r['fajlok'])} fájl (vezérlő-CSV, TXT, xlsx, "
                         "DXF, szkript, terepi vázlat).")
        if messagebox.askyesno("Kitűzés", f"A kitűzési csomag elkészült ({r['pontok']} pont):\n{mappa}\n\n"
                                          "Megnyissam a mappát?", parent=self):
            try:
                os.startfile(mappa)
            except OSError:
                pass

    # ------------------------------------------------------------------ előnézet
    def _kep(self, E, N):
        ce, cn, m = self.nezet
        return self.vaszon.winfo_width() / 2 + (E - ce) * m, self.vaszon.winfo_height() / 2 - (N - cn) * m

    def rajzol(self):
        c = self.vaszon
        c.delete("all")
        if not self.doc:
            c.create_text(c.winfo_width() / 2, c.winfo_height() / 2, text="A tervrajz és a kitűzendő pontok itt jelennek meg.",
                          fill=Z["halvany"], font=TM.BETU["alap"])
            return
        pts = self.pts
        w, h = max(c.winfo_width(), 100), max(c.winfo_height(), 100)
        if self.nezet is None:
            if pts:
                e0, e1 = min(p["E"] for p in pts), max(p["E"] for p in pts)
                n0, n1 = min(p["N"] for p in pts), max(p["N"] for p in pts)
                m = min((w - 60) / max(e1 - e0, 1), (h - 60) / max(n1 - n0, 1))
                self.nezet = ((e0 + e1) / 2, (n0 + n1) / 2, min(m, 40))
            else:
                self.nezet = (0, 0, 1)
        ki = {n for n, b in self.beall.items() if b["ki"]}
        db = 0
        for e in self.doc.modelspace():
            if e.dxf.layer not in ki or db > 20000:
                continue
            t = e.dxftype()
            try:
                if t == "LINE":
                    v = [e.dxf.start, e.dxf.end]
                elif t == "LWPOLYLINE":
                    v = list(e.get_points("xy"))
                elif t == "POLYLINE":
                    v = [x.dxf.location for x in e.vertices]
                else:
                    continue
            except Exception:
                continue
            xy = [k for p in v for k in self._kep(p[0], p[1])]
            if len(xy) >= 4:
                c.create_line(*xy, fill=Z["vonal2"])
                db += 1
        szin = {"gaz": "#f59e0b", "elektromos": "#ef4444", "viz": "#3b82f6", "csatorna": "#a16207", "tavkozles": "#a855f7",
                "tavho": "#f97316"}
        if self.kk_be.get() and self.kozmu:
            aktiv = {n: b for n, b in self.kozmu.items() if b["ki"]}
            db = 0
            for e in self.doc.modelspace():
                b = aktiv.get(e.dxf.layer)
                if not b or db > 30000:
                    continue
                try:
                    v = KK._vonal_pontok(e)
                except Exception:
                    continue
                if not v:
                    continue
                xy = [k for p in v for k in self._kep(p[0], p[1])]
                if len(xy) >= 4 and any(-50 < xy[i] < w + 50 and -50 < xy[i + 1] < h + 50 for i in range(0, len(xy), 2)):
                    c.create_line(*xy, fill=szin.get(b["fajta"], Z["vonal"]), dash=(3, 3) if b["vt"] == 0 else None)
                    db += 1
        jelolt = {self.pts[int(i)]["psz"] for i in self.ptabla.selection()} if self.ptabla.selection() else set()
        for p in pts:
            x, y = self._kep(p["E"], p["N"])
            if -10 < x < w + 10 and -10 < y < h + 10:
                sel = p["psz"] in jelolt
                r = 5 if sel else 3.5
                if p.get("fajta"):                     # keresztezési / védőtávolság-pont: rombusz a közmű színével
                    r += 1.5
                    c.create_polygon(x, y - r, x + r, y, x, y + r, x - r, y, fill=Z["hiba"] if sel else
                                     szin.get(p["fajta"], Z["kiemelo"]), outline=Z["szoveg"])
                else:
                    c.create_oval(x - r, y - r, x + r, y + r, fill=Z["hiba"] if sel else Z["kiemelo"], outline="")
                if len(pts) <= 400 or sel:
                    c.create_text(x + 6, y - 6, text=p["psz"], anchor="w", font=("Segoe UI", 8),
                                  fill=Z["szoveg"] if sel else Z["halvany"])

    def _gorget(self, ev):
        if not self.nezet:
            return
        ce, cn, m = self.nezet
        f = 1.25 if ev.delta > 0 else 0.8
        w, h = self.vaszon.winfo_width(), self.vaszon.winfo_height()
        E, N = ce + (ev.x - w / 2) / m, cn - (ev.y - h / 2) / m
        m2 = max(1e-4, min(m * f, 1e4))
        self.nezet = (E - (ev.x - w / 2) / m2, N + (ev.y - h / 2) / m2, m2)
        self.rajzol()

    def _huz(self, ev):
        ce, cn, m = self.nezet
        fx, fy = self._fog
        self.nezet = (ce - (ev.x - fx) / m, cn + (ev.y - fy) / m, m)
        self._fog = (ev.x, ev.y)
        self.rajzol()
