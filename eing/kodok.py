# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""E-ING kódlisták (a GML 2.8 szabványleírás mellékleteiből, eing_kodok.json; előállítja:
eing_forras/kodlista_keszit.py)."""
import json, os, unicodedata

_K = None


def _k():
    global _K
    if _K is None:
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "eing_kodok.json"), encoding="utf-8") as f:
            _K = json.load(f)
    return _K


def _int_kulcs(nev):
    return {int(k): v for k, v in _k()[nev].items()}


def obj_fels():
    return _k()["obj_fels"]


def tipus_obj_fels(tipus):
    return _k()["tipus_obj_fels"].get(tipus, [])


def retegek():
    return _int_kulcs("retegek")


def fekvesek():
    return _int_kulcs("fekves")


def jogi_statuszok():
    return _int_kulcs("jogi_statusz")


def muvelesi_agak():
    return _int_kulcs("muvelesi_ag")


def minosegi_osztalyok():
    return _int_kulcs("minosegi_osztaly")


def telepulesek():
    return _k()["telepulesek"]


def telepules_nev(tid):
    return next((n for n, i in telepulesek().items() if i == tid), None)


def telepules_keres(szoveg):
    def norm(s):
        return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn")
    s = norm(szoveg)
    return sorted((n for n in telepulesek() if norm(n).startswith(s)), key=len)


KIVETT = 4557
NEM_ERTELMEZETT_MINOSEG = 7545
NEM_ISMERT_MUVAG = 1000001970          # technikai kód – változási állományban nem adható vissza
NEM_TERMOFOLD = {4555, 4557}           # halastó, kivett: a minőségi osztály „nem értelmezett” (erdőnél is az)
ERDO = 4552
FEKVES_BEL, FEKVES_KUL, FEKVES_ZART = 3719, 3720, 3721
# a 8/2018. (VI. 29.) AM rendelet 18. § (2) szerinti művelésiág-rövidítések
MUVAG_ROVID = {4561: "Sz", 4560: "R", 4558: "L", 4562: "Sző", 4556: "K", 4554: "Gy", 4559: "N", 4552: "E",
               4553: "Ft", 4555: "Ht", 4557: "kivett"}


def minoseg_szam(kod):
    """1000001503 → 3; nem értelmezett → None"""
    n = minosegi_osztalyok().get(kod, "")
    return int(n.split()[0]) if n[:1].isdigit() else None
