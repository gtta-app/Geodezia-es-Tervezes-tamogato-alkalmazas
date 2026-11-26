# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""A rajzlap aktuális nézetének exportja: SVG (vektoros, a vásznon látható elemekből), PNG (képernyőkép), és PNG
másolása a vágólapra (Word, e-mail, más programok beillesztéséhez). A kimenetbe csak a rajz kerül."""
import base64, io
from xml.sax.saxutils import escape


def _szin(v, szin):
    if not szin:
        return "none"
    try:
        r, g, b = (x // 257 for x in v.winfo_rgb(szin))
        return f"#{r:02x}{g:02x}{b:02x}"
    except Exception:
        return "none"


def svg(vaszon, ut):
    """A vászon elemei SVG-ben (vonal, sokszög, ellipszis, téglalap, szöveg, kép)."""
    v = vaszon
    w, h = v.winfo_width(), v.winfo_height()
    ki = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">',
          f'<rect x="0" y="0" width="{w}" height="{h}" fill="{_szin(v, v.cget("bg"))}"/>']
    for i in v.find_all():
        t = v.type(i)
        c = v.coords(i)
        opt = lambda k: v.itemcget(i, k)
        try:
            if t == "line" and len(c) >= 4:
                pts = " ".join(f"{c[k]:.1f},{c[k + 1]:.1f}" for k in range(0, len(c), 2))
                dash = opt("dash")
                ki.append(f'<polyline points="{pts}" fill="none" stroke="{_szin(v, opt("fill"))}" '
                          f'stroke-width="{float(opt("width") or 1):.1f}"'
                          + (f' stroke-dasharray="{dash.replace(" ", ",")}"' if dash else "") + "/>")
            elif t == "polygon" and len(c) >= 6:
                pts = " ".join(f"{c[k]:.1f},{c[k + 1]:.1f}" for k in range(0, len(c), 2))
                ki.append(f'<polygon points="{pts}" fill="{_szin(v, opt("fill"))}" stroke="{_szin(v, opt("outline"))}" '
                          f'stroke-width="{float(opt("width") or 1):.1f}"/>')
            elif t in ("oval", "rectangle") and len(c) == 4:
                x0, y0, x1, y1 = c
                st = f'fill="{_szin(v, opt("fill"))}" stroke="{_szin(v, opt("outline"))}"'
                if t == "oval":
                    ki.append(f'<ellipse cx="{(x0 + x1) / 2:.1f}" cy="{(y0 + y1) / 2:.1f}" rx="{(x1 - x0) / 2:.1f}" '
                              f'ry="{(y1 - y0) / 2:.1f}" {st}/>')
                else:
                    ki.append(f'<rect x="{x0:.1f}" y="{y0:.1f}" width="{x1 - x0:.1f}" height="{y1 - y0:.1f}" {st}/>')
            elif t == "text" and len(c) == 2:
                anchor = opt("anchor") or "center"
                ta = "start" if "w" in anchor else ("end" if "e" in anchor else "middle")
                font = v.tk.splitlist(opt("font")) if opt("font") else ["Segoe UI", 9]
                meret = abs(int(font[1])) if len(font) > 1 and str(font[1]).lstrip("-").isdigit() else 9
                felk = "bold" if any("bold" in str(x).lower() or "semibold" in str(x).lower() for x in font) else "normal"
                dy = meret * 0.35 if anchor in ("center", "w", "e") else (meret if "n" in anchor else 0)
                ki.append(f'<text x="{c[0]:.1f}" y="{c[1] + dy:.1f}" font-family="{escape(str(font[0]))}" '
                          f'font-size="{meret * 1.33:.1f}" font-weight="{felk}" text-anchor="{ta}" '
                          f'fill="{_szin(v, opt("fill"))}">{escape(opt("text"))}</text>')
            elif t == "image" and len(c) == 2:
                kep = getattr(v, "_export_kepek", {}).get(i)
                if kep is not None:
                    b = io.BytesIO()
                    kep.save(b, "PNG")
                    ki.append(f'<image x="{c[0]:.1f}" y="{c[1]:.1f}" width="{kep.size[0]}" height="{kep.size[1]}" '
                              f'href="data:image/png;base64,{base64.b64encode(b.getvalue()).decode()}"/>')
        except Exception:
            continue
    ki.append("</svg>")
    with open(ut, "w", encoding="utf-8") as f:
        f.write("\n".join(ki))
    return ut


def png_kep(vaszon):
    """A vászon képe (képernyőkép a vászon területéről)."""
    from PIL import ImageGrab
    vaszon.update_idletasks()
    x, y = vaszon.winfo_rootx(), vaszon.winfo_rooty()
    return ImageGrab.grab((x, y, x + vaszon.winfo_width(), y + vaszon.winfo_height()))


def png(vaszon, ut):
    png_kep(vaszon).save(ut, "PNG")
    return ut


def vagolapra(vaszon):
    """A vászon képe a Windows vágólapra (CF_DIB)."""
    import ctypes
    kep = png_kep(vaszon).convert("RGB")
    b = io.BytesIO()
    kep.save(b, "BMP")
    adat = b.getvalue()[14:]                                  # a BITMAPFILEHEADER nélkül
    u32, k32 = ctypes.windll.user32, ctypes.windll.kernel32
    k32.GlobalAlloc.restype = ctypes.c_void_p
    k32.GlobalLock.restype = ctypes.c_void_p
    k32.GlobalLock.argtypes = [ctypes.c_void_p]
    k32.GlobalUnlock.argtypes = [ctypes.c_void_p]
    u32.SetClipboardData.argtypes = [ctypes.c_uint, ctypes.c_void_p]
    if not u32.OpenClipboard(None):
        raise OSError("A vágólap foglalt.")
    try:
        u32.EmptyClipboard()
        h = k32.GlobalAlloc(0x0002, len(adat))
        p = k32.GlobalLock(h)
        ctypes.memmove(p, adat, len(adat))
        k32.GlobalUnlock(h)
        if not u32.SetClipboardData(8, h):                    # CF_DIB
            raise OSError("A vágólapra írás nem sikerült.")
    finally:
        u32.CloseClipboard()
    return kep.size
