# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""A program jelvénye (Geodézia és Tervezés támogató alkalmazás): kék tervrajz-háttér (rácsvonalak) előtt fehér háromlábú műszerállvány mérőműszerrel – a
geodézia –, mögötte narancssárga tervezett nyomvonal töréspontokkal – a tervezés. Egy helyen rajzolva: a kezdőlap,
a telepítő és az ikon is ezt használja (Tk vászonra vagy PIL-képre)."""
import os

HATTER = "#1c4f8c"          # tervrajzkék
RACS = "#2f66a6"            # a tervrajz rácsa
MUSZER = "#ffffff"
LENCSE = "#1c4f8c"
NYOMVONAL = "#f39c25"       # tervezett nyomvonal

# 0..100 egységes koordinátákban
_RACS = [((0, 25), (100, 25)), ((0, 50), (100, 50)), ((0, 75), (100, 75)),
         ((25, 0), (25, 100)), ((50, 0), (50, 100)), ((75, 0), (75, 100))]
_NYOMVONAL = [(10, 58), (30, 40), (62, 44), (90, 18)]       # töréspontos tervezett vonal
_LABAK = [((50, 52), (27, 90)), ((50, 52), (50, 92)), ((50, 52), (73, 90))]
_FEJ = (37, 30, 63, 52)                                    # a műszer teste
_TALP = (40, 50, 60, 56)                                   # a műszer talpa
_LENCSE = (50, 41, 6)                                      # távcső: középpont és sugár


def _p(pts, x, y, m):
    return [(x + px * m / 100, y + py * m / 100) for px, py in pts]


def vaszonra(c, x, y, meret, hatter=HATTER, kerekites=True):
    """Rajzolás Tk vászonra a (x, y) bal felső saroktól meret×meret területre."""
    m = meret
    r = m * 0.18 if kerekites else 0
    if r:
        for cx, cy in ((x + r, y + r), (x + m - r, y + r), (x + r, y + m - r), (x + m - r, y + m - r)):
            c.create_oval(cx - r, cy - r, cx + r, cy + r, fill=hatter, outline="")
        c.create_rectangle(x + r, y, x + m - r, y + m, fill=hatter, outline="")
        c.create_rectangle(x, y + r, x + m, y + m - r, fill=hatter, outline="")
    else:
        c.create_rectangle(x, y, x + m, y + m, fill=hatter, outline="")
    lap = lambda pts: [v for p in _p(pts, x, y, m) for v in p]
    if m >= 40:
        for a, b in _RACS:
            c.create_line(*lap([a, b]), fill=RACS, width=1)
    c.create_line(*lap(_NYOMVONAL), fill=NYOMVONAL, width=max(1.5, m * 0.05), capstyle="round", joinstyle="round")
    rp = m * 0.045
    for q in _p(_NYOMVONAL[1:-1], x, y, m):
        c.create_oval(q[0] - rp, q[1] - rp, q[0] + rp, q[1] + rp, fill=NYOMVONAL, outline=hatter, width=max(1, m * 0.02))
    for a, b in _LABAK:
        c.create_line(*lap([a, b]), fill=MUSZER, width=max(1.5, m * 0.05), capstyle="round")
    (x0, y0), (x1, y1) = _p([_TALP[:2], _TALP[2:]], x, y, m)
    c.create_rectangle(x0, y0, x1, y1, fill=MUSZER, outline="")
    (x0, y0), (x1, y1) = _p([_FEJ[:2], _FEJ[2:]], x, y, m)
    c.create_rectangle(x0, y0, x1, y1, fill=MUSZER, outline="")
    (lx, ly), = _p([_LENCSE[:2]], x, y, m)
    lr = _LENCSE[2] * m / 100
    c.create_oval(lx - lr, ly - lr, lx + lr, ly + lr, fill=LENCSE, outline="")


def kep(meret=256, hatter=HATTER):
    """A jelvény PIL-képként (élsimítással: négyszeres méretben rajzolva, majd kicsinyítve)."""
    from PIL import Image, ImageDraw
    n = meret * 4
    im = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    maszk = Image.new("L", (n, n), 0)
    ImageDraw.Draw(maszk).rounded_rectangle((0, 0, n - 1, n - 1), radius=int(n * 0.18), fill=255)
    alap = Image.new("RGBA", (n, n), hatter)
    d = ImageDraw.Draw(alap)
    s = lambda pts: _p(pts, 0, 0, n)
    if meret >= 40:
        for a, b in _RACS:
            d.line(s([a, b]), fill=RACS, width=max(2, int(n * 0.008)))
    d.line(s(_NYOMVONAL), fill=NYOMVONAL, width=max(2, int(n * 0.05)), joint="curve")
    rp = n * 0.045
    for q in s(_NYOMVONAL[1:-1]):
        d.ellipse((q[0] - rp, q[1] - rp, q[0] + rp, q[1] + rp), fill=NYOMVONAL, outline=hatter,
                  width=max(1, int(n * 0.02)))
    for a, b in _LABAK:
        d.line(s([a, b]), fill=MUSZER, width=max(2, int(n * 0.05)))
    d.rectangle(s([_TALP[:2], _TALP[2:]]), fill=MUSZER)
    d.rounded_rectangle(s([_FEJ[:2], _FEJ[2:]]), radius=int(n * 0.03), fill=MUSZER)
    (lx, ly), = s([_LENCSE[:2]])
    lr = _LENCSE[2] * n / 100
    d.ellipse((lx - lr, ly - lr, lx + lr, ly + lr), fill=LENCSE)
    im.paste(alap, (0, 0), maszk)
    return im.resize((meret, meret), Image.LANCZOS)


def ico(ut):
    """Többméretű Windows-ikon (a kis méretek rács nélkül, hogy élesek maradjanak)."""
    meretek = [16, 24, 32, 48, 64, 128, 256]
    kepek = [kep(m) for m in meretek]
    kepek[-1].save(ut, format="ICO", sizes=[(m, m) for m in meretek], append_images=kepek[:-1])
    return ut


def ablak_ikon(gyoker, ico_ut=None):
    """A program ikonja a gyökérablakon és MINDEN később nyíló ablakon (párbeszédablakok, súgó, visszajelzés…).
    Az .ico fájl (ha van) a címsorhoz és a tálcához; mellé a beépített jelvényből képikon is – így forrásból futtatva,
    .ico nélkül sem a Tk alapértelmezett ikonja látszik. Vissza: a képikonok (hivatkozásként meg kell tartani)."""
    import tkinter as tk
    if ico_ut and os.path.exists(str(ico_ut)):
        try:
            gyoker.iconbitmap(default=str(ico_ut))
        except tk.TclError:
            pass
    kepek = []
    try:
        from PIL import ImageTk
        kepek = [ImageTk.PhotoImage(kep(m), master=gyoker) for m in (64, 32, 16)]
        gyoker.iconphoto(True, *kepek)
    except Exception:                          # képikon nélkül is működik (az .ico marad)
        kepek = []
    gyoker._ablak_ikonok = kepek
    return kepek
