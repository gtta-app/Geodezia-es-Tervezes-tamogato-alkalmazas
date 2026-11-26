# -*- coding: utf-8 -*-
# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""„Geodéziai számítások” fül – a terepi mérések feldolgozásához szükséges számítások a Bemérési dokumentáció alkalmazásban.
Állományok (mérési jegyzőkönyv + koordinátajegyzék), térkép, számítási jegyzőkönyv, domborzatmodell, AI-segéd."""
import datetime, json, math, os, re, unicodedata
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import ai_beallitas as AI
import geo_mag as G
import geo_dtm as D
import geo_io as IO
import tema as TM

Z = TM.SZ                       # az aktuális téma színei (témaváltáskor helyben frissülnek)


def _szamok(s):
    return [x for x in re.split(r"[,;\s]+", str(s).strip()) if x]


def _ekezet_nelkul(s):
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn")


class Urlap(tk.Toplevel):
    """Általános adatbekérő ablak. mezok: [(fajta, kulcs, felirat, alapérték/választék)], fajta:
    pont | pontok | szam | szog | szoveg | valaszt | igen. A számnál az üres mező None."""
    def __init__(self, szulo, cim, mezok, pontlista=(), szog="DMS", sugo=None):
        super().__init__(szulo)
        self.title(cim)
        self.configure(bg=Z["kartya"], padx=20, pady=18)
        self.transient(szulo.winfo_toplevel())
        self.resizable(False, False)
        TM.cimsor(self, TM.sotet_e)
        self.eredmeny, self.mezok, self.v, self.szog = None, mezok, {}, szog
        if sugo:
            tk.Label(self, text=sugo, bg=Z["kartya"], fg=Z["halvany"], justify="left", wraplength=460,
                     font=TM.BETU["kicsi"]).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 10))
        elso = None
        for i, m in enumerate(mezok, start=1):
            fajta, kulcs, felirat = m[0], m[1], m[2]
            alap = m[3] if len(m) > 3 else ""
            if fajta == "igen":
                self.v[kulcs] = tk.BooleanVar(value=bool(alap))
                w = ttk.Checkbutton(self, text=felirat, variable=self.v[kulcs])
                w.grid(row=i, column=0, columnspan=2, sticky="w", pady=3)
                continue
            tk.Label(self, text=felirat, bg=Z["kartya"], fg=Z["szoveg"], font=TM.BETU["alap"]).grid(
                row=i, column=0, sticky="w", pady=3)
            if fajta == "valaszt":
                self.v[kulcs] = tk.StringVar(value=alap[0] if alap else "")
                w = ttk.Combobox(self, textvariable=self.v[kulcs], values=list(alap), state="readonly", width=34)
            elif fajta == "pont":
                self.v[kulcs] = tk.StringVar(value=alap if isinstance(alap, str) else "")
                w = ttk.Combobox(self, textvariable=self.v[kulcs], values=list(pontlista), width=34)
            else:
                self.v[kulcs] = tk.StringVar(value="" if alap is None else str(alap))
                w = ttk.Entry(self, textvariable=self.v[kulcs], width=37)
            w.grid(row=i, column=1, sticky="we", padx=(10, 0), pady=3)
            elso = elso or w
        g = tk.Frame(self, bg=Z["kartya"])
        g.grid(row=len(mezok) + 2, column=0, columnspan=2, sticky="e", pady=(16, 0))
        ttk.Button(g, text="Mégse", command=self.destroy).pack(side="right", padx=(6, 0))
        ttk.Button(g, text="Rendben", style="Accent.TButton", command=self._ok).pack(side="right")
        self.bind("<Return>", lambda e: self._ok())
        self.bind("<Escape>", lambda e: self.destroy())
        self.update_idletasks()
        x = szulo.winfo_rootx() + max(40, (szulo.winfo_width() - self.winfo_width()) // 2)
        y = szulo.winfo_rooty() + 80
        self.geometry(f"+{x}+{y}")
        if elso:
            elso.focus_set()
        self.grab_set()
        self.wait_window()

    def _ok(self):
        ki = {}
        try:
            for m in self.mezok:
                fajta, kulcs, felirat = m[0], m[1], m[2]
                x = self.v[kulcs].get()
                if fajta == "igen":
                    ki[kulcs] = bool(x)
                elif fajta == "szam":
                    ki[kulcs] = float(x.replace(",", ".")) if x.strip() else None
                elif fajta == "szog":
                    ki[kulcs] = G.szog_olvas(x, self.szog) if x.strip() else None
                elif fajta == "pontok":
                    ki[kulcs] = _szamok(x)
                else:
                    ki[kulcs] = x.strip()
        except ValueError:
            messagebox.showerror("Hibás érték", f"Nem értelmezhető: {felirat}", parent=self)
            return
        self.eredmeny = ki
        self.destroy()


class GeoLap(ttk.Frame):
    def __init__(self, szulo, app=None, ai_chat=None, felugyelet_fajl=None, adatmappa=None):
        super().__init__(szulo, padding=(0, 0, 0, 12))
        self.app, self.ai_chat, self.felugy_fajl, self.adatmappa = app, ai_chat, felugyelet_fajl, adatmappa or os.getcwd()
        self.adatmappa0 = self.adatmappa         # a program adatmappája (itt van a sablon\ceg.json)
        self.teruletek = []                      # a számított területek: (név, pontok, terület, kerület)
        self.P = G.Param()
        self.adatok, self.ad = [], None
        self.kijelolt = []                       # a kijelölt pontok a kattintás sorrendjében
        self.dtm = self.szintv = None
        self.vonalak = []                        # a térképen és a DXF-ben megjelenő törtvonalak (pl. sokszögvonal)
        self.nezet = None                        # (kp_E, kp_N, méretarány px/m)
        self.mutat = {"nev": tk.BooleanVar(value=True), "meres": tk.BooleanVar(value=True), "dtm": tk.BooleanVar(value=True)}
        self.varo_keres = None
        self._felulet()
        self.uj_allomany(csendes=True)

    # ================================================================ felület
    def _felulet(self):
        # ---- felső sáv: állomány-választó, állapot, dokumentáció
        sav = ttk.Frame(self)
        sav.pack(fill="x", pady=(0, 10))
        ttk.Label(sav, text="Állomány", style="Fej.TLabel").pack(side="left")
        self.valaszto = ttk.Combobox(sav, state="readonly", width=26)
        self.valaszto.pack(side="left", padx=(8, 0))
        self.valaszto.bind("<<ComboboxSelected>>", lambda e: self._valt(self.valaszto.current()))
        ttk.Button(sav, text="Megnyitás…", command=self.megnyit, padding=(10, 5)).pack(side="left", padx=(8, 0))
        ttk.Button(sav, text="Mentés", command=self.ment, padding=(10, 5)).pack(side="left", padx=(6, 0))
        ttk.Button(sav, text="Dokumentáció készítése", style="Accent.TButton", command=self.dokumentacio,
                   padding=(12, 5)).pack(side="right")
        self.allapot = tk.StringVar(value="")

        fo = ttk.Panedwindow(self, orient="horizontal")
        fo.pack(fill="both", expand=True)
        bal = ttk.Frame(fo, style="Card.TFrame", width=TM.P(232))
        jobb = ttk.Frame(fo)
        fo.add(bal, weight=0)
        fo.add(jobb, weight=1)
        self._muveleti_panel(bal)

        # ---- jobb oldal: fent a táblák és a térkép, alatta a számítási jegyzőkönyv (teljes szélességben)
        pw = ttk.Panedwindow(jobb, orient="vertical")
        pw.pack(fill="both", expand=True, padx=(8, 0))
        fent = ttk.Frame(pw)
        lent = ttk.Frame(pw, style="Card.TFrame")
        pw.add(fent, weight=3)
        pw.add(lent, weight=2)
        ttk.Label(fent, textvariable=self.allapot, style="Muted.TLabel").pack(anchor="w", pady=(0, 4))
        self.fulek = ttk.Notebook(fent)
        self.fulek.pack(fill="both", expand=True)

        f = ttk.Frame(self.fulek)
        self.fulek.add(f, text="Koordináták")
        osz = ("pont", "E", "N", "Z", "kod", "all", "mE", "mN", "mZ")
        self.coo = self._tabla(f, osz, ("Pontszám", "E (Y)", "N (X)", "Z", "Kód", "Állapot", "mE [mm]", "mN [mm]", "mZ [mm]"),
                               (90, 110, 110, 85, 100, 80, 70, 70, 70), ("pont", "kod", "all"))
        self.coo.bind("<<TreeviewSelect>>", self._coo_kijelol)
        self.coo.bind("<Double-1>", lambda ev: self._szerkeszt(ev, self.coo))

        f = ttk.Frame(self.fulek)
        self.fulek.add(f, text="Mérési jegyzőkönyv")
        osz = ("allas", "ih", "pont", "hz", "v", "ft", "vt", "dm", "jm", "kod")
        self.mer = self._tabla(f, osz, ("Álláspont", "Műszerm.", "Irányzott", "Vízsz. szög", "Zenitszög", "Ferde táv.",
                                        "Vízsz. táv.", "Mag.kül.", "Jelmag.", "Kód / tájékozás"),
                               (85, 70, 85, 100, 100, 85, 85, 80, 70, 150), ("allas", "pont", "kod"))
        self.mer.bind("<Double-1>", lambda ev: self._szerkeszt(ev, self.mer))

        f = ttk.Frame(self.fulek)
        self.fulek.add(f, text="Térkép")
        ts = ttk.Frame(f, style="Card.TFrame")
        ts.pack(fill="x", pady=4)
        ttk.Button(ts, text="Teljes nézet", command=self.teljes_nezet, padding=(8, 4)).pack(side="left", padx=(4, 6))
        ttk.Button(ts, text="Kijelölés törlése", command=self.kijeloles_torol, padding=(8, 4)).pack(side="left")
        for k, t in (("nev", "Pontszámok"), ("meres", "Mérési irányok"), ("dtm", "Domborzatmodell")):
            ttk.Checkbutton(ts, text=t, variable=self.mutat[k], command=self.rajzol).pack(side="left", padx=8)
        ttk.Label(f, text="Kattintás: kijelölés (sorrendben) · görgő: nagyítás · jobb gomb: mozgatás",
                  style="Muted.TLabel").pack(side="bottom", anchor="w", padx=6, pady=(2, 0))
        self.vaszon = TM.regisztral(tk.Canvas(f, highlightthickness=1), "vaszon")
        self.vaszon.pack(fill="both", expand=True)
        self.vaszon.bind("<Configure>", lambda e: self.rajzol())
        self.vaszon.bind("<Button-1>", self._kattint)
        self.vaszon.bind("<MouseWheel>", self._gorget)
        self.vaszon.bind("<ButtonPress-3>", lambda e: setattr(self, "_fog", (e.x, e.y)))
        self.vaszon.bind("<B3-Motion>", self._huz)

        fej = ttk.Frame(lent, style="Card.TFrame")
        fej.pack(fill="x", padx=10, pady=(8, 4))
        ttk.Label(fej, text="Számítási jegyzőkönyv", style="CardFej.TLabel").pack(side="left")
        ttk.Label(fej, text="a számítások eredménye ide kerül", style="CardMuted.TLabel").pack(side="left", padx=10)
        ttk.Button(fej, text="Mentés…", command=self.jk_ment, padding=(8, 3)).pack(side="right")
        ttk.Button(fej, text="Törlés", command=lambda: self.jk.delete("1.0", "end"), padding=(8, 3)).pack(side="right", padx=6)
        tf = ttk.Frame(lent, style="Card.TFrame")
        tf.pack(fill="both", expand=True, padx=(10, 4), pady=(0, 6))
        self.jk = TM.regisztral(tk.Text(tf, wrap="none", font=("Consolas", 9), relief="flat", padx=12, pady=8,
                                        highlightthickness=1, height=10), "szoveg")
        sb = ttk.Scrollbar(tf, command=self.jk.yview)
        sx = ttk.Scrollbar(tf, orient="horizontal", command=self.jk.xview)
        self.jk.configure(yscrollcommand=sb.set, xscrollcommand=sx.set)
        sb.pack(side="right", fill="y")
        sx.pack(side="bottom", fill="x")
        self.jk.pack(fill="both", expand=True)
        TM.ujrarajzolo(self._tema_cimkek)()
        TM.ujrarajzolo(self.rajzol)

    def _muveleti_panel(self, bal):
        """Bal oldali műveletpanel: a számítások témakörök szerint, lenyitható csoportokban; alul az AI-segéd."""
        bal.pack_propagate(False)
        ai = ttk.Frame(bal, style="Card.TFrame", padding=(12, 8, 12, 12))
        ai.pack(side="bottom", fill="x")
        ttk.Separator(bal).pack(side="bottom", fill="x")
        cim = ttk.Label(ai, text="GYORS PARANCS", style="Csoport.TLabel")
        cim.pack(anchor="w", pady=(0, 6))
        AI.figyel(lambda b, c=cim: c.config(text="AI-SEGÉD" if b else "GYORS PARANCS"))
        self.parancs = tk.StringVar()
        sor = ttk.Frame(ai, style="Card.TFrame")
        sor.pack(fill="x")
        e = ttk.Entry(sor, textvariable=self.parancs, width=8)
        e.pack(side="left", fill="x", expand=True)
        e.bind("<Return>", lambda ev: self.ai_parancs())
        self._helyorzo(e, "Mit számoljak?")
        ttk.Button(sor, text="Mehet", command=self.ai_parancs, padding=(8, 4)).pack(side="left", padx=(6, 0))
        ttk.Button(ai, text="Automatikus feldolgozás", command=self.automatikus, style="Muvelet.TButton").pack(
            fill="x", pady=(6, 0))
        fb = ttk.Button(ai, text="Külső felügyelet kérése", command=self.felugyelet_ker, style="Muvelet.TButton")
        fb.pack(fill="x")
        AI.figyel(lambda b, fb=fb: AI.mutat(fb, b))
        self.felugy_allapot = ttk.Label(ai, text="", style="CardMuted.TLabel", wraplength=TM.P(200))
        self.felugy_allapot.pack(anchor="w")

        keret = ttk.Frame(bal, style="Card.TFrame")
        keret.pack(fill="both", expand=True)
        cv = TM.regisztral(tk.Canvas(keret, highlightthickness=0, bd=0), "kartya_hatter")
        sb = ttk.Scrollbar(keret, command=cv.yview)
        cv.configure(yscrollcommand=sb.set)
        cv.pack(side="left", fill="both", expand=True)
        belso = ttk.Frame(cv, style="Card.TFrame", padding=(8, 8, 8, 8))
        ablak = cv.create_window(0, 0, window=belso, anchor="nw")

        def meret(_=None):
            cv.configure(scrollregion=(0, 0, belso.winfo_reqwidth(), belso.winfo_reqheight()))
            kell = belso.winfo_reqheight() > cv.winfo_height() > 1
            if kell and not sb.winfo_ismapped():
                sb.pack(side="right", fill="y", before=cv)
            elif not kell and sb.winfo_ismapped():
                sb.pack_forget()
                cv.yview_moveto(0)
        belso.bind("<Configure>", meret)
        cv.bind("<Configure>", lambda e: (cv.itemconfigure(ablak, width=e.width), meret()))

        def gorget(ev):
            if sb.winfo_ismapped():
                cv.yview_scroll(-1 if ev.delta > 0 else 1, "units")
        for w in (cv, belso):
            w.bind("<Enter>", lambda e: cv.bind_all("<MouseWheel>", gorget), add="+")
        cv.bind("<Leave>", lambda e: cv.unbind_all("<MouseWheel>"))

        self._csoport_nyitva = {}
        for cim, nyitva, tetelek in self._csoportok():
            fej = ttk.Label(belso, text=("▾  " if nyitva else "▸  ") + cim.upper(), style="Csoport.TLabel", cursor="hand2")
            fej.pack(fill="x", pady=(10, 2))
            tartalom = ttk.Frame(belso, style="Card.TFrame")
            for tet in tetelek:
                if tet is None:
                    ttk.Separator(tartalom).pack(fill="x", padx=10, pady=4)
                elif isinstance(tet[1], list):
                    gomb = ttk.Button(tartalom, text=tet[0] + "  ›", style="Muvelet.TButton")
                    gomb.configure(command=lambda g=gomb, m=self._menu(gomb, tet[1]):
                                   m.tk_popup(g.winfo_rootx() + g.winfo_width() - TM.P(6), g.winfo_rooty()))
                    gomb.pack(fill="x")
                else:
                    ttk.Button(tartalom, text=tet[0], command=tet[1], style="Muvelet.TButton").pack(fill="x")
            if nyitva:
                tartalom.pack(fill="x", after=fej)
            self._csoport_nyitva[cim] = nyitva

            def valt(_=None, c=cim, f=fej, t=tartalom):
                ny = not self._csoport_nyitva[c]
                self._csoport_nyitva[c] = ny
                f.configure(text=("▾  " if ny else "▸  ") + c.upper())
                if ny:
                    t.pack(fill="x", after=f)
                else:
                    t.pack_forget()
            fej.bind("<Button-1>", valt)

    def _tema_cimkek(self):
        """A táblák és a jegyzőkönyv színcímkéi az aktuális témából."""
        self.coo.tag_configure("elozetes", foreground=Z["figyelem"])
        self.mer.tag_configure("allas", background=Z["kiemelt_sor"], font=TM.BETU["felkover"])
        self.jk.tag_configure("hiba", foreground=Z["hiba"])
        self.jk.tag_configure("ai", foreground=Z["kiemelo"])
        e = getattr(self, "_helyorzo_mezo", None)
        if e is not None:
            e.configure(foreground=Z["halvany"] if e.get() == self._helyorzo_szoveg else Z["szoveg"])

    def _helyorzo(self, e, szoveg):
        def be(_=None):
            if e.get() == szoveg:
                e.delete(0, "end"); e.configure(foreground=Z["szoveg"])

        def ki(_=None):
            if not e.get():
                e.insert(0, szoveg); e.configure(foreground=Z["halvany"])
        e.bind("<FocusIn>", be); e.bind("<FocusOut>", ki)
        self._helyorzo_szoveg, self._helyorzo_mezo = szoveg, e
        ki()

    def _tabla(self, f, osz, cimek, szel, balra):
        t = ttk.Treeview(f, columns=osz, show="headings", selectmode="extended")
        for c, cim, w in zip(osz, cimek, szel):
            t.heading(c, text=cim)
            t.column(c, width=w, anchor="w" if c in balra else "e")
        sb = ttk.Scrollbar(f, command=t.yview)
        t.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        t.pack(fill="both", expand=True)
        return t

    def _menu(self, szulo, tetelek):
        m = TM.regisztral(tk.Menu(szulo, tearoff=0, font=TM.BETU["alap"], relief="flat", bd=1), "menu")
        for t in tetelek:
            if t is None:
                m.add_separator()
            elif isinstance(t[1], list):
                m.add_cascade(label=t[0], menu=self._menu(m, t[1]))
            else:
                m.add_command(label=t[0], command=t[1])
        return m

    def _csoportok(self):
        """A műveletpanel csoportjai: (cím, alapból nyitva, tételek). Tétel: (felirat, parancs) vagy (felirat, [altételek])."""
        r = lambda f: (lambda: self.regresszio(f))
        t = lambda f: (lambda: self.transzformal(f))
        return [
            ("Állomány", False, [
                ("Új állomány", self.uj_allomany), ("Megnyitás…", self.megnyit),
                ("Koordinátajegyzék beolvasása (oszlopelválasztó, tizedesjel)…", self.koord_beolvas),
                ("A bemérés pontjainak átvétele", self.bemeres_atvesz), None,
                ("Mentés (.geo/.coo állomány)", self.ment), ("Mentés másként…", lambda: self.ment(True)),
                ("Export", [("Koordinátajegyzék – CSV…", lambda: self.export("coo_csv")),
                            ("Koordinátajegyzék – EOV-fájl (.eov)…", lambda: self.export("geocalc")),
                            ("Mérési jegyzőkönyv – CSV…", lambda: self.export("mer_csv")),
                            ("HTML…", lambda: self.export("html")), ("RTF (Word)…", lambda: self.export("rtf")),
                            ("DXF…", lambda: self.export("dxf")), ("GNU Gama XML…", lambda: self.export("gama")),
                            ("KML…", lambda: self.export("kml")), ("GPX…", lambda: self.export("gpx"))]),
                None, ("Betöltöttek összevonása", self.osszevon), ("Bezárás", self.bezar),
                ("Számítási paraméterek…", self.parameterek)]),
            ("Adatok és ellenőrzés", False, [
                ("Új pont…", self.uj_pont), ("Új álláspont…", self.uj_allas), ("Új mérés…", self.uj_meres),
                ("Kijelölt sorok törlése", self.torol), None,
                ("Mérési jegyzőkönyv ellenőrzése", self.ell_meres), ("Koordinátajegyzék ellenőrzése", self.ell_coo),
                ("Statisztika", self.statisztika),
                ("Eltérés másik állománytól…", self.elteresek),
                ("Koordináták kezelése", [("E–N csere", lambda: self.csere("E", "N")),
                                          ("Előzetes → végleges koordináták", self.veglegesit), None,
                                          ("Előzetes koordináták törlése", lambda: self.koord_torol("elozetes")),
                                          ("Részletpontok koordinátáinak törlése", lambda: self.koord_torol("reszlet")),
                                          ("Minden koordináta törlése", lambda: self.koord_torol("mind")),
                                          ("Tájékozások törlése", self.taj_torol)])]),
            ("Alappontok", True, [
                ("Tájékozás (minden álláspont)", self.sz_tajekozas), ("Előzetes koordináták", self.sz_elozetes),
                ("Sokszögvonal…", self.sz_sokszog), ("Sokszögelési csomópont…", lambda: self.sz_csomopont(False)),
                ("Pontkapcsolások", [("Előmetszés…", self.sz_elometszes), ("Hátrametszés…", self.sz_hatrametszes),
                                     ("Ívmetszés…", self.sz_ivmetszes), ("Szabad álláspont…", self.sz_szabad),
                                     ("3D előmetszés…", lambda: self.sz_elometszes(True))]),
                ("Hálózatkiegyenlítés", [("Vízszintes hálózat", lambda: self.sz_kiegy("v")),
                                         ("Magassági (szintezési) hálózat", lambda: self.sz_kiegy("m")),
                                         ("Térbeli (3D) hálózat", lambda: self.sz_kiegy("3")),
                                         ("Egy pont kiegyenlítése…", lambda: self.sz_kiegy("p"))])]),
            ("Részletpontok, magasság", True, [
                ("Új részletpontok (poláris)", lambda: self.sz_reszlet(False)),
                ("Részletpontok újraszámítása", lambda: self.sz_reszlet(True)), None,
                ("Magasság…", self.sz_magassag), ("Trigonometriai magassági vonal…", self.sz_trig),
                ("Magassági csomópont…", lambda: self.sz_csomopont(True))]),
            ("Számítások", True, [
                ("Irányszög és távolság…", self.sz_irsz), ("Hossz…", self.sz_hossz), ("Terület…", self.sz_terulet),
                ("Egyenesek metszése…", self.sz_egyenes), ("Pont egyenesen…", self.sz_pont_egyenesen),
                ("Ívkitűzés…", self.sz_iv),
                ("Kitűzési adatok", [("Poláris kitűzés…", lambda: self.sz_kituzes(True)),
                                     ("Derékszögű kitűzés…", lambda: self.sz_kituzes(False))])]),
            ("Transzformáció, regresszió", False, [
                ("Transzformáció", [("4 paraméteres (Helmert)…", t("4")),
                                               ("3 paraméteres (méretarány nélkül)…", t("3")),
                                               ("Affin…", t("affin")), ("Másodfokú polinom…", t("poli2")),
                                               ("Harmadfokú polinom…", t("poli3")),
                                               ("Paraméterfájlból (.prm)…", self.transz_fajl)]),
                ("Magassági eltolás…", self.transz_mag),
                ("Regresszió", [("Egyenes", r("egyenes")), ("Párhuzamos egyenesek", r("parhuzamos")),
                                ("Kör", r("kor")), ("Sík", r("sik")), ("Vízszintes sík", r("vizszintes_sik")),
                                ("Függőleges sík", r("fuggoleges_sik")), ("Gömb", r("gomb"))])]),
            ("Domborzatmodell", False, [
                ("Létrehozás…", self.dtm_letrehoz), ("Szintvonalak…", self.dtm_szintvonal),
                ("Metszet (hossz-szelvény)…", self.dtm_metszet), ("Térfogat…", self.dtm_terfogat),
                ("Térfogat-különbség…", self.dtm_kulonbseg), ("Magasság interpolálása…", self.dtm_interpolal),
                ("Statisztika", self.dtm_stat),
                ("Export", [("DXF (3D lapok + szintvonalak)…", lambda: self.dtm_export("dxf")),
                            ("ESRI ASCII rács…", lambda: self.dtm_export("asc")),
                            ("LandXML…", lambda: self.dtm_export("landxml")),
                            ("X3D…", lambda: self.dtm_export("x3d")), ("KML…", lambda: self.dtm_export("kml"))]),
                ("Bezárás", self.dtm_bezar)]),
        ]

    # ================================================================ alapműveletek
    def ir(self, szoveg, cimke=None):
        self.jk.insert("end", szoveg.rstrip("\n") + "\n", cimke or ())
        self.jk.see("end")

    def futtat(self, fn, frissit=True):
        """Számítás futtatása jegyzőkönyvvel és hibakezeléssel. fn(jk) → bármi."""
        jk = G.Jk(self.P)
        try:
            er = fn(jk)
        except G.Hiba as e:
            if jk.sorok:
                self.ir(str(jk))
            self.ir(f"\nHiba: {e}", "hiba")
            messagebox.showwarning("Nem számítható", str(e), parent=self)
            return None
        except (KeyError, ValueError, ZeroDivisionError, IndexError) as e:
            self.ir(f"\nHiba: hiányzó vagy hibás adat ({type(e).__name__}: {e})", "hiba")
            messagebox.showwarning("Nem számítható", f"Hiányzó vagy hibás adat: {e}", parent=self)
            return None
        if jk.sorok:
            self.ir(str(jk))
        if frissit:
            self.frissit()
        return er if er is not None else True

    def ker(self, cim, mezok, sugo=None):
        return Urlap(self, cim, mezok, self.ad.pontok() if self.ad else (), self.P.szog, sugo).eredmeny

    def kij(self):
        return " ".join(self.kijelolt)

    def frissit(self, nezet=False):
        ad = self.ad
        self.valaszto["values"] = [a.nev for a in self.adatok]
        if ad in self.adatok:
            self.valaszto.current(self.adatok.index(ad))
        for t in (self.coo, self.mer):
            t.delete(*t.get_children())
        if not ad:
            return
        mm = lambda x: "" if x is None else f"{x * 1000:.1f}"
        f = lambda x: "" if x is None else f"{x:.{self.P.tizedes}f}"
        for p in sorted(ad.coo, key=G.rendez_kulcs):
            c = ad.coo[p]
            self.coo.insert("", "end", iid=p, tags=("elozetes",) if c.get("elozetes") else (),
                            values=(p, f(c.get("E")), f(c.get("N")), f(c.get("Z")), c.get("kod") or "",
                                    "" if c.get("E") is None else ("előzetes" if c.get("elozetes") else "végleges"),
                                    mm(c.get("mE")), mm(c.get("mN")), mm(c.get("mZ"))))
        sz = lambda a: G.szog_ir(a, self.P.szog)
        for i, a in enumerate(ad.allasok):
            self.mer.insert("", "end", iid=f"a{i}", tags=("allas",),
                            values=(a["id"], f(a.get("ih")), "", "", "", "", "", "", "",
                                    ("táj.: " + sz(a["ori"])) if a.get("ori") is not None else ""))
            for j, m in enumerate(a["mer"]):
                self.mer.insert("", "end", iid=f"m{i}_{j}",
                                values=("", "", m["id"], sz(m.get("hz")), sz(m.get("v")), f(m.get("ft")), f(m.get("vt")),
                                        f(m.get("dm") if m.get("dm") is not None else m.get("szint")), f(m.get("jm")),
                                        m.get("kod") or ""))
        s = ad.statisztika()
        self.allapot.set(f"{s['pontok']} pont ({s['ismert']} ismert) · {s['allaspontok']} álláspont · {s['meresek']} mérés"
                         + (f" · DTM: {len(self.dtm.t)} háromszög" if self.dtm else ""))
        if nezet or self.nezet is None:
            self.teljes_nezet()
        else:
            self.rajzol()

    def _valt(self, i):
        if 0 <= i < len(self.adatok):
            self.ad = self.adatok[i]
            self.kijelolt, self.vonalak, self.teruletek = [], [], []
            self.frissit(nezet=True)

    def _hozzaad(self, ad):
        nevek = {a.nev for a in self.adatok}
        alap, k = ad.nev, 2
        while ad.nev in nevek:
            ad.nev = f"{alap} ({k})"; k += 1
        if len(self.adatok) == 1 and not self.adatok[0].coo and not self.adatok[0].allasok:
            self.adatok.clear()                  # az üres kezdő állomány helyére
        self.adatok.append(ad)
        self.ad = ad
        self.kijelolt, self.vonalak, self.teruletek = [], [], []
        self.frissit(nezet=True)

    # ================================================================ Fájl
    def uj_allomany(self, csendes=False):
        self._hozzaad(G.Adat("új állomány"))
        if not csendes:
            self.ir("\nÚj, üres állomány.")

    def megnyit(self, utak=None):
        utak = utak or filedialog.askopenfilenames(
            parent=self, initialdir=self.adatmappa,
            filetypes=[("Geodéziai adatok", "*.geo *.coo *.gsi *.dmp *.csv *.txt *.dxf *.m5 *.jxl *.gts7 *.700 *.210 *.yxz "
                                            "*.rw5 *.raw *.mes *.sdr *.crd *.scr *.set *.nik *.job *.are *.gdt"),
                       ("Mérési és koordináta-állomány (geo/coo)", "*.geo *.coo"), ("Trimble (M5, JobXML)", "*.m5 *.jxl"),
                       ("Topcon (GTS-700, GTS-210, koordináták)", "*.gts7 *.700 *.210 *.yxz"),
                       ("Carlson SurvCE / TDS RW5", "*.rw5 *.raw"), ("FOIF", "*.mes"), ("Leica GSI", "*.gsi"),
                       ("Sokkia (SDR, SET)", "*.sdr *.crd *.scr *.set"), ("Nikon", "*.nik *.raw"),
                       ("Geodimeter / Geodat", "*.job *.are *.gdt"), ("Szöveg / CSV", "*.csv *.txt *.dmp"),
                       ("DXF", "*.dxf"), ("Minden fájl", "*.*")])
        for ut in utak:
            try:
                ad, megj = IO.betolt(ut, self.P.szog)
            except (G.Hiba, OSError, ValueError) as e:
                self.ir(f"\nNem tölthető be: {ut}\n  {e}", "hiba")
                messagebox.showwarning("Nem tölthető be", f"{os.path.basename(ut)}\n\n{e}", parent=self)
                continue
            self.adatmappa = os.path.dirname(ut)
            self._hozzaad(ad)
            s = ad.statisztika()
            self.ir(f"\nBetöltve: {ut}\n  {megj}; {s['pontok']} pont, {s['allaspontok']} álláspont, {s['meresek']} mérés")
        return self.ad

    def koord_beolvas(self, ut=None):
        """Koordinátajegyzék (txt/csv) beolvasása választható oszlopelválasztóval és tizedesjellel, előnézettel."""
        import koordinata_olvaso as KO
        ut = ut or filedialog.askopenfilename(parent=self, initialdir=self.adatmappa, title="Koordinátajegyzék",
                                              filetypes=[("Szöveg / CSV", "*.csv *.txt *.dmp"), ("Minden fájl", "*.*")])
        if not ut:
            return None
        v = KO.beallito_ablak(self, ut, *getattr(self, "_koord_formatum", ("auto", "auto")))
        if v is None:
            return None
        self._koord_formatum = v                       # csak az ablak alapértéke; a sima Megnyitás automatikus marad
        try:
            ad, megj = IO.coo_szoveg_olvas(ut, elvalaszto=v[0], tizedes=v[1])
        except (G.Hiba, OSError, ValueError) as e:
            messagebox.showwarning("Nem tölthető be", f"{os.path.basename(ut)}\n\n{e}", parent=self)
            return None
        self.adatmappa = os.path.dirname(ut)
        self._hozzaad(ad)
        self.ir(f"\nBetöltve: {ut}\n  koordinátajegyzék – {megj}; {len(ad.coo)} pont")
        return ad

    def bemeres_atvesz(self):
        pts = getattr(self.app, "pts", None)
        if not pts:
            messagebox.showinfo("Nincs betöltött bemérés", "Előbb a „Bemérési dokumentáció” fülön tölts be egy mérést.",
                                parent=self)
            return
        ad = G.Adat("bemérés")
        for p in pts:
            ad.beallit(p["psz"], p["y"], p["x"], p.get("z"), p.get("kod"))
        self._hozzaad(ad)
        self.ir(f"\nA bemérés {len(pts)} pontja átvéve (E = Y, N = X).")

    def ment(self, maskent=False):
        if not self.ad:
            return
        ut = self.ad.utvonal if self.ad.utvonal and self.ad.utvonal.lower().endswith(".geo") and not maskent else None
        ut = ut or filedialog.asksaveasfilename(parent=self, initialdir=self.adatmappa, initialfile=self.ad.nev,
                                                defaultextension=".geo", filetypes=[("Mérési állomány (geo)", "*.geo")])
        if ut:
            IO.geo_ir(self.ad, ut)
            self.ad.nev = os.path.splitext(os.path.basename(ut))[0]
            self.ir(f"\nMentve: {os.path.splitext(ut)[0]}.geo / .coo")
            self.frissit()

    def bezar(self):
        if self.ad in self.adatok:
            self.adatok.remove(self.ad)
        self.ad = self.adatok[-1] if self.adatok else None
        if not self.ad:
            self.uj_allomany(csendes=True)
        self.frissit(nezet=True)

    def osszevon(self):
        if len(self.adatok) < 2:
            messagebox.showinfo("Összevonás", "Legalább két betöltött állomány kell.", parent=self)
            return
        self._hozzaad(G.osszevon(self.adatok))
        self.ir(f"\nÖsszevonva {len(self.adatok) - 1} állomány: {len(self.ad.coo)} pont, {len(self.ad.allasok)} álláspont.")

    def export(self, mit):
        kit, tip = {"coo_csv": (".csv", "CSV"), "geocalc": (".eov", "GeoCalc koordinátafájl"), "mer_csv": (".csv", "CSV"), "html": (".html", "HTML"), "rtf": (".rtf", "RTF"),
                    "dxf": (".dxf", "DXF"), "gama": (".xml", "XML"), "kml": (".kml", "KML"), "gpx": (".gpx", "GPX")}[mit]
        ut = filedialog.asksaveasfilename(parent=self, initialdir=self.adatmappa, initialfile=self.ad.nev,
                                          defaultextension=kit, filetypes=[(tip, "*" + kit)])
        if not ut:
            return
        ad = self.ad
        try:
            if mit == "coo_csv":
                IO.coo_csv_ir(ad, ut, tiz=self.P.tizedes)
            elif mit == "geocalc":
                IO.geocalc_ir(ad, ut, tiz=max(3, self.P.tizedes))
            elif mit == "mer_csv":
                IO.meres_csv_ir(ad, ut, self.P.szog)
            elif mit in ("html", "rtf"):
                coo = [(p, IO._sz(c.get("E")), IO._sz(c.get("N")), IO._sz(c.get("Z")), c.get("kod") or "")
                       for p, c in sorted(ad.coo.items(), key=lambda x: G.rendez_kulcs(x[0]))]
                tablak = [("Koordinátajegyzék", ["Pontszám", "E (Y)", "N (X)", "Z", "Kód"], coo)]
                if ad.allasok:
                    tablak.append(("Mérési jegyzőkönyv", *IO.meres_tabla(ad, self.P.szog)))
                (IO.html_ir if mit == "html" else IO.rtf_ir)(ut, ad.nev, tablak, self.jk.get("1.0", "end").strip() or None)
            elif mit == "dxf":
                v = self.ker("DXF kimenet", [("szam", "betu", "Feliratmagasság [m]", 0.5),
                                             ("igen", "mag", "Magasságfeliratok", True),
                                             ("igen", "kod", "Pontkód szerinti rétegek", True),
                                             ("igen", "d3", "3D pontok", True), ("igen", "mer", "Mérési irányok", False),
                                             ("igen", "dtm", "Domborzatmodell (3D lapok)", bool(self.dtm)),
                                             ("szam", "szv", "Szintvonalköz [m] (üres = nincs)", None)])
                if not v:
                    return
                IO.dxf_ir(ad, ut, v["betu"] or 0.5, v["mag"], v["kod"], v["d3"], v["mer"], self.vonalak,
                          self.dtm if v["dtm"] else None, v["szv"])
            elif mit == "gama":
                IO.gama_xml_ir(ad, ut, self.P)
            elif mit == "kml":
                IO.kml_ir(ad, ut, self.vonalak)
            else:
                IO.gpx_ir(ad, ut)
        except (G.Hiba, OSError) as e:
            messagebox.showwarning("Export", str(e), parent=self)
            return
        self.ir(f"\nExport: {ut}" + ("  (EOV → WGS84 átszámítással, kb. 1 m pontossággal)" if mit in ("kml", "gpx") else ""))

    def statisztika(self):
        s = self.ad.statisztika()
        self.ir(f"\nStatisztika – {self.ad.nev}\n  Pontok: {s['pontok']} (ismert: {s['ismert']}, ismeretlen: {s['ismeretlen']}, "
                f"magassággal: {s['magassag']})\n  Álláspontok: {s['allaspontok']} (ismert: {s['ismert_allaspont']}), "
                f"álláspont-rekordok: {s['allas_rekord']}, tájékozott: {s['tajekozott']}\n  Mérések: {s['meresek']}\n"
                f"  Betöltött állományok: {len(self.adatok)}")

    def parameterek(self):
        P = self.P
        v = self.ker("Számítási paraméterek", [
            ("valaszt", "szog", "Szögegység", [P.szog] + [x for x in ("DMS", "GON", "DEG") if x != P.szog]),
            ("szam", "tizedes", "Tizedesjegyek", P.tizedes), ("szam", "std_irany", "Iránymérés középhibája [\"]", P.std_irany),
            ("szam", "std_tav1", "Távmérés középhibája – állandó [mm]", P.std_tav1),
            ("szam", "std_tav2", "Távmérés középhibája – szorzó [mm/km]", P.std_tav2),
            ("szam", "std_szint", "Szintezés középhibája [mm/km]", P.std_szint),
            ("szam", "vet_red", "Vetületi redukció [mm/km]", P.vet_red),
            ("szam", "atl_mag", "Átlagos magasság a redukcióhoz [m] (0 = nincs)", P.atl_mag),
            ("szam", "tav_hatar", "Irány-súlyozás távolsághatára [m] (0 = nincs)", P.tav_hatar),
            ("szam", "konf", "Megbízhatósági szint (0–1)", P.konf),
            ("igen", "refrakcio", "Földgörbület és refrakció 400 m fölött", P.refrakcio)],
            "DMS: fok-perc-másodperc (ddd-mm-ss), GON: újfok, DEG: tizedes fok. A szögegység a beolvasásra és a kiírásra is érvényes.")
        if v:
            for k, x in v.items():
                if x is not None:
                    setattr(P, k, int(x) if k == "tizedes" else x)
            self.frissit()

    def dokumentacio(self):
        """A munka dokumentációja: műszaki leírás, mérési jegyzőkönyv, koordinátajegyzék (Word + Excel), számítási
        jegyzőkönyv, területkimutatás, mérési vázlat (DXF)."""
        import geo_dok
        ad = self.ad
        if not ad or not (ad.coo or ad.allasok):
            messagebox.showinfo("Dokumentáció", "Nincs miből dokumentációt készíteni: az állomány üres.", parent=self)
            return
        ceg = {}
        for mappa in (os.path.join(self.adatmappa0, "sablon"), os.path.join(os.path.dirname(os.path.abspath(__file__)), "sablon")):
            try:
                with open(os.path.join(mappa, "ceg.json"), encoding="utf-8-sig") as f:
                    ceg = json.load(f)
                break
            except (OSError, ValueError):
                pass
        elozo = getattr(self, "_dok_adat", {})
        mezo = lambda k: (self.app.v[k].get() if self.app and k in getattr(self.app, "v", {}) else "")
        v = self.ker("Dokumentáció készítése", [
            ("szoveg", "munka", "A munka megnevezése", elozo.get("munka") or mezo("projekt") or ad.nev),
            ("szoveg", "hely", "Helyszín (település, hrsz.)", elozo.get("hely") or mezo("hely") or mezo("telepules")),
            ("szoveg", "munkaszam", "Munkaszám", elozo.get("munkaszam") or mezo("munkaszam")),
            ("szoveg", "megrendelo", "Megrendelő", elozo.get("megrendelo") or ceg.get("megrendelo", "")),
            ("szoveg", "keszito", "Készítette", elozo.get("keszito") or ceg.get("bemero", "")),
            ("szoveg", "ellenor", "Ellenőrizte (nem kötelező)", elozo.get("ellenor") or ceg.get("minosegtanusito", "")),
            ("szoveg", "kelt", "Kelt (ÉÉÉÉ.HH.NN)", datetime.date.today().strftime("%Y.%m.%d")),
            ("szoveg", "meres_ideje", "A mérés ideje", elozo.get("meres_ideje") or str(ad.par.get(51, ""))),
            ("szoveg", "muszer", "Műszer", elozo.get("muszer") or ceg.get("muszer", "") or str(ad.par.get(55, ""))),
            ("valaszt", "vetulet", "Vízszintes rendszer", [elozo.get("vetulet") or "EOV", "helyi rendszer", "UTM"]),
            ("valaszt", "magassagi", "Magassági rendszer", [elozo.get("magassagi") or "EOMA (Balti)", "helyi magasság"]),
            ("szoveg", "megjegyzes", "Megjegyzés a műszaki leírásba", elozo.get("megjegyzes", "")),
            ("igen", "leiras", "Műszaki leírás", True), ("igen", "meres", "Mérési jegyzőkönyv", bool(ad.allasok)),
            ("igen", "coo", "Koordinátajegyzék (Word)", True), ("igen", "xlsx", "Koordinátajegyzék (Excel)", True),
            ("igen", "szamitas", "Számítási jegyzőkönyv", True), ("igen", "terulet", "Területkimutatás", bool(self.teruletek)),
            ("igen", "vazlat", "Mérési vázlat (DXF)", True),
            ("igen", "teljes", "Teljes dokumentáció egy fájlban (előlappal, nyomtatáshoz)", True),
            ("igen", "pdf", "PDF-változat is (a Word készíti el)", geo_dok.word_van())],
            "A munkarészek külön Word-fájlokba kerülnek. A számítási jegyzőkönyvbe a jobb oldali jegyzőkönyv tartalma kerül; "
            "a területkimutatásba a Számítások → Terület menüben számolt területek.")
        if not v:
            return
        try:
            kelt = datetime.datetime.strptime(v["kelt"].strip().rstrip("."), "%Y.%m.%d").date()
        except ValueError:
            messagebox.showwarning("Dokumentáció", "A keltezés formátuma: ÉÉÉÉ.HH.NN (pl. 2026.11.16).", parent=self)
            return
        self._dok_adat = v
        ki = filedialog.askdirectory(parent=self, initialdir=self.adatmappa, title="A dokumentáció mappája")
        if not ki:
            return
        adat = {**v, "kelt": kelt, "ceg": ceg.get("ceg", ""), "ceg_cim": ceg.get("ceg_cim", ""),
                "kelt_hely": ceg.get("kelt_hely", "")}
        reszek = [k for k in ("leiras", "meres", "coo", "xlsx", "szamitas", "terulet", "vazlat", "teljes") if v[k]]
        if v["pdf"] and not geo_dok.word_van():
            messagebox.showinfo("Dokumentáció", "A PDF-változathoz Word kell, de nem találom a gépen – csak Word-fájlok készülnek.",
                                parent=self)
            v["pdf"] = False
        self.config(cursor="watch")
        self.update_idletasks()
        try:
            kesz = geo_dok.keszit(ad, self.P, adat, ki, self.jk.get("1.0", "end"), self.vonalak, self.dtm, self.teruletek,
                                  reszek, pdf=v["pdf"])
        except (G.Hiba, OSError) as e:
            messagebox.showwarning("Dokumentáció", f"Nem készült el: {e}", parent=self)
            return
        finally:
            self.config(cursor="")
        self.ir("\nDokumentáció elkészült:\n" + "\n".join("  " + k for k in kesz), "ai")
        if messagebox.askyesno("Dokumentáció", f"{len(kesz)} fájl készült ide:\n{ki}\n\nMegnyissam a mappát?", parent=self):
            try:
                os.startfile(ki)
            except OSError:
                pass

    # ================================================================ Szerkesztés
    def uj_pont(self):
        v = self.ker("Új pont", [("szoveg", "p", "Pontszám"), ("szam", "E", "E (Y)"), ("szam", "N", "N (X)"),
                                 ("szam", "Z", "Z (magasság)"), ("szoveg", "kod", "Kód")])
        if v and v["p"]:
            if (v["E"] is None) != (v["N"] is None):
                messagebox.showwarning("Új pont", "Az E és az N koordinátát együtt kell megadni.", parent=self)
                return
            self.ad.beallit(v["p"], v["E"], v["N"], v["Z"], v["kod"] or None)
            self.ad.coo.setdefault(v["p"], {})
            self.frissit()

    def uj_allas(self):
        v = self.ker("Új álláspont", [("pont", "p", "Álláspont száma"), ("szam", "ih", "Műszermagasság [m]")])
        if v and v["p"]:
            self.ad.uj_allas(v["p"], v["ih"])
            self.frissit()
            self.fulek.select(1)

    def uj_meres(self):
        if not self.ad.allasok:
            messagebox.showinfo("Új mérés", "Előbb vegyél fel egy álláspontot.", parent=self)
            return
        s = self.mer.selection()
        i = int(re.match(r"[am](\d+)", s[0]).group(1)) if s else len(self.ad.allasok) - 1
        a = self.ad.allasok[i]
        v = self.ker(f"Új mérés – álláspont: {a['id']}", [
            ("pont", "p", "Irányzott pont"), ("szog", "hz", "Vízszintes szög"), ("szog", "v", "Zenitszög"),
            ("szam", "ft", "Ferde távolság [m]"), ("szam", "vt", "Vízszintes távolság [m]"),
            ("szam", "dm", "Magasságkülönbség [m]"), ("szam", "jm", "Jelmagasság [m]"), ("szoveg", "kod", "Kód")],
            f"Szögek: {self.P.szog} (DMS-nél pl. 123-45-06). Az üres mezők kimaradnak.")
        if v and v["p"]:
            m = {"id": v["p"]}
            m.update({k: v[k] for k in ("hz", "v", "ft", "vt", "dm", "jm") if v[k] is not None})
            if v["kod"]:
                m["kod"] = v["kod"]
            a["mer"].append(m)
            self.frissit()
            self.fulek.select(1)

    def torol(self):
        if self.fulek.index("current") == 1:
            sel = sorted(self.mer.selection(), reverse=True)
            for s in [x for x in sel if x.startswith("m")]:
                i, j = map(int, s[1:].split("_"))
                del self.ad.allasok[i]["mer"][j]
            for s in [x for x in sel if x.startswith("a")]:
                del self.ad.allasok[int(s[1:])]
        else:
            for p in self.coo.selection() or self.kijelolt:
                self.ad.coo.pop(p, None)
            self.kijelolt = []
        self.frissit()

    def _szerkeszt(self, ev, t):
        sor, oszl = t.identify_row(ev.y), t.identify_column(ev.x)
        if not sor or not oszl:
            return
        k = t["columns"][int(oszl[1:]) - 1]
        if (t is self.coo and k in ("all", "mE", "mN", "mZ")) or \
                (t is self.mer and ((sor.startswith("a") and k not in ("allas", "ih")) or (sor.startswith("m") and k in ("allas", "ih")))):
            return
        x, y, w, h = t.bbox(sor, oszl)
        e = ttk.Entry(t)
        e.insert(0, t.set(sor, k))
        e.select_range(0, "end")
        e.place(x=x, y=y, width=w, height=h)
        e.focus_set()

        def kesz(_=None):
            uj = e.get().strip()
            e.destroy()
            try:
                self._cella(t, sor, k, uj)
            except ValueError:
                messagebox.showwarning("Hibás érték", f"Nem értelmezhető: {uj}", parent=self)
            self.frissit()
        e.bind("<Return>", kesz)
        e.bind("<FocusOut>", kesz)
        e.bind("<Escape>", lambda _: e.destroy())

    def _cella(self, t, sor, k, uj):
        szam = lambda s: float(s.replace(",", ".")) if s else None
        ad = self.ad
        if t is self.coo:
            c = ad.coo[sor]
            if k == "pont":
                if uj and uj != sor and uj not in ad.coo:
                    ad.coo[uj] = ad.coo.pop(sor)
            elif k == "kod":
                c["kod"] = uj or None
            else:
                c[k] = szam(uj)
                if k in ("E", "N") and c.get(k) is not None:
                    c["elozetes"] = False
        elif sor.startswith("a"):
            a = ad.allasok[int(sor[1:])]
            if k == "allas" and uj:
                a["id"] = uj
            elif k == "ih":
                a["ih"] = szam(uj)
        else:
            i, j = map(int, sor[1:].split("_"))
            m = ad.allasok[i]["mer"][j]
            if k == "pont":
                if uj:
                    m["id"] = uj
            elif k == "kod":
                m["kod"] = uj or None
            elif k in ("hz", "v"):
                m[k] = G.szog_olvas(uj, self.P.szog) if uj else None
            else:
                m[k] = szam(uj)

    def ell_meres(self):
        h = G.jegyzokonyv_ellenorzes(self.ad)
        self.ir("\nMérési jegyzőkönyv ellenőrzése\n" + ("\n".join("  " + x for x in h) if h else "  Nem találtam hibát."))

    def ell_coo(self):
        h = G.koordinata_ellenorzes(self.ad)
        self.ir("\nKoordinátajegyzék ellenőrzése\n" + ("\n".join("  " + x for x in h) if h else "  Nem találtam hibát."))

    def _masik(self, cim):
        """Másik betöltött állomány kiválasztása (vagy fájlból)."""
        nevek = [a.nev for a in self.adatok if a is not self.ad] + ["– fájlból…"]
        v = self.ker(cim, [("valaszt", "a", "Másik állomány", nevek)])
        if not v:
            return None
        if v["a"] == "– fájlból…":
            ut = filedialog.askopenfilename(parent=self, initialdir=self.adatmappa)
            if not ut:
                return None
            try:
                return IO.betolt(ut, self.P.szog)[0]
            except (G.Hiba, OSError, ValueError) as e:
                messagebox.showwarning("Nem tölthető be", str(e), parent=self)
                return None
        return next(a for a in self.adatok if a.nev == v["a"])

    def elteresek(self):
        m = self._masik("Koordináta-különbségek")
        if not m:
            return
        l = G.koordinata_elteresek(self.ad, m)
        f = lambda x: "         " if x is None else f"{x:9.3f}"
        self.ir(f"\nKoordináta-különbségek: {m.nev} − {self.ad.nev}\n  Pont               dE        dN        dZ   vízszintes\n"
                + "\n".join(f"  {p:<12}{f(a)} {f(b)} {f(c)} {f(d)}" for p, a, b, c, d in l)
                + (f"\n  {len(l)} közös pont, legnagyobb vízszintes eltérés: {max((x[4] or 0) for x in l):.3f} m" if l else "\n  Nincs közös pont."))

    def csere(self, a, b):
        for c in self.ad.coo.values():
            c[a], c[b] = c.get(b), c.get(a)
        self.ir(f"\n{a}–{b} koordináták felcserélve.")
        self.frissit(nezet=True)

    def veglegesit(self):
        n = sum(1 for c in self.ad.coo.values() if c.get("elozetes"))
        for c in self.ad.coo.values():
            c["elozetes"] = False
        self.ir(f"\nElőzetes → végleges: {n} pont.")
        self.frissit()

    def koord_torol(self, mit):
        allt = {a["id"] for a in self.ad.allasok}
        if mit == "mind" and not messagebox.askyesno("Koordináták törlése", "Minden koordináta törlődik az állományból. Folytatod?",
                                                      parent=self):
            return
        n = 0
        for p, c in self.ad.coo.items():
            if mit == "mind" or (mit == "elozetes" and c.get("elozetes")) or \
                    (mit == "reszlet" and p not in allt and any(m["id"] == p for a in self.ad.allasok for m in a["mer"])):
                for k in ("E", "N", "Z", "mE", "mN", "mZ", "elozetes"):
                    c.pop(k, None)
                n += 1
        self.ir(f"\nKoordináták törölve: {n} pont.")
        self.frissit()

    def taj_torol(self):
        for a in self.ad.allasok:
            a.pop("ori", None)
        self.ir("\nA tájékozási szögek törölve.")
        self.frissit()

    # ================================================================ Számítás
    def sz_tajekozas(self):
        def f(jk):
            n = G.tajekozas_mind(self.ad, jk)
            jk(f"\n{n} álláspont tájékozva a(z) {len(self.ad.allasok)} közül.")
        self.futtat(f)

    def sz_irsz(self):
        v = self.ker("Irányszög és távolság", [("pont", "a", "Kezdőpont", self.kijelolt[0] if self.kijelolt else ""),
                                               ("pontok", "b", "Végpont(ok)", " ".join(self.kijelolt[1:]))])
        if not v:
            return

        def f(jk):
            A = self.ad.kell(v["a"])
            jk.cim(f"Irányszög és távolság számítása [{v['a']}]")
            jk("  Pont           Irányszög     Vízsz. táv.   Ferde táv.    Zenitszög    Mag.kül.")
            for p in v["b"]:
                B = self.ad.kell(p)
                d = G.tav(A, B)
                if A.get("Z") is not None and B.get("Z") is not None:
                    dz = B["Z"] - A["Z"]
                    t = f"{jk.k(math.hypot(d, dz))} {jk.sz(math.atan2(d, dz))} {jk.k(dz, 10)}"
                else:
                    t = ""
                jk(f"  {p:<12}{jk.sz(G.irsz(A, B))} {jk.k(d)} {t}")
        self.futtat(f, False)

    def sz_reszlet(self, mind):
        self.futtat(lambda jk: jk(f"\n{G.reszletpontok(self.ad, self.P, jk, mind)} pont számítva."))

    def _taj_irany(self, allas, cel):
        """Tájékozott irányszög az állásponton a célra (mérésből)."""
        a, m = G._irany(self.ad, allas, cel)
        if a.get("ori") is None:
            G.tajekozas(self.ad, a)
        return a, m, G.norm(a["ori"] + m["hz"])

    def sz_elometszes(self, harom_d=False):
        k = self.kijelolt
        v = self.ker("3D előmetszés" if harom_d else "Előmetszés", [
            ("pont", "p", "Új pont", k[2] if len(k) > 2 else ""), ("pont", "a", "1. álláspont", k[0] if k else ""),
            ("pont", "b", "2. álláspont", k[1] if len(k) > 1 else "")],
            "Mindkét állásponton kell irány az új pontra és legalább egy ismert pontra (a tájékozáshoz)."
            + (" A magasság a zenitszögekből, a számított távolsággal készül." if harom_d else ""))
        if not v:
            return

        def f(jk):
            ad = self.ad
            (a1, m1, d1), (a2, m2, d2) = self._taj_irany(v["a"], v["p"]), self._taj_irany(v["b"], v["p"])
            A, B = ad.kell(v["a"]), ad.kell(v["b"])
            E, N = G.elometszes(A, d1, B, d2)
            Z = None
            if harom_d:
                zs = []
                for S, a, m in ((A, a1, m1), (B, a2, m2)):
                    if S.get("Z") is not None and m.get("v") is not None:
                        zs.append(S["Z"] + (a.get("ih") or 0) + math.hypot(E - S["E"], N - S["N"]) / math.tan(m["v"]) - (m.get("jm") or 0))
                Z = sum(zs) / len(zs) if zs else None
            ad.beallit(v["p"], E, N, Z)
            jk.cim(f"Előmetszés számítása tájékozott irányértékekkel [{v['p']}]")
            jk(f"  {v['a']:<10} irányszög {jk.sz(d1)}\n  {v['b']:<10} irányszög {jk.sz(d2)}")
            jk(f"  Metszési szög: {jk.sz(abs(G.kis(d1 - d2))).strip()}")
            jk(f"  E = {E:.{self.P.tizedes}f}   N = {N:.{self.P.tizedes}f}" + (f"   Z = {Z:.3f}" if Z is not None else ""))
        self.futtat(f)

    def sz_hatrametszes(self):
        v = self.ker("Hátrametszés", [("pont", "p", "Álláspont (új pont)", self.kijelolt[0] if self.kijelolt else ""),
                                      ("pontok", "c", "Három ismert pont (üres = az első három)", " ".join(self.kijelolt[1:4]))])
        if not v:
            return

        def f(jk):
            ad = self.ad
            al = ad.allas_keres(v["p"])
            if not al:
                raise G.Hiba(f"A(z) {v['p']} ponton nincs álláspont a jegyzőkönyvben.")
            a = al[0]
            ism = [m for m in a["mer"] if m.get("hz") is not None and ad.pont(m["id"], False) and (not v["c"] or m["id"] in v["c"])]
            if len(ism) < 3:
                raise G.Hiba("A hátrametszéshez három ismert pontra kell irány.")
            m = ism[:3]
            E, N = G.hatrametszes(*(ad.pont(x["id"]) for x in m), *(x["hz"] for x in m))
            ad.beallit(v["p"], E, N)
            jk.cim(f"Hátrametszés számítása [{v['p']}]")
            for x in m:
                jk(f"  {x['id']:<10} irányérték {jk.sz(x['hz'])}")
            jk(f"  E = {E:.{self.P.tizedes}f}   N = {N:.{self.P.tizedes}f}")
            G.tajekozas(ad, a, jk)
        self.futtat(f)

    def sz_ivmetszes(self):
        k = self.kijelolt
        v = self.ker("Ívmetszés", [("pont", "p", "Új pont", k[2] if len(k) > 2 else ""), ("pont", "a", "1. ismert pont", k[0] if k else ""),
                                   ("pont", "b", "2. ismert pont", k[1] if len(k) > 1 else ""),
                                   ("szam", "ta", "Távolság az 1. ponttól (üres = mérésből)", None),
                                   ("szam", "tb", "Távolság a 2. ponttól (üres = mérésből)", None),
                                   ("valaszt", "o", "Az új pont az 1→2 iránytól", ["balra", "jobbra"])])
        if not v:
            return

        def f(jk):
            ad = self.ad
            A, B = ad.kell(v["a"]), ad.kell(v["b"])
            ta = v["ta"] or G._kozeptav(ad, v["a"], v["p"], self.P)
            tb = v["tb"] or G._kozeptav(ad, v["b"], v["p"], self.P)
            E, N = G.ivmetszes(A, ta, B, tb)[0 if v["o"] == "balra" else 1]
            ad.beallit(v["p"], E, N)
            jk.cim(f"Ívmetszés számítása [{v['p']}]")
            jk(f"  {v['a']:<10} távolság {jk.k(ta)}\n  {v['b']:<10} távolság {jk.k(tb)}")
            jk(f"  E = {E:.{self.P.tizedes}f}   N = {N:.{self.P.tizedes}f}   ({v['o']} az {v['a']}→{v['b']} iránytól)")
        self.futtat(f)

    def sz_szabad(self):
        v = self.ker("Szabad álláspont", [("pont", "p", "Álláspont", self.kijelolt[0] if self.kijelolt else "")],
                     "Legalább két ismert pontra kell irány és távolság az állásponton.")
        if not v:
            return

        def f(jk):
            ad = self.ad
            al = ad.allas_keres(v["p"])
            if not al:
                raise G.Hiba(f"A(z) {v['p']} ponton nincs álláspont a jegyzőkönyvben.")
            E, N, o, h = G.szabad_allaspont(ad, al[0], self.P)
            ad.beallit(v["p"], E, N)
            al[0]["ori"] = o
            jk.cim(f"Szabad álláspont számítása [{v['p']}]")
            jk(f"  E = {E:.{self.P.tizedes}f}   N = {N:.{self.P.tizedes}f}   tájékozási szög: {jk.sz(o).strip()}")
            jk("  Maradék ellentmondások az ismert pontokon [m]: " + ", ".join(f"{x[2]:.3f}" for x in h))
            try:
                Z = G.magassag_szamitas(ad, v["p"], self.P)
                ad.beallit(v["p"], Z=Z)
                jk(f"  Z = {Z:.3f}")
            except G.Hiba:
                pass
        self.futtat(f)

    def sz_magassag(self):
        v = self.ker("Magasság", [("pontok", "p", "Pont(ok)", self.kij())])
        if v:
            def f(jk):
                for p in v["p"]:
                    self.ad.beallit(p, Z=G.magassag_szamitas(self.ad, p, self.P, jk))
            self.futtat(f)

    def sz_sokszog(self):
        v = self.ker("Sokszögvonal", [("pontok", "p", "A vonal pontjai sorrendben", self.kij())],
                     "Add meg a pontokat a kezdőponttól a végpontig (zárt vonalnál az első pont a végén is szerepeljen). "
                     "A típust – mindkét végén tájékozott, csatlakozó, beillesztett, szabad, zárt – az adatokból állapítom meg. "
                     "A térképen kattintással is kijelölheted a pontokat.")
        if v and v["p"]:
            if self.futtat(lambda jk: G.sokszogvonal(self.ad, v["p"], self.P, jk)):
                self.vonalak.append(list(v["p"]))
                self.rajzol()

    def sz_trig(self):
        v = self.ker("Trigonometriai magassági vonal", [("pontok", "p", "A vonal pontjai sorrendben", self.kij())])
        if v and v["p"]:
            self.futtat(lambda jk: G.trig_vonal(self.ad, v["p"], self.P, jk))

    def sz_csomopont(self, magassagi):
        v = self.ker("Magassági csomópont" if magassagi else "Sokszögelési csomópont",
                     [("szoveg", "v", "Vonalak (pontosvesszővel elválasztva)")],
                     "Legalább három vonal, mindegyik ismert pontból indul és ugyanabban a csomópontban végződik.\n"
                     "Például:  101 1 2 CS; 102 5 6 CS; 103 8 CS")
        if v and v["v"]:
            vonalak = [_szamok(x) for x in v["v"].split(";") if x.strip()]
            fn = G.trig_csomopont if magassagi else G.sokszog_csomopont
            self.futtat(lambda jk: fn(self.ad, vonalak, self.P, jk))

    def sz_elozetes(self):
        self.futtat(lambda jk: G.elozetes_koordinatak(self.ad, self.P, jk))

    def sz_kiegy(self, mit):
        if mit == "p":
            v = self.ker("Egy pont kiegyenlítése", [("pont", "p", "Pont", self.kijelolt[0] if self.kijelolt else "")])
            if v and v["p"]:
                self.futtat(lambda jk: G.pont_kiegyenlites(self.ad, v["p"], self.P, jk))
            return
        v = self.ker("Hálózatkiegyenlítés", [("pontok", "ism", "Ismeretlen pontok (üres = az előzetes koordinátájúak)", self.kij()),
                                             ("pontok", "fix", "Adott (fix) pontok (üres = a többi)", "")],
                     "Ha egyik mező sincs kitöltve, az előzetes koordinátájú pontok lesznek az ismeretlenek. "
                     "Ha nincs adott pont, szabad hálózatként számolok.")
        if v is None:
            return
        fn = {"v": G.kiegyenlites_vizszintes, "m": G.kiegyenlites_magassagi, "3": G.kiegyenlites_3d}[mit]
        self.futtat(lambda jk: fn(self.ad, self.P, jk, v["ism"] or None, v["fix"] or None))

    def _ment_pont(self, nev, E, N, Z=None):
        if nev:
            self.ad.beallit(nev, E, N, Z)

    def sz_egyenes(self):
        k = self.kijelolt + [""] * 4
        v = self.ker("Egyenesek metszése", [("pont", "a", "1. egyenes – 1. pont", k[0]), ("pont", "b", "1. egyenes – 2. pont", k[1]),
                                            ("pont", "c", "2. egyenes – 1. pont", k[2]), ("pont", "d", "2. egyenes – 2. pont", k[3]),
                                            ("szoveg", "n", "Új pont száma (üres = nem tárolom)")])
        if not v:
            return

        def f(jk):
            ad = self.ad
            E, N = G.egyenes_metszes(*(ad.kell(v[x]) for x in "abcd"))
            self._ment_pont(v["n"], E, N)
            jk.cim("Egyenesek metszése")
            jk(f"  {v['a']}–{v['b']} és {v['c']}–{v['d']}:   E = {E:.{self.P.tizedes}f}   N = {N:.{self.P.tizedes}f}"
               + (f"   → {v['n']}" if v["n"] else ""))
        self.futtat(f)

    def sz_pont_egyenesen(self):
        k = self.kijelolt + [""] * 2
        v = self.ker("Pont egyenesen", [("pont", "a", "Kezdőpont", k[0]), ("pont", "b", "Végpont", k[1]),
                                        ("szam", "t", "Távolság a kezdőponttól [m]", 0), ("szam", "m", "Merőleges (jobbra +) [m]", 0),
                                        ("szam", "h", "Az egyenes mért hossza (üres = nincs méretarány)", None),
                                        ("szoveg", "n", "Új pont száma (üres = nem tárolom)")])
        if not v:
            return

        def f(jk):
            E, N = G.pont_egyenesen(self.ad.kell(v["a"]), self.ad.kell(v["b"]), v["t"] or 0.0, v["m"] or 0.0, v["h"])
            self._ment_pont(v["n"], E, N)
            jk.cim("Koordináták számítása derékszögű méretekből")
            jk(f"  {v['a']}–{v['b']}, abszcissza {v['t'] or 0:.3f}, ordináta {v['m'] or 0:.3f}:"
               f"   E = {E:.{self.P.tizedes}f}   N = {N:.{self.P.tizedes}f}" + (f"   → {v['n']}" if v["n"] else ""))
        self.futtat(f)

    def sz_hossz(self):
        v = self.ker("Hossz", [("pontok", "p", "Pontok sorrendben", self.kij())])
        if not v:
            return

        def f(jk):
            l, s = G.hossz([self.ad.kell(p) for p in v["p"]])
            jk.cim("Hosszszámítás")
            for i, d in enumerate(l):
                jk(f"  {v['p'][i]:<10} – {v['p'][i + 1]:<10} {jk.k(d)}")
            jk(f"  Összesen: {s:.{self.P.tizedes}f} m")
        self.futtat(f, False)

    def sz_terulet(self):
        v = self.ker("Terület", [("pontok", "p", "A sokszög pontjai sorrendben", self.kij())])
        if not v:
            return

        def f(jk):
            pl = [self.ad.kell(p) for p in v["p"]]
            T, K = G.terulet(pl)
            jk.cim(f"Területszámítás {len(self.teruletek) + 1}.")
            for i, p in enumerate(v["p"]):
                jk(f"  {p:<10}{jk.k(pl[i]['E'])} {jk.k(pl[i]['N'])}   oldal: {jk.k(G.tav(pl[i], pl[(i + 1) % len(pl)]), 10)}")
            jk(f"  Terület: {T:.2f} m²  ({T / 10000:.4f} ha),  kerület: {K:.{self.P.tizedes}f} m")
            self.teruletek.append((f"{len(self.teruletek) + 1}. terület", list(v["p"]), T, K))
        if self.futtat(f, False):
            self.vonalak.append(list(v["p"]) + [v["p"][0]])
            self.rajzol()

    def sz_iv(self):
        k = self.kijelolt + [""] * 3
        v = self.ker("Ívkitűzés", [("pont", "a", "Pont az első érintőn", k[0]), ("pont", "s", "Sarokpont (érintők metszése)", k[1]),
                                   ("pont", "b", "Pont a második érintőn", k[2]), ("szam", "R", "Sugár [m]", 100),
                                   ("szam", "A", "Átmeneti ív paramétere (üres = tiszta körív)", None),
                                   ("szam", "koz", "Részletpontok távolsága [m]", None), ("szam", "db", "…vagy részletpontok száma", None),
                                   ("szoveg", "n", "Tárolt pontok előtagja (üres = nem tárolom)")])
        if not v or not v["R"]:
            return

        def f(jk):
            ad = self.ad
            iv = G.ivkituzes(ad.kell(v["a"]), ad.kell(v["s"]), ad.kell(v["b"]), v["R"], v["A"], v["koz"], int(v["db"]) if v["db"] else None)
            jk.cim("Ívkitűzés")
            jk(f"  Sugár: {v['R']:.3f} m" + (f", átmeneti ív paramétere: {v['A']:.3f}, hossza: {iv['atm_hossz']:.3f} m" if v["A"] else ""))
            jk(f"  Középponti szög: {jk.sz(abs(iv['alfa']), 1).strip()} ({'jobb' if iv['alfa'] > 0 else 'bal'}ív),  érintőhossz: {iv['erinto']:.3f} m")
            jk(f"  Körív hossza: {iv['ivhossz']:.3f} m,  teljes hossz: {iv['teljes']:.3f} m,  külső távolság: {iv['kulso']:.3f} m")
            jk(f"  Középpont: E = {iv['kozeppont'][0]:.3f}, N = {iv['kozeppont'][1]:.3f}")
            jk("  Főpontok:")
            for nev, E, N in iv["fo"]:
                jk(f"    {nev:<8}{jk.k(E)} {jk.k(N)}")
                self._ment_pont(f"{v['n']}{nev.split('=')[0].replace(chr(39), 'v')}" if v["n"] else None, E, N)
            if iv["reszlet"]:
                jk("  Részletpontok (szelvény, E, N):")
                for i, (s, E, N) in enumerate(iv["reszlet"], 1):
                    jk(f"    {s:8.3f}{jk.k(E)} {jk.k(N)}")
                    self._ment_pont(f"{v['n']}{i}" if v["n"] else None, E, N)
        self.futtat(f)

    def sz_kituzes(self, polaris):
        k = self.kijelolt + [""] * 2
        v = self.ker("Poláris kitűzés" if polaris else "Derékszögű kitűzés", [
            ("pont", "a", "Álláspont" if polaris else "Alapvonal kezdőpontja", k[0]),
            ("pont", "b", "Tájékozó pont" if polaris else "Alapvonal végpontja", k[1]),
            ("pontok", "p", "Kitűzendő pontok", " ".join(self.kijelolt[2:]))])
        if not v:
            return

        def f(jk):
            if polaris:
                jk.cim(f"Kitűzési méretek számítása koordinátákból – poláris [{v['a']}, tájékozó: {v['b']}]")
                jk("  Pont           Irányszög    Kitűz. szög   Távolság    Mag.kül.")
                for p, de, sz, d, dz in G.kituzes_polaris(self.ad, v["a"], v["b"], v["p"]):
                    jk(f"  {p:<12}{jk.sz(de)} {jk.sz(sz)} {jk.k(d)} {jk.k(dz, 10)}")
            else:
                jk.cim(f"Kitűzési méretek számítása koordinátákból – derékszögű [{v['a']}–{v['b']}]")
                jk("  Pont          abszcissza    ordináta (jobbra +)")
                for p, a, o in G.kituzes_derekszogu(self.ad, v["a"], v["b"], v["p"]):
                    jk(f"  {p:<12}{jk.k(a)} {jk.k(o)}")
        self.futtat(f, False)

    def transzformal(self, tipus):
        cel = self._masik("Koordináta-transzformáció – célrendszer")
        if not cel:
            return
        v = self.ker("Koordináta-transzformáció", [("igen", "alk", "A transzformált koordináták beírása az állományba", True),
                                                   ("igen", "prm", "Paraméterek mentése fájlba (.prm)", False)],
                     f"Forrás: {self.ad.nev} → cél: {cel.nev}. A közös pontokat a pontszám azonosítja.")
        if not v:
            return
        tr = self.futtat(lambda jk: G.transzformacio_adat(self.ad, cel, tipus, jk, v["alk"]))
        if tr and v["prm"]:
            if "prm" not in tr:
                messagebox.showinfo("Paraméterek", "A polinomos transzformáció paraméterei nem menthetők .prm fájlba.", parent=self)
                return
            ut = filedialog.asksaveasfilename(parent=self, defaultextension=".prm", filetypes=[("Paraméterfájl", "*.prm")])
            if ut:
                IO.prm_ir(ut, tr["prm"])
                self.ir(f"  Paraméterek mentve: {ut}")
        if tr and v["alk"]:
            self.frissit(nezet=True)

    def transz_fajl(self):
        ut = filedialog.askopenfilename(parent=self, filetypes=[("Paraméterfájl", "*.prm"), ("Minden fájl", "*.*")])
        if not ut:
            return

        def f(jk):
            prm = IO.prm_olvas(ut)
            fv = G.prm_fv(prm)
            n = 0
            for c in self.ad.coo.values():
                if c.get("E") is not None:
                    c["E"], c["N"] = fv(c["E"], c["N"]); n += 1
            jk.cim("Transzformáció paraméterfájlból")
            jk(f"  {ut}\n  E' = {prm[0]:.4f} + {prm[2]:.9f}·E + {prm[3]:.9f}·N\n  N' = {prm[1]:.4f} + {prm[4]:.9f}·E + {prm[5]:.9f}·N")
            jk(f"  {n} pont átszámítva.")
        if self.futtat(f):
            self.frissit(nezet=True)

    def transz_mag(self):
        cel = self._masik("Magassági transzformáció – célrendszer")
        if cel:
            self.futtat(lambda jk: G.magassagi_transzformacio(self.ad, cel, jk, True))

    def regresszio(self, fajta):
        nev = {"egyenes": "Egyenes", "parhuzamos": "Párhuzamos egyenesek", "kor": "Kör", "sik": "Sík",
               "vizszintes_sik": "Vízszintes sík", "fuggoleges_sik": "Függőleges sík", "gomb": "Gömb"}[fajta]
        mezok = [("pontok", "p", "Pontok", self.kij())]
        if fajta == "parhuzamos":
            mezok.append(("pontok", "q", "A második egyenes pontjai", ""))
        v = self.ker(f"Regresszió – {nev}", mezok)
        if not v:
            return

        def f(jk):
            pl = lambda l: [(p, self.ad.kell(p)["E"], self.ad.coo[p]["N"], self.ad.coo[p].get("Z")) for p in l]
            r = G.regresszio(pl(v["p"]), fajta, pl(v["q"]) if fajta == "parhuzamos" else None)
            jk.cim(f"Regresszió – {nev}")
            for s in r["szoveg"]:
                jk(s)
        self.futtat(f, False)

    # ================================================================ Domborzatmodell
    def _kell_dtm(self):
        if not self.dtm:
            messagebox.showinfo("Domborzatmodell", "Előbb hozz létre domborzatmodellt (Domborzatmodell → Létrehozás).", parent=self)
        return self.dtm

    def dtm_letrehoz(self):
        v = self.ker("Domborzatmodell létrehozása", [
            ("pontok", "p", "Pontok (üres = minden magassággal rendelkező pont)", self.kij() if len(self.kijelolt) > 2 else ""),
            ("szam", "el", "Leghosszabb megengedett él [m] (üres = konvex burok)", None),
            ("pontok", "h", "Határoló sokszög pontjai sorrendben (üres = nincs)", ""),
            ("szoveg", "t", "Törésvonalak (pontok sorrendben; több vonal ;-vel)", "")],
            "A modell Delaunay-háromszögelés. A leghosszabb él megadásával a szélső, elnyúlt háromszögek elhagyhatók. "
            "A törésvonalak (pl. rézsűél, árokfenék) szakaszai kötelezően háromszögélek lesznek.")
        if v is None:
            return

        def f(jk):
            ad = self.ad
            pl = [(p, c["E"], c["N"], c.get("Z")) for p, c in ad.coo.items()
                  if c.get("E") is not None and (not v["p"] or p in v["p"])]
            hat = [(ad.kell(p)["E"], ad.coo[p]["N"]) for p in v["h"]] if v["h"] else None
            tores = [_szamok(x) for x in (v.get("t") or "").split(";") if x.strip()]
            self.dtm, self.szintv = D.Dtm(pl, v["el"], hat, tores), None
            s = self.dtm.statisztika()
            jk.cim("Domborzatmodell")
            if tores:
                jk(f"  Törésvonalak: {len(tores)} vonal" + (f" – {self.dtm.kihagyott_tores} szakaszt nem sikerült élként beépíteni"
                                                           if self.dtm.kihagyott_tores else ", minden szakasz háromszögél"))
                self.vonalak += tores
            jk(f"  {s['pontok']} pont, {s['haromszogek']} háromszög, terület: {s['terulet']:.1f} m², felszín: {s['felszin']:.1f} m²")
            jk(f"  Magasság: {s['Zmin']:.3f} – {s['Zmax']:.3f} m")
        if self.futtat(f):
            self.fulek.select(2)

    def dtm_szintvonal(self):
        if not self._kell_dtm():
            return
        v = self.ker("Szintvonalak", [("szam", "k", "Szintvonalköz [m] (0 = törlés)", 1.0)])
        if not v:
            return

        def f(jk):
            if not v["k"]:
                self.szintv = None
                return
            self.szintv = self.dtm.szintvonalak(v["k"])
            jk.cim("Szintvonalak")
            jk(f"  Szintvonalköz: {v['k']} m, {len(self.szintv)} szint, {sum(len(x) for x in self.szintv.values())} vonaldarab")
        if self.futtat(f):
            self.fulek.select(2)

    def dtm_metszet(self):
        if not self._kell_dtm():
            return
        k = self.kijelolt + [""] * 2
        v = self.ker("Metszet (hossz-szelvény)", [("pont", "a", "Kezdőpont", k[0]), ("pont", "b", "Végpont", k[1]),
                                                  ("szam", "l", "Lépésköz [m]", 5.0),
                                                  ("szoveg", "n", "Tárolt pontok előtagja (üres = nem tárolom)")])
        if not v:
            return

        def f(jk):
            A, B = self.ad.kell(v["a"]), self.ad.kell(v["b"])
            m = self.dtm.metszet((A["E"], A["N"]), (B["E"], B["N"]), v["l"] or 5.0)
            jk.cim(f"Metszet – {v['a']} → {v['b']}")
            jk("   Távolság            E            N            Z")
            for i, (s, E, N, Z) in enumerate(m, 1):
                jk(f"  {s:9.3f} {jk.k(E)} {jk.k(N)} " + (jk.k(Z) if Z is not None else "   (kívül)"))
                if v["n"] and Z is not None:
                    self.ad.beallit(f"{v['n']}{i}", E, N, Z)
        if self.futtat(f):
            self.vonalak.append([v["a"], v["b"]])
            self.rajzol()

    def dtm_terfogat(self):
        if not self._kell_dtm():
            return
        s = self.dtm.statisztika()
        v = self.ker("Térfogat", [("szam", "h", "Alapsík magassága [m]", round(s["Zmin"], 2))])
        if not v or v["h"] is None:
            return

        def f(jk):
            t = self.dtm.terfogat(v["h"])
            jk.cim("Térfogat")
            jk(f"  Alapsík: {t['alap']:.3f} m\n  Az alapsík felett: {t['fent']:.2f} m³\n  Az alapsík alatt:  {t['lent']:.2f} m³")
            jk(f"  Térfogat (felett − alatt): {t['terfogat']:.2f} m³\n  Alapterület: {t['terulet']:.2f} m²,  felszín: {t['felszin']:.2f} m²")
        self.futtat(f, False)

    def dtm_kulonbseg(self):
        if not self._kell_dtm():
            return
        m = self._masik("Térfogat-különbség – a másik felszín")
        if not m:
            return
        v = self.ker("Térfogat-különbség", [("szam", "l", "Rácsköz [m]", 1.0), ("igen", "asc", "A különbségrács mentése (ESRI ASCII)", False)],
                     f"A(z) „{m.nev}” állomány pontjaiból második modell készül; a különbség: második − első.")
        if not v:
            return

        def f(jk):
            d2 = D.Dtm([(p, c["E"], c["N"], c.get("Z")) for p, c in m.coo.items() if c.get("E") is not None])
            k = D.terfogat_kulonbseg(self.dtm, d2, v["l"] or 1.0)
            jk.cim(f"Térfogat-különbség – {m.nev} − {self.ad.nev}")
            jk(f"  Feltöltés: {k['feltoltes']:.2f} m³  ({k['ter_feltoltes']:.1f} m²)\n  Bevágás:   {k['bevagas']:.2f} m³  ({k['ter_bevagas']:.1f} m²)")
            jk(f"  Különbség: {k['kulonbseg']:.2f} m³,  azonos terület: {k['ter_azonos']:.1f} m²")
            return k
        k = self.futtat(f, False)
        if k and v["asc"]:
            ut = filedialog.asksaveasfilename(parent=self, defaultextension=".asc", filetypes=[("ESRI ASCII", "*.asc")])
            if ut:
                e0, n0, l, r = k["racs"]
                IO.dtm_ascii_racs(ut, e0, n0, l, r)
                self.ir(f"  Különbségrács mentve: {ut}")

    def dtm_interpolal(self):
        if not self._kell_dtm():
            return
        v = self.ker("Magasság interpolálása", [("pontok", "p", "Pontok (a modellből kapnak magasságot)", self.kij()),
                                                ("igen", "ir", "A magasság beírása a koordinátajegyzékbe", False)])
        if not v:
            return

        def f(jk):
            jk.cim("Magasság a domborzatmodellből")
            for p in v["p"]:
                c = self.ad.kell(p)
                z = self.dtm.magassag(c["E"], c["N"])
                jk(f"  {p:<12}" + (f"{z:10.3f}" if z is not None else "  a modellen kívül"))
                if z is not None and v["ir"]:
                    c["Z"] = z
        self.futtat(f)

    def dtm_stat(self):
        if self._kell_dtm():
            s = self.dtm.statisztika()
            self.ir(f"\nDomborzatmodell – statisztika\n  Pontok: {s['pontok']}, háromszögek: {s['haromszogek']}\n"
                    f"  Terület: {s['terulet']:.2f} m², felszín: {s['felszin']:.2f} m²\n"
                    f"  E: {s['Emin']:.3f} – {s['Emax']:.3f}\n  N: {s['Nmin']:.3f} – {s['Nmax']:.3f}\n  Z: {s['Zmin']:.3f} – {s['Zmax']:.3f}")

    def dtm_export(self, mit):
        if not self._kell_dtm():
            return
        kit = {"dxf": ".dxf", "asc": ".asc", "landxml": ".xml", "x3d": ".x3d", "kml": ".kml"}[mit]
        v = {}
        if mit == "dxf":
            v = self.ker("DTM – DXF", [("szam", "k", "Szintvonalköz [m] (üres = nincs)", 1.0)])
        elif mit == "asc":
            v = self.ker("DTM – ASCII rács", [("szam", "l", "Rácsköz [m]", 1.0)])
        if v is None:
            return
        ut = filedialog.asksaveasfilename(parent=self, initialdir=self.adatmappa, initialfile=self.ad.nev + "_dtm",
                                          defaultextension=kit, filetypes=[(kit[1:].upper(), "*" + kit)])
        if not ut:
            return
        try:
            if mit == "dxf":
                IO.dxf_ir(G.Adat(), ut, dtm=self.dtm, szintvonal=v["k"])
            elif mit == "asc":
                e0, n0, _, _, r = self.dtm.racs(v["l"] or 1.0)
                IO.dtm_ascii_racs(ut, e0, n0, v["l"] or 1.0, r)
            elif mit == "landxml":
                IO.dtm_landxml(self.dtm, ut, self.ad.nev)
            elif mit == "x3d":
                IO.dtm_x3d(self.dtm, ut)
            else:
                IO.dtm_kml(self.dtm, ut)
        except (G.Hiba, OSError) as e:
            messagebox.showwarning("Export", str(e), parent=self)
            return
        self.ir(f"\nDomborzatmodell exportálva: {ut}")

    def dtm_bezar(self):
        self.dtm = self.szintv = None
        self.frissit()

    # ================================================================ térkép
    def teljes_nezet(self):
        l = [c for c in (self.ad.coo.values() if self.ad else ()) if c.get("E") is not None]
        w, h = max(self.vaszon.winfo_width(), 200), max(self.vaszon.winfo_height(), 200)
        if not l:
            self.nezet = (0.0, 0.0, 1.0)
        else:
            e0, e1 = min(c["E"] for c in l), max(c["E"] for c in l)
            n0, n1 = min(c["N"] for c in l), max(c["N"] for c in l)
            m = min((w - 80) / max(e1 - e0, 1e-3), (h - 80) / max(n1 - n0, 1e-3)) if len(l) > 1 else 1.0
            self.nezet = ((e0 + e1) / 2, (n0 + n1) / 2, min(m, 2000.0))
        self.rajzol()

    def _kep(self, E, N):
        ce, cn, m = self.nezet
        return self.vaszon.winfo_width() / 2 + (E - ce) * m, self.vaszon.winfo_height() / 2 - (N - cn) * m

    def rajzol(self):
        c = self.vaszon
        c.delete("all")
        if not self.ad or self.nezet is None:
            return
        ad = self.ad
        if self.dtm and self.mutat["dtm"].get():
            for a, b, d in self.dtm.haromszogek():
                c.create_polygon(*self._kep(a[0], a[1]), *self._kep(b[0], b[1]), *self._kep(d[0], d[1]), fill="",
                                 outline=Z["keret"])
            for h, vonal in (self.szintv or {}).items():
                for l in vonal:
                    if len(l) > 1:
                        c.create_line(*[x for p in l for x in self._kep(*p)], fill=Z["figyelem"])
        if self.mutat["meres"].get():
            for a in ad.allasok:
                S = ad.pont(a["id"])
                if not S:
                    continue
                for m in a["mer"]:
                    T = ad.pont(m["id"])
                    if T:
                        c.create_line(*self._kep(S["E"], S["N"]), *self._kep(T["E"], T["N"]), fill=Z["vonal2"])
        for v in self.vonalak:
            pts = [x for p in v if ad.pont(p) for x in self._kep(ad.coo[p]["E"], ad.coo[p]["N"])]
            if len(pts) >= 4:
                c.create_line(*pts, fill=Z["kiemelo"], width=2)
        allt = {a["id"] for a in ad.allasok}
        nev = self.mutat["nev"].get() and len(ad.coo) <= 1500
        for p, k in ad.coo.items():
            if k.get("E") is None:
                continue
            x, y = self._kep(k["E"], k["N"])
            if not (-20 < x < c.winfo_width() + 20 and -20 < y < c.winfo_height() + 20):
                continue
            szin = Z["hiba"] if p in self.kijelolt else (Z["figyelem"] if k.get("elozetes") else Z["kiemelo"] if p in allt
                                                          else Z["pont"])
            r = 5 if p in self.kijelolt else 4 if p in allt else 2.5
            if p in allt:
                c.create_polygon(x, y - r - 1, x + r + 1, y + r, x - r - 1, y + r, fill=szin, outline="")
            else:
                c.create_oval(x - r, y - r, x + r, y + r, fill=szin, outline="")
            if nev or p in self.kijelolt:
                c.create_text(x + 6, y - 7, text=p + (f" ({self.kijelolt.index(p) + 1}.)" if p in self.kijelolt else ""),
                              anchor="w", font=("Segoe UI", 8), fill=szin if p in self.kijelolt else Z["halvany"])
        if not any(k.get("E") is not None for k in ad.coo.values()):
            c.create_text(c.winfo_width() / 2, c.winfo_height() / 2, fill=Z["halvany"], font=TM.BETU["alap"],
                          text="Nincs megjeleníthető pont. Nyiss meg egy állományt az Állomány menüben.")

    def _kattint(self, ev):
        if not self.ad or self.nezet is None:
            return
        legj, dmin = None, 14.0
        for p, k in self.ad.coo.items():
            if k.get("E") is None:
                continue
            x, y = self._kep(k["E"], k["N"])
            d = math.hypot(x - ev.x, y - ev.y)
            if d < dmin:
                legj, dmin = p, d
        if legj:
            if legj in self.kijelolt and legj != self.kijelolt[0]:
                self.kijelolt.remove(legj)
            else:
                self.kijelolt.append(legj)       # az első pont újra kattintható: zárt vonal
            self.allapot.set("Kijelölve: " + " → ".join(self.kijelolt))
            self.rajzol()

    def _gorget(self, ev):
        if self.nezet is None:
            return
        ce, cn, m = self.nezet
        f = 1.25 if ev.delta > 0 else 0.8
        w, h = self.vaszon.winfo_width(), self.vaszon.winfo_height()
        E, N = ce + (ev.x - w / 2) / m, cn - (ev.y - h / 2) / m
        m2 = max(1e-4, min(m * f, 1e5))
        self.nezet = (E - (ev.x - w / 2) / m2, N + (ev.y - h / 2) / m2, m2)
        self.rajzol()

    def _huz(self, ev):
        ce, cn, m = self.nezet
        fx, fy = self._fog
        self.nezet = (ce - (ev.x - fx) / m, cn + (ev.y - fy) / m, m)
        self._fog = (ev.x, ev.y)
        self.rajzol()

    def _coo_kijelol(self, _=None):
        sel = list(self.coo.selection())
        if sel and self.focus_get() is self.coo:
            self.kijelolt = sel
            self.rajzol()

    def kijeloles_torol(self):
        self.kijelolt = []
        self.coo.selection_remove(self.coo.selection())
        self.frissit()

    def jk_ment(self):
        ut = filedialog.asksaveasfilename(parent=self, initialdir=self.adatmappa, initialfile=(self.ad.nev if self.ad else "") + "_szamitas",
                                          defaultextension=".txt", filetypes=[("Szöveg", "*.txt")])
        if ut:
            with open(ut, "w", encoding="utf-8") as f:
                f.write(self.jk.get("1.0", "end"))
            self.ir(f"\nA jegyzőkönyv mentve: {ut}")

    # ================================================================ AI
    PARANCSOK = [   # (kulcsszavak ékezet nélkül, megnevezés, metódusnév, paraméter)
        (("szintezes", "szintezesi", "magassagi halo"), "Magassági hálózat kiegyenlítése", "sz_kiegy", "m"),
        (("kiegyenlit", "halozat", "legkisebb negyzet"), "Vízszintes hálózat kiegyenlítése", "sz_kiegy", "v"),
        (("csomopont",), "Sokszögelési csomópont", "sz_csomopont", False),
        (("sokszog", "poligon", "sokszogel"), "Sokszögvonal", "sz_sokszog", None),
        (("trigonometri",), "Trigonometriai magassági vonal", "sz_trig", None),
        (("tajekoz",), "Tájékozás", "sz_tajekozas", None),
        (("elozetes",), "Előzetes koordináták", "sz_elozetes", None),
        (("reszletpont", "polaris pont"), "Részletpontok számítása", "sz_reszlet", False),
        (("elometsz",), "Előmetszés", "sz_elometszes", None), (("hatrametsz",), "Hátrametszés", "sz_hatrametszes", None),
        (("ivmetsz",), "Ívmetszés", "sz_ivmetszes", None), (("szabad allas",), "Szabad álláspont", "sz_szabad", None),
        (("terfogat-kulonb", "terfogatkulonb", "terfogat kulonb", "foldtomeg", "foldmunka", "elhord", "feltolt", "bevagas"),
         "Térfogat-különbség", "dtm_kulonbseg", None),
        (("terfogat", "kobmeter", "kobtartalom", "m3", "deponia"), "Térfogat", "dtm_terfogat", None),
        (("szintvonal",), "Szintvonalak", "dtm_szintvonal", None),
        (("metszet", "szelveny", "profil"), "Metszet", "dtm_metszet", None),
        (("domborzat", "dtm", "haromszog"), "Domborzatmodell létrehozása", "dtm_letrehoz", None),
        (("terulet", "hektar", "negyzetmeter", "m2", "telek nagys", "mekkora a telek"), "Terület", "sz_terulet", None),
        (("hossz", "tavolsagok ossz", "milyen hosszu", "hany meter"), "Hossz", "sz_hossz", None),
        (("iranyszog", "tavolsag"), "Irányszög és távolság", "sz_irsz", None),
        (("ivkituz", "korivet", "atmeneti iv"), "Ívkitűzés", "sz_iv", None),
        (("derekszogu kituz",), "Derékszögű kitűzés", "sz_kituzes", False), (("kituz",), "Poláris kitűzés", "sz_kituzes", True),
        (("helmert", "transzform", "atszamit", "at kell szamol", "helyi rendszer", "eov-be", "masik rendszer"),
         "Koordináta-transzformáció (Helmert)", "transzformal", "4"),
        (("affin",), "Affin transzformáció", "transzformal", "affin"),
        (("gomb",), "Regresszió – gömb", "regresszio", "gomb"),
        (("kiegyenlito kor", "kor illeszt", "korre illeszt", "regresszio kor", "kor regresszio"), "Regresszió – kör", "regresszio", "kor"),
        (("kiegyenlito sik", "sik illeszt", "sikot", "regresszio sik", "sik regresszio"), "Regresszió – sík", "regresszio", "sik"),
        (("egyenesek metsz", "metszespont"), "Egyenesek metszése", "sz_egyenes", None),
        (("regresszio", "kiegyenlito egyenes", "illeszt"), "Regresszió – egyenes", "regresszio", "egyenes"),
        (("magassag",), "Magasság", "sz_magassag", None),
        (("ellenoriz", "hibak", "eliras", "hibas mer", "hiba van", "van-e hiba"), "Mérési jegyzőkönyv ellenőrzése", "ell_meres", None),
        (("koordinatai kellenek", "pontok koordinata", "szamold ki a pontokat", "reszletmeres"), "Részletpontok számítása",
         "sz_reszlet", False),
        (("statisztik",), "Statisztika", "statisztika", None), (("megnyit", "betolt"), "Megnyitás", "megnyit", None),
        (("dxf",), "DXF export", "export", "dxf"), (("kml",), "KML export", "export", "kml"),
        (("automat", "mindent", "feldolgoz"), "Automatikus feldolgozás", "automatikus", None),
        (("dokumentacio", "munkaresz", "muszaki leiras", "jegyzokonyvet keszit", "word"), "Dokumentáció készítése",
         "dokumentacio", None),
    ]

    def _vegrehajt(self, tetel):
        _, nev, metodus, par = tetel
        self.ir(f"\nAI-segéd → {nev}", "ai")
        fn = getattr(self, metodus)
        fn() if par is None else fn(par)

    def ai_parancs(self):
        s = self.parancs.get().strip()
        if not s or s == self._helyorzo_szoveg:
            return
        e = _ekezet_nelkul(s)
        talalat = next((t for t in self.PARANCSOK if any(k in e for k in t[0])), None)
        if talalat:
            self._vegrehajt(talalat)
            return
        # elírástűrő egyezés: a kérés szavait a kulcsszavakhoz hasonlítjuk (pl. „sokszgvonal”, „terulett”)
        import difflib
        szavak = [w for w in re.split(r"[^a-z0-9]+", e) if len(w) >= 4]
        legjobb, pont = None, 0.0
        for t in self.PARANCSOK:
            for k in t[0]:
                if " " in k or len(k) < 5:
                    continue
                for w in szavak:
                    r = max(difflib.SequenceMatcher(None, w[:n], k).ratio() for n in (len(k) - 1, len(k), len(k) + 1))
                    if r > pont:
                        legjobb, pont = t, r
        if legjobb and pont >= 0.84:
            self._vegrehajt(legjobb)
            return
        tipp = legjobb if pont >= 0.75 else None
        # nincs kulcsszó: a helyi modell választ a művelet-csoportok közül (rövid kérdés – a modell csak ennyit bír)
        # (szavas válasszal megbízhatóbb, mint sorszámmal; a javaslatot a kezelő hagyja jóvá)
        csoport = [("sokszögvonal", "sz_sokszog"), ("kiegyenlítés", "sz_kiegy"), ("terület", "sz_terulet"),
                   ("térfogat", "dtm_terfogat"), ("kitűzés", "sz_kituzes"), ("transzformáció", "transzformal"),
                   ("részletpont", "sz_reszlet"), ("ellenőrzés", "ell_meres")]
        if self.ai_chat and getattr(self.app, "ai_el_e", False) and not getattr(self.app, "dolgozik", False):
            self.ir(f"\nAI-segéd: „{s}” – a helyi modell értelmezi…", "ai")
            # (a modell legfeljebb ~100 tokent bír el, ezért a kérésből csak az eleje megy át)
            kerdes = "Kérés: " + s[:40] + "\nLista: " + ", ".join(a for a, _ in csoport) + "\nVálasz:"

            def munka():
                try:
                    v = self.ai_chat(kerdes, "Egy szóval válaszolj a listából.", max_tokens=8, temperature=0)
                    return v[0] if isinstance(v, (tuple, list)) else v
                except Exception as e:                 # a modell szervere hibát adott (pl. alvás után felfüggesztett GPU)
                    return "#HOSSZU" if getattr(e, "code", None) == 413 else f"#HIBA {e}"

            def kesz(valasz):
                valasz = valasz or ""
                self.app.statusz.set("AI-segéd: kész.")
                if valasz == "#HOSSZU":
                    self.ir("  A kérés túl hosszú a helyi modellnek.", "ai")
                    self._valaszto(s, tipp)
                    return
                if valasz.startswith("#HIBA"):
                    self.ir("  A helyi modell nem válaszolt (alvás után vagy kevés szabad memóriánál a videokártya-eszköz "
                            "leállhat) – újraindítom, kb. 20 másodperc múlva újra használható.", "hiba")
                    try:
                        self.app.ai_indit()
                    except Exception:
                        pass
                    self._valaszto(s, tipp)
                    return
                e2 = _ekezet_nelkul(valasz)
                talalat = next(((nev, met) for nev, met in csoport if _ekezet_nelkul(nev)[:6] in e2), None)
                if not talalat:
                    self.ir(f"  A helyi modell válasza („{valasz.strip()[:40]}”) nem értelmezhető.", "ai")
                    self._valaszto(s, tipp)
                    return
                nev, metodus = talalat
                self.ir(f"  A helyi modell tippje: {nev}.", "ai")
                self._valaszto(s, next(t for t in self.PARANCSOK if t[2] == metodus))
            self.app._hatter("A helyi modell értelmezi a kérést…", munka, kesz)
        else:
            self.ir(f"\n„{s}” – nem ismertem fel egyértelműen" + (
                " (a helyi modell most nem fut)" if AI.helyi_hasznalhato() and not getattr(self.app, "ai_el_e", False)
                else "") + ".", "ai")
            self._valaszto(s, tipp)

    def _valaszto(self, keres, tipp=None):
        """Bizonytalan kérésnél a kezelő választ: a lista élén a legvalószínűbb számítás áll."""
        nevek = list(dict.fromkeys(t[1] for t in self.PARANCSOK))
        if tipp:
            nevek = [tipp[1]] + [n for n in nevek if n != tipp[1]]
        v = self.ker("AI-segéd – melyik számítást kéred?", [("valaszt", "m", "Számítás", nevek)],
                     f"Kérés: „{keres[:80]}”" + ("\nA lista élén a legvalószínűbb találat áll – ha nem erre gondoltál, válassz másikat."
                                                if tipp else "\nNem találtam egyértelmű egyezést – válaszd ki a listából."))
        if v:
            self._vegrehajt(next(t for t in self.PARANCSOK if t[1] == v["m"]))
        else:
            self.ir("  Elvetve.", "ai")

    def automatikus(self):
        """Szabályalapú teljes feldolgozás: ellenőrzés → tájékozás → előzetes koordináták → kiegyenlítés → részletpontok."""
        ad = self.ad
        if not ad or not ad.allasok:
            messagebox.showinfo("Automatikus feldolgozás", "Ehhez mérési jegyzőkönyv (álláspontok és mérések) kell.", parent=self)
            return

        def f(jk):
            jk.cim("AUTOMATIKUS FELDOLGOZÁS")
            h = G.jegyzokonyv_ellenorzes(ad)
            jk(f"1. Ellenőrzés: {len(h)} megjegyzés" + ("".join("\n     " + x for x in h[:15]) if h else " – rendben"))
            n = G.tajekozas_mind(ad)
            jk(f"2. Tájékozás: {n} álláspont tájékozva.")
            uj = G.elozetes_koordinatak(ad, self.P)
            allt = {a["id"] for a in ad.allasok}
            halo = [p for p in uj if p in allt]
            jk(f"3. Előzetes koordináták: {len(uj)} pont, ebből álláspont: {len(halo)}.")
            for p in uj:                                   # a részletpontok a kiegyenlítés után, a végleges álláspontokról készülnek
                if p not in allt:
                    for k in ("E", "N", "Z", "elozetes"):
                        ad.coo[p].pop(k, None)
            if halo:
                jk("4. Hálózatkiegyenlítés az új álláspontokra:")
                try:
                    er = G.kiegyenlites_vizszintes(ad, self.P, jk)
                    if er["durva"]:
                        jk(f"   FIGYELEM: {len(er['durva'])} gyanús mérés – nézd át a javításokat.")
                except G.Hiba as e:
                    jk(f"   Nem készült kiegyenlítés: {e}")
                    for p in halo:
                        ad.coo[p]["elozetes"] = False
                try:
                    G.kiegyenlites_magassagi(ad, self.P, jk, ismeretlenek=[p for p in halo])
                except G.Hiba:
                    pass
            else:
                jk("4. Hálózatkiegyenlítés: nincs új álláspont, kihagyva.")
            k = G.reszletpontok(ad, self.P, None, mind=True)
            jk(f"5. Részletpontok újraszámítva a végleges álláspontokról: {k} pont.")
            hi = [p for p in ad.pontok() if not ad.pont(p)]
            jk(f"6. Koordináta nélkül maradt: {len(hi)} pont" + (": " + ", ".join(hi[:20]) if hi else "."))
        self.futtat(f)
        self.frissit(nezet=True)

    def felugyelet_ker(self):
        """A számítási jegyzőkönyvet a felügyeleti sorba teszi; a külső ellenőrzés bírálja el."""
        szoveg = self.jk.get("1.0", "end").strip()
        if not szoveg or not self.felugy_fajl:
            messagebox.showinfo("Felügyelet", "Nincs mit átnézni: a számítási jegyzőkönyv üres.", parent=self)
            return
        try:
            s = json.loads(self.felugy_fajl.read_text(encoding="utf-8-sig")) if self.felugy_fajl.exists() else {"keresek": []}
        except (OSError, ValueError):
            s = {"keresek": []}
        az = datetime.datetime.now().strftime("g%Y%m%d-%H%M%S")
        st = self.ad.statisztika()
        s["keresek"].append({"id": az, "allapot": "var", "tipus": "geodéziai számítás", "meres": self.ad.utvonal or self.ad.nev,
                             "telepules": "", "kodok": {},
                             "jelentes": f"GEODÉZIAI SZÁMÍTÁSI JEGYZŐKÖNYV – {self.ad.nev} ({st['pontok']} pont, {st['allaspontok']} "
                                         f"álláspont, {st['meresek']} mérés)\nKérés: ellenőrizd a záróhibákat, középhibákat, "
                                         f"gyanús méréseket, és írd meg, mi a teendő.\n\n" + szoveg[-11000:]})
        self.felugy_fajl.write_text(json.dumps(s, ensure_ascii=False, indent=1), encoding="utf-8")
        self.varo_keres = az
        self.felugy_allapot.config(text=f"Külső felügyelet: kérés elküldve ({az})", style="HFigy.TLabel")
        self.ir(f"\nFelügyeleti kérés a sorban ({az}). A külső ellenőrző eszközben, a program mappájában kérd: „nézd át a bemérést”.", "ai")
        self._felugyelet_figyelo()

    def _felugyelet_figyelo(self):
        if not self.varo_keres:
            return
        try:
            s = json.loads(self.felugy_fajl.read_text(encoding="utf-8-sig"))
            q = next((q for q in s["keresek"] if q["id"] == self.varo_keres), None)
        except (OSError, ValueError):
            q = None
        if not q or q["allapot"] != "kesz":
            self.after(3000, self._felugyelet_figyelo)
            return
        self.varo_keres = None
        it = q["itelet"]
        ok = it.get("megfelel")
        self.ir(f"\nKülső felügyeleti ítélet ({it.get('ido', '')}) – {'RENDBEN' if ok else 'JAVÍTANDÓ'}\n" + "-" * 60
                + f"\n{it.get('eszrevetel', '')}\n" + (f"\nTeendők:\n{it['osszefoglalo']}\n" if it.get("osszefoglalo") else ""), "ai")
        self.felugy_allapot.config(text="Külső felügyelet: " + ("rendben ✔" if ok else "javítandó – lásd a jegyzőkönyv végén"),
                                   style="HOk.TLabel" if ok else "HHiba.TLabel")
