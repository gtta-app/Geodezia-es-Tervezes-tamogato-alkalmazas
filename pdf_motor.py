# -*- coding: utf-8 -*-
# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""PDF-műveletek ingyenes, megengedő licencű könyvtárakkal:
- pypdfium2 (Apache-2.0 / BSD-3; a PDFium motor): megjelenítés, szöveg, keresés, oldalműveletek, képelemzés, raszterezés;
- pypdf (BSD-3): oldalszerkezet (sorrend, beszúrás, felosztás, vágás, méretezés, több oldal egy lapra), rétegek
  ráhelyezése, űrlapok, titkosítás, metaadatok, tömörítés, képcsere;
- Pillow (MIT-CMU): a képek átméretezése, JPEG-tömörítése;
- fontTools (MIT): a ráhelyezett szöveg betűkészletének beágyazása (magyar ékezetek).
A szerkesztő függvények bájtokat (vagy fájlutat) kapnak és az új PDF bájtjait adják vissza – a bemenetet nem írják
felül. A kimenetbe nem kerül programjelölés (/Producer, /Creator), a felhasználó saját metaadatai megmaradnak.
A program más része a PDF-et csak ezen a modulon át kezeli."""
import difflib
import io
import math
import os
import secrets
import threading
import zlib

import pypdfium2 as pdfium
import pypdfium2.raw as pdfium_c
from PIL import Image
from pypdf import PdfReader, PdfWriter


class Hiba(Exception):
    pass


class JelszoHiba(Hiba):
    """A PDF jelszóval védett (vagy a megadott jelszó hibás)."""


ZAR = threading.RLock()     # a PDFium nem szálbiztos: a háttérszálas raszterezés és a felület rajzolása ezzel vált


def megnyit(forras, jelszo=None):
    """PDF megnyitása fájlútból vagy bájtokból (a fájlt nem tartja nyitva). Jelszavas PDF-nél JelszoHiba; jelszóval a
    védelem nélküli változat nyílik meg (a jelszót nem tárolja)."""
    adat = forras if isinstance(forras, (bytes, bytearray)) else open(forras, "rb").read()
    if jelszo is not None:
        adat = jelszo_eltavolit(bytes(adat), jelszo)
    try:
        with ZAR:
            return pdfium.PdfDocument(bytes(adat))
    except pdfium.PdfiumError as e:
        if "password" in str(e).lower():
            raise JelszoHiba("A PDF jelszóval védett.") from e
        raise Hiba(f"A PDF nem olvasható: {e}") from e


def bajtok(doc):
    """A (módosított) dokumentum PDF-bájtjai."""
    b = io.BytesIO()
    with ZAR:
        doc.save(b)
    return b.getvalue()


def meret(doc, n):
    """Az oldal megjelenített mérete pontban (a PDFium ezt már az elforgatással együtt adja)."""
    p = doc[n]
    return p.get_width(), p.get_height()


def lap_meret(doc, n):
    """Az oldal mérete pontban, elforgatás nélkül (a lapméret-felismeréshez)."""
    p = doc[n]
    w, h = p.get_width(), p.get_height()
    return (h, w) if p.get_rotation() in (90, 270) else (w, h)


def kep(doc, n, nagyitas):
    """Az oldal képe: (PPM-bájtok a Tk-hoz, szélesség, magasság, koordináta-átváltó oldal → kép)."""
    with ZAR:
        p = doc[n]
        bm = p.render(scale=nagyitas, may_draw_forms=True)
        pil = bm.to_pil().convert("RGB")
        posconv = bm.get_posconv(p)
    b = io.BytesIO()
    pil.save(b, "PPM")
    return b.getvalue(), pil.width, pil.height, posconv


def kep_pil(doc, n, dpi):
    with ZAR:
        return doc[n].render(scale=dpi / 72.0, may_draw_forms=True).to_pil().convert("RGB")


def teglalap_kepen(posconv, r):
    """Az oldalkoordinátás (bal, alsó, jobb, felső) téglalap a képen (x0, y0, x1, y1) – elforgatott oldalnál is."""
    l, b, rr, t = r
    pontok = [posconv.to_bitmap(x, y) for x, y in ((l, b), (l, t), (rr, b), (rr, t))]
    xs, ys = [p[0] for p in pontok], [p[1] for p in pontok]
    return min(xs), min(ys), max(xs), max(ys)


def szoveg(doc, n):
    tp = doc[n].get_textpage()
    return tp.get_text_range().replace("\r\n", "\n").replace("\r", "\n")


def keres(doc, n, minta):
    """A minta előfordulásai az oldalon: [(téglalap oldalkoordinátában, környezet szövege)] – kis-/nagybetűtől függetlenül."""
    tp = doc[n].get_textpage()
    ki = []
    kereso = tp.search(minta, match_case=False)
    while True:
        talalat = kereso.get_next()
        if not talalat:
            break
        i, db = talalat
        dobozok = [tp.get_charbox(k) for k in range(i, i + db)]
        dobozok = [d for d in dobozok if d[2] > d[0] or d[3] > d[1]]
        if not dobozok:
            continue
        r = (min(d[0] for d in dobozok), min(d[1] for d in dobozok), max(d[2] for d in dobozok), max(d[3] for d in dobozok))
        kornyezet = tp.get_text_bounded(r[0] - 60, r[1] - 2, r[2] + 300, r[3] + 2)     # a sor folytatása is (mezőérték)
        ki.append((r, " ".join(kornyezet.split())))
    return ki


def forgat(doc, n, fok):
    p = doc[n]
    p.set_rotation((p.get_rotation() + fok) % 360)


def torol(doc, oldalak):
    for n in sorted(set(oldalak), reverse=True):
        doc.del_page(n)


_KONYVTAR_JEL = ("pdfium", "pypdf", "pypdf2", "pikepdf", "reportlab", "pymupdf", "mupdf")


def _konyvtar_jel(ertek):
    """Igaz, ha a /Producer vagy /Creator értéke egy PDF-könyvtár neve (nem a felhasználótól származik)."""
    v = str(ertek or "").strip().lower()
    return any(v.startswith(k) for k in _KONYVTAR_JEL)


def _info_semleges(w):
    """A PdfWriter dokumentum-információjából törli a könyvtárak saját /Producer, /Creator bejegyzését
    (a felhasználó saját metaadatai maradnak); ha így üres marad, az /Info is kimarad."""
    info = w._info.get_object() if getattr(w, "_info", None) is not None else None
    if info is None:
        return
    for k in ("/Producer", "/Creator"):
        if k in info and _konyvtar_jel(info[k]):
            del info[k]
    if not len(info):
        w.metadata = None


def semleges_pdf(adat):
    """A PDF-bájtok a PDF-könyvtárak által beírt programjelölés (/Producer, /Creator) nélkül."""
    w = PdfWriter(clone_from=PdfReader(io.BytesIO(bytes(adat))))
    _info_semleges(w)
    b = io.BytesIO()
    w.write(b)
    return b.getvalue()


def kinyer(doc, oldalak, ut):
    uj = pdfium.PdfDocument.new()
    uj.import_pages(doc, pages=list(oldalak))
    n = len(uj)
    adat = semleges_pdf(bajtok(uj))                  # a PDFium „Creator/Producer: PDFium” bejegyzése nélkül
    with open(ut, "wb") as g:
        g.write(adat)
    return n


def osszefuz(fajlok, ut):
    uj = pdfium.PdfDocument.new()
    for f in fajlok:
        uj.import_pages(megnyit(f))
    n = len(uj)
    adat = tomoritett(bajtok(uj))                    # az összefűzött fájl rögtön veszteségmentesen tömörítve
    with open(ut, "wb") as g:
        g.write(adat)
    return n


def ment(doc, ut):
    """A dokumentum mentése (az eredeti helyére is: előbb ideiglenes fájlba), programjelölés nélkül."""
    adat = bajtok(doc)
    try:
        adat = semleges_pdf(adat)
    except Exception:
        pass                                         # a szerkezetet a pypdf nem érti: a PDFium kimenete marad
    tmp = ut + ".tmp"
    with open(tmp, "wb") as g:
        g.write(adat)
    os.replace(tmp, ut)


def metaadat(doc):
    try:
        return {k: v for k, v in doc.get_metadata_dict(skip_empty=True).items()}
    except TypeError:
        return {k: v for k, v in doc.get_metadata_dict().items() if v}


def van_kep(doc, n):
    try:
        return any(True for _ in doc[n].get_objects(filter=(pdfium_c.FPDF_PAGEOBJ_IMAGE,)))
    except Exception:
        return False


def oldal_markdown(doc, n):
    """Az oldal szövege Markdownként a karakterek betűmérete és helyzete alapján: címsorok (a törzsszövegnél nagyobb
    betű), bekezdések (nagyobb függőleges hézag), felsorolás. Táblázatot nem ismer fel."""
    tp = doc[n].get_textpage()
    db = tp.count_chars()
    sorok, akt = [], []
    for i in range(db):
        kod = pdfium_c.FPDFText_GetUnicode(tp.raw, i)
        ch = chr(kod) if kod else ""
        if ch in ("\r", "\n", ""):
            if ch == "\n" and akt:
                sorok.append(akt)
                akt = []
            continue
        meret_ = pdfium_c.FPDFText_GetFontSize(tp.raw, i)
        try:
            l, b, r, t = tp.get_charbox(i)
        except Exception:
            l = b = r = t = 0.0
        akt.append((ch, meret_, b, t))
    if akt:
        sorok.append(akt)
    adat = []
    for s in sorok:
        szoveg = "".join(c[0] for c in s).strip()
        if not szoveg:
            continue
        meretek = sorted(c[1] for c in s if not c[0].isspace()) or [0]
        also = [c[2] for c in s if not c[0].isspace()] or [0]
        felso = [c[3] for c in s if not c[0].isspace()] or [0]
        adat.append({"t": szoveg, "m": meretek[len(meretek) // 2], "also": min(also), "felso": max(felso)})
    if not adat:
        return ""
    sulyozott = sorted(x["m"] for x in adat for _ in range(max(1, len(x["t"]) // 10)))
    torzs = sulyozott[len(sulyozott) // 2] or 1
    ki, elozo = [], None
    for x in adat:
        cim = "# " if x["m"] >= torzs * 1.5 else "## " if x["m"] >= torzs * 1.2 else ""
        lista = not cim and x["t"][:1] in "•▪●◦-–*" and len(x["t"]) > 1
        magas = max(x["felso"] - x["also"], torzs)
        uj_bek = elozo is None or cim or lista or elozo["cim"] or (elozo["also"] - x["felso"]) > 0.8 * magas
        if cim:
            ki.append("")
            ki.append(cim + x["t"])
            ki.append("")
        elif lista:
            ki.append("- " + x["t"][1:].strip())
        elif uj_bek or not ki:
            if ki and ki[-1] != "":
                ki.append("")
            ki.append(x["t"])
        else:
            ki[-1] = ki[-1].rstrip("-") + ("" if ki[-1].endswith("-") else " ") + x["t"]
        x["cim"] = bool(cim)
        elozo = x
    return "\n".join(ki).strip()


# ------------------------------------------------------------------ képek és tömörítés
def kep_elemzes(forras):
    """A raszterképek: {(oldal, sorszám): {"dpi", "px": (szél, mag), "jpeg": bool, "oldal"}}; a dpi a lapon elfoglalt
    méretből (a legnagyobb hatásos felbontás)."""
    doc = forras if isinstance(forras, pdfium.PdfDocument) else megnyit(forras)
    ki = {}
    for n in range(len(doc)):
        p = doc[n]
        try:
            objektumok = list(p.get_objects(filter=(pdfium_c.FPDF_PAGEOBJ_IMAGE,)))
        except Exception:
            continue
        for i, o in enumerate(objektumok):
            try:
                w, h = o.get_px_size()
                l, b, r, t = o.get_bounds()
                szuro = [str(x) for x in (o.get_filters() or [])]
            except Exception:
                continue
            dpi = max(w, h) / (max(abs(r - l), abs(t - b), 1e-3) / 72)     # a hosszabb oldal szerint (forgatásbiztos)
            ki[(n, i)] = {"oldal": n, "px": (w, h), "dpi": dpi,
                          "jpeg": any("DCT" in s or "JPX" in s for s in szuro)}
    return ki


def _feher_alapra(kep):
    if kep.mode in ("RGBA", "LA", "PA") or (kep.mode == "P" and "transparency" in kep.info):
        alap = Image.new("RGB", kep.size, (255, 255, 255))
        k = kep.convert("RGBA")
        alap.paste(k, mask=k.split()[-1])
        return alap
    if kep.mode not in ("RGB", "L"):
        return kep.convert("RGB")
    return kep


def _kepek_flate(w, oldal):
    """A tömörítetlen (szűrő nélküli) kép-adatfolyamok veszteségmentes Flate-tömörítése."""
    from pypdf.generic import NameObject
    try:
        xo = oldal["/Resources"].get_object().get("/XObject")
    except Exception:
        return
    if not xo:
        return
    xo = xo.get_object()
    for nev in list(xo.keys()):
        ref = xo[nev]
        try:
            o = ref.get_object()
            if o.get("/Subtype") != "/Image" or "/Filter" in o:
                continue
            uj = o.flate_encode(level=9)
            if len(uj.get_data() if hasattr(uj, "get_data") else b"") and hasattr(ref, "idnum"):
                w._objects[ref.idnum - 1] = uj
                uj.indirect_reference = ref
            else:
                xo[NameObject(nev)] = w._add_object(uj)
        except Exception:
            continue


def tomoritett(forras, lepcso=None):
    """A PDF tömörített változata bájtokban.
    lepcso=None: veszteségmentes – a tartalomfolyamok tömörítése, az ismétlődő és a nem használt objektumok törlése.
    (dpi, minőség): ezen felül a dpi fölötti képek erre csökkennek, és JPEG-ként a megadott minőséggel tömörülnek
    (a fekete-fehér, 1 bites szkennelt képek kimaradnak – JPEG-ként nagyobbak és elmosódnának)."""
    adat = forras if isinstance(forras, (bytes, bytearray)) else open(forras, "rb").read()
    w = PdfWriter(clone_from=PdfReader(io.BytesIO(adat)))
    _info_semleges(w)
    if lepcso:
        cel_dpi, minoseg = lepcso
        info = kep_elemzes(bytes(adat))
        oldalon = {}
        for (n, _), e in info.items():
            oldalon.setdefault((n, e["px"]), e["dpi"])
        for n, oldal in enumerate(w.pages):
            try:
                kepek = list(oldal.images)
            except Exception:
                continue
            for k in kepek:
                try:
                    pil = k.image
                    if pil is None or pil.mode == "1":
                        continue
                    dpi = oldalon.get((n, pil.size)) or oldalon.get((n, pil.size[::-1]))
                    if dpi and dpi > cel_dpi * 1.1:
                        f = cel_dpi / dpi
                        pil = pil.resize((max(1, round(pil.width * f)), max(1, round(pil.height * f))), Image.LANCZOS)
                    k.replace(_feher_alapra(pil), quality=int(minoseg))
                except Exception:
                    continue                     # a nem cserélhető (pl. beágyazott, maszkos) kép marad
    for oldal in w.pages:
        try:
            oldal.compress_content_streams(level=9)
        except Exception:
            pass
        _kepek_flate(w, oldal)
    try:
        w.compress_identical_objects(remove_duplicates=True, remove_unreferenced=True)
    except TypeError:
        w.compress_identical_objects(remove_identicals=True, remove_orphans=True)
    b = io.BytesIO()
    w.write(b)
    return b.getvalue()


def uj_szoveges_pdf(ut, sorok, meret_pt=(595, 842)):
    """Egyszerű, szöveges PDF (a tesztekhez és az önteszthez): soronként Helvetica 14 pt, a lap tetejétől."""
    tartalom = "BT /F1 14 Tf 72 {} Td 18 TL ".format(meret_pt[1] - 72) + " ".join(
        "({}) Tj T*".format(s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")) for s in sorok) + " ET"
    obj = ["<< /Type /Catalog /Pages 2 0 R >>",
           "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
           f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {meret_pt[0]} {meret_pt[1]}] /Contents 4 0 R "
           "/Resources << /Font << /F1 5 0 R >> >> >>",
           f"<< /Length {len(tartalom)} >>\nstream\n{tartalom}\nendstream",
           "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>"]
    b = io.BytesIO()
    b.write(b"%PDF-1.4\n")
    hely = []
    for i, o in enumerate(obj, 1):
        hely.append(b.tell())
        b.write(f"{i} 0 obj\n{o}\nendobj\n".encode("latin-1"))
    xref = b.tell()
    b.write(f"xref\n0 {len(obj) + 1}\n0000000000 65535 f \n".encode())
    for h in hely:
        b.write(f"{h:010d} 00000 n \n".encode())
    b.write(f"trailer\n<< /Size {len(obj) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode())
    with open(ut, "wb") as g:
        g.write(b.getvalue())


# ================================================================== szerkesztés (pypdf)
PT = 72 / 25.4                                       # 1 mm pontban
LAPMERETEK = {"A5": (148, 210), "A4": (210, 297), "A3": (297, 420), "A2": (420, 594), "A1": (594, 841),
              "A0": (841, 1189), "Letter": (215.9, 279.4)}


def _adat(forras):
    if isinstance(forras, (bytes, bytearray)):
        return bytes(forras)
    if isinstance(forras, pdfium.PdfDocument):
        return bajtok(forras)
    with open(forras, "rb") as f:
        return f.read()


def _olvaso(forras, jelszo=None):
    _aes_beallit()
    try:
        r = PdfReader(io.BytesIO(_adat(forras)), strict=False)
    except Exception as e:
        raise Hiba(f"A PDF nem olvasható: {e}") from e
    if r.is_encrypted:
        try:
            jo = r.decrypt(jelszo or "")                # üres megnyitó jelszó: csak jogkorlátozott fájl
        except Exception as e:
            raise Hiba(f"A védelem nem oldható fel: {e}") from e
        if not jo:
            raise JelszoHiba("Hibás jelszó." if jelszo else "A PDF jelszóval védett.")
    return r


def _iro(forras, jelszo=None):
    return PdfWriter(clone_from=_olvaso(forras, jelszo))


def _uj_iro(r):
    """Üres író az olvasó metaadataival (a felhasználóéival)."""
    w = PdfWriter()
    try:
        if r.metadata:
            w.add_metadata({k: v for k, v in r.metadata.items()})
    except Exception:
        pass
    return w


def _kiir(w):
    """Az író bájtjai programjelölés nélkül."""
    _info_semleges(w)
    b = io.BytesIO()
    w.write(b)
    return b.getvalue()


def oldalszam(forras):
    return len(_olvaso(forras).pages)


def _ellenoriz(oldalak, n):
    l = [int(i) for i in oldalak]
    for i in l:
        if not 0 <= i < n:
            raise Hiba(f"Nincs ilyen oldal: {i + 1} (1–{n}).")
    return l


def _mind(oldalak, n):
    return _ellenoriz(range(n) if oldalak is None else oldalak, n)


# ------------------------------------------------------------------ oldalak
def atrendez(forras, sorrend):
    """Az oldalak új sorrendje (0-tól számozott indexek; ismétlés = másolat, kihagyás = törlés)."""
    r = _olvaso(forras)
    sorrend = _ellenoriz(sorrend, len(r.pages))
    if not sorrend:
        raise Hiba("Legalább egy oldal maradjon.")
    w = _uj_iro(r)
    w.append(r, pages=sorrend)
    return _kiir(w)


def mozgat(forras, oldalak, hova):
    """A kijelölt oldalak áthelyezése a „hova” (0-tól, a régi számozás szerinti) oldal elé; hova = oldalszám: a végére."""
    n = oldalszam(forras)
    oldalak = sorted(set(_ellenoriz(oldalak, n)))
    hova = max(0, min(int(hova), n))
    maradek = [i for i in range(n) if i not in oldalak]
    elotte = len([i for i in maradek if i < hova])
    return atrendez(forras, maradek[:elotte] + oldalak + maradek[elotte:])


def megfordit(forras):
    return atrendez(forras, list(range(oldalszam(forras)))[::-1])


def duplikal(forras, oldalak):
    """A kijelölt oldalak másolata közvetlenül az eredeti után."""
    n = oldalszam(forras)
    kij = set(_ellenoriz(oldalak, n))
    return atrendez(forras, [j for i in range(n) for j in ((i, i) if i in kij else (i,))])


def ures_oldal(forras, hely, meret_pt=None):
    """Üres oldal beszúrása a „hely” (0-tól) elé; mérete a szomszédos oldalé, ha nincs megadva."""
    w = _iro(forras)
    n = len(w.pages)
    hely = max(0, min(int(hely), n))
    if meret_pt is None:
        (dw, dh), _ = _lap_geometria(w.pages[min(hely, n - 1)])
        meret_pt = (dw, dh)
    w.insert_blank_page(meret_pt[0], meret_pt[1], hely)
    return _kiir(w)


def beszur(forras, masik, hely, oldalak=None, jelszo=None):
    """Egy másik PDF oldalainak (alapból mindnek) beszúrása a „hely” (0-tól) elé."""
    r = _olvaso(forras)
    r2 = _olvaso(masik, jelszo)
    n = len(r.pages)
    hely = max(0, min(int(hely), n))
    uj = _mind(oldalak, len(r2.pages))
    w = _uj_iro(r)
    if hely:
        w.append(r, pages=list(range(hely)))
    w.append(r2, pages=uj, import_outline=False)
    if hely < n:
        w.append(r, pages=list(range(hely, n)))
    return _kiir(w)


def csoportok_n(n_oldal, n):
    """Felosztás n oldalanként: [[0..n-1], [n..2n-1], …]."""
    n = max(1, int(n))
    return [list(range(i, min(i + n, n_oldal))) for i in range(0, n_oldal, n)]


def feloszt(forras, mappa, csoportok, alapnev="resz"):
    """A PDF felosztása: minden csoport (0-tól számozott oldalak listája) külön fájlba. Vissza: a fájlok útjai."""
    r = _olvaso(forras)
    os.makedirs(mappa, exist_ok=True)
    ki = []
    for k, cs in enumerate(csoportok, 1):
        cs = _ellenoriz(cs, len(r.pages))
        if not cs:
            continue
        w = _uj_iro(r)
        w.append(r, pages=cs, import_outline=False)
        ut = os.path.join(mappa, f"{alapnev}_{k:03d}.pdf")
        with open(ut, "wb") as g:
            g.write(_kiir(w))
        ki.append(ut)
    return ki


def _forgatas(p):
    try:
        return int(p.rotation) % 360
    except Exception:
        return 0


def _lap_geometria(p):
    """(megjelenő szélesség, magasság pontban) és a mátrix, amely a megjelenő (forgatott) oldal koordinátáit – origó a
    bal alsó sarok – az oldal saját koordinátáiba viszi."""
    cb = p.cropbox
    x0, y0, x1, y1 = float(cb.left), float(cb.bottom), float(cb.right), float(cb.top)
    w, h = x1 - x0, y1 - y0
    rot = _forgatas(p)
    m = {0: (1, 0, 0, 1, x0, y0), 90: (0, 1, -1, 0, x1, y0), 180: (-1, 0, 0, -1, x1, y1),
         270: (0, -1, 1, 0, x0, y1)}.get(rot, (1, 0, 0, 1, x0, y0))
    return ((h, w) if rot in (90, 270) else (w, h)), m


def _inverz(m):
    a, b, c, d, e, f = m
    det = a * d - b * c
    ia, ib, ic, id_ = d / det, -b / det, -c / det, a / det
    return (ia, ib, ic, id_, -(e * ia + f * ic), -(e * ib + f * id_))


def _mm_margok_oldalra(rot, bal, fent, jobb, lent):
    """A megjelenő oldalon megadott margók (mm) az oldal saját irányaiban: (bal, alsó, jobb, felső) pontban."""
    l, t, r, b = (v * PT for v in (bal, fent, jobb, lent))
    return {0: (l, b, r, t), 90: (t, l, b, r), 180: (r, t, l, b), 270: (b, r, t, l)}.get(rot, (l, b, r, t))


def _dobozok_torol(p):
    from pypdf.generic import NameObject
    for k in ("/TrimBox", "/BleedBox", "/ArtBox"):
        if k in p:
            del p[NameObject(k)]


def vag(forras, oldalak, bal=0, fent=0, jobb=0, lent=0):
    """Az oldalak körbevágása: a megjelenő oldal széleitől mért margók (mm) levágása (média- és vágódoboz)."""
    from pypdf.generic import RectangleObject
    w = _iro(forras)
    for i in _ellenoriz(oldalak, len(w.pages)):
        p = w.pages[i]
        cb = p.cropbox
        l, b, r, t = _mm_margok_oldalra(_forgatas(p), bal, fent, jobb, lent)
        uj = [float(cb.left) + l, float(cb.bottom) + b, float(cb.right) - r, float(cb.top) - t]
        if uj[2] - uj[0] < 10 or uj[3] - uj[1] < 10:
            raise Hiba(f"A {i + 1}. oldalból a margók levágása után nem maradna semmi.")
        p.mediabox = RectangleObject(uj)
        p.cropbox = RectangleObject(uj)
        _dobozok_torol(p)
    return _kiir(w)


def atmeretez(forras, oldalak, cel_mm=(210, 297)):
    """Az oldalak átméretezése a megadott lapméretre (mm; az oldal tájolása marad): a tartalom arányosan,
    középre illesztve nagyítódik / kicsinyül."""
    from pypdf import Transformation
    from pypdf.generic import ArrayObject, FloatObject, NameObject, RectangleObject
    w = _iro(forras)
    a, b = sorted(float(v) for v in cel_mm)
    for i in _ellenoriz(oldalak, len(w.pages)):
        p = w.pages[i]
        cb = p.cropbox
        x0, y0, W, H = float(cb.left), float(cb.bottom), float(cb.width), float(cb.height)
        tw, th = (b * PT, a * PT) if W > H else (a * PT, b * PT)
        s = min(tw / W, th / H)
        t = Transformation().translate(-x0, -y0).scale(s, s).translate((tw - W * s) / 2, (th - H * s) / 2)
        p.add_transformation(t)
        for an in (p.get("/Annots") or []):
            try:
                an = an.get_object()
                rr = [float(v) for v in an["/Rect"]]
                (ax, ay), (bx, by) = t.apply_on((rr[0], rr[1])), t.apply_on((rr[2], rr[3]))
                an[NameObject("/Rect")] = ArrayObject([FloatObject(v) for v in (ax, ay, bx, by)])
            except Exception:
                continue
        p.mediabox = RectangleObject([0, 0, tw, th])
        p.cropbox = RectangleObject([0, 0, tw, th])
        _dobozok_torol(p)
    return _kiir(w)


def tobb_oldal_egy_lapra(forras, n=2, lap_mm=(210, 297), margo_mm=5):
    """2 vagy 4 oldal egy lapra (balról jobbra, fentről le). 2 oldalnál a lap fekvő, az oldalak egymás mellett
    (fekvő oldalaknál álló lap, egymás alatt); 4 oldalnál 2×2-es rács."""
    from pypdf import Transformation
    r = _olvaso(forras)
    n = int(n)
    if n not in (2, 4):
        raise Hiba("Csak 2 vagy 4 oldal kerülhet egy lapra.")
    (dw0, dh0), _ = _lap_geometria(r.pages[0])
    a, b = sorted(lap_mm)
    fekvo = dw0 > dh0
    if n == 2:
        oszl, sor = (1, 2) if fekvo else (2, 1)
        lw, lh = (a, b) if fekvo else (b, a)
    else:
        oszl, sor = 2, 2
        lw, lh = (b, a) if fekvo else (a, b)
    lw, lh, m = lw * PT, lh * PT, margo_mm * PT
    cw, ch = (lw - m * (oszl + 1)) / oszl, (lh - m * (sor + 1)) / sor
    w = _uj_iro(r)
    for k in range(0, len(r.pages), n):
        lap = w.add_blank_page(lw, lh)
        for j in range(min(n, len(r.pages) - k)):
            p = r.pages[k + j]
            (dw, dh), mtx = _lap_geometria(p)
            s = min(cw / dw, ch / dh)
            ox = m + (j % oszl) * (cw + m) + (cw - dw * s) / 2
            oy = lh - (j // oszl + 1) * (ch + m) + (ch - dh * s) / 2
            lap.merge_transformed_page(p, Transformation(_inverz(mtx)).scale(s, s).translate(ox, oy))
    return _kiir(w)


# ------------------------------------------------------------------ saját réteg-író (szöveg, téglalap, kép)
class _Iro:
    """Kis PDF-író a ráhelyezett rétegekhez és a képekből készülő oldalakhoz: szöveg beágyazott TrueType-betűvel
    (magyar ékezetek), kitöltött téglalap, kép (alfacsatornával), áttetszőség. Mértékegység: pont, origó bal alul."""

    def __init__(self):
        self.lapok, self._betu, self._kepek, self._gs = [], None, [], {}

    def lap(self, w, h):
        l = {"w": w, "h": h, "ops": [], "betu": False, "kep": set(), "gs": set()}
        self.lapok.append(l)
        return l

    def betu(self):
        if self._betu is None:
            from eing import pdf_iro
            ut = next((u for u in pdf_iro.BETUK[False] if os.path.exists(u)), None)
            if ut is None:
                raise Hiba("Nem található TrueType betűkészlet a gépen.")
            self._betu = pdf_iro._Betu(ut)
        return self._betu

    def szelesseg(self, s, meret):
        return self.betu().szelesseg(s, meret) * PT          # a betűosztály mm-ben számol

    def _gs_be(self, l, alfa):
        if alfa >= 0.999:
            return ""
        nev = self._gs.setdefault(round(max(0.0, alfa), 3), f"G{len(self._gs)}")
        l["gs"].add(nev)
        return f"/{nev} gs "

    def szoveg(self, l, x, y, s, meret, szin=(0, 0, 0), alfa=1.0, forgas=0.0):
        if not s:
            return
        b = self.betu()
        l["betu"] = True
        c, si = math.cos(math.radians(forgas)), math.sin(math.radians(forgas))
        r, g, bl = szin
        l["ops"].append(f"q {self._gs_be(l, alfa)}BT {r:.3f} {g:.3f} {bl:.3f} rg /F1 {meret:.2f} Tf {c:.5f} {si:.5f} "
                        f"{-si:.5f} {c:.5f} {x:.2f} {y:.2f} Tm <{b.kodol(s)}> Tj ET Q")

    def teglalap(self, l, x, y, w, h, szin=(0, 0, 0), alfa=1.0):
        r, g, b = szin
        l["ops"].append(f"q {self._gs_be(l, alfa)}{r:.3f} {g:.3f} {b:.3f} rg {x:.2f} {y:.2f} {w:.2f} {h:.2f} re f Q")

    def kep(self, l, kep, x, y, w, h, alfa=1.0, jpeg=None, minoseg=None):
        """kep: PIL-kép; jpeg: az eredeti JPEG-bájtok (változatlanul kerülnek be); minoseg: JPEG-be tömörítés."""
        idx = self._kep_be(kep, jpeg, minoseg)
        l["kep"].add(idx)
        l["ops"].append(f"q {self._gs_be(l, alfa)}{w:.4f} 0 0 {h:.4f} {x:.4f} {y:.4f} cm /I{idx} Do Q")

    def _kep_be(self, kep, jpeg=None, minoseg=None):
        smask = None
        if jpeg is not None and kep.mode in ("RGB", "L"):
            adat, szuro, mod, bpc = jpeg, "/DCTDecode", kep.mode, 8
        else:
            if kep.mode in ("RGBA", "LA", "PA") or (kep.mode == "P" and "transparency" in kep.info):
                k = kep.convert("RGBA")
                alfa = k.split()[-1]
                if alfa.getextrema() != (255, 255):
                    smask = len(self._kepek)
                    self._kepek.append((f"/Width {k.width} /Height {k.height} /ColorSpace /DeviceGray "
                                        "/BitsPerComponent 8 /Filter /FlateDecode", zlib.compress(alfa.tobytes(), 9), None))
                kep = k.convert("RGB")
            elif kep.mode == "1" and not minoseg:
                pass
            elif kep.mode not in ("RGB", "L"):
                kep = kep.convert("L" if kep.mode in ("1", "I;16", "I", "F") else "RGB")
            mod, bpc = kep.mode, 8
            if mod == "1":
                adat, szuro, mod, bpc = zlib.compress(kep.tobytes(), 9), "/FlateDecode", "L", 1
            elif minoseg:
                b = io.BytesIO()
                kep.save(b, "JPEG", quality=int(minoseg), optimize=True)
                adat, szuro = b.getvalue(), "/DCTDecode"
            else:
                adat, szuro = zlib.compress(kep.tobytes(), 6), "/FlateDecode"
        cs = "/DeviceGray" if mod == "L" else "/DeviceRGB"
        self._kepek.append((f"/Width {kep.width} /Height {kep.height} /ColorSpace {cs} /BitsPerComponent {bpc} "
                            f"/Filter {szuro}", adat, smask))
        return len(self._kepek) - 1

    def bajtok(self):
        obj = []

        def add(o):
            obj.append(o)
            return len(obj)
        kat, lapok_id = add(None), add(None)
        betu_id = None
        if any(l["betu"] for l in self.lapok):
            from eing import pdf_iro
            b = self.betu()
            nyers = b.reszhalmaz()
            fajl = zlib.compress(nyers)
            ff = add((f"<< /Length {len(fajl)} /Filter /FlateDecode /Length1 {len(nyers)} >>", fajl))
            sk = 1000 / b.upm
            leiro = add(f"<< /Type /FontDescriptor /FontName /SansRegular /Flags 32 /FontBBox [-600 -300 2000 1100] "
                        f"/ItalicAngle 0 /Ascent {int(b.asc * sk)} /Descent {int(b.desc * sk)} /CapHeight {int(b.cap * sk)} "
                        f"/StemV 80 /FontFile2 {ff} 0 R >>")
            wl = " ".join(f"{g} [{int(b.hmtx[b.gonev[g]][0] * sk)}]" for g in sorted(b.hasznalt))
            cid = add(f"<< /Type /Font /Subtype /CIDFontType2 /BaseFont /SansRegular /CIDSystemInfo << /Registry (Adobe) "
                      f"/Ordering (Identity) /Supplement 0 >> /FontDescriptor {leiro} 0 R /W [{wl}] /CIDToGIDMap /Identity >>")
            cmap = pdf_iro._tounicode(b.hasznalt).encode("ascii")
            tu = add((f"<< /Length {len(cmap)} >>", cmap))
            betu_id = add(f"<< /Type /Font /Subtype /Type0 /BaseFont /SansRegular /Encoding /Identity-H "
                          f"/DescendantFonts [{cid} 0 R] /ToUnicode {tu} 0 R >>")
        gs_id = {nev: add(f"<< /Type /ExtGState /ca {a:.3f} /CA {a:.3f} >>") for a, nev in self._gs.items()}
        kep_id = {}
        for i, (szotar, adat, smask) in enumerate(self._kepek):
            sm = f" /SMask {kep_id[smask]} 0 R" if smask is not None else ""
            kep_id[i] = add((f"<< /Type /XObject /Subtype /Image {szotar}{sm} /Length {len(adat)} >>", adat))
        lap_ids = []
        for l in self.lapok:
            tart = zlib.compress("\n".join(l["ops"]).encode("latin-1"))
            c = add((f"<< /Length {len(tart)} /Filter /FlateDecode >>", tart))
            er = []
            if l["betu"]:
                er.append(f"/Font << /F1 {betu_id} 0 R >>")
            if l["gs"]:
                er.append("/ExtGState << " + " ".join(f"/{n} {gs_id[n]} 0 R" for n in sorted(l["gs"])) + " >>")
            if l["kep"]:
                er.append("/XObject << " + " ".join(f"/I{i} {kep_id[i]} 0 R" for i in sorted(l["kep"])) + " >>")
            lap_ids.append(add(f"<< /Type /Page /Parent {lapok_id} 0 R /MediaBox [0 0 {l['w']:.3f} {l['h']:.3f}] "
                               f"/Contents {c} 0 R /Resources << {' '.join(er)} >> >>"))
        obj[kat - 1] = f"<< /Type /Catalog /Pages {lapok_id} 0 R >>"
        obj[lapok_id - 1] = f"<< /Type /Pages /Kids [{' '.join(f'{i} 0 R' for i in lap_ids)}] /Count {len(lap_ids)} >>"
        b = io.BytesIO()
        b.write(b"%PDF-1.6\n%\xe2\xe3\xcf\xd3\n")
        hely = []
        for i, o in enumerate(obj, 1):
            hely.append(b.tell())
            b.write(f"{i} 0 obj\n".encode())
            if isinstance(o, tuple):
                b.write(o[0].encode("latin-1") + b"\nstream\n" + o[1] + b"\nendstream")
            else:
                b.write(o.encode("latin-1"))
            b.write(b"\nendobj\n")
        x = b.tell()
        b.write(f"xref\n0 {len(obj) + 1}\n0000000000 65535 f \n".encode())
        for h in hely:
            b.write(f"{h:010d} 00000 n \n".encode())
        b.write(f"trailer\n<< /Size {len(obj) + 1} /Root {kat} 0 R >>\nstartxref\n{x}\n%%EOF\n".encode())
        return b.getvalue()


# ------------------------------------------------------------------ tartalom ráhelyezése
HELYEK = {"bal_fent": (0, 2), "kozep_fent": (1, 2), "jobb_fent": (2, 2), "bal_kozep": (0, 1), "kozep": (1, 1),
          "jobb_kozep": (2, 1), "bal_lent": (0, 0), "kozep_lent": (1, 0), "jobb_lent": (2, 0)}


def szin_ertek(szin):
    """„#rrggbb”, (r, g, b) 0–255 vagy 0–1 → (r, g, b) 0–1."""
    if isinstance(szin, str):
        s = szin.strip().lstrip("#")
        if len(s) == 3:
            s = "".join(c * 2 for c in s)
        try:
            if len(s) != 6:
                raise ValueError
            return tuple(int(s[i:i + 2], 16) / 255 for i in (0, 2, 4))
        except ValueError:
            raise Hiba(f"Érvénytelen szín: {szin}") from None
    t = tuple(float(v) for v in szin)
    return tuple(v / 255 for v in t) if max(t) > 1 else t


