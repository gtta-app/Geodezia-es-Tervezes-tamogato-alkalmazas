# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Település → közműszolgáltató (villamos energia, földgáz, ivóvíz, szennyvíz) – tájékoztató adat.

Az adatbázis (szolgaltatok.json) a szolgáltatók és a hatóság által közzétett nyilvános dokumentumokból készül
(epites/szolgaltatok_epit.py): a villamosenergia- és földgázelosztók működési területének településlistái és a
víziközmű-szolgáltatók működési engedélyeinek ellátási területei. Egy településen több szolgáltató is lehet
(településrészenként); a pontos üzemeltetőt az adott terület közmű-adatszolgáltatása adja meg.

Lekérdezés: telepules("Kisapostag") → {"aram": [...], "gaz": [...], "ivoviz": [...], "szennyviz": [...]};
a név kis- és nagybetűtől, ékezettől független; „Budapest” / „Szeged” a kerületeit / városrészeit összesíti."""
import json, os, re, sys
from pathlib import Path

AGAZATOK = {"aram": "villamos energia", "gaz": "földgáz", "ivoviz": "ivóvíz", "szennyviz": "szennyvíz"}
# a jelmagyarázat közműfajtái (e-közmű-kód) → az adatbázis ágazata
KOZMU_AGAZAT = {"EL": "aram", "SZ": "gaz", "VI": "ivoviz", "VE": "szennyviz"}
_HAJT = str.maketrans("áéíóöőúüűÁÉÍÓÖŐÚÜŰ", "aeiooouuuAEIOOOUUU")
_ADAT = None


def _ut():
    for m in (Path(getattr(sys, "_MEIPASS", "")), Path(sys.executable).resolve().parent, Path(__file__).resolve().parent):
        p = m / "szolgaltatok.json"
        if str(m) and p.is_file():
            return p
    return None


def _kulcs(s):
    return re.sub(r"[\s\-.]+", "", str(s or "").lower().translate(_HAJT))


def adat():
    """Az adatbázis (meta + települések); ha nincs, üres."""
    global _ADAT
    if _ADAT is None:
        p = _ut()
        try:
            d = json.loads(p.read_text(encoding="utf-8-sig")) if p else {}
        except (OSError, ValueError):
            d = {}
        d.setdefault("telepulesek", {})
        d.setdefault("meta", {})
        d["_index"] = {_kulcs(n): n for n in d["telepulesek"]}
        _ADAT = d
    return _ADAT


def telepulesek():
    return list(adat()["telepulesek"])


def telepules(nev):
    """A település szolgáltatói ágazatonként (üres dict, ha nincs adat). Budapest / Szeged: a részek összesítve."""
    d = adat()
    t = d["telepulesek"]
    n = d["_index"].get(_kulcs(nev))
    if n:
        return {k: list(v) for k, v in t[n].items()}
    alap = _kulcs(nev)
    reszek = [n for k, n in d["_index"].items() if alap and k.startswith(alap) and re.match(r"[ivx]", k[len(alap):] or "x")]
    if not reszek:
        return {}
    ki = {}
    for r in reszek:
        for ag, lst in t[r].items():
            for s in lst:
                if s not in ki.setdefault(ag, []):
                    ki[ag].append(s)
    return ki


def egyertelmu(nev, agazat):
    """Az ágazat egyetlen szolgáltatója a településen, vagy None (nincs adat / több szolgáltató)."""
    lst = telepules(nev).get(agazat) or []
    return lst[0] if len(lst) == 1 else None


def szoveg(nev):
    """Egy mondatos összefoglaló a műszaki leíráshoz (ágazatonként a szolgáltatók), vagy ""."""
    t = telepules(nev)
    if not t:
        return ""
    reszek = [f"{AGAZATOK[ag]}: {', '.join(t[ag])}" for ag in AGAZATOK if t.get(ag)]
    return (f"{nev} közműszolgáltatói – " + "; ".join(reszek)).rstrip(".") + "." if reszek else ""


def forras():
    m = adat().get("meta", {})
    return (f"Forrás: {m.get('forras', '')} ({m.get('keszult', '')}). {m.get('megjegyzes', '')}").strip()
