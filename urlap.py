# -*- coding: utf-8 -*-
# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Általános adatbekérő ablak (Urlap) – a Geodéziai számítások és az E-ING lap közös párbeszédablaka."""
import re
import tkinter as tk
from tkinter import messagebox, ttk

import tema as TM

Z = TM.SZ                       # az aktuális téma színei (témaváltáskor helyben frissülnek)


def _szamok(s):
    return [x for x in re.split(r"[,;\s]+", str(s).strip()) if x]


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
                    import geo_mag as G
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
