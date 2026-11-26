# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""AI-segéd az E-ING változáshoz (a beállított helyi vagy felhős modellel – ai_beallitas.kerdez).

Elv: az AI csak *értelmez és fogalmaz*. A szöveges utasításból ellenőrzött műveleti tervet (JSON) készít, amelyet a
program a felhasználó jóváhagyása után determinisztikusan hajt végre; geometriát, területet, azonosítót nem az AI
számol. Ezen felül az ellenőrzési hibákat magyarázza el, és megfogalmazza a változás leírását.
"""
import json, math, re

from . import geom as GE
from . import kodok as K
from .valtozas import TIPUSOK

MUVELETEK = {
    "terulet_osztas": "egy földrészletből adott területű rész levágása (párhuzamos vagy forgó vonallal)",
    "egyenlo_osztas": "egy földrészlet felosztása n egyenlő területű részre párhuzamos vonalakkal",
    "felosztas_rajz": "felosztás a térképen megrajzolt vágóvonallal",
    "egyesites": "földrészletek egyesítése (az első marad meg)",
    "hatarrendezes_rajz": "telekhatár-rendezés a megrajzolt új határvonallal",
    "muvelesi_ag": "művelési ág / minőségi osztály változása egy földrészleten",
    "hrsz_atnevezes": "egy új földrészlet helyrajzi számának átírása",
    "kijeloles": "földrészletek kijelölése",
    "ellenorzes": "a változási állomány ellenőrzése",
}
IRANYOK = ("utca", "eszak", "del", "kelet", "nyugat")

SYSTEM_PARANCS = """Magyar földmérő program parancsértelmezője vagy. A felhasználó utasításából EGYETLEN JSON-objektumot adsz
vissza, magyarázat nélkül. Mezők:
{"muvelet": <egy ezek közül: %s>,
 "hrsz": [helyrajzi számok, ahogy a felhasználó írta, pl. "102", "102/3"],
 "terulet": <m², ha adott területű részt kér, különben null>,
 "reszek": <egész, ha n egyenlő részt kér, különben null>,
 "mod": "parhuzamos" vagy "forgo" (alapértelmezés: parhuzamos),
 "irany": <melyik oldallal párhuzamos / melyik oldalról vágjon: %s; alapértelmezés: "utca">,
 "uj_hrsz": [új helyrajzi számok, ha megadta, különben []],
 "muvelesi_ag": <művelési ág neve, ha kérte, különben null>, "minosegi_osztaly": <egész 1-8 vagy null>,
 "megjegyzes": <rövid magyarázat a felhasználónak, ha valami hiányzik>}
