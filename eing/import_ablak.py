# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Az import-összesítő ablak: rétegenkénti darabszámok és a beolvasott adat hibái táblázatban, szűrővel; a kijelölt
tétel a térképen megmutatható, a lista másolható és CSV-be menthető."""
import csv
import tkinter as tk
from tkinter import filedialog, ttk

import tema as TM

OSZLOPOK = (("fajta", "Típus", 190), ("reteg", "Réteg", 100), ("objektum", "Objektum", 150), ("pontszam", "Pontszám", 75),
            ("geobj_id", "GEOBJ_ID", 125), ("y", "Y", 90), ("x", "X", 90), ("megjegyzes", "Probléma", 380),
            ("megoldas", "Megoldás", 420))
MIND = "Minden tétel"


class ImportAblak(tk.Toplevel):
    def __init__(self, szulo, jelentes, mutat=None, cim="Import-összesítő", extra=""):
        super().__init__(szulo)
        self.title(cim)
        self.transient(szulo.winfo_toplevel())
        TM.cimsor(self, TM.sotet_e)
        self.configure(bg=TM.SZ["hatter"])
        self.j, self.mutat = jelentes, mutat
        f = ttk.Frame(self, padding=TM.P(12))
        f.pack(fill="both", expand=True)
        szoveg = jelentes["osszegzes"] + (("\n" + extra) if extra else "")
        ttk.Label(f, text=szoveg, wraplength=TM.P(900), justify="left").pack(anchor="w")
        nb = ttk.Notebook(f)
        nb.pack(fill="both", expand=True, pady=(TM.P(8), 0))
        # rétegek
        r = ttk.Frame(nb)
        nb.add(r, text="Rétegek")
        tv = ttk.Treeview(r, columns=("reteg", "tipus", "db"), show="headings", height=12)
        for c, t, w in (("reteg", "Réteg", 330), ("tipus", "Objektum", 250), ("db", "Darab", 80)):
            tv.heading(c, text=t)
            tv.column(c, width=TM.P(w), anchor="e" if c == "db" else "w")
        for sor in jelentes["retegek"]:
            tv.insert("", "end", values=sor)
        tv.pack(fill="both", expand=True)
        # hibák
        h = ttk.Frame(nb)
        n = len(jelentes["tetelek"])
        nb.add(h, text=f"Hibák, figyelmeztetések ({n})")
        sor = ttk.Frame(h)
        sor.pack(fill="x", pady=(TM.P(6), TM.P(6)))
        ttk.Label(sor, text="Tételek:").pack(side="left")
        fajtak = [MIND] + [f"{k} ({v})" for k, v in jelentes["stat"].most_common()]
        self.szuro = tk.StringVar(value=MIND)
        cb = ttk.Combobox(sor, textvariable=self.szuro, values=fajtak, state="readonly", width=48)
        cb.pack(side="left", padx=TM.P(6))
        cb.bind("<<ComboboxSelected>>", lambda e: self._tolt())
        ttk.Button(sor, text="Kijelölés a térképen", command=self._mutat).pack(side="left", padx=TM.P(6))
        k = ttk.Frame(h)
        k.pack(fill="both", expand=True)
        self.lista = ttk.Treeview(k, columns=[c for c, _, _ in OSZLOPOK], show="headings", height=14)
        for c, t, w in OSZLOPOK:
            self.lista.heading(c, text=t)
            self.lista.column(c, width=TM.P(w), anchor="e" if c in ("y", "x") else "w", stretch=c in ("megjegyzes", "megoldas"))
        sb = ttk.Scrollbar(k, command=self.lista.yview)
        sx = ttk.Scrollbar(k, orient="horizontal", command=self.lista.xview)
        self.lista.configure(yscrollcommand=sb.set, xscrollcommand=sx.set)
        sb.pack(side="right", fill="y")
        sx.pack(side="bottom", fill="x")
        self.lista.pack(fill="both", expand=True)
        self.lista.bind("<Double-1>", lambda e: self._mutat())
        self.lista.bind("<Return>", lambda e: self._mutat())
        if not n:
            ttk.Label(h, text="Nincs hiba vagy figyelmeztetés.", style="Muted.TLabel").pack(anchor="w")
        g = ttk.Frame(f)
        g.pack(side="bottom", fill="x", pady=(TM.P(10), 0), before=nb)       # a gombok mindig látszanak
        ttk.Button(g, text="Másolás", command=self._masol).pack(side="left")
        ttk.Button(g, text="Mentés CSV-be…", command=self._csv).pack(side="left", padx=TM.P(6))
        ttk.Button(g, text="Bezárás", command=self.destroy).pack(side="right")
        self._tolt()
        if n:
            nb.select(h)
        self.geometry(f"{min(TM.P(1180), self.winfo_screenwidth() - 60)}x{min(TM.P(640), self.winfo_screenheight() - 120)}")

    def _szurt(self):
        s = self.szuro.get()
        if s == MIND:
            return list(self.j["tetelek"])
        nev = s.rsplit(" (", 1)[0]
        return [t for t in self.j["tetelek"] if t["fajta"] == nev]

    def _tolt(self):
        self.lista.delete(*self.lista.get_children())
        self._tet = self._szurt()
        for i, t in enumerate(self._tet):
            self.lista.insert("", "end", iid=str(i), values=[("" if t.get(c) is None else
                                                              (f"{t[c]:.3f}" if c in ("y", "x") else t[c]))
                                                             for c, _, _ in OSZLOPOK])

    def _kijelolt(self):
        return [self._tet[int(i)] for i in self.lista.selection()]

    def _mutat(self):
        k = self._kijelolt()
        if k and self.mutat:
            self.mutat(k[0])

    def _sorok(self, tetelek):
        return [[t[c] if t.get(c) is not None else "" for c, _, _ in OSZLOPOK] for t in tetelek]

    def _masol(self):
        tet = self._kijelolt() or self._tet
        szoveg = "\n".join("\t".join(str(x) for x in s) for s in [[c for _, c, _ in OSZLOPOK]] + self._sorok(tet))
        self.clipboard_clear()
        self.clipboard_append(szoveg)

    def _csv(self):
        ut = filedialog.asksaveasfilename(parent=self, defaultextension=".csv", filetypes=[("CSV", "*.csv")],
                                          initialfile="import_osszesito.csv")
        if not ut:
            return
        with open(ut, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f, delimiter=";")
            w.writerow([c for _, c, _ in OSZLOPOK])
            w.writerows(self._sorok(self._tet))
