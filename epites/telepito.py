# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Geodézia és Tervezés támogató alkalmazás – telepítő varázsló (egyetlen exe; a programcsomag a telepítőbe ágyazva).

Lépések: üdvözlés → licenc (EUPL-1.2) elfogadása → modulok kiválasztása → hely és parancsikonok → telepítés → kész.
Rendszergazdai jog nem kell: alapból a %LOCALAPPDATA%\\Programs\\Bemeres mappába telepít, a Windows „Telepített
alkalmazások” listájába a felhasználó saját ágán (HKCU) regisztrál. Frissítéskor a saját adatok (beállítások,
cégadatok, aláírásképek, naplók) megmaradnak; egy korábbi eltávolításkor megőrzött adatokat visszaveszi.

Csendes mód (próbához, tömeges telepítéshez):
  GeodeziaTervezes_telepito.exe --csendes [--cel MAPPA] [--modulok geodezia|tervezes|bemeres,geo,eing|mind]
                       [--nincs-parancsikon]
                       [--nincs-regisztracio] [--csomag csomag.zip] [--varj PID] [--indit]
"""
import argparse, datetime, json, os, shutil, subprocess, sys, tempfile, threading, time, zipfile
from pathlib import Path

ITT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
sys.path.insert(0, str(ITT))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))       # forrásból futtatva: a program moduljai
import eltavolito as EL                                                 # noqa: E402
import modulok as MOD                                                   # noqa: E402

ALAP_CEL = Path(os.environ.get("LOCALAPPDATA", os.path.expanduser("~"))) / "Programs" / MOD.AZONOSITO
PARANCSIKON_NEV = MOD.NEV


def csomag_ut(megadott=None):
    for p in ([Path(megadott)] if megadott else []) + [ITT / "csomag.zip", Path(__file__).resolve().parent / "csomag.zip"]:
        if p.exists():
            return p
    raise FileNotFoundError("A programcsomag (csomag.zip) nem található a telepítőben.")


def csomag_info(z):
    try:
        return json.loads(z.read("csomag.json").decode("utf-8"))
    except KeyError:
        return {"verzio": MOD.VERZIO}


def fut_e(cel):
    """Fut-e a célmappában lévő program (a futó exe nem nyitható írásra)."""
    exe = Path(cel) / "GeodeziaTervezes.exe"
    if not exe.exists():
        return False
    try:
        with open(exe, "r+b"):
            return False
    except PermissionError:
        return True
    except OSError:
        return False


def _ps(s):
    """PowerShell egyszeres idézőjeles szöveg (az aposztróf megkettőzve, pl. O'Brien mappanévnél)."""
    return str(s).replace("'", "''")


def _letezo_os(p):
    p = Path(p).resolve()
    while not p.exists() and p.parent != p:
        p = p.parent
    return p


def parancsikon(lnk, cel_exe, ikon):
    """.lnk a WScript.Shell COM-objektummal (PowerShellen át; a név Unicode-ja base64-ben megy át)."""
    import base64
    ps = (f"$s=New-Object -ComObject WScript.Shell;"
          f"$l=$s.CreateShortcut([Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('"
          f"{base64.b64encode(str(lnk).encode('utf-8')).decode()}')));"
          f"$l.TargetPath='{_ps(cel_exe)}';$l.WorkingDirectory='{_ps(Path(cel_exe).parent)}';"
          f"$l.IconLocation='{_ps(ikon)}';$l.Save()")
    subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps], check=True,
                   creationflags=0x08000000, capture_output=True, timeout=60)
    return Path(lnk).exists()


def _atnevez(honnan, hova, probak=15, varj=1.0):
    """Átnevezés újrapróbálással (a vírusirtó / indexelő átmenetileg foghat egy fájlt)."""
    for i in range(probak):
        try:
            os.replace(honnan, hova)
            return
        except OSError:
            if i == probak - 1:
                raise
            time.sleep(varj)


