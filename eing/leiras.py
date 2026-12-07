# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Emberi nyelvű megnevezések: objektumtípus, objektum (hrsz, pontszám, felirat), mező, ellenőrzési hibafajta.
Az ellenőrzés, az import-összesítő és az adatpanel ugyanezeket használja, hogy mindenhol egyformán szóljon."""

TIPUS_NEV = {
    "FOLDRESZLETEK": "Földrészlet", "ALRESZLETEK": "Alrészlet", "TERMOFOLD_MINOSEGI_OSZTALYOK": "Minőségi osztály",
    "EPULETEK": "Épület", "EPULET_TARTOZEKAI_FELULETSZERU": "Épülettartozék", "EPULET_TARTOZEKAI_PONTSZERU":
    "Épülettartozék (pont)", "EPULET_TARTOZEKAI_VONALSZERU": "Épülettartozék (vonal)",
    "KERITESEK_TAMFALAK_FOLDMUVEK_FELULETSZERU": "Kerítés, támfal, földmű", "KERITESEK_TAMFALAK_FOLDMUVEK_VONALSZERU":
    "Kerítés, támfal, földmű (vonal)", "TEREPTARGYAK_EGYEDI_EPITMENYEK_FELULETSZERU": "Tereptárgy, építmény",
    "TEREPTARGYAK_EGYEDI_EPITMENYEK_PONTSZERU": "Tereptárgy (pont)", "TEREPTARGYAK_EGYEDI_EPITMENYEK_VONALSZERU":
    "Tereptárgy (vonal)", "EGYEB_ONALLO_INGATLANOK_PONTSZERU": "Egyéb önálló ingatlan (pont)",
    "EGYEB_ONALLO_INGATLANOK_FELULETSZERU": "Egyéb önálló ingatlan", "SZOLGALMI_JOG_TERULET": "Szolgalmi jog területe",
    "KOZIGAZGATASI_EGYSEG": "Közigazgatási egység", "KOZIGAZGATASI_ALEGYSEG": "Közigazgatási alegység",
    "FOLDMINOSITESI_MINTATEREK": "Földminősítési mintatér", "EGYEB_OBJEKTUMOK_PONTSZERU": "Egyéb objektum (pont)",
    "EGYEB_OBJEKTUMOK_VONALSZERU": "Egyéb objektum (vonal)", "EGYEB_OBJEKTUMOK_FELULETSZERU": "Egyéb objektum",
    "INGATLAN_RESZERE_BEJEGYZETT_JOG": "Ingatlanrészre bejegyzett jog", "CIMKOORDINATA": "Címkoordináta",
    "EGYEB_ONALLO_INGATLANOK_NEM_ALAPSZINTEN_PONTSZERU": "Nem alapszintű EÖI (pont)",
    "EGYEB_ONALLO_INGATLANOK_NEM_ALAPSZINTEN_FELULETSZERU": "Nem alapszintű EÖI", "RESZLETPONTOK": "Részletpont",
    "VIZSZINTES_ALAPPONTOK": "Vízszintes alappont", "MAGASSAGI_ALAPPONTOK": "Magassági alappont",
    "FELIRATOK": "Felirat", "SZIMBOLUMOK": "Szimbólum",
}

MEZO_NEV = {
    "GEOBJ_ID": "objektumazonosító (GEOBJ_ID)", "HRSZ": "helyrajzi szám", "TELEPULES_ID": "település",
    "FEKVES": "fekvés", "PONTSZAM": "pontszám", "FELIRAT": "felirat", "JELKULCS": "jelkulcs", "OBJ_FELS":
    "objektumféleség", "JOGI_TERULET": "jogi terület", "MUVELESI_AG": "művelési ág", "MINOSEGI_OSZTALY":
    "minőségi osztály", "KCR_ID": "KCR-azonosító (címregiszter)", "FRSZ_ID": "földrészlet-azonosító (FRSZ_ID)",
    "ALR_ID": "alrészlet-azonosító", "ALATORES": "alrészlet betűjele", "RETEG_ID": "réteg", "RETEG_NEV": "rétegnév",
    "JOGI_STATUSZ": "jogi státusz", "MODOSITAS_DATUM": "módosítás dátuma", "SZINT": "szint", "EOI_ID": "EÖI-azonosító",
    "MUVEL_AG": "művelési ág", "IRANY": "felirat iránya (fok)", "JOGI_JELLEG": "jogi jelleg",
}

# az ellenőrzési hibák megoldása (mit kell tenni) – a hibafajta szerint
MEGOLDAS = {
    "PONT_KOZEL": "Ha ugyanaz a pont: TM (töréspont mozgatása) paranccsal húzd rá az egyiket a másikra, vagy töröld a "
                  "fölöslegeset (TT). Ha valóban két külön pont (pl. kerítés és épületsarok), hagyd, de a mérési "
                  "vázlaton jelöld.",
    "CIMKOORD": "E-ING objektumok › Címkoordináta › Áthelyez (CKM): tedd a földrészlet (épületcímnél az épület) "
                "belsejébe, a töréspontoktól legalább 1 m-re.",
    "SEMA": "Jelöld ki az objektumot (kattints a sorra), és az Adatok fülön / dupla kattintással az adatlapon javítsd "
            "a mezőt. Ha „így érkezett az adatszolgáltatásban”, és a változás nem érinti, hagyd: nem a te hibád.",
    "OBJ_FELS": "Dupla kattintás az objektumra → adatlap: válassz a rétegen engedett objektumféleségek közül.",
    "RESZLETPONT": "Illeszd a töréspontot egy meglévő részletpontra: E-ING objektumok › Töréspont mozgatása (TM), "
                   "bekapcsolt OSNAP mellett (végpont); vagy vedd fel a hiányzó részletpontot a mért koordinátából.",
    "LEFEDES": "Igazítsd az alrészletek / minőségi osztályok határát a földrészlet határához (töréspont mozgatása "
               "illesztéssel), hogy hézag és kilógás nélkül fedjék le.",
    "TERULET": "Számold újra a jogi területet (Terület › Területszámítás), vagy ellenőrizd a határ töréspontjait. Nem "
               "változott objektumnál csak tájékoztatás.",
    "FRSZ_ID": "Az objektum hrsz-e és földrészlet-kapcsolata nem egyezik: az adatlapon add meg a helyes hrsz-t, vagy "
               "futtasd újra a változást (a program kitölti a kapcsolatot).",
    "EPULET_HATAR": "Ellenőrizd, valóban a telekhatáron áll-e az épület. Ha igen, ez helyes (csak figyelmeztetés); ha "
                    "nem, igazítsd a töréspontjait.",
    "HRSZ": "Minden földrészletnek egyedi helyrajzi szám kell: az ismétlődőt az adatlapon írd át (pl. 102/3).",
    "KOTELEZO": "Töltsd ki a hiányzó mezőt az objektum adatlapján (dupla kattintás az objektumra).",
    "ALATORES": "Egy alrészlet esetén az alrészlet betűjelét hagyd üresen; több alrészletnél mindegyik kapjon betűjelet.",
    "ALRESZLET": "Kivett belterületi / zártkerti földrészletnél töröld az alrészletet, vagy módosítsd a művelési ágat.",
    "ALR_ID": "Az alrészlet-hivatkozás nem létező alrészletre mutat: az adatlapon válaszd ki a helyes alrészletet.",
    "ATFEDES": "A két objektum fedi egymást: igazítsd a közös határukat (töréspont mozgatása illesztéssel).",
    "EPULET_FELIRAT": "Az épület adatlapján (dupla kattintás) írd át a feliratot a javasolt alakra (pl. „1.ép”).",
    "EPULET_SZAM": "Az épületek adatlapján (dupla kattintás) írd át a sorszámokat 1-től folytonosra.",
    "FEKVES": "Az adatlapon válaszd ki a helyes fekvést (belterület, külterület, zártkert).",
    "GEOMETRIA": "A felületnek legalább 3 töréspont kell: rajzold újra, vagy töröld a hibás objektumot.",
    "KIS_TERULET": "0,5 m² alatti objektumot ne hozz létre: töröld, vagy olvaszd a szomszédjába.",
    "MINOSEG": "Hozd létre a minőségi osztályt (Terület › Művelési ág, minőségi osztály).",
    "MIN_OSZT": "Az adatlapon válassz érvényes minőségi osztályt a kódlistából.",
    "MUVEL_AG": "Az adatlapon válassz valós művelési ágat (a „nem ismert” nem adható le).",
    "PONTSZAM": "A pontszámnak egyedinek kell lennie: az ismétlődő pont adatlapján (dupla kattintás) adj neki új pontszámot.",
    "RETEG": "A program kijavítja a réteget, ha az objektumot újra mented; vagy az adatlapon állítsd be a típus rétegét.",
    "RETEG_NEV": "Csak figyelmeztetés: a rétegnév eltér a szabványostól; mentéskor elfogadható, de javítható az adatlapon.",
    "TELEPULES": "Az adatlapon válaszd ki a települést a listából.",
    "TERULET_OSSZEG": "Az alrészletek területének összege egyezzen a földrészlet jogi területével: osztd el újra a "
                      "területeket (ráosztás).",
    "KORULJARAS": "A program mentéskor óramutató szerint fordítja a határt – nincs teendő.",
    "VALTOZAS": "Az alrészletet / minőségi osztályt a szakmai útmutató szerint törölt + új párként kezeld (a változás "
                "újrafuttatása ezt elvégzi).",
    "MUNKATERULET": "A munkaterületen kívüli objektumot ne módosítsd, vagy bővítsd a munkaterületet.",
    "EGYENES": "Ha a határ itt valójában egyenes, dupla kattintás a sorra: a program a töréspontot az egyenesre vetíti "
               "(minden földrészletben és épületben együtt), vagy – ha más határ nem törik meg itt – törli. Ha a törés "
               "valódi (mért), hagyd: csak figyelmeztetés.",
}

HIBA_CIM = {
    "SEMA": "Formai hiba (szabvány szerinti szerkezet)", "OBJ_FELS": "Nem használható objektumféleség",
    "RESZLETPONT": "Töréspontban hiányzó részletpont", "LEFEDES": "Hiányos vagy kilógó lefedés",
    "TERULET": "Területeltérés", "FRSZ_ID": "Hiányzó kapcsolat a földrészlettel", "EPULET_HATAR": "Épület a telekhatáron",
    "HRSZ": "Helyrajzi szám", "TOPOLOGIA": "Geometriai hiba", "KOTELEZO": "Hiányzó kötelező adat",
    "VALTOZAS": "Változási keret", "MUNKATERULET": "Munkaterületen kívüli változás", "KOD": "Érvénytelen kód",
    "PONT_KOZEL": "Közeli pontok eltérő pontszámmal", "CIMKOORD": "Címkoordináta helye",
    "EGYENES": "Majdnem egyenes töréspont",
}


def tipus(t):
    return TIPUS_NEV.get(t, (t or "").replace("_", " ").capitalize())


def mezo(nev):
    return MEZO_NEV.get(nev, nev)


def objektum(o):
    """„Földrészlet 144/1”, „Épület (144/1) A”, „Részletpont 19”, „Címkoordináta 12 (144/1)”."""
    if o is None:
        return ""
    t = tipus(o.tipus)
    h, ps, f = o.get("HRSZ") or "", o.get("PONTSZAM") or "", o.get("FELIRAT") or ""
    if o.tipus == "FOLDRESZLETEK":
        return f"{t} {h}".strip()
    if o.tipus in ("RESZLETPONTOK", "VIZSZINTES_ALAPPONTOK", "MAGASSAGI_ALAPPONTOK"):
        return f"{t} {ps}".strip()
    if o.tipus == "CIMKOORDINATA":
        return f"{t} {f}{f' ({h})' if h else ''}".strip()
    if o.tipus == "FELIRATOK":
        return f"{t} „{f}”" if f else t
    reszek = [t]
    if h:
        reszek.append(f"({h})")
    if f or o.get("ALATORES"):
        reszek.append(o.get("ALATORES") or f)
    return " ".join(reszek)


def hiba_cim(kod):
    return HIBA_CIM.get(kod, kod.replace("_", " ").capitalize() if kod else "")


def megoldas(kod, uzenet=""):
    """Mit kell tenni az ellenőrzési hibával (a hibafajta és – sémahibánál – az üzenet szerint)."""
    if kod == "SEMA":
        u = uzenet.lower()
        if "üres, pedig" in u:
            return "Töltsd ki a mezőt az objektum adatlapján (dupla kattintás), vagy ha nem kötelező és üres, a " \
                   "program mentéskor elhagyja." + (" Így érkezett az adatszolgáltatásban – ha a változás nem érinti, " \
                                                    "nincs teendő." if "így érkezett" in u else "")
        if "érvénytelen" in u:
            return "Az adatlapon írd át a mező értékét a megfelelő formára (szám / kódlista szerinti érték)."
        if "hiányzik" in u:
            return "Töltsd ki a hiányzó kötelező mezőt az objektum adatlapján (dupla kattintás az objektumra)."
        if "nem várt helyen" in u:
            return "A mezők sorrendje hibás: mentsd újra az állományt a programmal (a program a szabvány sorrendjébe " \
                   "rendezi); ha megmarad, jelezd a hibát a Súgó › Visszajelzés menüben."
    return MEGOLDAS.get(kod, "Jelöld ki a sort: a rajz a hibás helyre ugrik; javítsd az objektum adatait vagy határát.")


# ------------------------------------------------------------------ felugró hibaablakok: probléma + megoldás
def hibauzenet(e, mit=""):
    """Kivétel → „Probléma: … / Megoldás: …” szöveg (kód és nyers rendszerüzenet helyett).
    mit: mi nem sikerült (megnyitas, mentes, dxf, vazrajz, muvelet, koordinata, raszter, vagolap)."""
    import zipfile
    t, s = type(e).__name__, str(e)
    ut = getattr(e, "filename", None) or ""
    if isinstance(e, FileNotFoundError):
        p, m = f"A fájl nem található: {ut or s}", "Ellenőrizd, hogy a fájl még ott van-e (nem lett-e áthelyezve vagy " \
                                                  "törölve), és válaszd ki újra."
    elif isinstance(e, PermissionError):
        p = f"A fájl nem írható / nem olvasható: {ut or s}"
        m = "Valószínűleg nyitva van egy másik programban (pl. CAD-program, PDF-olvasó) vagy írásvédett mappában van. " \
            "Zárd be a másik programban, vagy mentsd más néven, másik mappába."
    elif isinstance(e, zipfile.BadZipFile):
        p, m = "A csomag sérült, vagy nem ZIP / ASICE állomány.", "Töltsd le újra az E-ING-ből, és várd meg, amíg a " \
                                                                  "letöltés teljesen befejeződik."
    elif t in ("XMLSyntaxError", "ParseError"):
        p = f"Az állomány nem érvényes GML/XML (sérült vagy félbemaradt): {s}"
        m = "Töltsd le újra az adatszolgáltatást. A GML-t ne nyisd meg és ne mentsd szövegszerkesztővel."
    elif isinstance(e, MemoryError):
        p, m = "Nincs elég memória a művelethez.", "Zárj be más programokat, vagy nyiss meg kisebb területet."
    elif isinstance(e, (ValueError, RuntimeError)) and s:
        p = s
        m = {"megnyitas": "Ellenőrizd, hogy E-ING adatszolgáltatást (GML, ZIP vagy ASICE) nyitsz-e meg.",
             "dxf": "Ellenőrizd a DXF-et (CAD-programban mentsd újra DXF 2010 formátumban), és próbáld újra.",
             "vazrajz": "Futtasd az ellenőrzést (F9), javítsd a hibákat, majd készítsd el újra a vázrajzot.",
             "vazlat": "Nyisd meg az adatszolgáltatást, hajtsd végre a változást, majd készítsd el újra a mérési "
                       "vázlatot.",
             "muvelet": "A rajz visszaállt a művelet előtti állapotra. Ellenőrizd a kijelölést és a megrajzolt vonalat "
                        "(a vágóvonal végei lógjanak túl a határon), és próbáld újra.",
             "koordinata": "Ellenőrizd a koordinátajegyzék formátumát: „pontszám Y X [Z] [kód]” soronként.",
             "raszter": "A képhez világfájl (.tfw/.jgw/.pgw) vagy GeoTIFF kell, ugyanabban a mappában.",
             "vagolap": "Másold újra a szöveget, és próbáld meg még egyszer."}.get(mit, "Próbáld újra; ha ismétlődik, "
                                                                                    "írd le a Súgó › Visszajelzésben, "
                                                                                    "mit csináltál előtte.")
    else:
        p = f"Váratlan hiba ({t}): {s}"
        m = "Próbáld újra. Ha ismétlődik, küldd el a Napló fül tartalmát a Súgó › Visszajelzés menüben – a munka nem " \
            "veszett el, a visszavonás (Ctrl+Z) működik."
    return f"Probléma: {p}\n\nMegoldás: {m}"