Csak azt töltsd ki, ami az utasításban szerepel; semmit ne találj ki."""

SYSTEM_HIBAK = """Tapasztalt magyar földmérő vagy. Az E-ING változási állomány ellenőrzésének hibalistáját kapod.
Írd le röviden, közérthetően, pontokba szedve, hogy MI a teendő az egyes hibáknál (csoportosítsd az azonosakat).
Ne találj ki új hibát, ne írj általános tanácsokat; csak a kapott listára válaszolj. Legfeljebb 12 pont."""

SYSTEM_LEIRAS = """Magyar földmérő vagy. A változási vázrajzhoz rövid, hivatalos hangvételű szöveget írsz a kapott
adatokból (változás típusa, előtte és utána állapot, területek). Két rész: 1) "A változás jellege:" egy sorban (pl.
"Telekfelosztás"); 2) "Műszaki leírás:" 3–6 mondatban. Csak a kapott számokat használd, ne találj ki adatot."""


def _van_ai():
    import ai_beallitas as AI
    return AI.bekotve()


def _kerdez(system, prompt, max_tokens=600, hosszu=False):
    import ai_beallitas as AI
    return AI.kerdez(system, prompt, max_tokens=max_tokens, hosszu=hosszu)


# ================================================================ utasítás → terv
def parancs(szoveg, allomany, kijelolt=()):
    """Vissza: (terv dict, forrás). A tervet a hivó ellenőrzi (ellenoriz_terv) és a felhasználóval jóváhagyatja."""
    hrszek = sorted({f.get("HRSZ") for f in allomany.tipusu("FOLDRESZLETEK")}, key=_rend)
    kontextus = (f"Az állomány földrészletei: {', '.join(hrszek[:200])}.\n"
                 f"Kijelölve: {', '.join(o.get('HRSZ') for o in kijelolt) or 'semmi'}.\n"
                 f"Utasítás: {szoveg}")
    valasz, forras = _kerdez(SYSTEM_PARANCS % (", ".join(MUVELETEK), ", ".join(IRANYOK)), kontextus, 400, hosszu=True)
    return json_kinyer(valasz), forras


def json_kinyer(s):
    m = re.search(r"\{.*\}", s or "", re.S)
    if not m:
        raise ValueError("Az AI nem adott értelmezhető választ (JSON hiányzik).")
    return json.loads(m.group(0))


def _rend(h):
    return [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", h or "")]


def ellenoriz_terv(terv, allomany, kijelolt=()):
    """A terv ellenőrzése és kiegészítése. Vissza: (rendezett terv, emberi leírás). Hibánál ValueError."""
    if not isinstance(terv, dict):
        raise ValueError("Az AI válasza nem objektum.")
    m = terv.get("muvelet")
    if m not in MUVELETEK:
        raise ValueError(f"Ismeretlen művelet: {m!r}.")
    hrsz = [str(h).strip() for h in (terv.get("hrsz") or []) if str(h).strip()]
    if not hrsz and kijelolt:
        hrsz = [o.get("HRSZ") for o in kijelolt if o.tipus == "FOLDRESZLETEK"]
    hianyzo = [h for h in hrsz if allomany.foldreszlet(h) is None]
    if hianyzo:
        raise ValueError(f"Nincs ilyen földrészlet az állományban: {', '.join(hianyzo)}.")
    ki = {"muvelet": m, "hrsz": hrsz}
    if m in ("terulet_osztas", "egyenlo_osztas", "felosztas_rajz", "muvelesi_ag", "hrsz_atnevezes") and len(hrsz) != 1:
        raise ValueError("Ehhez pontosan egy földrészlet kell (írd be a hrsz-t vagy jelöld ki).")
    if m in ("egyesites", "hatarrendezes_rajz") and len(hrsz) < 2:
        raise ValueError("Ehhez legalább két földrészlet kell.")
    if m == "terulet_osztas":
        t = _szam(terv.get("terulet"))
        f = allomany.foldreszlet(hrsz[0])
        if t is None or not 0 < t < GE.poligon(f.geometria).area:
            raise ValueError("A levágandó terület hiányzik vagy nagyobb, mint a földrészlet.")
        ki["terulet"] = t
    if m == "egyenlo_osztas":
        n = terv.get("reszek")
        if not isinstance(n, int) or not 2 <= n <= 50:
            raise ValueError("A részek száma 2 és 50 közötti egész legyen.")
        ki["reszek"] = n
    if m in ("terulet_osztas", "egyenlo_osztas"):
        ki["mod"] = "forgo" if terv.get("mod") == "forgo" else "parhuzamos"
        ki["irany"] = terv.get("irany") if terv.get("irany") in IRANYOK else "utca"
    uj = [str(h).strip() for h in (terv.get("uj_hrsz") or []) if str(h).strip()]
    foglalt = {f.get("HRSZ") for f in allomany.tipusu("FOLDRESZLETEK")} - set(hrsz)
    if any(h in foglalt for h in uj):
        raise ValueError(f"Az új hrsz már létezik: {', '.join(h for h in uj if h in foglalt)}.")
    ki["uj_hrsz"] = uj
    if m == "hrsz_atnevezes" and len(uj) != 1:
        raise ValueError("Add meg az új helyrajzi számot.")
    if m == "muvelesi_ag":
        nev = (terv.get("muvelesi_ag") or "").strip().lower()
        kod = next((k for k, v in K.muvelesi_agak().items() if v.lower() == nev and k != K.NEM_ISMERT_MUVAG), None)
        if kod is None:
            raise ValueError(f"Ismeretlen művelési ág: {terv.get('muvelesi_ag')!r}.")
        ki["muvelesi_ag"] = kod
        mo = terv.get("minosegi_osztaly")
        ki["minosegi_osztaly"] = (1000001500 + int(mo)) if isinstance(mo, int) and 1 <= mo <= 8 and \
            kod not in K.NEM_TERMOFOLD and kod != K.ERDO else K.NEM_ERTELMEZETT_MINOSEG
    return ki, leiras(ki)


def _szam(v):
    try:
        return float(str(v).replace(",", ".").replace(" ", ""))
    except (TypeError, ValueError):
        return None


def leiras(t):
    m = t["muvelet"]
    h = ", ".join(t["hrsz"])
    if m == "terulet_osztas":
        s = f"A(z) {h} földrészletből {t['terulet']:.0f} m² levágása {'forgó' if t['mod'] == 'forgo' else 'párhuzamos'} " \
            f"vonallal ({_irany_nev(t['irany'])})"
    elif m == "egyenlo_osztas":
        s = f"A(z) {h} földrészlet felosztása {t['reszek']} egyenlő részre ({_irany_nev(t['irany'])} párhuzamosan)"
    elif m == "muvelesi_ag":
        s = f"A(z) {h} művelési ága: {K.muvelesi_agak()[t['muvelesi_ag']]}" + (
            f", {K.minoseg_szam(t['minosegi_osztaly'])}. osztály" if K.minoseg_szam(t['minosegi_osztaly']) else "")
    else:
        s = f"{MUVELETEK[m][0].upper()}{MUVELETEK[m][1:]}" + (f": {h}" if h else "")
    if t.get("uj_hrsz"):
        s += f"; új hrsz: {', '.join(t['uj_hrsz'])}"
    return s + "."


def _irany_nev(i):
    return {"utca": "az utcafronttal", "eszak": "az északi oldallal", "del": "a déli oldallal",
            "kelet": "a keleti oldallal", "nyugat": "a nyugati oldallal"}[i]


# ================================================================ irány: melyik oldallal párhuzamos
def oldal(allomany, f, irany="utca"):
    """A földrészlet referenciaoldala (a, b): utca = a közterülettel (BC01–BC08) közös leghosszabb határszakasz;
    égtáj = az a határél, amelynek kifelé mutató normálisa leginkább abba az irányba néz."""
    p = GE.poligon(f.geometria)
    if irany == "utca":
        kozter = [GE.poligon(o.geometria) for o in allomany.tipusu("FOLDRESZLETEK")
                  if o is not f and (o.get("OBJ_FELS") or "").startswith("BC") and o.geometria]
        legj, hmax = None, 1.0
        for q in kozter:
            m = p.boundary.intersection(q.boundary.buffer(0.02))
            for v in getattr(m, "geoms", [m]):
                if v.geom_type != "LineString":
                    continue
                c = list(v.coords)
                for a_, b_ in zip(c, c[1:]):                # a közös határ leghosszabb egyenes szakasza
                    h = math.dist(a_, b_)
                    if h > hmax:
                        legj, hmax = (a_, b_), h
        if legj is not None:
            return legj
        irany = "eszak"                            # nincs közterület-szomszéd: északi oldal
    cel = {"eszak": (0, 1), "del": (0, -1), "kelet": (1, 0), "nyugat": (-1, 0)}[irany]
    gy = GE.gyuruk(p)[0]                           # óramutató szerint: a kifelé mutató normális az él bal oldala
    legj, best = None, -2
    for a, b in zip(gy, gy[1:]):
        dx, dy = b[0] - a[0], b[1] - a[1]
        h = math.hypot(dx, dy)
        if h < 0.5:
            continue
        nx, ny = -dy / h, dx / h                   # óramutató szerinti körüljárásnál ez kifelé mutat
        s = (nx * cel[0] + ny * cel[1]) + h * 1e-4
        if s > best:
            legj, best = (a, b), s
    return legj


def vagovonalak(allomany, terv):
    """A terület szerinti / egyenlő osztás vágóvonalai a tervből."""
    f = allomany.foldreszlet(terv["hrsz"][0])
    p = GE.poligon(f.geometria)
    a, b = oldal(allomany, f, terv["irany"])
    if terv["muvelet"] == "egyenlo_osztas":
        return GE.egyenlo_reszek(p, terv["reszek"], a, b)
    if terv["mod"] == "forgo":
        v, _ = GE.forgo_osztas(p, terv["terulet"], a, b)
    else:
        v, _ = GE.parhuzamos_osztas(p, terv["terulet"], a, b)
    return [v]


# ================================================================ magyarázat, leírás
def hibak_magyarazata(hibak):
    if not hibak:
        return "Az ellenőrzés nem talált hibát.", "–"
    sorok = "\n".join(f"- [{h.szint}] {h.kod}: {h.uzenet}" for h in hibak[:60])
    if not _van_ai():
        return hibak_teendoi(hibak), "beépített teendőlista"
    try:
        return _kerdez(SYSTEM_HIBAK, sorok, 700, hosszu=True)
    except Exception as e:                       # nincs alkalmas AI: a beépített teendőlista
        return hibak_teendoi(hibak), f"beépített teendőlista (AI nem érhető el: {e})"


def valtozas_leirasa(allomany, naplo, elotte, utana, valtozastipus=None):
    def sor(lista):
        return "; ".join(f"{d['hrsz']}: {d['terulet']} m²" + (" (" + ", ".join(
            f"{x['betu'] or '–'} {K.muvelesi_agak().get(x['muv'], '')} {x['ter']} m²" for x in d["alr"]) + ")" if d["alr"] else "")
            for d in lista)
    prompt = (f"Napló: {' | '.join(naplo[-20:])}\nVáltozás előtt: {sor(elotte)}\nVáltozás után: {sor(utana)}")
    if not _van_ai():
        return leiras_sablon(valtozastipus, elotte, utana), "sablon"
    try:
        return _kerdez(SYSTEM_LEIRAS, prompt, 500, hosszu=True)
    except Exception as e:
        return leiras_sablon(valtozastipus, elotte, utana), f"sablon (AI nem érhető el: {e})"


# ================================================================ AI nélkül is: szabályalapú értelmező és szövegek
_SZAM = {"két": 2, "ketto": 2, "kettő": 2, "három": 3, "harom": 3, "négy": 4, "negy": 4, "öt": 5, "hat": 6, "hét": 7,
         "nyolc": 8, "kilenc": 9, "tíz": 10, "tiz": 10}
_IRANY = (("utc", "utca"), ("észak", "eszak"), ("eszak", "eszak"), ("dél", "del"), ("del", "del"),
          ("kelet", "kelet"), ("nyugat", "nyugat"))


def szabaly_ertelmez(szoveg):
    """Gyakori magyar utasítások értelmezése AI nélkül. Vissza: terv (dict) vagy None, ha nem egyértelmű."""
    s = szoveg.lower().replace("²", "2")
    ter = re.search(r"(\d+(?:[.,]\d+)?)\s*(?:m2|m\b|négyzetméter|negyzetmeter)", s)
    db = re.search(r"\b(\d+|" + "|".join(_SZAM) + r")\s*(?:egyenlő|egyenlo)?\s*(?:részre|reszre|darabra|telekre)", s)
    s_hrsz = s
    for m in (ter, db):
        if m:
            s_hrsz = s_hrsz.replace(m.group(0), " ")
    s_hrsz = re.sub(r"\d\s*\.?\s*(?:minőségi|minosegi)?\s*(?:osztály|osztaly)", " ", s_hrsz)
    hrsz = re.findall(r"(?<![\d/])(\d{1,6}(?:/\d{1,4})*)(?![\d/])", s_hrsz)
    terv = {"hrsz": hrsz, "uj_hrsz": [], "mod": "forgo" if re.search(r"forg", s) else "parhuzamos",
            "irany": next((v for k, v in _IRANY if k in s), "utca")}
    if re.search(r"egyesít|egyesit|összevon|osszevon", s):
        terv["muvelet"] = "egyesites"
    elif re.search(r"(?:nevezd|írd|ird)\s+át|átnevez|atnevez|\bnév|legyen a hrsz", s) and len(hrsz) >= 2:
        terv.update(muvelet="hrsz_atnevezes", hrsz=hrsz[:1], uj_hrsz=hrsz[1:2])
    elif re.search(r"oszd|osztás|osztas|feloszt|vágj|vagj|vág le|vag le|levág|levag", s):
        if db:
            n = db.group(1)
            terv.update(muvelet="egyenlo_osztas", reszek=int(n) if n.isdigit() else _SZAM[n])
        elif ter:
            terv.update(muvelet="terulet_osztas", terulet=float(ter.group(1).replace(",", ".")))
        else:
            terv["muvelet"] = "felosztas_rajz"
        terv["hrsz"] = hrsz[:1]
    elif re.search(r"határrendez|hatarrendez", s):
        terv["muvelet"] = "hatarrendezes_rajz"
    elif re.search(r"művelési ág|muvelesi ag", s) or any(v.lower() in s for v in K.muvelesi_agak().values()):
        nev = next((v for k, v in K.muvelesi_agak().items() if v.lower() in s and k != K.NEM_ISMERT_MUVAG), None)
        mo = re.search(r"(\d)\s*\.?\s*(?:minőségi|minosegi)?\s*(?:osztály|osztaly)", s)
        terv.update(muvelet="muvelesi_ag", muvelesi_ag=nev, minosegi_osztaly=int(mo.group(1)) if mo else None)
    elif re.search(r"ellenőr|ellenor", s):
        terv["muvelet"] = "ellenorzes"
    elif re.search(r"jelöld|jelold|kijelöl|kijelol", s):
        terv["muvelet"] = "kijeloles"
    else:
        return None
    return terv


def parancs_vegyes(szoveg, allomany, kijelolt=()):
    """Előbb a szabályalapú értelmező; ha az nem egyértelmű, az AI (ha van alkalmas beállítás)."""
    t = szabaly_ertelmez(szoveg)
    if t is not None:
        return t, "szabályalapú értelmező"
    if not _van_ai():
        raise ValueError("A parancsot nem ismertem fel. Fogalmazza meg így, például: „a 103-at oszd fel 3 egyenlő "
                         "részre”, „vond össze a 101-et és a 102-t”, „a 105 művelési ága legyen szántó 3”.")
    return parancs(szoveg, allomany, kijelolt)


TEENDOK = {
    "SEMA": "A séma (XSD) szerinti hiba: a megnevezett mező hiányzik vagy rossz típusú. Javítsd az objektum adatait "
            "(dupla kattintás); régi sémájú állománynál kérj új, 2.8-as adatszolgáltatást.",
    "KOTELEZO": "Töltsd ki a kötelező mezőt (dupla kattintás az objektumon).",
    "OBJ_FELS": "Az objektumféleség ezen a rétegen nem használható: válassz a felkínált kódok közül.",
    "MUVEL_AG": "Adj meg érvényes művelési ágat (a „nem ismert” technikai kód nem adható vissza). Belterületi, "
                "teljesen kivett földrészletnél a földrészlet MUVEL_AG mezője „kivett”, máshol üres.",
    "MIN_OSZT": "Kivett, halastó és erdő művelési ágnál a minőségi osztály „nem értelmezett” (7545).",
    "TERULET": "A JOGI_TERULET nem egyezik a számított területtel. A változásnál a program újraszámolja; régi, nem "
               "érintett objektumnál csak tájékoztató.",
    "TERULET_OSSZEG": "Az alrészletek / minőségi osztályok területösszege eltér: futtasd újra a változást, vagy "
                      "igazítsd a területeket.",
    "ATFEDES": "Két felület átfedi egymást: egyeztesd a határvonalakat (közös töréspontok).",
    "LEFEDES": "Az alrészletek / minőségi osztályok nem fedik le pontosan a földrészletet.",
    "RESZLETPONT": "A felület töréspontjában nincs részletpont. A változásnál a program pótolja; kézi szerkesztés "
                   "után futtasd újra a változást, vagy vedd fel a pontot.",
    "PONTSZAM": "Ismétlődő pontszám: a változási állományon belül minden pontszám egyedi legyen.",
    "EPULET_SZAM": "Az épületek számozása földrészletenként 1-től folytonos legyen.",
    "EPULET_FELIRAT": "Az épület felirata a sorszámból képzett „1.ép”, „2.ép” formájú legyen.",
    "EPULET_HATAR": "Az épület kilóg a földrészletből: ellenőrizd a vágóvonalat vagy az épület körvonalát.",
    "FRSZ_ID": "Az FRSZ_ID a befogadó földrészlet GEOBJ_ID-ja legyen; új földrészletnél üres.",
    "ALR_ID": "Az ALR_ID nem létező alrészletre mutat; új minőségi osztálynál hagyd üresen.",
    "ALATORES": "Egy alrészletnél nincs betűjel; több alrészletnél mindegyiknek egyedi betűjel kell.",
    "ALRESZLET": "Hiányzik az alrészlet (csak teljesen kivett bel- és zártkerti földrészletnél maradhat el).",
    "MINOSEG": "Hiányzik a minőségi osztály objektum.",
    "HRSZ": "Ismétlődő helyrajzi szám: írd át az egyiket.",
    "VALTOZAS": "Jogot, alrészletet, minőségi osztályt nem módosítani, hanem törölni és újként felvenni kell.",
    "KIS_TERULET": "0,5 m² alatti objektumot nem kell létrehozni: csatold a legnagyobb szomszédjához.",
    "KORULJARAS": "A felület körüljárása nem óramutató szerinti; a program mentéskor rendezi.",
}


def hibak_teendoi(hibak):
    """AI nélküli magyarázat: hibakódonként a teendő, az előfordulások száma és egy példa."""
    csop = {}
    for h in hibak:
        csop.setdefault((h.szint, h.kod), []).append(h)
    sorok = []
    for (szint, kod), l in csop.items():
        pelda = l[0].uzenet if len(l[0].uzenet) < 160 else l[0].uzenet[:157] + "…"
        sorok.append(f"• {kod} ({len(l)}×, {'hiba' if szint == 'hiba' else 'figyelmeztetés'}): "
                     f"{TEENDOK.get(kod, 'Lásd az üzenetet.')}\n    pl. {pelda}")
    return "\n".join(sorok) or "Az ellenőrzés nem talált hibát."


def leiras_sablon(valtozastipus, elotte, utana):
    """AI nélküli változásleírás az adatokból."""
    nev = TIPUSOK.get(valtozastipus or "", "Változás").split(" (")[0]
    e = ", ".join(f"{d['hrsz']} ({d['terulet']} m²)" for d in elotte)
    u = ", ".join(f"{d['hrsz']} ({d['terulet']} m²)" for d in utana)
    szoveg = f"A változás jellege: {nev}\nMűszaki leírás: "
    if elotte or utana:
        szoveg += f"A változás előtti állapot: {e or '–'}. A változás utáni állapot: {u or '–'}. "
        osszeg_e, osszeg_u = sum(d["terulet"] or 0 for d in elotte), sum(d["terulet"] or 0 for d in utana)
        szoveg += f"Az érintett terület összesen {osszeg_u} m²" + (" (változatlan)." if osszeg_e == osszeg_u
                                                                  else f" (a változás előtt {osszeg_e} m²).")
    return szoveg
