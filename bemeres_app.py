# -*- coding: utf-8 -*-
# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""
bemeres_app.py – a program grafikus felülete: kezdőlap a modulokkal, a modulok teljes ablakban.

Indítás:  python bemeres_app.py

AI (nem kötelező; Beállítások › AI-kapcsolatok – helyi modell vagy saját kulcsos felhős modell):
  - ismeretlen mérési kódok besorolása (javaslat, amit a kezelő hagy jóvá),
  - az ellenőrző jelentés rövid, közérthető összefoglalása.
A geometria, a hosszak, a számozás és minden irat determinisztikus számítás – a modell ezekhez nem nyúl.
"""
import contextlib, datetime, io, json, math, os, queue, re, subprocess, sys, threading, types, urllib.error, urllib.request
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import hibauzenet
hibauzenet.telepit()                       # érthető hibaüzenetek (pl. „a fájl nyitva van egy másik programban”)

import bemeres as B
import geo_lap
import kituzes_lap
import eing_lap
import ai_beallitas as AI
import beallitas_lap
import modulok
import md_lap
import kozmu_lap
import utcakep_lap
import pdf_lap
import tema as T

if getattr(sys, "frozen", False):
    # Telepített alkalmazás (.exe): PROG = a program mappája; HERE = az adatmappa (megtanult kódok, ellenőrzési sor,
    # AI-napló). Külön adatmappa az adat_mappa.txt-ben adható meg; ha nincs, a program mappája.
    PROG = Path(sys.executable).resolve().parent
    _m = PROG / "adat_mappa.txt"
    HERE = Path(_m.read_text(encoding="utf-8-sig").strip()) if _m.exists() else PROG
    if not HERE.is_dir():
        HERE = PROG
else:
    PROG = HERE = Path(__file__).resolve().parent
SABLON_MAPPA = HERE / "sablon" if (HERE / "sablon").is_dir() else PROG / "sablon"   # alapsablonok, ceg.json
IKON = PROG / "geodezia_tervezes.ico"
ALLAPOT = Path(os.environ.get("BEMERES_ALLAPOT") or HERE / "bemeres_app.json")   # a tesztek ideiglenes másolatot adnak meg
FELUGYELET = HERE / "felugyelet.json"           # külső ellenőrzés: az alkalmazás kérést tesz a sorba, egy külső
                                                # ellenőrző folyamat ugyanebbe a fájlba írja az ítéletet

FAJTA_NEV = {"nyomvonal": "Nyomvonal töréspont", "vedocso": "Védőcső", "vedocso_marker": "Védőcső+marker",
             "marker": "Marker", "n1": "új N1 szekrény", "n2": "meglévő N2 szekrény",
             "oszlop": "Oszlop kerületi pontja", "akna": "Akna sarokpontja", "aknab": "Akna külső körvonala",
             "": "(kihagy)"}
NEV_FAJTA = {v: k for k, v in FAJTA_NEV.items()}
#          háttér     kártya     szöveg     halvány    kiemelő    kiemelő-h  keret
SZINEK = ("#f3f4f6", "#ffffff", "#1f2937", "#6b7280", "#2563eb", "#1d4ed8", "#e5e7eb")
SZIN = {"nyomvonal": "#2a6fb0", "vedocso": "#c0392b", "vedocso_marker": "#c0392b", "marker": "#d68910",
        "n1": "#1e8449", "n2": "#6c3483", "oszlop": "#555555", "akna": "#555555"}
MEZOK = [  # kulcs, felirat, alapérték, tallózás
    ("meres", "Mérési fájl (txt/csv)", "", "fajl"),
    ("minoseg", "GNSS-minőségi adat (nem kötelező)", "", "fajl"),
    ("alapterkep", "Szakági terv / alaptérkép (DXF)", "", "dxf"),
    ("ki", "Kimeneti mappa", "", "mappa"),
    ("telepules", "Település", "", None),
    ("projekt", "Projekt neve", "", None),
    ("hely", "A bemérés helye", "", None),
    ("munkaszam", "Munkaszám", "", None),
    ("kelt", "Kelt (ÉÉÉÉ.HH.NN)", datetime.date.today().strftime("%Y.%m.%d"), None),
    ("kezdes", "Munka kezdete", "", None),
    ("befejezes", "Munka vége", "", None),
    ("kezdo_pontszam", "Kezdő pontszám", "1", None),
    ("cso", "Alépítmény megírása", "2,LPE,40", None),
    ("vedocso", "Védőcső megírása", "KPE,110,26", None),
]


# ----------------------------------------------------------------------------- AI (beállítás: ai_beallitas.py)
def ai_el():
    """Elérhető-e a beállított helyi modell."""
    return AI.helyi_hasznalhato() and AI.helyi_el()


def ai_ujraindit(varakozas=60):
    return AI.helyi_indit(varakozas)


def ai_chat(prompt, system, max_tokens=300, temperature=0.1):
    """Kérés a beállított helyi modellhez (hibánál, ha van indítóparancs, egyszer újraindít)."""
    return AI.helyi_chat(prompt, system, max_tokens, temperature)


def felho_van():
    """Mehet-e kérés a felhős modellhez: van API-kulcs, a felhasználó engedélyezte, és nem „csak helyi” a mód."""
    return AI.felho_hasznalhato()


def felho_chat(system, prompt):
    return AI.felho_chat(system, prompt)


def _json_resz(szoveg):
    m = re.search(r"\{.*\}", szoveg, re.S)
    if not m:
        raise ValueError("a modell válasza nem JSON: " + szoveg[:200])
    return json.loads(m.group(0))


def _kod_ervenyes(nyers, kodok):
    """A modell válaszából csak az érvényes kód -> fajta párok maradnak meg."""
    jo = {}
    for k in kodok:
        v = str(nyers.get(k, "")).strip().lower()
        if v in FAJTA_NEV and v:
            jo[k] = v
        elif v == "kihagy":
            jo[k] = ""
    return jo


KATEGORIAK = "\n".join(f'- "{k}": {v}' for k, v in FAJTA_NEV.items() if k) + \
             '\n- "kihagy": egyik sem / nem a hálózat része'


HELYI_KOD_SYSTEM = ("Optikai hálózat bemérési kódját sorolod be. Egy szóval válaszolj: nyomvonal, vedocso, marker, "
                    "ujszekreny, meglevoszekreny, oszlop, akna vagy egyeb.")
HELYI_KOD_VALASZ = {"nyomvonal": "nyomvonal", "vedocso": "vedocso", "marker": "marker", "ujszekreny": "n1",
                    "meglevoszekreny": "n2", "oszlop": "oszlop", "akna": "akna", "egyeb": ""}


def szabaly_kod(kod):
    """Gyakori rövidítések felismerése szabállyal; None, ha nem egyértelmű (akkor megy a modellhez)."""
    k = B.norm(kod)
    van = lambda *r: any(x in k for x in r)
    if van("oszl"):
        return "oszlop"
    if van("szekr", "szkr") or k in ("n1", "n2"):
        return "n2" if van("megl", "regi", "n2") else "n1"
    if van("n2"):
        return "n2"
    if van("n1"):
        return "n1"
    if van("vcs", "vedo", "kpe"):
        return "vedocso_marker" if van("mark", "+m") else "vedocso"
    if van("mark"):
        return "marker"
    if van("akna", "megszak"):
        return "aknab" if k.endswith(("b", "kulso")) else "akna"
    if van("nyomv", "nyv", "arok", "tores", "alep") or k == "tp":
        return "nyomvonal"
    return None


def szabaly_osszefoglalo(jelentes):
    """Az ellenőrző jelentés rövid, szabályalapú összefoglalója (modell nélkül, mindig pontos)."""
    sorok = jelentes.splitlines()
    figy = [s.strip()[1:].strip() for s in sorok if s.strip().startswith("!")]
    csoport = [("Magassági gyanú (lejtés / magasságkülönbség)", ("lejtés", "magasságkülönbség", "magasságok", "balti")),
               ("Hosszú szakasz – hiányzó töréspont lehet", ("töréspont-távolság",)),
               ("Duplikált vagy túl közeli pontok", ("duplikátum", "rövidebb 5 cm")),
               ("Besorolatlan mérési kód", ("ismeretlen mérési kód",)),
               ("A nyomvonal vége nem csatlakozik szekrényhez/aknához", ("nem szekrény", "nem csatlakozik")),
               ("Védőcső", ("védőcső",))]
    ki = [s for s in sorok[2:6] if s.strip()]
    if not figy:
        return "\n".join(ki + ["", "Figyelmeztetés nincs – a mérés a szabályok szerint rendben van."])
    ki += ["", f"Átnézendő: {len(figy)} figyelmeztetés"]
    maradek = list(figy)
    for cim, kulcsok in csoport:
        talalat = [f for f in maradek if any(k in f for k in kulcsok)]
        if not talalat:
            continue
        maradek = [f for f in maradek if f not in talalat]
        pontok = [m.group(0) for f in talalat for m in [re.match(r"[\d–]+\.?", f)] if m]
        ki.append(f"• {cim}: {len(talalat)} db" + (" – pontok: " + ", ".join(p.rstrip(".") for p in pontok[:10])
                                                    + (" …" if len(pontok) > 10 else "") if pontok else ""))
    ki += [f"• {f}" for f in maradek]
    return "\n".join(ki)


def ai_kodjavaslat(kodok, helyi=True, felugyelet=False):
    """Ismeretlen kódok -> ({kód: fajta}, megjegyzés). Dolgozó: helyi modell; ellenőrző: a felhős modell (ha engedélyezett)."""
    lista = "\n".join(f"- {k}" for k in kodok)
    jav, megj = {}, []
    if helyi:
        # A kis helyi modellek rövid kérdéssel dolgoznak a legmegbízhatóbban: kódonként egy kérdés.
        # Az egyértelmű rövidítéseket szabály dönti el, a modell csak a maradékot kapja.
        szab = {k: szabaly_kod(k) for k in kodok}
        jav = {k: v for k, v in szab.items() if v is not None}
        modell = 0
        for k in (k for k in kodok if szab[k] is None):
            try:
                v, _ = ai_chat(f"Kód: {k}", HELYI_KOD_SYSTEM, max_tokens=8, temperature=0)
            except Exception:
                continue
            v = re.sub(r"[^a-z0-9_+]", "", v.strip().lower().split()[0] if v.strip() else "")
            v = HELYI_KOD_VALASZ.get(v)
            if v is not None:
                jav[k] = v
                modell += 1
        megj.append(f"szabály: {len(jav) - modell}, helyi modell: {modell} kód")
    elif not felugyelet:
        jav = {k: v for k in kodok for v in [szabaly_kod(k)] if v is not None}
        megj.append(f"szabály: {len(jav)} kód (a helyi modell nem fut)")
    if felugyelet:
        v = _json_resz(felho_chat(
            "Optikai hálózat geodéziai bemérésének terepi mérési kódjait sorolod kategóriákba, és ellenőrzöd egy kis "
            "helyi modell javaslatát. Csak egyetlen JSON objektummal válaszolj.",
            f"Kategóriák:\n{KATEGORIAK}\n\nMérési kódok (magyar rövidítések, elírások lehetnek):\n{lista}\n\n"
            f"A helyi modell javaslata: {json.dumps(jav, ensure_ascii=False) if helyi else 'nincs'}\n\n"
            'Válasz: {"besorolas": {"kód": "kategória kulcsa", ...}, "eszrevetel": "egy mondat arról, mit '
            'javítottál vagy mi bizonytalan"}. Ha egy kód jelentése nem dönthető el, a kategória legyen "kihagy".'))
        uj = _kod_ervenyes(v.get("besorolas", {}), kodok)
        elter = [k for k in uj if helyi and jav.get(k) != uj[k]]
        megj.append(f"felhős ellenőrzés: {len(elter)} javítás" if helyi else "felhős modell besorolása")
        if v.get("eszrevetel"):
            megj.append(str(v["eszrevetel"]))
        jav = uj
    return jav, " | ".join(megj)


def _idegen_szamok(szoveg, jelentes):
    ismert = set(re.findall(r"\d{3,}", jelentes))
    return sorted({n for n in re.findall(r"\d{3,}", szoveg) if n not in ismert})


def ai_osszefoglalo(jelentes, helyi=True, felugyelet=False):
    """Vissza: (szöveg, megjegyzés). Dolgozó: helyi modell; a felhős modell ellenőrzi a jelentéssel szemben."""
    sorok = jelentes.splitlines()
    figy = [s for s in sorok if s.strip().startswith("!")]
    be = "\n".join(sorok[:7] + ["", "FIGYELMEZTETÉSEK:"] + (figy[:30] or ["nincs"]))
    feladat = ("A kapott ellenőrző jelentést foglald össze magyarul, 3–6 rövid pontban: mit kell a mérésben vagy a "
               "rajzon átnézni, fontossági sorrendben. Kizárólag a jelentésben szereplő adatokat használd, új tényt "
               "vagy számot ne írj.")
    # Kis helyi modell ekkora szöveget nem bír el, ezért az alap összefoglaló szabályalapú; a felhős modell – ha
    # engedélyezett – ebből és a teljes jelentésből ír szöveges összefoglalót.
    szoveg, megj, helyi = szabaly_osszefoglalo(jelentes), ["szabályalapú"], True
    if felugyelet:
        v = _json_resz(felho_chat(
            "Földmérő minőségellenőr vagy. " + ("Egy kis helyi modell összefoglalóját ellenőrzöd az eredeti "
            "jelentéssel szemben: javítod a téves vagy kitalált állításokat, pótolod a kimaradt fontos pontot. "
            if helyi else "") + "Csak egyetlen JSON objektummal válaszolj.",
            f"Feladat: {feladat}\n\nELLENŐRZŐ JELENTÉS:\n{jelentes}\n\n"
            + (f"A HELYI MODELL ÖSSZEFOGLALÓJA:\n{szoveg}\n\n" if helyi else "")
            + 'Válasz: {"osszefoglalo": "a végleges összefoglaló, pontokba szedve", "eszrevetel": "egy mondat: '
              'mit javítottál a helyi modell szövegén (vagy: rendben volt)"}'))
        if v.get("osszefoglalo"):
            szoveg = str(v["osszefoglalo"])
        megj.append("felhős ellenőrzés: " + str(v.get("eszrevetel", "ellenőrizve")) if helyi else "felhős modell")
    idegen = _idegen_szamok(szoveg, jelentes)
    if idegen:
        szoveg += ("\n\n⚠ Ellenőrzés: a szöveg olyan számot említ, ami a jelentésben nem szerepel: "
                   + ", ".join(idegen) + " – ezt ne vedd figyelembe.")
    return szoveg, " | ".join(megj)


# ----------------------------------------------------------------------------- navigáció
class Folap:
    """Kezdőlap a telepített modulok csempéivel; a kiválasztott modul az egész ablakot kitölti, fölötte csak egy keskeny
    sáv (vissza a kezdőlapra, a modul neve, beállítások). Kompatibilis select(i)/index()-szel (tesztek, kapcsolók)."""

    OSZLOP = 3

    def __init__(self, app):
        self.app, self.lapok, self.aktiv = app, [], None
        self.rejtett = set()
        self.ai_szoveg, self.ai_szin = "", "halvany"
        self._tipp = None
        # ---- kezdőlap
        self.kezdo = T.regisztral(tk.Frame(app), "hatter")
        self.kezdo.pack(fill="both", expand=True)
        belso = T.regisztral(tk.Frame(self.kezdo), "hatter")
        belso.place(relx=0.5, rely=0.42, anchor="center")
        fej = T.regisztral(tk.Frame(belso), "hatter")
        fej.pack(fill="x", pady=(0, 22))
        self.logo = tk.Canvas(fej, width=T.P(48), height=T.P(48), highlightthickness=0)
        self.logo.pack(side="left")
        szov = T.regisztral(tk.Frame(fej), "hatter")
        szov.pack(side="left", padx=(12, 0))
        self._kcim = T.regisztral(tk.Label(szov, text=modulok.NEV_SOROK[0], font=T.BETU["cim"], anchor="w"), "hatter")
        self._kcim.pack(anchor="w")
        self._kalcim = T.regisztral(tk.Label(szov, text=f"{modulok.NEV_SOROK[1]} · {modulok.VERZIO}", font=T.BETU["alap"],
                                             anchor="w"), "halvany")
        self._kalcim.pack(anchor="w")
        self.menu = T.regisztral(tk.Frame(belso), "hatter")       # a modulcsempék
        self.menu.pack()
        lab = T.regisztral(tk.Frame(self.kezdo), "hatter")
        lab.pack(side="bottom", fill="x", padx=18, pady=12)
        self.also = lab
        self.tema_sor = self._link(lab, "", "Világos téma", app.tema_valt)
        self.beall_sor = self._link(lab, "", "Beállítások", lambda: self.select(modulok.BEALLITAS_SORSZAM))
        self.sugo_sor = self._link(lab, "", "Súgó", self.sugo, oldal="right")
        self.vissza_sor = self._link(lab, "", "Visszajelzés, hibajelentés", self.visszajelzes, oldal="right")
        self.friss_sor = self._link(lab, "", "Frissítések keresése", self.frissites_kattint, oldal="right")
        self.ai_sor = None
        # ---- modulnézet
        self.modul = T.regisztral(tk.Frame(app), "hatter")
        self.sav = T.regisztral(tk.Frame(self.modul), "oldalsav")
        self.sav.pack(fill="x")
        self.vissza = self._link(self.sav, "", "Kezdőlap", self.kezdolap, oldal="left", szerep="oldalsav")
        T.regisztral(tk.Frame(self.sav, width=1), "keret").pack(side="left", fill="y", pady=6, padx=(2, 12))
        self.cim = T.regisztral(tk.Label(self.sav, font=T.BETU["felkover"], anchor="w"), "oldalsav_cim")
        self.cim.pack(side="left")
        self.alcim = T.regisztral(tk.Label(self.sav, font=T.BETU["kicsi"], anchor="w"), "oldalsav_halvany")
        self.alcim.pack(side="left", padx=(12, 0))
        self.fs_sor = self._link(self.sav, "", "", self.teljes_kepernyo, oldal="right", szerep="oldalsav",
                                 tipp="Teljes képernyő (F11)")
        self.sav_beall = self._link(self.sav, "", "", lambda: self.select(modulok.BEALLITAS_SORSZAM), oldal="right",
                                    szerep="oldalsav", tipp="Beállítások")
        self.sav_sugo = self._link(self.sav, "", "", self.sugo, oldal="right", szerep="oldalsav",
                                   tipp="Súgó (használati útmutató)")
        self.sav_vissza = self._link(self.sav, "", "", self.visszajelzes, oldal="right", szerep="oldalsav",
                                     tipp="Visszajelzés, hibajelentés")
        self.sav_friss = self._link(self.sav, "", "", self.frissites_kattint, oldal="right", szerep="oldalsav",
                                    tipp="Frissítések keresése")
        T.regisztral(tk.Frame(self.modul, height=1), "keret").pack(fill="x")
        kulso = ttk.Frame(self.modul, padding=(T.P(12), T.P(10), T.P(12), 0))
        kulso.pack(fill="both", expand=True)
        self.tartalom = ttk.Frame(kulso)
        self.tartalom.pack(fill="both", expand=True)
        app.bind("<F11>", lambda e: self.teljes_kepernyo(), add="+")
        T.ujrarajzolo(self.szinez)

    # ---- elemek
    def _link(self, szulo, ikon, szoveg, parancs, oldal="left", szerep="hatter", tipp=None):
        sor = tk.Frame(szulo, cursor="hand2")
        sor.pack(side=oldal, padx=(0, 4), pady=2)
        ik = tk.Label(sor, text=ikon, font=T.BETU["ikon"])
        ik.pack(side="left", padx=(8, 4 if szoveg else 8), pady=6)
        sz = tk.Label(sor, text=szoveg, font=T.BETU["alap"])
        if szoveg:
            sz.pack(side="left", padx=(0, 10))
        e = {"sor": sor, "ikon": ik, "szoveg": sz, "hover": False, "szerep": szerep}
        for w in (sor, ik, sz):
            w.bind("<Button-1>", lambda ev: (self._tipp_el(), parancs()))
            w.bind("<Enter>", lambda ev: (e.update(hover=True), self.szinez(), self._tipp_mutat(e, tipp) if tipp else None))
            w.bind("<Leave>", lambda ev: (e.update(hover=False), self.szinez(), self._tipp_el()))
        return e

    def _csempe(self, ikon, szoveg, leiras, i):
        c = tk.Frame(self.menu, cursor="hand2", highlightthickness=1, width=T.P(290), height=T.P(92))
        c.grid_propagate(False)
        c.pack_propagate(False)
        ik = tk.Label(c, text=ikon, font=(T.BETU["ikon"][0], 22))
        ik.place(x=T.P(16), y=T.P(18))
        sz = tk.Label(c, text=szoveg, font=T.BETU["felkover"], anchor="w")
        sz.place(x=T.P(64), y=T.P(16))
        le = tk.Label(c, text=leiras, font=T.BETU["kicsi"], anchor="nw", justify="left", wraplength=T.P(210))
        le.place(x=T.P(64), y=T.P(40))
        e = {"sor": c, "ikon": ik, "szoveg": sz, "leiras": le, "hover": False}
        for w in (c, ik, sz, le):
            w.bind("<Button-1>", lambda ev, i=i: self.select(i))
            w.bind("<Enter>", lambda ev: (e.update(hover=True), self.szinez()))
            w.bind("<Leave>", lambda ev: (e.update(hover=False), self.szinez()))
        return e

    def _tipp_mutat(self, e, szoveg):
        self._tipp_el()
        w = e["sor"]
        self._tipp = tk.Toplevel(w)
        self._tipp.wm_overrideredirect(True)
        self._tipp.attributes("-topmost", True)
        c = T.SZ
        tk.Label(self._tipp, text=szoveg, font=T.BETU["kicsi"], bg=c["kartya"], fg=c["szoveg"], padx=8, pady=3,
                 highlightthickness=1, highlightbackground=c["keret"]).pack()
        self._tipp.update_idletasks()
        x = w.winfo_rootx() + w.winfo_width() - self._tipp.winfo_reqwidth()
        self._tipp.wm_geometry(f"+{max(0, x)}+{w.winfo_rooty() + w.winfo_height() + T.P(2)}")

    def _tipp_el(self):
        if self._tipp is not None:
            self._tipp.destroy()
            self._tipp = None

    # ---- modulok
    def add(self, lap, szoveg, ikon="", alcim="", lent=False, menu_elott=None, leiras=""):
        """Új modul. lent=True: nem csempe (pl. a Beállítások, a kezdőlap aljáról és a sávból érhető el);
        menu_elott: a csempék sorrendjében ennek a (korábban felvett) modulnak a helyére kerül – a sorszám nem változik."""
        i = len(self.lapok)
        if lent:
            e = {"sor": None, "ikon": None, "szoveg": None, "hover": False}
        else:
            e = self._csempe(ikon, szoveg, leiras or alcim, i)
        e.update(lap=lap, cim=szoveg, alcim="", lent=lent)
        self.lapok.append(e)
        if not lent:
            rend = getattr(self, "_rend", [])
            rend.insert(rend.index(menu_elott) if menu_elott in rend else len(rend), i)
            self._rend = rend
            self._racs()
        self.szinez()

    def _racs(self):
        for w in self.menu.grid_slaves():
            w.grid_forget()
        lat = [n for n in self._menu_rend() if self.lathato(n)]
        for k, n in enumerate(lat):
            self.lapok[n]["sor"].grid(row=k // self.OSZLOP, column=k % self.OSZLOP, padx=T.P(6), pady=T.P(6))

    def _menu_rend(self):
        """A modulcsempék sorszámai a kezdőlapi sorrendben."""
        return list(getattr(self, "_rend", []))

    def elrejt(self, rejtett):
        """A ki nem választott modulok csempéi eltűnnek (a lapok megmaradnak, a sorszámok nem változnak)."""
        self.rejtett = set(rejtett)
        self._racs()
        if self.aktiv is not None and self.aktiv in self.rejtett:
            self.kezdolap()

    def lathato(self, i):
        return i not in self.rejtett

    def latható_modulok(self):
        return [n for n in self._menu_rend() if self.lathato(n)]

    def select(self, i):
        if not isinstance(i, int):
            i = next(n for n, e in enumerate(self.lapok) if e["lap"] is i)
        if not self.lathato(i):                    # kikapcsolt modul: kezdőlap
            self.kezdolap()
            return
        if self.aktiv is not None:
            self.lapok[self.aktiv]["lap"].pack_forget()
        self.aktiv = i
        e = self.lapok[i]
        if not self.modul.winfo_ismapped():
            self.kezdo.pack_forget()
            self.modul.pack(fill="both", expand=True)
            with contextlib.suppress(tk.TclError):
                if self.app.state() == "normal":
                    self.app.state("zoomed")
        e["lap"].pack(fill="both", expand=True)
        self.cim.config(text=e["cim"])
        self.alcim.config(text=e["alcim"])
        self.szinez()

    def sugo(self):
        import sugo
        sugo.megnyit(self.app)

    def frissites_jelez(self, kiadas):
        """Értesítő sáv a kezdőlap tetején, és a modulnézet felső sávjában is (ott a frissítés ikonja mellett):
        új változat érhető el."""
        self._uj_kiadas = kiadas
        for e in (getattr(self, "sav_friss", None), getattr(self, "friss_sor", None)):
            try:
                e["szoveg"].configure(text=f"Új változat: {kiadas['verzio']} – frissítés")
                if not e["szoveg"].winfo_ismapped():
                    e["szoveg"].pack(side="left", padx=(0, 10))
            except (TypeError, KeyError, tk.TclError):
                pass
        if getattr(self, "_friss_sav", None) is not None:
            self._friss_sav.destroy()
        c = T.SZ
        s = tk.Frame(self.kezdo, bg=c["kiemelo"])
        s.place(relx=0.5, y=T.P(14), anchor="n")
        tk.Label(s, text=f"Új változat érhető el: {kiadas['verzio']}", bg=c["kiemelo"], fg=c["kiemelo_szoveg"],
                 font=T.BETU["felkover"], padx=12, pady=6).pack(side="left")
        g = tk.Label(s, text="Frissítés most", bg=c["kiemelo"], fg=c["kiemelo_szoveg"], font=T.BETU["alap"],
                     cursor="hand2", padx=12, pady=6, relief="flat")
        g.pack(side="left")
        g.bind("<Button-1>", lambda e: self.app.frissites_ablak(kiadas))
        x = tk.Label(s, text="✕", bg=c["kiemelo"], fg=c["kiemelo_szoveg"], cursor="hand2", padx=8)
        x.pack(side="left")
        x.bind("<Button-1>", lambda e: s.destroy())
        self._friss_sav = s

    def frissites_kattint(self):
        """Frissítések keresése kattintásra: új változatnál a frissítési ablak, különben rövid visszajelzés."""
        import modulok as MOD_
        if getattr(self, "_friss_folyik", False):
            return
        self._friss_folyik = True
        try:
            self.friss_sor["szoveg"].configure(text="Keresés…")
        except (AttributeError, KeyError, TypeError, tk.TclError):
            pass

        def kesz(r):
            self._friss_folyik = False
            try:
                self.friss_sor["szoveg"].configure(text="Frissítések keresése")
            except (AttributeError, KeyError, TypeError, tk.TclError):
                pass
            if isinstance(r, dict):
                self.frissites_jelez(r)
            if isinstance(r, Exception):
                messagebox.showwarning("Frissítések", f"A keresés nem sikerült:\n{r}", parent=self.app)
            elif r is None:
                messagebox.showinfo("Frissítések", f"A program naprakész ({MOD_.VERZIO}).", parent=self.app)
            else:
                self.app.frissites_ablak(r)
        self.app.frissites_keres(kezi=True, kesz=kesz)

    def visszajelzes(self):
        import visszajelzes
        visszajelzes.ablak(self.app, self.app, hibanaplo=HERE / "bemeres_app_hiba.log")

    def kezdolap(self):
        if self.aktiv is not None:
            self.lapok[self.aktiv]["lap"].pack_forget()
        self.aktiv = None
        if getattr(self, "_teljes", False):
            self.teljes_kepernyo()
        self.modul.pack_forget()
        self.kezdo.pack(fill="both", expand=True)
        self.szinez()

    def teljes_kepernyo(self):
        self._teljes = not getattr(self, "_teljes", False)
        with contextlib.suppress(tk.TclError):
            self.app.attributes("-fullscreen", self._teljes)

    def index(self, _="current"):
        return self.aktiv

    def ai_jelez(self, szoveg, szin):
        self.ai_szoveg, self.ai_szin = szoveg, szin

    def szinez(self):
        c = T.SZ
        for e in self.lapok:
            if e["sor"] is None:
                continue
            hat = c["nav_hover"] if e["hover"] else c["kartya"]
            e["sor"].configure(bg=hat, highlightbackground=c["kiemelo"] if e["hover"] else c["keret"],
                               highlightcolor=c["keret"])
            for k in ("ikon", "szoveg", "leiras"):
                e[k].configure(bg=hat)
            e["ikon"].configure(fg=c["kiemelo"])
            e["szoveg"].configure(fg=c["szoveg"])
            e["leiras"].configure(fg=c["halvany"])
        for e in (self.tema_sor, self.beall_sor, self.vissza_sor, self.sugo_sor, self.vissza, self.fs_sor,
                  self.sav_beall, self.sav_vissza, self.sav_sugo, self.friss_sor, self.sav_friss):
            hat = c["nav_hover"] if e["hover"] else c[e["szerep"]]
            for w in (e["sor"], e["ikon"], e["szoveg"]):
                w.configure(bg=hat)
            e["ikon"].configure(fg=c["szoveg"])
            e["szoveg"].configure(fg=c["szoveg"])
        self.tema_sor["ikon"].configure(text="" if T.sotet_e else "")
        self.tema_sor["szoveg"].configure(text="Sötét téma" if T.sotet_e else "Világos téma")
        lg = self.logo
        lg.configure(bg=c["hatter"])
        lg.delete("all")
        p = T.P
        import logo
        logo.vaszonra(lg, 0, 0, p(48))


# ----------------------------------------------------------------------------- alkalmazás
class App(tk.Tk):
    def __init__(self):
        T.dpi_tudatos()                             # éles megjelenés: a Windows ne nagyítsa fel (homályosan)
        super().__init__()
        T.skala_beallit(self)
        self.title(modulok.NEV)
        import logo
        logo.ablak_ikon(self, IKON)                 # minden ablakon (párbeszédablakok is) a program ikonja
        w, h = min(T.P(1320), self.winfo_screenwidth() - 60), min(T.P(840), self.winfo_screenheight() - 90)
        self.geometry(f"{w}x{h}+20+10")
        if not os.environ.get("BEMERES_ALLAPOT"):                  # alapból teljes képernyő (a tesztek ablakméretét nem bántja)
            self.after(0, lambda: self.state("zoomed"))
        self.minsize(T.P(1000), T.P(620))
        self.allapot = json.loads(ALLAPOT.read_text(encoding="utf-8-sig")) if ALLAPOT.exists() else {}
        AI.betolt(self.allapot, lambda: self._ment())
        self.kod_extra = dict(self.allapot.get("kod_extra", {}))        # megtanult kód -> fajta
        self.pts = self.a = None
        self.jelentes, self.eredmeny, self.dolgozik, self.ai_el_e = "", None, False, False
        self.v = {}
        self.sor = queue.Queue()                    # háttérszálak -> fő szál (a tkinter nem szálbiztos)
        self._felulet()
        self.protocol("WM_DELETE_WINDOW", self._bezar)
        self._sor_figyelo()
        self._ai_figyelo()
        self.after(4000, lambda: self.frissites_keres(kezi=False, indulas=True))
        self.after(15 * 60 * 1000, self._frissites_idozito)

    # ---------------------------------------------------------------- frissítés
    def _frissites_idozito(self):
        """Futás közben negyedóránként megnézi, esedékes-e a keresés (GYAKORISAG_ORA óránként)."""
        self.frissites_keres(kezi=False)
        self.after(15 * 60 * 1000, self._frissites_idozito)

    def frissites_keres(self, kezi=True, kesz=None, indulas=False):
        """Új változat keresése a háttérben. Automatikusan (ha be van kapcsolva) minden induláskor és futás közben
        időnként; kérésre mindig. kesz(kiadás | None | kivétel): a fő szálon hívódik."""
        import frissites
        all_ = self.allapot.setdefault("frissites", {"auto": True})
        if not kezi and (os.environ.get("BEMERES_ALLAPOT") or getattr(self, "_friss_fut", False)
                         or not frissites.esedekes(all_, indulas=indulas)):
            return
        self._friss_fut = True

        def munka():
            try:
                k = frissites.legujabb()
                r = k if k and frissites.ujabb(k["verzio"]) else None
            except Exception as e:                      # bármilyen hiba: üzenet, ne álljon le csendben a szál
                r = e if isinstance(e, OSError) else OSError(f"váratlan hiba: {e}")

            def vissza():
                self._friss_fut = False
                frissites.rogzit(all_, r)
                if isinstance(r, Exception) and not kezi:
                    frissites.naplo(HERE / "bemeres_app_hiba.log", f"az automatikus keresés nem sikerült: {r}")
                try:
                    self._ment()
                except Exception as e:                  # a mentés hibája ne akadályozza az értesítést
                    frissites.naplo(HERE / "bemeres_app_hiba.log", f"az állapot mentése nem sikerült: {e}")
                try:                                    # a Beállítások › Névjegy „Utolsó keresés” sora
                    self.beall.friss_info.config(text=frissites.leiras(all_))
                except (AttributeError, tk.TclError):
                    pass
                if isinstance(r, dict):
                    self.folap.frissites_jelez(r)
                if kesz:
                    kesz(r)
            self.sor.put(vissza)
        threading.Thread(target=munka, daemon=True).start()

    def frissites_ablak(self, kiadas):
        """A kiadás leírása, jóváhagyás után letöltés (haladásjelzővel) és telepítés."""
        import frissites
        w = tk.Toplevel(self)
        w.title("Frissítés")
        w.transient(self)
        f = ttk.Frame(w, padding=14)
        f.pack(fill="both", expand=True)
        ttk.Label(f, text=f"Új változat: {kiadas['verzio']}  (most: {modulok.VERZIO})", style="Fej.TLabel").pack(anchor="w")
        tx = tk.Text(f, width=70, height=12, wrap="word", font=T.BETU["alap"])
        tx.pack(fill="both", expand=True, pady=(8, 0))
        tx.insert("1.0", kiadas.get("leiras") or "A kiadáshoz nincs leírás.")
        tx.configure(state="disabled")
        pb = ttk.Progressbar(f, maximum=1000)
        allapot = ttk.Label(f, style="Muted.TLabel", wraplength=520, justify="left",
                            text="A frissítés a saját adatokat (beállítások, cégadatok, sablonok) megtartja; a program "
                                 "a telepítés után újraindul." if frissites.telepitett() else
                            "Ez a példány nem a telepítővel került fel, ezért helyben nem frissíthető: a kiadási oldal "
                            "nyílik meg.")
        allapot.pack(anchor="w", pady=(8, 0))
        g = ttk.Frame(f)
        g.pack(anchor="w", pady=(10, 0))

        def indit():
            if not frissites.telepitett():
                import webbrowser
                webbrowser.open(kiadas.get("oldal") or "")
                w.destroy()
                return
            bt.state(["disabled"])
            pb.pack(fill="x", pady=(8, 0), before=allapot)
            allapot.config(text="Letöltés…")

            def munka():
                try:
                    ut = frissites.letolt(kiadas, haladas=lambda x: self.sor.put(lambda x=x: pb.configure(value=x * 1000)))
                    def tovabb():
                        try:
                            frissites.telepit(ut)
                        except OSError as e:
                            allapot.config(text=f"A telepítő nem indult el: {e}")
                            bt.state(["!disabled"])
                            return
                        allapot.config(text="Telepítés indul – a program bezárul, majd újraindul.")
                        self.after(800, self._bezar)
                    self.sor.put(tovabb)
                except Exception as e:                  # bármilyen hiba: üzenet, a gomb újra használható
                    self.sor.put(lambda e=e: (allapot.config(text=f"Nem sikerült: {e}"), bt.state(["!disabled"])))
            threading.Thread(target=munka, daemon=True).start()
        bt = ttk.Button(g, text="Frissítés most" if frissites.telepitett() else "Kiadási oldal megnyitása",
                        style="Accent.TButton", command=indit)
        bt.pack(side="left")
        ttk.Button(g, text="Később", command=w.destroy).pack(side="left", padx=6)
        return w

    def _sor_figyelo(self):
        try:
            while True:
                fn = self.sor.get_nowait()
                try:
                    fn()
                except Exception:                   # egy hibás visszahívás ne állítsa le a sor figyelését
                    import traceback
                    self.dolgozik = False
                    with contextlib.suppress(Exception):
                        self.config(cursor="")
                        self.statusz.set("Váratlan hiba történt – a részletek a bemeres_app_hiba.log fájlban.")
                        (HERE / "bemeres_app_hiba.log").write_text(traceback.format_exc(), encoding="utf-8")
        except queue.Empty:
            pass
        self.after(80, self._sor_figyelo)

    def _naplo(self, muvelet, bemenet, kimenet, megj):
        """Minden AI-lépés naplózva: utólag ellenőrizhető, mit javasolt a modell és mit javított a felügyelő."""
        with open(HERE / "ai_naplo.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps({"ido": datetime.datetime.now().isoformat(timespec="seconds"), "muvelet": muvelet,
                                "bemenet": bemenet, "kimenet": kimenet, "megjegyzes": megj}, ensure_ascii=False) + "\n")

    def _ai_mod(self):
        """(helyi, felügyelet) – melyik modell érhető el; None, ha egyik sem."""
        helyi, felugy = self.ai_el_e, felho_van()
        if not helyi and not felugy:
            messagebox.showinfo("Nincs elérhető modell",
                                "A helyi modell nem fut, és felhős modell sincs bekapcsolva.\n\n"
                                "• Helyi modell: „Modell indítása” (Beállítások › AI-kapcsolatok: cím és indítóparancs).\n"
                                "• Felhős modell: a Beállítások › AI-kapcsolatok lapon adj meg API-kulcsot, és engedélyezd.")
            return None
        return helyi, felugy

    # ---------------------------------------------------------------- felület
    def _stilus(self):
        """Modern, Windows 11 jellegű megjelenés világos/sötét témával (tema.py, külső csomag nélkül)."""
        sotet = self.allapot.get("tema") == "sotet"
        T.stilus(self, sotet)
        T.cimsor(self, sotet)

    def tema_valt(self):
        sotet = not T.sotet_e
        self.allapot["tema"] = "sotet" if sotet else "vilagos"
        T.stilus(self, sotet)
        T.cimsor(self, sotet)
        self._ment()

    def _felulet(self):
        self._stilus()
        LEIRAS = {m[2]: m[3] for m in modulok.MODULOK}
        self.folap = Folap(self)                                       # bal oldali navigáció, jobbra a lapok
        lap1 = ttk.Frame(self.folap.tartalom)
        self.folap.add(lap1, "Bemérési dokumentáció", "", leiras=LEIRAS.get("Bemérési dokumentáció", ""))
        self.geo = geo_lap.GeoLap(self.folap.tartalom, self, ai_chat, FELUGYELET, str(HERE))
        self.folap.add(self.geo, "Geodéziai számítások", "", leiras=LEIRAS.get("Geodéziai számítások", ""))
        self.kit = kituzes_lap.KituzesLap(self.folap.tartalom, self, ai_chat, str(HERE))
        self.folap.add(self.kit, "Kitűzés előkészítés", "", leiras=LEIRAS.get("Kitűzés előkészítés", ""))
        self.kozmu = kozmu_lap.KozmuLap(self.folap.tartalom, self, str(HERE))
        self.folap.add(self.kozmu, "e-közmű SHP → DXF", "", leiras=LEIRAS.get("e-közmű SHP → DXF", ""))
        self.sv = utcakep_lap.UtcakepLap(self.folap.tartalom, self, str(HERE))
        self.folap.add(self.sv, "Utcakép", "", leiras=LEIRAS.get("Utcakép", ""))
        self.pdf = pdf_lap.PdfLap(self.folap.tartalom, self, str(HERE))
        self.folap.add(self.pdf, "PDF-szerkesztő", "", leiras=LEIRAS.get("PDF-szerkesztő", ""))
        self.md = md_lap.MdLap(self.folap.tartalom, self, str(HERE))
        self.folap.add(self.md, "Dokumentum → MD", "", leiras=LEIRAS.get("Dokumentum → MD", ""))
        self.adatmappa = HERE
        self.beall = beallitas_lap.BeallitasLap(self.folap.tartalom, self, SABLON_MAPPA)
        self.aibe = self.beall.ai
        self.folap.add(self.beall, "Beállítások", "", leiras=LEIRAS.get("Beállítások", ""), lent=True)
        self.eing = eing_lap.EingLap(self.folap.tartalom, self, str(HERE))
        self.folap.add(self.eing, "E-ING változás", "", leiras=LEIRAS.get("E-ING változás", ""), menu_elott=2)
        import tervezes_lap
        self.tervezes = tervezes_lap.TervezesLap(self.folap.tartalom, self, str(HERE))
        self.folap.add(self.tervezes, "Tervezés", "", leiras=LEIRAS.get("Tervezés", ""), menu_elott=3)
        import foto_lap
        self.fotodok = foto_lap.FotoLap(self.folap.tartalom, self, str(HERE))
        self.folap.add(self.fotodok, "Fotódokumentáció", "", leiras=LEIRAS.get("Fotódokumentáció", ""), menu_elott=2)
        self.folap.elrejt(modulok.rejtett_sorszamok(modulok.betolt()))   # a telepítéskor / beállításokban választott modulok
        lat = self.folap.latható_modulok()
        if len(lat) == 1:                                            # egyetlen modul: rögtön az nyílik meg
            self.folap.select(lat[0])
        bal = ttk.Frame(lap1, padding=(0, 0, 12, 12))
        bal.pack(side="left", fill="y")
        urlap = ttk.LabelFrame(bal, text="Adatok", padding=10, style="Card.TLabelframe")
        urlap.pack(fill="x")
        hosszu = [m for m in MEZOK if m[0] in ("meres", "minoseg", "alapterkep", "ki", "telepules", "projekt", "hely")]
        rovid = [m for m in MEZOK if m not in hosszu]
        for i, (k, felirat, alap, tall) in enumerate(hosszu):
            ttk.Label(urlap, text=felirat).grid(row=i, column=0, sticky="w", pady=2)
            self.v[k] = tk.StringVar(value=self.allapot.get("mezok", {}).get(k, alap))
            ttk.Entry(urlap, textvariable=self.v[k], width=40).grid(row=i, column=1, columnspan=3, sticky="we", padx=4)
            if tall:
                ttk.Button(urlap, text="…", width=3, padding=(4, 4),
                           command=lambda k=k, t=tall: self._talloz(k, t)).grid(row=i, column=4)
            if k == "meres":
                ttk.Button(urlap, text="Formátum…", padding=(6, 4), command=self.meres_formatum).grid(row=i, column=5,
                                                                                                    padx=(4, 0))
        for j, (k, felirat, alap, _) in enumerate(rovid):           # a rövid mezők két oszlopban
            r, c = len(hosszu) + j // 2, (j % 2) * 2
            ttk.Label(urlap, text=felirat).grid(row=r, column=c, sticky="w", pady=2, padx=(0 if c == 0 else 8, 0))
            self.v[k] = tk.StringVar(value=self.allapot.get("mezok", {}).get(k, alap))
            ttk.Entry(urlap, textvariable=self.v[k], width=13).grid(row=r, column=c + 1, sticky="we", padx=4)
        # GNSS-minőségszűrés: küszöbök és a gyenge pontok kihagyása
        gq = self.allapot.setdefault("gnss_minoseg", {"pdop": "3", "hrms": "0.05", "kihagy": False})
        sor = ttk.Frame(urlap, style="Card.TFrame")
        sor.grid(row=len(hosszu) + (len(rovid) + 1) // 2, column=0, columnspan=6, sticky="w", pady=(6, 0))
        ttk.Label(sor, text="GNSS-szűrés: PDOP ≤").pack(side="left")
        self.gq_pdop = tk.StringVar(value=gq.get("pdop", "3"))
        ttk.Entry(sor, textvariable=self.gq_pdop, width=5).pack(side="left", padx=(4, 10))
        ttk.Label(sor, text="vízszintes RMS ≤ [m]").pack(side="left")
        self.gq_hrms = tk.StringVar(value=gq.get("hrms", "0.05"))
        ttk.Entry(sor, textvariable=self.gq_hrms, width=6).pack(side="left", padx=(4, 10))
        self.gq_kihagy = tk.BooleanVar(value=bool(gq.get("kihagy", False)))
        ttk.Checkbutton(sor, text="gyenge (float, nagy PDOP / RMS) pontok kihagyása", variable=self.gq_kihagy,
                        style="Card.TCheckbutton").pack(side="left")
        gombok = ttk.LabelFrame(bal, text="Műveletek", padding=10, style="Card.TLabelframe")
        gombok.pack(fill="x", pady=10)
        gombok.columnconfigure((0, 1), weight=1, uniform="g")
        self.g = {}
        for i, (nev, felirat, fn) in enumerate((("betolt", "1. Mérés betöltése", self.betolt),
                                                ("keszit", "2. Dokumentáció készítése", self.keszit),
                                                ("mappa", "Kimeneti mappa", self.mappa),
                                                ("cad", "Megnyitás CAD-programban", self.cad_megnyit))):
            self.g[nev] = ttk.Button(gombok, text=felirat, command=fn,
                                     style="Accent.TButton" if nev == "keszit" else "TButton")
            self.g[nev].grid(row=i // 2, column=i % 2, sticky="we", padx=3, pady=3)
        ai = ttk.LabelFrame(bal, text="Segédeszközök", padding=10,
                            style="Card.TLabelframe")
        ai.pack(fill="x")
        AI.figyel(lambda b, ai=ai: AI.mutat(ai, b))         # AI nélkül nem látszik (minden működik nélküle is)
        self.ai_allapot = ttk.Label(ai, text="Helyi modell: …")
        self.ai_allapot.pack(anchor="w")
        self.felugy_allapot = ttk.Label(ai, text="Külső ellenőrzés: nincs kérés", style="CardMuted.TLabel")
        self.felugy_allapot.pack(anchor="w", pady=(0, 4))
        self.g["felugy"] = ttk.Button(ai, text="Külső ellenőrzés kérése", command=self.felugyelet_ker)
        self.g["felugy"].pack(fill="x", padx=3, pady=(0, 4))
        sor = ttk.Frame(ai, style="Card.TFrame")
        sor.pack(fill="x")
        sor.columnconfigure((0, 1, 2), weight=1)
        for i, (nev, felirat, fn) in enumerate((("ai_ind", "Modell indítása", self.ai_indit),
                                                ("ai_kod", "Ismeretlen kódok besorolása", self.ai_kodok),
                                                ("ai_ossz", "Összefoglaló", self.ai_osszefoglal))):
            self.g[nev] = ttk.Button(sor, text=felirat, command=fn, padding=(6, 7))
            self.g[nev].grid(row=0, column=i, sticky="we", padx=3, pady=2)
        self.statusz = tk.StringVar(value="Válassz mérési fájlt, majd töltsd be.")
        ttk.Label(bal, textvariable=self.statusz, wraplength=380, style="Muted.TLabel").pack(fill="x", pady=10)

        jobb = ttk.Frame(lap1, padding=(0, 0, 0, 12))
        jobb.pack(side="left", fill="both", expand=True)
        self.vaszon = T.regisztral(tk.Canvas(jobb, height=330, highlightthickness=1), "vaszon")
        self.vaszon.pack(fill="both", expand=True)
        self.vaszon.bind("<Configure>", lambda e: self.rajzol())
        T.ujrarajzolo(self.rajzol)
        self.fulek = ttk.Notebook(jobb)
        self.fulek.pack(fill="both", expand=True, pady=(8, 0))

        f1 = ttk.Frame(self.fulek)
        self.fulek.add(f1, text="Pontok")
        osz = ("n", "psz", "y", "x", "z", "kod", "jelleg")
        self.tabla = ttk.Treeview(f1, columns=osz, show="headings")
        for c, t, w in zip(osz, ("Pontszám", "Mért psz.", "Y", "X", "M", "Kód", "Jelleg"), (70, 70, 100, 100, 80, 120, 200)):
            self.tabla.heading(c, text=t)
            self.tabla.column(c, width=w, anchor="w" if c in ("kod", "jelleg") else "e")
        T.ujrarajzolo(lambda: self.tabla.tag_configure("ismeretlen", background=T.SZ["rossz_sor"]))()
        T.ujrarajzolo(lambda: self.tabla.tag_configure("gyenge", foreground=T.SZ["figyelem"]))()
        sb = ttk.Scrollbar(f1, command=self.tabla.yview)
        self.tabla.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.tabla.pack(fill="both", expand=True)

        self.kodlap = ttk.Frame(self.fulek, padding=12, style="Card.TFrame")
        self.fulek.add(self.kodlap, text="Kódok")
        self.jel_txt = self._szovegful("Ellenőrző jelentés")
        self.ai_txt = self._szovegful("Összefoglaló")

    def _szovegful(self, cim):
        f = ttk.Frame(self.fulek)
        self.fulek.add(f, text=cim)
        t = T.regisztral(tk.Text(f, wrap="word", font=T.BETU["mono"], relief="flat", padx=14, pady=12,
                                 highlightthickness=0), "szoveg")
        sb = ttk.Scrollbar(f, command=t.yview)
        t.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        t.pack(fill="both", expand=True)
        return t

    def _talloz(self, k, tipus):
        kezd = os.path.dirname(self.v[k].get()) or os.path.dirname(self.v["meres"].get()) or str(HERE)
        if tipus == "mappa":
            p = filedialog.askdirectory(initialdir=kezd)
        else:
            ft = [("DXF", "*.dxf")] if tipus == "dxf" else [("Mérési fájl", "*.txt *.csv"), ("Minden fájl", "*.*")]
            p = filedialog.askopenfilename(initialdir=kezd, filetypes=ft)
        if p:
            self.v[k].set(os.path.normpath(p))
            if k == "meres":
                self.betolt()

    def _ir(self, widget, szoveg):
        widget.delete("1.0", "end")
        widget.insert("1.0", szoveg)

    def _hatter(self, uzenet, munka, kesz):
        """munka() háttérszálon; kesz(eredmény) vagy hibaüzenet a fő szálon."""
        if self.dolgozik:
            return
        self.dolgozik = True
        self.statusz.set(uzenet)
        self.config(cursor="watch")

        def fut():
            try:
                r, hiba = munka(), None
            except Exception as e:
                r, hiba = None, e
            self.sor.put(lambda: vege(r, hiba))

        def vege(r, hiba):
            self.dolgozik = False
            self.config(cursor="")
            if hiba is not None:
                self.statusz.set(f"Hiba: {hiba}")
                messagebox.showerror("Hiba", str(hiba))
            else:
                kesz(r)
        threading.Thread(target=fut, daemon=True).start()

    # ---------------------------------------------------------------- mérés betöltése
    def _formatum(self):
        return self.allapot.setdefault("meres_formatum", {"elvalaszto": "auto", "tizedes": "auto"})

    def meres_formatum(self):
        """A mérési fájl oszlopelválasztója és tizedesjele (előnézettel); a program megjegyzi."""
        import koordinata_olvaso as KO
        f = self.v["meres"].get().strip()
        if not f or not os.path.exists(f):
            messagebox.showinfo("Formátum", "Előbb válaszd ki a mérési fájlt.")
            return
        fo = self._formatum()
        v = KO.beallito_ablak(self, f, fo["elvalaszto"], fo["tizedes"], cim="Mérési fájl formátuma")
        if v is not None:
            fo["elvalaszto"], fo["tizedes"] = v
            self._ment()
            self.betolt()

    def betolt(self):
        f = self.v["meres"].get().strip()
        if not f or not os.path.exists(f):
            messagebox.showwarning("Hiányzó fájl", "Add meg a mérési fájlt.")
            return
        try:
            kezdo = int(self.v["kezdo_pontszam"].get() or 1)
            fo = self._formatum()
            self.gnss = self._gnss_minoseg(f, fo)
            self.kizar = set(self.gnss["gyenge"]) if self.gnss and self.gq_kihagy.get() else set()
            self.pts, self.a, figy = B.elemez(f, self.kod_extra, kezdo=kezdo, elvalaszto=fo["elvalaszto"],
                                              tizedes=fo["tizedes"], kizar=self.kizar)
        except Exception as e:
            messagebox.showerror("Hiba", str(e))
            return
        if not self.v["telepules"].get():
            self.v["telepules"].set(re.sub(r"[\d_\-]+", " ", Path(f).stem).strip().title())
        T = self.v["telepules"].get() or "Település"
        adat = {"telepules": T, "kelt": self.v["kelt"].get(), "hossz": sum(B.hossz2d(l) for l in self.a["lancok"])}
        if self.a["csomopontok"]:
            self.lapok = B.lapkiosztas([B.yx(c) for c in self.a["csomopontok"]])
            self.jelentes = B.ellenorzes(self.a, self.pts, adat, self.lapok, figy)
        else:
            self.lapok = []
            self.jelentes = "Nincs nyomvonal-pont a mérésben. Nézd meg a Kódok fület – az ismeretlen kódokat be kell sorolni."
        if self.gnss:
            import gnss_minoseg as GQ
            self.jelentes += "\n\nGNSS-MINŐSÉG\n" + "\n".join(GQ.jelentes_sorok(self.gnss))
        self._ir(self.jel_txt, self.jelentes)
        self._tabla()
        self._kodlap()
        self.rajzol()
        ism = sorted({p["kod"] for p in self.pts if not p["fajta"]})
        self.statusz.set(f"{len(self.pts)} mért pont, {len(self.a['csomopontok'])} számozott, "
                         f"{adat['hossz']:.1f} m, {len(self.lapok)} lap."
                         + (f"  Ismeretlen kód: {', '.join(ism)} → Kódok fül." if ism else ""))
        if ism:
            self.fulek.select(self.kodlap)

    def _gnss_minoseg(self, meres, fo):
        """A GNSS-minőség ellenőrzése: a megadott NMEA / kontroller-export, vagy a mérési fájl saját minőségi
        oszlopai alapján. Vissza: az eredmény, vagy None (nincs minőségi adat)."""
        import gnss_minoseg as GQ
        try:
            kuszob = {"pdop": float(self.gq_pdop.get().replace(",", ".") or 3),
                      "hrms": float(self.gq_hrms.get().replace(",", ".") or 0.05)}
        except ValueError:
            raise B.Hiba("A GNSS-szűrés küszöbei számok legyenek (pl. PDOP 3, RMS 0,05).")
        self.allapot["gnss_minoseg"] = {"pdop": self.gq_pdop.get(), "hrms": self.gq_hrms.get(),
                                        "kihagy": bool(self.gq_kihagy.get())}
        nyers = B.beolvas(meres, lambda m: None, self.kod_extra, fo["elvalaszto"], fo["tizedes"])
        forras = self.v["minoseg"].get().strip()
        try:
            r = GQ.ellenoriz(nyers, forras or meres, kuszob)
        except Exception as e:
            if forras:
                raise B.Hiba(f"A GNSS-minőségi adat nem olvasható: {e}")
            return None
        if not forras and len(r.get("nincs_adat", [])) == len(nyers):
            return None                                   # a mérési fájlban nincs minőségi oszlop: nincs mit jelezni
        return r

    def _tabla(self):
        self.tabla.delete(*self.tabla.get_children())
        szam = {c["meres"]: c for c in self.a["csomopontok"] if c["meres"]}
        gyenge = set((getattr(self, "gnss", None) or {}).get("gyenge", []))
        for p in self.pts:
            c = szam.get(p["psz"])
            self.tabla.insert("", "end", tags=(() if p["fajta"] else ("ismeretlen",)) + (("gyenge",) if p["psz"] in gyenge
                                                                                          else ()), values=(
                c["n"] if c else "", p["psz"], f"{p['y']:.3f}", f"{p['x']:.3f}", f"{p['z']:.3f}", p["kod"],
                c["jelleg"] if c else FAJTA_NEV.get(p["fajta"] or "", "") if p["fajta"] else "ISMERETLEN KÓD"))

    def _kodlap(self):
        for w in self.kodlap.winfo_children():
            w.destroy()
        ttk.Label(self.kodlap, text="A mérésben előforduló kódok és besorolásuk. A módosítás megmarad a következő "
                                    "mérésekhez is.").grid(row=0, column=0, columnspan=4, sticky="w", pady=(0, 6))
        self.kodvalaszto = {}
        self.kod_hasonlo = {}
        db = {}
        for p in self.pts:
            db[p["kod"]] = db.get(p["kod"], 0) + 1
        for i, (kod, n) in enumerate(sorted(db.items(), key=lambda t: (bool(B.KODOK.get(B.norm(t[0]))), t[0])), 1):
            fajta = self.kod_extra.get(kod, B.KODOK.get(B.norm(kod)))
            ttk.Label(self.kodlap, text=kod or "(üres)", width=22).grid(row=i, column=0, sticky="w")
            ttk.Label(self.kodlap, text=f"{n} pont", width=9).grid(row=i, column=1, sticky="w")
            var = tk.StringVar(value=FAJTA_NEV.get(fajta or "", "(kihagy)") if fajta is not None else "— nincs besorolva —")
            cb = ttk.Combobox(self.kodlap, textvariable=var, values=list(FAJTA_NEV.values()), state="readonly", width=28)
            cb.grid(row=i, column=2, padx=6, pady=1)
            self.kodvalaszto[kod] = var
            if fajta is None:
                h = B.hasonlo_kod(kod, self.kod_extra)
                if h:
                    self.kod_hasonlo[kod] = h
                    ttk.Label(self.kodlap, text=f"elgépelés? → {h[0]} ({FAJTA_NEV.get(h[1], h[1])})",
                              style="Figy.TLabel").grid(row=i, column=3, sticky="w")
                else:
                    ttk.Label(self.kodlap, text="ismeretlen", style="Hiba.TLabel").grid(row=i, column=3, sticky="w")
        g = ttk.Frame(self.kodlap)
        g.grid(row=len(db) + 1, column=0, columnspan=4, sticky="e", pady=8)
        if self.kod_hasonlo:
            ttk.Button(g, text=f"Hasonló kódok javítása ({len(self.kod_hasonlo)})", command=self.kod_hasonlo_elfogad
                       ).pack(side="left", padx=(0, 6))
        ttk.Button(g, text="Besorolás alkalmazása", command=self.kod_alkalmaz).pack(side="left")

    def kod_hasonlo_elfogad(self):
        """Az elgépeltnek látszó kódok besorolása a hasonló ismert kód szerint (a Besorolás alkalmazása véglegesíti)."""
        for kod, (_, fajta, _) in self.kod_hasonlo.items():
            if kod in self.kodvalaszto and fajta in FAJTA_NEV:
                self.kodvalaszto[kod].set(FAJTA_NEV[fajta])
        self.statusz.set(f"{len(self.kod_hasonlo)} elgépeltnek látszó kód besorolva a hasonló ismert kód szerint – "
                         "nézd át, majd „Besorolás alkalmazása”.")

    def kod_alkalmaz(self):
        for kod, var in self.kodvalaszto.items():
            nev = var.get()
            if nev in NEV_FAJTA and NEV_FAJTA[nev] != (B.KODOK.get(B.norm(kod)) or None):
                self.kod_extra[kod] = NEV_FAJTA[nev]
        self._ment()
        self.betolt()

    # ---------------------------------------------------------------- előnézet
    def rajzol(self):
        c = self.vaszon
        c.delete("all")
        Z = T.SZ
        if not self.pts:
            c.create_text(c.winfo_width() / 2, c.winfo_height() / 2 - 14, text="", font=("Segoe MDL2 Assets", 28),
                          fill=Z["vonal"])
            c.create_text(c.winfo_width() / 2, c.winfo_height() / 2 + 22, text="A mérés előnézete itt jelenik meg",
                          fill=Z["halvany"], font=T.BETU["alap"])
            return
        ys, xs = [p["y"] for p in self.pts], [p["x"] for p in self.pts]
        W, H, r = max(c.winfo_width(), 50), max(c.winfo_height(), 50), 24
        s = min((W - 2 * r) / max(max(ys) - min(ys), 1), (H - 2 * r) / max(max(xs) - min(xs), 1))
        ox = (W - (max(ys) - min(ys)) * s) / 2
        oy = (H - (max(xs) - min(xs)) * s) / 2

        def k(p):
            return (ox + (p[0] - min(ys)) * s, H - oy - (p[1] - min(xs)) * s)
        for i, (kp, alfa) in enumerate(getattr(self, "lapok", [])):
            sar = [k((kp[0] + d[0], kp[1] + d[1])) for d in (B.forgat(q, alfa) for q in (
                (-B.LAP_W / 2, -B.LAP_H / 2), (B.LAP_W / 2, -B.LAP_H / 2), (B.LAP_W / 2, B.LAP_H / 2),
                (-B.LAP_W / 2, B.LAP_H / 2)))]
            c.create_polygon(*[v for q in sar for v in q], outline=Z["vonal"], fill="", dash=(4, 3))
            c.create_text(*k(kp), text=str(i + 1), fill=Z["keret"], font=("Segoe UI", 20, "bold"))
        for sz in self.a["szakaszok"]:
            c.create_line(*[v for q in sz for v in k(B.yx(q))], fill=SZIN["nyomvonal"], width=2)
        for vcs in self.a["vedocsovek"]:
            c.create_line(*[v for q in vcs for v in k(B.yx(q))], fill=SZIN["vedocso"], width=4)
        for q in self.a["csomopontok"]:
            x, y = k(B.yx(q))
            if q["fajta"] in ("n1", "n2", "akna", "oszlop"):
                c.create_rectangle(x - 4, y - 4, x + 4, y + 4, outline="",
                                   fill=Z["pont"] if q["fajta"] in ("akna", "oszlop") else SZIN[q["fajta"]])
            elif q["fajta"] in ("marker", "vedocso_marker"):
                c.create_oval(x - 3, y - 3, x + 3, y + 3, fill=SZIN["marker"], outline="")
        for p in self.pts:
            if not p["fajta"]:
                x, y = k(B.yx(p))
                c.create_line(x - 4, y - 4, x + 4, y + 4, fill=Z["hiba"]); c.create_line(x - 4, y + 4, x + 4, y - 4, fill=Z["hiba"])
        jm = [("nyomvonal", SZIN["nyomvonal"]), ("védőcső", SZIN["vedocso"]), ("új N1 szekrény", SZIN["n1"]),
              ("meglévő N2 szekrény", SZIN["n2"]), ("marker", SZIN["marker"]), ("ismeretlen kód", Z["hiba"])]
        c.create_rectangle(4, 4, 150, 14 + len(jm) * 16, fill=Z["kartya2"], outline=Z["keret"])
        for i, (t, szin) in enumerate(jm):
            c.create_rectangle(10, 10 + i * 16, 20, 20 + i * 16, fill=szin, outline="")
            c.create_text(26, 15 + i * 16, text=t, anchor="w", fill=Z["szoveg"], font=T.BETU["kicsi"])
        c.create_text(W - 8, H - 8, anchor="se", fill=Z["halvany"], font=T.BETU["kicsi"],
                      text=f"szaggatott keret: A1 lap 1:{B.M}   |   É ↑")

    # ---------------------------------------------------------------- dokumentáció
    def keszit(self):
        m = {k: self.v[k].get().strip() for k, *_ in MEZOK}
        if not m["meres"] or not m["telepules"]:
            messagebox.showwarning("Hiányzó adat", "A mérési fájl és a település megadása kötelező.")
            return
        try:
            o = types.SimpleNamespace(
                meres=m["meres"], telepules=m["telepules"], projekt=m["projekt"] or None, hely=m["hely"] or None,
                munkaszam=m["munkaszam"] or "..../" + str(datetime.date.today().year),
                kelt=B.datum(m["kelt"]) if m["kelt"] else datetime.date.today(),
                kezdes=B.datum(m["kezdes"]) if m["kezdes"] else None,
                befejezes=B.datum(m["befejezes"]) if m["befejezes"] else None,
                alapterkep=m["alapterkep"] or None, kezdo_pontszam=int(m["kezdo_pontszam"] or 1),
                cso=m["cso"], vedocso=m["vedocso"], csatl_tav=2.5, sablon=str(SABLON_MAPPA), sajat_sablon=str(HERE), ki=m["ki"] or None,
                kod_extra=self.kod_extra, elvalaszto=self._formatum()["elvalaszto"], tizedes=self._formatum()["tizedes"],
                kizar=set(getattr(self, "kizar", set()) or ()))
        except ValueError as e:
            messagebox.showerror("Hibás adat", f"Dátum vagy szám formátuma hibás: {e}")
            return
        self._ment()

        def munka():
            with contextlib.redirect_stdout(io.StringIO()):
                return B.keszit(o)

        def kesz(r):
            self.eredmeny = r
            self.jelentes = r["jelentes"]
            self._ir(self.jel_txt, self.jelentes)
            self.fulek.select(2)
            self.v["ki"].set(str(r["ki"]))
            self.statusz.set(f"Kész: {r['ki']}")
        self._hatter("Dokumentáció készül… (nagy alaptérképnél 1–2 perc)", munka, kesz)

    def mappa(self):
        p = self.v["ki"].get() or (str(self.eredmeny["ki"]) if self.eredmeny else "")
        if p and os.path.isdir(p):
            os.startfile(p)
        else:
            messagebox.showinfo("Nincs mappa", "Még nincs elkészült dokumentáció.")

    def cad_megnyit(self):
        """A kész rajz megnyitása a DXF-hez rendelt programban."""
        if not self.eredmeny:
            messagebox.showinfo("Nincs rajz", "Előbb készítsd el a dokumentációt.")
            return
        try:
            os.startfile(str(self.eredmeny["dxf"]))
        except OSError as e:
            messagebox.showwarning("Megnyitás", f"Nem nyitható meg: {e}")
            return
        self.statusz.set("Megnyitás a CAD-programban…")

    # ---------------------------------------------------------------- AI
    def _ai_figyelo(self):
        def nez():
            helyi = AI.helyi_hasznalhato()
            el = ai_el() if helyi else False

            def mutat():
                self.ai_el_e = el
                if helyi:
                    szoveg, stilus = ("Helyi modell: fut", "Ok.TLabel") if el else ("Helyi modell: nem fut", "Hiba.TLabel")
                elif AI.felho_hasznalhato():
                    szoveg, stilus = "AI: felhős modell", "Ok.TLabel"
                else:
                    szoveg, stilus = "", "CardMuted.TLabel"       # nincs AI bekötve: nincs mit jelezni
                self.ai_allapot.config(text=szoveg, style=stilus)
                self.folap.ai_jelez(szoveg, "ok" if stilus == "Ok.TLabel" else ("hiba" if helyi else "halvany"))
                self.g["ai_ind"].state(["disabled"] if el or not helyi else ["!disabled"])
            self.sor.put(mutat)
        threading.Thread(target=nez, daemon=True).start()
        self.after(5000, self._ai_figyelo)

    def ai_indit(self):
        threading.Thread(target=AI.helyi_indit, daemon=True).start()
        self.statusz.set("A helyi modell indul (kb. 20 mp)…")

    def ai_kodok(self):
        if not self.pts:
            messagebox.showinfo("Nincs mérés", "Előbb tölts be egy mérést.")
            return
        ism = sorted({p["kod"] for p in self.pts if not p["fajta"] and p["kod"]})
        if not ism:
            messagebox.showinfo("Nincs teendő", "Minden mérési kód ismert.")
            return

        mod = (self.ai_el_e, felho_van())     # modell nélkül is megy: szabályalapú javaslat

        def kesz(r):
            jav, megj = r
            for kod, fajta in jav.items():
                self.kodvalaszto[kod].set(FAJTA_NEV[fajta])
            self._naplo("kod_besorolas", ism, jav, megj)
            self.fulek.select(self.kodlap)
            self.statusz.set(f"AI javaslat {len(jav)}/{len(ism)} kódra ({megj}) – nézd át, majd „Besorolás alkalmazása”.")
        self._hatter("Az ismeretlen kódok besorolása folyik…", lambda: ai_kodjavaslat(ism, *mod), kesz)

    def ai_osszefoglal(self):
        if not self.jelentes:
            messagebox.showinfo("Nincs jelentés", "Előbb tölts be egy mérést.")
            return

        mod = (False, felho_van())

        def kesz(r):
            szoveg, megj = r
            self._naplo("osszefoglalo", self.jelentes, szoveg, megj)
            self._ir(self.ai_txt, f"Összefoglaló ({megj})\nA pontos adatokat az Ellenőrző jelentés tartalmazza.\n"
                     + "-" * 70 + "\n\n" + szoveg.strip())
            self.fulek.select(3)
            self.statusz.set("Összefoglaló kész.")
        self._hatter("A jelentés összefoglalása folyik…", lambda: ai_osszefoglalo(self.jelentes, *mod), kesz)

    # ---------------------------------------------------------------- külső ellenőrzés (kérési sor)
    def felugyelet_ker(self):
        """A kódbesorolást és a jelentést az ellenőrzési sorba (felugyelet.json) teszi; egy külső ellenőrző folyamat
        bírálja el, és az ítéletet ugyanebbe a fájlba írja vissza."""
        if not self.pts:
            messagebox.showinfo("Nincs mérés", "Előbb tölts be egy mérést.")
            return
        db = {}
        for p in self.pts:
            db[p["kod"]] = db.get(p["kod"], 0) + 1
        kodok = {}
        for kod, n in db.items():
            nev = self.kodvalaszto[kod].get() if kod in getattr(self, "kodvalaszto", {}) else ""
            kodok[kod] = {"pontok_szama": n, "javasolt_fajta": NEV_FAJTA.get(nev, "NINCS BESOROLVA"),
                          "forras": "beépített tábla" if B.KODOK.get(B.norm(kod)) else "szabály / helyi modell / kezelő"}
        s = json.loads(FELUGYELET.read_text(encoding="utf-8-sig")) if FELUGYELET.exists() else {"keresek": []}
        az = datetime.datetime.now().strftime("k%Y%m%d-%H%M%S")
        s["keresek"].append({"id": az, "allapot": "var", "meres": self.v["meres"].get(),
                             "telepules": self.v["telepules"].get(), "kodok": kodok, "jelentes": self.jelentes[:12000]})
        FELUGYELET.write_text(json.dumps(s, ensure_ascii=False, indent=1), encoding="utf-8")
        self.varo_keres = az
        self.felugy_allapot.config(text=f"Külső ellenőrzés: kérés elküldve, válaszra vár ({az})",
                                   style="Figy.TLabel")
        self.statusz.set("Ellenőrzési kérés a sorban – a külső ellenőrzés ítéletére vár.")
        self._felugyelet_figyelo()

    def _felugyelet_figyelo(self):
        az = getattr(self, "varo_keres", None)
        if not az:
            return
        try:
            s = json.loads(FELUGYELET.read_text(encoding="utf-8-sig"))
            q = next((q for q in s["keresek"] if q["id"] == az), None)
        except (OSError, ValueError):
            q = None
        if not q or q["allapot"] != "kesz":
            self.after(3000, self._felugyelet_figyelo)
            return
        self.varo_keres = None
        it = q["itelet"]
        for kod, fajta in it.get("kod_javitas", {}).items():
            if kod in self.kodvalaszto and fajta in FAJTA_NEV:
                self.kodvalaszto[kod].set(FAJTA_NEV[fajta])
        jav = it.get("kod_javitas") or {}
        szoveg = (f"A külső ellenőrzés ítélete ({it['ido']}) – {'RENDBEN' if it['megfelel'] else 'JAVÍTANDÓ'}\n"
                  + "-" * 70 + f"\n\n{it['eszrevetel']}\n"
                  + ("\nKódjavítások (a Kódok fülre beírva, „Besorolás alkalmazása” gombbal lépnek életbe):\n"
                     + "\n".join(f"  {k} → {FAJTA_NEV.get(v, v)}" for k, v in jav.items()) + "\n" if jav else "")
                  + (f"\nTeendők:\n{it['osszefoglalo']}\n" if it.get("osszefoglalo") else ""))
        self._ir(self.ai_txt, szoveg)
        self.fulek.select(3)
        ok = it["megfelel"]
        self.felugy_allapot.config(text="Külső ellenőrzés: " + ("rendben" if ok else "javítandó – lásd Összefoglaló"),
                                   style="Ok.TLabel" if ok else "Hiba.TLabel")
        self.statusz.set("Megérkezett a külső ellenőrzés ítélete.")

    # ---------------------------------------------------------------- állapot
    def _ment(self):
        """Az állapot mentése – a más részek által tárolt kulcsok (téma, közmű, AI-beállítás) megmaradnak."""
        if not getattr(self, "v", None) or "meres" not in self.v:
            return                                  # a felület még épül
        self.allapot.update({"mezok": {k: self.v[k].get() for k, *_ in MEZOK}, "kod_extra": self.kod_extra,
                             "tema": self.allapot.get("tema", "vilagos"), "ai": dict(AI.CFG)})
        ALLAPOT.write_text(json.dumps(self.allapot, ensure_ascii=False, indent=2), encoding="utf-8")

    def _bezar(self):
        self._ment()
        self.destroy()


def main():
    with contextlib.suppress(Exception):            # saját ikon és csoport a tálcán (ne a Pythoné látsszon)
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("GeodeziaTervezes.Alkalmazas")
    if len(sys.argv) >= 2 and sys.argv[1] == "--eltavolitas":    # a Windows „Telepített alkalmazások” listájából
        import eltavolito
        sys.exit(eltavolito.fut(sys.argv[2:]))
    if len(sys.argv) >= 4 and sys.argv[1] == "--onteszt":
        # Önteszt ablak nélkül: GeodeziaTervezes.exe --onteszt <mérés> <kimeneti mappa> – a telepített program
        # elkészít egy teljes dokumentációt, az eredményt az onteszt.txt-be írja.
        ki = Path(sys.argv[3])
        ki.mkdir(parents=True, exist_ok=True)
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                r = B.keszit(types.SimpleNamespace(
                    meres=sys.argv[2], telepules="Önteszt", projekt=None, hely=None, munkaszam="0/0",
                    kelt=datetime.date.today(), kezdes=None, befejezes=None, alapterkep=None, kezdo_pontszam=1,
                    cso="2,LPE,40", vedocso="KPE,110,26", csatl_tav=2.5, sablon=str(SABLON_MAPPA), sajat_sablon=str(HERE), ki=str(ki),
                    kod_extra={}))
            uzenet = "OK\n" + "\n".join(sorted(p.name for p in Path(r["ki"]).iterdir()))
            # a geodéziai számítómag próbája: kis hálózat kiegyenlítése, domborzatmodell, DXF
            import geo_mag as G, geo_dtm as D, geo_io as IO
            ad = G.Adat("onteszt")
            for p, e, n, z in (("A", 0, 0, 100), ("B", 400, 100, 104), ("C", 250, 500, 98)):
                ad.beallit(p, float(e), float(n), float(z))
            for s, cel in (("A", "BCP"), ("B", "ACP"), ("C", "ABP"), ("P", "ABC")):
                a = ad.uj_allas(s, 0.0)
                S0 = {"A": (0, 0), "B": (400, 100), "C": (250, 500), "P": (150, 230)}[s]
                for c in cel:
                    T = {"A": (0, 0), "B": (400, 100), "C": (250, 500), "P": (150, 230)}[c]
                    a["mer"].append({"id": c, "hz": math.atan2(T[0] - S0[0], T[1] - S0[1]) % (2 * math.pi),
                                     "vt": math.hypot(T[0] - S0[0], T[1] - S0[1])})
            G.elozetes_koordinatak(ad)
            G.kiegyenlites_vizszintes(ad)
            hiba = math.hypot(ad.coo["P"]["E"] - 150, ad.coo["P"]["N"] - 230)
            d = D.Dtm([(p, c["E"], c["N"], c.get("Z") or 100.0) for p, c in ad.coo.items()])
            IO.dxf_ir(ad, str(ki / "geo_onteszt.dxf"), dtm=d, szintvonal=1.0)
            uzenet += f"\nGEO {'OK' if hiba < 1e-4 else 'HIBA'} (kiegyenlítés eltérése {hiba:.6f} m, {len(d.t)} háromszög)"
            # a beépített segédprogramok motorjai (a csomagolásból ne maradjon ki függőség)
            import md_motor, pdf_lap, pdf_motor
            for p in ("Műszaki_leírás.docx",):
                md = md_motor.konvertal(SABLON_MAPPA / p)
                uzenet += f"\nMD-Word {'OK' if len(md) > 50 else 'HIBA'} ({len(md)} karakter)"
            pdf = ki / "onteszt.pdf"
            pdf_motor.uj_szoveges_pdf(str(pdf), ["Onteszt PDF szoveg"])
            md = md_motor.konvertal(pdf)
            uzenet += f"\nMD-PDF {'OK' if 'Onteszt' in md else 'HIBA'}"
            uzenet += f"\nPDF-tomorites {'OK' if len(pdf_lap.tomoritett(str(pdf))) > 100 else 'HIBA'}"
            import ezdxf as _ez, kozmu_keresztezes as KK
            dk = _ez.new()
            dk.modelspace().add_lwpolyline([(650000, 237000), (650100, 237000)], dxfattribs={"layer": "T_ALEP_CSO"})
            dk.modelspace().add_line((650040, 236950), (650040, 237050), dxfattribs={"layer": "GAZ_NAGYKOZEP_NYOMAS"})
            rk = KK.keres(dk, ["T_ALEP_CSO"], KK.kozmu_retegek({"GAZ_NAGYKOZEP_NYOMAS": {"vonal": 1}}), kezdo=(650000, 237000))
            jo = [p["nev"] for p in rk["pontok"]] == ["GAZ_1", "GAZ_VT_1", "GAZ_VT_2"] and \
                abs(rk["vt"][0]["E"] - 650020) < 1e-6 and abs(rk["vt"][1]["E"] - 650060) < 1e-6
            uzenet += f"\nKERESZTEZES {'OK' if jo else 'HIBA'} ({[p['nev'] for p in rk['pontok']]})"
            import ekozmu, glob as _g
            minta = _g.glob(str(HERE / "tests" / "kozmu_minta" / "**" / "*.zip"), recursive=True)
            if minta and (PROG / "kozmu_szabalyok" / "szabalyok.json").exists():
                ekozmu.CONFIG_MAPPA = str(PROG / "kozmu_szabalyok")
                r = ekozmu.konvertal(minta[0], str(ki / "kozmu_onteszt.dxf"), {"hi_szolgaltatonkent": True}, naplo=lambda s: None)
                uzenet += f"\nKOZMU {'OK' if r['elemek'] > 0 and not r['elteres'] else 'HIBA'} ({r['elemek']} elem)"
            from eing import allomany as EA, ellenor as EC, minta as EM, valtozas as EV, vazrajz as EZ
            ea = EA.Allomany.bajtokbol(EM.keszit())
            EV.Szerkeszto(ea).felosztas(ea.foldreszlet("102"), [[(553030.0, 185999.0), (553030.0, 186051.0)]])
            eh = [x for x in EC.ellenoriz(ea) if x.szint == "hiba"]
            ea.ment(str(ki / "eing_onteszt.gml"))
            EZ.keszit(ea, str(ki / "eing_vazrajz_onteszt.pdf"), {"keszito": "Önteszt", "valtozas": "Telekfelosztás"})
            uzenet += f"\nEING {'OK' if not eh else 'HIBA'} ({len(ea.objektumok)} objektum, {len(eh)} hiba, XSD {EA.S.VERZIO})"
        except Exception:
            import traceback
            uzenet = "HIBA\n" + traceback.format_exc()
        (ki / "onteszt.txt").write_text(uzenet + f"\nsablon: {SABLON_MAPPA}\nadatmappa: {HERE}\n", encoding="utf-8")
        return
    try:
        app = App()
        if len(sys.argv) >= 2 and sys.argv[1] == "--geo":       # GeodeziaTervezes.exe --geo [állományok]: a Geodéziai számítások fül
            app.folap.select(1)
            if sys.argv[2:]:
                app.after(300, lambda: app.geo.megnyit(sys.argv[2:]))
        if len(sys.argv) >= 2 and sys.argv[1] == "--kituzes":   # GeodeziaTervezes.exe --kituzes [rajz.dxf|dwg]: a Kitűzés előkészítés fül
            app.folap.select(2)
            if sys.argv[2:]:
                app.after(300, lambda: app.kit.betolt(sys.argv[2]))
        if len(sys.argv) >= 2 and sys.argv[1] == "--eing":      # GeodeziaTervezes.exe --eing [adatszolgaltatas.gml]: E-ING fül
            app.folap.select(8)
            if sys.argv[2:]:
                app.after(300, lambda: app.eing.megnyit(sys.argv[2]))
        for i, kapcs in ((3, "--kozmu"), (4, "--utcakep"), (5, "--pdf"), (6, "--md"), (7, "--ai")):    # GeodeziaTervezes.exe --kozmu|--utcakep|--pdf
            if len(sys.argv) >= 2 and sys.argv[1] == kapcs:
                app.folap.select(i)
                if kapcs == "--pdf" and sys.argv[2:]:
                    app.after(300, lambda: app.pdf.megnyit(sys.argv[2]))
                if kapcs == "--md" and sys.argv[2:]:
                    app.after(300, lambda: app.md._hozzaad(sys.argv[2:]))
                if kapcs == "--kozmu" and sys.argv[2:]:
                    app.after(300, lambda: app.kozmu._hozzaad(sys.argv[2:]))
        app.mainloop()
    except Exception:
        # ablakos módban nincs konzol: a hibát naplóba írjuk és ablakban is megmutatjuk
        import traceback
        naplo = HERE / "bemeres_app_hiba.log"
        with contextlib.suppress(OSError):
            naplo.write_text(traceback.format_exc(), encoding="utf-8")
        with contextlib.suppress(Exception):
            messagebox.showerror("Bemérési dokumentáció – hiba",
                                 f"Az alkalmazás hibával leállt.\nRészletek: {naplo}\n\n{traceback.format_exc()[-600:]}")
        raise


if __name__ == "__main__":
    main()
