# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""„Fotódokumentáció” modul (Geodéziai csomag): a terepi fényképek helyadata (EXIF GPS) EOV-ba számolva, párosítva a
legközelebbi bemért ponttal; kimenet: fényképes melléklet PDF-ben és DOCX-ben, fotójelek a rajzba (DXF).
A motor: foto_dok; a felületi elemek közösek a Tervezés modullal (tervezes_lap)."""
from tkinter import ttk

import tervezes_lap as TL


class _Egyfulu(ttk.Frame):
    """Egyetlen fül: a tartalom közvetlenül a modul lapjára kerül (nincs fülsor)."""
    def add(self, keret, text=""):
        keret.pack(fill="both", expand=True)


class FotoLap(TL.TervezesLap):
    def __init__(self, szulo, app, adatmappa):
        ttk.Frame.__init__(self, szulo)
        from pathlib import Path
        import tkinter as tk
        self.app, self.adatmappa = app, Path(adatmappa)
        self.dolgozik = False
        self.nb = _Egyfulu(self)
        self.nb.pack(fill="both", expand=True)
        self.allapot = tk.StringVar(value="Válassza ki a helyadatot (GPS) tartalmazó fényképeket, és ha van, a bemért "
                                          "pontok fájlját.")
        ttk.Label(self, textvariable=self.allapot, style="Muted.TLabel", wraplength=1100).pack(fill="x", pady=(6, 0))
        self._foto_ful()

    def _all(self):
        a = getattr(self.app, "allapot", None)
        if a is None:
            self._sajat = getattr(self, "_sajat", {})
            return self._sajat
        return a.setdefault("fotodok", {})
