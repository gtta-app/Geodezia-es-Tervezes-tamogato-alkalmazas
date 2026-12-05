# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Érthető hibaüzenetek: a nyers rendszerüzenetet („[Errno 13] Permission denied: '…\\x.xlsx'”, „[WinError 32] …”)
magyar, teendőt mondó szövegre cseréli. A leggyakoribb eset: a kimeneti fájl (Word, Excel, DXF, PDF) nyitva van egy
másik programban, ezért nem írható felül.

telepit() után a program minden üzenetablaka (messagebox) így jeleníti meg a hibákat."""
import os
import re

_NYITVA = ("valószínűleg nyitva van egy másik programban (pl. Word, Excel, CAD-program, PDF-olvasó), vagy a mappához "
           "nincs írási joga. Zárja be a fájlt, majd próbálja újra.")
_MINTAK = (
    # Python: [Errno 13] Permission denied: 'C:\\…\\x.docx'   /   [WinError 32] … : 'C:\\…'
    re.compile(r"\[(?:Errno 13|WinError (?:5|32|33))\][^'\"\n]*?['\"]([^'\"\n]+)['\"]"),
    # PDF-motor: cannot open/remove/create file 'C:\…\x.pdf': Permission denied
    re.compile(r"(?:code=\d+:\s*)?cannot (?:open|remove|create|rename) file ['\"]([^'\"\n]+)['\"]: Permission denied",
               re.I),
)
_NINCS = re.compile(r"\[(?:Errno 2|WinError (?:2|3))\][^'\"\n]*?['\"]([^'\"\n]+)['\"]")
_NEV_NELKUL = re.compile(r"\[(?:Errno 13|WinError (?:5|32|33))\][^\n]*|Permission denied", re.I)


def _fajlnev(ut):
    return os.path.basename(ut.replace("\\\\", "\\").rstrip("\\/")) or ut


def barati(szoveg):
    """A szövegben lévő nyers „nem írható / foglalt fájl” hibát érthető mondatra cseréli; más szöveget nem módosít."""
    if not isinstance(szoveg, str) or not szoveg:
        return szoveg
    s = szoveg
    for m in _MINTAK:
        s = m.sub(lambda t: f"A(z) „{_fajlnev(t.group(1))}” fájl nem írható: {_NYITVA}", s)
    if s == szoveg:
        s = _NEV_NELKUL.sub(f"A fájl nem írható: {_NYITVA}", s)
    # nem található fájl, sérült ZIP – probléma + megoldás
    s = _NINCS.sub(lambda t: f"A(z) „{_fajlnev(t.group(1))}” fájl nem található. Megoldás: ellenőrizd, hogy nincs-e "
                             f"áthelyezve vagy törölve, és válaszd ki újra.", s)
    s = re.sub(r"File is not a zip file", "A fájl sérült, vagy nem ZIP-csomag. Megoldás: töltsd le újra, és várd "
                                           "meg, amíg a letöltés teljesen befejeződik.", s)
    return s


def szoveg(e):
    """Kivétel → érthető szöveg."""
    return barati(str(e))


_KESZ = False


def telepit():
    """A messagebox üzenetablakait egyszer becsomagolja (a szöveg és a részletek érthetővé alakítva)."""
    global _KESZ
    if _KESZ:
        return
    from tkinter import messagebox
    for nev in ("showerror", "showwarning", "showinfo", "askyesno", "askokcancel", "askyesnocancel", "askretrycancel"):
        eredeti = getattr(messagebox, nev, None)
        if eredeti is None:
            continue

        def csomag(title=None, message=None, *a, _eredeti=eredeti, **k):
            if "detail" in k:
                k["detail"] = barati(k["detail"])
            return _eredeti(title, barati(message), *a, **k)
        csomag.__wrapped__ = eredeti
        setattr(messagebox, nev, csomag)
    _KESZ = True
