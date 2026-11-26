# -*- coding: utf-8 -*-
# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Az alkalmazás ikonjának előállítása (geodezia_tervezes.ico) a jelvényből (logo.py)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import logo

logo.ico(sys.argv[1])
print("ikon:", sys.argv[1])
