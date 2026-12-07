# -*- coding: utf-8 -*-
# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""„E-ING változás” fül: változási állomány (GML) és változási vázrajz készítése az E-ING (FTTR) rendszerhez.

Munkamenet: 1. az FTTR-ből kapott adatszolgáltatási GML megnyitása; 2. változástípus kiválasztása, földrészletek
kijelölése, vágó- / határvonal vagy épület rajzolása a térképen (a meglévő részletpontokra és a Geodéziai számítások
pontjaira illesztve); 3. végrehajtás – a program az E-ING szerkesztési szabályai szerint képzi az új / módosított /
törölt objektumokat; 4. ellenőrzés; 5. mentés változási GML-ként, vázrajz (PDF) és területkimutatás (PDF, Excel).

A program a földmérő munkáját segíti; a változási állomány és a vázrajz szakmai tartalmáért, a jogszabályoknak való
megfelelésért a vázrajzot aláíró földmérő felel, a záradékolás az ingatlanügyi hatóság feladata."""
import datetime, math, os, re
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import tema as TM
from eing import leiras as _LR
from eing import allomany as EA, ellenor as EC, geom as EG, kodok as EK, minta as EM, valtozas as EV, vazrajz as EZ

Z = TM.SZ
VONALAS = ("felosztas", "kisajatitas", "osztatlan", "hatarrendezes", "kituzes148", "ujraosztas")
SUGO = {
    "felosztas": "Jelöld ki a felosztandó földrészletet, majd rajzold meg a vágóvonala(ka)t (a végei lógjanak túl a "
                 "határon). Az új hrsz-ek üresen hagyva: 102 → 102/1, 102/2 …",
    "kisajatitas": "Mint a telekfelosztás: a kiinduló földrészlet megszűnik, az újak GEOBJ_ID nélkül jönnek létre.",
    "osztatlan": "Mint a telekfelosztás; a hatóság az ideiglenes helyrajzi számokat a folyamat végén véglegesíti.",
    "egyesites": "Jelöld ki az egyesítendő földrészleteket. Az elsőként kijelölt marad meg (módosított), a többi megszűnik.",
    "hatarrendezes": "Jelöld ki az érintett földrészleteket, és rajzold meg az új határvonalat. Minden földrészlet "
                     "módosított marad (GEOBJ_ID változatlan).",
    "kituzes148": "Hibahatáron belüli határrendezés: jelöld ki a földrészleteket, rajzold meg az új határt.",
    "ujraosztas": "Jelöld ki a földrészleteket, rajzold meg az új határokat, és add meg az új hrsz-eket "
                  "(északról délre, nyugatról keletre sorrendben).",
    "epulet": "Új épület: rajzold körbe (legalább 3 pont), majd Végrehajtás. Meglévő épület törléséhez jelöld ki, és "
              "„Kijelölt épület törlése”.",
    "muvelesi_ag": "Jelöld ki a földrészletet. Ha csak egy részén változik a művelési ág, rajzold körbe azt a részt; "
                   "a maradék a második sorban megadott ágat kapja.",
}


class EingLap(ttk.Frame):
    # ---- a rajzlap segédrajza: a változástípusok vonalai és sokszögei
    @property
    def vonalak(self):
        rl = getattr(self, "rl", None)
        return rl.vonalak_lista() if rl is not None else []

    @vonalak.setter
    def vonalak(self, lista):
        rl = getattr(self, "rl", None)
        if rl is not None:
            rl.vonalak_beallit([v for v in lista if len(v) >= 2])

    def __init__(self, szulo, app=None, adatmappa=None):
        super().__init__(szulo, padding=(0, 0, 0, 12))
        self.app, self.adatmappa = app, adatmappa or os.getcwd()
        self.a = self.sz = None
        self.alap = None                 # a megnyitott (kiinduló) állomány – az eredeti állapothoz
        self.kijelolt = []               # kijelölt objektumok
        self.foldkonyv = {}              # a kapott adatszolgáltatás földkönyvi adatai (hrsz → leíró adatok)
        self.tipus = tk.StringVar(value=EV.TIPUSOK["felosztas"])
        self.visszavon = []
        self.hibak = []
        self._felulet()
        TM.ujrarajzolo(self.rajzol)

    # ================================================================ felület
    def _felulet(self):
        # ---- menüsor és munkafolyamat (1 megnyitás → 2 változás → 3 ellenőrzés → 4 mentés)
        sav = TM.regisztral(tk.Frame(self), "hatter")
        sav.pack(fill="x", pady=(0, 6))
        self._felso_sav = sav
        self._menusor(sav)
        self.lepes_sav = TM.regisztral(tk.Frame(sav), "hatter")
        self.lepes_sav.pack(side="right")
        self._lepesek = []
        for n, (szoveg, parancs) in enumerate((("Megnyitás", self.megnyit), ("Változás", lambda: None),
                                                ("Ellenőrzés", self.ellenoriz), ("Mentés", self.ment))):
            if n:
                TM.regisztral(tk.Label(self.lepes_sav, text="›", font=TM.BETU["alap"]), "halvany").pack(side="left", padx=4)
            l = tk.Label(self.lepes_sav, text=f"{n + 1}  {szoveg}", font=TM.BETU["kicsi"], padx=8, pady=3, cursor="hand2")
            l.pack(side="left")
            l.bind("<Button-1>", lambda e, p=parancs: p())
            self._lepesek.append(l)
        self.fajl_v = tk.StringVar(value="Nincs megnyitott állomány – Fájl › Megnyitás (Ctrl+O)")
        ttk.Label(self, textvariable=self.fajl_v, style="Muted.TLabel").pack(anchor="w", pady=(0, 6))

        fo = ttk.Panedwindow(self, orient="horizontal")
        fo.pack(fill="both", expand=True)
        bal = ttk.Frame(fo, style="Card.TFrame", width=TM.P(235), padding=(10, 8))
        jobb = ttk.Frame(fo)
        fo.add(bal, weight=0)
        fo.add(jobb, weight=1)
        self._fo, self._bal_panel = fo, bal
        bal.pack_propagate(False)
        self._panel(bal)

        pw = ttk.Panedwindow(jobb, orient="vertical")
        pw.pack(fill="both", expand=True, padx=(8, 0))
        fent = ttk.Frame(pw, style="Card.TFrame")
        lent = ttk.Frame(pw)
        pw.add(fent, weight=5)
        pw.add(lent, weight=1)
        self._pw, self._lent = pw, lent

        def arany(_e=None):
            if not getattr(self, "_arany_kesz", False) and pw.winfo_height() > 300:
                self._arany_kesz = True
                pw.sashpos(0, int(pw.winfo_height() * 0.80))
        pw.bind("<Configure>", arany, add="+")
        from eing.rajzlap import Rajzlap
        self.rl = Rajzlap(fent, self)
        self.rl.pack(fill="both", expand=True)
        self.vaszon = self.rl.vaszon
        nb = ttk.Notebook(lent)
        nb.pack(fill="both", expand=True, pady=(8, 0))
        f = ttk.Frame(nb)
        nb.add(f, text="Ellenőrzés")
        self.hlista = ttk.Treeview(f, columns=("szint", "kod", "uzenet", "megoldas"), show="headings", height=4)
        for c, t, w in (("szint", "Szint", 100), ("kod", "Hibafajta", 210), ("uzenet", "Probléma", 560),
                        ("megoldas", "Megoldás", 560)):
            self.hlista.heading(c, text=t)
            self.hlista.column(c, width=w, anchor="w", stretch=c in ("uzenet", "megoldas"))
        sb = ttk.Scrollbar(f, command=self.hlista.yview)
        self.hlista.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.hlista.pack(fill="both", expand=True)
        self.hlista.bind("<<TreeviewSelect>>", self._hiba_mutat)
        self.hlista.bind("<Double-1>", self._hiba_javit)
        f = ttk.Frame(nb)
        nb.add(f, text="Adatok")                    # a kijelölt objektum adatai (kattintásra azonnal)
        self.adat_cim = tk.StringVar(value="Kattints egy objektumra (földrészlet, épület, pont, címkoordináta) – "
                                           "az adatai itt jelennek meg.")
        ttk.Label(f, textvariable=self.adat_cim, style="Fej.TLabel" if False else "TLabel").pack(anchor="w", padx=4)
        self.alista = ttk.Treeview(f, columns=("mezo", "ertek"), show="headings", height=4)
        for c, t, w in (("mezo", "Adat", 240), ("ertek", "Érték", 900)):
            self.alista.heading(c, text=t)
            self.alista.column(c, width=w, anchor="w", stretch=c == "ertek")
        sb2 = ttk.Scrollbar(f, command=self.alista.yview)
        self.alista.configure(yscrollcommand=sb2.set)
        sb2.pack(side="right", fill="y")
        self.alista.pack(fill="both", expand=True)
        self._adat_lap = f
        f = ttk.Frame(nb)
        nb.add(f, text="Változások")
        self.vlista = ttk.Treeview(f, columns=("all", "tip", "hrsz", "fel", "ter"), show="headings", height=4)
        for c, t, w in (("all", "Állapot", 90), ("tip", "Objektum", 220), ("hrsz", "Hrsz", 90), ("fel", "Felirat", 120),
                        ("ter", "Terület (m²)", 100)):
            self.vlista.heading(c, text=t)
            self.vlista.column(c, width=w, anchor="e" if c == "ter" else "w")
        self.vlista.pack(fill="both", expand=True)
        f = ttk.Frame(nb)
        nb.add(f, text="Területszámítás")
        self.tlista = ttk.Treeview(f, columns=("hrsz", "musz", "e", "j", "v"), show="headings", height=4)
        for c, t, w in (("hrsz", "Hrsz", 140), ("musz", "Számított (m²)", 120), ("e", "Előzetes (E)", 100),
                        ("j", "Javítás (J)", 100), ("v", "Végleges (V)", 100)):
            self.tlista.heading(c, text=t)
            self.tlista.column(c, width=w, anchor="w" if c == "hrsz" else "e")
        self.tlista.pack(fill="both", expand=True)
        f = ttk.Frame(nb)
        nb.add(f, text="Napló")
        self.naplo = TM.regisztral(tk.Text(f, height=4, wrap="word", relief="flat", padx=10, pady=6,
                                           font=("Consolas", 9), highlightthickness=1), "szoveg")
        self.naplo.pack(fill="both", expand=True)
        self.nb = nb
        self.ai_allapot = tk.StringVar(value="")
        self.ai_szoveg = None
        self.kulso_v = tk.StringVar(value="Betöltött pontok: 0")
        self.kulso_pontok = {}
        self.oszt_ter, self.oszt_db = tk.StringVar(), tk.StringVar()
        self.oszt_mod, self.oszt_irany = tk.StringVar(value="parhuzamos"), tk.StringVar(value="utcafronttal")
        for gyors, p in (("<Control-o>", self.megnyit), ("<Control-s>", self.ment), ("<F9>", self.ellenoriz)):
            self.bind_all(gyors, lambda e, p=p: p() if self.winfo_ismapped() else None, add="+")
        self._lepesek_frissit()
        self.after_idle(self.meretforma_betolt)

    def _menusor(self, sav):
        """A modul saját menüsora (Fájl, Szerkesztés, Nézet, Terület, Épület, Ellenőrzés, Vázrajz, Eszközök)."""
        rl = lambda nev: (lambda: self.rl.inditas(nev))
        menuk = (
            ("Fájl", (("Megnyitás (GML, ZIP, ASICE)…", self.megnyit, "Ctrl+O"),
                      ("Adatszolgáltatás mappából…", self.adatszolgaltatas_mappa, None),
                      ("Próbaállomány", self.proba, None), None,
                      ("Változási GML mentése…", self.ment, "Ctrl+S"), None,
                      ("DXF export (CAD-hez)…", self.dxf_ki, None), ("Rajzelemek DXF-ből…", self.dxf_be, None), None,
                      ("Koordinátajegyzék betöltése…", self.koord_be, None),
                      ("Új pontok koordinátajegyzéke…", self.koord_ki, None), None,
                      ("Nyomtatás PDF-be…", self.rajz_nyomtatas, None),
                      ("Kép mentése (SVG, PNG)…", self.kep_mentes, None),
                      ("Rajz másolása a vágólapra", self.kep_vagolapra, None))),
            ("Szerkesztés", (("Visszavonás", self.visszavonas, "Ctrl+Z"), ("Újra", self.ujra, "Ctrl+Y"), None,
                             ("Kijelölt objektum adatai…", self._kijelolt_adatai, None),
                             ("Segédrajz törlése", self.rajz_torol, None))),
            ("Nézet", (("Teljes nézet", self.teljes_nezet, None), ("Rétegek…", self.rl_retegek, None),
                       ("Teljes képernyő", self.teljes_kepernyo, "F11"), None,
                       ("Raszteres háttér betöltése…", self.raszter_be, None),
                       ("Háttér halványítása / élesítése", self.raszter_halvanyit, None),
                       ("Raszteres hátterek eltávolítása", self.raszter_torol, None), None,
                       ("Rajztípus: E-ING térkép", lambda: self.rajztipus("terkep"), None),
                       ("Rajztípus: változási vázrajz", lambda: self.rajztipus("vazrajz"), None),
                       ("Rajztípus: mérési vázlat", lambda: self.rajztipus("vazlat"), None))),
            ("Terület", tuple((nev, (lambda k=k: self.tipus_valaszt(k)), None) for k, nev in EV.TIPUSOK.items()
                              if k not in ("epulet", "muvelesi_ag"))
             + (None, ("Osztás adott területre…", self.osztas_ablak, None), None,
                ("Jogi terület: ráosztás", lambda: self.terulet_mod.set("raosztas"), "radio:raosztas"),
                ("Jogi terület: községi gyűjtő", lambda: self.terulet_mod.set("gyujto"), "radio:gyujto"), None,
                ("Területszámítás táblázat", lambda: self.nb.select(3), None),
                ("Területszámítási jegyzőkönyv (koordinátákból)…", self.teruletszamitas_jk, None), None,
                ("Munkaterület: a kijelölt földrészletek", self.munkaterulet_beallit, None),
                ("Munkaterület megszüntetése", self.munkaterulet_torol, None))),
            ("Épület", (("Új épület", lambda: self.tipus_valaszt("epulet"), None),
                        ("Kijelölt épület törlése", self.epulet_torol, None),
                        ("Művelési ág, minőségi osztály", lambda: self.tipus_valaszt("muvelesi_ag"), None), None,
                        ("Töréspont mozgatása", rl("tm"), "TM"), ("Töréspont beszúrása", rl("tb"), "TB"),
                        ("Töréspont törlése", rl("tt"), "TT"),
                        ("Árva új részletpontok törlése", self.arva_torol, None), None,
                        ("Címkoordináta elhelyezése", rl("ck"), "CK"), ("Címkoordináta áthelyezése", rl("ckm"), "CKM"),
                        ("Kijelölt címkoordináta törlése", self.cimkoord_torol, None), None,
                        ("Helyrajzi szám átírása…", self.hrsz_ablak, None), None,
                        ("Vezetékjog: áttekintő állomány több adatszolgáltatásból…", self.vj_attekinto, None),
                        ("Vezetékjog a kijelölt nyomvonalra…", self.vezetekjog_ablak, "VJ"),
                        ("Vezetékjog szétosztása földrészletenként…", self.vj_szetosztas, None))),
            ("Ellenőrzés", (("Ellenőrzés futtatása", self.ellenoriz, "F9"), ("Következő hiba", self.kovetkezo_hiba, None),
                            ("Import-összesítő (árva pontok, nem csatlakozó határok…)", self.import_osszesito, None),
                            ("Ellenőrzési beállítások…", self.ellenorzes_beallitas, None),
                            ("Ellenőrző mérés (betöltött koordinátákból)…", self.ellenorzo_meres, None),
                            None, ("Hibák magyarázata (szövegesen)", self.ai_hibak, None))),
            ("Vázrajz", (("Változási vázrajz és területkimutatás…", self.vazrajz, None),
                         ("Mérési vázlat (PDF + zippelt DXF)", self.meresi_vazlat, None),
                         ("Beadási csomag (minden beadandó egy mappába)…", self.beadasi_csomag, None),
                         ("Kitűzési dokumentáció (pontok, vázlat, jegyzőkönyv)", self.kituzesi_dok, None),
                         ("Koordinátajegyzék (új és megszűnő pontok)…", self.koord_jegyzek, None),
                         ("Aranykorona-értékek (AK/ha)…", self.ak_ablak, None),
                         ("Érintett szomszédok (kiértesítéshez)…", self.szomszedok_lista, None), None,
                         ("Új határok méretezése", self.hatarok_meretezese, None),
                         ("Ortogonális méretezés (a rajzolt alapvonalra)", self.ortogonalis_meretezes, None), None,
                         ("Változás leírása (szövegesen)", self.ai_leiras, None))),
            ("E-ING", (("Adatigénylés előkészítése…", self.adatigenyles, None),
                       ("E-ING megnyitása a böngészőben", self.eing_megnyit, None), None,
                       ("Kapott adatszolgáltatás megnyitása (ZIP, ASICE vagy GML)…", self.adatszolgaltatas_be, None),
                       ("Letöltések figyelése (új adatszolgáltatás)", self.letoltes_figyeles, "kapcsolo:figyel"), None,
                       ("Igénylések naplója…", self.igenyles_naplo, None))),
            ("Eszközök", (("Szöveges parancs…", self.szoveges_parancs, None),
                          ("Pontok vonallá (pontszámokból)…", self.pontszam_ablak, None), None,
                          ("Azonosítási tábla (új ↔ mért pontszám)…", self.azonositas_ablak, None),
                          ("Új pontok átszámozása…", self.atszamoz_ablak, None),
                          ("Pontkódolás (új pontok)…", self.pontkod_ablak, None), None,
                          ("Méretfajták formátuma…", self.meretforma_ablak, None))),
        )
        self.terulet_mod = tk.StringVar(value="raosztas")
        self.figyel_v = tk.BooleanVar(value=False)
        self.terulet_mod.trace_add("write", lambda *_: setattr(self.sz, "terulet_mod", self.terulet_mod.get())
                                   if self.sz is not None else None)
        self._menuk = {}
        for cim, elemek in menuk:
            mb = TM.regisztral(tk.Menubutton(sav, text=cim, font=TM.BETU["alap"], padx=9, pady=4, relief="flat",
                                             borderwidth=0, cursor="hand2"), "menusor")
            mb.pack(side="left")
            m = TM.regisztral(tk.Menu(mb, tearoff=0, font=TM.BETU["alap"]), "menu")
            for e in elemek:
                if e is None:
                    m.add_separator()
                elif e[2] and e[2].startswith("radio:"):
                    m.add_radiobutton(label=e[0], variable=self.terulet_mod, value=e[2][6:])
                elif e[2] == "kapcsolo:figyel":
                    m.add_checkbutton(label=e[0], variable=self.figyel_v, command=e[1])
                else:
                    m.add_command(label=e[0], command=e[1], accelerator=e[2] or "")
            mb.configure(menu=m)
            self._menuk[cim] = m

    def _panel(self, bal):
        # ---- lent: végrehajtás, visszavonás, kijelölés
        also = ttk.Frame(bal, style="Card.TFrame")
        also.pack(side="bottom", fill="x")
        self.kij_v = tk.StringVar(value="Kijelölve: –")
        ttk.Label(also, textvariable=self.kij_v, style="CardMuted.TLabel", wraplength=TM.P(230)).pack(side="bottom",
                                                                                                    anchor="w", pady=(6, 0))
        sor = ttk.Frame(also, style="Card.TFrame")
        sor.pack(side="bottom", fill="x", pady=(6, 0))
        ttk.Button(sor, text="Visszavonás", command=self.visszavonas, padding=(8, 4)).pack(side="left", fill="x", expand=True)
        ttk.Button(sor, text="Ellenőrzés", command=self.ellenoriz, padding=(8, 4)).pack(side="left", fill="x", expand=True,
                                                                                       padx=(6, 0))
        ttk.Button(also, text="Végrehajtás", style="Accent.TButton", command=self.vegrehajt).pack(side="bottom", fill="x")

        v = ttk.Frame(bal, style="Card.TFrame")
        v.pack(fill="both", expand=True)
        self.pnb = None
        ttk.Label(v, text="VÁLTOZÁS", style="Csoport.TLabel").pack(anchor="w")
        rovid = {"osztatlan": "Osztatlan közös megszüntetése", "kituzes148": "Fttv. 14. § (hibahatáron belül)",
                 "epulet": "Épület", "muvelesi_ag": "Művelési ág, minőségi osztály"}
        for k, nev in EV.TIPUSOK.items():
            ttk.Radiobutton(v, text=rovid.get(k, nev.split(" (")[0]), value=nev, variable=self.tipus, style="Card.TRadiobutton",
                            command=self._tipus_valt).pack(anchor="w", pady=1)
        self.sugo = ttk.Label(v, style="CardMuted.TLabel", wraplength=TM.P(230), justify="left")
        self.sugo.pack(anchor="w", fill="x", pady=(8, 0))
        bal.bind("<Configure>", lambda e: self.sugo.configure(wraplength=max(120, e.width - 30)), add="+")
        self.extra = ttk.Frame(v, style="Card.TFrame")
        self.extra.pack(fill="x", pady=(6, 0))
        self.hrsz_sor = ttk.Frame(self.extra, style="Card.TFrame")
        ttk.Label(self.hrsz_sor, text="Új hrsz-ek (vesszővel; üresen: javaslat)", style="CardMuted.TLabel").pack(anchor="w")
        self.hrsz_v = tk.StringVar()
        ttk.Entry(self.hrsz_sor, textvariable=self.hrsz_v).pack(fill="x")
        self.muv_sor = ttk.Frame(self.extra, style="Card.TFrame")
        agak = [f"{n} ({k})" for k, n in EK.muvelesi_agak().items() if k != EK.NEM_ISMERT_MUVAG]
        mos = [f"{n} ({k})" for k, n in EK.minosegi_osztalyok().items()]
        self.muv1, self.mo1 = tk.StringVar(value=agak[9]), tk.StringVar(value=mos[2])
        self.muv2, self.mo2 = tk.StringVar(value=agak[4]), tk.StringVar(value=mos[3])
        for cim, mv, ov in (("A rajzolt rész (vagy az egész)", self.muv1, self.mo1), ("A maradék rész", self.muv2, self.mo2)):
            ttk.Label(self.muv_sor, text=cim, style="CardMuted.TLabel").pack(anchor="w", pady=(4, 0))
            ttk.Combobox(self.muv_sor, textvariable=mv, values=agak, state="readonly").pack(fill="x")
            ttk.Combobox(self.muv_sor, textvariable=ov, values=mos, state="readonly").pack(fill="x", pady=(2, 0))
        self.ep_sor = ttk.Frame(self.extra, style="Card.TFrame")
        ttk.Label(self.ep_sor, text="Épület fajtája", style="CardMuted.TLabel").pack(anchor="w")
        of = EK.obj_fels()
        self.ep_v = tk.StringVar(value=f"CA01 – {of.get('CA01')}")
        ttk.Combobox(self.ep_sor, textvariable=self.ep_v, values=[f"{k} – {of.get(k)}" for k in EK.tipus_obj_fels("EPULETEK")],
                     state="readonly").pack(fill="x")
        ttk.Button(self.ep_sor, text="Kijelölt épület törlése", command=self.epulet_torol,
                   style="Muvelet.TButton").pack(fill="x", pady=(4, 0))
        self.psz_v = tk.StringVar()
        self._tipus_valt()

    # ---------------------------------------------------------------- menüből hívott párbeszédek
    def tipus_valaszt(self, kod):
        self.tipus.set(EV.TIPUSOK[kod])
        self._tipus_valt()

    def rl_retegek(self):
        self.rl.retegkezelo()

    def _kijelolt_adatai(self):
        if self.kijelolt:
            self.attributumok(self.kijelolt[0])
        else:
            messagebox.showinfo("Adatok", "Jelölj ki egy objektumot a rajzon.", parent=self)

    RAJZTIPUS = {
        "terkep": {"foldreszlet": 1, "alreszlet": 1, "minoseg": 0, "epulet": 1, "megszuno": 0, "reszletpont": 1,
                   "pontszam": 0, "felirat": 1, "cimkoord": 1, "segedpont": 1},
        "vazrajz": {"foldreszlet": 1, "alreszlet": 1, "minoseg": 0, "epulet": 1, "megszuno": 1, "reszletpont": 1,
                    "pontszam": 1, "felirat": 1, "cimkoord": 0, "segedpont": 0},
        "vazlat": {"foldreszlet": 1, "alreszlet": 0, "minoseg": 0, "epulet": 1, "megszuno": 0, "reszletpont": 1,
                   "pontszam": 1, "felirat": 1, "cimkoord": 0, "segedpont": 1},
    }

    def rajztipus(self, nev):
        """Rétegkészlet egy kattintással: E-ING térkép, változási vázrajz, mérési vázlat."""
        for k, v in self.RAJZTIPUS[nev].items():
            if k in self.rl.reteg:
                self.rl.reteg[k].set(bool(v))
        self.rajzol()

    def _parbeszed(self, cim):
        w = tk.Toplevel(self)
        w.title(cim)
        w.transient(self.winfo_toplevel())
        w.resizable(False, False)
        TM.regisztral(w, "parbeszed")
        f = ttk.Frame(w, padding=14, style="Card.TFrame")
        f.pack(fill="both", expand=True)
        return w, f

    def osztas_ablak(self):
        """Telekosztás adott területre vagy egyenlő részekre (a kijelölt földrészleten)."""
        w, o = self._parbeszed("Osztás adott területre")
        for cim, var in (("Levágandó terület (m²)", self.oszt_ter), ("vagy egyenlő részek száma", self.oszt_db)):
            ttk.Label(o, text=cim, style="CardMuted.TLabel").pack(anchor="w", pady=(6, 0))
            ttk.Entry(o, textvariable=var, width=34).pack(fill="x")
        ttk.Label(o, text="Vágóvonal", style="CardMuted.TLabel").pack(anchor="w", pady=(8, 0))
        ttk.Radiobutton(o, text="párhuzamos eltolás", variable=self.oszt_mod, value="parhuzamos",
                        style="Card.TRadiobutton").pack(anchor="w")
        ttk.Radiobutton(o, text="forgatás egy pont körül", variable=self.oszt_mod, value="forgo",
                        style="Card.TRadiobutton").pack(anchor="w")
        ttk.Label(o, text="Alapoldal", style="CardMuted.TLabel").pack(anchor="w", pady=(8, 0))
        ttk.Combobox(o, textvariable=self.oszt_irany, state="readonly",
                     values=["utcafronttal", "északi oldallal", "déli oldallal", "keleti oldallal", "nyugati oldallal",
                             "a rajzolt két ponttal"]).pack(fill="x")
        ttk.Label(o, text="Forgatásnál az alapoldal első pontja a forgáspont.", style="CardMuted.TLabel").pack(
            anchor="w", pady=(4, 0))
        g = ttk.Frame(o, style="Card.TFrame")
        g.pack(fill="x", pady=(12, 0))
        ttk.Button(g, text="Vágóvonal számítása", style="Accent.TButton",
                   command=lambda: (self.osztas_szamit(), w.destroy())).pack(side="left")
        ttk.Button(g, text="Mégse", command=w.destroy).pack(side="left", padx=6)

    def szoveges_parancs(self):
        """Művelet szövegesen („a 103-at oszd fel 3 egyenlő részre”); a program jóváhagyás után hajtja végre."""
        w, f = self._parbeszed("Szöveges parancs")
        ttk.Label(f, text="Pl. „a 103-at oszd fel 3 egyenlő részre az utcával párhuzamosan”", style="CardMuted.TLabel").pack(
            anchor="w")
        self.ai_szoveg = TM.regisztral(tk.Text(f, height=4, width=60, wrap="word", relief="flat", padx=6, pady=4,
                                               highlightthickness=1, font=TM.BETU["alap"]), "szoveg")
        self.ai_szoveg.pack(fill="x", pady=(6, 0))
        self.ai_szoveg.focus_set()
        ttk.Label(f, textvariable=self.ai_allapot, style="CardMuted.TLabel").pack(anchor="w", pady=(4, 0))
        g = ttk.Frame(f, style="Card.TFrame")
        g.pack(fill="x", pady=(10, 0))
        ttk.Button(g, text="Értelmezés", style="Accent.TButton", command=self.ai_parancs).pack(side="left")
        ttk.Button(g, text="Bezárás", command=w.destroy).pack(side="left", padx=6)

    def pontszam_ablak(self):
        w, f = self._parbeszed("Pontok vonallá")
        ttk.Label(f, text="Pontszámok szóközzel (részletpontok, betöltött koordinátajegyzék, Geodéziai számítások);\n"
                          "ha az utolsó = az első, zárt alakzat lesz.", style="CardMuted.TLabel").pack(anchor="w")
        e = ttk.Entry(f, textvariable=self.psz_v, width=50)
        e.pack(fill="x", pady=(6, 0))
        e.focus_set()
        e.bind("<Return>", lambda ev: self.pontszamok())
        ttk.Label(f, textvariable=self.kulso_v, style="CardMuted.TLabel").pack(anchor="w", pady=(4, 0))
        g = ttk.Frame(f, style="Card.TFrame")
        g.pack(fill="x", pady=(10, 0))
        ttk.Button(g, text="Vonal rajzolása", style="Accent.TButton", command=self.pontszamok).pack(side="left")
        ttk.Button(g, text="Bezárás", command=w.destroy).pack(side="left", padx=6)

    def koord_jegyzek(self):
        if not self._van():
            return
        alap = os.path.splitext(os.path.basename(self.ut))[0]
        ut = filedialog.asksaveasfilename(parent=self, title="Koordinátajegyzék", defaultextension=".xlsx",
                                          initialfile=f"{alap}_koordinatajegyzek.xlsx", filetypes=[("Excel", "*.xlsx")])
        if not ut:
            return
        try:
            nu, nm = EZ.koordinatajegyzek_xlsx(self.a, ut, self.sz.terulet_tabla, mert=self.kulso_pontok)
        except OSError as e:
            messagebox.showerror("Koordinátajegyzék", _LR.hibauzenet(e, "koordinata"), parent=self)
            return
        self._naplo(f"Koordinátajegyzék: {nu} új, {nm} megszűnő pont → {ut}\n")

    # ---------------------------------------------------------------- aranykorona
    def _ak_tar(self):
        """Az AK/ha táblázat településenként az alkalmazás állapotában (a program megjegyzi)."""
        all_ = self.app.allapot.setdefault("eing_ak", {}) if self.app is not None and hasattr(self.app, "allapot") \
            else getattr(self, "_ak_helyi", None) or self.__dict__.setdefault("_ak_helyi", {})
        f0 = next(iter(self.a.tipusu("FOLDRESZLETEK")), None) if self.a is not None else None
        return all_.setdefault(str(f0.get("TELEPULES_ID") if f0 else ""), {})

    def ak_tabla(self):
        return {k: v for k, v in self._ak_tar().items() if v not in (None, "")}

    def ak_ablak(self):
        """A kataszteri tiszta jövedelem (AK/ha) megadása művelési ág és minőségi osztály szerint; a területkimutatás
        AK-oszlopa ebből számol (terület ha × AK/ha)."""
        if not self._van():
            return
        parok = EZ.ak_parok(self.a)
        if not parok:
            messagebox.showinfo("Aranykorona", "A változás előtti és utáni állapotban nincs minőségi osztályba sorolt "
                                "termőföld (kivett területnek nincs aranykorona-értéke).", parent=self)
            return
        tar = self._ak_tar()
        w, f = self._parbeszed("Aranykorona-értékek")
        ttk.Label(f, text="Kataszteri tiszta jövedelem (AK/ha) a település osztályozási táblája szerint.\n"
                          "A program településenként megjegyzi; a területkimutatásba terület (ha) × AK/ha kerül.",
                  style="CardMuted.TLabel", justify="left").grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 8))
        vv = {}
        for i, (k, nev) in enumerate(parok, 1):
            ttk.Label(f, text=nev, style="CardFej.TLabel").grid(row=i, column=0, sticky="w", pady=2)
            v = tk.StringVar(value=str(tar.get(k, "")).replace(".", ","))
            ttk.Entry(f, textvariable=v, width=12).grid(row=i, column=1, padx=(10, 0), pady=2)
            vv[k] = v

        def ment():
            for k, v in vv.items():
                s = v.get().strip().replace(",", ".")
                try:
                    tar[k] = float(s) if s else ""
                except ValueError:
                    messagebox.showinfo("Aranykorona", f"Nem szám: {v.get()}", parent=w)
                    return
            if self.app is not None and hasattr(self.app, "_ment"):
                self.app._ment()
            e, u = EZ.allapotok(self.a)
            ossz = lambda lista: next((s[5] for s in EZ.kimutatas_sorok(lista, self.ak_tabla()) if s[2] == "Mindösszesen"), "")
            self._naplo(f"Aranykorona: előtte {ossz(e) or '–'} AK, utána {ossz(u) or '–'} AK\n")
            w.destroy()
        g = ttk.Frame(f, style="Card.TFrame")
        g.grid(row=len(parok) + 1, column=0, columnspan=2, sticky="w", pady=(12, 0))
        ttk.Button(g, text="Mentés", style="Accent.TButton", command=ment).pack(side="left")
        ttk.Button(g, text="Mégse", command=w.destroy).pack(side="left", padx=6)

    # ---------------------------------------------------------------- munkaterület (változásvezetési mód)
    def munkaterulet_beallit(self, foldreszletek=None):
        """Csak a munkaterület (a kijelölt földrészletek) objektumai szerkeszthetők; a többi halványan látszik, nem
        jelölhető ki, és a program nem módosítja – a mentett GML-ben változatlan marad."""
        if not self._van():
            return
        fr = foldreszletek or [o for o in self.kijelolt if o.tipus == "FOLDRESZLETEK"]
        if not fr:
            messagebox.showinfo("Munkaterület", "Jelöld ki a munkaterület földrészleteit.", parent=self)
            return
        from shapely.ops import unary_union
        self.munkaterulet = unary_union([EG.poligon(o.geometria) for o in fr if o.geometria]).buffer(0.05)
        self._mt_hrsz = [o.get("HRSZ") for o in fr]
        self._naplo(f"Munkaterület: {', '.join(self._mt_hrsz)} – a többi objektum nem szerkeszthető.\n")
        self._frissit()

    def munkaterulet_torol(self):
        self.munkaterulet = None
        self._naplo("Munkaterület megszüntetve – minden objektum szerkeszthető.\n")
        self._frissit()

    def munkateruleten(self, o):
        mt = getattr(self, "munkaterulet", None)
        if mt is None or o is None:
            return True
        g = o.geometria
        if not g:
            return True
        from shapely.geometry import Point
        if isinstance(g, tuple):
            return mt.contains(Point(g))
        return mt.contains(EG.poligon(g).representative_point())

    def _munkaterulet_ellenor(self):
        """A munkaterületen kívül módosult objektumok (figyelmeztetés)."""
        if getattr(self, "munkaterulet", None) is None or self.a is None:
            return []
        v = self.a.valtozasok()
        return [EC.Hiba("figyelmeztetes", "MUNKATERULET", f"A munkaterületen kívül módosult: {o.tipus} "
                        f"{o.get('HRSZ') or o.get('PONTSZAM') or ''}", o)
                for o in v["uj"] + v["modositott"] if o.tipus != "RESZLETPONTOK" and not self.munkateruleten(o)]

    # ---------------------------------------------------------------- méretezés (mérési és kitűzési vázlat)
    def hatarok_meretezese(self):
        """Az új és a módosult földrészlethatárok minden új szakaszára méret kerül (a segédrajz MERET rétegére)."""
        if not self._van():
            return
        from eing import cad as CAD
        kulcs = lambda p, q: tuple(sorted(((round(p[0], 2), round(p[1], 2)), (round(q[0], 2), round(q[1], 2)))))
        regi = set()
        for tip, _, g in (self.a.eredeti_obj or {}).values():
            if tip == "FOLDRESZLETEK" and g and not isinstance(g, tuple):
                for r in g:
                    regi |= {kulcs(p, q) for p, q in zip(r, r[1:] + r[:1])}
        uj, volt = [], set()
        for o in self.a.tipusu("FOLDRESZLETEK"):
            if self.a.allapot(o) == "valtozatlan" or not o.geometria:
                continue
            for r in o.geometria:
                for p, q in zip(r, r[1:] + r[:1]):
                    k = kulcs(p, q)
                    if k in regi or k in volt or math.dist(p, q) < 0.05:
                        continue
                    volt.add(k)
                    uj.append(CAD.meret(p, q, 1.5, "MERET"))       # óramutató szerinti gyűrű: bal oldal = kifelé
        if not uj:
            messagebox.showinfo("Méretezés", "Nincs új határszakasz (előbb hajts végre egy változást).", parent=self)
            return
        self.rl.hozzaad_tobb(uj)
        self._naplo(f"Méretezés: {len(uj)} új határszakasz.\n")

    def ortogonalis_meretezes(self):
        """Ortogonális méretezés: az új részletpontok abszcisszája és ordinátája a rajzolt alapvonalra (az első
        kijelölt vagy legutóbb rajzolt kétpontos vonal), a talppontig húzott merőlegessel."""
        if not self._van():
            return
        from eing import cad as CAD
        jel = [e for e in self.rl.ent if e["t"] == "vonal" and len(e["p"]) >= 2]
        kij = [e for e in jel if e["id"] in self.rl.kij]
        alap = (kij or jel[-1:] or [None])[0]
        if alap is None:
            messagebox.showinfo("Ortogonális méretezés", "Rajzolj egy alapvonalat (Vonal), majd indítsd újra.", parent=self)
            return
        (x0, y0), (x1, y1) = alap["p"][0], alap["p"][1]
        h = math.hypot(x1 - x0, y1 - y0) or 1
        ux, uy = (x1 - x0) / h, (y1 - y0) / h
        uj = []
        for o in self.a.tipusu("RESZLETPONTOK"):
            if self.a.allapot(o) != "uj" or not isinstance(o.geometria, tuple):
                continue
            px, py = o.geometria
            ab = (px - x0) * ux + (py - y0) * uy
            orr = -(px - x0) * uy + (py - y0) * ux
            talp = (x0 + ux * ab, y0 + uy * ab)
            uj.append(CAD.vonal([talp, (px, py)], reteg="MERET"))
            uj.append(CAD.szoveg((px + 0.3, py + 0.3), f"{o.get('PONTSZAM') or ''}: {ab:.2f} / {orr:+.2f}", 0.6,
                                 reteg="MERET"))
        if not uj:
            messagebox.showinfo("Ortogonális méretezés", "Nincs új részletpont.", parent=self)
            return
        self.rl.hozzaad_tobb(uj)
        self._naplo(f"Ortogonális méretezés: {len(uj) // 2} pont (abszcissza / ordináta) az alapvonalra.\n")

    # ---------------------------------------------------------------- raszteres háttér, képexport
    def raszter_be(self, ut=None):
        from eing import raszter as RA
        ut = ut or filedialog.askopenfilename(parent=self, title="Georeferált kép (világfájllal vagy GeoTIFF)",
                                              filetypes=[("Kép", "*.tif *.tiff *.jpg *.jpeg *.png *.bmp"),
                                                         ("Minden fájl", "*.*")])
        if not ut:
            return None
        try:
            r = RA.Raszter(ut)
        except Exception as e:
            messagebox.showerror("Raszteres háttér", _LR.hibauzenet(e, "raszter"), parent=self)
            return None
        self.rl.raszterek = getattr(self.rl, "raszterek", []) + [r]
        if self.rl.nezet is None:
            b = r.befoglalo()
            self.rl.ide([(b[0], b[1]), (b[2], b[3])])
        self._naplo(f"Raszteres háttér: {os.path.basename(ut)} ({r.kep.size[0]}×{r.kep.size[1]} képpont, "
                    f"{abs(r.a):.3f} m/képpont){' – ' + r.figyelmeztetes if r.figyelmeztetes else ''}\n")
        self.rajzol()
        return r

    def raszter_halvanyit(self):
        for r in getattr(self.rl, "raszterek", []):
            r.halvanyitas = 0.0 if r.halvanyitas else 0.5
        self.rajzol()

    def raszter_torol(self):
        self.rl.raszterek = []
        self.rajzol()

    def kep_mentes(self):
        from eing import kep_export as KE
        alap = os.path.splitext(os.path.basename(getattr(self, "ut", "") or "rajz"))[0]
        ut = filedialog.asksaveasfilename(parent=self, title="A nézet mentése képként", defaultextension=".svg",
                                          initialfile=f"{alap}_rajz.svg",
                                          filetypes=[("SVG (vektoros)", "*.svg"), ("PNG (kép)", "*.png")])
        if not ut:
            return
        (KE.png if ut.lower().endswith(".png") else KE.svg)(self.rl.vaszon, ut)
        self._naplo(f"Kép mentve: {ut}\n")

    def kep_vagolapra(self):
        from eing import kep_export as KE
        try:
            w, h = KE.vagolapra(self.rl.vaszon)
        except OSError as e:
            messagebox.showwarning("Vágólap", _LR.hibauzenet(e, "vagolap"), parent=self)
            return
        self.rl.allapot(f"A rajz a vágólapon ({w}×{h} képpont) – beilleszthető pl. egy Word-iratba.")

    # ---------------------------------------------------------------- jegyzőkönyvek
    def _xlsx_ut(self, cim, utotag):
        alap = os.path.splitext(os.path.basename(self.ut))[0]
        return filedialog.asksaveasfilename(parent=self, title=cim, defaultextension=".xlsx",
                                            initialfile=f"{alap}_{utotag}.xlsx", filetypes=[("Excel", "*.xlsx")])

    def teruletszamitas_jk(self):
        if not self._van():
            return
        from eing import jegyzokonyv as J
        ut = self._xlsx_ut("Területszámítási jegyzőkönyv", "teruletszamitas")
        if ut:
            n = J.teruletszamitas_xlsx(self.a, ut, csak_valtozott=True)
            self._naplo(f"Területszámítási jegyzőkönyv: {n} földrészlet → {ut}\n")

    def ellenorzo_meres(self):
        """A betöltött (mért) koordinátajegyzék pontjainak összevetése az állomány részletpontjaival."""
        if not self._van():
            return
        if not self.kulso_pontok:
            if messagebox.askyesno("Ellenőrző mérés", "Előbb töltsd be a mért pontok koordinátajegyzékét. Betöltöd most?",
                                   parent=self):
                self.koord_be()
            if not self.kulso_pontok:
                return
        from tkinter import simpledialog
        from eing import jegyzokonyv as J
        hatar = simpledialog.askfloat("Ellenőrző mérés", "Hibahatár (m):", initialvalue=0.10, minvalue=0.001,
                                      parent=self)
        if hatar is None:
            return
        sorok = J.ellenorzo_meres(self.a, self.kulso_pontok, hatar)
        if not sorok:
            messagebox.showinfo("Ellenőrző mérés", "A betöltött pontok pontszámai között nincs az állomány "
                                "részletpontjaival egyező.", parent=self)
            return
        rossz = [s for s in sorok if not s[4]]
        self._naplo(f"Ellenőrző mérés: {len(sorok)} pont, hibahatáron kívül {len(rossz)}"
                    + (": " + ", ".join(f"{s[0]} ({s[3]:.3f} m)" for s in rossz[:10]) if rossz else "") + "\n")
        ut = self._xlsx_ut("Ellenőrző mérés jegyzőkönyve", "ellenorzo_meres")
        if ut:
            J.ellenorzo_meres_xlsx(self.a, self.kulso_pontok, ut, hatar)
            self._naplo(f"  jegyzőkönyv: {ut}\n")

    def szomszedok_lista(self):
        if not self._van():
            return
        from eing import jegyzokonyv as J
        sorok = J.szomszedok(self.a)
        if not sorok:
            messagebox.showinfo("Szomszédok", "Még nincs változás, vagy a változásnak nincs szomszédos földrészlete.",
                                parent=self)
            return
        self._naplo("Érintett szomszédok: " + ", ".join(f"{h} ({l} m)" for h, l, _ in sorok) + "\n")
        ut = self._xlsx_ut("Érintett szomszédos földrészletek", "szomszedok")
        if ut:
            J.szomszedok_xlsx(self.a, ut)
            self._naplo(f"  lista: {ut}\n")

    # ---------------------------------------------------------------- ellenőrzési beállítások
    ELLENORZESEK = (("SEMA", "Séma (XSD)"), ("OBJ_FELS", "Objektumféleség"), ("RETEG", "Réteg"),
                    ("KOTELEZO", "Kötelező mezők"), ("MUVEL_AG", "Művelési ág"), ("MIN_OSZT", "Minőségi osztály"),
                    ("GEOMETRIA", "Geometria"), ("KORULJARAS", "Körüljárás"), ("KIS_TERULET", "Kis terület"),
                    ("TERULET", "Jogi és számított terület"), ("HRSZ", "Helyrajzi szám"), ("ATFEDES", "Átfedés"),
                    ("ALRESZLET", "Alrészletek"), ("ALATORES", "Alátörések"), ("LEFEDES", "Lefedés"),
                    ("TERULET_OSSZEG", "Területösszegek"), ("EPULET_SZAM", "Épület sorszáma"),
                    ("EPULET_FELIRAT", "Épület felirata"), ("EPULET_HATAR", "Épület a földrészleten"),
                    ("FRSZ_ID", "FRSZ_ID"), ("ALR_ID", "ALR_ID"), ("VALTOZAS", "Változás"), ("PONTSZAM", "Pontszámok"),
                    ("RESZLETPONT", "Részletpont a töréspontokban"), ("MUNKATERULET", "Munkaterület"),
                    ("TELEPULES", "Település"), ("FEKVES", "Fekvés"), ("MINOSEG", "Minőség"), ("RETEG_NEV", "Rétegnév"),
                    ("PONT_KOZEL", "Közeli pontok eltérő pontszámmal"), ("CIMKOORD", "Címkoordináta helye"),
                    ("EGYENES", "Majdnem egyenes töréspont"))

    def _kikapcsolt(self):
        all_ = self.app.allapot.setdefault("eing", {}) if self.app is not None and hasattr(self.app, "allapot") \
            else self.__dict__.setdefault("_ell_helyi", {})
        return all_.setdefault("kikapcsolt_ellenorzesek", [])

    def _ellenorzes(self):
        """Az ellenőrzés eredménye a munkaterület-figyelmeztetéssel, a kikapcsolt ellenőrzések nélkül (mindenhol ezt
        használja a program: ellenőrzés, mentés, vázrajz, hibamagyarázat)."""
        ki = set(self._kikapcsolt())
        return [x for x in EC.ellenoriz(self.a) + self._munkaterulet_ellenor() if x.kod not in ki]

    def ellenorzes_beallitas(self):
        """Mely ellenőrzések fussanak (a program megjegyzi). A kikapcsolt ellenőrzés üzenetei nem jelennek meg."""
        ki = set(self._kikapcsolt())
        w, f = self._parbeszed("Ellenőrzési beállítások")
        ttk.Label(f, text="A kikapcsolt ellenőrzések üzenetei nem jelennek meg (a leadás előtt ajánlott mindet "
                          "bekapcsolni).", style="CardMuted.TLabel", wraplength=520).grid(row=0, column=0, columnspan=3,
                                                                                         sticky="w", pady=(0, 6))
        vv = {}
        for i, (kod, nev) in enumerate(self.ELLENORZESEK):
            v = tk.BooleanVar(value=kod not in ki)
            ttk.Checkbutton(f, text=nev, variable=v).grid(row=1 + i // 3, column=i % 3, sticky="w", padx=(0, 12), pady=1)
            vv[kod] = v

        def ment():
            lst = self._kikapcsolt()
            lst[:] = [k for k, v in vv.items() if not v.get()]
            if self.app is not None and hasattr(self.app, "_ment"):
                self.app._ment()
            w.destroy()
            if self.a is not None:
                self.ellenoriz()
        g = ttk.Frame(f, style="Card.TFrame")
        g.grid(row=2 + len(self.ELLENORZESEK) // 3, column=0, columnspan=3, sticky="w", pady=(10, 0))
        ttk.Button(g, text="Mentés", style="Accent.TButton", command=ment).pack(side="left")
        ttk.Button(g, text="Mind be", command=lambda: [v.set(True) for v in vv.values()]).pack(side="left", padx=6)
        ttk.Button(g, text="Mégse", command=w.destroy).pack(side="left")

    # ---------------------------------------------------------------- E-ING-kapcsolat
    def _eing_all(self):
        return self.app.allapot.setdefault("eing", {}) if self.app is not None and hasattr(self.app, "allapot") \
            else self.__dict__.setdefault("_eing_helyi", {})

    def eing_megnyit(self):
        import webbrowser
        from eing import adatigenyles as AI_
        webbrowser.open(AI_.EING_BELEPES)
        self.rl.allapot("Az E-ING belépési oldala a böngészőben – a belépés ügyfélkapus azonosítással történik.")

    def adatigenyles(self):
        """Földmérési adatszolgáltatás igénylésének előkészítése: mezők, munkaterület-fájlok, csomag, E-ING megnyitása."""
        from eing import adatigenyles as AI_
        all_ = self._eing_all()
        ad = AI_.igenyles_adatai(self.a, self.kijelolt if self.a is not None else (),
                                 megbizo=all_.get("utolso_megbizo") or None)
        w, f = self._parbeszed("Adatigénylés előkészítése")
        ttk.Label(f, text="Az igénylést az E-ING felületén a saját ügyfélkapus belépéseddel indítod; itt előkészítjük a "
                          "mezőket és a munkaterület-fájlt.", style="CardMuted.TLabel", wraplength=560,
                  justify="left").grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 8))
        vv = {}
        sorok = (("telepules", "Település"), ("fekves", "Fekvés"), ("hrsz", "Helyrajzi szám(ok)"),
                 ("munka_jellege", "A munka jellege"), ("munkaszam", "Munkaszám"), ("megbizo", "Megbízó"),
                 ("megjegyzes", "Megjegyzés"))
        for i, (k, cim) in enumerate(sorok, 1):
            ttk.Label(f, text=cim).grid(row=i, column=0, sticky="w", pady=2)
            v = tk.StringVar(value=ad.get(k, ""))
            if k == "munka_jellege":
                ttk.Combobox(f, textvariable=v, values=AI_.MUNKA_JELLEGE, width=44).grid(row=i, column=1, sticky="we",
                                                                                         padx=6)
            else:
                ttk.Entry(f, textvariable=v, width=46).grid(row=i, column=1, sticky="we", padx=6)
            ttk.Button(f, text="Másol", padding=(6, 2),
                       command=lambda v=v: (w.clipboard_clear(), w.clipboard_append(v.get()))).grid(row=i, column=2)
            vv[k] = v
        n = len(sorok) + 1
        mt_v = tk.StringVar(value="kijelölt földrészletek" if any(o.tipus == "FOLDRESZLETEK" for o in self.kijelolt)
                            else "nincs munkaterület")
        ttk.Label(f, text="Munkaterület").grid(row=n, column=0, sticky="w", pady=(8, 2))
        ttk.Combobox(f, textvariable=mt_v, state="readonly", width=44,
                     values=["kijelölt földrészletek", "a rajzolt zárt alakzat(ok)", "kijelölt + rajzolt",
                             "nincs munkaterület"]).grid(row=n, column=1, sticky="we", padx=6, pady=(8, 2))
        puffer_v = tk.StringVar(value="0")
        ttk.Label(f, text="Ráhagyás (m)").grid(row=n + 1, column=0, sticky="w")
        ttk.Entry(f, textvariable=puffer_v, width=8).grid(row=n + 1, column=1, sticky="w", padx=6)
        mell = []
        mell_v = tk.StringVar(value="Megbízólevél / meghatalmazás: –")

        def mell_be():
            ut = filedialog.askopenfilename(parent=w, title="Megbízólevél (PDF)", filetypes=[("PDF", "*.pdf"),
                                                                                           ("Minden fájl", "*.*")])
            if ut:
                mell[:] = [ut]
                mell_v.set(f"Megbízólevél / meghatalmazás: {os.path.basename(ut)}")
        ttk.Button(f, text="Megbízólevél…", command=mell_be).grid(row=n + 2, column=0, sticky="w", pady=(8, 0))
        ttk.Label(f, textvariable=mell_v, style="CardMuted.TLabel").grid(row=n + 2, column=1, sticky="w", padx=6,
                                                                         pady=(8, 0))

        def keszit(megnyit=True):
            adatok = {k: v.get().strip() for k, v in vv.items()}
            adatok["telepules_kod"] = ad.get("telepules_kod", "") if adatok["telepules"] == ad.get("telepules") else ""
            mod = mt_v.get()
            kij = self.kijelolt if mod in ("kijelölt földrészletek", "kijelölt + rajzolt") else ()
            rajz = self.rl.sokszogek() if mod in ("a rajzolt zárt alakzat(ok)", "kijelölt + rajzolt") else ()
            try:
                pf = float(puffer_v.get().replace(",", ".") or 0)
            except ValueError:
                pf = 0.0
            poli = AI_.munkaterulet(kij, rajz, pf) if mod != "nincs munkaterület" else None
            if mod != "nincs munkaterület" and poli is None:
                messagebox.showinfo("Adatigénylés", "A munkaterülethez jelölj ki földrészletet vagy rajzolj zárt "
                                    "alakzatot.", parent=w)
                return
            alap = filedialog.askdirectory(parent=w, title="Hová kerüljön az igénylési csomag?")
            if not alap:
                return
            nev = "igenyles_" + (adatok["munkaszam"].replace("/", "-") or datetime.date.today().strftime("%Y%m%d"))
            m = AI_.csomag(adatok, poli, os.path.join(alap, nev), mell)
            all_["utolso_megbizo"] = adatok["megbizo"]
            all_.setdefault("igenylesek", []).append(AI_.naplo_bejegyzes(adatok, m))
            if self.app is not None and hasattr(self.app, "_ment"):
                self.app._ment()
            w.clipboard_clear()
            w.clipboard_append(AI_.osszefoglalo(adatok))
            self._naplo(f"Igénylési csomag: {m}" + (f" (munkaterület {poli.area:.0f} m²)" if poli is not None else "")
                        + "\n")
            try:
                os.startfile(m)
            except OSError:
                pass
            if megnyit:
                self.eing_megnyit()
            if not self.figyel_v.get():
                self.figyel_v.set(True)
                self.letoltes_figyeles()
            w.destroy()
        g = ttk.Frame(f, style="Card.TFrame")
        g.grid(row=n + 3, column=0, columnspan=3, sticky="w", pady=(12, 0))
        ttk.Button(g, text="Csomag elkészítése és E-ING megnyitása", style="Accent.TButton",
                   command=keszit).pack(side="left")
        ttk.Button(g, text="Csak a csomag", command=lambda: keszit(False)).pack(side="left", padx=6)
        ttk.Button(g, text="Mégse", command=w.destroy).pack(side="left")
        ttk.Label(f, text="A csomag összefoglalója a vágólapra is kerül; a munkaterület GML (EOV) és DXF formában "
                          "készül. A letöltések figyelése bekapcsol: a megérkező adatszolgáltatást a program felajánlja "
                          "megnyitásra.", style="CardMuted.TLabel", wraplength=560, justify="left").grid(
            row=n + 4, column=0, columnspan=3, sticky="w", pady=(8, 0))

    def adatszolgaltatas_be(self, ut=None):
        """A kapott adatszolgáltatás megnyitása bármilyen csomagolásban: ZIP (benne ASICE-k vagy GML), ASICE, GML vagy
        mappa. Mindent kibont, a GML-eket egy állománnyá vonja össze, beolvassa a földkönyvi adatokat, és megmutatja
        az import-összesítőt."""
        from eing import csomag as CS
        ut = ut or filedialog.askopenfilename(parent=self, title="Kapott E-ING adatszolgáltatás",
                                              filetypes=[("Adatszolgáltatás", "*.zip *.asice *.gml"),
                                                         ("Minden fájl", "*.*")])
        if not ut:
            return None
        self.config(cursor="watch")
        self.update_idletasks()
        try:
            egysegek, mappa, hibak = CS.beolvas(ut)
            a, oss = CS.egyesit(egysegek)
            fk = CS.foldkonyv(egysegek)
        except (ValueError, OSError) as e:
            self.config(cursor="")
            messagebox.showerror("Adatszolgáltatás", _LR.hibauzenet(e, "megnyitas"), parent=self)
            return None
        self.config(cursor="")
        if len(egysegek) == 1 and str(ut).lower().endswith(".gml"):
            gml = str(ut)
        else:
            nev = os.path.splitext(os.path.basename(str(ut).rstrip("/\\")))[0]
            gml = os.path.join(str(mappa), f"{nev}_osszevont.gml" if oss["egysegek"] > 1 else f"{nev}.gml")
            a.ment(gml)
            a.ut = gml
        self._betolt(a, gml)
        self.foldkonyv = fk
        extra = []
        if oss["egysegek"] > 1:
            extra.append(f"{oss['egysegek']} adatszolgáltatási egység (hrsz) egy állományba vonva: {oss['objektum']} "
                         f"objektum ({oss['atfedes']} átfedő, egyszer szerepel). Az összevont állomány: {gml}")
        if not str(ut).lower().endswith(".gml"):
            extra.append(f"Kibontva ide (PDF-ek, földkönyv, kísérőbizonylat): {mappa}")
        if fk:
            extra.append(f"Földkönyvi adat: {len(fk)} földrészlet (kijelöléskor az Adatok lapon látszik).")
        extra += hibak
        self._naplo("".join(f"  {x}\n" for x in extra))
        self._igenyles_parosit(os.path.basename(str(ut)))
        self.import_osszesito(extra="\n".join(extra))
        return gml

    def adatszolgaltatas_mappa(self):
        from tkinter import filedialog as fd
        m = fd.askdirectory(parent=self, title="Adatszolgáltatás mappája (benne ASICE / GML / ZIP)")
        if m:
            self.adatszolgaltatas_be(m)

    def import_osszesito(self, extra=""):
        """Az import-összesítő: rétegenkénti darabszám és a beolvasott adat hibái (árva pontok, nem csatlakozó
        határok, átfedések…), kijelölhető tételekkel."""
        if not self._van():
            return None
        from eing import import_ablak as IA, import_jelentes as IJ
        j = IJ.keszit(self.a)
        self._naplo(f"Import-összesítő: {j['osszegzes']}\n")
        return IA.ImportAblak(self.winfo_toplevel(), j, mutat=self._import_mutat, extra=extra)

    def _import_mutat(self, t):
        o = t.get("obj")
        if o is not None and o in self.a.objektumok:
            self.kijelolt = [o]
            self._adatok_frissit()
        if t.get("y") is not None:
            self._ide([(t["y"], t["x"])])
            self.rl.jelolo = (t["y"], t["x"])
        self.rajzol()

    def _igenyles_parosit(self, fajlnev=""):
        """A megnyitott adatszolgáltatás párosítása az előkészített igénylésekkel: legalább egy helyrajzi szám egyezzen;
        a pontszám a célterület és a többi hrsz egyezése, valamint a település; ha több illik egyformán, a legutóbbi. Vissza: a párosított naplóbejegyzés vagy None."""
        if self.a is None:
            return None
        hrsz = {f.get("HRSZ") for f in self.a.tipusu("FOLDRESZLETEK")} - {None, ""}
        er = self.a.erintett_geobj_ids
        targy = {f.get("HRSZ") for f in self.a.tipusu("FOLDRESZLETEK") if f.geobj_id in er} if er else set()
        from eing import kodok as K_
        f0 = next(iter(self.a.tipusu("FOLDRESZLETEK")), None)
        tel = (K_.telepules_nev(f0.szam("TELEPULES_ID")) or "") if f0 else ""
        legjobb, pont = None, 0
        for b in self._eing_all().get("igenylesek", []):
            if b.get("allapot") != "előkészítve":
                continue
            kert = {x.strip() for x in re.split(r"[,;\s]+", b.get("hrsz", "")) if x.strip()}
            kozos = kert & hrsz
            if not kozos:                              # helyrajzi szám egyezése nélkül (csak a település) nem páros
                continue
            p = 3 * len(kert & targy) + len(kozos) + (2 if tel and b.get("telepules") == tel else 0)
            if p >= pont:
                legjobb, pont = b, p
        if legjobb is not None:
            legjobb["allapot"] = f"megérkezett ({datetime.date.today():%Y.%m.%d.})"
            legjobb["adatszolgaltatas"] = fajlnev
            if self.app is not None and hasattr(self.app, "_ment"):
                self.app._ment()
            self._naplo(f"Az adatszolgáltatás az igényléshez kapcsolva: {legjobb.get('munkaszam') or legjobb['datum']}\n")
        return legjobb

    def letoltes_figyeles(self):
        """A letöltési mappa figyelése: az újonnan letöltött E-ING-adatszolgáltatást a program felajánlja megnyitásra."""
        from eing import adatigenyles as AI_
        if not self.figyel_v.get():
            self._figyelo = None
            self.rl.allapot("Letöltések figyelése kikapcsolva.")
            return
        self._figyelo = AI_.Figyelo()
        self.rl.allapot(f"Letöltések figyelése: {self._figyelo.mappa}")

        def kor():
            fg = getattr(self, "_figyelo", None)
            if fg is None or not self.winfo_exists():
                return
            for p in fg.uj():
                if messagebox.askyesno("E-ING adatszolgáltatás", f"Megérkezett: {p.name}\nMegnyitod most?", parent=self):
                    self.adatszolgaltatas_be(str(p))
            self.after(3000, kor)
        self.after(3000, kor)

    def igenyles_naplo(self):
        lst = self._eing_all().get("igenylesek", [])
        w, f = self._parbeszed("Igénylések naplója")
        tv = ttk.Treeview(f, columns=("d", "m", "t", "h", "j", "a"), show="headings", height=12)
        for c, cim, sz in (("d", "Dátum", 130), ("m", "Munkaszám", 90), ("t", "Település", 110), ("h", "Hrsz", 150),
                           ("j", "Munka jellege", 160), ("a", "Állapot", 150)):
            tv.heading(c, text=cim)
            tv.column(c, width=sz, anchor="w")
        for b in reversed(lst):
            tv.insert("", "end", values=(b["datum"].replace("T", " "), b["munkaszam"], b["telepules"], b["hrsz"],
                                         b["munka_jellege"], b["allapot"]))
        tv.pack(fill="both", expand=True)
        if not lst:
            ttk.Label(f, text="Még nincs előkészített igénylés.", style="CardMuted.TLabel").pack(anchor="w", pady=6)

    def kovetkezo_hiba(self):
        elemek = [i for i in self.hlista.get_children() if i.isdigit()]
        if not elemek:
            return
        s = self.hlista.selection()
        i = (elemek.index(s[0]) + 1) % len(elemek) if s and s[0] in elemek else 0
        self.hlista.selection_set(elemek[i])
        self.hlista.see(elemek[i])
        self.nb.select(0)

    def _lepesek_frissit(self):
        """A munkafolyamat-sáv: kész lépés zöld pipa, az aktuális kiemelt, a hátralévő halvány."""
        c = TM.SZ
        if self.a is None:
            akt = 0
        elif not (self.a.valtozasok()["uj"] or self.a.valtozasok()["torolt"] or self.a.valtozasok()["modositott"]):
            akt = 1
        elif getattr(self, "_ellenorzott", None) != self._valtozas_szam():
            akt = 2
        elif any(x.szint == "hiba" for x in self.hibak):
            akt = 2
        else:
            akt = 4 if getattr(self, "_mentve", None) == self._valtozas_szam() else 3
        nevek = ("Megnyitás", "Változás", "Ellenőrzés", "Mentés")
        for n, l in enumerate(self._lepesek):
            kesz = n < akt
            l.configure(text=f"{'✓' if kesz else n + 1}  {nevek[n]}",
                        bg=c["kiemelo"] if n == akt else c["hatter"],
                        fg=c["kiemelo_szoveg"] if n == akt else (c["ok"] if kesz else c["halvany"]),
                        font=TM.BETU["felkover"] if n == akt else TM.BETU["kicsi"])

    def _valtozas_szam(self):
        return (len(self.visszavon), len(self.sz.naplo) if self.sz else 0)

    def _tipus_kod(self):
        return next(k for k, v in EV.TIPUSOK.items() if v == self.tipus.get())

    def _tipus_valt(self, rajz_marad=False):
        t = self._tipus_kod()
        self.sugo.config(text=SUGO.get(t, ""))
        for w in (self.hrsz_sor, self.muv_sor, self.ep_sor):
            w.pack_forget()
        if t in ("felosztas", "kisajatitas", "osztatlan", "ujraosztas"):
            self.hrsz_sor.pack(fill="x")
        elif t == "muvelesi_ag":
            self.muv_sor.pack(fill="x")
        elif t == "epulet":
            self.ep_sor.pack(fill="x")
        if not rajz_marad:
            self.rajz_torol()

    # ================================================================ osztás, AI, csere, attribútumok
    def osztas_szamit(self):
        if not self._van():
            return
        fr = [o for o in self.kijelolt if o.tipus == "FOLDRESZLETEK"]
        if len(fr) != 1:
            messagebox.showinfo("Osztás", "Jelölj ki pontosan egy földrészletet.", parent=self)
            return
        from eing import ai_seged as AS
        f = fr[0]
        p = EG.poligon(f.geometria)
        irany = self.oszt_irany.get()
        try:
            if irany == "a rajzolt két ponttal":
                pts = next((v for v in self.vonalak if len(v) >= 2), None)
                if not pts:
                    raise ValueError("Rajzolj két pontot a rajzlapon (Rajzolás › Pont vagy Vonal).")
                a_, b_ = pts[0], pts[1]
            else:
                a_, b_ = AS.oldal(self.a, f, {"utcafronttal": "utca", "északi oldallal": "eszak", "déli oldallal": "del",
                                               "keleti oldallal": "kelet", "nyugati oldallal": "nyugat"}[irany])
            db = self.oszt_db.get().strip()
            if db:
                n = int(db)
                if not 2 <= n <= 50:
                    raise ValueError("A részek száma 2 és 50 közötti egész legyen.")
                vonalak = EG.egyenlo_reszek(p, n, a_, b_)
                leir = f"{n} egyenlő rész (≈ {p.area / n:.2f} m²)"
            else:
                ter = float(self.oszt_ter.get().replace(",", ".").replace(" ", ""))
                fv = EG.forgo_osztas if self.oszt_mod.get() == "forgo" else EG.parhuzamos_osztas
                v, resz = fv(p, ter, a_, b_)
                vonalak = [v]
                leir = f"levágott rész {resz.area:.2f} m², maradék {p.area - resz.area:.2f} m²"
        except ValueError as e:
            messagebox.showinfo("Osztás", str(e) or "Adj meg területet vagy részszámot.", parent=self)
            return
        keret = p.buffer(max(2.0, 0.05 * math.sqrt(p.area)))          # a vágóvonal a földrészlet közelére vágva
        uj = []
        for v in vonalak:
            r = EG.LineString(v).intersection(keret)
            r = max(getattr(r, "geoms", [r]), key=lambda g: g.length)
            uj.append([tuple(q) for q in r.coords])
        self.vonalak = uj
        self.tipus.set(EV.TIPUSOK["felosztas"])
        self._tipus_valt(rajz_marad=True)
        self.kijelolt = [f]
        self._naplo(f"Vágóvonal számítva ({f.get('HRSZ')}): {leir}. Ellenőrizd a térképen, majd Végrehajtás.\n")
        self._frissit()

    def _ai_futtat(self, munka, kesz):
        """AI-hívás háttérszálon; az eredményt a fő szál dolgozza fel."""
        import queue, threading
        q = queue.Queue()
        self.ai_allapot.set("Dolgozik…")

        def fut():
            try:
                q.put(("ok", munka()))
            except Exception as e:
                q.put(("hiba", e))
        threading.Thread(target=fut, daemon=True).start()

        def var():
            try:
                fajta, ert = q.get_nowait()
            except queue.Empty:
                self.after(200, var)
                return
            if fajta == "hiba":
                self.ai_allapot.set("Nem sikerült.")
                messagebox.showwarning("Szöveges feldolgozás", str(ert), parent=self)
            else:
                kesz(ert)
        self.after(200, var)

    def ai_parancs(self):
        if not self._van():
            return
        szoveg = self.ai_szoveg.get("1.0", "end").strip() if self.ai_szoveg is not None else ""
        if not szoveg:
            return
        from eing import ai_seged as AS
        a, kij = self.a, list(self.kijelolt)

        def kesz(eredm):
            terv, forras = eredm
            self.ai_allapot.set(f"Értelmezés: {forras}")
            try:
                terv2, leir = AS.ellenoriz_terv(terv, self.a, kij)
            except (ValueError, TypeError) as e:
                messagebox.showinfo("Szöveges parancs", f"Nem hajtható végre:\n{e}\n\nÉrtelmezés: {terv}", parent=self)
                return
            if messagebox.askyesno("Szöveges parancs", f"{leir}\n\nVégrehajtod? (Visszavonható.)", parent=self):
                self.terv_vegrehajt(terv2)
        self._ai_futtat(lambda: AS.parancs_vegyes(szoveg, a, kij), kesz)

    def terv_vegrehajt(self, terv):
        """Egy ellenőrzött műveleti terv végrehajtása (az AI-segéd javaslata)."""
        from eing import ai_seged as AS
        m = terv["muvelet"]
        fr = [self.a.foldreszlet(h) for h in terv["hrsz"]]
        self.kijelolt = fr
        if m == "kijeloles":
            self._frissit()
            return
        if m == "ellenorzes":
            self.ellenoriz()
            return
        self._pillanat()
        elotte = len(self.sz.naplo)
        try:
            if m in ("terulet_osztas", "egyenlo_osztas"):
                self.sz.felosztas(fr[0], AS.vagovonalak(self.a, terv), terv["uj_hrsz"] or None)
            elif m == "egyesites":
                self.sz.egyesites(fr[0], fr[1:])
            elif m in ("felosztas_rajz", "hatarrendezes_rajz"):
                vonalak = [v for v in self.vonalak if len(v) >= 2]
                if not vonalak:
                    raise ValueError("Ehhez előbb rajzold meg a vonalat a térképen.")
                if m == "felosztas_rajz":
                    self.sz.felosztas(fr[0], vonalak, terv["uj_hrsz"] or None)
                else:
                    self.sz.hatarrendezes(fr, vonalak)
            elif m == "muvelesi_ag":
                self.sz.muvelesi_ag(fr[0], [(None, terv["muvelesi_ag"], terv["minosegi_osztaly"])])
            elif m == "hrsz_atnevezes":
                self.sz.hrsz_atnevez(fr[0], terv["uj_hrsz"][0])
        except ValueError as e:
            self.visszavon.pop()
            messagebox.showinfo("Szöveges parancs", str(e), parent=self)
            return
        self._naplo("Javaslat végrehajtva:\n" + "".join(f"  {s}\n" for s in self.sz.naplo[elotte:]))
        self.kijelolt, self.vonalak = [], [[]]
        self.ellenoriz(csendes=True)
        self._frissit()

    def ai_hibak(self):
        if not self._van():
            return
        from eing import ai_seged as AS
        h = [x for x in self._ellenorzes() if x.szint != "info"]
        self._hibalista(h)

        def kesz(eredm):
            s, forras = eredm
            self.ai_allapot.set(f"Forrás: {forras}")
            self._naplo(f"\nA hibák magyarázata ({forras}):\n{s.strip()}\n")
            self.nb.select(4)
        self._ai_futtat(lambda: AS.hibak_magyarazata(h), kesz)

    def ai_leiras(self):
        if not self._van():
            return
        from eing import ai_seged as AS
        elotte, utana = EZ.allapotok(self.a)
        if not elotte and not utana:
            messagebox.showinfo("Változás leírása", "Még nincs változás.", parent=self)
            return

        def kesz(eredm):
            s, forras = eredm
            self.ai_allapot.set(f"Forrás: {forras}")
            self.ai_valtozas_leiras = s.strip()
            self._naplo(f"\nA változás leírása ({forras}; ellenőrizd!):\n{s.strip()}\n")
            self.nb.select(4)
        self._ai_futtat(lambda: AS.valtozas_leirasa(self.a, list(self.sz.naplo), elotte, utana, self.sz.valtozastipus), kesz)

    def dxf_ki(self):
        if not self._van():
            return
        from eing import cad_csere as CC
        alap = os.path.splitext(os.path.basename(self.ut))[0]
        ut = filedialog.asksaveasfilename(parent=self, title="DXF export", defaultextension=".dxf",
                                          initialfile=f"{alap}_eing.dxf", filetypes=[("DXF", "*.dxf")])
        if ut:
            CC.dxf_export(self.a, ut, ents=self.rl.ent)
            self._naplo(f"DXF export: {ut}\n")

    def dxf_be(self, ut=None):
        if not self._van():
            return
        from eing import cad_csere as CC
        ut = ut or filedialog.askopenfilename(parent=self, title="Vonalak DXF-ből", filetypes=[("DXF", "*.dxf")])
        if not ut:
            return
        try:
            ents = CC.dxf_segedrajz(ut)
        except Exception as e:
            messagebox.showerror("DXF", _LR.hibauzenet(e, "dxf"), parent=self)
            return
        if not ents:
            messagebox.showinfo("DXF", "A DXF-ben nincs beolvasható rajzelem (az EING_* állományrétegeken kívül).", parent=self)
            return
        self.rl.hozzaad_tobb(ents)
        from collections import Counter
        self._naplo(f"DXF-ből a segédrajzba: {', '.join(f'{k}: {n}' for k, n in Counter(e['reteg'] for e in ents).items())}\n")

    def koord_be(self, ut=None, kerdez=None):
        kerdez = ut is None if kerdez is None else kerdez
        from eing import cad_csere as CC
        ut = ut or filedialog.askopenfilename(parent=self, title="Koordinátajegyzék",
                                              filetypes=[("Koordinátajegyzék", "*.txt *.csv *.coo"), ("Minden fájl", "*.*")])
        if not ut:
            return
        import koordinata_olvaso as KO
        all_ = self._eing_all().setdefault("koord_formatum", {"elvalaszto": "auto", "tizedes": "auto"})
        if kerdez:
            v = KO.beallito_ablak(self, ut, all_["elvalaszto"], all_["tizedes"])
            if v is None:
                return
            all_["elvalaszto"], all_["tizedes"] = v
        self.kulso_pontok = CC.koordinatak_be(ut, all_["elvalaszto"], all_["tizedes"])
        self.kulso_v.set(f"Betöltött pontok: {len(self.kulso_pontok)} ({os.path.basename(ut)})")
        self.rajzol()

    def koord_ki(self):
        if not self._van():
            return
        from eing import cad_csere as CC
        ut = filedialog.asksaveasfilename(parent=self, title="Új pontok koordinátajegyzéke", defaultextension=".csv",
                                          initialfile="uj_pontok.csv", filetypes=[("CSV", "*.csv"), ("Szöveg", "*.txt")])
        if ut:
            n = CC.koordinatak_ki(self.a, ut)
            self._naplo(f"Koordinátajegyzék: {n} új pont → {ut}\n")

    def attributumok(self, o):
        """Az objektum mezőinek szerkesztése (a séma szerint, kódlistás mezőknél választóval)."""
        import urlap
        of = EK.tipus_obj_fels(o.tipus)
        mezok = []
        for m in o.t.adatmezok:
            if m.nev in ("RETEG_ID", "RETEG_NEV", "JOGI_STATUSZ", "MODOSITAS_DATUM", "GEOBJ_ID"):
                continue
            ert = o.get(m.nev) or ""
            if m.nev == "OBJ_FELS" and of:
                mezok.append(("valaszt", m.nev, "Objektumféleség", [ert] + [k for k in of if k != ert]))
            elif m.nev == "MUVEL_AG":
                lst = [""] + [str(k) for k in EK.muvelesi_agak() if k != EK.NEM_ISMERT_MUVAG]
                mezok.append(("valaszt", m.nev, "Művelési ág (kód)", [ert] + [x for x in lst if x != ert]))
            elif m.nev == "MIN_OSZT":
                lst = [str(k) for k in EK.minosegi_osztalyok()]
                mezok.append(("valaszt", m.nev, "Minőségi osztály (kód)", [ert] + [x for x in lst if x != ert]))
            else:
                mezok.append(("szoveg", m.nev, m.nev + (" *" if m.kotelezo else ""), ert))
        u = urlap.Urlap(self, f"{o.tipus} – adatok", mezok,
                          sugo=f"GEOBJ_ID: {o.geobj_id or '– (új objektum)'} · állapot: {self.a.allapot(o)}. "
                               f"Objektumféleség: {EK.obj_fels().get(o.get('OBJ_FELS'), '')}. "
                               "Művelési ág: 4561 szántó, 4556 kert, 4557 kivett, 4552 erdő… A * a kötelező mező.")
        if not u.eredmeny:
            return
        self._pillanat()
        elotte = len(self.sz.naplo)
        try:
            self.sz.attributumok(o, dict(u.eredmeny))
        except ValueError as e:
            self.visszavon.pop()
            messagebox.showinfo("E-ING", str(e), parent=self)
            return
        self._naplo("".join(f"  {s}\n" for s in self.sz.naplo[elotte:]))
        self.ellenoriz(csendes=True)
        self._frissit()

    def _ott(self, x, y):
        """A képpont alatti objektum: épület, földrészlet (a kisebbtől a nagyobb felé)."""
        from shapely.geometry import Point
        e, n = self.rl._vilag(x, y)
        p = Point(e, n)
        for o in self.a.tipusu("EPULETEK"):
            if o.geometria and EG.poligon(o.geometria).contains(p):
                return o
        return next((o for o in self.a.tipusu("FOLDRESZLETEK") if o.geometria and EG.poligon(o.geometria).contains(p)), None)

    # ================================================================ állomány
    def megnyit(self, ut=None):
        ut = ut or filedialog.askopenfilename(parent=self, title="E-ING adatszolgáltatás (GML, ZIP, ASICE)",
                                              filetypes=[("E-ING állomány", "*.gml *.xml *.zip *.asice"),
                                                         ("Minden fájl", "*.*")])
        if not ut:
            return False
        if os.path.isdir(ut) or str(ut).lower().endswith((".zip", ".asice")):
            return self.adatszolgaltatas_be(ut) is not None
        try:
            a = EA.Allomany.megnyit(ut)
        except Exception as e:
            messagebox.showerror("E-ING – megnyitás", _LR.hibauzenet(e, "megnyitas"), parent=self)
            return False
        self._betolt(a, ut)
        self.foldkonyv = {}
        self.import_osszesito()
        return True

    def proba(self):
        if self.a is not None and not messagebox.askyesno(
                "Próbaállomány", "Betöltöd a szintetikus próbaállományt? (A mostani munka elvész, ha nem mentetted.)",
                parent=self):
            return
        ut = os.path.join(os.environ.get("TEMP", self.adatmappa), "eing_szintetikus_minta.gml")
        EM.keszit(ut)
        self._betolt(EA.Allomany.megnyit(ut), ut, proba=True)

    def _betolt(self, a, ut, proba=False):
        self.a, self.alap, self.ut = a, a, ut
        self.sz = EV.Szerkeszto(a)
        self.sz.terulet_mod = self.terulet_mod.get()
        self.munkaterulet = None
        self._vj_forras = None
        self.visszavon, self.kijelolt = [], []
        self._ellenorzott = self._mentve = None
        self.rl.ent, self.rl.kij = [], set()
        n = len(a.tipusu("FOLDRESZLETEK"))
        self.fajl_v.set(f"{ut}  ·  {n} földrészlet, {len(a.objektumok)} objektum"
                        + (" (SZINTETIKUS PRÓBAÁLLOMÁNY – nem hivatalos)" if proba or "SZINTETIKUS" in (a.meta("gmlID") or "") else ""))
        self._naplo(f"Megnyitva: {ut}\n  XSD {a.meta('xsdVersion') or '?'} · koordináták: {a.iras.mod['pont']}/{a.iras.mod['felulet']}, {a.iras.srs}, "
                    f"max. {a.iras.tized} tizedes{' (N E sorrend)' if a.iras.csere else ''}\n")
        ver = a.meta("xsdVersion")
        if ver and ver != EA.S.VERZIO:
            from collections import Counter
            igaz = a.semara_igazit()
            a.eredeti = {a.kulcs(o): o.pillanatkep() for o in a.objektumok if a.kulcs(o)}
            a.eredeti_obj = {a.kulcs(o): (o.tipus, dict(o.pillanatkep()[0]), o.geometria) for o in a.objektumok if a.kulcs(o)}
            self._naplo(f"  Az állomány a(z) {ver} séma szerint készült – igazítva a {EA.S.VERZIO}-hoz: "
                        + (", ".join(f"{t}.{m} ×{n}" for (t, m), n in Counter(igaz).most_common()) or "nincs teendő") + "\n")
        er = a.erintett_geobj_ids
        if er:
            self.kijelolt = [f for f in a.tipusu("FOLDRESZLETEK") if f.geobj_id in er]
            self._naplo(f"  Az adatszolgáltatás tárgya: {', '.join(f.get('HRSZ') for f in self.kijelolt)}\n")
        self.teljes_nezet()
        self._frissit()

    def ment(self):
        if not self._van():
            return
        h = self._ellenorzes()
        hibak = [x for x in h if x.szint == "hiba"]
        self._hibalista(h)
        if hibak and not messagebox.askyesno("Változási GML", f"Az ellenőrzés {len(hibak)} hibát talált "
                                             "(lásd az Ellenőrzés lapot). Mented így is?", parent=self):
            return
        alap = os.path.splitext(os.path.basename(self.ut))[0]
        ut = filedialog.asksaveasfilename(parent=self, title="Változási állomány mentése", defaultextension=".gml",
                                          initialfile=f"{alap}_valtozas.gml", filetypes=[("GML", "*.gml")])
        if ut:
            self.a.ment(ut)
            self._ellenorzott = self._mentve = self._valtozas_szam()
            self._naplo(f"Mentve: {ut}\n")
            self._lepesek_frissit()

    # ================================================================ műveletek
    def _van(self):
        if self.a is None:
            messagebox.showinfo("E-ING", "Előbb nyisd meg az adatszolgáltatási GML-t (vagy a próbaállományt).", parent=self)
            return False
        return True

    def _pillanat(self):
        self.visszavon.append(self._allapot_mentes())
        self.elore = []

    def _allapot_mentes(self):
        import copy
        rajz = (copy.deepcopy(self.rl.ent), set(self.rl.kij)) if getattr(self, "rl", None) else ([], set())
        if self.a is None:
            return (None, [], None, [], rajz)
        return (self.a.bajtok(), list(self.a.torolt), self.sz.valtozastipus, list(self.sz.naplo), rajz,
                list(self.sz.terulet_tabla))

    def _allapot_vissza(self, all_):
        b, torolt, vt, naplo, rajz = all_[:5]
        if b is not None:
            a = EA.Allomany.bajtokbol(b)
            a.eredeti, a.eredeti_obj, a.torolt, a.ut = self.alap.eredeti, self.alap.eredeti_obj, torolt, self.ut
            self.a = a
            self.sz = EV.Szerkeszto(a, naplo=naplo)
            self.sz.valtozastipus = vt
            self.sz.terulet_mod = self.terulet_mod.get()
            self.sz.terulet_tabla = list(all_[5]) if len(all_) > 5 else []
        self.kijelolt = []
        if getattr(self, "rl", None):
            self.rl.ent, self.rl.kij = rajz[0], set(rajz[1])
            self.rl.ervenytelenit()

    def ujra(self):
        if not getattr(self, "elore", None):
            return
        self.visszavon.append(self._allapot_mentes())
        self._allapot_vissza(self.elore.pop())
        self._naplo("Újra végrehajtva.\n")
        self._frissit()

    def visszavonas(self):
        if not self.visszavon:
            return
        if not hasattr(self, "elore"):
            self.elore = []
        self.elore.append(self._allapot_mentes())
        self._allapot_vissza(self.visszavon.pop())
        self._naplo("Visszavonva.\n")
        self._frissit()

    def vegrehajt(self):
        if not self._van():
            return
        t = self._tipus_kod()
        fr = [o for o in self.kijelolt if o.tipus == "FOLDRESZLETEK"]
        forras = self.rl.vonal_objektumok()
        vonalak = [list(e["p"]) for e in forras if e["t"] == "vonal" and len(e["p"]) >= 2]
        sokszogek = self.rl.sokszogek()
        hrszek = [x.strip() for x in self.hrsz_v.get().replace(";", ",").split(",") if x.strip()]
        self._pillanat()
        elotte = len(self.sz.naplo)
        try:
            if t in ("felosztas", "kisajatitas", "osztatlan"):
                if len(fr) != 1 or not vonalak:
                    raise ValueError("Jelölj ki pontosan egy földrészletet, és rajzolj legalább egy vágóvonalat.")
                self.sz.felosztas(fr[0], vonalak, hrszek or None, tipus=t)
            elif t == "egyesites":
                if len(fr) < 2:
                    raise ValueError("Jelölj ki legalább két földrészletet (az első marad meg).")
                self.sz.egyesites(fr[0], fr[1:])
            elif t in ("hatarrendezes", "kituzes148"):
                if len(fr) < 2 or not vonalak:
                    raise ValueError("Jelölj ki legalább két földrészletet, és rajzold meg az új határvonalat.")
                self.sz.hatarrendezes(fr, vonalak, tipus=t)
            elif t == "ujraosztas":
                if len(fr) < 2 or not vonalak or not hrszek:
                    raise ValueError("Jelöld ki a földrészleteket, rajzold meg az új határokat, és add meg az új hrsz-eket.")
                self.sz.ujraosztas(fr, vonalak, hrszek)
            elif t == "epulet":
                if not sokszogek:
                    raise ValueError("Rajzold meg az új épület körvonalát zárt alakzatként (Sokszög, Téglalap) a rajzlapon.")
                for gy in sokszogek:
                    self.sz.epulet_uj([gy], self.ep_v.get().split(" ")[0])
            elif t == "muvelesi_ag":
                if len(fr) != 1:
                    raise ValueError("Jelölj ki pontosan egy földrészletet.")
                kod = lambda s: int(s.rsplit("(", 1)[1].rstrip(")"))
                resz = sokszogek[0] if sokszogek else None
                al = [([resz] if resz else None, kod(self.muv1.get()), kod(self.mo1.get()))]
                if resz:
                    al.append((None, kod(self.muv2.get()), kod(self.mo2.get())))
                self.sz.muvelesi_ag(fr[0], al)
        except ValueError as e:
            self.visszavon.pop()
            messagebox.showinfo("E-ING", str(e), parent=self)
            return
        except Exception as e:
            self.visszavonas()
            messagebox.showerror("E-ING – a művelet nem sikerült", _LR.hibauzenet(e, "muvelet"), parent=self)
            return
        self._naplo("".join(f"  {s}\n" for s in self.sz.naplo[elotte:]))
        self.kijelolt = []
        self.rl.eltavolit({e["id"] for e in forras})          # a felhasznált segédrajz elfogyott
        self.hrsz_v.set("")
        self.ellenoriz(csendes=True)
        self._frissit()

    # ================================================================ a szalag E-ING műveletei
    def szalag_muvelet(self, k):
        """A rajzlap szalagjának „@” gombjai (E-ING objektumok, Ellenőrzés fül)."""
        if k.startswith("rt_"):
            return self.rajztipus(k[3:])
        if k in ("mert_be", "meretforma", "felirat_auto", "vj_attekinto"):
            return {"mert_be": self.koord_be, "meretforma": self.meretforma_ablak,
                    "felirat_auto": self.felirat_auto_valt, "vj_attekinto": self.vj_attekinto}[k]()
        if not self._van():
            return
        egyszeru = {"egyesites": "egyesites", "felosztas": "felosztas", "hatarrendezes": "hatarrendezes",
                    "muvelesi_ag": "muvelesi_ag", "epulet": "epulet"}
        if k in egyszeru:
            self.tipus_valaszt(egyszeru[k])
            self.rl.allapot(f"{EV.TIPUSOK[egyszeru[k]]}: a bal oldali sáv mondja a lépéseket "
                            "(kijelölés → rajzolás → Végrehajtás).")
            return
        {"osztas": self.osztas_ablak, "hrsz": self.hrsz_ablak, "adatok": self._kijelolt_adatai,
         "epulet_torol": self.epulet_torol, "ck_torol": self.cimkoord_torol, "arva": self.arva_torol,
         "ellenoriz": self.ellenoriz, "kovetkezo": self.kovetkezo_hiba, "import": self.import_osszesito,
         "vazrajz": self.vazrajz, "koord": self.koord_jegyzek, "ment": self.ment, "dxf": self.dxf_ki,
         "vazlat": self.meresi_vazlat, "vezetekjog": self.vezetekjog_ablak, "vj_attekinto": self.vj_attekinto,
         "vj_szetoszt": self.vj_szetosztas, "beadas": self.beadasi_csomag, "kituzes": self.kituzesi_dok,
         "mert_be": self.koord_be, "azonositas": self.azonositas_ablak, "atszamoz": self.atszamoz_ablak,
         "pontkod": self.pontkod_ablak, "hatarok": self.hatarok_meretezese, "ortogonalis": self.ortogonalis_meretezes,
         "meretforma": self.meretforma_ablak, "felirat_auto": self.felirat_auto_valt}[k]()

    # ================================================================ vezetékjog
    def _vj_hiba(self, e, cim="Vezetékjog"):
        if isinstance(e, ValueError):
            p_, _, m_ = str(e).partition(" Megoldás: ")
            self._uzenet(p_, m_ or "Ellenőrizd az adatokat, és próbáld újra.", cim)
        else:
            messagebox.showerror(cim, _LR.hibauzenet(e), parent=self)

    def _vj_vonalak(self):
        return [e["p"] for e in self.rl.kijelolt_objektumok()
                if isinstance(e, dict) and e.get("t") == "vonal" and len(e.get("p") or ()) >= 2]

    def vezetekjog_ablak(self):
        """Vezetékjog: a kijelölt nyomvonal(ak) körüli sáv → érintett földrészletek (CSV az igényléshez) és
        földrészletenként szolgalmi jogi terület."""
        if not self._van():
            return
        from eing import vezetekjog as VJ
        vonalak = self._vj_vonalak()
        if not vonalak:
            self._uzenet("Nincs kijelölt nyomvonal.", "Rajzold meg a vezeték tengelyét vonallal (VONAL / PVONAL), vagy "
                         "töltsd be DXF-ből, jelöld ki, majd indítsd újra a Vezetékjog parancsot.", "Vezetékjog")
            return
        all_ = self._eing_all()
        w, f = self._parbeszed("Vezetékjog (szolgalmi jog területe)")
        bal = tk.StringVar(value=all_.get("vj_bal", "1.0"))
        jobb = tk.StringVar(value=all_.get("vj_jobb", "1.0"))
        fel = tk.StringVar(value="" if all_.get("vj_felirat", "") == "v" else all_.get("vj_felirat", ""))
        if VJ.BEADAS_FIGYELMEZTETES:                       # E-ING tájékoztatás: új jog még nem az E-ING-ben
            fk = tk.Frame(f, bg=Z.get("figyelem", "#c98a00"), padx=2, pady=2)
            fk.grid(row=0, column=2, rowspan=6, sticky="nsew", padx=(14, 0))
            tk.Label(fk, text="Figyelem – beadás\n\n" + VJ.BEADAS_FIGYELMEZTETES + "\n\nForrás: " + VJ.BEADAS_FORRAS,
                     justify="left", anchor="nw", wraplength=TM.P(300), bg=Z.get("kartya", "#ffffff"),
                     fg=Z.get("szoveg", "#000000"), padx=8, pady=6).pack(fill="both", expand=True)
            self._vj_figyelmeztetes = fk
        ttk.Label(f, text=f"Nyomvonal: {len(vonalak)} kijelölt vonal", style="Card.TLabel").grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 8))
        for i, (t, v) in enumerate((("Sáv a tengelytől balra (m)", bal), ("Sáv a tengelytől jobbra (m)", jobb),
                                     ("Felirat (üresen: I., II., …)", fel)), 1):
            ttk.Label(f, text=t, style="Card.TLabel").grid(row=i, column=0, sticky="w", pady=2)
            ttk.Entry(f, textvariable=v, width=10).grid(row=i, column=1, sticky="w", padx=(8, 0), pady=2)
        info = tk.StringVar(value="")
        ttk.Label(f, textvariable=info, style="CardMuted.TLabel", wraplength=TM.P(340)).grid(
            row=4, column=0, columnspan=2, sticky="w", pady=(8, 0))

        def savp():
            try:
                b_, j_ = (float(x.get().replace(",", ".")) for x in (bal, jobb))
            except ValueError:
                raise ValueError("A sávszélesség nem szám. Megoldás: írj be métert, pl. 1,0 vagy 1.5.") from None
            all_.update(vj_bal=bal.get(), vj_jobb=jobb.get(), vj_felirat=fel.get())
            return VJ.sav(vonalak, b_, j_)

        def csv_():
            try:
                lista = VJ.erintett(self.a, savp())
                if not lista:
                    raise ValueError("A sáv egyetlen földrészletet sem érint. Megoldás: ellenőrizd a nyomvonal helyét "
                                     "és a sávszélességet.")
                alap = os.path.splitext(self.ut)[0]
                ut = alap + "_vezetekjog_igenyles.csv"
                n, utak = VJ.csv_igenyles(lista, ut)
            except Exception as e:
                return self._vj_hiba(e)
            info.set(f"{n} érintett földrészlet → " + ", ".join(os.path.basename(u) for u in utak)
                     + (" (településenként / fekvésenként külön, az E-ING így fogadja)" if len(utak) > 1 else ""))
            self._naplo(f"Vezetékjog – érintett földrészletek ({n}): "
                        + ", ".join(fr.get("HRSZ") or "" for fr, _, _ in lista) + "\n  Igénylési CSV: "
                        + ", ".join(utak) + "\n")
            return utak[0]

        def letrehoz():
            try:
                s = savp()
            except Exception as e:
                return self._vj_hiba(e)
            r = self._szerk(VJ.letrehoz, self.sz, s, fel.get().strip())
            if r:
                info.set(f"{len(r)} szolgalmi jogi terület létrehozva.")
                self.rl.allapot(f"Vezetékjog: {len(r)} szolgalmi jogi terület. Több adatszolgáltatásnál: "
                                "Szétosztás földrészletenként.")
                w.destroy()
            return r

        g = ttk.Frame(f, style="Card.TFrame")
        g.grid(row=5, column=0, columnspan=2, sticky="ew", pady=(10, 0))
        ttk.Button(g, text="Érintett földrészletek (CSV)", command=csv_).pack(side="left")
        ttk.Button(g, text="Szolgalmi jogi terület létrehozása", style="Accent.TButton", command=letrehoz).pack(
            side="left", padx=(6, 0))
        ttk.Button(g, text="Bezár", command=w.destroy).pack(side="left", padx=(6, 0))
        self._vezetekjog_ablak, self._vj_muv, self._vj_valtozok = w, (csv_, letrehoz), (bal, jobb, fel)

    def vj_attekinto(self, utak=None):
        """A vezeték mentén kapott adatszolgáltatások egy áttekintő állományba vonva (a sáv egyben szerkeszthető)."""
        from eing import vezetekjog as VJ
        utak = utak or filedialog.askopenfilenames(
            parent=self, title="A vezeték mentén kapott adatszolgáltatások (több is kijelölhető)",
            filetypes=[("E-ING állomány", "*.gml *.zip *.asice"), ("Minden fájl", "*.*")])
        if not utak:
            return None
        try:
            a, forras, ossz = VJ.attekinto(list(utak))
            ut = os.path.splitext(utak[0])[0] + "_attekinto.gml"
            a.ment(ut)
            a.ut = ut
        except Exception as e:
            return self._vj_hiba(e, "Áttekintő állomány")
        self._betolt(a, ut)
        self.foldkonyv = {}
        self._vj_forras = forras
        self._naplo(f"Áttekintő állomány: {ossz['egysegek']} adatszolgáltatásból, {len(forras)} földrészlet, "
                    f"{ossz['objektum']} objektum ({ossz['atfedes']} közös objektum egyszer).\n"
                    + "".join(f"  ⚠ {h}\n" for h in ossz.get("figyelmeztetesek", [])))
        self.rl.allapot("Áttekintő állomány betöltve: rajzold meg vagy jelöld ki a nyomvonalat, majd Vezetékjog.")
        return ut

    def vj_szetosztas(self, mappa=None):
        """Földrészletenként külön változási állomány a vezetékjogból."""
        if not self._van():
            return None
        from eing import vezetekjog as VJ
        mappa = mappa or filedialog.askdirectory(parent=self, title="A földrészletenkénti változási állományok mappája",
                                                 initialdir=os.path.dirname(self.ut or ""))
        if not mappa:
            return None
        alap = os.path.splitext(os.path.basename(self.ut))[0].replace("_attekinto", "")
        try:
            ki = VJ.szetosztas(self.a, mappa, alap, getattr(self, "_vj_forras", None))
        except Exception as e:
            return self._vj_hiba(e, "Szétosztás")
        self._naplo(f"Vezetékjog szétosztva ({len(ki)} változási állomány):\n"
                    + "".join(f"  {h}: {u} ({n} új objektum)\n" for h, u, n in ki))
        self.rl.allapot(f"Szétosztás kész: {len(ki)} változási állomány a(z) {mappa} mappában.")
        messagebox.showinfo("Szétosztás", f"{len(ki)} változási állomány készült (földrészletenként egy):\n\n"
                            + "\n".join(f"{h}  →  {os.path.basename(u)}" for h, u, _ in ki[:20])
                            + ("\n…" if len(ki) > 20 else "")
                            + (f"\n\nFigyelem: {VJ.BEADAS_FIGYELMEZTETES}" if VJ.BEADAS_FIGYELMEZTETES else ""),
                            parent=self)
        return ki

    def _szerk(self, fn, *args):
        """Egy szerkesztő-művelet visszavonhatóan; a hiba üzenete Probléma + Megoldás formában az állapotsorba
        és üzenetablakba kerül, a rajz nem változik."""
        self._pillanat()
        elotte = len(self.sz.naplo)
        try:
            ered = fn(*args)
        except ValueError as e:
            self.visszavon.pop()
            szoveg = str(e)
            p_, _, m_ = szoveg.partition(" Megoldás: ")
            self.rl.allapot(f"⚠ {szoveg}")
            messagebox.showwarning("E-ING", f"Probléma: {p_}" + (f"\n\nMegoldás: {m_}" if m_ else ""), parent=self)
            return None
        self._naplo("".join(f"  {s}\n" for s in self.sz.naplo[elotte:]))
        self._frissit()
        return ered if ered is not None else True

    # ================================================================ pontok és méretek
    def _uzenet(self, problema, megoldas, cim="E-ING"):
        messagebox.showinfo(cim, f"Probléma: {problema}\n\nMegoldás: {megoldas}", parent=self)

    def azonositas_ablak(self):
        """Azonosítási tábla: az új részletpontok új pontszáma és a betöltött terepi koordinátajegyzék mért
        pontszáma (koordináta-egyezés 2 cm-en belül). A szerkesztett pontnak nincs mért pontszáma."""
        if not self._van():
            return
        from eing import pontok as PO
        uj = PO.uj_pontok(self.a)
        if not uj:
            return self._uzenet("a változásban még nincs új részletpont.",
                                "hajts végre egy változást (pl. felosztás) vagy vegyél fel épületet – a töréspontokban "
                                "a program új részletpontot vesz fel.")
        if not self.kulso_pontok:
            return self._uzenet("nincs betöltve a terepi (mért) koordinátajegyzék, így nincs mihez azonosítani.",
                                "Pontok és méretek › Mért pontok: válaszd ki a mérés koordinátajegyzékét (txt, csv).")
        sorok = PO.azonositas(self.a, self.kulso_pontok)
        sz = PO.szerepek(self.a, uj)
        nevek = dict(PO.SZEREPEK)
        w, f = self._parbeszed("Azonosítási tábla (új pontszám ↔ mért pontszám)")
        mert_db = sum(1 for s in sorok if s["mert"])
        ttk.Label(f, text=f"{len(sorok)} új pont, ebből {mert_db} mért, {len(sorok) - mert_db} szerkesztett (a mért "
                          "koordinátajegyzékben nincs 2 cm-en belül pont).", style="CardMuted.TLabel",
                  wraplength=620).pack(anchor="w", pady=(0, 6))
        oszl = (("uj", "Új pontszám", 90), ("mert", "Mért pontszám", 100), ("d", "Eltérés (cm)", 80), ("y", "Y", 100),
                ("x", "X", 100), ("sz", "Szerep", 200))
        t = ttk.Treeview(f, columns=[c for c, _, _ in oszl], show="headings", height=16)
        for c, cim, sz_ in oszl:
            t.heading(c, text=cim)
            t.column(c, width=sz_, anchor="w")
        adat = []
        for s in sorted(sorok, key=lambda s: PO._szamkulcs(s["pontszam"])):
            g = s["obj"].geometria
            sor = (s["pontszam"], s["mert"] or "– (szerkesztett)", "" if s["d"] is None else f"{s['d'] * 100:.1f}",
                   f"{g[0]:.2f}", f"{g[1]:.2f}", nevek[sz[id(s["obj"])]])
            adat.append(sor)
            t.insert("", "end", values=sor)
        t.pack(fill="both", expand=True)
        gombok = ttk.Frame(f)
        gombok.pack(fill="x", pady=(8, 0))

        def masol():
            self.clipboard_clear()
            self.clipboard_append("\n".join("\t".join(map(str, s)) for s in [[c for _, c, _ in oszl]] + adat))

        def ment():
            ut = filedialog.asksaveasfilename(parent=w, title="Azonosítási tábla", defaultextension=".csv",
                                              initialfile="azonositasi_tabla.csv", filetypes=[("CSV", "*.csv")])
            if ut:
                try:
                    with open(ut, "w", encoding="utf-8-sig", newline="") as fh:
                        fh.write("\n".join(";".join(map(str, s)) for s in [[c for _, c, _ in oszl]] + adat) + "\n")
                except OSError as e:
                    messagebox.showerror("Azonosítási tábla", _LR.hibauzenet(e, "muvelet"), parent=w)
        ttk.Button(gombok, text="Másolás", command=masol).pack(side="left")
        ttk.Button(gombok, text="Mentés CSV-be…", command=ment).pack(side="left", padx=6)
        ttk.Button(gombok, text="Bezárás", command=w.destroy).pack(side="right")
        self._azonositas_ablak = w

    def atszamoz_ablak(self):
        """Az új részletpontok átszámozása – a kapott pontok pontszáma nem változik."""
        if not self._van():
            return
        from eing import pontok as PO
        uj = PO.uj_pontok(self.a)
        if not uj:
            return self._uzenet("nincs új részletpont, amit át lehetne számozni.",
                                "előbb hajts végre egy változást; a kapott (adatszolgáltatásbeli) pontokhoz a program "
                                "szándékosan nem nyúl.")
        kapott = [int(o.get("PONTSZAM")) for o in self.a.tipusu("RESZLETPONTOK")
                  if self.a.allapot(o) != "uj" and (o.get("PONTSZAM") or "").isdigit()]
        javasolt = (max(kapott) + 1) if kapott and max(kapott) < 10 ** 7 else 1
        w, f = self._parbeszed("Új pontok átszámozása")
        ttk.Label(f, text=f"{len(uj)} új részletpont. A kapott pontok pontszáma nem változik, és az új számok "
                          "kikerülik őket.", style="CardMuted.TLabel", wraplength=460).grid(row=0, column=0,
                                                                                           columnspan=2, sticky="w")
        kezdo = tk.StringVar(value=str(javasolt))
        mod = tk.StringVar(value="eszak")
        mert_v = tk.BooleanVar(value=bool(self.kulso_pontok))
        ttk.Label(f, text="Kezdő pontszám").grid(row=1, column=0, sticky="w", pady=(10, 2))
        ttk.Entry(f, textvariable=kezdo, width=14).grid(row=1, column=1, sticky="w", pady=(10, 2))
        ttk.Label(f, text="Sorrend").grid(row=2, column=0, sticky="nw", pady=2)
        rf = ttk.Frame(f)
        rf.grid(row=2, column=1, sticky="w")
        for v_, t_ in (("eszak", "északról délre (sávonként nyugatról keletre)"), ("nyugat", "nyugatról keletre"),
                       ("jelenlegi", "a mostani pontszámok sorrendjében")):
            ttk.Radiobutton(rf, text=t_, value=v_, variable=mod).pack(anchor="w")
        ttk.Checkbutton(f, text="A mért pont a mért pontszámát kapja (ha szám, és még szabad)", variable=mert_v,
                        state="normal" if self.kulso_pontok else "disabled").grid(row=3, column=0, columnspan=2,
                                                                                  sticky="w", pady=(8, 0))
        eredmeny = {}

        def ok():
            if not kezdo.get().strip().isdigit():
                messagebox.showwarning("Átszámozás", "Probléma: a kezdő pontszám nem pozitív egész szám.\n\n"
                                       "Megoldás: írj be egy számot (pl. 1001).", parent=w)
                return
            self._pillanat()
            lista = PO.atszamoz(self.a, int(kezdo.get()), mod.get(), self.kulso_pontok, mert_v.get())
            valt = [x for x in lista if x[0] != x[1]]
            self._naplo(f"  Átszámozás: {len(valt)} új pont kapott új pontszámot (kezdő: {kezdo.get()}).\n")
            eredmeny["n"] = len(valt)
            w.destroy()
            self._frissit()
        g = ttk.Frame(f)
        g.grid(row=9, column=0, columnspan=2, sticky="e", pady=(12, 0))
        ttk.Button(g, text="Átszámozás", style="Accent.TButton", command=ok).pack(side="left")
        ttk.Button(g, text="Mégse", command=w.destroy).pack(side="left", padx=(6, 0))
        self._atszamoz_ok = ok
        self._atszamoz_valtozok = (kezdo, mod, mert_v)
        return eredmeny

    def _kod_szabaly(self):
        from eing import pontok as PO
        alap = PO.kod_javaslat(self.a, (self.sz.pont_obj_fels, self.sz.pont_kod)) if self.a is not None else {}
        mentett = self._eing_all().get("pontkod_szabaly") or {}
        return {k: tuple(mentett.get(k) or alap.get(k) or ("", "")) for k, _ in PO.SZEREPEK}

    def pontkod_ablak(self):
        """Pontkódolás: az új részletpontok objektumféleségét és pontkódját a szerepük (határpont, épületpont,
        közös) szerint adja meg. A javaslat a kapott adatszolgáltatás azonos szerepű pontjaiból származik."""
        if not self._van():
            return
        from eing import pontok as PO
        szabaly = self._kod_szabaly()
        ac = sorted(k for k in EK.obj_fels() if k.startswith("AC"))
        w, f = self._parbeszed("Pontkódolás (az új részletpontok)")
        ttk.Label(f, text="A javaslat a kapott adatszolgáltatásból származik: az azonos szerepű pontok leggyakoribb "
                          "objektumféleség- és pontkódja. A pontkód jelentése irodánként / feladatonként eltérhet – "
                          "ellenőrizd. A kapott pontok kódja nem változik.", style="CardMuted.TLabel",
                  wraplength=560, justify="left").grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 8))
        for j, c in enumerate(("Szerep", "Objektumféleség", "Pontkód")):
            ttk.Label(f, text=c, style="CardMuted.TLabel").grid(row=1, column=j, sticky="w")
        vv = {}
        for i, (k, nev) in enumerate(PO.SZEREPEK, 2):
            ttk.Label(f, text=nev).grid(row=i, column=0, sticky="w", pady=2, padx=(0, 10))
            of, pk = tk.StringVar(value=szabaly[k][0]), tk.StringVar(value=szabaly[k][1])
            ttk.Combobox(f, textvariable=of, values=ac, width=8).grid(row=i, column=1, sticky="w", pady=2)
            ttk.Entry(f, textvariable=pk, width=10).grid(row=i, column=2, sticky="w", pady=2, padx=(8, 0))
            vv[k] = (of, pk)
        auto = tk.BooleanVar(value=self.sz.kod_szabaly is not None)
        ttk.Checkbutton(f, text="Az ezután felvett új pontok is így kódolódjanak", variable=auto).grid(
            row=9, column=0, columnspan=3, sticky="w", pady=(8, 0))

        def ok():
            uj = {k: (of.get().strip(), pk.get().strip()) for k, (of, pk) in vv.items()}
            rossz = [k for k, (of, pk) in uj.items() if pk and not pk.isdigit()]
            if rossz:
                messagebox.showwarning("Pontkódolás", "Probléma: a pontkód csak számjegyekből állhat.\n\n"
                                       "Megoldás: írj be számot (pl. 4236), vagy hagyd üresen a mezőt.", parent=w)
                return
            self._eing_all()["pontkod_szabaly"] = {k: list(v) for k, v in uj.items()}
            self.sz.kod_szabaly = uj if auto.get() else None
            self._pillanat()
            n = PO.pontkodolas(self.a, uj)
            self._naplo(f"  Pontkódolás: {n} új pont kódja módosult.\n")
            w.destroy()
            self._frissit()
        g = ttk.Frame(f)
        g.grid(row=10, column=0, columnspan=3, sticky="e", pady=(12, 0))
        ttk.Button(g, text="Alkalmazás", style="Accent.TButton", command=ok).pack(side="left")
        ttk.Button(g, text="Mégse", command=w.destroy).pack(side="left", padx=(6, 0))
        self._pontkod_ok = ok
        self._pontkod_valtozok = vv

    def meretforma_betolt(self):
        from eing import cad as CAD
        mentett = self._eing_all().get("meret_forma") or {}
        for k, v in list(mentett.items()):
            if k in CAD.MERET_FORMA and isinstance(v, str):
                if v == CAD.REGI_FORMA.get(k):            # a korábbi alapérték: a fajtát már a stílus jelzi
                    v = mentett[k] = CAD.MERET_FAJTAK[k][2]
                CAD.MERET_FORMA[k] = v

    def meretforma_ablak(self):
        """A méretfajták felirat-formátuma ({} helyére kerül az érték); a fajtát a stílus jelzi (11. melléklet)."""
        from eing import cad as CAD
        self.meretforma_betolt()
        w, f = self._parbeszed("Méretfajták")
        ttk.Label(f, text="A {} helyére kerül a méret értéke két tizedesre. A fajtát a 8/2018. AM rendelet 11. "
                          "melléklete szerint a betű jelzi: számított álló fekete, átvett dőlt kék, mért dőlt aláhúzott "
                          "zöld, kitűzési álló aláhúzott piros. Végméretnél „({})”, kihosszabbítás végméreténél "
                          "„[{}]” írható. Minden fajta saját rétegre kerül (a DXF-ben is), így a vázrajzon és a "
                          "mérési vázlaton külön kapcsolható.", style="CardMuted.TLabel",
                  wraplength=480, justify="left").grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 8))
        vv = {}
        for i, (k, (nev, reteg, _)) in enumerate(CAD.MERET_FAJTAK.items(), 1):
            ttk.Label(f, text=nev).grid(row=i, column=0, sticky="w", pady=2, padx=(0, 10))
            v_ = tk.StringVar(value=CAD.MERET_FORMA[k])
            ttk.Entry(f, textvariable=v_, width=12).grid(row=i, column=1, sticky="w")
            ttk.Label(f, text=reteg, style="CardMuted.TLabel").grid(row=i, column=2, sticky="w", padx=(8, 0))
            vv[k] = v_

        def ok():
            uj = {k: v_.get().strip() or "{}" for k, v_ in vv.items()}
            CAD.MERET_FORMA.update(uj)
            self._eing_all()["meret_forma"] = uj
            w.destroy()
            self.rajzol()
        g = ttk.Frame(f)
        g.grid(row=9, column=0, columnspan=3, sticky="e", pady=(12, 0))
        ttk.Button(g, text="Mentés", style="Accent.TButton", command=ok).pack(side="left")
        ttk.Button(g, text="Alapértékek", command=lambda: [v_.set(CAD.MERET_FAJTAK[k][2]) for k, v_ in vv.items()]).pack(
            side="left", padx=(6, 0))
        ttk.Button(g, text="Mégse", command=w.destroy).pack(side="left", padx=(6, 0))
        self._meretforma_ok = ok
        self._meretforma_valtozok = vv

    def felirat_auto_valt(self):
        self.rl.felirat_auto.set(not self.rl.felirat_auto.get())
        self.rl.allapot("Pontszámok automatikus elhelyezése: " + ("bekapcsolva" if self.rl.felirat_auto.get()
                                                                   else "kikapcsolva (a pont jobb felső oldalán)"))
        self.rajzol()

    def cimkoord_uj(self, p):
        if not self._van():
            return
        c = self._szerk(self.sz.cimkoord_uj, p)
        if c not in (None, True):
            self.rl.allapot(f"Új címkoordináta: {_LR.objektum(c)} (Enter: vége)")

    def cimkoord_athelyez(self, c, p):
        if self._van() and self._szerk(self.sz.cimkoord_athelyez, c, p):
            self.kijelol([c])
            self.rl.allapot(f"Áthelyezve: {_LR.objektum(c)}")

    def cimkoord_torol(self):
        ck = [o for o in self.kijelolt if o is not None and o.tipus == "CIMKOORDINATA"]
        if not ck:
            messagebox.showinfo("E-ING", "Probléma: nincs kijelölt címkoordináta.\n\nMegoldás: kattints a címkoordináta "
                                "jelére a rajzon (Shift-tel több is kijelölhető), majd nyomd meg újra a Töröl gombot.",
                                parent=self)
            return
        self._pillanat()
        for c in ck:
            self.sz.cimkoord_torol(c)
        self._naplo("".join(f"  {s}\n" for s in self.sz.naplo[-len(ck):]))
        self.kijelolt = []
        self._frissit()

    def hrsz_ablak(self):
        fr = [o for o in self.kijelolt if o is not None and o.tipus == "FOLDRESZLETEK"]
        if len(fr) != 1:
            messagebox.showinfo("E-ING", "Probléma: a helyrajzi szám átírásához pontosan egy földrészletet kell "
                                "kijelölni.\n\nMegoldás: kattints a földrészletre a rajzon, majd nyomd meg újra a "
                                "Hrsz gombot.", parent=self)
            return
        f = fr[0]
        if self.a.allapot(f) == "valtozatlan":
            if not messagebox.askyesno("E-ING", f"A(z) {f.get('HRSZ')} földrészlet a változásban nem szerepel. "
                                       "Meglévő földrészlet helyrajzi számát csak földhivatali határozat alapján "
                                       "szabad átírni.\n\nMégis átírod?", parent=self):
                return
        from tkinter import simpledialog
        uj = simpledialog.askstring("Helyrajzi szám", f"Új helyrajzi szám a(z) {f.get('HRSZ')} helyett:",
                                    initialvalue=f.get("HRSZ"), parent=self)
        if uj and uj.strip() != f.get("HRSZ"):
            self._szerk(self.sz.hrsz_atnevez, f, uj)

    def arva_torol(self):
        n = self._szerk(self.sz.arva_pontok_torol)
        if n is None:
            return
        if n is True or n == 0:
            if self.visszavon:
                self.visszavon.pop()
            messagebox.showinfo("E-ING", "Nincs törölhető árva pont: minden új részletpont valamelyik határ vagy "
                                "épület töréspontja.\n\nAz adatszolgáltatásban kapott árva pontokat az Import-"
                                "összesítő mutatja; azokat csak indokolt esetben töröld (Töröl gomb a kijelölt "
                                "pontra).", parent=self)
            return
        messagebox.showinfo("E-ING", f"{n} árva (sehol nem használt) új részletpont törölve.", parent=self)

    def epulet_torol(self):
        ep = [o for o in self.kijelolt if o.tipus == "EPULETEK"]
        if not ep:
            messagebox.showinfo("E-ING", "Kijelölés módban kattints az épületre.", parent=self)
            return
        self._pillanat()
        for e in ep:
            self.sz.epulet_torol(e)
        self._naplo(f"  {self.sz.naplo[-1]}\n")
        self.kijelolt = []
        self._frissit()

    def ellenoriz(self, csendes=False):
        if not self._van():
            return
        h = self._ellenorzes()
        self._hibalista(h)
        self._ellenorzott = self._valtozas_szam()
        self._naplo(f"Ellenőrzés: {EC.osszegzes(h)}\n")
        self._lepesek_frissit()
        if not csendes:
            self.nb.select(0)

    def _hibalista(self, h):
        from eing import leiras as LR_
        self.hibak = h
        self.hlista.delete(*self.hlista.get_children())
        nev = {"hiba": "HIBA", "figyelmeztetes": "figyelmeztetés", "info": "megjegyzés"}
        for i, x in enumerate(sorted(h, key=lambda x: ("hiba", "figyelmeztetes", "info").index(x.szint))):
            self.hlista.insert("", "end", iid=str(i), values=(nev[x.szint], LR_.hiba_cim(x.kod), x.uzenet, x.megoldas))
        self._rendezett = sorted(h, key=lambda x: ("hiba", "figyelmeztetes", "info").index(x.szint))
        if not h:
            self.hlista.insert("", "end", values=("rendben", "", "Az ellenőrzés nem talált hibát."))
        nh = sum(1 for x in h if x.szint == "hiba")
        nf = sum(1 for x in h if x.szint == "figyelmeztetes")
        self.nb.tab(0, text=f"Ellenőrzés ({nh} hiba, {nf} figyelm.)" if h else "Ellenőrzés (rendben)")

    def _hiba_mutat(self, _=None):
        s = self.hlista.selection()
        if not s or not s[0].isdigit():
            return
        x = self._rendezett[int(s[0])]
        if x.obj is not None and x.obj in self.a.objektumok:
            self.kijelolt = [x.obj]
            self._adatok_frissit()
            g = x.obj.geometria
            pts = [g] if isinstance(g, tuple) else (EG.toresponotok(g) if g and isinstance(g[0], list) else g or [])
            if x.hely:
                pts = [x.hely]
            if pts:
                self._ide(pts)
        self.rajzol()

    def _hiba_javit(self, _=None):
        """Dupla kattintás egy ellenőrzési soron: ahol a program javítani tud (majdnem egyenes töréspont), felajánlja."""
        s = self.hlista.selection()
        if not s or not s[0].isdigit():
            return
        x = self._rendezett[int(s[0])]
        if x.kod != "EGYENES" or not x.adat:
            return
        d = x.adat
        vet = (round(d["vetulet"][0], 2), round(d["vetulet"][1], 2))
        if d["torolheto"]:
            v = messagebox.askyesnocancel(
                "Majdnem egyenes töréspont", f"{x.uzenet}\n\nIgen: a töréspont az egyenesre kerül (vetítés).\n"
                "Nem: a töréspont törlése (a határ egyenes lesz a két szomszéd között).\nMégse: marad, ahogy van.",
                parent=self)
            if v is None:
                return
        else:
            if not messagebox.askyesno(
                    "Majdnem egyenes töréspont", f"{x.uzenet}\n\nEbben a pontban más határ is megtörik, ezért csak "
                    "az egyenesre vetítés lehetséges (a pont minden földrészletben és épületben együtt mozog). "
                    "Vetítsem?", parent=self):
                return
            v = True
        if v:
            self.torespont_muvelet("mozgat", d["pont"], vet)
        else:
            self.torespont_muvelet("torol", d["pont"])

    def pontszamok(self):
        if not self._van():
            return
        szotar = self._pontok()
        nevek = self.psz_v.get().split()
        hiany = [p for p in nevek if p not in szotar]
        if hiany:
            messagebox.showinfo("E-ING", "Nem található pont: " + ", ".join(hiany), parent=self)
            return
        if len(nevek) >= 2:
            from eing import cad as CAD
            zart = nevek[0] == nevek[-1] and len(nevek) > 3
            pts = [szotar[p] for p in (nevek[:-1] if zart else nevek)]
            self.rl.hozzaad(CAD.vonal(pts, zart=zart))
        self.psz_v.set("")

    def _pontok(self):
        """Pontszám → (E, N): az állomány részletpontjai és a Geodéziai számítások fül pontjai."""
        ki = {}
        geo = getattr(self.app, "geo", None) if self.app else None
        ad = getattr(geo, "ad", None)
        if ad is not None:
            for p, c in ad.coo.items():
                if c.get("E") is not None and c.get("N") is not None:
                    ki[str(p)] = (c["E"], c["N"])
        for p, k in getattr(self, "kulso_pontok", {}).items():
            ki.setdefault(str(p), k)
        if getattr(self, "rl", None) is not None:
            for p, k in self.rl.pontnevek().items():
                ki.setdefault(p, k)
        if self.a is not None:
            for o in self.a.tipusu("RESZLETPONTOK"):
                if o.geometria and o.get("PONTSZAM"):
                    ki.setdefault(o.get("PONTSZAM"), o.geometria)
        return ki

    def uj_vonal(self):
        self.rl.enter()

    def rajz_torol(self):
        if getattr(self, "rl", None) is not None and self.rl.ent:
            self._pillanat()
            self.rl.ent, self.rl.kij = [], set()
            self.rl.valtozott()

    # ================================================================ vázrajz
    def vazrajz(self):
        if not self._van():
            return
        h = self._ellenorzes()
        self._hibalista(h)
        if any(x.szint == "hiba" for x in h) and not messagebox.askyesno(
                "Vázrajz", "Az ellenőrzés hibát talált. Elkészíted a vázrajzot így is (munkapéldánynak)?", parent=self):
            return
        ad = self._vazrajz_adatok()
        if ad is None:
            return
        alap = os.path.splitext(os.path.basename(self.ut))[0]
        ut = filedialog.asksaveasfilename(parent=self, title="Változási vázrajz mentése", defaultextension=".pdf",
                                          initialfile=f"{alap}_vazrajz.pdf", filetypes=[("PDF", "*.pdf")])
        if not ut:
            return
        try:
            EZ.keszit(self.a, ut, ad)
            xl = os.path.splitext(ut)[0] + "_teruletkimutatas.xlsx"
            EZ.kimutatas_xlsx(self.a, xl, ad)
        except Exception as e:
            messagebox.showerror("Vázrajz", _LR.hibauzenet(e, "vazrajz"), parent=self)
            return
        self._naplo(f"Vázrajz: {ut}\nTerületkimutatás (Excel): {xl}\n")
        try:
            os.startfile(ut)
        except OSError:
            pass

    def _vazrajz_adatok(self, cim="Változási vázrajz adatai", meres=False):
        """A vázrajz (és a beadási csomag) fejlécadatai űrlapon; a céges adatokat, a munkaszámot és az iktatószámot
        megjegyzi. meres: a műszaki leíráshoz a mérési módszer és a műszer is. Vissza: adatok dict vagy None."""
        all_ = self._eing_all()
        f0 = next(iter(self.a.tipusu("FOLDRESZLETEK")), None)
        tel = EK.telepules_nev(f0.szam("TELEPULES_ID")) if f0 else ""
        fek = EK.fekvesek().get(f0.szam("FEKVES"), "") if f0 else ""
        vt = EV.TIPUS_NEV.get(self.sz.valtozastipus or "", self.tipus.get()).split(" (")[0]
        import urlap
        mezok = [("szoveg", "keszito", "Készítő (cég) neve", all_.get("keszito", "")),
                 ("szoveg", "szekhely", "Székhelye", all_.get("szekhely", "")),
                 ("szoveg", "keszito_szemely", "Földmérő neve", all_.get("keszito_szemely", "")),
                 ("szoveg", "igazolvany", "Földmérő igazolvány száma", all_.get("igazolvany", "")),
                 ("szoveg", "minosites", "Minősítési szám", all_.get("minosites", "")),
                 ("szoveg", "minosegtanusito", "Minőségtanúsító (ha kell)", all_.get("minosegtanusito", "")),
                 ("szoveg", "hely", "Készítés helye", all_.get("hely", "")),
                 ("szoveg", "munkaszam", "Munkaszám", self._munkaadat().get("munkaszam", "")),
                 ("szoveg", "iktatoszam", "Adatszolgáltatás iktatószáma", self._munkaadat().get("iktatoszam", "")),
                 ("szoveg", "valtozas", "A változás jellege", vt),
                 ("valaszt", "meretarany", "Méretarány", ["automatikus"] + [f"1:{m}" for m in EZ.MERETARANYOK])]
        if meres:
            mezok += [("szoveg", "meres_modszer", "Mérési módszer (műszaki leíráshoz)", all_.get("meres_modszer", "")),
                      ("szoveg", "muszer", "Műszer (műszaki leíráshoz)", all_.get("muszer", "")),
                      ("igen", "regi_zaradek", "Régi rendszerben (E-ING előtt) már záradékolt vázrajz újrazáradékolása",
                       self._munkaadat().get("regi_zaradek", False))]
        u = urlap.Urlap(self, cim, mezok,
                          sugo="A vázrajz fejlécébe és lábrészébe kerülő adatok (8/2018. AM rendelet). A céges adatokat a "
                               "program megjegyzi.")
        if not u.eredmeny:
            return None
        ad = dict(u.eredmeny)
        for k in ("keszito", "szekhely", "keszito_szemely", "igazolvany", "minosites", "minosegtanusito", "hely",
                  "meres_modszer", "muszer"):
            if k in ad:
                all_[k] = ad[k]
        self._munkaadat(munkaszam=ad["munkaszam"], iktatoszam=ad["iktatoszam"],
                        **({"regi_zaradek": ad["regi_zaradek"]} if "regi_zaradek" in ad else {}))
        if self.app is not None and hasattr(self.app, "_ment"):
            self.app._ment()
        ad.update(ak_tabla=self.ak_tabla(), telepules_nev=tel, fekves_nev=fek.lower(), hatarrendezes=self.sz.valtozastipus in ("hatarrendezes", "kituzes148"),
                  termofold=any(o.tipus == "TERMOFOLD_MINOSEGI_OSZTALYOK" and o.szam("MIN_OSZT") != EK.NEM_ERTELMEZETT_MINOSEG
                                for o in self.a.valtozasok()["uj"]),
                  meretarany=None if ad["meretarany"] == "automatikus" else int(ad["meretarany"].split(":")[1]),
                  datum=datetime.date.today().strftime("%Y. %m. %d."))
        return ad

    # ================================================================ beadás, kitűzés
    def beadasi_csomag(self, mappa=None, ad=None, megnyit=True):
        """Beadási csomag egy mappába: változási GML, vázrajz, mérési vázlat (PDF + zippelt DXF), koordinátajegyzék,
        műszaki leírás; méretellenőrzéssel."""
        if not self._van():
            return None
        from eing import beadas as BE
        h = self._ellenorzes()
        self._hibalista(h)
        nh = sum(1 for x in h if x.szint == "hiba")
        nf = sum(1 for x in h if x.szint == "figyelmeztetes")
        if nh and not messagebox.askyesno(
                "Beadási csomag", f"Az ellenőrzés {nh} hibát talált (lásd az Ellenőrzés lapot). Ilyen állománnyal az "
                "E-ING elutasítja a beadást. Elkészíted a csomagot így is (munkapéldánynak)?", parent=self):
            return None
        ad = ad or self._vazrajz_adatok("Beadási csomag adatai", meres=True)
        if ad is None:
            return None
        alap = os.path.splitext(os.path.basename(self.ut))[0]
        mappa = mappa or os.path.join(os.path.dirname(self.ut), f"{alap}_beadas")
        ad = dict(ad, alapnev=alap)
        try:
            ki, megj, mb = BE.csomag(self, mappa, ad, self.kulso_pontok or None, (nh, nf))
        except Exception as e:
            messagebox.showerror("Beadási csomag", _LR.hibauzenet(e, "vazrajz"), parent=self)
            return None
        self._ellenorzott = self._mentve = self._valtozas_szam()
        self._lepesek_frissit()
        darabok = BE.objektum_darabok(self.a)
        self._naplo(f"Beadási csomag ({mb:.1f} MB): {mappa}\n" + "".join(f"  {n}: {os.path.basename(u)}\n" for n, u in ki)
                    + (f"  {BE.DARABOK_CIM}: {BE.darabok_szoveg(darabok)}.\n" if darabok else "")
                    + "".join(f"  ⚠ {m}\n" for m in megj))
        self.rl.allapot(f"Beadási csomag kész: {len(ki)} fájl, {mb:.1f} MB – {mappa}"
                        + (f" ({len(megj)} megjegyzés a naplóban)" if megj else ""))
        if megj:
            self._uzenet("A csomag elkészült, de figyelj: " + " ".join(megj),
                         "Olvasd el a megjegyzéseket; ha valami hiányzik, pótold, és készítsd el újra a csomagot.",
                         "Beadási csomag")
        if megnyit:
            try:
                os.startfile(mappa)
            except OSError:
                pass
        return ki, megj, mb

    def kituzesi_dok(self, megnyit=True):
        """Kitűzési dokumentáció a GML mellé: kitűzendő pontok (CSV), kitűzési vázlat méretekkel, jegyzőkönyv."""
        if not self._van():
            return None
        from eing import beadas as BE
        all_ = self._eing_all()
        ad = {k: all_.get(k, "") for k in ("keszito", "keszito_szemely", "hely")}
        ad.update(self._munkaadat())
        ad["valtozas"] = EV.TIPUS_NEV.get(self.sz.valtozastipus or "", "").split(" (")[0]
        try:
            r = BE.kituzes(self, os.path.splitext(self.ut)[0], ad, self.kulso_pontok or None)
        except ValueError as e:
            self._vj_hiba(e, "Kitűzési dokumentáció")
            return None
        except Exception as e:
            messagebox.showerror("Kitűzési dokumentáció", _LR.hibauzenet(e), parent=self)
            return None
        self._naplo(f"Kitűzési dokumentáció ({r['pontok']} pont, {r['meretek']} kitűzési méret, {r['lap']} 1:{r['M']}):\n"
                    f"  {r['csv']}\n  {r['vazlat']}\n  {r['jegyzokonyv']}\n")
        self.rl.allapot(f"Kitűzési dokumentáció kész: {r['pontok']} kitűzendő pont (CSV, vázlat, jegyzőkönyv).")
        if megnyit:
            try:
                os.startfile(r["vazlat"])
            except OSError:
                pass
        return r

    def _munkaadat(self, **uj):
        """Az állományhoz tartozó munkaszám és iktatószám (a vázrajz ablakából; a mérési vázlat is ezt használja)."""
        all_ = self._eing_all()
        m = all_.setdefault("munka", {})
        kulcs = os.path.normcase(os.path.abspath(self.ut)) if self.ut else ""
        if uj and kulcs:
            m[kulcs] = dict(m.get(kulcs, {}), **uj)
            while len(m) > 200:                                   # a legrégebbiek kimennek
                m.pop(next(iter(m)))
        return dict(m.get(kulcs, {}))

    def meresi_vazlat(self, megnyit=True):
        """Mérési vázlat egy kattintással: a változás környéke a megfelelő lapon és méretarányban (PDF), mellette
        ugyanez zippelt DXF-ben (az E-ING-be így tölthető fel). A GML mellé kerül: <név>_meresi_vazlat.pdf / _dxf.zip."""
        if not self._van():
            return
        from eing import vazlat as VL
        all_ = self._eing_all()
        ad = {k: all_.get(k, "") for k in ("keszito", "keszito_szemely")}
        ad.update(self._munkaadat())
        alap = os.path.splitext(self.ut)[0]
        ut = alap + "_meresi_vazlat.pdf"
        try:
            r = VL.keszit(self, ut, ad, self.kulso_pontok or None)
        except Exception as e:
            messagebox.showerror("Mérési vázlat", _LR.hibauzenet(e, "vazlat"), parent=self)
            return
        self._naplo(f"Mérési vázlat ({r['lap']}, M = 1:{r['M']}): {r['pdf']}\n"
                    f"Zippelt DXF (E-ING-feltöltéshez): {r['zip']}\n")
        self.rl.allapot(f"Mérési vázlat kész: {os.path.basename(r['pdf'])} ({r['lap']}, 1:{r['M']}) és "
                        f"{os.path.basename(r['zip'])}.")
        if not ad.get("munkaszam"):
            self.rl.allapot("Mérési vázlat kész. A fejlécből hiányzik a munkaszám: a Vázrajz ablakában add meg, és "
                            "készítsd el újra.")
        if megnyit:
            try:
                os.startfile(r["pdf"])
            except OSError:
                pass
        return r

    # ================================================================ térkép
    def teljes_nezet(self):
        self.rl.teljes_nezet()

    def _ide(self, pts, keret=80):
        self.rl.ide(pts, keret)

    def _kep(self, e, n):
        return self.rl._kep(e, n)

    def _vilag(self, x, y):
        return self.rl._vilag(x, y)

    def rajzol(self):
        rl = getattr(self, "rl", None)
        if rl is not None:
            rl.ervenytelenit()
            rl.rajzol()

    def _geo_pontok(self):
        geo = getattr(self.app, "geo", None) if self.app else None
        ad = getattr(geo, "ad", None)
        if ad is None:
            return {}
        return {p: (c["E"], c["N"]) for p, c in ad.coo.items() if c.get("E") is not None and c.get("N") is not None}

    # ---------------------------------------------------------------- a rajzlap hívásai
    def kijelol(self, lista, hozza=False, valt=False, frissit=True):
        lista = [o for o in lista if o is not None]
        kivul = [o for o in lista if not self.munkateruleten(o)]
        if kivul:
            lista = [o for o in lista if o not in kivul]
            self.rl.allapot("A munkaterületen kívüli objektum nem szerkeszthető (Terület › Munkaterület megszüntetése).")
        if hozza or valt:
            for o in lista:
                if o in self.kijelolt and valt:
                    self.kijelolt.remove(o)
                elif o not in self.kijelolt:
                    self.kijelolt.append(o)
            if not lista and not hozza:
                self.kijelolt = []
        else:
            self.kijelolt = list(lista)
        from eing import leiras as LR
        self.kij_v.set("Kijelölve: " + (", ".join(LR.objektum(o) for o in self.kijelolt[:6])
                                         + (f" … (+{len(self.kijelolt) - 6})" if len(self.kijelolt) > 6 else "") or "–"))
        self._adatok_frissit(mutat=True)
        if frissit:
            self.rl.rajzol()

    def adat_sorok(self, o):
        """Egy E-ING objektum adatai megjelenítéshez: (cím, [(adat, érték)]) – a kódok mellett a jelentésük, a számított
        terület / koordináta, és ha van, a földkönyvi adat. Az Adatok fül és a tulajdonságpanel is ezt mutatja."""
        from eing import kodok as K_, leiras as LR
        all_ = {"uj": "új", "modositott": "módosított", "valtozatlan": "változatlan"}.get(self.a.allapot(o), "")
        cim = f"{LR.objektum(o)}  ·  {all_}"
        dek = {"TELEPULES_ID": lambda v: K_.telepules_nev(int(v)) if str(v).isdigit() else v,
               "FEKVES": lambda v: K_.fekvesek().get(int(v), v) if str(v).isdigit() else v,
               "MUVELESI_AG": lambda v: K_.muvelesi_agak().get(int(v), v) if str(v).isdigit() else v,
               "MUVEL_AG": lambda v: K_.muvelesi_agak().get(int(v), v) if str(v).isdigit() else v,
               "OBJ_FELS": lambda v: (K_.obj_fels().get(v) or {}).get("nev", v) if isinstance(
                   K_.obj_fels().get(v), dict) else (K_.obj_fels().get(v) or v),
               "RETEG_ID": lambda v: K_.retegek().get(int(v), v) if str(v).isdigit() else v}
        sorok = []
        for m in (o.t.adatmezok if o.t is not None else []):
            v = o.get(m.nev)
            if v in (None, ""):
                continue
            try:
                jel = dek[m.nev](v) if m.nev in dek else v
            except (ValueError, TypeError, KeyError, AttributeError):
                jel = v
            nev_ = LR.mezo(m.nev)
            sorok.append((nev_[:1].upper() + nev_[1:], f"{v}" if str(jel) == str(v) else f"{jel}  ({v})"))
        g = o.geometria
        if isinstance(g, tuple):
            sorok.append(("Koordináta (Y, X)", f"{g[0]:.2f}, {g[1]:.2f}"))
        elif g:
            try:
                pp = EG.poligon(g)
                sorok += [("Számított terület", f"{pp.area:,.2f} m²".replace(",", " ")), ("Kerület", f"{pp.length:.2f} m"),
                          ("Töréspontok", str(sum(len(r) for r in g)))]
            except Exception:
                pass
        h = o.get("HRSZ")
        if h and self.foldkonyv:
            from eing import csomag as CS
            fk = CS.adatok_hrsz(self.foldkonyv, h)
            if fk:
                sorok.append(("— Földkönyv —", f"{fk['telepules']}, {fk['fekves']}, hrsz {h}"))
                for c_, e_ in (("Cím", fk["cim"]), ("Terület (földkönyv)", f"{fk['terulet']} m²" if fk["terulet"] else ""),
                               ("Művelési ág", "; ".join(fk["muvelesi_agak"])), ("Kivett", ", ".join(fk["kivett"])),
                               ("Közterület", "igen" if fk["kozterulet"] else "nem")):
                    if e_:
                        sorok.append((c_, e_))
                for j in fk["jogosultak"]:
                    sorok.append((j["jog"] or "Jogosult", j["nev"] + (f" ({j['hanyad']})" if j["hanyad"] else "")))
        return cim, sorok

    def _adatok_frissit(self, mutat=False):
        """Az Adatok fül és a jobb oldali tulajdonságpanel frissítése a kijelölés szerint (a panel kijelöléskor
        magától megjelenik, kijelölés nélkül eltűnik)."""
        if not hasattr(self, "alista"):
            return
        from eing import leiras as LR
        self.alista.delete(*self.alista.get_children())
        kij = [o for o in self.kijelolt if o is not None]
        if not kij:
            self.adat_cim.set("Kattints egy objektumra (földrészlet, épület, pont, címkoordináta) – az adatai itt "
                              "jelennek meg.")
        elif len(kij) > 1:
            self.adat_cim.set(f"{len(kij)} objektum kijelölve")
            for o in kij:
                self.alista.insert("", "end", values=(LR.tipus(o.tipus), LR.objektum(o)))
        else:
            cim, sorok = self.adat_sorok(kij[0])
            self.adat_cim.set(cim)
            for sor in sorok:
                self.alista.insert("", "end", values=sor)
        if mutat and kij:
            self.nb.select(self._adat_lap)
        if hasattr(self, "rl"):
            self.rl.paletta_auto()

    def rajz_valtozott(self):
        pass

    def segedpont(self, p):
        from eing import cad as CAD
        self.rl.hozzaad(CAD.pont(p, self.rl.kov_pontnev()))

    # ---------------------------------------------------------------- teljes képernyő, nyomtatás
    def teljes_kepernyo(self):
        """A rajzlap teljes képernyőn (F11, Esc nélkül is vissza: F11 újra): az oldalsáv, a fejléc, a bal panel és
        az alsó lista elrejtve."""
        app = self.winfo_toplevel()
        if not getattr(self, "_teljes", False):
            self._teljes = True
            self._rejtett = []
            folap = getattr(self.app, "folap", None)       # a keret elemei (a teljes alkalmazás / az önálló ablak sávja)
            keret = [folap.sav, folap.cim, folap.alcim] if folap is not None else \
                list(getattr(self.app, "teljes_kepernyon_rejtett", ()))
            for w in keret + [self._felso_sav]:
                info = w.pack_info()
                testverek = info["in"].pack_slaves()
                kov = testverek[testverek.index(w) + 1] if testverek.index(w) + 1 < len(testverek) else None
                self._rejtett.append((w, info, kov))
                w.pack_forget()
            self._fo.forget(self._bal_panel)
            self._pw.forget(self._lent)
            try:
                app.attributes("-fullscreen", True)
            except tk.TclError:
                pass
            self.rl.allapot("Teljes képernyő – F11 vagy a Képernyő gomb: vissza.")
        else:
            self._teljes = False
            try:
                app.attributes("-fullscreen", False)
            except tk.TclError:
                pass
            for w, info, kov in reversed(self._rejtett):      # az eredeti sorrendben, a következő testvér elé
                if kov is not None and kov.winfo_manager() == "pack":
                    info = dict(info, before=kov)
                w.pack(**info)
            self._fo.insert(0, self._bal_panel, weight=0)
            self._pw.add(self._lent, weight=1)
        self.after(100, self.rl.rajzol)

    def rajz_nyomtatas(self):
        from tkinter import simpledialog
        from eing import rajz_nyomtat as RN
        if self.rl.nezet is None:
            messagebox.showinfo("Nyomtatás", "Nincs mit nyomtatni.", parent=self)
            return
        lap = simpledialog.askstring("Nyomtatás PDF-be", "Lapméret (A4, A3, A2, A1, A0) és tájolás (álló / fekvő), "
                                     "pl. „A3 fekvő”; méretarány üresen hagyva: a nézethez igazítva, vagy pl. 1:500",
                                     initialvalue="A3 fekvő", parent=self)
        if not lap:
            return
        cim = simpledialog.askstring("Nyomtatás PDF-be", "Szövegmező címe (nem kötelező; üresen a lapon csak a rajz, "
                                     "az északjel és a lépték lesz):", initialvalue="", parent=self)
        if cim is None:
            return
        alap = os.path.splitext(os.path.basename(getattr(self, "ut", "") or "rajz"))[0]
        ut = filedialog.asksaveasfilename(parent=self, title="Rajz mentése PDF-be", defaultextension=".pdf",
                                          initialfile=f"{alap}_rajz.pdf", filetypes=[("PDF", "*.pdf")])
        if not ut:
            return
        try:
            RN.nyomtat(self, ut, lap, cim.strip())
        except ValueError as e:
            messagebox.showinfo("Nyomtatás", str(e), parent=self)
            return
        self._naplo(f"Rajz PDF-be: {ut}\n")
        try:
            os.startfile(ut)
        except OSError:
            pass

    def torespont_muvelet(self, fajta, *pontok):
        if not self._van():
            return
        if fajta != "beszur" and any(not self.munkateruleten(o) for o in self.sz.torespont_hasznalok(pontok[0])):
            self.rl.allapot_v.set("⚠ A töréspontot munkaterületen kívüli objektum is használja.")
            return
        self._pillanat()
        elotte = len(self.sz.naplo)
        try:
            if fajta == "mozgat":
                self.sz.torespont_mozgat(*pontok)
            elif fajta == "beszur":
                self.sz.torespont_beszur(*pontok)
            else:
                self.sz.torespont_torol(*pontok)
        except ValueError as e:
            self.visszavon.pop()
            self.rl.allapot_v.set(f"⚠ {e}")
            return
        self._naplo("".join(f"  {s}\n" for s in self.sz.naplo[elotte:]))
        self.ellenoriz(csendes=True)
        self._frissit()

    # ================================================================ segédek
    def _naplo(self, s):
        self.naplo.insert("end", s)
        self.naplo.see("end")

    def _frissit(self):
        self.vlista.delete(*self.vlista.get_children())
        if self.a is not None:
            v = self.a.valtozasok()
            nev = {"uj": "új", "modositott": "módosított", "torolt": "törölt"}
            for k in ("uj", "modositott"):
                for o in v[k]:
                    if o.tipus == "RESZLETPONTOK":
                        continue
                    self.vlista.insert("", "end", values=(nev[k], o.tipus, o.get("HRSZ") or "", o.get("FELIRAT") or "",
                                                          o.get("JOGI_TERULET") or ""))
            for t, m, g in v["torolt"]:
                self.vlista.insert("", "end", values=("törölt", t, m.get("HRSZ") or "", m.get("FELIRAT") or "",
                                                      m.get("JOGI_TERULET") or ""))
            uj_rp = sum(1 for o in v["uj"] if o.tipus == "RESZLETPONTOK")
            if uj_rp:
                self.vlista.insert("", "end", values=("új", f"RESZLETPONTOK ({uj_rp} db)", "", "", ""))
        self.kij_v.set("Kijelölve: " + (", ".join(o.get("HRSZ") or "" for o in self.kijelolt) or "–"))
        if self.a is not None:
            mt = getattr(self, "munkaterulet", None)
            alap_sor = self.fajl_v.get().split("  ·  Munkaterület")[0]
            self.fajl_v.set(alap_sor + (f"  ·  Munkaterület: {', '.join(self._mt_hrsz)}" if mt is not None else ""))
        self.tlista.delete(*self.tlista.get_children())
        for s in (self.sz.terulet_tabla if self.sz is not None else []):
            self.tlista.insert("", "end", values=(s["hrsz"], "" if s["muszaki"] is None else f"{s['muszaki']:.2f}",
                                                  s["E"], f"{s['J']:+d}" if s["J"] else "0", s["V"]))
        self._lepesek_frissit()
        self.rajzol()