def _reteg_rarak(w, oldalak, rajzol):
    """Réteg az oldalak fölé: rajzol(író, lap, sorszám a kijelölésben, oldalindex, szélesség, magasság) a megjelenő
    (forgatott) oldal koordinátáiban rajzol; a kész réteg az oldal tartalma fölé kerül."""
    from pypdf import Transformation
    iro, celok = _Iro(), []
    for k, i in enumerate(oldalak):
        (dw, dh), m = _lap_geometria(w.pages[i])
        l = iro.lap(dw, dh)
        rajzol(iro, l, k, i, dw, dh)
        celok.append((i, m))
    if not celok:
        return
    r = PdfReader(io.BytesIO(iro.bajtok()))
    for (i, m), rp in zip(celok, r.pages):
        w.pages[i].merge_transformed_page(rp, Transformation(m), over=True)


def _szoveg_blokk(iro, l, dw, dh, szoveg, hely, meret, szin, alfa, forgas, margo_pt):
    sorok = str(szoveg).replace("\r\n", "\n").split("\n")
    if isinstance(hely, (tuple, list)):
        hx, hy = 0, 2
        ax, ay = float(hely[0]) * PT, dh - float(hely[1]) * PT
    else:
        hx, hy = HELYEK.get(hely, (1, 1))
        ax, ay = (margo_pt, dw / 2, dw - margo_pt)[hx], (margo_pt, dh / 2, dh - margo_pt)[hy]
    c, si = math.cos(math.radians(forgas)), math.sin(math.radians(forgas))
    lep, n = 1.2 * meret, len(sorok)
    alap = (-0.75 * meret if hy == 2 else (n - 1) * lep / 2 - 0.35 * meret if hy == 1 else (n - 1) * lep + 0.25 * meret)
    for i, s in enumerate(sorok):
        sz = iro.szelesseg(s, meret)
        dx, dy = (0, -sz / 2, -sz)[hx], alap - i * lep
        iro.szoveg(l, ax + dx * c - dy * si, ay + dx * si + dy * c, s, meret, szin, alfa, forgas)


