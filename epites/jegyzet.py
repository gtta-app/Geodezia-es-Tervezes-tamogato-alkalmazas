# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""A VALTOZASOK.md adott verzióhoz tartozó szakasza (a kiadás leírásához), a telepítési megjegyzéssel.
Használat: python epites/jegyzet.py <verzió>"""
import re, sys
from pathlib import Path

MEGJEGYZES = """

### Telepítés

A telepítő nincs kódaláírással ellátva, ezért első indításkor a Windows SmartScreen figyelmeztethet („A Windows
megvédte a számítógépet”): „További információ” → „Futtatás mindenképp”. A letöltött fájl az alábbi
ellenőrzőösszeggel ellenőrizhető: `Get-FileHash <fájl> -Algorithm SHA256`. A programon belüli frissítésnél ez a
figyelmeztetés nem jelenik meg."""

ALAIRT = """

### Telepítés

A telepítő és a program aláírt. Free code signing provided by SignPath.io, certificate by SignPath Foundation – lásd a
README „Code signing policy” szakaszát. A letöltött fájl az alábbi ellenőrzőösszeggel is ellenőrizhető:
`Get-FileHash <fájl> -Algorithm SHA256`."""

if "--alairt" in sys.argv:
    MEGJEGYZES = ALAIRT
sys.stdout.reconfigure(encoding="utf-8")
t = (Path(__file__).resolve().parent.parent / "VALTOZASOK.md").read_text(encoding="utf-8")
m = re.search(r"^## " + re.escape(sys.argv[1]) + r"\b.*?$(.*?)(?=^## |\Z)", t, re.M | re.S)
sys.stdout.write(m.group(1).strip() + MEGJEGYZES if m else "")
