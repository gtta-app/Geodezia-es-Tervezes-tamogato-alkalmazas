# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Beállítások (a fogaskerék): AI-kapcsolatok, modulok be/ki, a cég adatai az iratokhoz, névjegy."""
import json, os, subprocess, sys
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk

import ai_beallitas as AI
import modulok as MOD
import sablonok as SB
import tema as TM

CEG_MEZOK = [  # kulcs, felirat, súgó
    ("ceg", "Cégnév", "pl. Minta Mérnöki Kft."),
    ("ceg_cim", "Székhely", "irányítószám, település, utca, házszám"),
    ("ceg_fejlec", "Fejléc-név", "üresen: a cégnév nagybetűvel"),
    ("kelt_hely", "Keltezés helye", "üresen: a székhely települése"),
    ("megrendelo", "Megrendelő", ""),
    ("beruhazo", "Beruházó", "név és cím"),
    ("bemero", "Bemérést végezte", ""),
    ("szerkeszto", "Szerkesztette", ""),
    ("igazolvany", "Földmérő ig. száma", "a bemérő földmérő igazolványszáma"),
    ("minosegtanusito", "Minőségtanúsító", ""),
    ("kamarai_szam", "Kamarai szám", "a minőségtanúsító kamarai száma"),
    ("muszer", "Mérőműszer", "pl. GNSS vevő típusa"),
    ("muszer_gyariszam", "Műszer gyári száma", ""),
]


