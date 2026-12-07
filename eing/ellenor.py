# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""A változási állomány ellenőrzése a leadás előtt.

Források: E-ING GML 2.8 séma és szabványleírás (5. fejezet: a térkép tartalma és szerkezete), GML szerkesztési
szabályok szakmai útmutató (2026.09.23.), 8/2018. (VI. 29.) AM rendelet. Az FTTR saját ellenőrzéseit nem helyettesíti:
a cél, hogy a hibák többsége már leadás előtt kiderüljön.
"""
import math
import re
from collections import Counter, defaultdict

from . import geom as GE
from . import kodok as K
from . import sema as S
from .allomany import REtEG_TIPUS

FELULETEK = ("FOLDRESZLETEK", "ALRESZLETEK", "TERMOFOLD_MINOSEGI_OSZTALYOK", "EPULETEK",
             "EGYEB_ONALLO_INGATLANOK_FELULETSZERU", "SZOLGALMI_JOG_TERULET", "INGATLAN_RESZERE_BEJEGYZETT_JOG",
             "EGYEB_ONALLO_INGATLANOK_NEM_ALAPSZINTEN_FELULETSZERU")
JOGI_TERULETES = FELULETEK
EPULET_KODOK = {f"CA0{i}" for i in range(1, 10)}
TERULET_TURES_M2 = 1.0        # a JOGI_TERULET és a számított terület megengedett eltérése (kerekítés miatt < 1 m²)
PONT_TURES_M = 0.01           # töréspont–részletpont egyezés


class Hiba:
    __slots__ = ("szint", "kod", "uzenet", "obj", "hely", "adat", "_megoldas")

    def __init__(self, szint, kod, uzenet, obj=None, hely=None, adat=None):
        self.szint, self.kod, self.uzenet, self.obj, self.hely = szint, kod, uzenet, obj, hely
        self.adat = adat                     # a javításhoz (pl. EGYENES: vetület, törölhető-e)
        self._megoldas = None

    @property
    def megoldas(self):
        """Mit kell tenni (konkrét teendő a hibafajta és az üzenet szerint)."""
        if self._megoldas is None:
            from . import leiras
            self._megoldas = leiras.megoldas(self.kod, self.uzenet)
        return self._megoldas

    def __repr__(self):
        return f"[{self.szint}] {self.kod}: {self.uzenet}"


def ellenoriz(a, csak_valtozott=False, semaval=True):
    """Vissza: [Hiba] – szint: 'hiba' (leadás előtt javítandó), 'figyelmeztetes', 'info'."""
    h = []
    add = lambda *x, **k: h.append(Hiba(*x, **k))
    if semaval:
        s = a.ellenoriz_semat()
        if s is None:
            add("figyelmeztetes", "SEMA", "Az XSD-ellenőrzéshez az lxml könyvtár kell – kimaradt.")
        if s:
            helyek = _sema_helyek(a)
            for sor, u in s:
                o = _soron(helyek, sor)
                add("hiba", "SEMA", sema_szoveg(o, u, a, sor), o)
    valt = a.valtozasok()
    erintett = {id(o) for o in valt["uj"] + valt["modositott"]}
    vizsgalt = [o for o in a.objektumok if not csak_valtozott or id(o) in erintett]

    # ---- kódok, mezők
    tel_ids = set(K.telepulesek().values())
    for o in vizsgalt:
        t = o.t
        if t is None:
            continue
        of = o.get("OBJ_FELS")
        engedett = K.tipus_obj_fels(o.tipus)
        if of and engedett and of not in engedett:
            add("hiba", "OBJ_FELS", f"{o}: a(z) {of} objektumféleség ezen a rétegen nem használható "
                                    f"(engedett: {', '.join(engedett)}).", o)
        rid = o.szam("RETEG_ID")
        if REtEG_TIPUS.get(o.tipus) and rid != REtEG_TIPUS[o.tipus]:
            add("hiba", "RETEG", f"{o}: RETEG_ID={rid}, a típushoz {REtEG_TIPUS[o.tipus]} tartozik.", o)
        elif rid in K.retegek() and o.get("RETEG_NEV") != K.retegek()[rid]:
            add("figyelmeztetes", "RETEG_NEV", f"{o}: a RETEG_NEV „{o.get('RETEG_NEV')}” – várt: „{K.retegek()[rid]}”.", o)
        for m in t.adatmezok:
            if m.kotelezo and m.nev not in ("GEOBJ_ID",) and o.get(m.nev) is None and m.fix is None:
                add("hiba", "KOTELEZO", f"{o}: hiányzik a kötelező {m.nev} mező.", o)
        if "TELEPULES_ID" in t.mezo and o.szam("TELEPULES_ID") not in tel_ids and o.get("TELEPULES_ID"):
            add("hiba", "TELEPULES", f"{o}: ismeretlen TELEPULES_ID ({o.get('TELEPULES_ID')}).", o)
        if "FEKVES" in t.mezo and o.get("FEKVES") and o.szam("FEKVES") not in K.fekvesek():
            add("hiba", "FEKVES", f"{o}: ismeretlen fekvéskód ({o.get('FEKVES')}).", o)
        muv = o.szam("MUVEL_AG")
        if o.get("MUVEL_AG"):
            if muv == K.NEM_ISMERT_MUVAG and id(o) in erintett:
                add("hiba", "MUVEL_AG", f"{o}: a „nem ismert” (technikai) művelési ág változási állományban nem adható "
                                        "vissza – adj meg valódi művelési ágat.", o)
            elif muv not in K.muvelesi_agak():
                add("hiba", "MUVEL_AG", f"{o}: ismeretlen művelésiág-kód ({muv}).", o)
        if o.get("MIN_OSZT") and o.szam("MIN_OSZT") not in K.minosegi_osztalyok():
            add("hiba", "MIN_OSZT", f"{o}: ismeretlen minőségi osztály kód ({o.get('MIN_OSZT')}).", o)
        if o.tipus == "TERMOFOLD_MINOSEGI_OSZTALYOK" and (muv in K.NEM_TERMOFOLD or muv == K.ERDO) \
                and o.szam("MIN_OSZT") != K.NEM_ERTELMEZETT_MINOSEG:
            add("hiba", "MIN_OSZT", f"{o}: {K.muvelesi_agak().get(muv)} művelési ágnál a minőségi osztály "
                                    "„nem értelmezett” (7545) kell legyen.", o)

    # ---- geometria
    pol = {}
    for o in a.objektumok:
        if o.t is None or o.t.geom != "felulet":
            continue
        g = o.geometria
        if not g or len(g[0]) < 4:
            add("hiba", "GEOMETRIA", f"{o}: hiányos felület (kevesebb, mint 3 töréspont).", o)
            continue
        p = GE.Polygon(g[0], g[1:])
        if not p.is_valid:
            add("hiba", "GEOMETRIA", f"{o}: érvénytelen felület (önmetsző vagy hibás gyűrű).", o)
            p = p.buffer(0)
        pol[id(o)] = p
        if id(o) in erintett:
            if not GE.oramutato_szerinti(g[0]):
                add("figyelmeztetes", "KORULJARAS", f"{o}: a külső határ nem óramutató járása szerinti – az E-ING "
                                                    "megfordíthatja; a program mentéskor rendezi.", o)
            if p.area < 0.5 and o.tipus in ("ALRESZLETEK", "TERMOFOLD_MINOSEGI_OSZTALYOK", "FOLDRESZLETEK"):
                add("hiba", "KIS_TERULET", f"{o}: {p.area:.2f} m² – 0,5 m² alatti objektumot nem kell létrehozni; "
                                           "a legnagyobb szomszédjához kell csatolni.", o)
        # terület
        if o.tipus in JOGI_TERULETES and (id(o) in erintett or not csak_valtozott):
            jt = o.szam("JOGI_TERULET")
            if jt is not None and id(o) in erintett and abs(jt - p.area) >= TERULET_TURES_M2:
                add("hiba", "TERULET", f"{o}: JOGI_TERULET={jt} m², a számított terület {p.area:.2f} m².", o)
            elif jt is not None and id(o) not in erintett and abs(jt - p.area) >= max(1.0, 0.01 * p.area):
                add("info", "TERULET", f"{o}: a nyilvántartott terület ({jt} m²) eltér a számítottól "
                                       f"({p.area:.2f} m²) – nem változott objektum.", o)

    # ---- földrészletek: egyediség, átfedés
    fr = a.tipusu("FOLDRESZLETEK")
    db = Counter(o.teljes_hrsz for o in fr)
    for k, n in db.items():
        if n > 1:
            add("hiba", "HRSZ", f"A(z) {k[2]} helyrajzi szám {n}× szerepel földrészletként.")
    for i, x in enumerate(fr):
        for y in fr[i + 1:]:
            if id(x) in pol and id(y) in pol and (id(x) in erintett or id(y) in erintett):
                at = GE.atfedes(pol[id(x)], pol[id(y)])
                if at > 0.01:
                    add("hiba", "ATFEDES", f"{x} és {y} átfedi egymást ({at:.2f} m²).", x)

    # ---- földrészleten belüli szerkezet
    for f in fr:
        if id(f) not in pol or (csak_valtozott and id(f) not in erintett):
            continue
        p = pol[id(f)]
        alr = a.hozzatartozok(f, "ALRESZLETEK")
        mo = a.hozzatartozok(f, "TERMOFOLD_MINOSEGI_OSZTALYOK")
        fekv, muv = f.szam("FEKVES"), f.szam("MUVEL_AG")
        egesz_kivett = muv == K.KIVETT and fekv in (K.FEKVES_BEL, K.FEKVES_ZART)
        if f.get("MUVEL_AG") and not egesz_kivett:
            add("hiba", "MUVEL_AG", f"{f}: a földrészlet MUVEL_AG mezője csak belterületi/zártkerti, teljesen kivett "
                                    "ingatlannál tölthető ki, és akkor csak „kivett” lehet.", f)
        if egesz_kivett:
            if alr or mo:
                add("hiba", "ALRESZLET", f"{f}: teljesen kivett belterületi/zártkerti földrészlethez nem tartozhat "
                                         "alrészlet és minőségi osztály.", f)
        else:
            if not alr:
                add("hiba", "ALRESZLET", f"{f}: hiányzik az alrészlet (csak teljesen kivett bel-/zártkerti "
                                         "ingatlannál maradhat el).", f)
            if not mo:
                add("hiba", "MINOSEG", f"{f}: hiányzik a minőségi osztály objektum.", f)
        if alr:
            betuk = [x.get("ALATORES") or "" for x in alr]
            if len(alr) == 1 and betuk[0]:
                add("hiba", "ALATORES", f"{alr[0]}: egyetlen alrészletnél nem lehet betűjel (ALATORES üres).", alr[0])
            if len(alr) > 1 and (not all(betuk) or len(set(betuk)) != len(betuk)):
                add("hiba", "ALATORES", f"{f}: több alrészletnél mindegyiknek egyedi betűjel kell.", f)
            _lefedes(add, f, p, alr, pol, "alrészlet")
            jt = f.szam("JOGI_TERULET")
            ossz = sum(x.szam("JOGI_TERULET") or 0 for x in alr)
            if jt is not None and ossz != jt:
                add("hiba", "TERULET_OSSZEG", f"{f}: az alrészletek területösszege {ossz} m², a földrészleté {jt} m².", f)
        if mo:
            _lefedes(add, f, p, mo, pol, "minőségi osztály")
            for x in alr:
                if id(x) not in pol:
                    continue
                sajat = [m for m in mo if id(m) in pol and GE.atfedes(pol[id(m)], pol[id(x)]) > 0.01]
                ossz = sum(m.szam("JOGI_TERULET") or 0 for m in sajat)
                if sajat and ossz != (x.szam("JOGI_TERULET") or 0):
                    add("figyelmeztetes", "TERULET_OSSZEG", f"{x}: a benne lévő minőségi osztályok területösszege "
                                                            f"{ossz} m², az alrészleté {x.get('JOGI_TERULET')} m².", x)
                for m in sajat:
                    if m.szam("MUVEL_AG") != x.szam("MUVEL_AG"):
                        add("hiba", "MUVEL_AG", f"{m}: művelési ága eltér az alrészletétől ({x}).", m)
        # épületek
        ep = [o for o in a.hozzatartozok(f, "EPULETEK") if o.get("OBJ_FELS") in EPULET_KODOK]
        sorsz = [o.szam("SORSZAM") for o in ep]
        if ep and sorted(s for s in sorsz if s) != list(range(1, len(ep) + 1)):
            add("hiba", "EPULET_SZAM", f"{f}: az épületek számozása nem 1-től folytonos ({sorsz}).", f)
        for o in ep:
            if o.get("SORSZAM") and o.get("FELIRAT") != f"{o.get('SORSZAM')}.ép":
                add("hiba", "EPULET_FELIRAT", f"{o}: FELIRAT „{o.get('FELIRAT')}” – várt: „{o.get('SORSZAM')}.ép”.", o)
            if id(o) in pol and pol[id(o)].difference(p.buffer(0.01)).area > 0.05:
                add("figyelmeztetes", "EPULET_HATAR", f"{o}: az épület kilóg a(z) {f.get('HRSZ')} földrészletből.", o)

    # ---- kapcsolati azonosítók (FRSZ_ID, ALR_ID)
    frsz_id = {o.teljes_hrsz: o.geobj_id for o in fr}
    for o in vizsgalt:
        if o.t is None or "FRSZ_ID" not in o.t.mezo or not o.get("HRSZ"):
            continue
        vart = frsz_id.get(o.teljes_hrsz)
        van = o.get("FRSZ_ID")
        if van and vart and van != vart:
            add("hiba", "FRSZ_ID", f"{o}: FRSZ_ID={van}, a(z) {o.get('HRSZ')} földrészlet GEOBJ_ID-ja {vart}.", o)
        elif van and not vart:
            add("hiba", "FRSZ_ID", f"{o}: FRSZ_ID={van}, de a befogadó földrészlet új (nincs GEOBJ_ID) – "
                                   "üresen kell hagyni.", o)
    alr_ids = {o.geobj_id for o in a.tipusu("ALRESZLETEK") if o.geobj_id}
    for o in a.tipusu("TERMOFOLD_MINOSEGI_OSZTALYOK"):
        if o.get("ALR_ID") and o.get("ALR_ID") not in alr_ids:
            add("hiba", "ALR_ID", f"{o}: az ALR_ID ({o.get('ALR_ID')}) nem létező alrészletre mutat.", o)

    # ---- változáskezelési szabályok
    for o in valt["modositott"]:
        if o.tipus in ("ALRESZLETEK", "TERMOFOLD_MINOSEGI_OSZTALYOK"):
            add("figyelmeztetes", "VALTOZAS", f"{o}: az alrészletet / minőségi osztályt a szakmai útmutató szerint "
                                              "nem módosítani, hanem törölni és újként felvenni kell.", o)
        if o.tipus in ("INGATLAN_RESZERE_BEJEGYZETT_JOG", "SZOLGALMI_JOG_TERULET"):
            add("hiba", "VALTOZAS", f"{o}: jogot / tényt nem lehet módosítani – a régit törölni, az újat felvenni kell.", o)

    # ---- részletpontok a töréspontokon
    rp = a.tipusu("RESZLETPONTOK")
    psz = Counter(o.get("PONTSZAM") for o in rp)
    for k, n in psz.items():
        if k and n > 1:
            add("hiba", "PONTSZAM", f"A(z) {k} pontszám {n}× szerepel (változási állományon belül egyedi kell).")
    racs = defaultdict(list)
    for o in rp:
        g = o.geometria
        if g:
            racs[(round(g[0]), round(g[1]))].append(g)

    def van_pont(e, n):
        for de in (-1, 0, 1):
            for dn in (-1, 0, 1):
                for q in racs.get((round(e) + de, round(n) + dn), []):
                    if abs(q[0] - e) <= PONT_TURES_M and abs(q[1] - n) <= PONT_TURES_M:
                        return True
        return False
    hianyzo = 0
    for o in a.objektumok:
        if o.t is None or o.t.geom != "felulet" or (id(o) not in erintett):
            continue
        for e, n in GE.toresponotok(o.geometria or []):
            if not van_pont(e, n):
                hianyzo += 1
                if hianyzo <= 30:
                    add("hiba", "RESZLETPONT", f"{o}: a(z) {e:.2f}, {n:.2f} töréspontban nincs részletpont.", o, (e, n))
    if hianyzo > 30:
        add("hiba", "RESZLETPONT", f"…összesen {hianyzo} töréspontban hiányzik részletpont.")

    # ---- közeli részletpontok eltérő pontszámmal (≤ 1 mm: hiba, 1 mm – 2 cm: figyelmeztetés)
    r2 = defaultdict(list)
    for o in rp:
        if o.geometria:
            r2[(int(o.geometria[0] // 0.05), int(o.geometria[1] // 0.05))].append(o)
    latott, db = set(), 0
    for o in rp:
        if not o.geometria or (csak_valtozott and id(o) not in erintett):
            continue
        e, n = o.geometria
        ce, cn = int(e // 0.05), int(n // 0.05)
        for q in (q for de in (-1, 0, 1) for dn in (-1, 0, 1) for q in r2.get((ce + de, cn + dn), [])):
            if q is o or q.get("PONTSZAM") == o.get("PONTSZAM"):
                continue
            kulcs = (min(id(o), id(q)), max(id(o), id(q)))
            d = ((q.geometria[0] - e) ** 2 + (q.geometria[1] - n) ** 2) ** 0.5
            if kulcs in latott or d > 0.02:
                continue
            latott.add(kulcs)
            db += 1
            if db <= 30:
                add("hiba" if d <= 0.001 else "figyelmeztetes", "PONT_KOZEL",
                    f"{o} és {q}: {d * 100:.1f} cm-re vannak egymástól, de a pontszámuk eltér.", o, (e, n))

    # ---- majdnem egyenes töréspont: hosszú egyenesen néhány mm-rel elcsúszott pont (területeltérést okoz)
    for x in majdnem_egyenes_pontok(a, [o for o in a.tipusu("FOLDRESZLETEK", "EPULETEK") if id(o) in erintett]):
        add("figyelmeztetes", "EGYENES", egyenes_szoveg(x), x["obj"], x["pont"], adat=x)

    # ---- címkoordináta: a saját földrészletén, nem töréspontban
    frp = {f.teljes_hrsz: f for f in a.tipusu("FOLDRESZLETEK") if f.geometria}
    for c in (o for o in vizsgalt if o.tipus == "CIMKOORDINATA"):
        g, f = c.geometria, frp.get(c.teljes_hrsz)
        if not g or f is None:
            continue
        if not GE.benne(g, GE.poligon(f.geometria)):
            add("hiba", "CIMKOORD", f"{c}: a címkoordináta nem a(z) {f.get('HRSZ')} földrészletre esik.", c, g)
        elif any(abs(g[0] - x) < 0.01 and abs(g[1] - y) < 0.01 for x, y in GE.toresponotok(f.geometria)):
            add("hiba", "CIMKOORD", f"{c}: a címkoordináta a földrészlet töréspontján van.", c, g)
    return h


def majdnem_egyenes_pontok(a, objektumok):
    """A GE.majdnem_egyenes találatai pontonként egyszer (közös töréspont két földrészletben), kiegészítve:
    obj (az első találó objektum), hasznalok (a pontot használó földrészletek, épületek), torolheto (minden
    használónál majdnem egyenes, tehát a pont törlése más határt nem tör meg)."""
    talalat = {}
    for o in objektumok:
        for x in GE.majdnem_egyenes(o.geometria or []):
            k = (round(x["pont"][0], 2), round(x["pont"][1], 2))
            if k in talalat:
                talalat[k]["egyenes_nal"].append(o)
                talalat[k]["terulet"] = max(talalat[k]["terulet"], x["terulet"])
            else:
                talalat[k] = dict(x, obj=o, egyenes_nal=[o])
    if not talalat:
        return []
    mind = a.tipusu("FOLDRESZLETEK", "EPULETEK")
    ki = []
    for k, x in talalat.items():
        p = x["pont"]
        hasznalok = [o for o in mind if any(abs(e - p[0]) <= 0.002 and abs(n - p[1]) <= 0.002
                                            for e, n in GE.toresponotok(o.geometria or []))]
        egy = {id(o) for o in x["egyenes_nal"]}
        egy |= {id(o) for o in hasznalok if id(o) not in egy and any(
            math.dist(y["pont"], p) <= 0.002 for y in GE.majdnem_egyenes(o.geometria or []))}
        x["hasznalok"] = hasznalok
        x["torolheto"] = all(id(o) in egy for o in hasznalok)
        ki.append(x)
    return ki


def egyenes_szoveg(x):
    return (f"{x['obj']}: a(z) {x['pont'][0]:.2f}, {x['pont'][1]:.2f} töréspont {x['elteres'] * 100:.1f} cm-re van a "
            f"szomszédjait összekötő {x['hossz']:.1f} m-es egyenestől – ha a határ egyenes, ez kb. {x['terulet']:.2f} m² "
            "területeltérést okoz.")


def _sema_helyek(a):
    """[(sor, objektum)] a mentendő állomány sorai szerint (a sémahibák sorszámát objektumhoz köti)."""
    from lxml import etree
    from .allomany import E as E_NS, G as G_NS, _helyi
    try:
        gy = etree.fromstring(a.bajtok(), etree.XMLParser(huge_tree=True, resolve_entities=False, no_network=True))
    except Exception:
        return []
    kulcs = {}
    for o in a.objektumok:
        if o.geobj_id:
            kulcs[o.geobj_id] = o
        gid = o.elem.get(G_NS + "id")
        if gid:
            kulcs.setdefault(("gml", gid), o)
    ki = []
    for el in gy.iter():
        if not isinstance(el.tag, str) or not el.tag.startswith(E_NS) or _helyi(el.tag) not in S.TIPUSOK:
            continue
        g = el.find(E_NS + "GEOBJ_ID")
        o = kulcs.get((g.text or "").strip()) if g is not None and (g.text or "").strip() else None
        if o is None and el.get(G_NS + "id"):
            o = kulcs.get(("gml", el.get(G_NS + "id")))
        ki.append((el.sourceline or 0, o))
    ki.sort(key=lambda t: t[0])
    return ki


def _soron(helyek, sor):
    o = None
    for s, x in helyek:
        if s > sor:
            break
        o = x
    return o


TIPUS_SZO = {"int": "egész számot", "long": "egész számot", "short": "egész számot", "integer": "egész számot",
             "double": "számot", "decimal": "számot", "float": "számot", "date": "dátumot (ÉÉÉÉ-HH-NN)",
             "boolean": "igen/nem (true/false) értéket"}


def sema_szoveg(o, u, a=None, sor=None):
    """Az lxml sémaüzenete érthetően: „Címkoordináta 12 (144/1): a KCR-azonosító mező üres, pedig egész számot vár.”"""
    from . import leiras as L
    m = re.match(r"Element '(?:[\w-]+:)?([^']+)'(?:,\s*attribute '[^']+')?:\s*(.*)", u)
    mezo, resz = (m.group(1), m.group(2)) if m else (None, u)
    hol = (L.objektum(o) if o is not None else (f"{sor}. sor" if sor else "Az állomány"))
    mn = f"a(z) „{L.mezo(mezo)}” mező" if mezo else ""
    t = re.search(r"atomic type '(?:xs:)?(\w+)'", resz)
    v = re.match(r"'([^']*)'", resz)
    if "nem érvényes érték" in resz or "is not a valid value" in resz:
        ertek = v.group(1) if v else ""
        tip = TIPUS_SZO.get(t.group(1), "más értéket") if t else "más értéket"
        szoveg = f"{mn} üres, pedig {tip} vár." if ertek == "" else f"{mn} értéke („{ertek}”) érvénytelen – {tip} vár."
    elif "Itt nem várt elem" in resz or "not expected" in resz:
        e = re.search(r"Elvárt:?\s*\(?\s*([^).]+)", resz)
        varja = ", ".join(L.mezo(x.split(":")[-1].strip()) for x in re.sub(r"one of|[()]", "", e.group(1)).split(",") if x.strip()) if e else ""
        szoveg = f"{mn} nem várt helyen van" + (f" (itt ez következne: {varja})." if varja else ".")
    elif "Hiányzó elem" in resz or "Missing child" in resz:
        e = re.search(r"Elvárt:?\s*\(?\s*([^).]+)", resz)
        hiany = ", ".join(L.mezo(x.split(":")[-1].strip()) for x in re.sub(r"one of|[()]", "", e.group(1)).split(",") if x.strip()) if e else "egy kötelező mező"
        szoveg = f"hiányzik: {hiany}."
    elif "pattern" in resz:
        szoveg = f"{mn} formátuma nem megfelelő" + (f" („{v.group(1)}”)." if v else ".")
    elif "enumeration" in resz or "not an element of the set" in resz:
        szoveg = f"{mn} értéke nincs a megengedett kódok között" + (f" („{v.group(1)}”)." if v else ".")
    elif "length" in resz.lower():
        szoveg = f"{mn} értéke túl hosszú vagy túl rövid."
    else:
        szoveg = (f"{mn}: " if mn else "") + resz
    eredet = " (Így érkezett az adatszolgáltatásban.)" if o is not None and a is not None and \
        a.allapot(o) == "valtozatlan" else ""
    return f"{hol}: {szoveg[0].upper() + szoveg[1:] if szoveg else ''}{eredet}"


def _lefedes(add, f, p, reszek, pol, nev):
    egyutt = GE.egyesit([pol[id(x)] for x in reszek if id(x) in pol])
    kimarad = p.difference(egyutt).area
    kilog = egyutt.difference(p).area
    if kimarad > 0.05:
        add("hiba", "LEFEDES", f"{f}: a(z) {nev}ek {kimarad:.2f} m²-t nem fednek le a földrészletből.", f)
    if kilog > 0.05:
        add("hiba", "LEFEDES", f"{f}: a(z) {nev}ek {kilog:.2f} m²-rel kilógnak a földrészletből.", f)
    for i, x in enumerate(reszek):
        for y in reszek[i + 1:]:
            if id(x) in pol and id(y) in pol and GE.atfedes(pol[id(x)], pol[id(y)]) > 0.05:
                add("hiba", "ATFEDES", f"{x} és {y} átfedi egymást.", x)


def osszegzes(hibak):
    c = Counter(x.szint for x in hibak)
    return f"{c.get('hiba', 0)} hiba, {c.get('figyelmeztetes', 0)} figyelmeztetés, {c.get('info', 0)} megjegyzés"