def mappa_csere(cel, uj, regi, naplo=print, probak=15):
    """A programmappa cseréje az új (kibontott) változatra; hiba esetén a régi érintetlen marad.
    1. az egész mappa átnevezése (újrapróbálással);
    2. ha a mappa nem nevezhető át (pl. egy folyamat munkakönyvtára), elemenkénti csere: a régi elemek a regi
       mappába, az újak a helyükre – hiba esetén minden visszakerül."""
    try:
        _atnevez(cel, regi, probak)
    except OSError as e:
        naplo(f"A mappa nem nevezhető át ({e}); elemenkénti csere…")
        regi.mkdir(parents=True, exist_ok=True)
        athelyezve, betett = [], []
        try:
            for f in list(cel.iterdir()):
                _atnevez(f, regi / f.name, 5)
                athelyezve.append(f.name)
            for f in list(uj.iterdir()):
                _atnevez(f, cel / f.name, 5)
                betett.append(f.name)
        except OSError:
            for n in betett:                               # visszaállítás: az új elemek ki, a régiek vissza
                with __import__("contextlib").suppress(OSError):
                    _atnevez(cel / n, uj / n, 3)
            for n in athelyezve:
                with __import__("contextlib").suppress(OSError):
                    _atnevez(regi / n, cel / n, 3)
            raise
        shutil.rmtree(uj, ignore_errors=True)
        return
    try:
        _atnevez(uj, cel, probak)
    except OSError:
        os.replace(regi, cel)                               # visszaállítás: a régi telepítés érintetlen
        raise


def _kilep_a_mappabol(cel):
    """Ha a telepítő munkakönyvtára a célmappában van (a programból indítva örökli), onnan kilép – különben a
    Windows nem engedi a mappa cseréjét."""
    try:
        if Path.cwd().resolve().is_relative_to(Path(cel).resolve()):
            os.chdir(tempfile.gettempdir())
    except OSError:
        os.chdir(tempfile.gettempdir())