class MezoJelolo(tk.Toplevel):
    """Saját Word-minta mezőinek megjelölése AI nélkül: a felhasználó megadja, milyen szöveg áll a mintában az egyes
    adatok helyén; a program megszámolja a találatokat, majd helyőrzőkre cseréli őket."""

    def __init__(self, szulo, nev, forras, cel):
        super().__init__(szulo)
        self.title(f"Mezők megjelölése – {SB.NEVEK[nev]}")
        self.transient(szulo.winfo_toplevel())
        self.nev, self.forras, self.cel = nev, forras, cel
        self.szoveg = "\n".join(SB.docx_bekezdesek(forras))
        mar = SB.docx_mezok(forras)
        fo = ttk.Frame(self, padding=12)
        fo.pack(fill="both", expand=True)
        bal = ttk.Frame(fo)
        bal.pack(side="left", fill="both", expand=True)
        ttk.Label(bal, text="A minta szövege", style="Fej.TLabel").pack(anchor="w")
        tx = tk.Text(bal, width=60, height=30, wrap="word", font=("Segoe UI", 9))
        tx.pack(fill="both", expand=True, pady=(4, 0))
        tx.insert("1.0", self.szoveg)
        tx.configure(state="disabled")
        jobb = ttk.Frame(fo, padding=(12, 0, 0, 0))
        jobb.pack(side="left", fill="y")
        ttk.Label(jobb, text="Mi áll a mintában az egyes adatok helyén?", style="Fej.TLabel").pack(anchor="w")
        ttk.Label(jobb, style="Muted.TLabel", wraplength=380, justify="left",
                  text="Másold be pontosan a mintában szereplő szöveget (pl. Település: „Tatabánya”). Az üresen hagyott "
                       "mező nem cserélődik." + (f" A minta már tartalmaz {len(mar)} mezőt – azok maradnak."
                                                 if mar else "")).pack(anchor="w", pady=(2, 8))
        racs = ttk.Frame(jobb)
        racs.pack(fill="x")
        self.v, self.db = {}, {}
        kov = SB.KOVETELMENYEK.get(nev, {"kotelezo": [], "ajanlott": []})
        for i, (k, n, _) in enumerate(SB.MEZOK):
            jel = " *" if k in kov["kotelezo"] else (" +" if k in kov["ajanlott"] else "")
            ttk.Label(racs, text=n + jel, style="Fej.TLabel" if jel == " *" else "TLabel").grid(row=i, column=0,
                                                                                                sticky="w", pady=1)
            v = tk.StringVar()
            v.trace_add("write", lambda *_: self._szamol())
            ttk.Entry(racs, textvariable=v, width=34).grid(row=i, column=1, padx=6, pady=1)
            d = ttk.Label(racs, text="", style="Muted.TLabel", width=8)
            d.grid(row=i, column=2, sticky="w")
            self.v[k], self.db[k] = v, d
        ttk.Label(jobb, text="* kötelező   + ajánlott", style="Muted.TLabel").pack(anchor="w", pady=(4, 0))
        self.koord = ttk.Label(jobb, style="Muted.TLabel", wraplength=380, justify="left")
        self.koord.pack(anchor="w", pady=(8, 0))
        if nev == "koordináta_jegyzék":
            n = SB.koordinata_sorok(forras)
            self.koord.config(text=f"Koordinátatábla: {n} adatsor található (első cella egész szám)." if n else
                              "Figyelem: nem találtam koordinátatáblát. A táblázat egyik sorának első cellájába írj egy "
                              "egész számot (pontszám), a program azt a sort ismétli.")
        g = ttk.Frame(jobb)
        g.pack(fill="x", pady=(12, 0))
        ttk.Button(g, text="Mentés saját sablonként", style="Accent.TButton", command=self.ment).pack(side="left")
        ttk.Button(g, text="Mégse", command=self.destroy).pack(side="left", padx=6)
        self.eredmeny = None
        self.grab_set()
        self.wait_window()

    def _szamol(self):
        for k, v in self.v.items():
            s = v.get().strip()
            n = self.szoveg.count(s) if s else 0
            self.db[k].config(text=(f"{n}×" if n else "nincs!") if s else "")

    def ment(self):
        ertekek = {k: v.get() for k, v in self.v.items() if v.get().strip()}
        try:
            db = SB.docx_jelol(self.forras, self.cel, ertekek)
        except Exception as e:
            messagebox.showerror("Sablon", f"Nem sikerült: {e}", parent=self)
            return
        self.eredmeny = db
        nincs = [SB.MEZONEV[k] for k, n in db.items() if not n]
        messagebox.showinfo("Sablon", f"Mentve: {self.cel}\n\n" +
                            "\n".join(f"{SB.MEZONEV[k]}: {n}×" for k, n in db.items() if n) +
                            (f"\n\nNem található a mintában: {', '.join(nincs)}" if nincs else ""), parent=self)
        self.destroy()


