# -*- coding: utf-8 -*-
# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""AI-kapcsolatok és az „AI-kapcsolatok” beállítólap.

Helyi modell (semmi nem megy ki a gépről):
- OpenAI-kompatibilis helyi szerver: POST {url}/v1/chat/completions;
- egyszerű saját szerver: POST {url}/chat {prompt, system, max_tokens, temperature} → {text}, GET {url}/health.
  Ha megadunk indítóparancsot, a program szükség esetén elindítja (és hiba után egyszer újraindítja).
Felhős modell: bármely szolgáltató, saját API-kulccsal, három protokoll egyikén – OpenAI-kompatibilis
(POST {cím}/chat/completions), Messages-felület (POST {cím}/messages) vagy generateContent-felület
(POST {cím}/models/{modell}:generateContent). A kulcs Windows DPAPI-val titkosítva tárolódik (%APPDATA%\\Bemeres\\api_kulcs.bin),
csak ugyanaz a Windows-felhasználó tudja visszafejteni; környezeti változóból is megadható.

Használati mód: „helyi_felugyel” (a helyi modell dolgozik, a felhős modell ellenőriz), „helyi” (semmi nem megy ki a
gépről), „felho” (minden AI-feladat a felhős modellé)."""
import ctypes
import json
import os
import queue
import subprocess
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from ctypes import wintypes
import tkinter as tk
from tkinter import messagebox, ttk

import tema as TM

# a felhős modell protokolljai: kulcs → felületi megnevezés (a felhasználó bármely szolgáltatót megadhatja)
FELHO_PROTOKOLLOK = (("openai", "OpenAI-kompatibilis felület (a legtöbb szolgáltató és átjáró)"),
                     ("messages", "Messages-felület"),
                     ("generatecontent", "generateContent-felület"))
# technikai alapértelmezések: protokollonkénti alapcím (ha a felhasználó nem ad meg címet), protokollverzió-fejléc
FELHO_ALAP_URL = {"openai": "",                                   # nincs alapcím: a címet meg kell adni
                  "messages": "https://api.anthropic.com/v1",
                  "generatecontent": "https://generativelanguage.googleapis.com/v1beta"}
FELHO_MESSAGES_VERZIO = ("anthropic-version", "2023-06-01")
FELHO_KULCS_VALTOZO = "BEMERES_AI_KULCS"
TIPUSOK = ("openai", "chat", "nincs")
ALAP = {"helyi_tipus": "nincs", "helyi_url": "", "helyi_modell": "", "helyi_indito": "", "felho": "api",
        "felho_api": "openai", "felho_url": "", "felho_modell": "", "mod": "helyi_felugyel", "felho_engedely": False}
CFG = dict(ALAP)                          # az aktuális beállítás (az alkalmazás állapotfájljából töltődik)
import modulok as _MOD
KULCS_FAJL = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), _MOD.AZONOSITO, "api_kulcs.bin")
_mentes = None                            # visszahívás: a beállítás mentése az állapotfájlba


def betolt(allapot, mentes=None):
    global _mentes
    CFG.clear()
    CFG.update(ALAP)
    mentett = (allapot or {}).get("ai", {}) or {}
    CFG.update({k: v for k, v in mentett.items() if k in ALAP})
    if CFG["helyi_tipus"] not in TIPUSOK:              # korábbi változat beállítása: egyszerű saját szerver
        CFG["helyi_tipus"] = "chat"
    # korábbi változat: csak a Messages-felületet ismerte, protokoll-beállítás nélkül – a régi beállítás így működik tovább
    if "felho_api" not in mentett and (str(mentett.get("felho_modell") or "").strip() or felho_van()):
        CFG["felho_api"] = "messages"
    if CFG["felho_api"] not in FELHO_ALAP_URL:
        CFG["felho_api"] = "openai"
    CFG["felho"] = "api"
    _mentes = mentes
    ertesit()


def ment(allapot):
    allapot["ai"] = dict(CFG)
    if _mentes:
        _mentes()
    ertesit()


# ------------------------------------------------------------------ titkosított kulcstárolás (DPAPI)
class _BLOB(ctypes.Structure):
    _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]


def _dpapi(adat, vedes=True):
    be = _BLOB(len(adat), ctypes.cast(ctypes.create_string_buffer(adat, len(adat)), ctypes.POINTER(ctypes.c_char)))
    ki = _BLOB()
    fn = ctypes.windll.crypt32.CryptProtectData if vedes else ctypes.windll.crypt32.CryptUnprotectData
    args = (ctypes.byref(be), "Bemeres API-kulcs", None, None, None, 0x1, ctypes.byref(ki)) if vedes else \
           (ctypes.byref(be), None, None, None, None, 0x1, ctypes.byref(ki))
    if not fn(*args):
        raise OSError("A Windows titkosítás (DPAPI) nem sikerült.")
    try:
        return ctypes.string_at(ki.pbData, ki.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree(ki.pbData)


def kulcs_ment(kulcs):
    os.makedirs(os.path.dirname(KULCS_FAJL), exist_ok=True)
    with open(KULCS_FAJL, "wb") as f:
        f.write(_dpapi(kulcs.strip().encode("utf-8"), True))
    ertesit()


def kulcs_torol():
    try:
        os.remove(KULCS_FAJL)
    except FileNotFoundError:
        pass
    ertesit()


def kulcs():
    """A tárolt (vagy környezeti változóban megadott) API-kulcs, vagy ''."""
    try:
        with open(KULCS_FAJL, "rb") as f:
            return _dpapi(f.read(), False).decode("utf-8")
    except (OSError, UnicodeDecodeError):
        return os.environ.get(FELHO_KULCS_VALTOZO, "")


def kulcs_forras():
    if os.path.isfile(KULCS_FAJL):
        return "titkosítva tárolva (ezen a Windows-fiókon)"
    if os.environ.get(FELHO_KULCS_VALTOZO):
        return "környezeti változóból"
    return "nincs megadva"


# ------------------------------------------------------------------ helyi modell
def _get(url, timeout=3):
    with urllib.request.urlopen(url, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8") or "{}")


def helyi_el():
    t, url = CFG["helyi_tipus"], CFG["helyi_url"].rstrip("/")
    if t == "nincs":
        return False
    try:
        if t == "chat":
            v = _get(url + "/health", 2)
            return v.get("ok", True)
        _get(url + "/v1/models", 2)
        return True
    except Exception:
        return False


def helyi_modellek():
    """OpenAI-kompatibilis szerver modelljei (ha a /v1/models nem válaszol: /api/tags)."""
    url = CFG["helyi_url"].rstrip("/")
    try:
        return [m["id"] for m in _get(url + "/v1/models").get("data", [])]
    except Exception:
        try:
            return [m["name"] for m in _get(url + "/api/tags").get("models", [])]
        except Exception:
            return []


def helyi_indit(varakozas=60):
    """A helyi szerver (újra)indítása a beállított indítóparanccsal; megvárja, amíg válaszol."""
    parancs = (CFG.get("helyi_indito") or "").strip()
    if not parancs:
        return helyi_el()
    try:
        subprocess.Popen(parancs, shell=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        return False
    t = time.time()
    while time.time() - t < varakozas:
        if helyi_el():
            return True
        time.sleep(2)
    return False


def helyi_chat(prompt, system, max_tokens=300, temperature=0.1):
    """Kérés a beállított helyi modellhez. Vissza: (szöveg, token/s vagy None)."""
    t, url = CFG["helyi_tipus"], CFG["helyi_url"].rstrip("/")
    if t == "nincs":
        raise RuntimeError("Nincs helyi modell beállítva (AI-beállítások).")
    if t == "chat":
        body = json.dumps({"prompt": prompt, "system": system, "max_tokens": max_tokens,
                           "temperature": temperature}).encode("utf-8")
        for kiserlet in (1, 2):
            req = urllib.request.Request(url + "/chat", data=body, headers={"Content-Type": "application/json; charset=utf-8"})
            try:
                with urllib.request.urlopen(req, timeout=300) as r:
                    v = json.loads(r.read().decode("utf-8"))
                return v.get("text", ""), v.get("tok_per_s")
            except urllib.error.HTTPError as e:
                if e.code == 413 or kiserlet == 2:
                    raise
            except (urllib.error.URLError, OSError):
                if kiserlet == 2:
                    raise
            time.sleep(3)                              # pl. alvás után a szerver elakadhat: újraindítás
            if not helyi_indit():
                raise RuntimeError("A helyi modell nem indult el újra. Nézd meg a helyi szerver naplóját.")
    body = json.dumps({"model": CFG["helyi_modell"] or "local", "max_tokens": max_tokens, "temperature": temperature,
                       "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}]}).encode()
    req = urllib.request.Request(url + "/v1/chat/completions", data=body, headers={"Content-Type": "application/json"})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=600) as r:
        v = json.loads(r.read().decode("utf-8"))
    szoveg = v["choices"][0]["message"].get("content", "")
    tok = (v.get("usage") or {}).get("completion_tokens")
    return szoveg, (tok / max(time.time() - t0, 1e-3)) if tok else None


# ------------------------------------------------------------------ felhős modell
def felho_van():
    return bool(kulcs())


def felho_hasznalhato():
    """Mehet-e kérés a felhőbe: van kulcs, a felhasználó engedélyezte, és a mód nem „csak helyi”."""
    return felho_van() and CFG["felho_engedely"] and CFG["mod"] != "helyi"


def helyi_hasznalhato():
    return CFG["mod"] != "felho" and CFG["helyi_tipus"] != "nincs"


def bekotve():
    """Van-e bekötött AI (helyi modell vagy engedélyezett, kulcsos felhős modell). Ha nincs, az AI-elemek nem látszanak,
    és minden funkció a beépített, szabályalapú megoldással működik."""
    return helyi_hasznalhato() or felho_hasznalhato()


_FIGYELOK = []


def figyel(fn):
    """fn(bekotve) – azonnal, majd minden AI-beállítás-változáskor (a felületi elemek mutatása / elrejtése)."""
    _FIGYELOK.append(fn)
    _hiv(fn)


def ertesit():
    for fn in list(_FIGYELOK):
        _hiv(fn)


def _hiv(fn):
    try:
        fn(bekotve())
    except Exception:                                  # megszűnt ablak vagy elem: kimarad
        try:
            _FIGYELOK.remove(fn)
        except ValueError:
            pass


def mutat(w, lathato):
    """Egy felületi elem mutatása / elrejtése; a pack-elrendezésben az eredeti helyére kerül vissza."""
    mgr = w.winfo_manager()
    if not lathato:
        if mgr == "pack":
            testverek = w.master.pack_slaves()
            i = testverek.index(w) if w in testverek else len(testverek)
            w._ai_pack = (w.pack_info(), testverek[i + 1:])
            w.pack_forget()
        elif mgr == "grid":
            w._ai_grid = True
            w.grid_remove()
        return
    if mgr:
        return
    if getattr(w, "_ai_pack", None):
        info, utana = w._ai_pack
        info = dict(info)
        info["in_"] = info.pop("in", w.master)
        elott = next((s for s in utana if s.winfo_exists() and s.winfo_manager() == "pack"), None)
        w.pack(**info, **({"before": elott} if elott is not None else {}))
    elif getattr(w, "_ai_grid", False):
        w.grid()


def felho_cim(protokoll=None):
    """A felhős modell alapcíme: a megadott cím, vagy a protokoll alapértelmezése ('' ha nincs)."""
    protokoll = protokoll or CFG.get("felho_api") or "openai"
    return (str(CFG.get("felho_url") or "").strip() or FELHO_ALAP_URL.get(protokoll, "")).rstrip("/")


def _felho_keres(protokoll, alap, k, modell, system, prompt, max_tokens):
    """(URL, fejlécek, törzs) a protokoll szerint."""
    fej = {"content-type": "application/json"}
    if protokoll == "openai":
        url = alap if alap.endswith("/chat/completions") else alap + "/chat/completions"
        fej["Authorization"] = "Bearer " + k
        torzs = {"model": modell, "max_tokens": max_tokens, "temperature": 0.2,
                 "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}]}
    elif protokoll == "messages":
        url = alap if alap.endswith("/messages") else alap + "/messages"
        fej["x-api-key"] = k
        fej[FELHO_MESSAGES_VERZIO[0]] = FELHO_MESSAGES_VERZIO[1]
        torzs = {"model": modell, "max_tokens": max_tokens, "system": system,
                 "messages": [{"role": "user", "content": prompt}]}
    elif protokoll == "generatecontent":
        nev = modell[len("models/"):] if modell.startswith("models/") else modell
        url = f"{alap}/models/{urllib.parse.quote(nev, safe='-._~')}:generateContent"
        fej["x-goog-api-key"] = k                       # fejlécben, nem a címben: így naplóba sem kerül
        torzs = {"systemInstruction": {"parts": [{"text": system}]},
                 "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                 "generationConfig": {"maxOutputTokens": max_tokens}}
    else:
        raise RuntimeError(f"Felhős modell: ismeretlen protokoll ({protokoll}).")
    return url, fej, json.dumps(torzs).encode("utf-8")


def _felho_valasz(protokoll, v):
    """A válasz szövege a protokoll szerint."""
    if protokoll == "openai":
        valasztas = (v.get("choices") or [{}])[0]
        if valasztas.get("finish_reason") == "content_filter":
            raise RuntimeError("Felhős modell: a szolgáltató elutasította a kérést.")
        return (valasztas.get("message") or {}).get("content") or ""
    if protokoll == "messages":
        if v.get("stop_reason") == "refusal":
            raise RuntimeError("Felhős modell: a szolgáltató elutasította a kérést.")
        return "".join(b.get("text", "") for b in v.get("content", []) if b.get("type") == "text")
    jeloltek = v.get("candidates") or []
    if not jeloltek:
        ok = (v.get("promptFeedback") or {}).get("blockReason")
        raise RuntimeError("Felhős modell: a szolgáltató elutasította a kérést" + (f" ({ok})." if ok else "."))
    return "".join(p.get("text", "") for p in ((jeloltek[0].get("content") or {}).get("parts") or []))


def felho_chat(system, prompt, max_tokens=16000, modell=None, kulcs_=None, protokoll=None):
    """Kérés a felhős modellhez a beállított protokollal (OpenAI-kompatibilis, Messages vagy generateContent)."""
    k = kulcs_ or kulcs()
    if not k:
        raise RuntimeError("Nincs API-kulcs megadva a felhős modellhez (Beállítások › AI-kapcsolatok).")
    protokoll = protokoll or CFG.get("felho_api") or "openai"
    modell = str(modell or CFG.get("felho_modell") or "").strip()
    if not modell:
        raise RuntimeError("Felhős modell: add meg a modell nevét (Beállítások › AI-kapcsolatok › Modell).")
    alap = felho_cim(protokoll)
    if not alap:
        raise RuntimeError("Felhős modell: add meg a szolgáltató címét (Beállítások › AI-kapcsolatok › Cím), "
                           "pl. https://…/v1.")
    url, fej, body = _felho_keres(protokoll, alap, k, modell, system, prompt, max_tokens)
    req = urllib.request.Request(url, data=body, headers=fej)
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            v = json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        reszlet = e.read().decode("utf-8", "replace")[:300]
        if e.code in (401, 403):
            raise RuntimeError("Felhős modell: érvénytelen API-kulcs vagy nincs jogosultság.") from e
        if e.code == 404:
            raise RuntimeError(f"Felhős modell: ismeretlen modell vagy rossz cím ({modell}; {alap}).") from e
        if e.code == 429:
            raise RuntimeError("Felhős modell: túl sok kérés, próbáld újra kicsit később.") from e
        raise RuntimeError(f"Felhős modell: API-hiba ({e.code}): {reszlet}") from e
    except urllib.error.URLError as e:
        raise RuntimeError(f"Felhős modell: nem érhető el (hálózat): {e.reason}") from e
    except (OSError, ValueError) as e:                  # időtúllépés, megszakadt kapcsolat, nem JSON válasz
        raise RuntimeError(f"Felhős modell: nem érhető el vagy hibás választ adott ({e}).") from e
    if not isinstance(v, dict):
        raise RuntimeError("Felhős modell: váratlan válaszformátum.")
    return _felho_valasz(protokoll, v)


def kerdez(system, prompt, max_tokens=1500, hosszu=False):
    """Általános AI-kérés a beállított mód szerint. hosszu=True: hosszú bemenet (dokumentum) – az egyszerű /chat
    végpontú szerver ehhez jellemzően kicsi, ilyenkor a felhős vagy az OpenAI-kompatibilis helyi modell megy.
    Vissza: (szöveg, forrás-leírás)."""
    helyi_ok = helyi_hasznalhato() and not (hosszu and CFG["helyi_tipus"] == "chat")
    if CFG["mod"] == "felho" or (not helyi_ok and felho_hasznalhato()):
        if not felho_hasznalhato():
            raise RuntimeError("A felhős modell nincs engedélyezve vagy nincs API-kulcs (Beállítások › AI-kapcsolatok).")
        return felho_chat(system, prompt, max_tokens), f"felhős modell ({CFG['felho_modell']})"
    if helyi_ok:
        return helyi_chat(prompt, system, max_tokens)[0], "helyi modell"
    raise RuntimeError("Ehhez a feladathoz nincs megfelelő AI beállítva: hosszú szöveghez OpenAI-kompatibilis helyi "
                       "modell vagy engedélyezett felhős modell kell (Beállítások › AI-kapcsolatok).")


# ------------------------------------------------------------------ felület
class AiLap(ttk.Frame):
    def __init__(self, szulo, app=None):
        super().__init__(szulo, padding=(0, 0, 0, 12))
        self.app = app
        self.v = {k: tk.StringVar(value=str(CFG[k])) for k in ("helyi_tipus", "helyi_url", "helyi_modell", "helyi_indito",
                                                                 "felho_url", "felho_modell", "mod")}
        self.protokoll_v = tk.StringVar(value=dict(FELHO_PROTOKOLLOK).get(CFG.get("felho_api"), FELHO_PROTOKOLLOK[0][1]))
        self.engedely = tk.BooleanVar(value=bool(CFG["felho_engedely"]))
        self._q = queue.Queue()
        self._felulet()
        self._kulcs_allapot()
        self._q_figyel()

    def _felulet(self):
        felso = ttk.Frame(self)
        felso.pack(fill="x")
        felso.columnconfigure((0, 1), weight=1, uniform="k")

        k = ttk.LabelFrame(felso, text="Helyi modell (a gépen fut, semmi nem megy ki)", padding=12, style="Card.TLabelframe")
        k.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        for ertek, szoveg in (("openai", "OpenAI-kompatibilis helyi szerver"),
                              ("chat", "Egyszerű saját szerver (/chat végpont)"),
                              ("nincs", "Nincs helyi modell")):
            ttk.Radiobutton(k, text=szoveg, value=ertek, variable=self.v["helyi_tipus"],
                            command=self._tipus_valt).pack(anchor="w", pady=1)
        r = ttk.Frame(k, style="Card.TFrame")
        r.pack(fill="x", pady=(10, 0))
        r.columnconfigure(1, weight=1)
        ttk.Label(r, text="Cím (URL)").grid(row=0, column=0, sticky="w")
        ttk.Entry(r, textvariable=self.v["helyi_url"]).grid(row=0, column=1, sticky="we", padx=6, pady=2)
        ttk.Label(r, text="Modell").grid(row=1, column=0, sticky="w")
        self.modell_cb = ttk.Combobox(r, textvariable=self.v["helyi_modell"])
        self.modell_cb.grid(row=1, column=1, sticky="we", padx=6, pady=2)
        ttk.Button(r, text="Lekérés", command=self._modellek, padding=(8, 4)).grid(row=1, column=2)
        ttk.Label(r, text="Indítóparancs").grid(row=2, column=0, sticky="w")
        ttk.Entry(r, textvariable=self.v["helyi_indito"]).grid(row=2, column=1, columnspan=2, sticky="we", padx=6, pady=2)
        g = ttk.Frame(k, style="Card.TFrame")
        g.pack(fill="x", pady=(10, 0))
        ttk.Button(g, text="Kapcsolat próbája", command=self._helyi_proba).pack(side="left")
        self.g_indit = ttk.Button(g, text="Szerver indítása", command=self._helyi_indit)
        self.g_indit.pack(side="left", padx=6)
        self.helyi_info = ttk.Label(k, style="CardMuted.TLabel", wraplength=420,
                                    text="Add meg a helyi szerver címét (pl. http://127.0.0.1:8000). Az indítóparancs "
                                         "nem kötelező: ha megadod, a program szükség esetén elindítja a szervert.")
        self.helyi_info.pack(fill="x", pady=(8, 0))

        k = ttk.LabelFrame(felso, text="Felhős modell (saját API-kulccsal)", padding=12, style="Card.TLabelframe")
        k.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        r = ttk.Frame(k, style="Card.TFrame")
        r.pack(fill="x")
        r.columnconfigure(1, weight=1)
        ttk.Label(r, text="Felület").grid(row=0, column=0, sticky="w")
        self.protokoll_cb = ttk.Combobox(r, textvariable=self.protokoll_v, state="readonly",
                                         values=[n for _, n in FELHO_PROTOKOLLOK])
        self.protokoll_cb.grid(row=0, column=1, columnspan=2, sticky="we", padx=6, pady=2)
        self.protokoll_cb.bind("<<ComboboxSelected>>", lambda ev: self._protokoll_valt())
        ttk.Label(r, text="Cím (URL)").grid(row=1, column=0, sticky="w")
        ttk.Entry(r, textvariable=self.v["felho_url"]).grid(row=1, column=1, columnspan=2, sticky="we", padx=6, pady=2)
        self.url_tipp = ttk.Label(r, style="CardMuted.TLabel", wraplength=380)
        self.url_tipp.grid(row=2, column=1, columnspan=2, sticky="w", padx=6)
        ttk.Label(r, text="Modell").grid(row=3, column=0, sticky="w")
        ttk.Entry(r, textvariable=self.v["felho_modell"]).grid(row=3, column=1, columnspan=2, sticky="we", padx=6, pady=2)
        ttk.Label(r, text="API-kulcs").grid(row=4, column=0, sticky="w")
        self.kulcs_v = tk.StringVar()
        self.kulcs_e = ttk.Entry(r, textvariable=self.kulcs_v, show="•")
        self.kulcs_e.grid(row=4, column=1, sticky="we", padx=6, pady=2)
        self.mutat = tk.BooleanVar(value=False)
        ttk.Checkbutton(r, text="mutat", variable=self.mutat,
                        command=lambda: self.kulcs_e.config(show="" if self.mutat.get() else "•")).grid(row=4, column=2)
        self._url_tipp()
        g = ttk.Frame(k, style="Card.TFrame")
        g.pack(fill="x", pady=(10, 0))
        ttk.Button(g, text="Kulcs mentése", style="Accent.TButton", command=self._kulcs_ment).pack(side="left")
        ttk.Button(g, text="Kulcs próbája", command=self._felho_proba).pack(side="left", padx=6)
        ttk.Button(g, text="Kulcs törlése", command=self._kulcs_torol).pack(side="left")
        self.kulcs_info = ttk.Label(k, style="CardMuted.TLabel", wraplength=420)
        self.kulcs_info.pack(fill="x", pady=(8, 0))
        ttk.Checkbutton(k, text="Felhős modell engedélyezése", variable=self.engedely,
                        command=self.mentes).pack(anchor="w", pady=(8, 0))
        ttk.Label(k, text="Bekapcsolva az AI-feladatok adatai (mérési kódok, jelentések, dokumentumszöveg) a "
                          "kiválasztott szolgáltató szervereire kerülnek.", style="CardMuted.TLabel", wraplength=420).pack(anchor="w", padx=(24, 0))

        also = ttk.Frame(self)
        also.pack(fill="both", expand=True, pady=(14, 0))
        also.columnconfigure((0, 1), weight=1, uniform="a")
        also.rowconfigure(0, weight=1)
        k = ttk.LabelFrame(also, text="Használat", padding=12, style="Card.TLabelframe")
        k.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        for ertek, szoveg, magyar in (
                ("helyi_felugyel", "Helyi modell dolgozik, a felhős modell ellenőriz (ajánlott)",
                 "A tömeges, egyszerű feladatokat a helyi modell végzi; ha engedélyezett, a felhős modell ellenőrzi."),
                ("helyi", "Csak helyi modell", "Semmilyen adat nem hagyja el a gépet."),
                ("felho", "Csak felhős modell", "Minden AI-feladat a felhőben fut (internet kell).")):
            ttk.Radiobutton(k, text=szoveg, value=ertek, variable=self.v["mod"], command=self.mentes).pack(anchor="w",
                                                                                                         pady=(6, 0))
            ttk.Label(k, text=magyar, style="CardMuted.TLabel", wraplength=420).pack(anchor="w", padx=(24, 0))

        k = ttk.LabelFrame(also, text="Próba", padding=12, style="Card.TLabelframe")
        k.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        self.proba_v = tk.StringVar(value="Sorold be egy szóval: „KPE védőcső vége”")
        e = ttk.Entry(k, textvariable=self.proba_v)
        e.pack(fill="x")
        e.bind("<Return>", lambda ev: self._proba())
        ttk.Button(k, text="Kérdés a beállított AI-tól", command=self._proba).pack(anchor="w", pady=(8, 0))
        self.proba_t = TM.regisztral(tk.Text(k, wrap="word", height=8, relief="flat", padx=10, pady=8,
                                             highlightthickness=1, font=TM.BETU["alap"]), "szoveg")
        self.proba_t.pack(fill="both", expand=True, pady=(8, 0))
        for v in self.v.values():
            v.trace_add("write", lambda *a: self.mentes())
        self._tipus_valt()

    # ------------------------------------------------------------------ műveletek
    def mentes(self):
        for k, v in self.v.items():
            CFG[k] = v.get().strip()
        CFG["felho_api"] = self._protokoll()
        CFG["felho_engedely"] = bool(self.engedely.get())
        if self.app is not None and hasattr(self.app, "allapot"):
            ment(self.app.allapot)

    def _protokoll(self):
        """A kiválasztott felhős protokoll kulcsa."""
        nev = self.protokoll_v.get()
        return next((k for k, n in FELHO_PROTOKOLLOK if n == nev), "openai")

    def _url_tipp(self):
        self._info(self.url_tipp, "Elhagyható: üresen a felület alapértelmezett címe érvényes."
                   if FELHO_ALAP_URL.get(self._protokoll()) else
                   "Kötelező: a szolgáltató vagy átjáró címe, pl. https://…/v1")

    def _protokoll_valt(self):
        self._url_tipp()
        self.mentes()

    def _tipus_valt(self):
        t = self.v["helyi_tipus"].get()
        self.g_indit.state(["!disabled"] if t != "nincs" else ["disabled"])
        self.modell_cb.state(["!disabled"] if t == "openai" else ["disabled"])
        self.mentes()

    def _hatter(self, munka, kesz):
        """Háttérszálas munka; az eredményt a fő szál dolgozza fel (a tkinter nem szálbiztos)."""
        def fut():
            try:
                r = munka()
            except Exception as e:
                r = e
            self._q.put(lambda: kesz(r))
        threading.Thread(target=fut, daemon=True).start()

    def _q_figyel(self):
        try:
            while True:
                self._q.get_nowait()()
        except queue.Empty:
            pass
        if self.winfo_exists():
            self.after(100, self._q_figyel)

    def _info(self, cimke, szoveg, fajta=""):
        cimke.config(text=szoveg, style={"ok": "Ok.TLabel", "hiba": "Hiba.TLabel"}.get(fajta, "CardMuted.TLabel"))

    def _modellek(self):
        self._info(self.helyi_info, "Modellek lekérése…")
        self._hatter(helyi_modellek, lambda r: (
            self.modell_cb.config(values=r if isinstance(r, list) else []),
            self._info(self.helyi_info, f"{len(r)} modell: " + ", ".join(r[:6]) if isinstance(r, list) and r else
                       "Nem kaptam modellistát – fut a szerver ezen a címen?", "ok" if isinstance(r, list) and r else "hiba")))

    def _helyi_proba(self):
        self.mentes()
        self._info(self.helyi_info, "Kapcsolódás…")

        def munka():
            if not helyi_el():
                raise RuntimeError("A szerver nem válaszol ezen a címen.")
            t = time.time()
            szoveg, tok = helyi_chat("Válaszolj egy szóval: működsz?", "Rövid válaszokat adsz.", max_tokens=10)
            return szoveg.strip(), time.time() - t, tok
        self._hatter(munka, lambda r: self._info(self.helyi_info, f"Hiba: {r}", "hiba") if isinstance(r, Exception) else
                     self._info(self.helyi_info, f"Működik ✔  válasz: „{r[0][:40]}” ({r[1]:.1f} s"
                                + (f", {r[2]:.1f} token/s)" if r[2] else ")"), "ok"))

    def _helyi_indit(self):
        self.mentes()
        if not (CFG.get("helyi_indito") or "").strip():
            self._info(self.helyi_info, "Nincs indítóparancs megadva – a szervert kézzel kell elindítani.", "hiba")
            return
        self._info(self.helyi_info, "A helyi szerver indul…")
        self._hatter(helyi_indit, lambda r: self._info(self.helyi_info, "Fut ✔" if r is True else
                                                       "Nem indult el – nézd meg a helyi szerver naplóját.",
                                                       "ok" if r is True else "hiba"))

    def _kulcs_allapot(self):
        self._info(self.kulcs_info, f"Kulcs: {kulcs_forras()}. A kulcs Windows DPAPI-val titkosítva tárolódik; sima "
                                    "szövegként sehová nem kerül.")

    def _kulcs_ment(self):
        k = self.kulcs_v.get().strip()
        if not k:
            messagebox.showinfo("API-kulcs", "Írd be az API-kulcsot.", parent=self)
            return
        try:
            kulcs_ment(k)
        except OSError as e:
            messagebox.showwarning("API-kulcs", str(e), parent=self)
            return
        self.kulcs_v.set("")
        self._kulcs_allapot()
        self.mentes()

    def _kulcs_torol(self):
        if os.path.isfile(KULCS_FAJL) and messagebox.askyesno("API-kulcs", "Törlöm a tárolt API-kulcsot?", parent=self):
            kulcs_torol()
        self._kulcs_allapot()

    def _felho_proba(self):
        self.mentes()
        k = self.kulcs_v.get().strip() or kulcs()
        if not k:
            self._info(self.kulcs_info, "Nincs kulcs megadva.", "hiba")
            return
        if not CFG.get("felho_modell"):
            self._info(self.kulcs_info, "Add meg a modell nevét (a szolgáltató dokumentációjában találod).", "hiba")
            return
        if not felho_cim(CFG["felho_api"]):
            self._info(self.kulcs_info, "Ehhez a felülethez meg kell adni a szolgáltató címét (Cím mező).", "hiba")
            return
        self._info(self.kulcs_info, "Próbakérés a felhős modellhez…")
        protokoll = CFG["felho_api"]

        def munka():
            t = time.time()
            return felho_chat("Rövid válaszokat adsz.", "Válaszolj egy szóval: működsz?", 50, kulcs_=k,
                              protokoll=protokoll), time.time() - t
        self._hatter(munka, lambda r: self._info(self.kulcs_info, f"Hiba: {r}", "hiba") if isinstance(r, Exception) else
                     self._info(self.kulcs_info, f"A kulcs működik ✔  ({CFG['felho_modell']}, {r[1]:.1f} s): „{r[0][:40]}”"
                                + ("" if self.kulcs_v.get().strip() == "" else " – ne felejtsd el menteni."), "ok"))

    def _proba(self):
        self.mentes()
        kerdes = self.proba_v.get().strip()
        if not kerdes:
            return
        self.proba_t.delete("1.0", "end")
        self.proba_t.insert("end", "Dolgozik…")

        def munka():
            t = time.time()
            szoveg, forras = kerdez("Rövid, pontos válaszokat adsz magyarul.", kerdes, 400)
            return szoveg, forras, time.time() - t
        self._hatter(munka, lambda r: (self.proba_t.delete("1.0", "end"), self.proba_t.insert(
            "end", f"Hiba: {r}" if isinstance(r, Exception) else f"[{r[1]}, {r[2]:.1f} s]\n\n{r[0].strip()}")))
