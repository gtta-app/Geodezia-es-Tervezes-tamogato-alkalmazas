# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""„Tervezés” modul: tervrajzból (DXF / DWG) műszaki leírás, helyrajzi szám-érintettség (táblázat, DXF, KMZ) és
szelvényezett tervlapok (papírterek); élő kapcsolat a futó CAD-programmal. A „Fotódokumentáció” külön modul
(foto_lap.FotoLap, a Geodéziai csomagban) – ugyanezekkel a közös felületi elemekkel.
A számítások a motorokban vannak (muszaki_leiras, erintettseg, tervlap, foto_dok, cad_kapcsolat); ez a felület."""
import json, os, threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import tema as TM

RAJZ_TIPUSOK = [("Tervrajz", "*.dxf *.dwg"), ("DXF", "*.dxf"), ("DWG", "*.dwg"), ("Minden fájl", "*.*")]


class TervezesLap(ttk.Frame):
    def __init__(self, szulo, app, adatmappa):
        super().__init__(szulo)
        self.app, self.adatmappa = app, Path(adatmappa)
        self.dolgozik = False
        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="both", expand=True)
        self.allapot = tk.StringVar(value="Válasszon egy tervrajzot (DXF, DWG). A DWG-t a gépen lévő CAD-program "
                                          "alakítja át.")
        ttk.Label(self, textvariable=self.allapot, style="Muted.TLabel", wraplength=1100).pack(fill="x", pady=(6, 0))
        self._leiras_ful()
        self._erintettseg_ful()
        self._tervlap_ful()
        self._nyomtatas_ful()

    # ------------------------------------------------------------------ közös
    def _all(self):
        a = getattr(self.app, "allapot", None)
        if a is None:
            self._sajat = getattr(self, "_sajat", {})
            return self._sajat
        return a.setdefault("tervezes", {})

    def _ment(self):
        if hasattr(self.app, "_ment"):
            self.app._ment()

    def _hatter(self, uzenet, munka, kesz):
        """munka() háttérszálon; kesz(eredmény) a fő szálon; hiba esetén üzenet."""
        if self.dolgozik:
            return
        self.dolgozik = True
        self.allapot.set(uzenet)
        self.configure(cursor="watch")

        eredmeny = []

        def fut():
            try:
                r, h = munka(), None
            except Exception as e:                       # a hibaüzenet a felületen jelenik meg
                r, h = None, e
            eredmeny.append((r, h))                      # a Tk-t csak a fő szál hívhatja: onnan kérdezzük le

        def figyel():
            if eredmeny:
                vege(*eredmeny[0])
            else:
                self.after(60, figyel)

        def vege(r, h):
            self.dolgozik = False
            self.configure(cursor="")
            if h is not None:
                self.allapot.set(f"Nem sikerült: {h}")
                messagebox.showwarning("Tervezés", str(h), parent=self)
            else:
                kesz(r)
        threading.Thread(target=fut, daemon=True).start()
        self.after(60, figyel)

    def _fajl_sor(self, szulo, cim, var, tipusok=RAJZ_TIPUSOK, ment=False, kiterj=".dxf", mappa=False):
        s = ttk.Frame(szulo, style="Card.TFrame")
        s.pack(fill="x", pady=2)
        ttk.Label(s, text=cim, width=26).pack(side="left")
        ttk.Entry(s, textvariable=var).pack(side="left", fill="x", expand=True, padx=4)

        def talloz():
            kezdo = os.path.dirname(var.get()) if var.get() else ""
            if mappa:
                u = filedialog.askdirectory(parent=self, initialdir=kezdo)
            elif ment:
                u = filedialog.asksaveasfilename(parent=self, initialdir=kezdo, defaultextension=kiterj, filetypes=tipusok)
            else:
                u = filedialog.askopenfilename(parent=self, initialdir=kezdo, filetypes=tipusok)
            if u:
                var.set(u)
        ttk.Button(s, text="…", width=3, padding=(4, 4), command=talloz).pack(side="left")
        return s

    def _kartya(self, szulo, cim):
        f = ttk.LabelFrame(szulo, text=cim, padding=10, style="Card.TLabelframe")
        f.pack(fill="x", pady=(0, 8))
        return f

    @staticmethod
    def _megnyit(ut):
        try:
            os.startfile(ut)
        except OSError:
            pass

    def _cad_retegek(self, var):
        """A CAD-programban kijelölt elemek rétegei a mezőbe (élő kapcsolat)."""
        import cad_kapcsolat as CK

        def kesz(el):
            r = sorted({e["reteg"] for e in el if e.get("reteg")})
            if not r:
                self.allapot.set("A kijelölésben nem volt elem.")
                return
            var.set("; ".join(r))
            self.allapot.set(f"A kijelölés rétegei átvéve: {', '.join(r)}")
        self._hatter("Jelölje ki az elemeket a CAD-programban, majd nyomjon Entert…", lambda: CK.kijeloles(), kesz)

    # ================================================================== 1. műszaki leírás
    def _leiras_ful(self):
        import muszaki_leiras as ML
        f = ttk.Frame(self.nb, padding=12)
        self.nb.add(f, text="Műszaki leírás")
        al = self._all().setdefault("leiras", {})
        self.ml_rajz = tk.StringVar(value=al.get("rajz", ""))
        self.ml_sablon = tk.StringVar(value=al.get("sablon", ""))
        self.ml_tipus = tk.StringVar(value=ML.TIPUSOK.get(al.get("tipus", "tervezes"), ML.TIPUSOK["tervezes"]))
        bal = ttk.Frame(f)
        bal.pack(side="left", fill="both", expand=True)
        k = self._kartya(bal, "Rajz és forma")
        self._fajl_sor(k, "Tervrajz (DXF / DWG)", self.ml_rajz)
        s = ttk.Frame(k, style="Card.TFrame")
        s.pack(fill="x", pady=2)
        ttk.Label(s, text="Leírás típusa", width=26).pack(side="left")
        ttk.Combobox(s, textvariable=self.ml_tipus, values=list(ML.TIPUSOK.values()), state="readonly", width=44).pack(
            side="left", padx=4)
        self._fajl_sor(k, "Saját DOCX-minta (nem kötelező)", self.ml_sablon, [("DOCX-dokumentum", "*.docx")])
        g = ttk.Frame(k, style="Card.TFrame")
        g.pack(fill="x", pady=(4, 0))
        ttk.Button(g, text="Mintából sablon…", command=self.ml_mintabol).pack(side="left")
        ttk.Button(g, text="Használható helyőrzők", command=self.ml_helyorzok).pack(side="left", padx=6)
        k = self._kartya(bal, "Adatok")
        self.ml_mezok = {}
        racs = ttk.Frame(k, style="Card.TFrame")
        racs.pack(fill="x")
        for i, (kulcs, felirat) in enumerate(ML.MEZOK):
            ttk.Label(racs, text=felirat).grid(row=i // 2, column=(i % 2) * 2, sticky="w", pady=2, padx=(0 if i % 2 == 0 else 12, 4))
            v = tk.StringVar(value=al.get("mezok", {}).get(kulcs, ""))
            ttk.Entry(racs, textvariable=v, width=34).grid(row=i // 2, column=(i % 2) * 2 + 1, sticky="we")
            self.ml_mezok[kulcs] = v
        g = ttk.Frame(bal)
        g.pack(fill="x", pady=(4, 0))
        ttk.Button(g, text="Adatok kinyerése a rajzból", command=self.ml_kinyer).pack(side="left")
        ttk.Button(g, text="Műszaki leírás készítése…", style="Accent.TButton", command=self.ml_keszit).pack(side="left", padx=6)
        jobb = ttk.Frame(f, padding=(12, 0, 0, 0))
        jobb.pack(side="left", fill="both", expand=True)
        k = self._kartya(jobb, "Rétegprofil – melyik réteg / blokk mit jelent (minták ; jellel, pl. *gerinc*; T_KABEL*)")
        self.ml_profil = {}
        prof = al.get("profil") or ML.ALAP_PROFIL
        racs = ttk.Frame(k, style="Card.TFrame")
        racs.pack(fill="x")
        for i, (kulcs, (felirat, fajta, _)) in enumerate(ML.KATEGORIAK.items()):
            ttk.Label(racs, text=felirat, width=24).grid(row=i, column=0, sticky="w")
            v = tk.StringVar(value="; ".join(prof.get(kulcs, ML.ALAP_PROFIL.get(kulcs, []))))
            ttk.Entry(racs, textvariable=v, width=40).grid(row=i, column=1, sticky="we", pady=1)
            self.ml_profil[kulcs] = v
        g = ttk.Frame(k, style="Card.TFrame")
        g.pack(fill="x", pady=(6, 0))
        ttk.Button(g, text="Alapértékek", command=lambda: [self.ml_profil[q].set("; ".join(v)) for q, v in
                                                           ML.ALAP_PROFIL.items()]).pack(side="left")
        k = self._kartya(jobb, "Kinyert adatok")
        self.ml_info = tk.Text(k, height=12, wrap="word", relief="flat")
        TM.regisztral(self.ml_info, "szoveg")
        self.ml_info.pack(fill="both", expand=True)
        self.ml_adat = None

    def _ml_allapot_ment(self):
        import muszaki_leiras as ML
        tipus = next((k for k, v in ML.TIPUSOK.items() if v == self.ml_tipus.get()), "tervezes")
        profil = {k: [x.strip() for x in v.get().replace(",", ";").split(";") if x.strip()] for k, v in self.ml_profil.items()}
        self._all()["leiras"] = {"rajz": self.ml_rajz.get(), "sablon": self.ml_sablon.get(), "tipus": tipus,
                                 "mezok": {k: v.get() for k, v in self.ml_mezok.items()}, "profil": profil}
        self._ment()
        return tipus, profil

    def ml_kinyer(self, utana=None):
        import muszaki_leiras as ML
        rajz = self.ml_rajz.get().strip()
        if not rajz or not os.path.exists(rajz):
            messagebox.showinfo("Műszaki leírás", "Adja meg a tervrajzot (DXF vagy DWG).", parent=self)
            return
        tipus, profil = self._ml_allapot_ment()

        def kesz(a):
            self.ml_adat = a
            sor = [f"Rajz: {os.path.basename(rajz)}"]
            for k, v in a["hossz"].items():
                if v:
                    sor.append(f"  {ML.KATEGORIAK[k][0]}: {ML.hu(v, 1)} m")
            for k, v in a["darab"].items():
                if v:
                    sor.append(f"  {ML.KATEGORIAK[k][0]}: {v} db")
            sor.append(f"Helyrajzi számok: {len(a['hrsz'])} db" + (f" ({', '.join(a['hrsz'][:20])}{' …' if len(a['hrsz']) > 20 else ''})"
                                                                    if a["hrsz"] else ""))
            sor.append(f"Utcák: {', '.join(a['utcak'][:15]) or '–'}")
            kk = a["keresztezesek"]
            sor.append(f"Keresztezések: közmű {sum(1 for q in kk if q['fajta'] == 'közmű')}, "
                       f"közút {sum(1 for q in kk if q['fajta'] == 'közút')}")
            if not any(a["hossz"].values()) and not any(a["darab"].values()):
                sor.append("\nA profil szerint nem találtam tervezett elemet – állítsa be a rétegprofilt (jobbra).")
            self.ml_info.delete("1.0", "end")
            self.ml_info.insert("1.0", "\n".join(sor))
            self.allapot.set("Az adatok kinyerve. Ellenőrizze őket, majd készítse el a leírást.")
            if utana:
                utana()
        self._hatter("Az adatok kinyerése a rajzból…", lambda: ML.kinyer(rajz, profil, naplo=lambda s: None), kesz)

    def ml_keszit(self):
        import muszaki_leiras as ML
        if self.ml_adat is None or self.ml_adat.get("fajl") != self.ml_rajz.get().strip():
            self.ml_kinyer(utana=self.ml_keszit)
            return
        tipus, _ = self._ml_allapot_ment()
        alap = Path(self.ml_rajz.get()).stem + "_muszaki_leiras.docx"
        ki = filedialog.asksaveasfilename(parent=self, initialdir=os.path.dirname(self.ml_rajz.get()), initialfile=alap,
                                          defaultextension=".docx", filetypes=[("DOCX-dokumentum", "*.docx")])
        if not ki:
            return
        ceg = {}
        try:
            ceg = json.loads((self.app.beall.ceg_fajl()).read_text(encoding="utf-8-sig"))
        except (AttributeError, OSError, ValueError):
            pass
        sablon = self.ml_sablon.get().strip() or None
        mezok = {k: v.get().strip() for k, v in self.ml_mezok.items()}

        def kesz(r):
            hiany = r["hianyzo_mezok"]
            self.allapot.set(f"Elkészült: {r['fajl']}" + (f" – kitöltetlen helyőrzők: {', '.join(hiany)}" if hiany else ""))
            if messagebox.askyesno("Műszaki leírás", f"Elkészült:\n{r['fajl']}\n\n"
                                   + (f"Kitöltetlen helyőrzők: {', '.join(hiany)}\n\n" if hiany else "") + "Megnyissam?",
                                   parent=self):
                self._megnyit(r["fajl"])
        self._hatter("A műszaki leírás készül…", lambda: ML.keszit(self.ml_adat, tipus, mezok, ki, sablon, ceg), kesz)

    def ml_helyorzok(self):
        import muszaki_leiras as ML
        w = tk.Toplevel(self)
        w.title("Használható helyőrzők")
        w.transient(self.winfo_toplevel())
        f = ttk.Frame(w, padding=12)
        f.pack(fill="both", expand=True)
        ttk.Label(f, text="Írja a DOCX-mintába a {{helyőrző}} alakot. A táblázat- és fejezet-helyőrzők külön "
                          "bekezdésben álljanak.", wraplength=520).pack(anchor="w")
        t = tk.Text(f, height=24, width=78, relief="flat")
        TM.regisztral(t, "szoveg")
        t.pack(fill="both", expand=True, pady=6)
        t.insert("1.0", "\n".join(f"{{{{{k}}}}}  –  {v}" for k, v in ML.elerheto_mezok()))
        ttk.Button(f, text="Másolás a vágólapra",
                   command=lambda: (self.clipboard_clear(), self.clipboard_append(t.get("1.0", "end")))).pack(anchor="e")

    def ml_mintabol(self):
        """Kész (kitöltött) műszaki leírásból sablon: a felhasználó megadja, milyen szöveg áll a mintában az egyes
        mezők helyén; a program helyőrzőre cseréli (AI nélkül)."""
        import muszaki_leiras as ML
        minta = filedialog.askopenfilename(parent=self, title="Kész műszaki leírás (minta)",
                                           filetypes=[("DOCX-dokumentum", "*.docx")])
        if not minta:
            return
        w = tk.Toplevel(self)
        w.title("Mintából sablon")
        w.transient(self.winfo_toplevel())
        f = ttk.Frame(w, padding=12)
        f.pack(fill="both", expand=True)
        ttk.Label(f, text="Írja be, milyen szöveg áll a mintában az egyes adatok helyén (az üresen hagyottak "
                          "változatlanok maradnak):", wraplength=560).grid(row=0, column=0, columnspan=2, sticky="w")
        mezok = [(k, v) for k, v in ML.elerheto_mezok() if k not in ML.BLOKK_MEZOK][:28]
        ertek = {}
        for i, (k, felirat) in enumerate(mezok, 1):
            ttk.Label(f, text=felirat).grid(row=i, column=0, sticky="w", pady=1)
            ertek[k] = tk.StringVar()
            ttk.Entry(f, textvariable=ertek[k], width=40).grid(row=i, column=1, sticky="we", padx=4)

        def ok():
            cel = filedialog.asksaveasfilename(parent=w, defaultextension=".docx", initialfile=Path(minta).stem + "_sablon.docx",
                                               filetypes=[("DOCX-dokumentum", "*.docx")])
            if not cel:
                return
            try:
                db = ML.mintabol_sablon(minta, cel, {k: v.get() for k, v in ertek.items()})
            except (OSError, ValueError, KeyError) as e:
                messagebox.showwarning("Mintából sablon", str(e), parent=w)
                return
            self.ml_sablon.set(cel)
            self._ml_allapot_ment()
            w.destroy()
            talalt = {k: n for k, n in db.items() if n}
            messagebox.showinfo("Mintából sablon", "Elkészült a sablon:\n" + cel + "\n\n" +
                                ("Csere: " + ", ".join(f"{k} ({n}×)" for k, n in talalt.items()) if talalt else
                                 "Nem találtam a megadott szövegeket a mintában.") +
                                "\n\nA teljes generált szöveghez írjon egy külön bekezdésbe: {{tartalom}}", parent=self)
        ttk.Button(f, text="Sablon mentése…", style="Accent.TButton", command=ok).grid(row=len(mezok) + 1, column=1,
                                                                                       sticky="e", pady=(8, 0))

    # ================================================================== 2. hrsz-érintettség
    def _erintettseg_ful(self):
        f = ttk.Frame(self.nb, padding=12)
        self.nb.add(f, text="Hrsz-érintettség")
        al = self._all().setdefault("erintettseg", {})
        self.er_rajz = tk.StringVar(value=al.get("rajz", ""))
        self.er_telek = tk.StringVar(value=al.get("telek", ""))
        self.er_hrsz = tk.StringVar(value=al.get("hrsz", ""))
        self.er_nyom = tk.StringVar(value=al.get("nyom", ""))
        self.er_utca = tk.StringVar(value=al.get("utca", ""))
        self.er_gml = tk.StringVar(value=al.get("gml", ""))
        self.er_sav = tk.StringVar(value=al.get("sav", "1.0"))
        self.er_osm = tk.BooleanVar(value=al.get("osm", True))
        self.er_ki = {k: tk.BooleanVar(value=al.get("ki_" + k, True)) for k in ("xlsx", "dxf", "kmz")}
        felso = ttk.Frame(f)
        felso.pack(fill="x")
        k = self._kartya(felso, "Rajz és rétegek (minták ; jellel)")
        self._fajl_sor(k, "Tervrajz (DXF / DWG)", self.er_rajz)
        self._fajl_sor(k, "Telkek GML-ből (nem kötelező)", self.er_gml,
                       [("Ingatlan-nyilvántartási adatszolgáltatás", "*.gml *.xml"), ("Minden fájl", "*.*")])
        ttk.Label(k, text="Ha megadja az adatszolgáltatás GML-állományát, a telkek és a helyrajzi számok abból jönnek "
                          "(zárt földrészletek – lezárás nem kell); a telekhatár- és hrsz-rétegek ilyenkor nem kellenek.",
                  style="CardMuted.TLabel", wraplength=900).pack(anchor="w")
        for cim, v in (("Telekhatár-rétegek", self.er_telek), ("Helyrajzi szám rétegek", self.er_hrsz),
                       ("Nyomvonal-rétegek", self.er_nyom), ("Útrétegek a rajzból (nem kötelező)", self.er_utca)):
            s = ttk.Frame(k, style="Card.TFrame")
            s.pack(fill="x", pady=2)
            ttk.Label(s, text=cim, width=26).pack(side="left")
            ttk.Entry(s, textvariable=v).pack(side="left", fill="x", expand=True, padx=4)
            if v is self.er_nyom:
                ttk.Button(s, text="CAD-kijelölésből", command=lambda: self._cad_retegek(self.er_nyom)).pack(side="left")
        s = ttk.Frame(k, style="Card.TFrame")
        s.pack(fill="x", pady=(6, 0))
        ttk.Button(s, text="Rétegjavaslat", command=self.er_javasol).pack(side="left")
        ttk.Label(s, text="Védősáv (fél szélesség) [m]").pack(side="left", padx=(16, 4))
        ttk.Entry(s, textvariable=self.er_sav, width=6).pack(side="left")
        ttk.Checkbutton(s, text="Közterületek lezárása OpenStreetMap-úthálózattal is", variable=self.er_osm,
                        style="Card.TCheckbutton").pack(side="left", padx=(16, 0))
        s = ttk.Frame(k, style="Card.TFrame")
        s.pack(fill="x", pady=(4, 0))
        ttk.Label(s, text="OSM-forrás:").pack(side="left")
        self.er_kivonat_info = ttk.Label(s, style="CardMuted.TLabel")
        self.er_kivonat_info.pack(side="left", padx=6)
        ttk.Button(s, text="Helyi OSM-kivonat importálása…", command=self.er_kivonat_import).pack(side="left", padx=6)
        self.er_elo = tk.BooleanVar(value=al.get("elo", True))
        ttk.Checkbutton(s, text="ha nincs helyi kivonat: élő lekérdezés (internet; csak a befoglaló téglalap megy ki, "
                                "szerverkímélő módon)", variable=self.er_elo, style="Card.TCheckbutton").pack(side="left", padx=6)
        self._er_kivonat_frissit()
        s = ttk.Frame(k, style="Card.TFrame")
        s.pack(fill="x", pady=(6, 0))
        ttk.Label(s, text="Kimenet:").pack(side="left")
        for kulcs, cim in (("xlsx", "táblázat (xlsx)"), ("dxf", "jelölt rajz (DXF)"), ("kmz", "földgömb-nézet (KMZ)")):
            ttk.Checkbutton(s, text=cim, variable=self.er_ki[kulcs], style="Card.TCheckbutton").pack(side="left", padx=6)
        ttk.Button(s, text="Számítás és mentés…", style="Accent.TButton", command=self.er_szamol).pack(side="right")
        self.er_cad = ttk.Button(s, text="Hibahelyek berajzolása a CAD-programba", command=self.er_cad_rajzol,
                                 state="disabled")
        self.er_cad.pack(side="right", padx=6)
        osz = ("hrsz", "tol", "ig", "hossz", "terulet", "megj")
        self.er_tabla = ttk.Treeview(f, columns=osz, show="headings", height=14)
        for c, cim, w in (("hrsz", "Hrsz", 110), ("tol", "Szelvény-tól", 100), ("ig", "Szelvény-ig", 100),
                          ("hossz", "Hossz (m)", 90), ("terulet", "Terület (m²)", 100), ("megj", "Megjegyzés", 420)):
            self.er_tabla.heading(c, text=cim)
            self.er_tabla.column(c, width=w, anchor="w" if c in ("hrsz", "megj") else "e")
        self.er_tabla.pack(fill="both", expand=True, pady=(4, 0))
        self.er_eredmeny = None

    def _er_kivonat_frissit(self):
        import osm_kivonat as OK
        meta = OK.allapot()
        self.er_kivonat_info.config(text=f"helyi kivonat: {meta['forras']} ({meta['datum']}, {meta['rekordok']:,} út)"
                                    .replace(",", " ") if meta else "nincs helyi kivonat")

    def er_kivonat_import(self):
        """A letöltött országos OSM-kivonat (shapefile ZIP) importálása: csak az úthálózat kerül a gépre."""
        import osm_kivonat as OK
        ut = filedialog.askopenfilename(parent=self, title="Országos OSM-kivonat (shapefile ZIP)",
                                        filetypes=[("OSM-kivonat", "*.zip *.shp"), ("Minden fájl", "*.*")])
        if not ut:
            return

        def kesz(meta):
            self._er_kivonat_frissit()
            self.allapot.set(f"A helyi OSM-úthálózat importálva: {meta['rekordok']:,} út.".replace(",", " ") +
                             " Ezután a lezárás internet nélkül fut.")
        self._hatter("A helyi OSM-kivonat importálása (egyszeri, kb. 1 perc)…", lambda: OK.importal(ut), kesz)

    def _er_profil(self):
        sz = lambda v: [x.strip() for x in v.get().replace(",", ";").split(";") if x.strip()]
        return {"telek_retegek": sz(self.er_telek), "hrsz_retegek": sz(self.er_hrsz), "nyomvonal_retegek": sz(self.er_nyom),
                "utca_retegek": sz(self.er_utca)}

    def _er_ment(self):
        self._all()["erintettseg"] = {"rajz": self.er_rajz.get(), "telek": self.er_telek.get(), "hrsz": self.er_hrsz.get(),
                                      "nyom": self.er_nyom.get(), "utca": self.er_utca.get(), "gml": self.er_gml.get(),
                                      "sav": self.er_sav.get(),
                                      "osm": self.er_osm.get(), "elo": self.er_elo.get(),
                                      **{"ki_" + k: v.get() for k, v in self.er_ki.items()}}
        self._ment()

    def _rajz_dxf(self, rajz):
        """DWG esetén DXF-fé alakítva (a motorok DXF-et olvasnak)."""
        if Path(rajz).suffix.lower() == ".dwg":
            import kituzes
            return kituzes.dwg_dxf(rajz)
        return rajz

    def er_javasol(self):
        import erintettseg as ER
        rajz = self.er_rajz.get().strip()
        if not rajz or not os.path.exists(rajz):
            messagebox.showinfo("Hrsz-érintettség", "Adja meg a tervrajzot.", parent=self)
            return

        def kesz(p):
            self.er_telek.set("; ".join(p["telek_retegek"]))
            self.er_hrsz.set("; ".join(p["hrsz_retegek"]))
            self.er_nyom.set("; ".join(p["nyomvonal_retegek"]))
            self.allapot.set("Rétegjavaslat a rétegnevek alapján – ellenőrizze, különösen a nyomvonal-rétegeket.")
        self._hatter("A rétegek vizsgálata…", lambda: ER.javasolt_profil(self._rajz_dxf(rajz)), kesz)

    def er_szamol(self):
        import erintettseg as ER
        rajz = self.er_rajz.get().strip()
        if not rajz or not os.path.exists(rajz):
            messagebox.showinfo("Hrsz-érintettség", "Adja meg a tervrajzot.", parent=self)
            return
        try:
            sav = float(self.er_sav.get().replace(",", ".") or 1.0)
        except ValueError:
            messagebox.showwarning("Hrsz-érintettség", "A védősáv méterben megadott szám legyen.", parent=self)
            return
        if not any(v.get() for v in self.er_ki.values()):
            messagebox.showinfo("Hrsz-érintettség", "Válasszon legalább egy kimenetet.", parent=self)
            return
        alap = filedialog.asksaveasfilename(parent=self, initialdir=os.path.dirname(rajz),
                                            initialfile=Path(rajz).stem + "_erintettseg", title="A kimenetek alapneve",
                                            filetypes=[("Minden fájl", "*.*")])
        if not alap:
            return
        alap = os.path.splitext(alap)[0]
        self._er_ment()
        profil, osm, ki = self._er_profil(), self.er_osm.get(), {k: v.get() for k, v in self.er_ki.items()}
        elo = self.er_elo.get()
        gml = self.er_gml.get().strip() or None
        if gml and not os.path.exists(gml):
            messagebox.showwarning("Hrsz-érintettség", f"A GML-állomány nem található:\n{gml}", parent=self)
            return

        def munka():
            dxf = self._rajz_dxf(rajz)
            r = ER.szamol(dxf, profil, vedosav=sav, osm=osm and not gml, osm_elo=elo, telek_gml=gml)
            fajlok = []
            if ki["xlsx"]:
                ER.excel_ment(r, alap + ".xlsx")
                fajlok.append(alap + ".xlsx")
            if ki["dxf"]:
                ER.dxf_ment(r, dxf, alap + ".dxf")
                fajlok.append(alap + ".dxf")
            if ki["kmz"]:
                ER.kmz_ment(r, alap + ".kmz")
                fajlok.append(alap + ".kmz")
            return r, fajlok

        def kesz(rf):
            r, fajlok = rf
            self.er_eredmeny = r
            self.er_tabla.delete(*self.er_tabla.get_children())
            for t in r["telkek"]:
                self.er_tabla.insert("", "end", values=(t["hrsz"] or "közterület", f"{t['tol']:.1f}", f"{t['ig']:.1f}",
                                                        f"{t['hossz']:.1f}", f"{t['terulet']:.1f}", t.get("megjegyzes", "")))
            for e in r["ellenorzendo"]:
                self.er_tabla.insert("", "end", values=("ELLENŐRIZENDŐ", f"{(e.get('szelveny') or 0):.1f}", "", "", "",
                                                        f"{e['ok']} (EOV {e['y']:.1f}; {e['x']:.1f})"))
            self.er_cad.state(["!disabled"] if r["ellenorzendo"] else ["disabled"])
            szoveg = (f"{len([t for t in r['telkek'] if t['hrsz']])} érintett telek, {len(r['ellenorzendo'])} ellenőrizendő hely, "
                      f"nyomvonal {r['nyomvonal_hossz']:.1f} m." + (f" {r['forras']}" if r.get("forras") else ""))
            if r["figyelmeztetesek"]:
                szoveg += "  Figyelem: " + " · ".join(r["figyelmeztetesek"][:3])
            self.allapot.set(szoveg)
            if fajlok and messagebox.askyesno("Hrsz-érintettség", "Elkészült:\n" + "\n".join(fajlok) + "\n\nMegnyissam a mappát?",
                                              parent=self):
                self._megnyit(os.path.dirname(fajlok[0]))
        self._hatter("Az érintettség számítása…", munka, kesz)

    def er_cad_rajzol(self):
        import cad_kapcsolat as CK
        r = self.er_eredmeny
        if not r or not r["ellenorzendo"]:
            return
        el, ret = CK.hibajelek([(e["y"], e["x"], e["ok"]) for e in r["ellenorzendo"]], reteg="ELLENORZENDO_HRSZ")
        self._hatter("Berajzolás a CAD-programba…", lambda: CK.rajzol(el, ret),
                     lambda n: self.allapot.set(f"{len(r['ellenorzendo'])} hibahely berajzolva az ELLENORZENDO_HRSZ rétegre "
                                                "(a rajzot nem mentettem)."))

    # ================================================================== 3. tervlapok
    def _tervlap_ful(self):
        import tervlap as TL
        f = ttk.Frame(self.nb, padding=12)
        self.nb.add(f, text="Tervlapok (papírtér)")
        al = self._all().setdefault("tervlap", {})
        self.tl = {k: tk.StringVar(value=str(al.get(k, d))) for k, d in (
            ("rajz", ""), ("nyom", ""), ("kozut", ""), ("papir", "A3 fekvő"), ("meretarany", "500"), ("atfedes", "10"),
            ("szelveny", "100"), ("kozut_tav", "10"), ("raahagyas", "20"), ("projekt", ""))}
        self.tl_mod = tk.StringVar(value=al.get("mod", "teljes"))
        self.tl_forgat = tk.BooleanVar(value=al.get("forgat", True))
        k = self._kartya(f, "Rajz és rétegek (minták ; jellel)")
        self._fajl_sor(k, "Tervrajz (DXF / DWG)", self.tl["rajz"])
        for cim, kulcs in (("Nyomvonal-rétegek", "nyom"), ("Közút-rétegek", "kozut")):
            s = ttk.Frame(k, style="Card.TFrame")
            s.pack(fill="x", pady=2)
            ttk.Label(s, text=cim, width=26).pack(side="left")
            ttk.Entry(s, textvariable=self.tl[kulcs]).pack(side="left", fill="x", expand=True, padx=4)
            ttk.Button(s, text="CAD-kijelölésből", command=lambda v=self.tl[kulcs]: self._cad_retegek(v)).pack(side="left")
        k = self._kartya(f, "Lapok")
        s = ttk.Frame(k, style="Card.TFrame")
        s.pack(fill="x")
        ttk.Radiobutton(s, text="a teljes nyomvonal", variable=self.tl_mod, value="teljes",
                        style="Card.TRadiobutton").pack(side="left")
        ttk.Radiobutton(s, text="csak a közutat érintő szakaszok", variable=self.tl_mod, value="kozut",
                        style="Card.TRadiobutton").pack(side="left", padx=12)
        ttk.Checkbutton(s, text="lapok a nyomvonal irányába forgatva", variable=self.tl_forgat,
                        style="Card.TCheckbutton").pack(side="left", padx=12)
        s = ttk.Frame(k, style="Card.TFrame")
        s.pack(fill="x", pady=(6, 0))
        ttk.Label(s, text="Papír").pack(side="left")
        ttk.Combobox(s, textvariable=self.tl["papir"], values=list(TL.PAPIR), state="readonly", width=10).pack(side="left", padx=(4, 12))
        ttk.Label(s, text="Méretarány 1:").pack(side="left")
        ttk.Combobox(s, textvariable=self.tl["meretarany"], values=[str(m) for m in TL.MERETARANYOK], width=7).pack(
            side="left", padx=(4, 12))
        for cim, kulcs in (("Átfedés [m]", "atfedes"), ("Szelvényjel [m]", "szelveny"), ("Közút-távolság [m]", "kozut_tav"),
                           ("Ráhagyás [m]", "raahagyas")):
            ttk.Label(s, text=cim).pack(side="left")
            ttk.Entry(s, textvariable=self.tl[kulcs], width=6).pack(side="left", padx=(4, 12))
        s = ttk.Frame(k, style="Card.TFrame")
        s.pack(fill="x", pady=(6, 0))
        ttk.Label(s, text="Projekt neve a lapokon").pack(side="left")
        ttk.Entry(s, textvariable=self.tl["projekt"], width=40).pack(side="left", padx=4)
        ttk.Button(s, text="Tervlapok készítése…", style="Accent.TButton", command=self.tl_keszit).pack(side="right")
        self.tl_info = tk.Text(f, height=12, wrap="word", relief="flat")
        TM.regisztral(self.tl_info, "szoveg")
        self.tl_info.pack(fill="both", expand=True)

    def tl_keszit(self):
        import tervlap as TL
        v = {k: x.get().strip() for k, x in self.tl.items()}
        if not v["rajz"] or not os.path.exists(v["rajz"]):
            messagebox.showinfo("Tervlapok", "Adja meg a tervrajzot.", parent=self)
            return
        if not v["nyom"] or (self.tl_mod.get() == "kozut" and not v["kozut"]):
            messagebox.showinfo("Tervlapok", "Adja meg a nyomvonal-rétegeket" +
                                (" és a közút-rétegeket." if self.tl_mod.get() == "kozut" else "."), parent=self)
            return
        try:
            szam = {k: float(v[k].replace(",", ".")) for k in ("atfedes", "szelveny", "kozut_tav", "raahagyas")}
            m = int(v["meretarany"])
        except ValueError:
            messagebox.showwarning("Tervlapok", "A méretarány, az átfedés és a távolságok számok legyenek.", parent=self)
            return
        ki = filedialog.asksaveasfilename(parent=self, initialdir=os.path.dirname(v["rajz"]),
                                          initialfile=Path(v["rajz"]).stem + "_tervlapok.dxf", defaultextension=".dxf",
                                          filetypes=[("DXF", "*.dxf")])
        if not ki:
            return
        self._all()["tervlap"] = dict(v, mod=self.tl_mod.get(), forgat=self.tl_forgat.get())
        self._ment()
        mod, forgat = self.tl_mod.get(), self.tl_forgat.get()

        def kesz(r):
            sor = [f"Elkészült: {r['fajl']}", f"Nyomvonal: {r['nyomvonal_hossz']:.1f} m, {r['reszek']} rész, "
                   f"{len(r['lapok'])} lap."]
            if mod == "kozut":
                sor.append("Közutas szakaszok: " + ", ".join(f"{TL.szelveny(a)}–{TL.szelveny(b)}" for a, b in r["szakaszok"]))
            sor += [f"  {l['nev']}: {TL.szelveny(l['tol'])} – {TL.szelveny(l['ig'])}" + ("  (a nyomvonal kilóg!)" if l["kilog"] else "")
                    for l in r["lapok"]]
            sor += ["Figyelem: " + x for x in r["figyelmeztetesek"]]
            self.tl_info.delete("1.0", "end")
            self.tl_info.insert("1.0", "\n".join(sor))
            self.allapot.set(f"{len(r['lapok'])} tervlap elkészült: {r['fajl']}")
            if messagebox.askyesno("Tervlapok", f"{len(r['lapok'])} lap elkészült:\n{r['fajl']}\n\nMegnyissam?", parent=self):
                self._megnyit(r["fajl"])
        self._hatter("A tervlapok készülnek…", lambda: TL.keszit(
            v["rajz"], ki, v["nyom"], v["kozut"], mod, v["papir"], m, szam["atfedes"], szam["kozut_tav"],
            szam["raahagyas"], szam["szelveny"], forgat, v["projekt"]), kesz)

    # ================================================================== 4. fotódokumentáció
    def _foto_ful(self):
        f = ttk.Frame(self.nb, padding=12)
        self.nb.add(f, text="Fotódokumentáció")
        al = self._all().setdefault("foto", {})
        self.fo_pontok = tk.StringVar(value=al.get("pontok", ""))
        self.fo_tav = tk.StringVar(value=str(al.get("tav", "15")))
        self.fo_cim = tk.StringVar(value=al.get("cim", "Fényképes melléklet"))
        self.fo_projekt = tk.StringVar(value=al.get("projekt", ""))
        self.fo_ki = {k: tk.BooleanVar(value=al.get("ki_" + k, True)) for k in ("pdf", "docx", "dxf")}
        self.fo_kepek = []
        k = self._kartya(f, "Fényképek és viszonyítási pontok")
        s = ttk.Frame(k, style="Card.TFrame")
        s.pack(fill="x", pady=2)
        ttk.Button(s, text="Fényképek kiválasztása…", command=self.fo_valaszt).pack(side="left")
        self.fo_db = ttk.Label(s, text="nincs kiválasztva", style="CardMuted.TLabel")
        self.fo_db.pack(side="left", padx=8)
        self._fajl_sor(k, "Bemért pontok (txt / csv / DXF)", self.fo_pontok,
                       [("Pontok", "*.txt *.csv *.dxf"), ("Minden fájl", "*.*")])
        s = ttk.Frame(k, style="Card.TFrame")
        s.pack(fill="x", pady=(6, 0))
        ttk.Label(s, text="Párosítás legfeljebb [m]").pack(side="left")
        ttk.Entry(s, textvariable=self.fo_tav, width=6).pack(side="left", padx=(4, 16))
        ttk.Label(s, text="Cím").pack(side="left")
        ttk.Entry(s, textvariable=self.fo_cim, width=28).pack(side="left", padx=(4, 16))
        ttk.Label(s, text="Projekt").pack(side="left")
        ttk.Entry(s, textvariable=self.fo_projekt, width=28).pack(side="left", padx=4)
        s = ttk.Frame(k, style="Card.TFrame")
        s.pack(fill="x", pady=(6, 0))
        ttk.Label(s, text="Kimenet:").pack(side="left")
        for kulcs, cim in (("pdf", "PDF-melléklet"), ("docx", "DOCX-melléklet"), ("dxf", "fotójelek a rajzba (DXF)")):
            ttk.Checkbutton(s, text=cim, variable=self.fo_ki[kulcs], style="Card.TCheckbutton").pack(side="left", padx=6)
        ttk.Button(s, text="Melléklet készítése…", style="Accent.TButton", command=self.fo_keszit).pack(side="right")
        osz = ("n", "nev", "pont", "tav", "irany", "datum")
        self.fo_tabla = ttk.Treeview(f, columns=osz, show="headings", height=14)
        for c, cim, w in (("n", "#", 40), ("nev", "Fénykép", 260), ("pont", "Pont", 110), ("tav", "Távolság (m)", 100),
                          ("irany", "Irány", 80), ("datum", "Készült", 160)):
            self.fo_tabla.heading(c, text=cim)
            self.fo_tabla.column(c, width=w, anchor="w")
        self.fo_tabla.pack(fill="both", expand=True, pady=(4, 0))

    def fo_valaszt(self):
        k = filedialog.askopenfilenames(parent=self, title="Fényképek",
                                        filetypes=[("Fénykép", "*.jpg *.jpeg *.JPG *.JPEG"), ("Minden fájl", "*.*")])
        if k:
            self.fo_kepek = list(k)
            self.fo_db.config(text=f"{len(k)} fénykép")

    def fo_keszit(self):
        import foto_dok as FD
        if not self.fo_kepek:
            messagebox.showinfo("Fotódokumentáció", "Válasszon fényképeket.", parent=self)
            return
        try:
            tav = float(self.fo_tav.get().replace(",", ".") or 15)
        except ValueError:
            messagebox.showwarning("Fotódokumentáció", "A párosítási távolság méterben megadott szám legyen.", parent=self)
            return
        if not any(v.get() for v in self.fo_ki.values()):
            messagebox.showinfo("Fotódokumentáció", "Válasszon legalább egy kimenetet.", parent=self)
            return
        alap = filedialog.asksaveasfilename(parent=self, initialdir=os.path.dirname(self.fo_kepek[0]),
                                            initialfile="fenykepes_melleklet", title="A kimenetek alapneve",
                                            filetypes=[("Minden fájl", "*.*")])
        if not alap:
            return
        alap = os.path.splitext(alap)[0]
        pontok = self.fo_pontok.get().strip() or None
        self._all()["foto"] = {"pontok": pontok or "", "tav": tav, "cim": self.fo_cim.get(), "projekt": self.fo_projekt.get(),
                               **{"ki_" + k: v.get() for k, v in self.fo_ki.items()}}
        self._ment()
        ki, cim, projekt, kepek = ({k: v.get() for k, v in self.fo_ki.items()}, self.fo_cim.get(), self.fo_projekt.get(),
                                   list(self.fo_kepek))
        forras_dxf = pontok if pontok and pontok.lower().endswith(".dxf") else None

        def munka():
            r = FD.feldolgoz(kepek, pontok, tav)
            fajlok = []
            if r["elemek"]:
                if ki["pdf"]:
                    FD.pdf_ment(r["elemek"], alap + ".pdf", cim, projekt)
                    fajlok.append(alap + ".pdf")
                if ki["docx"]:
                    FD.docx_ment(r["elemek"], alap + ".docx", cim, projekt)
                    fajlok.append(alap + ".docx")
                if ki["dxf"]:
                    FD.dxf_ment(r["elemek"], alap + "_fotok.dxf", forras_dxf)
                    fajlok.append(alap + "_fotok.dxf")
            return r, fajlok

        def kesz(rf):
            r, fajlok = rf
            self.fo_tabla.delete(*self.fo_tabla.get_children())
            for e in r["elemek"]:
                self.fo_tabla.insert("", "end", values=(e["sorszam"], e["nev"], e.get("pont") or "–",
                                                        f"{e['tav']:.1f}" + (" ?" if e.get("bizonytalan") else "") if e.get("tav") is not None else "",
                                                        f"{e['irany']:.0f}°" if e.get("irany") is not None else "", e.get("datum") or ""))
            uz = f"{len(r['elemek'])} fénykép feldolgozva" + (f", {len(r['gps_nelkul'])} hely nélküli kimaradt"
                                                               if r["gps_nelkul"] else "") + "."
            if r["figyelmeztetesek"]:
                uz += "  " + " · ".join(r["figyelmeztetesek"][:3])
            self.allapot.set(uz)
            if not r["elemek"]:
                messagebox.showinfo("Fotódokumentáció", "Egyik fényképben sincs helyadat (GPS).", parent=self)
            elif fajlok and messagebox.askyesno("Fotódokumentáció", "Elkészült:\n" + "\n".join(fajlok) +
                                                "\n\nA párosítás javaslat (a telefonos helymeghatározás 3–10 m pontos) – "
                                                "nézze át. Megnyissam a mappát?", parent=self):
                self._megnyit(os.path.dirname(fajlok[0]))
        self._hatter("A fényképek feldolgozása…", munka, kesz)

    # ================================================================== 4. nyomtatási nézet
    def _nyomtatas_ful(self):
        import nyomtatasi_nezet as NY
        f = ttk.Frame(self.nb, padding=12)
        self.nb.add(f, text="Nyomtatási nézet")
        al = self._all().setdefault("nyomtatas", {})
        self.ny_rajz = tk.StringVar(value=al.get("rajz", ""))
        self.ny_nyom = tk.StringVar(value=al.get("nyom", ""))
        self.ny_vastag = tk.StringVar(value=al.get("vastag", "0.70"))
        self.ny_egyeb = tk.StringVar(value=al.get("egyeb", "fekete"))
        self.ny_kitoltes = tk.BooleanVar(value=al.get("kitoltes", True))
        self.ny_jm = tk.BooleanVar(value=al.get("jm", True))
        self.ny_cim = tk.StringVar(value=al.get("cim", "Jelmagyarázat:"))
        self.ny_kozmu = tk.BooleanVar(value=al.get("kozmu", True))
        self.ny_szolg = tk.StringVar(value=al.get("szolgaltato", ""))
        self.ny_telep = tk.StringVar(value=al.get("telepules", ""))
        self.ny_beall = dict(al.get("retegek", {}))           # réteg → {"szin": ACI, "felirat": str}
        k = self._kartya(f, "Rajz és nyomvonal")
        self._fajl_sor(k, "Tervrajz (DXF / DWG)", self.ny_rajz)
        s = ttk.Frame(k, style="Card.TFrame")
        s.pack(fill="x", pady=2)
        ttk.Label(s, text="Nyomvonal-rétegek", width=26).pack(side="left")
        ttk.Entry(s, textvariable=self.ny_nyom).pack(side="left", fill="x", expand=True, padx=4)
        ttk.Button(s, text="CAD-kijelölésből", command=lambda: self._cad_retegek(self.ny_nyom)).pack(side="left")
        ttk.Button(s, text="Rétegek beolvasása", command=self.ny_beolvas).pack(side="left", padx=(6, 0))
        s = ttk.Frame(k, style="Card.TFrame")
        s.pack(fill="x", pady=2)
        ttk.Label(s, text="A tervezett nyomvonal szolgáltatója", width=26).pack(side="left")
        self.ny_szolg_cb = ttk.Combobox(s, textvariable=self.ny_szolg, width=60)
        self.ny_szolg_cb.pack(side="left", padx=4)
        ttk.Label(s, text="(a feliratban a {szolgáltató} helyére kerül)", style="CardMuted.TLabel").pack(side="left")
        s = ttk.Frame(k, style="Card.TFrame")
        s.pack(fill="x", pady=2)
        ttk.Label(s, text="Település", width=26).pack(side="left")
        ttk.Entry(s, textvariable=self.ny_telep, width=30).pack(side="left", padx=4)
        self.ny_telep_info = ttk.Label(s, style="CardMuted.TLabel")
        self.ny_telep_info.pack(side="left", padx=6)
        self.ny_telep.trace_add("write", lambda *_: self._ny_telep_frissit())
        self._ny_telep_frissit()
        k = self._kartya(f, "Megjelenés")
        s = ttk.Frame(k, style="Card.TFrame")
        s.pack(fill="x")
        ttk.Label(s, text="Nyomvonal vastagsága [mm]").pack(side="left")
        ttk.Combobox(s, textvariable=self.ny_vastag, values=["0.35", "0.50", "0.70", "1.00", "1.40"], width=6).pack(
            side="left", padx=(4, 16))
        ttk.Label(s, text="Minden más:").pack(side="left")
        for ertek, cim in (("fekete", "fekete"), ("szurke", "sötétszürke")):
            ttk.Radiobutton(s, text=cim, variable=self.ny_egyeb, value=ertek, style="Card.TRadiobutton").pack(side="left", padx=4)
        ttk.Checkbutton(s, text="kitöltések világosszürkén", variable=self.ny_kitoltes,
                        style="Card.TCheckbutton").pack(side="left", padx=(16, 0))
        s = ttk.Frame(k, style="Card.TFrame")
        s.pack(fill="x", pady=(6, 0))
        ttk.Checkbutton(s, text="Jelmagyarázat, címe:", variable=self.ny_jm, style="Card.TCheckbutton").pack(side="left")
        ttk.Entry(s, textvariable=self.ny_cim, width=24).pack(side="left", padx=4)
        ttk.Checkbutton(s, text="a meglévő közművek is (feketén, fajtánként)", variable=self.ny_kozmu,
                        style="Card.TCheckbutton").pack(side="left", padx=(12, 0))
        ttk.Button(s, text="Nyomtatási DXF készítése…", style="Accent.TButton", command=self.ny_keszit).pack(side="right")
        ttk.Label(f, text="Nyomvonal-rétegek (dupla kattintás: a szín vagy a jelmagyarázat felirata módosítható)",
                  style="Muted.TLabel").pack(anchor="w", pady=(4, 2))
        osz = ("reteg", "elemek", "szin", "felirat")
        self.ny_tabla = ttk.Treeview(f, columns=osz, show="headings", height=8)
        for c, cim, w in (("reteg", "Réteg", 260), ("elemek", "Elemek", 80), ("szin", "Szín", 140),
                          ("felirat", "Felirat a jelmagyarázatban", 380)):
            self.ny_tabla.heading(c, text=cim)
            self.ny_tabla.column(c, width=w, anchor="w")
        self.ny_tabla.pack(fill="both", expand=True)
        self.ny_tabla.bind("<Double-1>", self._ny_szerkeszt)
        self.ny_info = ttk.Label(f, style="Muted.TLabel", wraplength=1000)
        self.ny_info.pack(anchor="w", pady=(6, 0))

    def _ny_telep_frissit(self):
        """A település közműszolgáltatói (tájékoztató adatbázis) – a rajzból ki nem derülő üzemeltetőhöz."""
        import szolgaltatok as SZ
        t = SZ.telepules(self.ny_telep.get().strip()) if self.ny_telep.get().strip() else {}
        self.ny_telep_info.config(text=("; ".join(f"{SZ.AGAZATOK[a]}: {', '.join(v)}" for a, v in t.items() if v)[:220]
                                        if t else ("nincs adat" if self.ny_telep.get().strip() else "")))

    @staticmethod
    def _szin_nev(aci):
        import nyomtatasi_nezet as NY
        return f"{NY.SZINNEVEK.get(aci, 'szín')} ({aci})"

    def ny_beolvas(self):
        import nyomtatasi_nezet as NY, muszaki_leiras as ML
        rajz, mnt = self.ny_rajz.get().strip(), NY.mintak(self.ny_nyom.get())
        if not rajz or not os.path.exists(rajz) or not mnt:
            messagebox.showinfo("Nyomtatási nézet", "Adja meg a tervrajzot és a nyomvonal-rétegeket.", parent=self)
            return

        def munka():
            doc = ML.megnyit(rajz)
            r = NY.nyomvonal_retegek(doc, mnt)
            return r, NY.alap_szinek(r), NY.uzemeltetok(doc)

        def kesz(rs):
            r, alap, uzk = rs
            self.ny_szolg_cb.configure(values=uzk)
            self.ny_tabla.delete(*self.ny_tabla.get_children())
            for nev, _, db in r:
                b = self.ny_beall.setdefault(nev, {})
                b.setdefault("szin", alap[nev])
                b.setdefault("felirat", NY.alap_felirat(nev))
                self.ny_tabla.insert("", "end", iid=nev, values=(nev, db, self._szin_nev(b["szin"]), b["felirat"]))
            self.ny_info.config(text=f"{len(r)} nyomvonal-réteg." if r else "A mintákra illő rétegen nincs rajzelem.")
        self._hatter("A rétegek beolvasása…", munka, kesz)

    def _ny_szerkeszt(self, ev):
        import nyomtatasi_nezet as NY
        sor, osz = self.ny_tabla.identify_row(ev.y), self.ny_tabla.identify_column(ev.x)
        if not sor or osz not in ("#3", "#4"):
            return
        x, y, w, h = self.ny_tabla.bbox(sor, osz)
        b = self.ny_beall.setdefault(sor, {})
        if osz == "#3":
            ertekek = [self._szin_nev(a) for a in NY.PALETTA]
            v = tk.StringVar(value=self._szin_nev(b.get("szin", 1)))
            mezo = ttk.Combobox(self.ny_tabla, textvariable=v, values=ertekek, state="readonly")
        else:
            v = tk.StringVar(value=b.get("felirat", sor))
            mezo = ttk.Entry(self.ny_tabla, textvariable=v)
        mezo.place(x=x, y=y, width=w, height=h)
        mezo.focus_set()

        def ment(_=None):
            if osz == "#3":
                import re as _re
                m = _re.search(r"\((\d+)\)", v.get())
                if m:
                    b["szin"] = int(m.group(1))
            else:
                b["felirat"] = v.get().strip() or sor
            self.ny_tabla.item(sor, values=(sor, self.ny_tabla.item(sor, "values")[1], self._szin_nev(b.get("szin", 1)),
                                            b.get("felirat", sor)))
            mezo.destroy()
        mezo.bind("<Return>", ment)
        mezo.bind("<FocusOut>", ment)
        if osz == "#3":
            mezo.bind("<<ComboboxSelected>>", ment)

    def ny_keszit(self):
        import nyomtatasi_nezet as NY
        rajz, mnt = self.ny_rajz.get().strip(), NY.mintak(self.ny_nyom.get())
        if not rajz or not os.path.exists(rajz) or not mnt:
            messagebox.showinfo("Nyomtatási nézet", "Adja meg a tervrajzot és a nyomvonal-rétegeket.", parent=self)
            return
        try:
            vastag = float(self.ny_vastag.get().replace(",", "."))
        except ValueError:
            messagebox.showwarning("Nyomtatási nézet", "A vastagság milliméterben megadott szám legyen.", parent=self)
            return
        ki = filedialog.asksaveasfilename(parent=self, initialdir=os.path.dirname(rajz),
                                          initialfile=Path(rajz).stem + "_nyomtatas.dxf", defaultextension=".dxf",
                                          filetypes=[("DXF", "*.dxf")])
        if not ki:
            return
        self._all()["nyomtatas"] = {"rajz": rajz, "nyom": self.ny_nyom.get(), "vastag": self.ny_vastag.get(),
                                    "egyeb": self.ny_egyeb.get(), "kitoltes": self.ny_kitoltes.get(),
                                    "jm": self.ny_jm.get(), "cim": self.ny_cim.get(), "kozmu": self.ny_kozmu.get(),
                                    "szolgaltato": self.ny_szolg.get(), "telepules": self.ny_telep.get(),
                                    "retegek": self.ny_beall}
        self._ment()
        szinek = {k: v["szin"] for k, v in self.ny_beall.items() if v.get("szin")}
        feliratok = {k: v["felirat"] for k, v in self.ny_beall.items() if v.get("felirat")}
        egyeb, kit, jm, cim = self.ny_egyeb.get(), self.ny_kitoltes.get(), self.ny_jm.get(), self.ny_cim.get() or "Jelmagyarázat:"
        kozmu = self.ny_kozmu.get()
        szolg = self.ny_szolg.get().strip()
        telep = self.ny_telep.get().strip() or self.ml_mezok["telepules"].get().strip()

        def kesz(r):
            hova = ", ".join(r["elrendezesek"]) or "–"
            self.ny_info.config(text=f"Elkészült: {r['fajl']} – {len(r['retegek'])} nyomvonal-réteg színesen, "
                                     f"{r['vastagsag_mm']:.2f} mm; jelmagyarázat: {hova}."
                                     + ("  " + " ".join(r["figyelmeztetesek"]) if r["figyelmeztetesek"] else ""))
            self.allapot.set(f"Nyomtatási nézet: {r['fajl']}")
            if messagebox.askyesno("Nyomtatási nézet", f"Elkészült:\n{r['fajl']}\n\nMegnyissam?", parent=self):
                self._megnyit(r["fajl"])
        self._hatter("A nyomtatási nézet készül…", lambda: NY.keszit(rajz, ki, mnt, szinek, feliratok, vastag, egyeb, kit,
                                                                    jm, cim, kozmu_jm=kozmu, szolgaltato=szolg,
                                                                    telepules=telep), kesz)