class BeallitasLap(ttk.Frame):
    def __init__(self, szulo, app, sablon_mappa):
        super().__init__(szulo)
        self.app = app
        self.sablon = Path(sablon_mappa)
        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="both", expand=True)
        self.ai = AI.AiLap(self.nb, app)
        self.nb.add(self.ai, text="AI-kapcsolatok")
        self.nb.add(self._modulok_lap(), text="Modulok")
        self.nb.add(self._ceg_lap(), text="Cégadatok")
        self.nb.add(self._sablon_lap(), text="Sablonok")
        self.nb.add(self._nevjegy_lap(), text="Névjegy")

    # ------------------------------------------------------------------ modulok
    def _modulok_lap(self):
        f = ttk.Frame(self.nb, padding=(4, 12))
        k = ttk.LabelFrame(f, text="Bekapcsolt modulok", padding=12, style="Card.TLabelframe")
        k.pack(fill="x")
        ttk.Label(k, style="CardMuted.TLabel", wraplength=760,
                  text="A kikapcsolt modul füle eltűnik a menüből. A program egységes, így bármelyik modul később "
                       "újratelepítés nélkül visszakapcsolható. A változás azonnal érvényes.").pack(anchor="w",
                                                                                                    pady=(0, 8))
        be = set(MOD.betolt())
        self.mod_v = {}
        for kulcs, _, nev, leiras in MOD.MODULOK:
            v = tk.BooleanVar(value=kulcs in be)
            self.mod_v[kulcs] = v
            sor = ttk.Frame(k, style="Card.TFrame")
            sor.pack(fill="x", pady=2)
            ttk.Checkbutton(sor, text=nev, variable=v, width=28).pack(side="left")
            ttk.Label(sor, text=leiras, style="CardMuted.TLabel").pack(side="left")
        g = ttk.Frame(k, style="Card.TFrame")
        g.pack(fill="x", pady=(10, 0))
        ttk.Button(g, text="Alkalmaz", style="Accent.TButton", command=self.modulok_alkalmaz).pack(side="left")
        ttk.Button(g, text="Mind", command=lambda: [v.set(True) for v in self.mod_v.values()]).pack(side="left", padx=6)
        self.mod_info = ttk.Label(k, style="CardMuted.TLabel", text=f"Tárolás: {MOD.fajl()}")
        self.mod_info.pack(anchor="w", pady=(8, 0))
        return f

    def modulok_alkalmaz(self, csendes=False):
        kert = [k for k, v in self.mod_v.items() if v.get()]
        try:
            be = MOD.ment(kert)
        except (ValueError, OSError) as e:
            if not csendes:
                messagebox.showwarning("Modulok", str(e), parent=self)
            return None
        self.app.folap.elrejt(MOD.rejtett_sorszamok(be))
        self.mod_info.config(text=f"Mentve: {len(be)} modul bekapcsolva · {MOD.fajl()}")
        return be

    # ------------------------------------------------------------------ cégadatok
    def ceg_fajl(self):
        return self.sablon / "ceg.json"

    def _ceg_lap(self):
        f = ttk.Frame(self.nb, padding=(4, 12))
        k = ttk.LabelFrame(f, text="A cég és a közreműködők adatai (a bemérési iratok helyőrzőibe kerülnek)",
                           padding=12, style="Card.TLabelframe")
        k.pack(fill="x")
        k.columnconfigure(1, weight=1)
        adat = {}
        try:
            adat = json.loads(self.ceg_fajl().read_text(encoding="utf-8-sig"))
        except (OSError, ValueError):
            pass
        self.ceg_v = {}
        for n, (kulcs, felirat, sugo) in enumerate(CEG_MEZOK):
            ttk.Label(k, text=felirat).grid(row=n, column=0, sticky="w", pady=2)
            v = tk.StringVar(value=str(adat.get(kulcs) or ""))
            self.ceg_v[kulcs] = v
            ttk.Entry(k, textvariable=v).grid(row=n, column=1, sticky="we", padx=8, pady=2)
            ttk.Label(k, text=sugo, style="CardMuted.TLabel").grid(row=n, column=2, sticky="w")
        self._ceg_tobbi = {k: v for k, v in adat.items() if k not in self.ceg_v}
        g = ttk.Frame(k, style="Card.TFrame")
        g.grid(row=len(CEG_MEZOK), column=0, columnspan=3, sticky="w", pady=(10, 0))
        ttk.Button(g, text="Mentés", style="Accent.TButton", command=self.ceg_ment).pack(side="left")
        ttk.Button(g, text="Aláírásképek mappája", command=self._kepek_mappa).pack(side="left", padx=6)
        self.ceg_info = ttk.Label(k, style="CardMuted.TLabel", wraplength=760,
                                  text=f"Tárolás: {self.ceg_fajl()} · Aláírás- és bélyegzőkép: "
                                       f"{self.sablon / 'kepek'}\\<sablon>_<kép>.png")
        self.ceg_info.grid(row=len(CEG_MEZOK) + 1, column=0, columnspan=3, sticky="w", pady=(8, 0))
        return f

    def ceg_ment(self):
        adat = dict(self._ceg_tobbi)
        adat.update({k: v.get().strip() for k, v in self.ceg_v.items()})
        try:
            self.sablon.mkdir(parents=True, exist_ok=True)
            self.ceg_fajl().write_text(json.dumps(adat, ensure_ascii=False, indent=2), encoding="utf-8")
        except OSError as e:
            messagebox.showerror("Cégadatok", f"Nem menthető: {e}", parent=self)
            return False
        self.ceg_info.config(text=f"Mentve: {self.ceg_fajl()}")
        return True

    def _kepek_mappa(self):
        m = self.sablon / "kepek"
        m.mkdir(parents=True, exist_ok=True)
        if os.name == "nt":
            os.startfile(m)

    # ------------------------------------------------------------------ sablonok
    def adatmappa(self):
        return Path(getattr(self.app, "adatmappa", MOD.program_mappa()))

    def _sablon_lap(self):
        f = ttk.Frame(self.nb, padding=(4, 12))
        k = ttk.LabelFrame(f, text="Dokumentum- és rajzsablonok", padding=12, style="Card.TLabelframe")
        k.pack(fill="x")
        ttk.Label(k, style="CardMuted.TLabel", wraplength=820, justify="left",
                  text="Töltsd fel a saját mintádat – azt az iratot vagy rajzot, amilyen eredményt szeretnél. Word-iratnál "
                       "megadod, milyen szövegek szerepelnek benne (pl. a település, a munkaszám, a cégnév), és a program "
                       "ezeket mezőkre cseréli; rajznál a rétegek, blokkok, stílusok és a papírtér maradnak meg. Saját "
                       "sablon nélkül a program semleges alapsablonjai készülnek.").pack(anchor="w", pady=(0, 10))
        self.sab_tabla = ttk.Treeview(k, columns=("nev", "forras", "info"), show="headings", height=5, selectmode="browse")
        for c, cim, w in (("nev", "Sablon", 200), ("forras", "Használt", 110), ("info", "Részletek", 520)):
            self.sab_tabla.heading(c, text=cim)
            self.sab_tabla.column(c, width=w, anchor="w", stretch=c == "info")
        self.sab_tabla.pack(fill="x")
        g = ttk.Frame(k, style="Card.TFrame")
        g.pack(fill="x", pady=(10, 0))
        ttk.Button(g, text="Saját minta feltöltése…", style="Accent.TButton", command=self.sablon_feltolt).pack(side="left")
        ttk.Button(g, text="Megnyitás", command=self.sablon_megnyit).pack(side="left", padx=6)
        ttk.Button(g, text="Alapsablon mentése…", command=self.sablon_alap_ment).pack(side="left")
        ttk.Button(g, text="Vissza az alapsablonra", command=self.sablon_alapra).pack(side="left", padx=6)
        ttk.Button(g, text="Mezők listája", command=self.mezok_listaja).pack(side="right")
        self.sab_info = ttk.Label(k, style="CardMuted.TLabel", text=f"Saját sablonok: {SB.sajat_mappa(self.adatmappa())}")
        self.sab_info.pack(anchor="w", pady=(8, 0))
        kv = ttk.LabelFrame(f, text="A kiválasztott sablon követelményei és ellenőrzése", padding=12,
                            style="Card.TLabelframe")
        kv.pack(fill="both", expand=True, pady=(10, 0))
        self.kov_t = TM.regisztral(tk.Text(kv, height=12, wrap="word", relief="flat", padx=8, pady=6,
                                           highlightthickness=1, font=TM.BETU["alap"]), "szoveg")
        self.kov_t.pack(fill="both", expand=True)
        for tag, szerep in (("hiba", "hiba"), ("figyelmeztetes", "figyelem"), ("ok", "ok")):
            self.kov_t.tag_configure(tag, foreground=TM.SZ[szerep])
        self.kov_t.tag_configure("cim", font=TM.BETU["felkover"])
        self.sab_tabla.bind("<<TreeviewSelect>>", lambda e: self.kovetelmeny_mutat(), add="+")
        self.sablon_frissit()
        self.kovetelmeny_mutat()
        return f

    def sablon_frissit(self):
        t = self.sab_tabla
        sel = t.selection()
        t.delete(*t.get_children())
        for nev in SB.DOCX + [SB.DXF]:
            ut, honnan = SB.valaszt(nev, self.adatmappa(), self.sablon)
            info = ""
            try:
                if honnan and nev == SB.DXF:
                    hiany = [b for b, _, van, _ in SB.dxf_blokkok(ut) if not van]
                    info = "minden jelkulcs megvan" if not hiany else "hiányzó blokk: " + ", ".join(hiany)
                elif honnan:
                    mezok = SB.docx_mezok(ut)
                    ism = sorted(m for m in mezok if m not in SB.MEZONEV)
                    info = f"{len(mezok)} mező" + (f" · ismeretlen: {', '.join(ism)}" if ism else "")
                    if nev == "koordináta_jegyzék":
                        info += f" · koordinátasor: {'van' if SB.koordinata_sorok(ut) else 'NINCS'}"
                else:
                    info = "az első használatkor elkészül"
            except Exception as e:                   # sérült fájl: jelezzük, de a lap ne álljon le
                info = f"nem olvasható: {e}"
            t.insert("", "end", iid=nev, values=(SB.NEVEK[nev], {"sajat": "saját", "alap": "alap"}.get(honnan, "alap"),
                                                 info))
        t.selection_set(sel if sel else SB.DOCX[0])

    def kovetelmeny_mutat(self):
        """A kiválasztott sablon követelményei, és az, hogy a használt (saját vagy alap) sablon megfelel-e."""
        nev = self._kivalasztott()
        if not nev or not hasattr(self, "kov_t"):
            return
        ut, honnan = SB.valaszt(nev, self.adatmappa(), self.sablon)
        t = self.kov_t
        t.configure(state="normal")
        t.delete("1.0", "end")
        t.insert("end", f"{SB.NEVEK[nev]}\n", "cim")
        t.insert("end", SB.kovetelmeny_szoveg(nev) + "\n\n")
        if honnan:
            t.insert("end", f"Ellenőrzés ({'saját' if honnan == 'sajat' else 'alap'} sablon):\n", "cim")
            for szint, uz in SB.ellenoriz(nev, ut):
                t.insert("end", ("✓ " if szint == "ok" else "✗ " if szint == "hiba" else "! ") + uz + "\n", szint)
        else:
            t.insert("end", "Még nincs sablon: az alapsablon az első használatkor elkészül.\n", "figyelmeztetes")
        t.configure(state="disabled")

    def _kivalasztott(self):
        s = self.sab_tabla.selection()
        return s[0] if s else None

    def sablon_feltolt(self, ut=None, ertekek=None):
        """Saját minta feltöltése a kijelölt sablon helyére. ertekek: a mezőjelölés előre megadott értékei
        (a tesztek és a parancssor számára; ilyenkor nincs párbeszédablak)."""
        from tkinter import filedialog
        nev = self._kivalasztott()
        if not nev:
            return None
        dxf = nev == SB.DXF
        ut = ut or filedialog.askopenfilename(parent=self, title=f"Saját minta: {SB.NEVEK[nev]}",
                                              filetypes=[("DXF-rajz", "*.dxf")] if dxf else [("Word-irat", "*.docx")])
        if not ut:
            return None
        cel = SB.sajat_mappa(self.adatmappa()) / SB.fajlnev(nev)
        if not dxf:
            if not ut.lower().endswith(".docx"):
                messagebox.showwarning("Sablon", "Word-sablonként .docx fájl kell (a régi .doc formátumot előbb "
                                       "mentsd .docx-ként).", parent=self)
                return None
        elif not ut.lower().endswith(".dxf"):
            messagebox.showwarning("Sablon", "Rajzsablonként DXF fájl kell (a DWG-t előbb a CAD-programban mentsd "
                                   "DXF-ként).", parent=self)
            return None
        if dxf:
            try:
                r = SB.dxf_sablonna(ut, cel)
            except Exception as e:
                messagebox.showerror("Rajzsablon", f"A rajz nem dolgozható fel:\n{e}", parent=self)
                return None
            if ertekek is None:
                messagebox.showinfo("Rajzsablon", f"Saját rajzsablon mentve.\n\nTörölt rajzi elem: {r['torolt']}\n"
                                    f"Saját jelkulcs: {', '.join(r['sajat_blokk']) or '–'}\n"
                                    f"Alapjelkulccsal pótolva: {', '.join(r['potolt']) or '–'}", parent=self)
        elif ertekek is not None:
            r = SB.docx_jelol(ut, cel, ertekek)
        else:
            r = MezoJelolo(self, nev, ut, cel).eredmeny
        self.sablon_frissit()
        self.kovetelmeny_mutat()
        if ertekek is None and nev != SB.DXF and cel.exists():
            hibak = [u for s, u in SB.ellenoriz(nev, cel) if s == "hiba"]
            if hibak:
                messagebox.showwarning("Sablon", "A sablon mentve, de nem felel meg mindenben:\n\n– " + "\n– ".join(hibak),
                                       parent=self)
        return r

    def sablon_megnyit(self):
        nev = self._kivalasztott()
        if nev:
            ut, honnan = SB.valaszt(nev, self.adatmappa(), self.sablon)
            if not honnan:
                SB.alapsablonok_keszit(self.sablon)
            if os.name == "nt" and ut.exists():
                os.startfile(ut)

    def sablon_alap_ment(self):
        from tkinter import filedialog
        nev = self._kivalasztott()
        if not nev:
            return
        ut = filedialog.asksaveasfilename(parent=self, title="Alapsablon mentése (kiindulásnak)",
                                          initialfile=SB.fajlnev(nev), defaultextension=Path(SB.fajlnev(nev)).suffix)
        if ut:
            if nev == SB.DXF:
                SB.alap_dxf(ut)
            else:
                SB.alap_docx(nev, ut)

    def sablon_alapra(self):
        nev = self._kivalasztott()
        if nev and SB.sajat_torol(nev, self.adatmappa()):
            self.sablon_frissit()
            self.kovetelmeny_mutat()

    def mezok_listaja(self):
        w = tk.Toplevel(self)
        w.title("Sablonmezők")
        t = tk.Text(w, width=72, height=30, font=("Consolas", 10))
        t.pack(fill="both", expand=True)
        t.insert("1.0", "A Word-sablonba írható mezők (pontosan így, kapcsos zárójelekkel):\n\n" +
                 "\n".join(("{{" + k + "}}").ljust(26) + n for k, n, _ in SB.MEZOK) +
                 "\n\nKoordinátatábla: a táblázat egyik sorának első cellájába írj egy egész számot (pl. 1);\n"
                 "a program ezt a sort ismétli a pontokkal (pontszám, Y, X, M, jelleg).\n\n"
                 "Rajzsablon: a bemérési rajz ezeket a blokkokat használja (ha a saját rajzodban azonos néven\n"
                 "megvannak, a tieid kerülnek a rajzra; a hiányzókat a program pótolja):\n\n" +
                 "\n".join(n.ljust(24) + le + (f"  [attribútumok: {', '.join(a)}]" if a else "")
                           for n, le, a in SB.BLOKKOK))
        t.configure(state="disabled")

    # ------------------------------------------------------------------ névjegy
    def _nevjegy_lap(self):
        f = ttk.Frame(self.nb, padding=(4, 12))
        k = ttk.LabelFrame(f, text="Névjegy", padding=12, style="Card.TLabelframe")
        k.pack(fill="x")
        prog = MOD.program_mappa()
        for s, st in ((f"{MOD.NEV}  {MOD.VERZIO}", "CardFej.TLabel"),
                      ("© 2026 Csóka Dávid · Licenc: EUPL-1.2 (európai uniós nyílt forráskódú licenc)", None),
                      (f"Program mappája: {prog}", "CardMuted.TLabel"),
                      (f"Adatmappa: {getattr(self.app, 'adatmappa', prog)}", "CardMuted.TLabel")):
            ttk.Label(k, text=s, **({"style": st} if st else {})).pack(anchor="w", pady=1)
        g = ttk.Frame(k, style="Card.TFrame")
        g.pack(fill="x", pady=(10, 0))
        for nev in ("LICENSE.hu.txt", "HARMADIK_FELEK.md", "README.md"):
            ut = prog / nev
            if ut.exists():
                ttk.Button(g, text=nev, command=lambda u=ut: os.startfile(u)).pack(side="left", padx=(0, 6))
        ttk.Button(g, text="Visszajelzés, hibajelentés…",
                   command=lambda: __import__("visszajelzes").ablak(self, self.app)).pack(side="left", padx=(0, 6))
        ttk.Button(g, text="Súgó (használati útmutató)", command=lambda: __import__("sugo").megnyit(self)).pack(
            side="left", padx=(0, 6))
        ttk.Label(k, text=f"Támogatás: {MOD.TAMOGATAS_EMAIL}", style="CardMuted.TLabel").pack(anchor="w", pady=(8, 0))
        fr = ttk.Frame(k, style="Card.TFrame")
        fr.pack(fill="x", pady=(10, 0))
        ttk.Button(fr, text="Frissítések keresése", command=self.frissites_keres).pack(side="left")
        all_ = getattr(self.app, "allapot", {}).setdefault("frissites", {"auto": True})
        self.friss_auto = tk.BooleanVar(value=all_.get("auto", True))

        def auto_ment():
            all_["auto"] = bool(self.friss_auto.get())
            if hasattr(self.app, "_ment"):
                self.app._ment()
        ttk.Checkbutton(fr, text="Új változat keresése induláskor és futás közben 6 óránként",
                        variable=self.friss_auto, command=auto_ment).pack(side="left", padx=10)
        import frissites as FR_
        self.friss_info = ttk.Label(k, style="CardMuted.TLabel", text=FR_.leiras(all_))
        self.friss_info.pack(anchor="w", pady=(4, 0))
        if getattr(sys, "frozen", False) and (prog / "telepites.json").exists():
            ttk.Button(g, text="Eltávolítás…", command=self._eltavolit).pack(side="right")
        return f

    def frissites_keres(self):
        if not hasattr(self.app, "frissites_keres"):
            return
        self.friss_info.config(text="Keresés…")

        def kesz(r):
            if isinstance(r, Exception):
                self.friss_info.config(text=f"Nem sikerült: {r}")
            elif r is None:
                self.friss_info.config(text=f"A program naprakész ({MOD.VERZIO}).")
            else:
                self.friss_info.config(text=f"Új változat érhető el: {r['verzio']}")
                self.app.frissites_ablak(r)
        self.app.frissites_keres(kezi=True, kesz=kesz)

    def _eltavolit(self):
        """Előbb itt kérdez (Mégse esetén a program nyitva marad), majd a csendes eltávolítás a kilépés után töröl."""

        if not messagebox.askyesno("Eltávolítás", f"Eltávolítja a programot erről a gépről?\n\n{MOD.NEV}",
                                   icon="warning", parent=self):
            return
        tart = messagebox.askyesno("Eltávolítás", "Megtartja a saját adatait (beállítások, cégadatok, aláírásképek, "
                                   "naplók, kulcsok)?\nEgy későbbi telepítés visszaveszi őket.", parent=self)
        subprocess.Popen([sys.executable, "--eltavolitas", "--csendes"] + ([] if tart else ["--adatokkal"]),
                         close_fds=True)
        self.app.after(200, self.app.destroy)