def telepit(cel, modulok, csomag, asztal=True, start=True, regisztracio=True, naplo=print, haladas=lambda x: None):
    """A telepítés magja (a varázsló és a csendes mód közös része). Visszaadja a telepites.json tartalmát."""
    cel = Path(cel)
    _kilep_a_mappabol(cel)
    if fut_e(cel):
        raise RuntimeError("A program fut ebből a mappából. Zárja be (Bemérés ablak), majd próbálja újra.")
    with zipfile.ZipFile(csomag) as z:
        info = csomag_info(z)
        tagok = [t for t in z.infolist() if t.filename != "csomag.json"]
        osszes = sum(t.file_size for t in tagok) or 1
        frissites = cel.exists() and any(cel.iterdir())
        if frissites and not (cel / "GeodeziaTervezes.exe").exists() and not (cel / "telepites.json").exists():
            raise RuntimeError(f"A célmappa nem üres, és nem a program korábbi telepítése: {cel}")
        # előbb a hely ellenőrzése, a régi fájlokhoz addig nem nyúl
        szabad = shutil.disk_usage(_letezo_os(cel)).free
        if szabad < osszes * 1.1:
            raise RuntimeError(f"Kevés a szabad hely: {szabad // 2**20} MB van, {osszes // 2**20} MB kell.")
        # kibontás egy átmeneti mappába a célmappa mellett (ugyanazon a meghajtón: a csere egy átnevezés)
        cel.parent.mkdir(parents=True, exist_ok=True)
        uj = cel.with_name(cel.name + ".uj")
        regi = cel.with_name(cel.name + ".regi")
        for m in (uj, regi):
            if m.exists():
                shutil.rmtree(m, ignore_errors=True)
        naplo(f"Programfájlok kibontása ({len(tagok)} fájl, {osszes // 2**20} MB)…")
        try:
            uj.mkdir()
            kesz = 0
            for t in tagok:
                z.extract(t, uj)
                kesz += t.file_size
                haladas(kesz / osszes)
        except BaseException:
            shutil.rmtree(uj, ignore_errors=True)
            raise
    if frissites:
        naplo("Korábbi telepítés: a saját adatok átvétele, a programfájlok cseréje…")
        try:
            EL.adatok_vissza(uj, cel, felulir=True)        # a saját adatok a régi mappából az újba
        except OSError:
            shutil.rmtree(uj, ignore_errors=True)
            raise
        try:
            mappa_csere(cel, uj, regi, naplo)
        except OSError as e:
            shutil.rmtree(uj, ignore_errors=True)
            raise RuntimeError(f"A programmappa nem cserélhető (valamelyik fájlja nyitva van?): {e}") from e
        shutil.rmtree(regi, ignore_errors=True)
        naplo("A saját adatok átvéve.")
    else:
        if cel.exists():
            cel.rmdir()                                     # üres mappa
        os.replace(uj, cel)
    if EL.mentes_mappa().exists():
        vissza = EL.adatok_vissza(cel, EL.mentes_mappa(), felulir=False)
        if vissza:
            naplo("Korábban megőrzött adatok visszavéve: " + ", ".join(vissza))
        shutil.rmtree(EL.mentes_mappa(), ignore_errors=True)
    be = MOD.ment(modulok, cel / "modulok.json")
    naplo("Bekapcsolt modulok: " + ", ".join(n for k, _, n, _ in MOD.MODULOK if k in be))
    lnk = []
    exe, ikon = cel / "GeodeziaTervezes.exe", cel / "geodezia_tervezes.ico"
    helyek = []
    if asztal:
        helyek.append(Path(os.path.join(os.environ.get("USERPROFILE", "~"), "Desktop")))
    if start:
        helyek.append(Path(os.environ.get("APPDATA", "")) / "Microsoft" / "Windows" / "Start Menu" / "Programs")
    for h in helyek:
        try:
            ut = h / f"{PARANCSIKON_NEV}.lnk"
            if parancsikon(ut, exe, ikon):
                lnk.append(str(ut))
        except (OSError, subprocess.SubprocessError) as e:
            naplo(f"FIGYELEM: a parancsikon nem készült el ({h}): {e}")
    if lnk:
        naplo(f"Parancsikonok: {len(lnk)}")
    meret = sum(f.stat().st_size for f in cel.rglob("*") if f.is_file())
    if regisztracio:
        try:
            EL.regisztral(cel, info.get("verzio", MOD.VERZIO), meret // 1024)
            naplo("Regisztrálva a Telepített alkalmazások közé (eltávolítás onnan is).")
        except OSError as e:
            regisztracio = False
            naplo(f"FIGYELEM: a regisztráció nem sikerült: {e}")
    adat = {"verzio": info.get("verzio", MOD.VERZIO), "datum": datetime.datetime.now().isoformat(timespec="seconds"),
            "modulok": be, "parancsikonok": lnk, "regisztracio": regisztracio, "meret": meret}
    (cel / "telepites.json").write_text(json.dumps(adat, ensure_ascii=False, indent=2), encoding="utf-8")
    naplo(f"Kész: {cel} ({meret // 2**20} MB)")
    haladas(1.0)
    return adat


def elozo_modulok(cel):
    for ut in (Path(cel) / "modulok.json", EL.mentes_mappa() / "modulok.json"):
        if ut.exists():
            return MOD.betolt(ut)
    return list(MOD.KULCSOK)


# ------------------------------------------------------------------ varázsló
class Varazslo:
    LAPOK = ("udvozles", "licenc", "modulok", "hely", "telepites", "kesz")
    CIMEK = {"udvozles": "Üdvözöljük", "licenc": "Licencszerződés", "modulok": "Modulok kiválasztása",
             "hely": "Telepítés helye", "telepites": "Telepítés", "kesz": "Kész"}

    def __init__(self, csomag):
        import tkinter as tk
        from tkinter import ttk
        self.tk, self.ttk = tk, ttk
        self.csomag = csomag
        with zipfile.ZipFile(csomag) as z:
            self.info = csomag_info(z)
            try:
                self.licenc = z.read("LICENSE.hu.txt").decode("utf-8", "replace")
            except KeyError:
                self.licenc = "EUPL-1.2 – Európai Unió nyílt forráskódú licence."
            self.meret = sum(t.file_size for t in z.infolist())
        self.r = r = tk.Tk()
        r.title(f"{EL.NEV} {self.info.get('verzio', '')} – telepítő")
        r.geometry("780x600")
        r.minsize(740, 580)
        with __import__("contextlib").suppress(Exception):
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        with __import__("contextlib").suppress(tk.TclError):
            r.iconbitmap(default=str(ITT / "geodezia_tervezes.ico"))
        st = ttk.Style(r)
        with __import__("contextlib").suppress(tk.TclError):
            st.theme_use("vista")
        st.configure("Cim.TLabel", font=("Segoe UI Semibold", 15))
        st.configure("Halvany.TLabel", foreground="#5f6b7a")
        st.configure("Modul.TCheckbutton", font=("Segoe UI Semibold", 10))
        self.v_elfogad = tk.BooleanVar(value=False)
        self.v_cel = tk.StringVar(value=str(ALAP_CEL))
        self.v_asztal = tk.BooleanVar(value=True)
        self.v_start = tk.BooleanVar(value=True)
        self.v_indit = tk.BooleanVar(value=True)
        elozo = set(elozo_modulok(ALAP_CEL))
        self.v_mod = {k: tk.BooleanVar(value=k in elozo) for k in MOD.KULCSOK}
        self.eredmeny = None

        sav = tk.Canvas(r, width=170, highlightthickness=0, bg="#163f70")
        sav.pack(side="left", fill="y")
        import logo
        logo.vaszonra(sav, 30, 30, 64)
        sav.create_text(30, 112, text=MOD.NEV_SOROK[0], anchor="nw", fill="white", width=125,
                        font=("Segoe UI Semibold", 13))
        sav.create_text(30, 182, text=MOD.NEV_SOROK[1], anchor="w", fill="#cfdcef", font=("Segoe UI", 10))
        self.sav, self.sav_jel = sav, {}
        for n, l in enumerate(self.LAPOK):
            self.sav_jel[l] = sav.create_text(30, 230 + n * 28, text=self.CIMEK[l], anchor="w", fill="#a9bfdc",
                                              font=("Segoe UI", 10))
        jobb = ttk.Frame(r, padding=(22, 18, 22, 12))
        jobb.pack(side="left", fill="both", expand=True)
        self.cim = ttk.Label(jobb, style="Cim.TLabel")
        self.cim.pack(anchor="w")
        self.tartalom = ttk.Frame(jobb)
        self.tartalom.pack(fill="both", expand=True, pady=(10, 10))
        ttk.Separator(jobb).pack(fill="x")
        gs = ttk.Frame(jobb)
        gs.pack(fill="x", pady=(10, 0))
        self.g_megse = ttk.Button(gs, text="Mégse", command=self.megse)
        self.g_megse.pack(side="right")
        self.g_tovabb = ttk.Button(gs, text="Tovább >", command=self.tovabb, default="active")
        self.g_tovabb.pack(side="right", padx=6)
        self.g_vissza = ttk.Button(gs, text="< Vissza", command=self.vissza)
        self.g_vissza.pack(side="right")
        r.protocol("WM_DELETE_WINDOW", self.megse)
        self.lap = 0
        self.mutat()

    # ---- lapok
    def _uj(self):
        for w in self.tartalom.winfo_children():
            w.destroy()
        return self.tartalom

    def p_udvozles(self, f):
        ttk = self.ttk
        ttk.Label(f, wraplength=470, justify="left", text=(
            f"Ez a varázsló telepíti a(z) {EL.NEV} {self.info.get('verzio', '')} programot.\n\n"
            "Geodéziai bemérési dokumentáció, geodéziai számítások, E-ING (FTTR) változási állomány CAD-rajzlappal, "
            "kitűzés-előkészítés, e-közmű feldolgozás és dokumentum-eszközök – helyi AI-segítséggel.\n\n"
            "A következő lépésben kiválaszthatja, mely modulokra van szüksége; a többi később, újratelepítés nélkül "
            "bekapcsolható (Beállítások → Modulok).\n\n"
            "Rendszergazdai jog nem szükséges. A program semmilyen adatot nem küld ki a gépről, kivéve, ha "
            "Ön kifejezetten bekapcsolja a felhős AI-t vagy az utcaképet.")).pack(anchor="w")
        ttk.Label(f, style="Halvany.TLabel",
                  text=f"Csomag: {self.meret // 2**20} MB · {self.info.get('datum', '')}").pack(anchor="w", pady=(18, 0))

    def p_licenc(self, f):
        tk, ttk = self.tk, self.ttk
        ttk.Label(f, text="A program az Európai Unió nyílt forráskódú licence (EUPL-1.2) alatt érhető el. "
                          "Kérjük, olvassa el.", wraplength=470).pack(anchor="w", pady=(0, 6))
        k = ttk.Frame(f)
        k.pack(fill="both", expand=True)
        t = tk.Text(k, wrap="word", font=("Segoe UI", 9), relief="solid", borderwidth=1, height=14)
        sb = ttk.Scrollbar(k, command=t.yview)
        t.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        t.pack(side="left", fill="both", expand=True)
        t.insert("1.0", self.licenc)
        t.configure(state="disabled")
        ttk.Checkbutton(f, text="Elfogadom a licencszerződés feltételeit", variable=self.v_elfogad,
                        command=self._gombok).pack(anchor="w", pady=(8, 0))

    def p_modulok(self, f):
        """Csomagválasztás (Geodéziai / Tervezési); alatta a csomagok moduljai egyenként is ki-be kapcsolhatók."""
        ttk, tk = self.ttk, self.tk
        ttk.Label(f, text="Válassza ki a telepítendő csomagot vagy csomagokat. A közös eszközök (PDF-szerkesztő, "
                          "Dokumentum → MD) és a Beállítások mindkettővel települnek; a modulok egyenként is "
                          "ki-be kapcsolhatók.", wraplength=470).pack(anchor="w", pady=(0, 6))
        if not hasattr(self, "v_cs"):
            self.v_cs = {k: tk.BooleanVar(value=any(self.v_mod[m].get() for m in mod)) for k, _, _, mod in MOD.CSOMAGOK}
        nevek = {k: (n, l) for k, _, n, l in MOD.MODULOK}

        def csomag_valt(k):
            mod = next(m for c, _, _, m in MOD.CSOMAGOK if c == k)
            for m in mod:
                self.v_mod[m].set(self.v_cs[k].get())
            kell = any(v.get() for v in self.v_cs.values())
            for m in MOD.KOZOS:
                self.v_mod[m].set(kell)
            self._gombok()
        for k, nev, leiras, mod in MOD.CSOMAGOK:
            ttk.Checkbutton(f, text=nev, variable=self.v_cs[k], style="Modul.TCheckbutton",
                            command=lambda k=k: csomag_valt(k)).pack(anchor="w", pady=(6, 0))
            ttk.Label(f, text=leiras, style="Halvany.TLabel", wraplength=440).pack(anchor="w", padx=(22, 0))
            s = ttk.Frame(f)
            s.pack(anchor="w", padx=(22, 0))
            for i, m in enumerate(mod):
                ttk.Checkbutton(s, text=nevek[m][0], variable=self.v_mod[m], command=self._gombok).grid(
                    row=i // 2, column=i % 2, sticky="w", padx=(0, 14))
        ttk.Label(f, text="Közös eszközök", style="Halvany.TLabel").pack(anchor="w", pady=(8, 0))
        s = ttk.Frame(f)
        s.pack(anchor="w", padx=(22, 0))
        for i, m in enumerate(MOD.KOZOS):
            ttk.Checkbutton(s, text=nevek[m][0], variable=self.v_mod[m], command=self._gombok).grid(
                row=0, column=i, sticky="w", padx=(0, 14))
        g = ttk.Frame(f)
        g.pack(anchor="w", pady=(8, 0))
        ttk.Button(g, text="Mind", command=lambda: self._mind(True)).pack(side="left")
        ttk.Button(g, text="Egyik sem", command=lambda: self._mind(False)).pack(side="left", padx=6)

    def _mind(self, x):
        for v in self.v_mod.values():
            v.set(x)
        for v in getattr(self, "v_cs", {}).values():
            v.set(x)
        self._gombok()

    def p_hely(self, f):
        ttk = self.ttk
        ttk.Label(f, text="Telepítési mappa:").pack(anchor="w")
        s = ttk.Frame(f)
        s.pack(fill="x", pady=(2, 4))
        e = ttk.Entry(s, textvariable=self.v_cel)
        e.pack(side="left", fill="x", expand=True)
        ttk.Button(s, text="Tallózás…", command=self._tallo).pack(side="left", padx=(6, 0))
        self.hely_info = ttk.Label(f, style="Halvany.TLabel", wraplength=470)
        self.hely_info.pack(anchor="w")
        self.v_cel.trace_add("write", lambda *_: self._hely_frissit())
        self._hely_frissit()
        ttk.Checkbutton(f, text="Parancsikon az Asztalon", variable=self.v_asztal).pack(anchor="w", pady=(16, 2))
        ttk.Checkbutton(f, text="Parancsikon a Start menüben", variable=self.v_start).pack(anchor="w", pady=2)
        db = sum(v.get() for v in self.v_mod.values())
        ttk.Label(f, style="Halvany.TLabel", text=f"Kiválasztott modulok: {db} / {len(MOD.KULCSOK)}").pack(
            anchor="w", pady=(16, 0))

    def _hely_frissit(self):
        cel = Path(self.v_cel.get() or ".")
        m = cel
        while not m.exists() and m.parent != m:
            m = m.parent
        try:
            szabad = f"{shutil.disk_usage(m).free // 2**30} GB szabad"
        except OSError:
            szabad = "ismeretlen szabad hely"
        frissit = " · Korábbi telepítés: frissítés, a saját adatok megmaradnak." if (cel / "GeodeziaTervezes.exe").exists() else ""
        self.hely_info.config(text=f"Szükséges: {self.meret // 2**20} MB · {szabad}{frissit}")

    def _tallo(self):
        from tkinter import filedialog
        d = filedialog.askdirectory(parent=self.r, initialdir=str(Path(self.v_cel.get()).parent))
        if d:
            self.v_cel.set(str(Path(d) / MOD.AZONOSITO) if Path(d).name.lower() != MOD.AZONOSITO.lower() else d)

    def p_telepites(self, f):
        tk, ttk = self.tk, self.ttk
        ttk.Label(f, text="A program telepítése folyamatban…").pack(anchor="w")
        self.pb = ttk.Progressbar(f, maximum=1000)
        self.pb.pack(fill="x", pady=8)
        self.log = tk.Text(f, height=12, font=("Consolas", 9), relief="solid", borderwidth=1, state="disabled")
        self.log.pack(fill="both", expand=True)
        self.r.after(100, self._inditas)

    def p_kesz(self, f):
        ttk = self.ttk
        if self.eredmeny and not isinstance(self.eredmeny, Exception):
            ttk.Label(f, wraplength=470, justify="left", text=(
                f"A telepítés befejeződött.\n\nMappa: {self.v_cel.get()}\n"
                f"Modulok: {', '.join(n for k, _, n, _ in MOD.MODULOK if k in self.eredmeny['modulok'])}\n\n"
                "Eltávolítás: Gépházban a Telepített alkalmazások között, vagy a programban "
                "Beállítások → Névjegy → Eltávolítás.")).pack(anchor="w")
            ttk.Checkbutton(f, text="A program indítása", variable=self.v_indit).pack(anchor="w", pady=(18, 0))
        else:
            ttk.Label(f, wraplength=470, justify="left", foreground="#a4262c",
                      text=f"A telepítés nem sikerült:\n\n{self.eredmeny}").pack(anchor="w")
            self.v_indit.set(False)

    # ---- vezérlés
    def mutat(self):
        l = self.LAPOK[self.lap]
        self.cim.config(text=self.CIMEK[l])
        for n, x in enumerate(self.LAPOK):
            self.sav.itemconfigure(self.sav_jel[x], fill="white" if n == self.lap else ("#cfdcef" if n < self.lap
                                                                                         else "#8aa6cc"),
                                   font=("Segoe UI Semibold" if n == self.lap else "Segoe UI", 10))
        getattr(self, "p_" + l)(self._uj())
        self._gombok()

    def _gombok(self):
        l = self.LAPOK[self.lap]
        ok = True
        if l == "licenc":
            ok = self.v_elfogad.get()
        elif l == "modulok":
            ok = any(v.get() for v in self.v_mod.values())
        self.g_tovabb.config(state="normal" if ok and l != "telepites" else "disabled",
                             text={"hely": "Telepítés", "kesz": "Befejezés"}.get(l, "Tovább >"))
        self.g_vissza.config(state="normal" if 0 < self.lap and l not in ("telepites", "kesz") else "disabled")
        self.g_megse.config(state="disabled" if l in ("telepites", "kesz") else "normal")

    def tovabb(self):
        l = self.LAPOK[self.lap]
        if l == "kesz":
            if self.v_indit.get():
                exe = Path(self.v_cel.get()) / "GeodeziaTervezes.exe"
                subprocess.Popen([str(exe)], cwd=str(exe.parent), close_fds=True)
            self.r.destroy()
            return
        if l == "hely":
            from tkinter import messagebox
            cel = Path(self.v_cel.get().strip() or ALAP_CEL)
            if fut_e(cel):
                messagebox.showwarning("Telepítés", "A program fut ebből a mappából. Kérjük, zárja be előbb.",
                                       parent=self.r)
                return
            if cel.exists() and any(cel.iterdir()) and not (cel / "GeodeziaTervezes.exe").exists():
                messagebox.showwarning("Telepítés", "A mappa nem üres. Válasszon üres vagy új mappát.", parent=self.r)
                return
        self.lap += 1
        self.mutat()

    def vissza(self):
        if self.lap > 0:
            self.lap -= 1
            self.mutat()

    def megse(self):
        from tkinter import messagebox
        if self.LAPOK[self.lap] in ("telepites",):
            return
        if self.LAPOK[self.lap] == "kesz" or messagebox.askyesno("Telepítő", "Kilép a telepítőből?", parent=self.r):
            self.r.destroy()

    def _naplo(self, s):
        def ir():
            self.log.configure(state="normal")
            self.log.insert("end", s + "\n")
            self.log.see("end")
            self.log.configure(state="disabled")
        self.r.after(0, ir)

    def _inditas(self):
        mod = [k for k, v in self.v_mod.items() if v.get()]
        cel = self.v_cel.get().strip() or str(ALAP_CEL)

        def munka():
            try:
                self.eredmeny = telepit(cel, mod, self.csomag, self.v_asztal.get(), self.v_start.get(), True,
                                        self._naplo, lambda x: self.r.after(0, lambda: self.pb.configure(value=x * 1000)))
            except Exception as e:                    # a varázsló a hibát a Kész lapon mutatja
                self.eredmeny = e
                self._naplo(f"HIBA: {e}")
            self.r.after(600, self._vege)
        threading.Thread(target=munka, daemon=True).start()

    def _vege(self):
        self.lap = self.LAPOK.index("kesz")
        self.mutat()

    def fut(self):
        self.r.mainloop()


def varakozas(pid, cel, max_mp=120):
    """Frissítéskor: megvárja, amíg a futó program kilép (és a programfájl felszabadul)."""
    import ctypes
    k32 = ctypes.windll.kernel32
    h = k32.OpenProcess(0x00100000, False, int(pid))         # SYNCHRONIZE
    if h:
        k32.WaitForSingleObject(h, int(max_mp * 1000))
        k32.CloseHandle(h)
    vege = time.time() + 30
    while fut_e(cel) and time.time() < vege:
        time.sleep(0.5)


def main(argv=None):
    ap = argparse.ArgumentParser(description=f"{EL.NEV} – telepítő")
    ap.add_argument("--csendes", action="store_true", help="telepítés párbeszéd nélkül")
    ap.add_argument("--cel", default=str(ALAP_CEL))
    ap.add_argument("--modulok", default="mind")
    ap.add_argument("--nincs-parancsikon", action="store_true")
    ap.add_argument("--nincs-regisztracio", action="store_true")
    ap.add_argument("--csomag")
    ap.add_argument("--varj", type=int, help="frissítéskor: a futó program folyamatazonosítója, amelynek kilépését megvárja")
    ap.add_argument("--indit", action="store_true", help="a telepítés után a program indítása")
    a = ap.parse_args(argv)
    try:
        csomag = csomag_ut(a.csomag)
    except FileNotFoundError as e:
        print(e)
        return 2
    if a.csendes:
        naplo_ut = Path(tempfile.gettempdir()) / f"{MOD.AZONOSITO}_frissites.log"
        sorok = []
        try:
            if a.varj:
                varakozas(a.varj, a.cel)
            telepit(a.cel, MOD.ertelmez(a.modulok), csomag, not a.nincs_parancsikon, not a.nincs_parancsikon,
                    not a.nincs_regisztracio, naplo=sorok.append)
            if a.indit:
                exe = Path(a.cel) / f"{MOD.AZONOSITO}.exe"
                subprocess.Popen([str(exe)], cwd=str(exe.parent), close_fds=True)
            return 0
        except Exception as e:
            print(f"HIBA: {e}")
            sorok.append(f"HIBA: {e}")
            if a.indit:                                       # frissítés közben: a felhasználó lássa a hibát
                with __import__("contextlib").suppress(Exception):
                    import tkinter as tk
                    from tkinter import messagebox
                    r = tk.Tk()
                    r.withdraw()
                    messagebox.showerror(EL.NEV, f"A frissítés nem sikerült:\n{e}\n\nNapló: {naplo_ut}")
                    r.destroy()
            return 1
        finally:
            with __import__("contextlib").suppress(OSError):
                naplo_ut.write_text("\n".join(sorok) + "\n", encoding="utf-8")
    Varazslo(csomag).fut()
    return 0


if __name__ == "__main__":
    sys.exit(main())
