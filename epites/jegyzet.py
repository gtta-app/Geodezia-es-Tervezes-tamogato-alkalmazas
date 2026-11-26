# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""A VALTOZASOK.md adott verzióhoz tartozó szakasza (a kiadás leírásához).
Használat: python epites/jegyzet.py <verzió>"""
import re, sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
t = (Path(__file__).resolve().parent.parent / "VALTOZASOK.md").read_text(encoding="utf-8")
m = re.search(r"^## " + re.escape(sys.argv[1]) + r"\b.*?$(.*?)(?=^## |\Z)", t, re.M | re.S)
sys.stdout.write(m.group(1).strip() if m else "")