def szoveg_elhelyez(forras, szoveg, oldalak=None, hely="kozep", meret=24, szin=(0, 0, 0), atlatszosag=0.0, forgas=0,
                    margo_mm=15):
    """A felhasználó saját szövegének elhelyezése az oldalakon (alapból mindegyiken).
    hely: HELYEK kulcsa vagy (x, y) mm a megjelenő oldal bal felső sarkától; atlatszosag: 0 (fed) … 1 (láthatatlan);
    forgas: fok, az óramutatóval ellentétesen; a szöveg több soros is lehet."""
    if not str(szoveg or "").strip():
        raise Hiba("Nincs megadva szöveg.")
    w = _iro(forras)
    rgb, alfa = szin_ertek(szin), 1 - float(atlatszosag)
    _reteg_rarak(w, _mind(oldalak, len(w.pages)), lambda iro, l, k, i, dw, dh: _szoveg_blokk(
        iro, l, dw, dh, szoveg, hely, float(meret), rgb, alfa, float(forgas), margo_mm * PT))
    return _kiir(w)


def kep_elhelyez(forras, kep, oldalak=None, hely="jobb_lent", szel_mm=40, atlatszosag=0.0, margo_mm=15):
    """Kép (pl. aláírás, bélyegző; PNG átlátszósággal is) elhelyezése: szélessége mm-ben, a magasság arányos.
    hely: HELYEK kulcsa vagy (x, y) mm – a kép bal felső sarka a megjelenő oldal bal felső sarkától."""
    adat = kep if isinstance(kep, (bytes, bytearray)) else open(kep, "rb").read()
    try:
        pil = Image.open(io.BytesIO(adat))
        pil.load()
    except Exception as e:
        raise Hiba(f"A kép nem olvasható: {e}") from e
    jpeg = bytes(adat) if pil.format == "JPEG" and pil.mode in ("RGB", "L") else None
    w = _iro(forras)
    alfa, m = 1 - float(atlatszosag), margo_mm * PT
    bw = float(szel_mm) * PT
    bh = bw * pil.height / pil.width

    def rajzol(iro, l, k, i, dw, dh):
        if isinstance(hely, (tuple, list)):
            x, y = float(hely[0]) * PT, dh - float(hely[1]) * PT - bh
        else:
            hx, hy = HELYEK.get(hely, (2, 0))
            x, y = (m, (dw - bw) / 2, dw - m - bw)[hx], (m, (dh - bh) / 2, dh - m - bh)[hy]
        iro.kep(l, pil, x, y, bw, bh, alfa, jpeg=jpeg)
    _reteg_rarak(w, _mind(oldalak, len(w.pages)), rajzol)
    return _kiir(w)


