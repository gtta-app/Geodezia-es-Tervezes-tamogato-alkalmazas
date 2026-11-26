# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Telepítés-nyilvántartás és eltávolítás (a telepítővel közös rész).

A telepítő a program mappájába telepites.json-t ír (verzió, parancsikonok, regisztráció), és a Windows „Telepített
alkalmazások” listájába a felhasználó saját ágán (HKCU) regisztrál – rendszergazdai jog nem kell.
Eltávolítás: GeodeziaTervezes.exe --eltavolitas [--csendes] [--adatokkal]. A saját adatok (beállítások, cégadatok, aláírásképek,
naplók) alapból megmaradnak egy mentési mappában, és a következő telepítés visszaveszi őket."""
import json, os, shutil, subprocess, sys, tempfile
from pathlib import Path

REG_KULCS = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\GeodeziaTervezes"
NEV = "Geodézia és Tervezés támogató alkalmazás"
KIADO = "Csóka Dávid"
# a program mappájához képest; ezek a felhasználó adatai, frissítéskor és eltávolításkor megőrzendők
# (adat_mappa.txt: ha a felhasználó külön adatmappát állított be, pl. egy külső folyamattal közöset)
MEGORZENDO = ["adat_mappa.txt", "bemeres_app.json", "felugyelet.json", "ai_naplo.jsonl", "modulok.json", "sablon/ceg.json", "sablon/kepek", "sablon_sajat"]


def helyi_mappa():
    return Path(os.environ.get("LOCALAPPDATA", os.path.expanduser("~"))) / "GeodeziaTervezes"


def mentes_mappa():
    return helyi_mappa() / "mentett"


def adatok_ment(prog, cel=None):
    """A megőrzendő felhasználói adatok átmásolása (cel: alapból a mentési mappa); a másolt relatív utak listája."""
    prog, cel = Path(prog), Path(cel or mentes_mappa())
    ki = []
    for rel in MEGORZENDO:
        f = prog / rel
        if not f.exists():
            continue
        c = cel / rel
        c.parent.mkdir(parents=True, exist_ok=True)
        if f.is_dir():
            shutil.copytree(f, c, dirs_exist_ok=True)
        else:
            shutil.copy2(f, c)
        ki.append(rel)
    return ki


def adatok_vissza(prog, forras=None, felulir=False):
    """A mentett adatok visszamásolása a program mappájába (a meglévőt csak felulir=True esetén cseréli)."""
    prog, forras = Path(prog), Path(forras or mentes_mappa())
    ki = []
    for rel in MEGORZENDO:
        f = forras / rel
        if not f.exists():
            continue
        c = prog / rel
        if c.exists() and not felulir and not f.is_dir():
            continue
        c.parent.mkdir(parents=True, exist_ok=True)
        if f.is_dir():
            shutil.copytree(f, c, dirs_exist_ok=True)
        else:
            shutil.copy2(f, c)
        ki.append(rel)
    return ki


# ------------------------------------------------------------------ regisztráció (HKCU, csak Windows)
def regisztral(prog, verzio, meret_kb):
    import winreg
    prog = Path(prog)
    exe = prog / "GeodeziaTervezes.exe"
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, REG_KULCS) as k:
        for nev, ertek in (("DisplayName", NEV), ("DisplayVersion", verzio), ("Publisher", KIADO),
                           ("InstallLocation", str(prog)), ("DisplayIcon", str(prog / "geodezia_tervezes.ico")),
                           ("UninstallString", f'"{exe}" --eltavolitas'),
                           ("QuietUninstallString", f'"{exe}" --eltavolitas --csendes')):
            winreg.SetValueEx(k, nev, 0, winreg.REG_SZ, ertek)
        for nev, ertek in (("NoModify", 1), ("NoRepair", 1), ("EstimatedSize", int(meret_kb))):
            winreg.SetValueEx(k, nev, 0, winreg.REG_DWORD, ertek)


def regisztracio_torol():
    try:
        import winreg
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, REG_KULCS)
        return True
    except OSError:
        return False


def telepites_info(prog):
    try:
        return json.loads((Path(prog) / "telepites.json").read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return {}


# ------------------------------------------------------------------ eltávolítás
def eltavolit(prog, adatokkal=False, varj_pid=None):
    """Parancsikonok, regisztráció törlése, adatok mentése; a program mappáját egy háttérben induló parancsfájl törli,
    miután a futó program (varj_pid) kilépett. Visszaadja a parancsfájl útját (vagy None, ha közvetlenül törölt)."""
    prog = Path(prog)
    info = telepites_info(prog)
    for lnk in info.get("parancsikonok", []):
        try:
            Path(lnk).unlink()
        except OSError:
            pass
    if info.get("regisztracio"):
        regisztracio_torol()
    if adatokkal:
        for m in (Path(os.environ.get("APPDATA", "")) / "GeodeziaTervezes", helyi_mappa()):
            if m.is_absolute() and m.name == "GeodeziaTervezes" and len(m.parts) > 2:
                shutil.rmtree(m, ignore_errors=True)
    else:
        adatok_ment(prog)
    if varj_pid is None:
        shutil.rmtree(prog, ignore_errors=True)
        return None
    return torlo_indit(prog, varj_pid)


def torlo_parancs(prog, varj_pid):
    """A háttérben futó törlés PowerShell-szkriptje: megvárja a program kilépését, majd törli a mappát (újrapróbálva).
    Az út Unicode-ban megy át (-EncodedCommand), így ékezetes felhasználónévnél is működik."""
    ut = str(prog).replace("'", "''")
    return (f"try {{ Wait-Process -Id {int(varj_pid)} -Timeout 600 -ErrorAction Stop }} catch {{}}\n"
            f"$p = '{ut}'\n"
            "for ($i = 0; $i -lt 15 -and (Test-Path -LiteralPath $p); $i++) {\n"
            "  Remove-Item -LiteralPath $p -Recurse -Force -ErrorAction SilentlyContinue\n"
            "  if (Test-Path -LiteralPath $p) { Start-Sleep -Seconds 1 }\n"
            "}\n")


def torlo_indit(prog, varj_pid):
    import base64
    kod = base64.b64encode(torlo_parancs(prog, varj_pid).encode("utf-16-le")).decode("ascii")
    return subprocess.Popen(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                             "-EncodedCommand", kod],
                            creationflags=0x08000000 | 0x00000200,         # ablak nélkül, saját folyamatcsoport
                            # (DETACHED_PROCESS-szel a PowerShell konzol nélkül el sem indul)
                            close_fds=True, cwd=tempfile.gettempdir())


def _ikon(r, prog):
    try:
        import logo
        logo.ablak_ikon(r, Path(prog) / "geodezia_tervezes.ico")
    except Exception:
        pass


def fut(argv):
    """GeodeziaTervezes.exe --eltavolitas [--csendes] [--adatokkal]"""
    prog = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
    if not (prog / "telepites.json").exists():
        msg = "Ez a példány nem a telepítővel került fel (nincs telepites.json), ezért nem távolítható el így."
        if "--csendes" in argv:
            print(msg)
        else:
            import tkinter as tk
            from tkinter import messagebox
            r = tk.Tk()
            _ikon(r, prog)
            r.withdraw()
            messagebox.showwarning(NEV, msg)
            r.destroy()
        return 1
    adatokkal = "--adatokkal" in argv
    if "--csendes" not in argv:
        import tkinter as tk
        from tkinter import ttk
        r = tk.Tk()
        _ikon(r, prog)
        r.title(f"{NEV} – eltávolítás")
        r.resizable(False, False)
        valasz = {"ok": False}
        f = ttk.Frame(r, padding=18)
        f.pack()
        ttk.Label(f, text=f"Eltávolítja a programot?\n{prog}", justify="left").pack(anchor="w")
        tart = tk.BooleanVar(value=True)
        ttk.Checkbutton(f, text="Saját adataim megtartása (beállítások, cégadatok, aláírásképek, naplók, kulcsok)\n"
                                "– egy későbbi telepítés visszaveszi őket", variable=tart).pack(anchor="w", pady=12)
        g = ttk.Frame(f)
        g.pack(anchor="e")
        ttk.Button(g, text="Eltávolítás", command=lambda: (valasz.update(ok=True), r.destroy())).pack(side="left")
        ttk.Button(g, text="Mégse", command=r.destroy).pack(side="left", padx=(6, 0))
        r.mainloop()
        if not valasz["ok"]:
            return 1
        adatokkal = not tart.get()
    eltavolit(prog, adatokkal, varj_pid=os.getpid())
    return 0
