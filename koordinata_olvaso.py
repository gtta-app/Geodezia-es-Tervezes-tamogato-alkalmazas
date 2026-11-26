# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Koordinátajegyzékek és mérési szövegfájlok sorainak felbontása: választható oszlopelválasztó és tizedesjel,
automatikus felismeréssel – úgy, hogy a tizedes rész soha ne vesszen el.

Elválasztó: pontosvessző, tabulátor, vessző, szóköz (egy vagy több). Tizedesjel: pont vagy vessző.
Automatikus felismerés: a sorok többségében előforduló pontosvessző / tabulátor dönt; ha csak vessző van, a program
megnézi, hogy a vessző tizedesjel-e (pl. „650123,45 237456,78”: szóközzel tagolt, tizedesvesszős sor), vagy oszlop-
elválasztó (pl. „1,650123.45,237456.78”). Ha a vessző egyszerre elválasztó és tizedesjel („1,650123,45,237456,78”),
a nagy (legalább 5 jegyű) egész rész és az utána következő 1–4 jegyű rész összetartozik."""
import re

ELVALASZTOK = {"Automatikus": "auto", "Pontosvessző ( ; )": ";", "Tabulátor": "\t", "Vessző ( , )": ",",
               "Szóköz": " "}
TIZEDESEK = {"Automatikus": "auto", "Pont ( . )": ".", "Vessző ( , )": ","}
_TIZ_VESSZO = re.compile(r"^[+-]?\d+,\d+$")
_TIZ_PONT = re.compile(r"^[+-]?\d+\.\d+$")


def felismer(sorok, elvalaszto="auto", tizedes="auto"):
    """Az elválasztó és a tizedesjel a sorok alapján (a megadott, nem automatikus értéket megtartja).
    Vissza: (elválasztó, tizedesjel) – az elválasztó ' ' a tetszőleges szóközre/tabulátorra."""
    minta = [s for s in sorok if s.strip() and not s.lstrip().startswith(("#", "//"))][:80]
    if elvalaszto == "auto":
        elvalaszto = " "
        for e in (";", "\t"):
            if minta and sum(1 for s in minta if e in s) >= max(1, 0.6 * len(minta)):
                elvalaszto = e
                break
        else:
            vesszos = [s for s in minta if "," in s]
            # szóközzel tagolt sor, ahol a 2. és 3. mező szám: a vessző (pl. a kód oszlopban) nem elválasztó
            szokozos = sum(1 for s in minta if len(s.split()) >= 3
                           and all(_szam_e(m, "auto") or _TIZ_VESSZO.match(m) for m in s.split()[1:3]))
            if minta and szokozos >= max(1, 0.6 * len(minta)):
                vesszos = []
            if vesszos and len(vesszos) >= max(1, 0.6 * len(minta)):
                # vessző: elválasztó, ha a szóközzel bontott mezők nem tizedesvesszős számok
                tiz_db = sum(1 for s in vesszos for m in s.split() if _TIZ_VESSZO.match(m))
                mezo_db = sum(len(s.split()) for s in vesszos)
                if not (tiz_db and tiz_db >= 0.3 * mezo_db and all(len(s.split()) >= 3 for s in vesszos[:10])):
                    elvalaszto = ","
    if tizedes == "auto":
        mezok = [m.strip().strip('"') for s in minta for m in bont(s, elvalaszto, None)]
        v = sum(1 for m in mezok if _TIZ_VESSZO.match(m))
        p = sum(1 for m in mezok if _TIZ_PONT.match(m))
        tizedes = "," if v > p else "."
        if elvalaszto == "," and p == 0 and _vesszo_parok(minta):
            tizedes = ","
    return elvalaszto, tizedes


_EGESZ = re.compile(r"^[+-]?\d+$")
_TORT = re.compile(r"^\d{1,4}$")


def _szamblokk(mezok):
    """A pontszám utáni, csak egész számokból álló mezők (a vesszővel szétvágott koordináták)."""
    blokk = []
    for m in mezok[1:]:
        if not _EGESZ.match(m):
            break
        blokk.append(m)
    return blokk


def _parok(mezok):
    """Vesszővel szétvágott sor: a pontszám utáni számblokk egész + tört rész párokból áll-e (legalább két pár,
    minden második mező 1–4 jegyű). Páratlan blokknál az utolsó mező pár nélküli (pl. tizedes nélküli magasság)."""
    blokk = _szamblokk(mezok)
    n = len(blokk) // 2
    return n >= 2 and all(_TORT.match(blokk[2 * k + 1]) for k in range(n))


def _vesszo_parok(minta):
    """Vesszővel tagolt fájlban a sorok többsége tizedesvesszős párokból áll-e."""
    sorok = [[x.strip().strip('"') for x in s.strip().split(",")] for s in minta[:40]]
    return bool(sorok) and sum(1 for d in sorok if _parok(d)) >= max(1, 0.6 * len(sorok))


def bont(sor, elvalaszto, tizedes=None):
    """Egy sor mezői. Vessző-elválasztó + vessző-tizedesjel esetén a nagy egész és a tört rész újra összeáll."""
    sor = sor.strip()
    mezok = _darabol(sor, elvalaszto)
    if len(mezok) < 3:                                 # soronként eltérő elválasztó: a többi is kipróbálva
        for e in (";", "\t", " ") + ((",",) if tizedes != "," else ()):
            if e != elvalaszto and len(_darabol(sor, e)) >= 3:
                mezok, elvalaszto = _darabol(sor, e), e
                break
    if elvalaszto == "," and tizedes == ",":
        mezok = [m.strip().strip('"') for m in mezok]
        blokk = _szamblokk(mezok)
        ki, i = mezok[:1], 0
        while i < len(blokk):                          # helyzet szerinti párosítás: egész rész + tört rész
            if i + 1 < len(blokk) and _TORT.match(blokk[i + 1]):
                ki.append(blokk[i] + "," + blokk[i + 1])
                i += 2
            else:
                ki.append(blokk[i])
                i += 1
        mezok = ki + mezok[1 + len(blokk):]
    return [m.strip().strip('"') for m in mezok]


def _darabol(sor, elvalaszto):
    if elvalaszto in (" ", None):
        return sor.split()
    return [x.strip() for x in sor.split(elvalaszto)]


def szam(s, tizedes="auto"):
    """Szám a mezőből a tizedesjel szerint (ezres tagolás nélkül). ValueError, ha nem szám."""
    s = re.sub(r"[\s\u00a0\u202f']", "", str(s))     # ezres tagolás: szóköz, nem törő szóköz, aposztróf
    if tizedes == ",":
        s = s.replace(".", "").replace(",", ".") if s.count(",") == 1 and "." in s else s.replace(",", ".")
    elif tizedes == "auto" and "," in s and "." not in s:
        s = s.replace(",", ".")
    return float(s)


def tablazat(szoveg, elvalaszto="auto", tizedes="auto"):
    """A szöveg sorai mezőkre bontva. Vissza: (sorok, elválasztó, tizedesjel)."""
    sorok = [s for s in szoveg.splitlines() if s.strip()]
    e, t = felismer(sorok, elvalaszto, tizedes)
    return [bont(s, e, t) for s in sorok], e, t


def szoveg_olvas(ut):
    for enc in ("utf-8-sig", "cp1250"):
        try:
            with open(ut, encoding=enc) as f:
                return f.read()
        except UnicodeDecodeError:
            continue
    with open(ut, encoding="latin-1") as f:
        return f.read()


def nev(ertek, szotar):
    return next((k for k, v in szotar.items() if v == ertek), "Automatikus")


# ------------------------------------------------------------------ beállítóablak előnézettel
def beallito_ablak(szulo, ut, elvalaszto="auto", tizedes="auto", cim="Koordinátajegyzék beolvasása"):
    """Oszlopelválasztó és tizedesjel kiválasztása a fájl első sorainak előnézetével.
    Vissza: (elválasztó, tizedesjel) vagy None (mégse)."""
    import tkinter as tk
    from tkinter import ttk
    szoveg = szoveg_olvas(ut)
    minta = [s for s in szoveg.splitlines() if s.strip()][:80]    # a felismerés ugyanannyi sorból, mint a beolvasás
    sorok = minta[:15]
    w = tk.Toplevel(szulo)
    w.title(cim)
    w.transient(szulo.winfo_toplevel())
    f = ttk.Frame(w, padding=12)
    f.pack(fill="both", expand=True)
    ev = tk.StringVar(value=nev(elvalaszto, ELVALASZTOK))
    tv_ = tk.StringVar(value=nev(tizedes, TIZEDESEK))
    s = ttk.Frame(f)
    s.pack(fill="x")
    ttk.Label(s, text="Oszlopelválasztó").pack(side="left")
    ttk.Combobox(s, textvariable=ev, values=list(ELVALASZTOK), state="readonly", width=20).pack(side="left", padx=(6, 18))
    ttk.Label(s, text="Tizedesjel").pack(side="left")
    ttk.Combobox(s, textvariable=tv_, values=list(TIZEDESEK), state="readonly", width=14).pack(side="left", padx=6)
    info = ttk.Label(f, style="Muted.TLabel")
    info.pack(anchor="w", pady=(8, 4))
    tabla = ttk.Treeview(f, show="headings", height=12)
    tabla.pack(fill="both", expand=True)
    eredmeny = {"v": None}

    def frissit(*_):
        e, t = felismer(minta, ELVALASZTOK[ev.get()], TIZEDESEK[tv_.get()])
        resz = [bont(x, e, t) for x in sorok]
        n = max((len(r) for r in resz), default=0)
        tabla.configure(columns=[str(i) for i in range(n)])
        for i in range(n):
            tabla.heading(str(i), text=f"{i + 1}. oszlop")
            tabla.column(str(i), width=110, anchor="w")
        tabla.delete(*tabla.get_children())
        for r in resz:
            tabla.insert("", "end", values=r)
        szamok = sum(1 for r in resz for m in r[1:4] if _szam_e(m, t))
        info.config(text=f"Felismerve: elválasztó {nev(e, ELVALASZTOK).lower() if e != ' ' else 'szóköz'}, "
                         f"tizedesjel {'vessző' if t == ',' else 'pont'} · {len(resz)} sor, {n} oszlop · "
                         f"{szamok} szám az első koordinátaoszlopokban")
        eredmeny["felismert"] = (e, t)
    ev.trace_add("write", frissit)
    tv_.trace_add("write", frissit)
    frissit()
    g = ttk.Frame(f)
    g.pack(anchor="w", pady=(10, 0))

    def ok():
        eredmeny["v"] = (ELVALASZTOK[ev.get()], TIZEDESEK[tv_.get()])
        w.destroy()
    ttk.Button(g, text="Beolvasás", style="Accent.TButton", command=ok).pack(side="left")
    ttk.Button(g, text="Mégse", command=w.destroy).pack(side="left", padx=6)
    w.grab_set()
    w.wait_window()
    return eredmeny["v"]


def _szam_e(m, t):
    try:
        szam(m, t)
        return True
    except ValueError:
        return False
