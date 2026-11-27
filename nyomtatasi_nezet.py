# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Nyomtatási nézet: a rajz másolata, amelyben a tervezett nyomvonal színes és vastagabb, minden más fekete-fehér,
és jelmagyarázat készül.

- Nyomvonal-rétegek (minták): a réteg színe a megadott (vagy az eredeti, ha az nem fekete/fehér/szürke; különben a
  beépített sorból), vonalvastagsága a megadott (pl. 0,70 mm); az elemeik színe / vastagsága „rétegszerinti” lesz.
- Minden más réteg: fekete (ACI 7 – papíron fekete) vagy sötétszürke; az elemek egyedi színe (ACI, valós szín, a
  többsoros szövegek beágyazott színkódjai) törlődik; a tömör kitöltések világosszürkék, hogy ne takarjanak.
- A méretstílusok színei rétegszerintiek; a lapok nyomtatása vonalvastagsággal, stílustábla nélkül (színesben).
- Jelmagyarázat: blokk (papír-mm-ben) a nyomvonal-rétegek vonalmintájával, színével, feliratával és a rajtuk lévő
  jelekkel (blokk, darabszám); minden papírtérre a lap jobb alsó sarkába, papírtér nélkül a modelltérbe a rajz mellé.
A meglévő geometria nem változik, csak a megjelenése."""
import fnmatch, math, os, re
from pathlib import Path

os.environ.setdefault("EZDXF_DISABLE_C_EXT", "1")

VASTAGSAGOK = (13, 18, 25, 30, 35, 40, 50, 53, 60, 70, 80, 90, 100, 106, 120, 140, 158, 200, 211)   # 1/100 mm
PALETTA = (1, 5, 3, 30, 6, 4, 2, 210, 150, 40)              # piros, kék, zöld, narancs, lila, cián, sárga…
SEMLEGES = {7, 8, 9, 250, 251, 252, 253, 254, 255, 0, 256}   # fekete/fehér/szürke (nem „színes” nyomvonalnak)
RETEG_JM = "JELMAGYARAZAT"
BLOKK_JM = "JELMAGYARAZAT_NYOMTATAS"
MTEXT_SZIN = re.compile(r"\\[Cc]\d+;|\\c\d+;")
# meglévő közművek (a jelmagyarázatban feketén): e-közmű-kód → név; a kód nélküli rétegek kulcsszó szerint
KOZMU_NEVEK = {"EL": "Villamos energia", "HI": "Hírközlés", "VI": "Ivóvíz", "VE": "Víz- és csatornaelvezetés",
               "SZ": "Gáz (szénhidrogén)", "TH": "Távhő"}
KOZMU_KOD = re.compile(r"^(?:[a-z0-9]{2,5}_)?([a-z]{2})\d+_", re.I)      # (szolgáltató-előtag_)XX9_…
UZEMELTETO = (re.compile(r"üzemeltető neve;([^;]+)", re.I), re.compile(r"tulajdonos neve;([^;]+)", re.I),
              re.compile(r"szolgáltató;([^;]+)", re.I))
JM_STILUS = "JM_DOLT"
KOZMU_SZAVAK = (("SZ", ("gáz", "gaz")), ("VE", ("csatorn", "szennyv", "csapad")), ("VI", ("ivóvíz", "ivoviz", "víz", "viz")),
                ("EL", ("villamos", "elektr", "kif", "köf", "kof")), ("HI", ("hírközl", "hirkozl", "telekom", "távközl",
                                                                          "tavkozl", "optika")), ("TH", ("távhő", "tavho")))
SZINNEVEK = {1: "piros", 2: "sárga", 3: "zöld", 4: "cián", 5: "kék", 6: "lila", 30: "narancs", 40: "narancssárga",
             150: "acélkék", 210: "bíbor"}


class Hiba(Exception):
    pass


def _illik(nev, mintak):
    n = (nev or "").lower()
    return any(fnmatch.fnmatchcase(n, m.strip().lower()) for m in mintak if m.strip())


def mintak(m):
    if isinstance(m, str):
        return [x.strip() for x in m.replace(",", ";").split(";") if x.strip()]
    return list(m or [])


def vastagsag(mm):
    """mm → a legközelebbi szabványos DXF-vonalvastagság (1/100 mm)."""
    v = int(round(float(mm) * 100))
    return min(VASTAGSAGOK, key=lambda x: abs(x - v))


def nyomvonal_retegek(doc, mnt):
    """A mintákra illő rétegek, amelyeken van rajzelem: [(név, eredeti ACI-szín, elemszám)]."""
    db = {}
    for e in doc.modelspace():
        db[e.dxf.layer] = db.get(e.dxf.layer, 0) + 1
    ki = []
    for nev, n in db.items():                       # a rétegtáblában nem szereplő (de használt) réteg is
        if _illik(nev, mnt):
            szin = abs(doc.layers.get(nev).color) if doc.layers.has_entry(nev) else 7
            ki.append((nev, szin, n))
    return sorted(ki, key=lambda t: t[0].lower())


def alap_szinek(retegek):
    """Rétegenként a nyomtatási szín: az eredeti, ha színes; különben a beépített sorból, ismétlés nélkül."""
    ki, foglalt, i = {}, set(), 0
    for nev, szin, _ in retegek:
        if szin not in SEMLEGES and szin not in foglalt:
            ki[nev] = szin
        else:
            while PALETTA[i % len(PALETTA)] in foglalt and i < 3 * len(PALETTA):
                i += 1
            ki[nev] = PALETTA[i % len(PALETTA)]
            i += 1
        foglalt.add(ki[nev])
    return ki


def kozmu_fajta(reteg):
    """A réteg meglévő közmű-e, és milyen fajtájú: e-közmű-kód (EL, HI, VI, VE, SZ, TH) vagy None."""
    m = KOZMU_KOD.match(reteg or "")
    if m and m.group(1).upper() in KOZMU_NEVEK:
        return m.group(1).upper()
    n = (reteg or "").lower()
    if "felirat" in n or "tervezett" in n:
        return None
    for kod, szavak in KOZMU_SZAVAK:
        if any(s in n for s in szavak):
            return kod
    return None


def kozmu_csoportok(doc, kizart):
    """A rajz meglévő közművei fajtánként: {kód: (elemszám, a leggyakoribb vonaltípus)} – a felirat- és a
    nyomvonal-rétegek nélkül; csak a vonalas elemek számítanak."""
    db, tipus = {}, {}
    for e in doc.modelspace():
        if e.dxftype() not in ("LINE", "LWPOLYLINE", "POLYLINE", "ARC", "SPLINE"):
            continue
        r = e.dxf.layer
        if r in kizart:
            continue
        kod = kozmu_fajta(r)
        if not kod:
            continue
        lt = e.dxf.get("linetype", "BYLAYER")
        if lt.upper() == "BYLAYER":
            lt = doc.layers.get(r).dxf.get("linetype", "Continuous") if doc.layers.has_entry(r) else "Continuous"
        db[kod] = db.get(kod, 0) + 1
        tipus.setdefault(kod, {})
        tipus[kod][lt] = tipus[kod].get(lt, 0) + 1
    ki = {}
    for kod, n in db.items():
        sajat = {k: v for k, v in tipus[kod].items() if k.lower() not in ("continuous", "byblock")}
        ki[kod] = (n, max(sajat, key=sajat.get) if sajat else "Continuous")
    return ki


def _leiras(reteg):
    """A réteg nevéből olvasható leírás: a kód-előtag, a „Vezeték” és az ismétlődő közegnév nélkül."""
    n = re.sub(r"^(?:[A-Za-z0-9]{2,5}_)?[A-Za-z]{2}\d+_", "", reteg or "")
    n = re.sub(r"^Vezeték_", "", n, flags=re.I)
    n = re.sub(r"vezetékes hírközlés_?|_?felirat$", "", n, flags=re.I)
    return re.sub(r"\s+", " ", n.replace("_", " ")).strip(" -") or (reteg or "")


def _uzemelteto(doc, e, appok):
    for a in appok:
        try:
            if not e.has_xdata(a):
                continue
            s = "".join(str(t.value) for t in e.get_xdata(a))
        except Exception:
            continue
        for m in UZEMELTETO:
            t = m.search(s)
            if t and t.group(1).strip() and not re.fullmatch(r"[\d\-]+|gazdasági társaság", t.group(1).strip()):
                return t.group(1).strip()
    return None


KOZMU_ROVID = {"EL": "elektromos", "HI": "hírközlés", "VI": "víz", "VE": "szennyvíz", "SZ": "gáz", "TH": "távhő"}


def _rovid_leiras(kod, leirasok):
    """Az összevont tétel rövid leírása: közeg, fekvés (lég / föld / alépítmény) és feszültségszint (KIF, KÖF, NAF)."""
    s = " ".join(leirasok).lower()
    fekves = [n for n, szavak in (("lég", ("szabadvezeték", "föld feletti", "légkábel", "lég")),
                                  ("föld", ("földkábel", "föld alatti")), ("alépítmény", ("alépítmény",)),
                                  ("védőcső", ("védőcső",))) if any(w in s for w in szavak)]
    fesz = [n for n in ("NAF", "KÖF", "KIF") if n.lower() in s]
    if kod in ("VE", "VI", "SZ"):                     # a vízi / gáz vezetékeknél az üzemmód különbözteti meg a jelet
        fesz += [n for n, szavak in (("gravitációs", ("gravitáci",)), ("nyomott", ("nyomás alatti", "nyomott")))
                 if any(w in s for w in szavak)]
    kozeg = KOZMU_ROVID.get(kod, "")
    if kod == "VE" and ("csapad" in s) and "szenny" not in s:
        kozeg = "csapadékvíz"
    darab = [kozeg + (" " + "/".join(fekves) if fekves else "")] + (["/".join(fesz)] if fesz else [])
    return " - ".join(d.strip() for d in darab if d.strip())


def kozmu_tetelek(doc, kizart):
    """A meglévő közművek jelmagyarázat-tételei: [{'fajta', 'uzemelteto', 'leiras', 'vonaltipus', 'db', 'retegek'}],
    üzemeltető + leírás szerint összevonva. Az üzemeltető a kapcsolt adatokból (e-közmű), ennek híján a réteg
    üzemeltető- / tulajdonos-feliratából jön."""
    appok = [a.dxf.name for a in doc.appids]
    felirat = {}
    for t in doc.modelspace().query("TEXT MTEXT"):
        L = t.dxf.layer
        m = re.match(r"(.+)_(üzemeltető|tulajdonos)_felirat$", L, re.I)
        if m:
            s = (t.dxf.text if t.dxftype() == "TEXT" else t.plain_text()).strip()
            if s:
                felirat.setdefault(m.group(1), {})
                felirat[m.group(1)][s] = felirat[m.group(1)].get(s, 0) + 1
    csop = {}
    for e in doc.modelspace():
        if e.dxftype() not in ("LINE", "LWPOLYLINE", "POLYLINE", "ARC", "SPLINE"):
            continue
        r = e.dxf.layer
        if r in kizart or "felirat" in r.lower():
            continue
        kod = kozmu_fajta(r)
        if not kod:
            continue
        uz = _uzemelteto(doc, e, appok)
        if not uz and r in felirat:
            uz = max(felirat[r], key=felirat[r].get)
        lt = e.dxf.get("linetype", "BYLAYER")
        if lt.upper() == "BYLAYER":
            lt = doc.layers.get(r).dxf.get("linetype", "Continuous") if doc.layers.has_entry(r) else "Continuous"
        k = (kod, uz or "", lt)                  # egy sor = egy üzemeltető egy vonaltípussal (mint a jelkulcsban)
        c = csop.setdefault(k, {"fajta": kod, "uzemelteto": uz or "", "vonaltipus": lt, "leirasok": set(), "db": 0,
                                "retegek": set()})
        c["db"] += 1
        c["retegek"].add(r)
        c["leirasok"].add(_leiras(r))
    ki = []
    for c in csop.values():
        c["leiras"] = _rovid_leiras(c["fajta"], sorted(c["leirasok"]))
        c["retegek"] = sorted(c["retegek"])
        del c["leirasok"]
        ki.append(c)
    ki.sort(key=lambda c: (list(KOZMU_NEVEK).index(c["fajta"]), c["uzemelteto"], c["leiras"]))
    return ki


def uzemeltetok(doc):
    """A rajzban szereplő üzemeltetők / szolgáltatók (a tervezett nyomvonal szolgáltatójának választásához)."""
    return sorted({c["uzemelteto"] for c in kozmu_tetelek(doc, set()) if c["uzemelteto"]})


def _szinez_elem(e, nyomvonal, egyeb_szin, kitoltes_szin):
    """Egy elem megjelenése: egyedi szín törlése; nyomvonalnál rétegszerinti vastagság; kitöltés világosszürkén."""
    d = e.dxf
    if d.hasattr("true_color"):
        d.discard("true_color")
    if d.hasattr("color") and d.color != 0:                  # 0 = blokkszerinti: a beszúrás rétegét követi
        d.color = 256
    t = e.dxftype()
    if nyomvonal:
        if d.hasattr("lineweight") or t not in ("TEXT", "MTEXT", "INSERT"):
            try:
                d.lineweight = -1                            # rétegszerinti
            except Exception:
                pass
        return
    if t in ("HATCH", "SOLID", "TRACE", "MPOLYGON") and (t != "HATCH" or e.dxf.solid_fill):
        d.color = kitoltes_szin
    elif t == "MTEXT":
        try:
            e.text = MTEXT_SZIN.sub("", e.text)
        except Exception:
            pass
    elif t == "INSERT":
        for a in e.attribs:
            if a.dxf.hasattr("true_color"):
                a.dxf.discard("true_color")
            if a.dxf.color != 0:
                a.dxf.color = 256


def keszit(ut, ki, nyomvonal_mintak, szinek=None, feliratok=None, vastag_mm=0.70, egyeb="fekete",
           kitoltes_szurke=True, jelmagyarazat=True, cim="Jelmagyarázat:", naplo=lambda s: None, kozmu_jm=True,
           szolgaltato="", telepules=""):
    """A nyomtatási nézet elkészítése. szinek: {réteg: ACI}; feliratok: {réteg: felirat a jelmagyarázatban}.
    Vissza: {'fajl', 'retegek': [(név, szín, felirat, elemszám)], 'jelek', 'elrendezesek', 'figyelmeztetesek'}."""
    import ezdxf
    import muszaki_leiras as ML
    import sablonok as SB
    doc = ML.megnyit(ut, naplo)
    mnt = mintak(nyomvonal_mintak)
    retegek = nyomvonal_retegek(doc, mnt)
    if not retegek:
        raise Hiba("A megadott nyomvonal-rétegeken (" + "; ".join(mnt) + ") nincs rajzelem.")
    nevek = {r[0] for r in retegek}
    szin = dict(alap_szinek(retegek))
    szin.update({k: int(v) for k, v in (szinek or {}).items() if k in nevek})
    felirat = {r[0]: alap_felirat(r[0], (feliratok or {}).get(r[0]), szolgaltato) for r in retegek}
    lw = vastagsag(vastag_mm)
    egyeb_szin = 7 if egyeb == "fekete" else 250
    kitoltes_szin = 254 if kitoltes_szurke else egyeb_szin
    figy = []
    for n in nevek:                                  # a hiányzó rétegrekord létrehozása (szín, vastagság csak így hat)
        if not doc.layers.has_entry(n):
            doc.layers.add(n)
    # ---- rétegek
    for l in doc.layers:
        n = l.dxf.name
        if l.dxf.hasattr("true_color"):
            l.dxf.discard("true_color")
        ki_kapcsolt = l.is_off()
        if n in nevek:
            l.color = szin[n]
            l.dxf.lineweight = lw
        else:
            l.color = egyeb_szin
        if ki_kapcsolt:
            l.off()
    # ---- elemek: modelltér, papírterek, blokkdefiníciók (a blokkon belüli 0-s rétegű elem a beszúrás rétegét követi)
    for lay in doc.layouts:
        for e in lay:
            _szinez_elem(e, e.dxf.layer in nevek, egyeb_szin, kitoltes_szin)
    for b in doc.blocks:
        if b.name.lower().startswith(("*model_space", "*paper_space")):
            continue
        for e in b:
            _szinez_elem(e, e.dxf.layer in nevek, egyeb_szin, kitoltes_szin)
    for ds in doc.dimstyles:                                 # méretvonal, segédvonal, szöveg: rétegszerinti
        for a in ("dimclrd", "dimclre", "dimclrt"):
            try:
                ds.dxf.set(a, 0)
            except Exception:
                pass
    doc.header["$LWDISPLAY"] = 1
    # ---- jelek a nyomvonal-rétegeken (blokkok darabszámmal)
    jelek = {}
    for e in doc.modelspace().query("INSERT"):
        if e.dxf.layer in nevek:
            k = (e.dxf.layer, e.dxf.name)
            jelek[k] = jelek.get(k, 0) + 1
    kozmuvek = kozmu_tetelek(doc, nevek) if kozmu_jm else []
    if telepules:                                       # a rajzból ki nem derülő üzemeltető a település szerint
        import szolgaltatok as SZ
        for c in kozmuvek:
            ag = SZ.KOZMU_AGAZAT.get(c["fajta"])
            if not c["uzemelteto"] and ag:
                c["uzemelteto"] = SZ.egyertelmu(telepules, ag) or ""
    # ---- jelmagyarázat
    elrendezesek = []
    if jelmagyarazat:
        if RETEG_JM not in doc.layers:
            doc.layers.add(RETEG_JM, color=egyeb_szin)
        w, h = _jm_blokk(doc, retegek, szin, felirat, lw, jelek, cim, kozmuvek, egyeb_szin)
        papir = [l for l in doc.layouts if l.name != "Model" and _hasznalt(l)]
        for lay in papir:
            pw, ph = _papir(lay)
            if not pw:
                continue
            sk = min(1.0, (pw - 24) / w, (ph * 0.45) / h)        # a lap szélességéhez / magasságához kicsinyítve
            ref = lay.add_blockref(BLOKK_JM, (pw - 12 - w * sk, 12), dxfattribs={"layer": RETEG_JM, "xscale": sk,
                                                                                "yscale": sk})
            elrendezesek.append(lay.name)
            _lap_nyomtatas(lay)
        if not elrendezesek:                                 # nincs papírtér: a modelltérbe, a rajz mellé
            from ezdxf import bbox
            kit = bbox.extents(doc.modelspace(), fast=True)
            if kit.has_data:
                sz = max(kit.size.x, kit.size.y)
                skala = max(sz * 0.18 / w, 0.05)
                doc.modelspace().add_blockref(BLOKK_JM, (kit.extmax.x + sz * 0.03, kit.extmin.y),
                                              dxfattribs={"layer": RETEG_JM, "xscale": skala, "yscale": skala})
                elrendezesek.append("Model")
                figy.append("A rajzban nincs papírtér: a jelmagyarázat a modelltérbe, a rajz mellé került.")
    SB.dxf_semleges(doc)
    Path(ki).parent.mkdir(parents=True, exist_ok=True)
    doc.saveas(ki)
    return {"fajl": str(ki), "retegek": [(n, szin[n], felirat[n], db) for n, _, db in retegek],
            "jelek": [(r, b, n) for (r, b), n in sorted(jelek.items())], "elrendezesek": elrendezesek,
            "figyelmeztetesek": figy, "vastagsag_mm": lw / 100,
            "kozmuvek": [(c["fajta"], c["uzemelteto"], c["leiras"], c["db"], c["vonaltipus"]) for c in kozmuvek]}


def _hasznalt(lay):
    """Van-e tartalma a papírtérnek (a saját fő nézetablakán kívül) – az üres alap-papírtér kimarad."""
    try:
        return any(not (e.dxftype() == "VIEWPORT" and e.dxf.get("id", 0) == 1) for e in lay)
    except Exception:
        return False


def alap_felirat(reteg, felirat=None, szolgaltato=""):
    """A tervezett nyomvonal felirata: a megadott (a „{szolgáltató}” helyére a választott szolgáltató kerül), vagy
    alapból „Tervezett {szolgáltató} <a réteg leírása>”."""
    f = felirat or ("Tervezett {szolgáltató} " + _leiras(re.sub(r"(?i)^_*(t_|terv(ezett)?[ _]*)", "", reteg)).strip())
    f = f.replace("{szolgáltató}", szolgaltato.strip()) if "{szolgáltató}" in f else f
    return re.sub(r"\s+", " ", f).strip()


def _papir(lay):
    try:
        w, h = float(lay.dxf.paper_width or 0), float(lay.dxf.paper_height or 0)
        if lay.dxf.get("plot_rotation", 0) in (1, 3):
            w, h = h, w
        if w > 10 and h > 10:
            return w, h
    except Exception:
        pass
    try:
        lmin, lmax = lay.dxf.limmin, lay.dxf.limmax
        w, h = lmax[0] - lmin[0], lmax[1] - lmin[1]
        return (w, h) if w > 10 and h > 10 else (0, 0)
    except Exception:
        return 0, 0


def _lap_nyomtatas(lay):
    """A lap nyomtatása vonalvastagsággal, stílustábla (fekete-fehérre fordító tábla) nélkül – a színek maradnak."""
    try:
        f = int(lay.dxf.get("plot_layout_flags", 0) or 0)
        f |= 128                                             # vonalvastagságok nyomtatása
        f &= ~32                                             # stílustábla szerinti nyomtatás ki
        lay.dxf.plot_layout_flags = f
        lay.dxf.current_style_sheet = ""
    except Exception:
        pass


def _tordel(s, hossz):
    sorok, akt = [], ""
    for szo in str(s).split():
        if akt and len(akt) + 1 + len(szo) > hossz:
            sorok.append(akt)
            akt = szo
        else:
            akt = (akt + " " + szo).strip()
    return sorok + ([akt] if akt else [])


def _dolt_stilus(doc):
    if JM_STILUS not in doc.styles:
        st = doc.styles.new(JM_STILUS, dxfattribs={"font": "arial.ttf", "oblique": 15.0, "width": 0.92})
    return JM_STILUS


def _jm_blokk(doc, retegek, szin, felirat, lw, jelek, cim, kozmuvek=None, egyeb_szin=7):
    """A jelmagyarázat blokk (egység: mm a papíron), fekvő elrendezésben: balra a cím és a tervezett nyomvonal
    (színes vonal, dőlt felirat), mellette a jelek; jobbra a meglévő közművek (üzemeltető – leírás, a rajz
    vonaltípusával, feketén), sok tételnél több hasábban. Vissza: (szélesség, magasság)."""
    if BLOKK_JM in doc.blocks:
        doc.blocks.delete_block(BLOKK_JM, safe=False)
    b = doc.blocks.new(BLOKK_JM)
    st = _dolt_stilus(doc)
    kozmuvek = kozmuvek or []
    T = lambda s, x, y, h: b.add_text(s, height=h, dxfattribs={"layer": "0", "color": 0, "style": st, "insert": (x, y)})
    # -- bal oszlop: cím, tervezett nyomvonal, jelek
    bal_minta, bal_th, bal_sor = 30.0, 3.0, 3.6
    bal = []
    for n, _, _ in retegek:
        bal.append(("vonal", n, _tordel(felirat[n], 30)))
    for (reteg, blokk), db in sorted(jelek.items()):
        bal.append(("jel", (reteg, blokk), [f"{blokk} ({db} db)"]))
    bal_w = 4 + bal_minta + 4 + max([len(s) for _, _, sor in bal for s in sor] + [12]) * bal_th * 0.62 + 4
    bal_h = 14 + sum(max(len(sor), 1) * bal_sor + 3 for _, _, sor in bal)
    # -- jobb oszlop(ok): meglévő közművek
    j_minta, j_th, j_sor, hasab_db = 34.0, 2.0, 4.4, 16
    jobb = []
    for c in kozmuvek:
        cimke = (c["uzemelteto"] + " - " + c["leiras"]) if c["uzemelteto"] else             (c["leiras"][:1].upper() + c["leiras"][1:] if c["leiras"] else KOZMU_NEVEK[c["fajta"]])
        jobb.append((c, cimke))
    if jobb:                                          # kiegyenlített hasábok (pl. 19 tétel: 10 + 9)
        db_h = -(-len(jobb) // hasab_db)
        hasab_db = -(-len(jobb) // db_h)
    hasabok = [jobb[k:k + hasab_db] for k in range(0, len(jobb), hasab_db)] or []
    hasab_w = j_minta + 4 + (max([len(t) for _, t in jobb] + [10]) * j_th * 0.58) + 8
    jobb_h = 8 + (min(len(jobb), hasab_db) * j_sor if jobb else 0) + 4
    w = bal_w + (6 + hasab_w * len(hasabok) if hasabok else 0)
    h = max(bal_h, jobb_h, 22)
    keret = {"layer": "0", "color": 0, "lineweight": 35}
    b.add_lwpolyline([(0, 0), (w, 0), (w, h), (0, h)], close=True, dxfattribs=keret)
    T(cim, 4, h - 10, 7.0)
    y = h - 16
    for fajta, k, sor in bal:
        ysor = y - (len(sor) - 1) * bal_sor / 2
        if fajta == "vonal":
            b.add_line((4, ysor), (4 + bal_minta, ysor), dxfattribs={"layer": "0", "color": szin[k], "lineweight": lw})
        else:
            reteg, blokk = k
            jel = _jel_minta(doc, blokk, 4.0)
            if jel is not None:
                b.add_blockref(blokk, (4 + bal_minta / 2, ysor), dxfattribs={"layer": "0", "color": szin[reteg],
                                                                         "xscale": jel, "yscale": jel})
            else:
                b.add_circle((4 + bal_minta / 2, ysor), 1.5, dxfattribs={"layer": "0", "color": szin[reteg]})
        for i_, s in enumerate(sor):
            T(s, 4 + bal_minta + 4, y - i_ * bal_sor - bal_th / 2, bal_th)
        y -= max(len(sor), 1) * bal_sor + 3
    # jobb: hasábonként
    for hi, hasab in enumerate(hasabok):
        x0 = bal_w + 6 + hi * hasab_w
        y = h - 8
        for c, cimke in hasab:
            att = {"layer": "0", "color": egyeb_szin, "lineweight": 25}
            lt = c["vonaltipus"]
            if lt and lt.lower() != "continuous" and doc.linetypes.has_entry(lt):
                att["linetype"] = lt
                try:
                    hossz = sum(abs(x) for x in doc.linetypes.get(lt).simplified_line_pattern())
                    if hossz > 1e-9:
                        att["ltscale"] = j_minta / (2.2 * hossz)
                except Exception:
                    pass
            b.add_line((x0, y), (x0 + j_minta, y), dxfattribs=att)
            T(cimke, x0 + j_minta + 4, y - j_th / 2, j_th)
            y -= j_sor
    return w, h


def _jel_minta(doc, blokk, meret_mm):
    """A blokk mintájának méretaránya a jelmagyarázatban (a blokk kiterjedése → kb. meret_mm)."""
    try:
        from ezdxf import bbox
        kit = bbox.extents(doc.blocks.get(blokk), fast=True)
        if not kit.has_data:
            return None
        n = max(kit.size.x, kit.size.y)
        return meret_mm / n if n > 1e-9 else None
    except Exception:
        return None
