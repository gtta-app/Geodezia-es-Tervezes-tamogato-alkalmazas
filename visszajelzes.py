# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Visszajelzés és hibajelentés küldése e-mailben a támogatási címre.

A program nem tárol jelszót és nem küld semmit a felhasználó tudta nélkül. Utak (mindenkinek van legalább egy):
0. közvetlen küldés egy webes fogadócímre (modulok.TAMOGATAS_URL), amely a támogatási e-mail-címre továbbítja –
   levelezőprogram nélkül is működik; csak akkor látszik, ha a fogadócím be van állítva;
1. Windows levelezési felület (Simple MAPI) – a melléklet is csatolódik, ha a levelezőprogram ezt támogatja;
2. mailto: hivatkozás – az alapértelmezett levelező (akár webes) nyílik meg; a melléklet ilyenkor egy mappában vár,
   kézzel csatolható;
3. bármely (webes) levelezőből: a teljes szöveg és a cím egy gombbal a vágólapra másolható, a melléklet tetszőleges
   helyre menthető.

A diagnosztikai melléklet tartalmát a felhasználó küldés előtt látja és szerkesztheti (verzió, Windows-verzió,
bekapcsolt modulok, a legutóbbi hibanapló vége) – API-kulcs, jelszó vagy dokumentumtartalom nem kerül bele."""
import base64, ctypes, datetime, io, json, os, platform, sys, tempfile, urllib.error, urllib.parse, urllib.request
import zipfile
from pathlib import Path

import modulok as MOD

TIPUSOK = ("Hibajelentés", "Javaslat", "Kérdés", "Egyéb visszajelzés")


# ------------------------------------------------------------------ tartalom
def diagnosztika(app=None, hibanaplo=None, sorok=120):
    """Rövid, személyes adatot nem tartalmazó rendszerleírás."""
    ki = [f"Program: {MOD.NEV} {MOD.VERZIO}",
          f"Windows: {platform.platform()}",
          f"Python: {platform.python_version()} ({'telepített' if getattr(sys, 'frozen', False) else 'forrásból'})",
          f"Bekapcsolt modulok: {', '.join(MOD.betolt())}"]
    try:
        import ai_beallitas as AI
        ki.append(f"AI: helyi={AI.CFG.get('helyi_tipus')}, felhős felület={AI.CFG.get('felho_api')}, "
                  f"felhős engedélyezve={bool(AI.CFG.get('felho_engedely'))}")
    except Exception:
        pass
    if app is not None and getattr(app, "folap", None) is not None:
        akt = app.folap.aktiv
        ki.append(f"Aktív rész: {app.folap.lapok[akt]['cim'] if akt is not None else 'kezdőlap'}")
    if hibanaplo and Path(hibanaplo).exists():
        szoveg = Path(hibanaplo).read_text(encoding="utf-8", errors="replace").splitlines()[-sorok:]
        ki += ["", f"--- a hibanapló vége ({Path(hibanaplo).name}) ---"] + szoveg
    return "\n".join(ki)


def targy(tipus, rovid):
    return f"[{MOD.AZONOSITO} {MOD.VERZIO}] {tipus}: {rovid.strip()[:80] or 'visszajelzés'}"


def torzs(tipus, uzenet, valaszcim=""):
    s = [f"Típus: {tipus}", ""]
    s += [uzenet.strip(), ""]
    if valaszcim.strip():
        s.append(f"Válaszcím: {valaszcim.strip()}")
    s.append(f"Küldve: {datetime.datetime.now():%Y-%m-%d %H:%M} · {MOD.NEV} {MOD.VERZIO}")
    return "\n".join(s)


def melleklet(diag_szoveg, kepernyokep=None, mappa=None):
    """A melléklet (zip): diagnosztika.txt és – ha kérte – képernyőkép. Vissza: a zip útja."""
    mappa = Path(mappa or tempfile.mkdtemp(prefix="visszajelzes_"))
    mappa.mkdir(parents=True, exist_ok=True)
    ut = mappa / f"{MOD.AZONOSITO}_visszajelzes_{datetime.datetime.now():%Y%m%d_%H%M%S}.zip"
    with zipfile.ZipFile(ut, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("diagnosztika.txt", diag_szoveg)
        if kepernyokep is not None:
            import io
            b = io.BytesIO()
            kepernyokep.save(b, "PNG")
            z.writestr("kepernyokep.png", b.getvalue())
    return ut


def kepernyokep(ablak):
    """Az alkalmazás ablakának képe (csak az ablaké, nem az egész képernyőé; második monitoron is). Ha nem készíthető,
    None – a visszajelzés kép nélkül megy tovább."""
    try:
        from PIL import ImageGrab
        ablak.update_idletasks()
        x, y = ablak.winfo_rootx(), ablak.winfo_rooty()
        return ImageGrab.grab((x, y, x + ablak.winfo_width(), y + ablak.winfo_height()), all_screens=True)
    except Exception:
        return None


# ------------------------------------------------------------------ küldés
def kozvetlen_kuld(url, tipus, uzenet, valaszcim="", diag_szoveg=None, kep=None, idotullepes=30):
    """Közvetlen küldés HTTPS-en egy fogadócímre (JSON). A mezőnevek a webes űrlap-továbbító szolgáltatások
    szokásos mezőit is tartalmazzák (email, message, _subject), így ilyen szolgáltatással a jelentés e-mailben
    érkezik a támogatási címre. Vissza: True, ha a fogadó 2xx választ adott; különben OSError a hibával."""
    t, b = targy(tipus, uzenet.splitlines()[0] if uzenet.strip() else ""), torzs(tipus, uzenet, valaszcim)
    adat = {"_subject": t, "targy": t, "tipus": tipus, "message": b + (("\n\n--- diagnosztika ---\n" + diag_szoveg)
                                                                        if diag_szoveg else ""),
            "uzenet": uzenet, "diagnosztika": diag_szoveg or "", "program": f"{MOD.NEV} {MOD.VERZIO}",
            "kulcs": MOD.TAMOGATAS_KULCS}
    if valaszcim.strip():
        adat["email"] = adat["_replyto"] = valaszcim.strip()
    if kep is not None:
        buf = io.BytesIO()
        k = kep.copy()
        k.thumbnail((1600, 1600))
        k.save(buf, "PNG", optimize=True)
        adat["kepernyokep_png_base64"] = base64.b64encode(buf.getvalue()).decode("ascii")
    req = urllib.request.Request(url, data=json.dumps(adat, ensure_ascii=False).encode("utf-8"), method="POST",
                                 headers={"Content-Type": "application/json; charset=utf-8",
                                          "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=idotullepes) as r:      # az átirányítást követi
            if not 200 <= r.status < 300:
                raise OSError(f"A fogadó {r.status} választ adott.")
            tartalom = r.read(65536)
        try:
            v = json.loads(tartalom.decode("utf-8") or "{}")
        except ValueError:
            return True                                     # nem JSON-t válaszoló fogadó: a 2xx a siker
        if isinstance(v, dict) and v.get("ok") is False:
            raise OSError(f"A fogadó elutasította: {v.get('uzenet') or 'ismeretlen ok'}")
        return True
    except urllib.error.HTTPError as e:
        raise OSError(f"A fogadó hibát adott ({e.code}).") from e
    except urllib.error.URLError as e:
        raise OSError(f"Nincs kapcsolat a fogadóval: {e.reason}") from e


class _RecipW(ctypes.Structure):
    _fields_ = [("ulReserved", ctypes.c_ulong), ("ulRecipClass", ctypes.c_ulong), ("lpszName", ctypes.c_wchar_p),
                ("lpszAddress", ctypes.c_wchar_p), ("ulEIDSize", ctypes.c_ulong), ("lpEntryID", ctypes.c_void_p)]


class _FileW(ctypes.Structure):
    _fields_ = [("ulReserved", ctypes.c_ulong), ("flFlags", ctypes.c_ulong), ("nPosition", ctypes.c_ulong),
                ("lpszPathName", ctypes.c_wchar_p), ("lpszFileName", ctypes.c_wchar_p), ("lpFileType", ctypes.c_void_p)]


class _MsgW(ctypes.Structure):
    _fields_ = [("ulReserved", ctypes.c_ulong), ("lpszSubject", ctypes.c_wchar_p), ("lpszNoteText", ctypes.c_wchar_p),
                ("lpszMessageType", ctypes.c_wchar_p), ("lpszDateReceived", ctypes.c_wchar_p),
                ("lpszConversationID", ctypes.c_wchar_p), ("flFlags", ctypes.c_ulong),
                ("lpOriginator", ctypes.POINTER(_RecipW)), ("nRecipCount", ctypes.c_ulong),
                ("lpRecips", ctypes.POINTER(_RecipW)), ("nFileCount", ctypes.c_ulong),
                ("lpFiles", ctypes.POINTER(_FileW))]


MAPI_TO, MAPI_LOGON_UI, MAPI_DIALOG, MAPI_USER_ABORT = 1, 0x1, 0x8, 1


def mapi_kuld(cimzett, targy_, szoveg, mellekletek=(), hwnd=0):
    """Levél megnyitása a Windows levelezési felületén át (a felhasználó küldi el). Vissza: 'ok' | 'megszakitva' |
    None (nincs ilyen levelezőprogram, vagy hibát adott)."""
    try:
        fn = ctypes.windll.mapi32.MAPISendMailW
    except (AttributeError, OSError):
        return None
    r = _RecipW(0, MAPI_TO, cimzett, "SMTP:" + cimzett, 0, None)
    fajlok = (_FileW * max(1, len(mellekletek)))()
    for i, f in enumerate(mellekletek):
        fajlok[i] = _FileW(0, 0, 0xFFFFFFFF, str(f), os.path.basename(str(f)), None)
    m = _MsgW(0, targy_, szoveg, None, None, None, 0, None, 1, ctypes.pointer(r), len(mellekletek),
              fajlok if mellekletek else None)
    fn.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(_MsgW), ctypes.c_ulong, ctypes.c_ulong]
    fn.restype = ctypes.c_ulong
    try:
        e = fn(None, hwnd or None, ctypes.byref(m), MAPI_LOGON_UI | MAPI_DIALOG, 0)
    except OSError:
        return None
    if e == 0:
        return "ok"
    if e == MAPI_USER_ABORT:
        return "megszakitva"
    return None


def mailto_url(cimzett, targy_, szoveg, max_hossz=1800):
    """mailto: hivatkozás; a kódolt hossz (az ékezetek háromszorosra nőnek) legfeljebb kb. max_hossz·1,1 – a túl hosszú
    szöveg rövidítve, a levelezők és a Windows korlátja miatt."""
    def url(sz):
        q = urllib.parse.urlencode({"subject": targy_, "body": sz}, quote_via=urllib.parse.quote)
        return f"mailto:{cimzett}?{q}"
    jegy = "\n[…] (a teljes leírás a mellékletben)"
    teljes = url(szoveg)
    if len(teljes) <= max_hossz * 1.1:
        return teljes
    also, felso = 0, len(szoveg)                         # a leghosszabb elférő eleje (felezéses keresés)
    while also < felso:
        k = (also + felso + 1) // 2
        if len(url(szoveg[:k] + jegy)) <= max_hossz * 1.1:
            also = k
        else:
            felso = k - 1
    return url(szoveg[:also] + jegy)


def kuld(tipus, uzenet, valaszcim="", diag_szoveg=None, kep=None, hwnd=0, megnyito=None, mapi=mapi_kuld):
    """A visszajelzés elküldésének előkészítése. Vissza: (mód, melléklet útja) – mód: 'mapi' | 'mapi_megszakitva' |
    'mailto' | 'vagolap'. megnyito: mailto-megnyitó (alap: os.startfile) – a tesztek kicserélik."""
    t, b = targy(tipus, uzenet.splitlines()[0] if uzenet.strip() else ""), torzs(tipus, uzenet, valaszcim)
    zip_ut = melleklet(diag_szoveg, kep) if (diag_szoveg or kep is not None) else None
    r = mapi(MOD.TAMOGATAS_EMAIL, t, b, [zip_ut] if zip_ut else [], hwnd) if mapi else None
    if r == "ok":
        return "mapi", zip_ut
    if r == "megszakitva":
        return "mapi_megszakitva", zip_ut
    url = mailto_url(MOD.TAMOGATAS_EMAIL, t, b + ("\n\nA mellékletet kérem csatolni: " + zip_ut.name if zip_ut else ""))
    try:
        (megnyito or os.startfile)(url)
        return "mailto", zip_ut
    except OSError:
        return "vagolap", zip_ut


# ------------------------------------------------------------------ párbeszédablak
def ablak(szulo, app=None, hibanaplo=None, tipus=None, uzenet=""):
    """A visszajelzés-ablak megnyitása (Tk)."""
    import tkinter as tk
    from tkinter import messagebox, ttk
    w = tk.Toplevel(szulo)
    w.title("Visszajelzés küldése")
    w.transient(szulo.winfo_toplevel())
    f = ttk.Frame(w, padding=14)
    f.pack(fill="both", expand=True)
    cim = ttk.Frame(f)
    cim.grid(row=0, column=0, columnspan=2, sticky="w")
    ttk.Label(cim, text=f"Címzett: {MOD.TAMOGATAS_EMAIL}", style="Muted.TLabel").pack(side="left")
    ttk.Button(cim, text="Cím másolása", padding=(6, 2),
               command=lambda: (w.clipboard_clear(), w.clipboard_append(MOD.TAMOGATAS_EMAIL))).pack(side="left", padx=8)
    ttk.Label(f, text="Típus").grid(row=1, column=0, sticky="w", pady=(8, 2))
    tip = tk.StringVar(value=tipus or TIPUSOK[0])
    ttk.Combobox(f, textvariable=tip, values=TIPUSOK, state="readonly", width=24).grid(row=1, column=1, sticky="w",
                                                                                     pady=(8, 2))
    ttk.Label(f, text="Mi történt / mit javasolsz?").grid(row=2, column=0, columnspan=2, sticky="w", pady=(8, 2))
    tx = tk.Text(f, width=72, height=9, wrap="word", font=("Segoe UI", 10))
    tx.grid(row=3, column=0, columnspan=2, sticky="nsew")
    tx.insert("1.0", uzenet or "")
    ttk.Label(f, text="Válaszcím (nem kötelező)").grid(row=4, column=0, sticky="w", pady=(8, 2))
    valasz = tk.StringVar()
    ttk.Entry(f, textvariable=valasz, width=40).grid(row=4, column=1, sticky="w", pady=(8, 2))
    diag_v, kep_v = tk.BooleanVar(value=True), tk.BooleanVar(value=False)
    ttk.Checkbutton(f, text="Diagnosztikai adatok csatolása (az alábbi szöveg)", variable=diag_v).grid(
        row=5, column=0, columnspan=2, sticky="w", pady=(8, 0))
    dx = tk.Text(f, width=72, height=7, wrap="none", font=("Consolas", 8))
    dx.grid(row=6, column=0, columnspan=2, sticky="nsew")
    dx.insert("1.0", diagnosztika(app, hibanaplo))
    ttk.Checkbutton(f, text="Az alkalmazás ablakáról készült kép csatolása", variable=kep_v).grid(
        row=7, column=0, columnspan=2, sticky="w", pady=(6, 0))
    ttk.Label(f, style="Muted.TLabel", wraplength=560, justify="left",
              text=("A „Küldés” közvetlenül elküldi a jelentést (internet kell). " if MOD.TAMOGATAS_URL else "")
              + "A „Levelezőben” gomb a gépen beállított levelezőprogramban nyitja meg a levelet; ha nincs ilyen, a "
                "„Szöveg másolása” és a „Melléklet mentése” gombokkal bármely (webes) levelezőből elküldheted. "
                "API-kulcs, jelszó vagy dokumentumtartalom nem kerül bele.").grid(row=8, column=0, columnspan=2,
                                                                                    sticky="w", pady=(8, 0))
    f.columnconfigure(1, weight=1)
    f.rowconfigure(3, weight=1)

    def _adatok():
        uz = tx.get("1.0", "end").strip()
        if not uz:
            messagebox.showinfo("Visszajelzés", "Írd le röviden, mi történt vagy mit javasolsz.", parent=w)
            return None
        kep = None
        if kep_v.get():
            try:
                w.withdraw()
                kep = kepernyokep(szulo.winfo_toplevel())
            finally:
                w.deiconify()
        return uz, kep

    def kozvetlen():
        ad = _adatok()
        if ad is None:
            return
        uz, kep = ad
        try:
            w.config(cursor="watch")
            w.update()
            kozvetlen_kuld(MOD.TAMOGATAS_URL, tip.get(), uz, valasz.get(),
                           dx.get("1.0", "end") if diag_v.get() else None, kep)
        except OSError as e:
            w.config(cursor="")
            messagebox.showwarning("Visszajelzés", f"A közvetlen küldés nem sikerült: {e}\n\nKüldd el a "
                                   "„Levelezőben” vagy a „Szöveg másolása” gombbal.", parent=w)
            return
        messagebox.showinfo("Visszajelzés", "Köszönjük! A jelentés elküldve.", parent=w)
        w.destroy()

    def szoveg_masol():
        uz = tx.get("1.0", "end").strip()
        diag = dx.get("1.0", "end").strip() if diag_v.get() else ""
        w.clipboard_clear()
        w.clipboard_append(f"Címzett: {MOD.TAMOGATAS_EMAIL}\nTárgy: {targy(tip.get(), uz.splitlines()[0] if uz else '')}\n\n"
                           f"{torzs(tip.get(), uz, valasz.get())}" + (f"\n\n--- diagnosztika ---\n{diag}" if diag else ""))
        messagebox.showinfo("Visszajelzés", f"A címzett, a tárgy és a szöveg a vágólapon – illeszd be bármely "
                            f"levelezőbe, és küldd el a {MOD.TAMOGATAS_EMAIL} címre.", parent=w)

    def melleklet_ment():
        from tkinter import filedialog
        ad = _adatok() if tx.get("1.0", "end").strip() else ("", None)
        if ad is None:
            return
        cel = filedialog.asksaveasfilename(parent=w, title="Melléklet mentése", defaultextension=".zip",
                                           initialfile=f"{MOD.AZONOSITO}_visszajelzes.zip", filetypes=[("ZIP", "*.zip")])
        if cel:
            z = melleklet(dx.get("1.0", "end") if diag_v.get() else "", ad[1], os.path.dirname(cel))
            os.replace(z, cel)
            messagebox.showinfo("Visszajelzés", f"Mentve: {cel}\nCsatold a levélhez.", parent=w)

    def kuldes():
        ad = _adatok()
        if ad is None:
            return
        uz, kep = ad
        mod, zip_ut = kuld(tip.get(), uz, valasz.get(), dx.get("1.0", "end") if diag_v.get() else None, kep,
                           hwnd=w.winfo_id())
        if mod in ("mapi", "mapi_megszakitva"):
            if mod == "mapi":
                w.destroy()
            return
        if zip_ut is not None:
            try:
                os.startfile(zip_ut.parent)
            except OSError:
                pass
        if mod == "mailto":
            messagebox.showinfo("Visszajelzés", "A levél a levelezőprogramban nyílt meg. A mellékletet (ha van) a "
                                f"megnyílt mappából csatold:\n{zip_ut or '–'}", parent=w)
        else:
            w.clipboard_clear()
            w.clipboard_append(f"Címzett: {MOD.TAMOGATAS_EMAIL}\n{torzs(tip.get(), uz, valasz.get())}")
            messagebox.showinfo("Visszajelzés", f"Nem találtam levelezőprogramot. A szöveg a vágólapon – küldd el a "
                                f"{MOD.TAMOGATAS_EMAIL} címre; a melléklet: {zip_ut or '–'}", parent=w)
        w.destroy()
    g = ttk.Frame(f)
    g.grid(row=9, column=0, columnspan=2, sticky="w", pady=(12, 0))
    if MOD.TAMOGATAS_URL:
        ttk.Button(g, text="Küldés", style="Accent.TButton", command=kozvetlen).pack(side="left", padx=(0, 6))
    ttk.Button(g, text="Levelezőben", style="TButton" if MOD.TAMOGATAS_URL else "Accent.TButton",
               command=kuldes).pack(side="left")
    ttk.Button(g, text="Szöveg másolása", command=szoveg_masol).pack(side="left", padx=6)
    ttk.Button(g, text="Melléklet mentése…", command=melleklet_ment).pack(side="left")
    ttk.Button(g, text="Mégse", command=w.destroy).pack(side="left", padx=6)
    tx.focus_set()
    return w
