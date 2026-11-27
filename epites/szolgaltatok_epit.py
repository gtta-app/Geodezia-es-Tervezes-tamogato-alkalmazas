# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""A település → közműszolgáltató adatbázis (szolgaltatok.json) előállítása a szolgáltatók és a hatóság által
közzétett hivatalos dokumentumokból (működési engedélyek / elosztói üzletszabályzatok településlistás mellékletei).

Használat: python epites/szolgaltatok_epit.py <forrásmappa> [kimenet.json]
A forrásmappában a letöltött dokumentumok (fájlnevük szerint értelmezve):
  aram_*.pdf / aram_*.html   – villamosenergia-elosztók területi illetékessége
  gaz_*.pdf / gaz_*.html     – földgázelosztók ellátott települései
  viz_engedelyek.zip         – a víziközmű-szolgáltatók működési engedélyei (1. melléklet: ellátási terület)
  viz_engedelyesek.xlsx      – a víziközmű-szolgáltatók listája (teljes név)
A településneveket a hivatalos településlistához (eing/eing_kodok.json) illeszti; a „Településrész (Település)”
alakból a település kerül be. Ami nem illeszthető, kimarad (a jelentés felsorolja)."""
import datetime, html, io, json, os, re, sys, zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from eing import kodok as K                                         # noqa: E402

TELEPULESEK = sorted(K.telepulesek(), key=len, reverse=True)
BP = [n for n in TELEPULESEK if n.startswith("Budapest")]
# kerületekre / városrészekre bontott városok (a hivatalos listában pl. „Szeged I ker.Szőreg”): a forrásban a város
# neve áll – ilyenkor minden része kap
_RESZ = re.compile(r"^(\S+)\s+(?:[IVX]+\.?\s*(?:ker|K)|[IVX]+\.)")
VAROSRESZEK = {}
for _n in TELEPULESEK:
    _m = _RESZ.match(_n)
    if _m and not _n.startswith("Budapest"):
        VAROSRESZEK.setdefault(_m.group(1), []).append(_n)
ALAP = [n for n in TELEPULESEK if not n.startswith("Budapest") and n not in {x for v in VAROSRESZEK.values() for x in v}]
ALAP += [v for v in VAROSRESZEK if v not in ALAP]
_KIS = {n.lower(): n for n in ALAP}
_RX = re.compile(r"(?<![\wáéíóöőúüű])(" + "|".join(re.escape(n) for n in ALAP) + r"|Budapest)(?![\wáéíóöőúüű])", re.I)
_ONK = re.compile(r"\s*(?:Nagyközség(?:i)?|Község(?:i)?|Város(?:a)?|Megyei Jogú Város)?\s*(?:Önkormányzat|Polgármesteri)", re.I)

# a forrásfájl → a szolgáltató neve (a dokumentum címlapja szerint)
NEVEK = {
    "aram_eon_eszak_dunantul": "E.ON Észak-dunántúli Áramhálózati Zrt.",
    "aram_eon_del_dunantul": "E.ON Dél-dunántúli Áramhálózati Zrt.",
    "aram_elmu": "ELMŰ Hálózati Kft.",
    "aram_mvm_demasz": "MVM Démász Áramhálózati Kft.",
    "aram_mvm_emasz": "MVM Émász Áramhálózati Kft.",
    "aram_opus_titasz": "OPUS TITÁSZ Zrt.",
    "gaz_mvm_egaz_degaz": "MVM Égáz-Dégáz Földgázhálózati Zrt.",
    "gaz_mvm_fogaz": "MVM Főgáz Földgázhálózati Kft.",
    "gaz_opus_tigaz": "OPUS TIGÁZ Zrt.",
    "gaz_eon_kozep_dunantul": "E.ON Közép-dunántúli Gázhálózati Zrt.",
    "gaz_eon_del_dunantul": "E.ON Dél-dunántúli Gázhálózati Zrt.",
}


_HAJT = str.maketrans("áéíóöőúüűÁÉÍÓÖŐÚÜŰ", "aeiooouuuAEIOOOUUU")


def _hajtott(s):
    return re.sub(r"[\s\-]+", "", s.lower().translate(_HAJT))


_HAJTOTT = {}
for _n in ALAP:
    _HAJTOTT.setdefault(_hajtott(_n), []).append(_n)


def _kozeli(s):
    """Elírt név a forrásban (pl. „Dunakilti”, „Zalagyömrő”): a legközelebbi hivatalos név, ha egyértelmű és nagyon
    hasonló (azonos kezdőbetű, ≥ 0,88 hasonlóság, a második legjobb érezhetően rosszabb)."""
    import difflib
    h = _hajtott(s)
    if not (4 <= len(h) <= 30) or not h.isalpha():
        return None
    jel = [(difflib.SequenceMatcher(None, h, k).ratio(), k) for k in _HAJTOTT if k[:1] == h[:1] and abs(len(k) - len(h)) <= 3]
    jel.sort(reverse=True)
    if jel and jel[0][0] >= 0.88 and (len(jel) == 1 or jel[1][0] < jel[0][0] - 0.04) and len(_HAJTOTT[jel[0][1]]) == 1:
        return _HAJTOTT[jel[0][1]][0]
    return None


def _kanonikus(s):
    """A hivatalos településnév; ha a forrás ékezetben / kötőjelben eltér (pl. „Alcsutdoboz”), az egyértelmű
    ékezet nélküli egyezés is elfogadott."""
    s = s.strip()
    if s.lower() == "budapest":
        return "Budapest"
    n = _KIS.get(s.lower())
    if n:
        return n
    j = _HAJTOTT.get(_hajtott(s)) if 3 <= len(s) <= 40 else None
    return j[0] if j and len(j) == 1 else None


def nevek_szovegbol(t, onkormanyzat_nelkul=False, budapest=True):
    """A szövegben előforduló (hivatalos) településnevek. Kimarad: a postai cím városa (irányítószám után), kérésre a
    „Név Önkormányzat” alak és Budapest (a hatóság címe minden engedélyben szerepel)."""
    ki = []
    for m in _RX.finditer(t):
        if onkormanyzat_nelkul and _ONK.match(t, m.end()):
            continue
        if re.search(r"\d{4}\s*,?\s*$", t[max(0, m.start() - 8):m.start()]):
            continue                                   # cím: „1081 Budapest”, „5600 Békéscsaba”
        if not budapest and m.group(1).lower() == "budapest":
            continue
        n = _kanonikus(m.group(1))
        if n:
            ki.append(n)
    return ki


def _pdf_oldalak(forras):
    import pypdfium2 as P
    d = P.PdfDocument(forras)
    return [d[i].get_textpage().get_text_range().replace("\r", "") for i in range(len(d))]


def _html_szoveg(ut):
    t = open(ut, encoding="utf-8", errors="replace").read()
    t = re.sub(r"<script.*?</script>|<style.*?</style>", "", t, flags=re.S)
    return html.unescape(re.sub(r"<[^>]+>", "\n", t))


def _suru(oldalak, min_db=15):
    """A településlistás oldalak: ahol legalább min_db különböző településnév áll (és a közöttük lévők)."""
    db = [len(set(nevek_szovegbol(t))) for t in oldalak]
    jo = [i for i, x in enumerate(db) if x >= min_db]
    if not jo:
        return []
    vege = jo[-1]
    while vege + 1 < len(oldalak) and db[vege + 1] >= 3:          # a lista folytatólapja (kevesebb névvel)
        vege += 1
    return [oldalak[i] for i in range(jo[0], vege + 1) if db[i] >= 3]


def felsorolas(oldalak):
    """Vesszős felsorolás (E.ON, ELMŰ, Émász): „Településrész (Település)” → Település, „Név - rész” → Név."""
    t = " ".join(_suru(oldalak))
    t = re.sub(r"-\s*\n\s*", "-", t).replace("\n", " ")
    ki = []
    for elem in re.split(r",", t):
        e = elem.strip()
        m = re.search(r"\(([^)]+)\)", e)
        if m and _kanonikus(m.group(1)):
            ki.append(_kanonikus(m.group(1)))
            resz = _kanonikus(e[:m.start()].strip())      # a „rész” is önálló település (pl. Pálosvörösmart)
            if resz:
                ki.append(resz)
            continue
        e = re.sub(r"\(.*?\)", "", e).strip()
        elso = re.split(r"\s+-\s*|\s*-\s+", e)[0].strip()
        n = _kanonikus(elso) or (_kozeli(elso) if " " not in elso else None)
        if n:
            ki.append(n)
        else:                                          # a fejléccel / lapfejjel összeolvadt elem: a benne lévő nevek
            ki += nevek_szovegbol(elem)
    return ki


def szamozott_tablazat(oldalak):
    """Számozott sorok (OPUS TITÁSZ): „158. Körösnagyharsány Békés” – csak az első név (a vármegye nem)."""
    ki = []
    for t in _suru(oldalak, 20):
        for sor in t.splitlines():
            m = re.match(r"\s*(?:\d[\d ]*)?\.\s+(.+)$", sor)   # a sorszám széteshet („35 7 .”, vagy külön sorba)
            if m:
                n = nevek_szovegbol(m.group(1))
                if n:
                    ki.append(n[0])
    return ki


def oszlopos(oldalak):
    """Hasábos lista (Égáz-Dégáz): a sorokban álló nevek mind."""
    ki = []
    for t in _suru(oldalak, 15):
        ki += nevek_szovegbol(t)
    return ki


def tigaz(oldalak):
    """Táblázat (OPUS TIGÁZ): „<átadó állomás> <település> [<rész>] H…/… …” – a település a második név."""
    ki = []
    for t in _suru(oldalak, 10):
        for sor in t.splitlines():
            m = re.match(r"(.+?)\sH\d+/\d{4}", sor)
            if not m:
                continue
            n = nevek_szovegbol(m.group(1))
            if len(n) >= 2:
                ki.append(n[1])
            elif n:
                ki.append(n[0])
    return ki


def eon_gaz(oldalak):
    """E.ON gáz-mellékletek: a rendszertáblák sorai „Település[+Település…] <kód / számok>”."""
    ki = []
    for t in oldalak:
        for sor in t.splitlines():
            m = re.match(r"([A-ZÁÉÍÓÖŐÚÜŰ][^\d|]{2,80}?)\s+(?:\d|39N)", sor)
            if m:
                for resz in m.group(1).split("+"):
                    n = _kanonikus(resz.strip())
                    if n:
                        ki.append(n)
    return ki


def html_lista(ut):
    t = _html_szoveg(ut)
    ki = nevek_szovegbol(t)
    # ékezetben eltérő (pl. „BÁCSBORSOD”) nevek: ékezet nélküli összevetés, csak egyértelmű egyezés
    hajtott = " " + re.sub(r"[^a-z0-9\- ]+", " ", t.lower().translate(_HAJT)) + " "
    for kulcs, jel in _HAJTOTT.items():
        if len(jel) == 1 and jel[0] not in ki:
            minta = " " + jel[0].lower().translate(_HAJT) + " "
            if minta in hajtott:
                ki.append(jel[0])
    return ki


def _rovid(nev):
    nev = re.sub(r"\s+", " ", nev).strip()
    for hosszu, rovid in (("Zártkörűen Működő Részvénytársaság", "Zrt."), ("Nyilvánosan Működő Részvénytársaság", "Nyrt."),
                          ("Korlátolt Felelősségű Társaság", "Kft."), ("Részvénytársaság", "Rt."),
                          ("Nonprofit Kft.", "Nonprofit Kft.")):
        nev = re.sub(re.escape(hosszu), rovid, nev, flags=re.I)
    return nev


# a hatósági ZIP mappanevei, amelyek a cégnév betűszavából nem olvashatók ki → a cégnév jellemző része
MAPPA_KULCSSZO = {"FCSM": "Fővárosi Csatornázási", "FVM": "Fővárosi Vízművek", "ÉTCS": "Érd és Térsége Csatorna",
                  "ÉTV": "Érd és Térsége Regionális", "ÉDV": "Északdunántúli", "AQUA": "AQUA Szolgáltató"}


def viz(zip_ut, xlsx_ut):
    """Víziközmű: mappánként (szolgáltató) az engedélyek 1. mellékletének sorai, szakág szerint (ivóvíz / szennyvíz)."""
    import openpyxl
    teljes = []
    try:
        ws = openpyxl.load_workbook(xlsx_ut, read_only=True).active
        teljes = [_rovid(str(r[1])) for r in ws.iter_rows(values_only=True) if r and r[1] and "Megnevez" not in str(r[1])
                  and str(r[1]).strip().lower() != "víziközmű szolgáltató"]
    except Exception:
        pass

    tr = str.maketrans("áéíóöőúüűÁÉÍÓÖŐÚÜŰ", "aeiooouuuAEIOOOUUU")

    def betuszo(n):
        """A cégnév betűszava a nagybetűs szavakból (pl. Dunántúli Regionális Vízmű Zrt. → DRV)."""
        szavak = [w for w in re.split(r"[\s\-]+", n.translate(tr)) if w and w[0].isupper()
                  and w.rstrip(".") not in ("Zrt", "Kft", "Nyrt", "Rt", "Nonprofit")]
        return "".join(w[0] for w in szavak).upper()

    def egyez(mappa):
        a = re.sub(r"[^a-z]", "", mappa.translate(tr).lower())
        for n in teljes:
            b = re.sub(r"[^a-z]", "", n.translate(tr).lower())
            if a and b.startswith(a[:min(len(a), 6)]):
                return n
        for kod, szo in MAPPA_KULCSSZO.items():          # a betűszóból nem kiolvasható mappanevek
            if mappa.upper() == kod:
                jelolt = [n for n in teljes if szo.lower() in n.lower()]
                if len(jelolt) == 1:
                    return jelolt[0]
        m = mappa.translate(tr).upper().replace(".", "")
        jelolt = [n for n in teljes if betuszo(n).startswith(m) or (len(betuszo(n)) >= 3 and m.startswith(betuszo(n)))]
        return jelolt[0] if len(jelolt) == 1 else mappa
    ki = {}                                              # szolgáltató → {"ivoviz": set, "szennyviz": set}
    z = zipfile.ZipFile(zip_ut)
    for i in z.infolist():
        if i.is_dir() or not i.filename.lower().endswith(".pdf"):
            continue
        reszek = i.filename.split("/")
        if len(reszek) < 3:
            continue
        szolg = egyez(reszek[-2])
        fovaros = reszek[-2].upper() in ("FVM", "FCSM")       # Budapest csak a fővárosi szolgáltatóknál
        try:
            oldalak = _pdf_oldalak(z.read(i.filename))
        except Exception:
            continue
        t = "\n".join(oldalak)
        k = t.lower().find("ellátási terület")
        if k < 0:
            continue
        t = t[k:]
        hely = [(m.start(), m.end(), "ivoviz" if "ivóvíz" in m.group(0).lower() else "szennyviz")
                for m in re.finditer(r"közműves\s+(?:ivóvízellátás|szennyvíz[\w\-]*)", t, re.I)]
        elozo = 0
        for a, b, ag in hely:
            for n in nevek_szovegbol(t[elozo:a], onkormanyzat_nelkul=True, budapest=fovaros):
                ki.setdefault(szolg, {"ivoviz": set(), "szennyviz": set()})[ag].add(n)
            elozo = b
    return ki


def epit(forras, ki_ut):
    forras = Path(forras)
    adat = {}
    jelentes = []

    def hozzaad(telep, agazat, szolg):
        nevek = BP if telep == "Budapest" else VAROSRESZEK.get(telep, [telep])
        for n in nevek:
            lst = adat.setdefault(n, {}).setdefault(agazat, [])
            if szolg not in lst:
                lst.append(szolg)
    ertelmezok = {"aram_eon_eszak_dunantul": felsorolas, "aram_eon_del_dunantul": felsorolas, "aram_elmu": felsorolas,
                  "aram_mvm_emasz": felsorolas, "aram_opus_titasz": szamozott_tablazat,
                  "gaz_mvm_egaz_degaz": oszlopos, "gaz_opus_tigaz": tigaz,
                  "gaz_eon_kozep_dunantul_mell": eon_gaz, "gaz_eon_del_dunantul_mell": eon_gaz}
    for stem, fn in ertelmezok.items():
        ut = forras / (stem + ".pdf")
        if not ut.exists():
            jelentes.append(f"hiányzik: {ut.name}")
            continue
        szolg = NEVEK[stem.replace("_mell", "")]
        lst = set(fn(_pdf_oldalak(str(ut))))
        for n in lst:
            hozzaad(n, "aram" if stem.startswith("aram") else "gaz", szolg)
        jelentes.append(f"{szolg}: {len(lst)} település")
    for stem in ("aram_mvm_demasz", "gaz_mvm_fogaz"):
        ut = forras / (stem + ".html")
        if ut.exists():
            lst = set(html_lista(str(ut)))
            for n in lst:
                hozzaad(n, "aram" if stem.startswith("aram") else "gaz", NEVEK[stem])
            jelentes.append(f"{NEVEK[stem]}: {len(lst)} település")
    if (forras / "viz_engedelyek.zip").exists():
        for szolg, ag in viz(forras / "viz_engedelyek.zip", forras / "viz_engedelyesek.xlsx").items():
            for agazat, lst in ag.items():
                for n in lst:
                    hozzaad(n, agazat, szolg)
            jelentes.append(f"{szolg}: ivóvíz {len(ag['ivoviz'])}, szennyvíz {len(ag['szennyviz'])} település")
    meta = {"keszult": datetime.date.today().isoformat(),
            "forras": "a szolgáltatók működési engedélyeinek, elosztói üzletszabályzatainak településlistás mellékletei "
                      "és a hatóság által közzétett víziközmű-engedélyek (nyilvános dokumentumok)",
            "megjegyzes": "Tájékoztató adat: egy településen több szolgáltató is lehet (településrészenként); a pontos "
                          "üzemeltetőt a közmű-adatszolgáltatás adja meg.",
            "agazatok": {"aram": "villamos energia", "gaz": "földgáz", "ivoviz": "ivóvíz", "szennyviz": "szennyvíz"}}
    Path(ki_ut).write_text(json.dumps({"meta": meta, "telepulesek": dict(sorted(adat.items()))}, ensure_ascii=False,
                                      indent=0), encoding="utf-8")
    return jelentes, adat


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    forras = sys.argv[1]
    ki = sys.argv[2] if len(sys.argv) > 2 else str(Path(__file__).resolve().parent.parent / "szolgaltatok.json")
    j, adat = epit(forras, ki)
    print("\n".join(j))
    for ag in ("aram", "gaz", "ivoviz", "szennyviz"):
        print(ag, sum(1 for v in adat.values() if v.get(ag)), "település;", sum(1 for v in adat.values() if len(v.get(ag, [])) > 1),
              "több szolgáltatóval")
    print("településből összesen:", len(adat), "/", len(TELEPULESEK))
