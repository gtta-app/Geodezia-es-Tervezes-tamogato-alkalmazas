# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Frissítés: új változat keresése a program hivatalos kiadási oldalán, a telepítő letöltése és futtatása.

- Keresés: a kiadási oldal legutóbbi kiadása (verziószám, leírás, a telepítő fájl); kérésre, vagy automatikusan minden
  induláskor és futás közben GYAKORISAG_ORA óránként (Beállítások). Sikertelen keresés után a következő induláskor
  (illetve legkésőbb egy óra múlva) újra próbál; az utolsó keresés ideje és eredménye az állapotban marad.
- Letöltés: a telepítő az ideiglenes mappába; a kiadásnak ellenőrzőösszeget kell tartalmaznia (<telepítő>.sha256
  vagy „SHA256: …” sor a leírásban): a program ellenőrzi a letöltött fájlt, eltérésnél vagy hiányzó összegnél nem
  futtatja. Félbemaradt letöltést töröl.
- Telepítés: a program elindítja a telepítőt csendes módban ugyanabba a mappába, ugyanazokkal a modulokkal; a telepítő
  megvárja, amíg a program kilép, frissít (a saját adatok megmaradnak), majd újraindítja a programot.
Semmit nem tölt le és nem telepít a felhasználó jóváhagyása nélkül."""
import datetime, hashlib, http.client, json, os, re, subprocess, sys, tempfile, urllib.error, urllib.request
from pathlib import Path

import modulok as MOD

API = "https://api.github.com/repos/{tarolo}/releases/latest"
FELHASZNALO_UGYNOK = f"{MOD.AZONOSITO}-frissites"


GYAKORISAG_ORA = 6          # futás közben ennyi óránként keres újra (induláskor mindig)
HIBA_UTAN_PERC = 60         # sikertelen keresés után ennyi perc múlva próbálja újra


def esedekes(all_, most=None, indulas=False):
    """Kell-e most automatikusan keresni? all_: az állapot „frissites” szótára. Induláskor mindig (ha be van
    kapcsolva); futás közben GYAKORISAG_ORA óránként, sikertelen keresés után HIBA_UTAN_PERC perc múlva."""
    if not all_.get("auto", True):
        return False
    if indulas:
        return True
    most = most or datetime.datetime.now()
    try:
        t = datetime.datetime.fromisoformat(all_.get("utolso_ido") or "")
    except ValueError:
        return True
    varj = HIBA_UTAN_PERC * 60 if str(all_.get("eredmeny", "")).startswith("hiba") else GYAKORISAG_ORA * 3600
    return t > most or (most - t).total_seconds() >= varj


def rogzit(all_, r, most=None):
    """Az utolsó keresés ideje és eredménye az állapotba (a Beállításokban látszik)."""
    most = most or datetime.datetime.now()
    all_["utolso_ido"] = most.isoformat(timespec="seconds")
    all_["utolso"] = most.date().isoformat()
    all_["eredmeny"] = (f"hiba: {r}" if isinstance(r, Exception) else
                        f"új változat: {r['verzio']}" if isinstance(r, dict) else "naprakész")


def leiras(all_):
    """„Utolsó keresés: 2026-12-07 08:15 – naprakész” vagy üres."""
    t = (all_.get("utolso_ido") or "").replace("T", " ")[:16]
    return f"Utolsó keresés: {t} – {all_.get('eredmeny', '')}" if t else ""


def naplo(ut, szoveg):
    """Egy sor a program hibanaplójába (a hiba itt nem baj – a naplózás nem akaszthatja meg a programot)."""
    try:
        with open(ut, "a", encoding="utf-8") as f:
            f.write(f"{datetime.datetime.now():%Y-%m-%d %H:%M:%S} frissítés: {szoveg}\n")
    except OSError:
        pass


def verzio_ertek(s):
    """„v1.2.3” / „1.2” → összehasonlítható érték: ((1, 2, 3), 1). A záró nullák nem számítanak (1.0 = 1.0.0), az
    előzetes változat (1.1.0-beta, 1.1.0rc1) régebbi a véglegesnél."""
    m = re.match(r"\s*[vV]?(\d+(?:\.\d+)*)(.*)", str(s or ""))
    if not m:
        return ((0,), 1)
    sz = [int(x) for x in m.group(1).split(".")][:4]
    while len(sz) > 1 and sz[-1] == 0:
        sz.pop()
    elozetes = re.match(r"\s*[-_.+]?\s*(a|b|rc|alpha|beta|pre|dev|preview)", m.group(2), re.I)
    return (tuple(sz), 0 if elozetes else 1)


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
    except (http.client.HTTPException, ValueError) as e:
        raise OSError(f"A kiadási oldal válasza hibás: {e}") from e
    try:
        return _kiadas(v, olvaso)
    except (AttributeError, KeyError, TypeError, ValueError, http.client.HTTPException) as e:
        raise OSError(f"A kiadási oldal válasza nem értelmezhető: {e}") from e


def _kiadas(v, olvaso):
    eszkozok = v.get("assets") or []
    telepito = next((a for a in eszkozok if re.search(r"_telepito_.*\.exe$", a.get("name", ""), re.I)), None)
    sha = None
    if telepito:
        osszeg = next((a for a in eszkozok if a.get("name", "").lower() == telepito["name"].lower() + ".sha256"), None)
        if osszeg:
            try:
                sha = re.search(r"[0-9a-fA-F]{64}", olvaso(osszeg["browser_download_url"]).decode("utf-8",
                                                                                                "replace")).group(0)
            except (OSError, AttributeError, http.client.HTTPException):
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
    if not kiadas.get("sha256"):
        raise OSError("A kiadáshoz nincs ellenőrzőösszeg, ezért a telepítőt nem töltöm le. Töltse le kézzel a "
                      "kiadási oldalról.")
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
    except BaseException as e:
        cel.unlink(missing_ok=True)                        # félbemaradt letöltés
        if isinstance(e, urllib.error.URLError):
            raise OSError(f"A letöltés nem sikerült: {e.reason}") from e
        if isinstance(e, (http.client.HTTPException, ValueError)):
            raise OSError(f"A letöltés nem sikerült: {e}") from e
        raise
    if ossz and kesz < ossz:
        cel.unlink(missing_ok=True)
        raise OSError("A letöltés félbemaradt – a fájlt töröltem.")
    if h.hexdigest() != kiadas["sha256"].lower():
        cel.unlink(missing_ok=True)
        raise OSError("A letöltött telepítő ellenőrzőösszege nem egyezik – a fájlt töröltem, nem futtatom.")
    return cel


def telepit(telepito, program_mappa=None, inditas=True, futtato=subprocess.Popen):
    """A letöltött telepítő indítása csendes módban: ugyanabba a mappába, a bekapcsolt modulokkal, a parancsikonok és a
    regisztráció a korábbiak szerint; a telepítő megvárja a program kilépését, majd újraindítja."""
    prog = Path(program_mappa or MOD.program_mappa())
    info = {}
    try:
        info = json.loads((prog / "telepites.json").read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        pass
    arg = [str(telepito), "--csendes", "--cel", str(prog), "--modulok", ",".join(MOD.betolt()), "--varj", str(os.getpid())]
    if not info.get("parancsikonok"):
        arg.append("--nincs-parancsikon")
    if info and not info.get("regisztracio"):
        arg.append("--nincs-regisztracio")
    if inditas:
        arg.append("--indit")
    # a telepítő ne a programmappában „álljon” (a Windows nem engedné a mappa cseréjét)
    return futtato(arg, close_fds=True, creationflags=0x00000008 | 0x00000200, cwd=tempfile.gettempdir())


def telepitett():
    """Telepítővel telepített példány-e (csak ilyenkor frissíthető helyben)."""
    return getattr(sys, "frozen", False) and (MOD.program_mappa() / "telepites.json").exists()