def oldalszamoz(forras, formatum="{n}/{ossz}", hely="kozep_lent", kezdo=1, meret=10, oldalak=None, margo_mm=10,
                szin=(0, 0, 0)):
    """Oldalszámozás a kijelölt (alapból minden) oldalon. formatum: {n} = az oldal száma (a kezdőszámtól),
    {ossz} = az utolsó szám."""
    try:
        formatum.format(n=1, ossz=1)
    except (KeyError, IndexError, ValueError):
        raise Hiba("A formátumban csak {n} és {ossz} szerepelhet.") from None
    w = _iro(forras)
    kij = _mind(oldalak, len(w.pages))
    ossz = int(kezdo) + len(kij) - 1
    rgb = szin_ertek(szin)
    _reteg_rarak(w, kij, lambda iro, l, k, i, dw, dh: _szoveg_blokk(
        iro, l, dw, dh, formatum.format(n=int(kezdo) + k, ossz=ossz), hely, float(meret), rgb, 1.0, 0, margo_mm * PT))
    return _kiir(w)


def fejlec_lablec(forras, fejlec="", lablec="", igazitas="kozep", meret=9, oldalak=None, margo_mm=10, szin=(0, 0, 0)):
    """Fej- és lábléc szövege (igazitas: bal | kozep | jobb); a szövegben {n} az oldal száma, {ossz} az oldalak száma."""
    if not (fejlec or "").strip() and not (lablec or "").strip():
        raise Hiba("Sem fejléc, sem lábléc nincs megadva.")
    w = _iro(forras)
    n_ossz, rgb = len(w.pages), szin_ertek(szin)

    def rajzol(iro, l, k, i, dw, dh):
        for t, fl in ((fejlec, "fent"), (lablec, "lent")):
            if (t or "").strip():
                try:
                    s = t.format(n=i + 1, ossz=n_ossz)
                except (KeyError, IndexError, ValueError):
                    s = t
                _szoveg_blokk(iro, l, dw, dh, s, f"{igazitas}_{fl}", float(meret), rgb, 1.0, 0, margo_mm * PT)
    _reteg_rarak(w, _mind(oldalak, n_ossz), rajzol)
    return _kiir(w)


