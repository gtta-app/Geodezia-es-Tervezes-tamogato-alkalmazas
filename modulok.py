# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""A program moduljai és a bekapcsolt modulok nyilvántartása (modulok.json a program mappájában).

A telepítő írja (a felhasználó választása szerint), és a Beállítások → Modulok fülön módosítható. A ki nem választott
modul füle nem jelenik meg a menüben; a program maga egységes, így egy modul később bármikor bekapcsolható
újratelepítés nélkül. Ha a fájl hiányzik vagy hibás, minden modul be van kapcsolva."""
import json, os, sys
from pathlib import Path

VERZIO = "1.1.1"
NEV = "Geodézia és Tervezés támogató alkalmazás"      # a program neve
NEV_SOROK = ("Geodézia és Tervezés", "támogató alkalmazás")   # két sorban (kezdőlap, telepítő)
TAMOGATAS_EMAIL = "gttasupport@gmail.com"        # visszajelzés, hibajelentés
FRISSITES_TAROLO = "gtta-app/Geodezia-es-Tervezes-tamogato-alkalmazas"   # a hivatalos kiadások tárolója
# A közvetlen küldés fogadócíme és azonosító kulcsa nincs a forráskódban: a program mappájában lévő tamogatas.dat
# fájlból töltődik (kódolva). Ha a fájl nincs meg, a közvetlen küldés nem jelenik meg; a levelezős út ekkor is működik.
TAMOGATAS_URL = ""
TAMOGATAS_KULCS = ""
_MASZK = b"GeodeziaTervezes-tamogatas"


def tamogatas_kodol(url, kulcs):
    """A fogadócím és a kulcs kódolt alakja (a tamogatas.dat tartalma). Nem titkosítás: csak nem olvasható formában
    tárol, hogy a programfájlokban kereséssel ne legyen megtalálható."""
    import base64
    nyers = json.dumps({"url": url, "kulcs": kulcs}).encode("utf-8")
    return base64.b85encode(bytes(b ^ _MASZK[i % len(_MASZK)] for i, b in enumerate(nyers)))


def tamogatas_dekodol(adat):
    import base64
    nyers = base64.b85decode(adat.strip())
    return json.loads(bytes(b ^ _MASZK[i % len(_MASZK)] for i, b in enumerate(nyers)).decode("utf-8"))


def _tamogatas_betolt():
    global TAMOGATAS_URL, TAMOGATAS_KULCS
    for m in (program_mappa(), Path(__file__).resolve().parent):
        ut = m / "tamogatas.dat"
        if ut.is_file():
            try:
                d = tamogatas_dekodol(ut.read_bytes())
                TAMOGATAS_URL, TAMOGATAS_KULCS = str(d.get("url") or ""), str(d.get("kulcs") or "")
            except (OSError, ValueError, KeyError, TypeError):
                pass
            return
AZONOSITO = "GeodeziaTervezes"                    # fájl- és mappanevekben (ékezet nélkül)

# kulcs, a fül sorszáma (Folap), név, rövid leírás
MODULOK = [
    ("bemeres", 0, "Bemérési dokumentáció", "GNSS-mérés → bemérési rajz (DXF), jegyzőkönyv, koordinátajegyzék"),
    ("geo", 1, "Geodéziai számítások", "Tájékozás, sokszögvonal, kiegyenlítés, transzformáció, DTM"),
    ("eing", 8, "E-ING változás", "Változási GML, telekalakítás, vázrajz, területkimutatás"),
    ("kituzes", 2, "Kitűzés előkészítés", "Tervrajz (DXF/DWG) → kitűzési pontok, közműkeresztezések"),
    ("kozmu", 3, "e-közmű SHP → DXF", "Adatszolgáltatás → rétegezett DXF, rétegtábla"),
    ("utcakep", 4, "Utcakép", "Utcakép a CAD-program nézetéhez vagy koordinátához"),
    ("pdf", 5, "PDF-szerkesztő", "Oldalak, átalakítás, szöveg és aláírás, védelem, tömörítés"),
    ("md", 6, "Dokumentum → MD", "PDF, Word, Excel, képek → Markdown"),
    ("tervezes", 9, "Tervezés", "Tervrajzból műszaki leírás, hrsz-érintettség, szelvényezett tervlapok"),
    ("foto", 10, "Fotódokumentáció", "Terepi fényképek helye (GPS) → EOV, párosítás a bemért pontokkal, melléklet"),
]
KULCSOK = [m[0] for m in MODULOK]
# telepíthető csomagok: kulcs, név, leírás, modulok; a közös eszközök bármelyik csomaggal települnek
CSOMAGOK = [
    ("geodezia", "Geodéziai csomag", "Bemérés, geodéziai számítások, E-ING változás, kitűzés, fotódokumentáció",
     ["bemeres", "geo", "eing", "kituzes", "foto"]),
    ("tervezes", "Tervezési csomag", "Műszaki leírás, hrsz-érintettség, tervlapok, e-közmű, utcakép",
     ["tervezes", "kozmu", "utcakep"]),
]
KOZOS = ["pdf", "md"]
# a korábbi változatok modulkészlete (az ennél újabb modul frissítéskor a csomagja szerint kapcsolódik be)
ELSO_KULCSOK = ["bemeres", "geo", "eing", "kituzes", "kozmu", "utcakep", "pdf", "md"]


def csomag_modulok(csomagok):
    """Csomagkulcsok → modulkulcsok (a közös eszközökkel), MODULOK-sorrendben."""
    be = set()
    for k, _, _, mod in CSOMAGOK:
        if k in csomagok:
            be |= set(mod)
    if be:
        be |= set(KOZOS)
    return [k for k in KULCSOK if k in be]


def modul_csomag(kulcs):
    return next((k for k, _, _, mod in CSOMAGOK if kulcs in mod), "kozos")
SORSZAM = {m[0]: m[1] for m in MODULOK}
BEALLITAS_SORSZAM = 7                     # a Beállítások (fogaskerék) mindig látszik


def program_mappa():
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def fajl():
    """A modulok.json helye (a tesztek a BEMERES_MODULOK környezeti változóval másikat adhatnak meg)."""
    return Path(os.environ.get("BEMERES_MODULOK") or program_mappa() / "modulok.json")


def betolt(ut=None):
    """A bekapcsolt modulok kulcsai (a MODULOK sorrendjében); hiányzó / hibás fájlnál mind."""
    ut = Path(ut) if ut else fajl()
    try:
        adat = json.loads(ut.read_text(encoding="utf-8-sig"))
        be = set(adat.get("modulok") if isinstance(adat, dict) else adat)
        ismert = set(adat.get("ismert") or ELSO_KULCSOK) if isinstance(adat, dict) else set(ELSO_KULCSOK)
        csomagok = {modul_csomag(k) for k in be}
        for k in KULCSOK:                       # az azóta megjelent modul a felhasználó csomagja szerint bekapcsol
            if k not in ismert and modul_csomag(k) in csomagok:
                be.add(k)
        be = [k for k in KULCSOK if k in be]
        return be or list(KULCSOK)
    except (OSError, ValueError, TypeError, AttributeError):
        return list(KULCSOK)


def ment(kulcsok, ut=None):
    ut = Path(ut) if ut else fajl()
    be = [k for k in KULCSOK if k in set(kulcsok)]
    if not be:
        raise ValueError("Legalább egy modult be kell kapcsolni.")
    ut.write_text(json.dumps({"verzio": VERZIO, "modulok": be, "ismert": list(KULCSOK)}, ensure_ascii=False, indent=2),
                  encoding="utf-8")
    return be


def ertelmez(szoveg):
    """Parancssori lista („bemeres,geo,eing”, csomagnév: „geodezia”, „tervezes”, vagy „mind”) → kulcsok;
    ismeretlen névnél ValueError. A csomagnév a csomag moduljait és a közös eszközöket jelenti."""
    s = (szoveg or "").strip().lower()
    if s in ("", "mind", "all", "*"):
        return list(KULCSOK)
    kert = [x.strip() for x in s.replace(";", ",").split(",") if x.strip()]
    cs = {k for k, *_ in CSOMAGOK}
    kert = [m for x in kert for m in (csomag_modulok([x]) if x in cs else [x])]
    rossz = [x for x in kert if x not in KULCSOK]
    if rossz:
        raise ValueError(f"Ismeretlen modul: {', '.join(rossz)} (lehetséges: {', '.join(KULCSOK)})")
    return [k for k in KULCSOK if k in kert]


def rejtett_sorszamok(be):
    return {SORSZAM[k] for k in KULCSOK if k not in set(be)}


_tamogatas_betolt()
