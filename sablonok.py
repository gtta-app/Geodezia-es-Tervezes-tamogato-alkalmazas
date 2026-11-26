# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Dokumentum- és rajzsablonok: a program semleges alapsablonjai és a felhasználó saját sablonjai.

Mindenki a saját mintáját töltheti fel (Beállítások → Sablonok), AI nélkül:
- Word-irat (docx): a felhasználó megadja, milyen értékek szerepelnek a mintájában (pl. a település „Tatabánya”, a
  munkaszám „01/2026”); a program ezeket a szövegeket a megfelelő {{mező}} helyőrzőre cseréli – futamonként, a
  formázás megtartásával, és ahol a szöveg több futamra szakadt, bekezdés szinten. A koordinátatáblát a program arról
  ismeri fel, hogy a sor első cellája egész szám (pontszám). A már helyőrzőkkel ellátott docx változatlanul kerül be.
- Rajzsablon (DXF): a feltöltött rajzból a program megtartja a rétegeket, vonaltípusokat, szövegstílusokat, blokkokat
  és a papírteret, a rajzi tartalmat törli; a bemérési rajzhoz szükséges, de hiányzó blokkokat a saját semleges
  jelkulcsaival pótolja.

A saját sablonok az adatmappa sablon_sajat mappájában vannak (frissítéskor megmaradnak); ha egy sablonnak nincs saját
változata, a program az alapsablont használja."""
import io, os, re, shutil, zipfile
from pathlib import Path
from xml.sax.saxutils import escape, unescape

os.environ.setdefault("EZDXF_DISABLE_C_EXT", "1")


# ---- semleges kimenet: a program által írt fájlokban nincs program-, könyvtár- vagy szerzőjelölés
def dxf_semleges(doc):
    """Az ezdxf saját jelöléseinek eltávolítása a mentés előtt: $LASTSAVEDBY="ezdxf", az EZDXF_META szótár
    (CREATED_BY_EZDXF / WRITTEN_BY_EZDXF), a nem használt „EZDXF” alkalmazás-azonosító és méretezési stílusok.
    A rajz tartalmát nem érinti; a dokumentumon (példányszinten) állítja be, ezért minden további mentésre hat."""
    try:
        doc.header["$LASTSAVEDBY"] = ""
    except Exception:
        pass
    # a mentéskor az ezdxf újraírná a metaadatot és az „EZDXF” APPID-t – ezt a példányon kikapcsoljuk
    try:
        doc._update_ezdxf_metadata = lambda: None
        doc._create_appids = lambda: doc._create_appid_if_not_exist("HATCHBACKGROUNDCOLOR", 0)
    except Exception:
        pass
    try:
        meta = doc.rootdict.get("EZDXF_META")
        if meta is not None:
            doc.rootdict.discard("EZDXF_META")
            if meta.is_alive:
                doc.objects.delete_entity(meta)               # a gyerek DICTIONARYVAR-okkal együtt
    except Exception:
        pass
    try:
        if doc.modelspace().block_record.has_xdata("EZDXF"):      # R12-es metaadat
            doc.modelspace().block_record.discard_xdata("EZDXF")
    except Exception:
        pass
    # a nem használt EZDXF APPID és EZ… méretezési stílusok (ha valami használja, marad – a rajz nem sérülhet)
    try:
        hasznalt_dim, ezxdata = set(), False
        for e in doc.entitydb.values():
            if e is None or not e.is_alive:
                continue
            ds = e.dxf.get("dimstyle") if e.dxf.is_supported("dimstyle") else None
            if ds:
                hasznalt_dim.add(str(ds).upper())
            if not ezxdata and e.has_xdata("EZDXF"):
                ezxdata = True
        for ds in list(doc.dimstyles):
            nev = ds.dxf.name
            if (nev.upper() == "EZDXF" or nev.upper().startswith("EZ_")) and nev.upper() not in hasznalt_dim:
                doc.dimstyles.remove(nev)
        if str(doc.header.get("$DIMSTYLE", "")).upper().startswith("EZ") and "EZDXF" not in doc.dimstyles:
            doc.header["$DIMSTYLE"] = "Standard"
        if not ezxdata and "EZDXF" in doc.appids:
            doc.appids.remove("EZDXF")
    except Exception:
        pass
    return doc


def xlsx_semleges(wb):
    """Az openpyxl-munkafüzet dokumentum-tulajdonságai a program/könyvtár neve nélkül (creator="openpyxl" helyett üres)."""
    p = wb.properties
    p.creator = ""
    p.lastModifiedBy = ""
    for k in ("title", "subject", "description", "keywords", "category"):
        if (getattr(p, k, None) or "").lower().startswith("openpyxl"):
            setattr(p, k, "")
    return wb


_APP_XML = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<Properties xmlns="http://schemas.openxmlformats.org/'
            'officeDocument/2006/extended-properties" xmlns:vt="http://schemas.openxmlformats.org/officeDocument/2006/'
            'docPropsVTypes"/>')


def xlsx_ment(wb, ut):
    """Munkafüzet mentése jelölés nélkül: üres szerző, és a docProps/app.xml-ből kimarad az openpyxl által beírt
    „Microsoft Excel Compatible / Openpyxl x.y” alkalmazásnév és verzió."""
    xlsx_semleges(wb)
    b = io.BytesIO()
    wb.save(b)
    b.seek(0)
    ki = io.BytesIO()
    with zipfile.ZipFile(b) as be, zipfile.ZipFile(ki, "w", zipfile.ZIP_DEFLATED) as z:
        for info in be.infolist():
            adat = be.read(info.filename)
            if info.filename == "docProps/app.xml":
                adat = _APP_XML.encode("utf-8")
            elif info.filename == "docProps/core.xml":
                adat = re.sub(rb"<(dc:creator|cp:lastModifiedBy)\b[^>]*>[^<]*</\1>", b"", adat)
            z.writestr(info, adat)
    Path(ut).parent.mkdir(parents=True, exist_ok=True)
    Path(ut).write_bytes(ki.getvalue())

DOCX = ["Bemérési_jegyzőkönyv", "Bemérési_nyilatkozat", "Műszaki_leírás", "koordináta_jegyzék"]
DXF = "szakag_sablon"
NEVEK = {"Bemérési_jegyzőkönyv": "Bemérési jegyzőkönyv", "Bemérési_nyilatkozat": "Bemérési nyilatkozat",
         "Műszaki_leírás": "Műszaki leírás", "koordináta_jegyzék": "Koordinátajegyzék", DXF: "Rajzsablon (DXF)"}

# helyőrző, felirat, csoport
MEZOK = [
    ("projekt", "Projekt megnevezése", "munka"), ("telepules", "Település", "munka"),
    ("hely", "A bemérés helye", "munka"), ("munkaszam", "Munkaszám", "munka"),
    ("hossz", "Bemért hossz (pl. „60,7 m”)", "munka"), ("kelt", "Kelt (dátum)", "munka"),
    ("kezdes", "Munka kezdete", "munka"), ("befejezes", "Munka vége", "munka"),
    ("ceg", "Cégnév", "ceg"), ("ceg_fejlec", "Cégnév a fejlécben", "ceg"), ("ceg_cim", "Székhely", "ceg"),
    ("kelt_hely", "Keltezés helye", "ceg"), ("megrendelo", "Megrendelő", "ceg"), ("beruhazo", "Beruházó (név és cím)", "ceg"),
    ("beruhazo_nev", "Beruházó neve", "ceg"), ("beruhazo_cim", "Beruházó címe", "ceg"),
    ("bemero", "Bemérő", "ceg"), ("igazolvany", "Földmérő igazolványszáma", "ceg"),
    ("szerkeszto", "Szerkesztő", "ceg"), ("minosegtanusito", "Minőségtanúsító", "ceg"),
    ("kamarai_szam", "Minőségtanúsító kamarai száma", "ceg"), ("muszer", "Mérőműszer", "ceg"),
    ("muszer_gyariszam", "Mérőműszer gyári száma", "ceg"),
]
MEZONEV = {k: n for k, n, _ in MEZOK}
TOKEN_RE = re.compile(r"\{\{\s*([a-z_]+)\s*\}\}")
P_RE = re.compile(r"<w:p(?:\s[^>]*)?(?<!/)>.*?</w:p>", re.S)     # önzáró <w:p …/> nem nyit bekezdést
T_RE = re.compile(r"(<w:t)([^>]*)(>)([^<]*)(</w:t>)")


# ================================================================== helyek
def alap_mappa():
    """A program semleges alapsablonjai (a program mappájában)."""
    import sys
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent / "sablon"
    return Path(__file__).resolve().parent / "sablon"


def sajat_mappa(adatmappa):
    return Path(adatmappa) / "sablon_sajat"


def fajlnev(nev):
    return f"{nev}.dxf" if nev == DXF else f"{nev}.docx"


def valaszt(nev, adatmappa=None, alap=None):
    """A használandó sablon: a saját, ha van, különben az alap. Vissza: (út, 'sajat' | 'alap' | None)."""
    if adatmappa:
        s = sajat_mappa(adatmappa) / fajlnev(nev)
        if s.exists():
            return s, "sajat"
    a = Path(alap or alap_mappa()) / fajlnev(nev)
    return (a, "alap") if a.exists() else (a, None)


# ================================================================== docx
def _szoveg(p):
    return "".join(unescape(m.group(4)) for m in T_RE.finditer(p))


def _beallit(p, uj):
    n = [0]

    def rep(m):
        n[0] += 1
        return f'<w:t xml:space="preserve">{escape(uj) if n[0] == 1 else ""}</w:t>'
    return T_RE.sub(rep, p)


def docx_bekezdesek(ut):
    """A docx bekezdéseinek szövege (törzs, élőfej, élőláb) – előnézethez."""
    ki = []
    with zipfile.ZipFile(ut) as z:
        for n in sorted(z.namelist()):
            if re.fullmatch(r"word/(document|header\d*|footer\d*)\.xml", n):
                x = z.read(n).decode("utf-8")
                ki += [s for s in (_szoveg(m.group(0)) for m in P_RE.finditer(x)) if s.strip()]
    return ki


def docx_mezok(ut):
    """A docx-ben lévő helyőrzők (ismert és ismeretlen)."""
    talalt = set()
    for s in docx_bekezdesek(ut):
        talalt |= set(TOKEN_RE.findall(s))
    return talalt


def koordinata_sorok(ut):
    """Hány koordinátasor van a sablon táblájában (első cella egész szám)."""
    with zipfile.ZipFile(ut) as z:
        x = z.read("word/document.xml").decode("utf-8")
    db = 0
    for m in re.finditer(r"<w:tr[ >].*?</w:tr>", x, re.S):
        c = re.search(r"<w:tc>.*?</w:tc>", m.group(0), re.S)
        if c and re.fullmatch(r"\d+", _szoveg(c.group(0)).strip()):
            db += 1
    return db


def docx_jelol(forras, cel, ertekek):
    """A mintában szereplő értékek cseréje helyőrzőkre. ertekek: {mező: a mintában szereplő szöveg}.
    A hosszabb szöveg cseréje előbb történik (pl. „Tatabánya, külterület” a „Tatabánya” előtt).
    Vissza: {mező: találatok száma}."""
    parok = sorted(((v.strip(), "{{" + k + "}}") for k, v in ertekek.items() if v and v.strip()),
                   key=lambda p: -len(p[0]))
    szamlalo = {k: 0 for k in ertekek}
    vissza = {"{{" + k + "}}": k for k in ertekek}
    with zipfile.ZipFile(forras) as zin:
        tagok = [(i, zin.read(i.filename)) for i in zin.infolist()]
    ki = []
    for info, data in tagok:
        if re.fullmatch(r"word/(document|header\d*|footer\d*)\.xml", info.filename):
            x = data.decode("utf-8")

            def csere(s):
                for regi, uj in parok:
                    n = s.count(regi)
                    if n:
                        szamlalo[vissza[uj]] += n
                        s = s.replace(regi, uj)
                return s

            def futam(m):
                s = unescape(m.group(4))
                u = csere(s)
                return m.group(0) if u == s else f'{m.group(1)} xml:space="preserve"{m.group(3)}{escape(u)}{m.group(5)}'
            x = T_RE.sub(futam, x)

            def bek(m):
                p = m.group(0)
                s = _szoveg(p)
                u = csere(s)
                return _beallit(p, u) if u != s else p
            data = P_RE.sub(bek, x).encode("utf-8")
        elif info.filename == "docProps/core.xml":
            c = data.decode("utf-8")
            data = re.sub(r"<(dc:creator|cp:lastModifiedBy)>[^<]*</\1>", r"<\1></\1>", c).encode("utf-8")
        ki.append((info, data))
    Path(cel).parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(cel, "w", zipfile.ZIP_DEFLATED) as z:
        for info, data in ki:
            z.writestr(info, data)
    return szamlalo


# ---- semleges alapsablonok (a program állítja elő; nem származnak senki mintájából)
_NS = ('xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
       'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"')


def _p(szoveg="", felkover=False, meret=11, igazit=None, ter_utan=120):
    rpr = f'<w:rPr><w:rFonts w:ascii="Arial" w:hAnsi="Arial" w:cs="Arial"/>{"<w:b/>" if felkover else ""}' \
          f'<w:sz w:val="{meret * 2}"/></w:rPr>'
    jc = '<w:jc w:val="%s"/>' % igazit if igazit else ""
    ppr = f'<w:pPr><w:spacing w:after="{ter_utan}"/>{jc}{rpr}</w:pPr>'
    return f'<w:p>{ppr}<w:r>{rpr}<w:t xml:space="preserve">{escape(szoveg)}</w:t></w:r></w:p>'


def _tabla(sorok, szelek, fejlec=False, keret=True):
    kr = ('<w:tblBorders>' + "".join(f'<w:{o} w:val="single" w:sz="4" w:space="0" w:color="000000"/>'
                                     for o in ("top", "left", "bottom", "right", "insideH", "insideV"))
          + '</w:tblBorders>') if keret else ""
    x = f'<w:tbl><w:tblPr><w:tblW w:w="{sum(szelek)}" w:type="dxa"/>{kr}</w:tblPr><w:tblGrid>' + \
        "".join(f'<w:gridCol w:w="{w}"/>' for w in szelek) + '</w:tblGrid>'
    for i, sor in enumerate(sorok):
        x += "<w:tr>" + "".join(f'<w:tc><w:tcPr><w:tcW w:w="{w}" w:type="dxa"/></w:tcPr>'
                                f'{_p(c, felkover=fejlec and i == 0 or (not fejlec and j == 0), meret=10, ter_utan=40)}</w:tc>'
                                for j, (c, w) in enumerate(zip(sor, szelek))) + "</w:tr>"
    return x + "</w:tbl>"


def _alairas(nev_token, alatta):
    return (_p("") + _p("______________________________", igazit="right", ter_utan=0) +
            _p(nev_token, igazit="right", ter_utan=0) + _p(alatta, meret=9, igazit="right"))


ALAP_TARTALOM = {
    "Bemérési_jegyzőkönyv": lambda: (
        _p("BEMÉRÉSI JEGYZŐKÖNYV", True, 16, "center", 240) +
        _tabla([["Kelt:", "{{kelt}}"], ["Beruházó:", "{{beruhazo}}"], ["Projekt (terv) megnevezése:", "{{projekt}}"],
                ["Kivitelező:", "{{ceg}} {{ceg_cim}}"], ["Üzemeltető / tulajdonos:", "{{beruhazo}}"],
                ["Bemérést végző vállalkozás:", "{{ceg}} {{ceg_cim}}"], ["Munkaszám (készítőnél):", "{{munkaszam}}"],
                ["Bemérő:", "{{bemero}}"], ["Vezeték anyaga:", "fémvezető / fényvezető / alépítmény"],
                ["Elhelyezkedés jellege:", "földfeletti / földalatti / alépítmény"],
                ["Mért hossza:", "Bemért nyomvonal hossza: {{hossz}}"], ["A bemérés helye:", "{{hely}}"]],
               [3400, 5800]) +
        _alairas("{{bemero}}", "Földmérő ig. sz.: {{igazolvany}} · bemérő")),
    "Bemérési_nyilatkozat": lambda: (
        _p("BEMÉRÉSI NYILATKOZAT", True, 16, "center", 240) +
        _tabla([["Készítő:", "{{ceg_fejlec}} {{ceg_cim}}"], ["Munkaszám (készítőnél):", "{{munkaszam}}"],
                ["Projekt (terv) megnevezése:", "{{projekt}}"], ["Megbízó:", "{{megrendelo}}"]], [3400, 5800]) +
        _p("") +
        _p("Alulírott {{bemero}} nyilatkozom, hogy a tárgyi projekt keretében épült nyomvonal geodéziai bemérése "
           "betakarás előtt, nyitott munkaárokban történt, tartalmi és formai szempontból megfelel a vonatkozó "
           "előírásoknak.") +
        _p("Kelt: {{kelt_hely}}, {{kelt}}") +
        _alairas("{{bemero}}", "Földmérő ig. sz.: {{igazolvany}} · nyilatkozattevő") +
        _alairas("{{minosegtanusito}}", "Kamarai szám: {{kamarai_szam}} · minőségtanúsító")),
    "Műszaki_leírás": lambda: (
        _p("MŰSZAKI LEÍRÁS", True, 16, "center", 240) +
        _tabla([["Készítő:", "{{ceg_fejlec}} {{ceg_cim}}"], ["Munkaszám (készítőnél):", "{{munkaszam}}"],
                ["Projekt (terv) megnevezése:", "{{projekt}}"], ["Megbízó:", "{{megrendelo}}"],
                ["Munka megkezdésének dátuma:", "{{kezdes}}"], ["Munka befejezésének dátuma:", "{{befejezes}}"],
                ["Felhasznált alapadatok:", "A megbízótól kapott szakági terv"],
                ["Mérőműszer típusa:", "{{muszer}}"], ["Mérőműszer gyári száma:", "{{muszer_gyariszam}}"]],
               [3400, 5800]) +
        _p("") + _p("A munka elvégzésének rövid leírása:", True) +
        _p("Az alépítményi hálózat részletpontjait a kivitelezés időszakában, nyílt árokban GNSS-technológiával "
           "határoztam meg.") +
        _p("Egyéb feljegyzések: –") + _p("A megbízó számára átadott munkarészek:", True) +
        _tabla([["Munkarész megnevezése", "Formátuma", "Példányszáma"], ["Bemérési nyilatkozat", "PDF", "1"],
                ["Bemérési jegyzőkönyv", "PDF", "1"], ["Műszaki leírás", "PDF", "1"], ["Koordinátajegyzék", "PDF", "1"],
                ["Vektoros digitális állomány", "DWG", "1"]], [5200, 2000, 2000], fejlec=True) +
        _p("") + _p("Kelt: {{kelt_hely}}, {{kelt}}") +
        _alairas("{{bemero}}", "Földmérő ig. sz.: {{igazolvany}} · bemérő") +
        _alairas("{{minosegtanusito}}", "Kamarai szám: {{kamarai_szam}} · minőségtanúsító")),
    "koordináta_jegyzék": lambda: (
        _p("MSZ: {{munkaszam}}", meret=9, igazit="right") + _p("{{projekt}}", True, 12, "center") +
        _p("Koordinátajegyzék", True, 14, "center", 200) +
        _tabla([["Pontszám", "Y", "X", "M", "Jelleg"], ["1", "0,00", "0,00", "0,000", "Nyomvonal töréspont"]],
               [1300, 1900, 1900, 1400, 2700], fejlec=True) +
        _p("") + _p("{{kelt}}", meret=9) + _p("Készítette: {{ceg_fejlec}}", meret=9)),
}


def alap_docx(nev, cel):
    """Semleges alapsablon (docx) előállítása – minimális, szabványos OOXML, A4, Arial."""
    torzs = ALAP_TARTALOM[nev]()
    doc = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:document {_NS}><w:body>{torzs}'
           '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1134" w:right="1134" w:bottom="1134" '
           'w:left="1418" w:header="708" w:footer="708" w:gutter="0"/></w:sectPr></w:body></w:document>')
    tipusok = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
               '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
               '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
               '<Default Extension="xml" ContentType="application/xml"/>'
               '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.'
               'wordprocessingml.document.main+xml"/></Types>')
    rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/'
            'officeDocument" Target="word/document.xml"/></Relationships>')
    Path(cel).parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(cel, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", tipusok)
        z.writestr("_rels/.rels", rels)
        z.writestr("word/document.xml", doc)
    return cel


# ================================================================== rajzsablon (DXF)
# a bemérési rajz blokkjai: név, leírás, attribútumok
BLOKKOK = [
    ("1106", "Számozott pont (pontszám, magasság)", ("V1", "V2")),
    ("0102", "Alépítmény-megírás (db, típus, átmérő, hossz)", ("V1", "V2", "V3", "V4")),
    ("0601", "Védőcső-megírás (típus, átmérő, hossz, megjegyzés)", ("V1", "V2", "V3", "V4")),
    ("PSZ_INFO", "Mért pont adatai", ("PONTSZÁM", "PONTKÓD", "MAGASSÁG")),
    ("TelefonSzekrenyEgyes", "Szekrény (N1)", ()), ("TelefonSzekrenyKettes", "Szekrény (N2)", ()),
    ("TelefonMarker", "Marker", ()), ("AknaNegyszogletes", "Akna (szögletes)", ()), ("AknaKerek", "Akna (kerek)", ()),
    ("Éjel", "Északjel", ()),
]
RETEGEK = (("ALEP_CSO", 110), ("ALEP_MEGIRAS", 111), ("ALEP_MEGSZAKITO", 50), ("NUM_PONT", 1), ("VEDELEM", 1),
           ("VEDELEM_MEGIRAS", 1), ("OSZLOP", 7), ("PAPÍRTÉR", 70), ("Terv_leág", 4), ("PSZ_INFO", 2))


def _blokk_rajzol(doc, nev):
    """Semleges jelkulcs (1 egység = 1 mm a papíron); a program saját rajzai."""
    b = doc.blocks.new(nev)
    at = {"layer": "0", "style": "Arial"}

    def attr(tag, x, y, h=1.8):
        b.add_attdef(tag, (x, y), dxfattribs=dict(at, height=h))
    if nev == "1106":
        b.add_circle((0, 0), 0.5)
        attr("V1", 1.0, 0.4)
        attr("V2", 1.0, -1.8, 1.4)
    elif nev in ("0102", "0601"):
        for i, t in enumerate(("V1", "V2", "V3", "V4")):
            attr(t, i * 4.5, 0)
    elif nev == "PSZ_INFO":
        b.add_point((0, 0))
        for i, t in enumerate(("PONTSZÁM", "PONTKÓD", "MAGASSÁG")):
            attr(t, 0.8, 0.8 - i * 2.0, 1.5)
    elif nev == "TelefonSzekrenyEgyes":
        b.add_lwpolyline([(-1.5, -1), (1.5, -1), (1.5, 1), (-1.5, 1)], close=True)
        b.add_line((-1.5, -1), (1.5, 1))
    elif nev == "TelefonSzekrenyKettes":
        b.add_lwpolyline([(-2.5, -1), (2.5, -1), (2.5, 1), (-2.5, 1)], close=True)
        b.add_line((0, -1), (0, 1))
        b.add_line((-2.5, -1), (0, 1))
        b.add_line((0, -1), (2.5, 1))
    elif nev == "TelefonMarker":
        b.add_lwpolyline([(0, 1.2), (1.2, 0), (0, -1.2), (-1.2, 0)], close=True)
    elif nev == "AknaNegyszogletes":
        b.add_lwpolyline([(-1.5, -1.5), (1.5, -1.5), (1.5, 1.5), (-1.5, 1.5)], close=True)
        b.add_line((-1.5, -1.5), (1.5, 1.5))
        b.add_line((-1.5, 1.5), (1.5, -1.5))
    elif nev == "AknaKerek":
        b.add_circle((0, 0), 1.5)
        b.add_line((-1.06, -1.06), (1.06, 1.06))
        b.add_line((-1.06, 1.06), (1.06, -1.06))
    elif nev == "Éjel":
        b.add_lwpolyline([(0, 12), (-3, 0), (0, 3), (3, 0)], close=True)
        b.add_text("É", height=4, dxfattribs=at).set_placement((0, 14), align=_kozep())
    return b


def _kozep():
    from ezdxf.enums import TextEntityAlignment
    return TextEntityAlignment.BOTTOM_CENTER


def _alap_elemek(doc):
    if "Arial" not in doc.styles:
        doc.styles.add("Arial", font="arial.ttf")
    for nev, szin in RETEGEK:
        if nev not in doc.layers:
            doc.layers.add(nev, color=szin)
    potolt = []
    for nev, _, _ in BLOKKOK:
        if nev not in doc.blocks:
            _blokk_rajzol(doc, nev)
            potolt.append(nev)
    if not any(n.upper() == "VEDOCSO" for n, _ in doc.mline_styles):
        try:
            ml = doc.mline_styles.new("VEDOCSO")
            ml.elements.append(0.15, 1)
            ml.elements.append(-0.15, 1)
        except Exception:
            pass
    if not any(l.name != "Model" for l in doc.layouts):
        doc.layouts.new("Nyv")
    return potolt


def alap_dxf(cel):
    """Semleges rajzsablon: rétegek, Arial stílus, a bemérési rajz blokkjai saját jelkulccsal, papírtér."""
    import ezdxf
    doc = ezdxf.new("R2010", setup=True)
    _alap_elemek(doc)
    Path(cel).parent.mkdir(parents=True, exist_ok=True)
    dxf_semleges(doc)
    doc.saveas(cel)
    return cel


def dxf_sablonna(forras, cel):
    """Saját rajzból sablon: a rajzi tartalom törlődik (a papírtér fő nézetablaka marad), a rétegek, stílusok,
    blokkok, vonaltípusok és elrendezések megmaradnak; a hiányzó bemérési blokkok pótlódnak.
    Vissza: {'torolt': n, 'sajat_blokk': [...], 'potolt': [...]}"""
    import ezdxf
    doc = ezdxf.readfile(forras)
    msp = doc.modelspace()
    n = len(msp)
    msp.delete_all_entities()
    for lay in doc.layouts:
        if lay.name == "Model":
            continue
        for e in list(lay):
            if e.dxftype() == "VIEWPORT" and e.dxf.get("status", 0) == 1:
                continue
            lay.delete_entity(e)
    meglevo = [nev for nev, _, _ in BLOKKOK if nev in doc.blocks]
    potolt = _alap_elemek(doc)
    doc.audit()
    Path(cel).parent.mkdir(parents=True, exist_ok=True)
    dxf_semleges(doc)
    doc.saveas(cel)
    return {"torolt": n, "sajat_blokk": meglevo, "potolt": potolt}


def dxf_blokkok(ut):
    """Egy rajzsablon bemérési blokkjai: [(név, leírás, van-e, hiányzó attribútumok)]."""
    import ezdxf
    doc = ezdxf.readfile(ut)
    ki = []
    for nev, leiras, attrs in BLOKKOK:
        if nev not in doc.blocks:
            ki.append((nev, leiras, False, list(attrs)))
            continue
        tagok = {e.dxf.tag for e in doc.blocks[nev] if e.dxftype() == "ATTDEF"}
        ki.append((nev, leiras, True, [a for a in attrs if a not in tagok]))
    return ki


# ================================================================== követelmények
# Mit vár el a program az egyes sablonoktól: formátum, kötelező és ajánlott mezők, különleges elemek.
KOVETELMENYEK = {
    "Bemérési_jegyzőkönyv": {
        "cel": "A bemérés jegyzőkönyve (a bemérési dokumentáció része).",
        "formatum": "Word-irat (.docx, Word 2007 vagy újabb). A régi .doc formátumot előbb mentsd .docx-ként.",
        "kotelezo": ["projekt", "munkaszam", "kelt"],
        "ajanlott": ["hely", "hossz", "bemero", "igazolvany", "ceg", "ceg_cim", "beruhazo"],
        "megjegyzes": ["Az aláírás- és bélyegzőképek a sablonban maradnak (saját sablonnál a sajátjaid)."],
    },
    "Bemérési_nyilatkozat": {
        "cel": "A bemérést végző földmérő nyilatkozata.",
        "formatum": "Word-irat (.docx).",
        "kotelezo": ["projekt", "bemero", "kelt"],
        "ajanlott": ["munkaszam", "kelt_hely", "igazolvany", "ceg_fejlec", "ceg_cim", "megrendelo", "minosegtanusito",
                     "kamarai_szam"],
        "megjegyzes": [],
    },
    "Műszaki_leírás": {
        "cel": "A munka műszaki leírása (időpontok, műszer, átadott munkarészek).",
        "formatum": "Word-irat (.docx).",
        "kotelezo": ["projekt", "munkaszam", "kelt"],
        "ajanlott": ["kezdes", "befejezes", "muszer", "muszer_gyariszam", "bemero", "ceg_fejlec", "ceg_cim", "megrendelo"],
        "megjegyzes": [],
    },
    "koordináta_jegyzék": {
        "cel": "A bemért pontok koordinátajegyzéke.",
        "formatum": "Word-irat (.docx) táblázattal.",
        "kotelezo": ["projekt", "munkaszam"],
        "ajanlott": ["kelt", "ceg_fejlec"],
        "megjegyzes": ["Kell egy táblázat, amelynek egyik sorában az első cella egy egész szám (pl. 1): ezt a sort a "
                       "program pontonként ismétli.",
                       "A sor oszlopai sorrendben: pontszám, Y, X, M (magasság), jelleg – legalább 5 cella."],
    },
    DXF: {
        "cel": "A bemérési rajz alapja (rétegek, jelkulcsok, szövegstílus, papírtér).",
        "formatum": "DXF (R2000 vagy újabb). DWG-t előbb a CAD-programban ments DXF-ként.",
        "kotelezo": [],
        "ajanlott": [],
        "megjegyzes": ["A rajzi tartalom törlődik; a rétegek, blokkok, stílusok, vonaltípusok és a papírtér maradnak.",
                       "A program ezeket a blokkokat használja (ha a rajzodban azonos néven megvannak, a tieid "
                       "kerülnek a rajzra, a hiányzókat pótolja): " + ", ".join(n for n, _, _ in BLOKKOK) + ".",
                       "A szöveges blokkokban ezek az attribútumok kellenek: " +
                       "; ".join(f"{n}: {', '.join(a)}" for n, _, a in BLOKKOK if a) + ".",
                       "Ajánlott egy Arial nevű szövegstílus; a lapokat (A1, 1:500) és a nézetablakokat a program "
                       "maga helyezi el a papírtéren."],
    },
}


def kovetelmeny_szoveg(nev):
    """A sablon követelményei olvasható formában (a Sablonok lapra és a mezőlistába)."""
    k = KOVETELMENYEK[nev]
    s = [k["cel"], "", "Formátum: " + k["formatum"]]
    if k["kotelezo"]:
        s.append("Kötelező mezők: " + ", ".join("{{" + m + "}}" for m in k["kotelezo"]))
    if k["ajanlott"]:
        s.append("Ajánlott mezők: " + ", ".join("{{" + m + "}}" for m in k["ajanlott"]))
    s += ["– " + m for m in k["megjegyzes"]]
    return "\n".join(s)


def ellenoriz(nev, ut):
    """A sablon ellenőrzése a követelmények szerint: [(szint, üzenet)] – szint: 'hiba' | 'figyelmeztetes' | 'ok'."""
    k = KOVETELMENYEK[nev]
    ki = []
    try:
        if nev == DXF:
            for b, _, van, hiany in dxf_blokkok(ut):
                if not van:
                    ki.append(("figyelmeztetes", f"nincs „{b}” blokk – az alapjelkulcs kerül a rajzra"))
                elif hiany:
                    ki.append(("hiba", f"a „{b}” blokkból hiányzó attribútum: {', '.join(hiany)}"))
        else:
            mezok = docx_mezok(ut)
            for m in k["kotelezo"]:
                if m not in mezok:
                    ki.append(("hiba", f"hiányzó kötelező mező: {{{{{m}}}}} ({MEZONEV.get(m, m)})"))
            for m in k["ajanlott"]:
                if m not in mezok:
                    ki.append(("figyelmeztetes", f"nincs benne: {{{{{m}}}}} ({MEZONEV.get(m, m)})"))
            ism = sorted(m for m in mezok if m not in MEZONEV)
            if ism:
                ki.append(("hiba", "ismeretlen mező: " + ", ".join("{{" + m + "}}" for m in ism)))
            if nev == "koordináta_jegyzék" and not koordinata_sorok(ut):
                ki.append(("hiba", "nincs koordinátasor (táblázatsor, amelynek első cellája egész szám)"))
    except Exception as e:
        ki.append(("hiba", f"a fájl nem olvasható: {e}"))
    return ki or [("ok", "megfelel a követelményeknek")]


# ================================================================== telepítés / alaphelyzet
def alapsablonok_keszit(mappa=None, felulir=False):
    """Az alapsablonok előállítása a program sablonmappájába (építéskor és ha hiányoznak)."""
    m = Path(mappa or alap_mappa())
    ki = []
    for nev in DOCX:
        ut = m / fajlnev(nev)
        if felulir or not ut.exists():
            alap_docx(nev, ut)
            ki.append(ut)
    ut = m / fajlnev(DXF)
    if felulir or not ut.exists():
        alap_dxf(ut)
        ki.append(ut)
    return ki


def sajat_ment(nev, forras, adatmappa):
    """Kész (már helyőrzős) saját sablon bemásolása."""
    cel = sajat_mappa(adatmappa) / fajlnev(nev)
    cel.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(forras, cel)
    return cel


def sajat_torol(nev, adatmappa):
    ut = sajat_mappa(adatmappa) / fajlnev(nev)
    if ut.exists():
        ut.unlink()
        return True
    return False