# ------------------------------------------------------------------ raszterezés, kitakarás
def _render(adat, oldalak, dpi, szurke=False):
    """(oldalindex, PIL-kép) a megjelenő oldalról – a PDFium-zárral oldalanként."""
    with ZAR:
        doc = pdfium.PdfDocument(bytes(adat))
    for i in oldalak:
        with ZAR:
            pil = doc[i].render(scale=dpi / 72.0, may_draw_forms=True, grayscale=szurke).to_pil()
        yield i, pil.convert("L" if szurke else "RGB")


def _raszter_csere(w, i, pil, minoseg=90):
    """Az oldal tartalma helyett csak a kép marad (a doboz és a forgatás megmarad; a megjegyzések törlődnek)."""
    from pypdf import Transformation
    from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject
    p = w.pages[i]
    (dw, dh), m = _lap_geometria(p)
    iro = _Iro()
    l = iro.lap(dw, dh)
    iro.kep(l, pil, 0, 0, dw, dh, minoseg=minoseg)
    rp = PdfReader(io.BytesIO(iro.bajtok())).pages[0]
    p.replace_contents(DecodedStreamObject())
    p[NameObject("/Resources")] = DictionaryObject()
    for k in ("/Annots", "/Thumb", "/PieceInfo", "/StructParents", "/Group"):
        if k in p:
            del p[NameObject(k)]
    p.merge_transformed_page(rp, Transformation(m))


