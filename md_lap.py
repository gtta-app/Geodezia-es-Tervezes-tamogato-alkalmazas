# -*- coding: utf-8 -*-
# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""„Dokumentum → MD” rész (az MD Konvertáló beépítve; motor: md_motor.py – PDF, Word, Excel, PowerPoint, HTML, CSV,
JSON, XML, EPUB, RTF, szöveg; képeken és szkennelt PDF-en a Windows beépített OCR-je).
Plusz: formázott előnézet, szerkeszthető nyers MD és mentése, szó/karakter/token-számláló, összefűzés egy MD-be,
AI-összefoglaló (az AI-beállítások szerint: helyi modell – OpenAI-kompatibilis vagy saját /chat végpontú szerver –, vagy felhős
modell API-kulccsal)."""
import os, queue, re, threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import md_motor as M
import tema as TM

Z = TM.SZ
SZURO = [("Támogatott dokumentumok", " ".join("*" + k for k in M.TAMOGATOTT)), ("Minden fájl", "*.*")]


def statisztika(md):
    szavak = len(re.findall(r"\w+", md))
    return f"{szavak} szó · {len(md)} karakter · kb. {max(1, len(md) // 4)} token"


class MdLap(ttk.Frame):
    def __init__(self, szulo, app=None, adatmappa=None):
        super().__init__(szulo, padding=(0, 0, 0, 12))
        self.app = app
        self.tetelek = []                     # {"ut", "allapot", "md", "ki", "hiba"}
        self.aktiv = None
        self.dolgozik = False
        self._q = queue.Queue()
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

        k = ttk.LabelFrame(bal, text="1. Dokumentumok", padding=10, style="Card.TLabelframe")
        k.pack(fill="both", expand=True)
        sav = ttk.Frame(k, style="Card.TFrame")
        sav.pack(fill="x")
        ttk.Button(sav, text="Fájlok…", command=self.fajlok).pack(side="left")
        ttk.Button(sav, text="Mappa…", command=self.mappa).pack(side="left", padx=6)
        ttk.Button(sav, text="Eltávolít", command=self.eltavolit).pack(side="left")
        ttk.Button(sav, text="Ürít", command=self.urit).pack(side="left", padx=6)
        tf = ttk.Frame(k, style="Card.TFrame")
        tf.pack(fill="both", expand=True, pady=(8, 0))
        self.lista = ttk.Treeview(tf, columns=("nev", "tipus", "allapot"), show="headings", selectmode="browse")
        for c, cim, w in (("nev", "Fájl", 210), ("tipus", "Típus", 90), ("allapot", "Állapot", 110)):
            self.lista.heading(c, text=cim)
            self.lista.column(c, width=w, minwidth=50, stretch=c == "nev")
        sb = ttk.Scrollbar(tf, command=self.lista.yview)
        self.lista.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.lista.pack(fill="both", expand=True)
        self.lista.bind("<<TreeviewSelect>>", lambda e: self._valaszt())
        TM.ujrarajzolo(self._cimkek)()
        ttk.Label(k, text="Támogatott: " + ", ".join(sorted({v for v in M.TAMOGATOTT.values()})),
                  style="CardMuted.TLabel", wraplength=420).pack(fill="x", pady=(6, 0))

        k = ttk.LabelFrame(bal, text="2. Kimenet", padding=10, style="Card.TLabelframe")
        k.pack(fill="x", pady=(12, 0))
        k.columnconfigure(1, weight=1)
        self.cel_mod = tk.StringVar(value="forras")
        ttk.Radiobutton(k, text="Az eredeti fájl mellé", variable=self.cel_mod, value="forras").grid(row=0, column=0,
                                                                                                   columnspan=3, sticky="w")
        ttk.Radiobutton(k, text="Ebbe a mappába:", variable=self.cel_mod, value="mappa").grid(row=1, column=0, sticky="w")
        self.cel = tk.StringVar()
        ttk.Entry(k, textvariable=self.cel).grid(row=1, column=1, sticky="we", padx=6)
        ttk.Button(k, text="…", width=3, padding=(4, 4), command=self._cel_valaszt).grid(row=1, column=2)
        self.egybe = tk.BooleanVar(value=False)
        ttk.Checkbutton(k, text="Az összes dokumentum egyetlen MD-fájlba is (osszefuzott.md)",
                        variable=self.egybe).grid(row=2, column=0, columnspan=3, sticky="w", pady=(8, 0))
        gs = ttk.Frame(k, style="Card.TFrame")
        gs.grid(row=3, column=0, columnspan=3, sticky="we", pady=(10, 0))
        self.g_konv = ttk.Button(gs, text="Konvertálás", style="Accent.TButton", command=self.konvertal)
        self.g_konv.pack(side="left")
        ttk.Button(gs, text="Kimeneti mappa", command=self.mappa_nyit).pack(side="left", padx=6)
        self.allapot = tk.StringVar(value="Adj hozzá dokumentumokat.")
        self.allapot_c = ttk.Label(k, textvariable=self.allapot, style="CardMuted.TLabel", wraplength=420)
        self.allapot_c.grid(row=4, column=0, columnspan=3, sticky="we", pady=(8, 0))

        k = ttk.LabelFrame(jobb, text="Eredmény", padding=10, style="Card.TLabelframe")
        k.pack(fill="both", expand=True, padx=(12, 0))
        gs = ttk.Frame(k, style="Card.TFrame")
        gs.pack(fill="x")
        ttk.Button(gs, text="Másolás", command=self.masol).pack(side="left")
        ttk.Button(gs, text="Mentés másként…", command=self.ment).pack(side="left", padx=6)
        ttk.Button(gs, text="AI-összefoglaló", command=self.osszefoglal).pack(side="left")
        self.stat = ttk.Label(gs, style="CardMuted.TLabel")
        self.stat.pack(side="right")
        self.fulek = ttk.Notebook(k)
        self.fulek.pack(fill="both", expand=True, pady=(8, 0))
        self.elo = self._szoveg(self.fulek, "Előnézet", TM.BETU["alap"], "word")
        self.nyers = self._szoveg(self.fulek, "Markdown (szerkeszthető)", ("Consolas", 10), "none")
        self.nyers.bind("<<Modified>>", self._nyers_valt)
        self.ai = self._szoveg(self.fulek, "AI-összefoglaló", TM.BETU["alap"], "word")
        self._cimkek()                        # az előnézet stílusai (címsor, félkövér, táblázat, kód) már induláskor
        self._elonezet("")

    def _szoveg(self, nb, cim, betu, wrap):
        f = ttk.Frame(nb, style="Card.TFrame")
        nb.add(f, text=cim)
        t = TM.regisztral(tk.Text(f, wrap=wrap, font=betu, relief="flat", padx=14, pady=12, highlightthickness=1,
                                  undo=True), "szoveg")
        sb = ttk.Scrollbar(f, command=t.yview)
        t.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        if wrap == "none":
            sx = ttk.Scrollbar(f, orient="horizontal", command=t.xview)
            t.configure(xscrollcommand=sx.set)
            sx.pack(side="bottom", fill="x")
        t.pack(fill="both", expand=True)
        return t

    def _cimkek(self):
        self.lista.tag_configure("ok", foreground=Z["ok"])
        self.lista.tag_configure("hiba", foreground=Z["hiba"])
        if hasattr(self, "elo"):
            a = TM.BETU["alap"][0]
            e = self.elo
            e.tag_configure("h1", font=(TM.BETU["cim"][0], 16), spacing1=10, spacing3=6)
            e.tag_configure("h2", font=(TM.BETU["cim"][0], 13), spacing1=10, spacing3=4)
            e.tag_configure("h3", font=(TM.BETU["felkover"][0], 11), spacing1=8, spacing3=2)
            e.tag_configure("b", font=(TM.BETU["felkover"][0], 10))
            e.tag_configure("i", font=(a, 10, "italic"))
            e.tag_configure("kod", font=("Consolas", 10), background=Z["kartya2"])
            e.tag_configure("tabla", font=("Consolas", 9), background=Z["kartya2"])
            e.tag_configure("idezet", foreground=Z["halvany"], lmargin1=TM.P(16), lmargin2=TM.P(16))
            e.tag_configure("lista", lmargin1=TM.P(12), lmargin2=TM.P(26))
            e.tag_configure("vonal", foreground=Z["keret"])
            e.tag_configure("hiba", foreground=Z["hiba"])

    # ------------------------------------------------------------------ lista
    def _hozzaad(self, utak):
        for u in utak:
            u = os.path.normpath(u)
            if any(t["ut"] == u for t in self.tetelek):
                continue
            ok = os.path.splitext(u)[1].lower() in M.TAMOGATOTT
            self.tetelek.append({"ut": u, "allapot": "vár" if ok else "nem támogatott", "md": None, "ki": None})
        self._lista()

    def fajlok(self):
        self._hozzaad(filedialog.askopenfilenames(parent=self, title="Dokumentumok", filetypes=SZURO))

    def mappa(self):
        d = filedialog.askdirectory(parent=self, title="Dokumentumok mappája")
        if d:
            self._hozzaad(os.path.join(d, f) for f in sorted(os.listdir(d))
                          if os.path.splitext(f)[1].lower() in M.TAMOGATOTT and os.path.isfile(os.path.join(d, f)))

    def eltavolit(self):
        for s in self.lista.selection():
            del self.tetelek[int(s)]
        self._lista()

    def urit(self):
        self.tetelek.clear()
        self._lista()
        self._elonezet("")

    def _lista(self):
        self.lista.delete(*self.lista.get_children())
        for i, t in enumerate(self.tetelek):
            kit = os.path.splitext(t["ut"])[1].lower()
            cimke = ("ok",) if t["allapot"] == "kész" else ("hiba",) if t["allapot"] in ("hiba", "nem támogatott") else ()
            self.lista.insert("", "end", iid=str(i), tags=cimke,
                              values=(os.path.basename(t["ut"]), M.TAMOGATOTT.get(kit, kit), t["allapot"]))
        if self.tetelek and not self.dolgozik:
            self.allapot.set(f"{len(self.tetelek)} dokumentum a listán.")

    def _cel_valaszt(self):
        d = filedialog.askdirectory(parent=self, title="Kimeneti mappa")
        if d:
            self.cel.set(os.path.normpath(d))
            self.cel_mod.set("mappa")

    # ------------------------------------------------------------------ konvertálás
    def konvertal(self):
        varo = [t for t in self.tetelek if t["allapot"] in ("vár", "hiba")] or \
               [t for t in self.tetelek if t["allapot"] != "nem támogatott"]
        if not varo or self.dolgozik:
            if not varo:
                messagebox.showinfo("Dokumentum → MD", "Előbb adj hozzá támogatott dokumentumot.", parent=self)
            return
        mappa = self.cel.get().strip() if self.cel_mod.get() == "mappa" else None
        if self.cel_mod.get() == "mappa" and not mappa:
            messagebox.showinfo("Dokumentum → MD", "Válaszd ki a kimeneti mappát.", parent=self)
            return
        self.dolgozik = True
        self.g_konv.state(["disabled"])
        egybe = self.egybe.get()

        def munka():
            for n, t in enumerate(varo, 1):
                t["allapot"] = "fut…"              # az állapotot a munkaszál írja – a fő szál csak kirajzol
                self._q.put(lambda t=t, n=n: (self._lista(),
                                              self.allapot.set(f"Konvertálás {n}/{len(varo)}: {os.path.basename(t['ut'])}")))
                try:
                    md = M.konvertal(t["ut"])
                    ki = os.path.join(mappa or os.path.dirname(t["ut"]), os.path.splitext(os.path.basename(t["ut"]))[0] + ".md")
                    os.makedirs(os.path.dirname(ki), exist_ok=True)
                    with open(ki, "w", encoding="utf-8") as f:
                        f.write(md)
                    t.update(allapot="kész", md=md, ki=ki, hiba=None)
                except Exception as e:
                    t.update(allapot="hiba", md=None, hiba=str(e) or type(e).__name__)
            ossz = None
            if egybe:
                kesz = [t for t in self.tetelek if t.get("md")]
                if kesz:
                    ossz = os.path.join(mappa or os.path.dirname(kesz[0]["ut"]), "osszefuzott.md")
                    with open(ossz, "w", encoding="utf-8") as f:
                        f.write("\n\n---\n\n".join(f"# {os.path.basename(t['ut'])}\n\n{t['md'].strip()}" for t in kesz) + "\n")
            self._q.put(lambda: kesz_(ossz))

        def kesz_(ossz):
            self.dolgozik = False
            self.g_konv.state(["!disabled"])
            self._lista()
            jo = [t for t in varo if t["allapot"] == "kész"]
            self.allapot.set(f"Kész: {len(jo)}/{len(varo)} dokumentum." + (f" Összefűzve: {ossz}" if ossz else "")
                             + ("" if len(jo) == len(varo) else " A hibás tétel kijelölésekor látszik az ok."))
            self.allapot_c.config(style="Ok.TLabel" if len(jo) == len(varo) else "Hiba.TLabel")
            if jo:
                self.lista.selection_set(str(self.tetelek.index(jo[0])))
        self.allapot_c.config(style="CardMuted.TLabel")
        threading.Thread(target=munka, daemon=True).start()

    # ------------------------------------------------------------------ eredmény
    def _valaszt(self):
        s = self.lista.selection()
        if not s:
            return
        self.aktiv = self.tetelek[int(s[0])]
        t = self.aktiv
        if t.get("md") is not None:
            self._elonezet(t["md"])
        elif t["allapot"] == "hiba":
            self._elonezet("", f"Nem sikerült: {t.get('hiba')}")
        else:
            self._elonezet("", "Még nincs konvertálva – indítsd a „Konvertálás” gombbal.")

    def _elonezet(self, md, uzenet=None):
        self.nyers.delete("1.0", "end")
        self.nyers.insert("1.0", md)
        self.nyers.edit_modified(False)
        self.nyers.edit_reset()
        self._rajzol(md, uzenet)

    def _nyers_valt(self, _=None):
        if not self.nyers.edit_modified():
            return
        self.nyers.edit_modified(False)
        md = self.nyers.get("1.0", "end-1c")
        if self.aktiv is not None and self.aktiv.get("md") is not None:
            self.aktiv["md"] = md
        self._rajzol(md)

    def _rajzol(self, md, uzenet=None):
        e = self.elo
        e.configure(state="normal")
        e.delete("1.0", "end")
        if uzenet:
            e.insert("end", uzenet, ("hiba",))
        elif not md:
            e.insert("end", "Válassz ki egy konvertált dokumentumot a bal oldali listában.", ("vonal",))
        kodban = False
        for sor in md.splitlines():
            if sor.strip().startswith("```"):
                kodban = not kodban
                continue
            if kodban:
                e.insert("end", sor + "\n", ("kod",))
                continue
            m = re.match(r"^(#{1,6})\s+(.*)", sor)
            if m:
                e.insert("end", re.sub(r"\*\*|__|`", "", m.group(2)).strip() + "\n", ("h%d" % min(len(m.group(1)), 3),))
            elif sor.lstrip().startswith("|"):
                if re.fullmatch(r"\s*\|?[\s:\-|]+\|?\s*", sor):
                    continue
                e.insert("end", sor.strip() + "\n", ("tabla",))
            elif sor.startswith(">"):
                self._inline(sor.lstrip("> "), ("idezet",))
            elif re.match(r"^\s*([-*+]|\d+[.)])\s+", sor):
                self._inline(re.sub(r"^\s*[-*+]\s+", "•  ", sor), ("lista",))
            elif re.fullmatch(r"\s*(-{3,}|\*{3,}|_{3,})\s*", sor):
                e.insert("end", "─" * 40 + "\n", ("vonal",))
            else:
                self._inline(sor, ())
        e.configure(state="disabled")
        self.stat.config(text=statisztika(md) if md else "")

    def _inline(self, sor, alap):
        """**félkövér**, *dőlt*, `kód` – egyszerű sorbeli formázás."""
        for darab in re.split(r"(\*\*[^*]+\*\*|`[^`]+`|\*[^*\s][^*]*\*)", sor):
            if not darab:
                continue
            if darab.startswith("**") and darab.endswith("**"):
                self.elo.insert("end", darab[2:-2], alap + ("b",))
            elif darab.startswith("`") and darab.endswith("`"):
                self.elo.insert("end", darab[1:-1], alap + ("kod",))
            elif darab.startswith("*") and darab.endswith("*") and len(darab) > 2:
                self.elo.insert("end", darab[1:-1], alap + ("i",))
            else:
                self.elo.insert("end", darab, alap)
        self.elo.insert("end", "\n", alap)

    def masol(self):
        md = self.nyers.get("1.0", "end-1c")
        if md:
            self.clipboard_clear()
            self.clipboard_append(md)
            self.allapot.set("A Markdown a vágólapra másolva.")

    def ment(self):
        md = self.nyers.get("1.0", "end-1c")
        if not md:
            return
        alap = os.path.splitext(os.path.basename(self.aktiv["ut"]))[0] if self.aktiv else "dokumentum"
        f = filedialog.asksaveasfilename(parent=self, defaultextension=".md", initialfile=alap + ".md",
                                         filetypes=[("Markdown", "*.md"), ("Szöveg", "*.txt")])
        if f:
            with open(f, "w", encoding="utf-8") as g:
                g.write(md)
            self.allapot.set(f"Mentve: {f}")

    def mappa_nyit(self):
        d = self.cel.get().strip() if self.cel_mod.get() == "mappa" else \
            (os.path.dirname(self.aktiv["ut"]) if self.aktiv else "")
        if d and os.path.isdir(d):
            os.startfile(d)

    def osszefoglal(self):
        import ai_beallitas as AI
        md = self.nyers.get("1.0", "end-1c").strip()
        if not md:
            messagebox.showinfo("AI-összefoglaló", "Előbb válassz ki egy konvertált dokumentumot.", parent=self)
            return
        self.fulek.select(2)
        self.ai.delete("1.0", "end")
        self.ai.insert("end", "Az összefoglaló készül…")
        szoveg = md[:60000]

        def munka():
            try:
                v, forras = AI.kerdez("Magyar nyelvű, tömör, tárgyszerű összefoglalót írsz műszaki dokumentumokról. "
                                      "Pontokba szedve: a dokumentum célja, a fő adatok (számok, helyek, határidők), "
                                      "a teendők. Csak a dokumentumban szereplő tényeket írd le.",
                                      "Foglald össze ezt a dokumentumot:\n\n" + szoveg, 1500, hosszu=True)
                kesz = f"[{forras}]" + (" – a dokumentum csak az első 60 000 karakteréig" if len(md) > 60000 else "") \
                       + "\n\n" + v.strip()
            except Exception as e:
                kesz = f"Nem sikerült: {e}"
            self._q.put(lambda: (self.ai.delete("1.0", "end"), self.ai.insert("end", kesz)))
        threading.Thread(target=munka, daemon=True).start()
