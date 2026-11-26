# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Frissítés: új változat keresése a program hivatalos kiadási oldalán, a telepítő letöltése és futtatása.

- Keresés: a kiadási oldal legutóbbi kiadása (verziószám, leírás, a telepítő fájl); kérésre, vagy induláskor naponta
  egyszer (Beállítások › Névjegy).
- Letöltés: a telepítő az ideiglenes mappába; ha a kiadásban van ellenőrzőösszeg (<telepítő>.sha256 vagy
  „SHA256: …” sor a leírásban), a letöltött fájlt a program ellenőrzi, és eltérésnél nem futtatja.
- Telepítés: a program elindítja a telepítőt csendes módban ugyanabba a mappába, ugyanazokkal a modulokkal; a telepítő
  megvárja, amíg a program kilép, frissít (a saját adatok megmaradnak), majd újraindítja a programot.
Semmit nem tölt le és nem telepít a felhasználó jóváhagyása nélkül."""
import hashlib, json, os, re, subprocess, sys, tempfile, urllib.error, urllib.request
from pathlib import Path

import modulok as MOD

API = "https://api.github.com/repos/{tarolo}/releases/latest"
FELHASZNALO_UGYNOK = f"{MOD.AZONOSITO}-frissites"


def verzio_ertek(s):
    """„v1.2.3” / „1.2” → (1, 2, 3) összehasonlításhoz."""
    return tuple(int(x) for x in re.findall(r"\d+", str(s))[:4]) or (0,)


def ujabb(uj, regi=None):
    return verzio_ertek(uj) > verzio_ertek(regi or MOD.VERZIO)


def _get(url, idotullepes=20):
    req = urllib.request.Request(url, headers={"User-Agent": FELHASZNALO_UGYNOK, "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=idotullepes) as r:
        return r.read()


def legujabb(tarolo=None, olvaso=_get):
    """A legutóbbi kiadás: {'verzio', 'cim', 'leiras', 'telepito': {'nev', 'url', 'meret'}, 'sha256', 'oldal'}
    vagy None (nincs kiadás). Hálózati hibánál OSError."""
    tarolo = tarolo or MOD.FRISSITES_TAROLO
    if not tarolo:
        return None
    try:
        v = json.loads(olvaso(API.format(tarolo=tarolo)).decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise OSError(f"A kiadási oldal hibát adott ({e.code}).") from e
    except urllib.error.URLError as e:
        raise OSError(f"Nincs kapcsolat a kiadási oldallal: {e.reason}") from e
    eszkozok = v.get("assets") or []
    telepito = next((a for a in eszkozok if re.search(r"_telepito_.*\.exe$", a.get("name", ""), re.I)), None)
    sha = None
    if telepito:
        osszeg = next((a for a in eszkozok if a.get("name", "").lower() == telepito["name"].lower() + ".sha256"), None)
        if osszeg:
            try:
                sha = re.search(r"[0-9a-fA-F]{64}", olvaso(osszeg["browser_download_url"]).decode("utf-8",
                                                                                                "replace")).group(0)
            except (OSError, AttributeError):
                sha = None
    if not sha:
        m = re.search(r"SHA-?256\s*[:=]\s*([0-9a-fA-F]{64})", v.get("body") or "", re.I)
        sha = m.group(1) if m else None
    return {"verzio": (v.get("tag_name") or "").lstrip("vV"), "cim": v.get("name") or v.get("tag_name") or "",
            "leiras": v.get("body") or "", "oldal": v.get("html_url") or "",
            "telepito": {"nev": telepito["name"], "url": telepito["browser_download_url"],
                         "meret": telepito.get("size") or 0} if telepito else None,
            "sha256": sha.lower() if sha else None}


def letolt(kiadas, cel_mappa=None, haladas=lambda x: None, nyito=None):
    """A telepítő letöltése (és az ellenőrzőösszeg ellenőrzése). Vissza: a letöltött fájl útja."""
    t = kiadas.get("telepito")
    if not t:
        raise OSError("A kiadásban nincs telepítő.")
    cel = Path(cel_mappa or tempfile.mkdtemp(prefix="frissites_")) / t["nev"]
    cel.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(t["url"], headers={"User-Agent": FELHASZNALO_UGYNOK})
    h = hashlib.sha256()
    try:
        with (nyito or urllib.request.urlopen)(req, timeout=60) as r, open(cel, "wb") as f:
            ossz = int(r.headers.get("Content-Length") or t.get("meret") or 0)
            kesz = 0
            while True:
                blokk = r.read(1 << 16)
                if not blokk:
                    break
                f.write(blokk)
                h.update(blokk)
                kesz += len(blokk)
                if ossz:
                    haladas(kesz / ossz)
    except urllib.error.URLError as e:
        raise OSError(f"A letöltés nem sikerült: {e.reason}") from e
    if kiadas.get("sha256") and h.hexdigest() != kiadas["sha256"]:
        cel.unlink(missing_ok=True)
        raise OSError("A letöltött telepítő ellenőrzőösszege nem egyezik – a fájlt töröltem, nem futtatom.")
    return cel


def telepit(telepito, program_mappa=None, inditas=True, futtato=subprocess.Popen):
    """A letöltött telepítő indítása csendes módban: ugyanabba a mappába, a bekapcsolt modulokkal, a parancsikonok és a
    regisztráció a korábbiak szerint; a telepítő megvárja a program kilépését, majd újraindítja."""
    prog = Path(program_mappa or MOD.program_mappa())
    info = {}
    try:
        info = json.loads((prog / "telepites.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pass
    arg = [str(telepito), "--csendes", "--cel", str(prog), "--modulok", ",".join(MOD.betolt()), "--varj", str(os.getpid())]
    if not info.get("parancsikonok"):
        arg.append("--nincs-parancsikon")
    if info and not info.get("regisztracio"):
        arg.append("--nincs-regisztracio")
    if inditas:
        arg.append("--indit")
    return futtato(arg, close_fds=True, creationflags=0x00000008 | 0x00000200)   # leválasztva, új folyamatcsoport


def telepitett():
    """Telepítővel telepített példány-e (csak ilyenkor frissíthető helyben)."""
    return getattr(sys, "frozen", False) and (MOD.program_mappa() / "telepites.json").exists()