def kitakar(forras, teruletek, raszter=False, dpi=200, jelzo=None):
    """Kitakarás fekete téglalappal. teruletek: [(oldal 0-tól, x, y, szélesség, magasság)] mm-ben, a megjelenő oldal bal
    felső sarkától. raszter=False: fedő téglalap – az alatta lévő szöveg a fájlban MEGMARAD (kijelölhető, kinyerhető);
    raszter=True: az érintett oldalak képpé alakulnak, a takart tartalom ténylegesen eltűnik (az oldalon a szöveg sem
    kereshető többé)."""
    adat = _adat(forras)
    w = _iro(adat)
    oldalankent = {}
    for t in teruletek:
        o = _ellenoriz([t[0]], len(w.pages))[0]
        if float(t[3]) <= 0 or float(t[4]) <= 0:
            raise Hiba("A kitakarandó terület szélessége és magassága pozitív legyen.")
        oldalankent.setdefault(o, []).append(tuple(float(v) for v in t[1:5]))
    if not oldalankent:
        raise Hiba("Nincs kitakarandó terület.")
    if raszter:
        from PIL import ImageDraw
        f = dpi / 25.4
        for k, (i, pil) in enumerate(_render(adat, sorted(oldalankent), dpi)):
            if jelzo:
                jelzo(k + 1, len(oldalankent))
            d = ImageDraw.Draw(pil)
            for x, y, sz, m in oldalankent[i]:
                d.rectangle([x * f, y * f, (x + sz) * f, (y + m) * f], fill=(0, 0, 0))
            _raszter_csere(w, i, pil)
    else:
        def rajzol(iro, l, k, i, dw, dh):
            for x, y, sz, m in oldalankent[i]:
                iro.teglalap(l, x * PT, dh - (y + m) * PT, sz * PT, m * PT)
        _reteg_rarak(w, sorted(oldalankent), rajzol)
    return _kiir(w)


def szurkearnyalatos(forras, dpi=200, oldalak=None, jelzo=None):
    """Szürkeárnyalatos PDF: az oldalak szürke képpé alakulnak (a szöveg nem marad kereshető)."""
    adat = _adat(forras)
    w = _iro(adat)
    kij = _mind(oldalak, len(w.pages))
    for k, (i, pil) in enumerate(_render(adat, kij, dpi, szurke=True)):
        if jelzo:
            jelzo(k + 1, len(kij))
        _raszter_csere(w, i, pil, minoseg=85)
    return _kiir(w)


# ------------------------------------------------------------------ átalakítás
def kepekbol_pdf(fajlok, lapmeret_mm=None, margo_mm=10, alap_dpi=150):
    """Képekből (JPG, PNG, TIFF – a többoldalas TIFF minden lapja –, BMP, GIF) PDF-bájtok. lapmeret_mm=None: az oldal
    a kép méretű (a kép saját dpi-je szerint, ha nincs: alap_dpi); egyébként pl. (210, 297): a kép a margón belül
    arányosan, középre kerül, a lap tájolása a képéhez igazodik. A JPEG-képek újratömörítés nélkül kerülnek be."""
    from PIL import ImageOps, ImageSequence
    iro = _Iro()
    for f in fajlok:
        try:
            adat = open(f, "rb").read()
            im = Image.open(io.BytesIO(adat))
            im.load()
        except Exception as e:
            raise Hiba(f"A kép nem olvasható: {os.path.basename(str(f))} ({e})") from e
        dpi = (im.info.get("dpi") or (alap_dpi, alap_dpi))[0] or alap_dpi
        if dpi < 10:
            dpi = alap_dpi
        for keret in ImageSequence.Iterator(im):
            k = keret.copy()
            iranyitas = (k.getexif() or {}).get(0x0112, 1)
            jpeg = adat if im.format == "JPEG" and k.mode in ("RGB", "L") and iranyitas == 1 else None
            if iranyitas != 1:
                k = ImageOps.exif_transpose(k)
            kw, kh = k.width * 72 / dpi, k.height * 72 / dpi
            if lapmeret_mm is None:
                l = iro.lap(kw, kh)
                iro.kep(l, k, 0, 0, kw, kh, jpeg=jpeg)
            else:
                a, b = sorted(float(v) for v in lapmeret_mm)
                lw, lh = (b * PT, a * PT) if k.width > k.height else (a * PT, b * PT)
                m = margo_mm * PT
                s = min((lw - 2 * m) / kw, (lh - 2 * m) / kh)
                l = iro.lap(lw, lh)
                iro.kep(l, k, (lw - kw * s) / 2, (lh - kh * s) / 2, kw * s, kh * s, jpeg=jpeg)
    if not iro.lapok:
        raise Hiba("Nincs kép kiválasztva.")
    return iro.bajtok()


def kepekbe(forras, mappa, dpi=150, formatum="png", oldalak=None, alapnev="oldal", jelzo=None, minoseg=90):
    """Az oldalak képként (PNG vagy JPG) a mappába; vissza: a fájlok útjai."""
    adat = _adat(forras)
    with ZAR:
        n = len(pdfium.PdfDocument(adat))
    kij = _mind(oldalak, n)
    os.makedirs(mappa, exist_ok=True)
    kit = "jpg" if str(formatum).lower() in ("jpg", "jpeg") else "png"
    ki = []
    for k, (i, pil) in enumerate(_render(adat, kij, dpi)):
        if jelzo:
            jelzo(k + 1, len(kij))
        ut = os.path.join(mappa, f"{alapnev}_{i + 1:03d}.{kit}")
        if kit == "jpg":
            pil.save(ut, "JPEG", quality=int(minoseg), dpi=(dpi, dpi))
        else:
            pil.save(ut, "PNG", dpi=(dpi, dpi))
        ki.append(ut)
    return ki


# ------------------------------------------------------------------ űrlapok, megjegyzések
_MEZOTIPUS = {"/Tx": "szöveg", "/Btn": "jelölő", "/Ch": "választó", "/Sig": "aláírás"}


def urlap_mezok(forras):
    """Az űrlapmezők: [{"nev", "tipus", "ertek", "lehetosegek"}]."""
    r = _olvaso(forras)
    try:
        mezok = r.get_fields() or {}
    except Exception:
        mezok = {}
    ki = []
    for nev, m in mezok.items():
        ft = m.get("/FT")
        if ft is None:
            continue
        ertek = m.get("/V")
        lehet = []
        if ft == "/Btn":
            lehet = [str(v) for v in (m.get("/_States_") or []) if str(v) != "/Off"]
        elif ft == "/Ch":
            for o in (m.get("/Opt") or []):
                o = o.get_object() if hasattr(o, "get_object") else o
                lehet.append(str(o[-1] if isinstance(o, list) else o))
        ki.append({"nev": nev, "tipus": _MEZOTIPUS.get(ft, str(ft)), "ertek": "" if ertek is None else str(ertek),
                   "lehetosegek": lehet})
    return ki


def _tartalom_hozzafuz(p, extra):
    from pypdf.generic import DecodedStreamObject
    cs = p.get_contents()
    regi = cs.get_data() if cs is not None else b""
    uj = DecodedStreamObject()
    uj.set_data(b"q\n" + regi + b"\nQ\n" + extra)
    p.replace_contents(uj)


def _annot_lapit(w, csak_urlap=False):
    """A megjegyzések / mezők megjelenésének beégetése az oldal tartalmába, majd a megjegyzések törlése
    (a hivatkozások maradnak). Vissza: a beégetett (törölt) elemek száma."""
    from pypdf.generic import ArrayObject, DictionaryObject, NameObject
    db = 0
    for p in w.pages:
        if "/Annots" not in p:
            continue
        annots = p["/Annots"].get_object()
        marad, ops, k = ArrayObject(), [], 0
        for ref in list(annots):
            a = ref.get_object()
            tipus = a.get("/Subtype")
            if tipus in ("/Link", "/Popup") or (csak_urlap and tipus != "/Widget"):
                marad.append(ref)
                continue
            db += 1
            if int(a.get("/F", 0)) & 2:                     # rejtett elem: nem látszik, csak törlődik
                continue
            ap = a.get("/AP")
            if not ap or "/N" not in ap:
                continue
            n, nref = ap["/N"], ap.raw_get("/N")
            if not hasattr(n, "get_data"):                 # állapotfüggő megjelenés (jelölőnégyzet)
                allapot = a.get("/AS")
                if allapot is None or allapot not in n:
                    continue
                n, nref = n[allapot], n.raw_get(allapot)
            try:
                bb = [float(v) for v in n.get("/BBox", [0, 0, 1, 1])]
                mx = [float(v) for v in n.get("/Matrix", [1, 0, 0, 1, 0, 0])]
                rr = [float(v) for v in a["/Rect"]]
            except Exception:
                continue
            rr = [min(rr[0], rr[2]), min(rr[1], rr[3]), max(rr[0], rr[2]), max(rr[1], rr[3])]
            sarkok = [(x * mx[0] + y * mx[2] + mx[4], x * mx[1] + y * mx[3] + mx[5])
                      for x, y in ((bb[0], bb[1]), (bb[0], bb[3]), (bb[2], bb[1]), (bb[2], bb[3]))]
            tx0, ty0 = min(c[0] for c in sarkok), min(c[1] for c in sarkok)
            tx1, ty1 = max(c[0] for c in sarkok), max(c[1] for c in sarkok)
            if tx1 - tx0 <= 0 or ty1 - ty0 <= 0:
                continue
            sx, sy = (rr[2] - rr[0]) / (tx1 - tx0), (rr[3] - rr[1]) / (ty1 - ty0)
            res = p.get("/Resources")
            if res is None:
                p[NameObject("/Resources")] = DictionaryObject()
            res = p["/Resources"].get_object()
            if "/XObject" not in res:
                res[NameObject("/XObject")] = DictionaryObject()
            xo = res["/XObject"].get_object()
            nev = f"/Lapit{k}"
            while nev in xo:
                k += 1
                nev = f"/Lapit{k}"
            k += 1
            if "/Subtype" not in n:
                n[NameObject("/Type")] = NameObject("/XObject")
                n[NameObject("/Subtype")] = NameObject("/Form")
            xo[NameObject(nev)] = nref
            ops.append(f"q {sx:.6f} 0 0 {sy:.6f} {rr[0] - tx0 * sx:.4f} {rr[1] - ty0 * sy:.4f} cm {nev} Do Q")
        if ops:
            _tartalom_hozzafuz(p, "\n".join(ops).encode("latin-1"))
        if len(marad):
            p[NameObject("/Annots")] = marad
        else:
            del p[NameObject("/Annots")]
    return db


def _van_mezo(w):
    return any("/Annots" in p and any(a.get_object().get("/Subtype") == "/Widget" for a in p["/Annots"].get_object())
               for p in w.pages)


def urlap_kitolt(forras, ertekek, lapit=False):
    """Az űrlapmezők kitöltése {mezőnév: érték}; jelölőnégyzetnél az érték az állapot neve (pl. „Yes”) vagy „Off”.
    lapit=True: a mezők tartalma beég az oldalba, az űrlap megszűnik."""
    from pypdf.generic import NameObject
    w = _iro(forras)
    if "/AcroForm" not in w._root_object:
        raise Hiba("A PDF-ben nincs kitölthető űrlap.")
    tipus = {m["nev"]: m["tipus"] for m in urlap_mezok(forras)}
    javitott = {}
    for k, v in ertekek.items():
        if k not in tipus:
            raise Hiba(f"Nincs ilyen mező: {k}")
        if tipus[k] == "jelölő":
            v = str(v or "").strip()
            v = v if v.startswith("/") else ("/" + v if v else "/Off")
        javitott[k] = v
    try:
        w.update_page_form_field_values(None, javitott, auto_regenerate=False)
    except Exception as e:
        raise Hiba(f"Az űrlap nem tölthető ki: {e}") from e
    if lapit:
        _annot_lapit(w, csak_urlap=True)
        del w._root_object[NameObject("/AcroForm")]
    else:
        w.set_need_appearances_writer(True)
    return _kiir(w)


def megjegyzesek_lapitasa(forras):
    """Minden megjegyzés és űrlapmező megjelenésének beégetése az oldalba (a hivatkozások kivételével).
    Vissza: (bájtok, a beégetett elemek száma)."""
    from pypdf.generic import NameObject
    w = _iro(forras)
    db = _annot_lapit(w)
    if "/AcroForm" in w._root_object and not _van_mezo(w):
        del w._root_object[NameObject("/AcroForm")]
    return _kiir(w), db


# ------------------------------------------------------------------ védelem
_JOG = {"nyomtatas": 4 | 2048, "modositas": 8 | 1024, "masolas": 16 | 512, "megjegyzes": 32 | 256}


def titkositott(forras):
    try:
        return PdfReader(io.BytesIO(_adat(forras)), strict=False).is_encrypted
    except Exception:
        return False


def titkosit(forras, jelszo, tulajdonosi=None, nyomtatas=True, masolas=True, modositas=False, megjegyzes=True):
    """AES-256 titkosítás. jelszo: a megnyitáshoz (üres: jelszó nélkül nyílik, csak a jogok korlátozottak);
    tulajdonosi: a jogok feloldásához (ha nincs megadva, véletlen, sehol nem tárolt jelszó – a jogok így nem oldhatók
    fel). A jelszavakat a függvény nem tárolja."""
    if not jelszo and not tulajdonosi and nyomtatas and masolas and modositas and megjegyzes:
        raise Hiba("Adj meg jelszót, vagy korlátozz legalább egy jogot.")
    from pypdf.constants import UserAccessPermissions
    w = _iro(forras)
    jog = 0xFFFFF0C0
    for k, be in (("nyomtatas", nyomtatas), ("masolas", masolas), ("modositas", modositas), ("megjegyzes", megjegyzes)):
        if be:
            jog |= _JOG[k]
    w.encrypt(user_password=jelszo or "", owner_password=tulajdonosi or secrets.token_urlsafe(24),
              permissions_flag=UserAccessPermissions(jog), algorithm="AES-256")
    return _kiir(w)


def jelszo_eltavolit(forras, jelszo):
    """A védelem eltávolítása (a megnyitó vagy a tulajdonosi jelszóval): a PDF védelem nélküli bájtjai."""
    adat = _adat(forras)
    if not titkositott(adat):
        raise Hiba("A PDF nincs jelszóval védve.")
    return _kiir(PdfWriter(clone_from=_olvaso(adat, jelszo)))


# ------------------------------------------------------------------ adatok
METAMEZOK = (("Title", "Cím"), ("Author", "Szerző"), ("Subject", "Tárgy"), ("Keywords", "Kulcsszavak"))


def metaadat_olvas(forras):
    m = _olvaso(forras).metadata or {}
    return {k: str(m.get("/" + k) or "") for k, _ in METAMEZOK}


def metaadat_beallit(forras, adatok):
    """A dokumentum-információ (Title, Author, Subject, Keywords; üres érték: a mező törlődik). Az XMP-metaadat
    törlődik, hogy ne mondjon ellent az újnak."""
    from pypdf.generic import NameObject
    w = _iro(forras)
    uj = {k: v for k, v in (w.metadata or {}).items()}
    for k, v in adatok.items():
        kulcs = "/" + k.lstrip("/")
        if str(v or "").strip():
            uj[kulcs] = str(v).strip()
        else:
            uj.pop(kulcs, None)
    w.metadata = None
    if uj:
        w.add_metadata(uj)
    if "/Metadata" in w._root_object:
        del w._root_object[NameObject("/Metadata")]
    return _kiir(w)


def metaadat_torol(forras):
    """Minden metaadat törlése (dokumentum-információ és XMP)."""
    from pypdf.generic import NameObject
    w = _iro(forras)
    w.metadata = None
    if "/Metadata" in w._root_object:
        del w._root_object[NameObject("/Metadata")]
    for p in w.pages:
        if "/Metadata" in p:
            del p[NameObject("/Metadata")]
    return _kiir(w)


def _oldal_szovegek(forras):
    adat = _adat(forras)
    with ZAR:
        doc = megnyit(adat)
        return [" ".join(szoveg(doc, i).split()) for i in range(len(doc))]


def osszehasonlit(a, b):
    """Két PDF szövegének összevetése oldalanként. Vissza: (oldalszám a, oldalszám b,
    [(oldal 0-tól, rövid leírás)] – csak az eltérő oldalak)."""
    ta, tb = _oldal_szovegek(a), _oldal_szovegek(b)
    ki = []
    for i in range(max(len(ta), len(tb))):
        if i >= len(ta):
            ki.append((i, "csak a második fájlban van"))
        elif i >= len(tb):
            ki.append((i, "csak az első fájlban van"))
        elif ta[i] != tb[i]:
            sa, sb = ta[i].split(), tb[i].split()
            valt = [op for op in difflib.SequenceMatcher(None, sa, sb, autojunk=False).get_opcodes() if op[0] != "equal"]
            if not valt:
                ki.append((i, "csak a szóközök térnek el"))
                continue
            db = sum(max(i2 - i1, j2 - j1) for _, i1, i2, j1, j2 in valt)
            _, i1, i2, j1, j2 = valt[0]
            elso, masik = " ".join(sa[i1:i2])[:60] or "–", " ".join(sb[j1:j2])[:60] or "–"
            ki.append((i, f"{db} szó eltér; első: „{elso}” → „{masik}”"))
    return len(ta), len(tb), ki


def javit(forras):
    """Újraírás a kisebb szerkezeti hibák (sérült kereszthivatkozás-tábla, hibás hosszak, árva és ismétlődő
    objektumok) javítására: előbb a PDFium olvassa be (tűrőképes), majd a pypdf írja újra. Vissza: bájtok."""
    adat = _adat(forras)
    try:
        with ZAR:
            adat = bajtok(pdfium.PdfDocument(adat))
    except pdfium.PdfiumError as e:
        if "password" in str(e).lower():
            raise JelszoHiba("A PDF jelszóval védett – előbb oldd fel a védelmét.") from e
    try:
        w = PdfWriter(clone_from=PdfReader(io.BytesIO(adat), strict=False))
        try:
            w.compress_identical_objects(remove_duplicates=True, remove_unreferenced=True)
        except TypeError:
            w.compress_identical_objects(remove_identicals=True, remove_orphans=True)
        return _kiir(w)
    except Exception:
        try:
            return semleges_pdf(adat)
        except Exception as e:
            raise Hiba(f"A PDF nem javítható: {e}") from e


# ------------------------------------------------------------------ AES (tiszta Python; titkosító csomag nélkül)
_AES_T = {}


def _aes_tablak():
    if _AES_T:
        return _AES_T
    exp, log = [0] * 512, [0] * 256
    x = 1
    for i in range(255):
        exp[i], log[x] = x, i
        x ^= ((x << 1) ^ 0x11B) if x & 0x80 else (x << 1)          # x · 3
    for i in range(255, 512):
        exp[i] = exp[i - 255]

    def mul(a, b):
        return 0 if a == 0 or b == 0 else exp[log[a] + log[b]]

    def rotl(v, k):
        return ((v << k) | (v >> (8 - k))) & 0xFF
    sbox, inv = [0] * 256, [0] * 256
    for a in range(256):
        b = 0 if a == 0 else exp[255 - log[a]]
        s = b ^ rotl(b, 1) ^ rotl(b, 2) ^ rotl(b, 3) ^ rotl(b, 4) ^ 0x63
        sbox[a], inv[s] = s, a

    def ror(v):
        return (v >> 8) | ((v & 0xFF) << 24)
    te = [[(mul(s, 2) << 24) | (s << 16) | (s << 8) | mul(s, 3) for s in sbox]]
    td = [[(mul(s, 14) << 24) | (mul(s, 9) << 16) | (mul(s, 13) << 8) | mul(s, 11) for s in inv]]
    for _ in range(3):
        te.append([ror(v) for v in te[-1]])
        td.append([ror(v) for v in td[-1]])
    _AES_T.update(S=sbox, SI=inv, TE=te, TD=td)
    return _AES_T


def _aes_kor(x, k, nr, T, S, minta):
    T0, T1, T2, T3 = T
    s = [(x >> 96) ^ k[0], ((x >> 64) & 0xFFFFFFFF) ^ k[1], ((x >> 32) & 0xFFFFFFFF) ^ k[2], (x & 0xFFFFFFFF) ^ k[3]]
    a, b, c = minta                                 # az oszlopeltolás: a 2., 3., 4. bájt melyik szóból jön
    for r in range(1, nr):
        j = 4 * r
        s = [T0[s[i] >> 24] ^ T1[(s[(i + a) & 3] >> 16) & 255] ^ T2[(s[(i + b) & 3] >> 8) & 255] ^ T3[s[(i + c) & 3] & 255]
             ^ k[j + i] for i in range(4)]
    j = 4 * nr
    o = [((S[s[i] >> 24] << 24) | (S[(s[(i + a) & 3] >> 16) & 255] << 16) | (S[(s[(i + b) & 3] >> 8) & 255] << 8)
          | S[s[(i + c) & 3] & 255]) ^ k[j + i] for i in range(4)]
    return (o[0] << 96) | (o[1] << 64) | (o[2] << 32) | o[3]


class _Aes:
    def __init__(self, kulcs):
        t = _aes_tablak()
        S = t["S"]
        if len(kulcs) not in (16, 24, 32):
            raise ValueError("Az AES-kulcs 16, 24 vagy 32 bájtos.")
        nk = len(kulcs) // 4
        self.nr = nk + 6
        w = [int.from_bytes(kulcs[4 * i:4 * i + 4], "big") for i in range(nk)]
        rcon = 1
        for i in range(nk, 4 * (self.nr + 1)):
            v = w[i - 1]
            if i % nk == 0:
                v = ((v << 8) & 0xFFFFFFFF) | (v >> 24)
                v = (S[v >> 24] << 24) | (S[(v >> 16) & 255] << 16) | (S[(v >> 8) & 255] << 8) | S[v & 255]
                v ^= rcon << 24
                rcon = ((rcon << 1) ^ 0x11B) if rcon & 0x80 else rcon << 1
            elif nk > 6 and i % nk == 4:
                v = (S[v >> 24] << 24) | (S[(v >> 16) & 255] << 16) | (S[(v >> 8) & 255] << 8) | S[v & 255]
            w.append(w[i - nk] ^ v)
        self.ek, td, dk = w, t["TD"], []
        for r in range(self.nr, -1, -1):
            blk = w[4 * r:4 * r + 4]
            if 0 < r < self.nr:
                blk = [td[0][S[v >> 24]] ^ td[1][S[(v >> 16) & 255]] ^ td[2][S[(v >> 8) & 255]] ^ td[3][S[v & 255]]
                       for v in blk]
            dk.extend(blk)
        self.dk = dk

    def titkosit(self, x):
        return _aes_kor(x, self.ek, self.nr, _AES_T["TE"], _AES_T["S"], (1, 2, 3))

    def visszafejt(self, x):
        return _aes_kor(x, self.dk, self.nr, _AES_T["TD"], _AES_T["SI"], (3, 2, 1))


def _aes_ecb(kulcs, adat, vissza=False):
    a = _Aes(kulcs)
    f = a.visszafejt if vissza else a.titkosit
    return b"".join(f(int.from_bytes(adat[i:i + 16], "big")).to_bytes(16, "big") for i in range(0, len(adat), 16))


def _aes_cbc_titkosit(kulcs, iv, adat):
    a, elozo, ki = _Aes(kulcs), int.from_bytes(iv, "big"), []
    for i in range(0, len(adat), 16):
        elozo = a.titkosit(int.from_bytes(adat[i:i + 16], "big") ^ elozo)
        ki.append(elozo.to_bytes(16, "big"))
    return b"".join(ki)


def _aes_cbc_visszafejt(kulcs, iv, adat):
    a, elozo, ki = _Aes(kulcs), int.from_bytes(iv, "big"), []
    for i in range(0, len(adat) - len(adat) % 16, 16):
        c = int.from_bytes(adat[i:i + 16], "big")
        ki.append((a.visszafejt(c) ^ elozo).to_bytes(16, "big"))
        elozo = c
    return b"".join(ki)


class _CryptAes:
    """Adatfolyam-titkosító a pypdf-nek (CBC, PKCS#7-kitöltés, véletlen IV az adat elején)."""

    def __init__(self, key):
        self.key = key

    def encrypt(self, data):
        iv = secrets.token_bytes(16)
        p = 16 - len(data) % 16
        return iv + _aes_cbc_titkosit(self.key, iv, data + bytes([p]) * p)

    def decrypt(self, data, *, strict=True):
        iv, data = data[:16], data[16:]
        if not data:
            return data
        if len(data) % 16:
            p = 16 - len(data) % 16
            data += bytes([p]) * p
        d = _aes_cbc_visszafejt(self.key, iv, data)
        p = d[-1] if d else 0
        return d[:-p] if 0 < p <= 16 and d.endswith(bytes([p]) * p) else d


def _aes_beallit():
    """Ha a pypdf mellett nincs AES-t ismerő titkosító csomag, a saját AES-t kapja (új csomag telepítése nélkül)."""
    try:
        import pypdf._encryption as E
    except Exception:
        return
    if getattr(E, "_sajat_aes", False) or "_fallback" not in getattr(E.CryptAES, "__module__", ""):
        return
    E.CryptAES = _CryptAes
    E.aes_ecb_encrypt = lambda key, data: _aes_ecb(key, data)
    E.aes_ecb_decrypt = lambda key, data: _aes_ecb(key, data, vissza=True)
    E.aes_cbc_encrypt = _aes_cbc_titkosit
    E.aes_cbc_decrypt = _aes_cbc_visszafejt
    E._sajat_aes = True
