# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""A PDF-szerkesztő motorja (pdf_motor) és felülete (pdf_lap): oldalak (sorrend, beszúrás, felosztás, vágás, méretezés,
több oldal egy lapra), átalakítás (kép ↔ PDF, szürkeárnyalat), tartalom (szöveg, kép, oldalszám, fej-/lábléc, űrlap,
lapítás, kitakarás), védelem (AES-256, feloldás), adatok (metaadat, összehasonlítás, javítás). Minden eredményt
visszaolvasással ellenőriz; a kimenetekben programjelölés nem lehet."""
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import sys, os, io, re, glob, shutil, tempfile, time
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, PROJ); os.environ["EZDXF_DISABLE_C_EXT"] = "1"
KI = os.path.join(tempfile.gettempdir(), "t_pdf_szerk")
shutil.rmtree(KI, ignore_errors=True); os.makedirs(KI)
for k, nev in (("BEMERES_MODULOK", "modulok.json"), ("BEMERES_ALLAPOT", "allapot.json")):
    os.environ.setdefault(k, os.path.join(KI, nev))

import pdf_motor as PM
from eing import pdf_iro
from PIL import Image
from pypdf import PdfReader, PdfWriter
from pypdf.generic import (ArrayObject, DecodedStreamObject, DictionaryObject, FloatObject, NameObject, NumberObject,
                           TextStringObject)

hibak = []


def chk(nev, feltetel, info=""):
    print(("ok   " if feltetel else "HIBA ") + nev, info if not feltetel else "")
    if not feltetel:
        hibak.append(nev)


def lepes(nev, fn):
    try:
        fn()
    except Exception as e:
        import traceback
        traceback.print_exc()
        chk(nev + " (kivétel)", False, repr(e))


def szovegek(adat):
    d = PM.megnyit(adat)
    return [PM.szoveg(d, i) for i in range(len(d))]


def jelek(adat):
    """A „JEL-n” jelölők oldalanként (az oldal sorrendjének ellenőrzéséhez)."""
    ki = []
    for t in szovegek(adat):
        j = [w for w in t.split() if w.startswith("JEL-")]
        ki.append(j[0][4:] if j else "")
    return ki


def semleges(nev, adat):
    kis = bytes(adat).lower()
    chk(f"{nev}: nincs programjelölés", b"pypdf" not in kis and b"pdfium" not in kis)


def tobboldalas(n=5, meret=(210, 297), cim="Próba dokumentum", ut=None):
    p = pdf_iro.Pdf(cim=cim, szerzo="Teszt Elek")
    for i in range(1, n + 1):
        l = p.lap(*meret)
        l.szoveg(20, meret[1] - 30, f"JEL-{i}", 14)
        l.szoveg(20, meret[1] - 50, f"Oldal {i} tartalma: árvíztűrő tükörfúrógép", 10)
    ut = ut or os.path.join(KI, f"alap{n}.pdf")
    p.ment(ut)
    return open(ut, "rb").read()


ALAP = tobboldalas(5)
MB = lambda adat, i=0: [float(v) for v in PdfReader(io.BytesIO(adat)).pages[i].mediabox]


# ------------------------------------------------------------------ oldalak
def t_oldalak():
    b = PM.atrendez(ALAP, [4, 0, 1, 2, 3])
    chk("átrendezés", jelek(b) == ["5", "1", "2", "3", "4"], jelek(b))
    semleges("átrendezés", b)
    chk("metaadat megmarad (cím)", PdfReader(io.BytesIO(b)).metadata.get("/Title") == "Próba dokumentum")
    b = PM.mozgat(ALAP, [0], 3)
    chk("áthelyezés a 4. elé", jelek(b) == ["2", "3", "1", "4", "5"], jelek(b))
    b = PM.mozgat(ALAP, [3, 4], 0)
    chk("áthelyezés az elejére (két oldal)", jelek(b) == ["4", "5", "1", "2", "3"], jelek(b))
    b = PM.mozgat(ALAP, [1], 5)
    chk("áthelyezés a végére", jelek(b) == ["1", "3", "4", "5", "2"], jelek(b))
    b = PM.megfordit(ALAP)
    chk("fordított sorrend", jelek(b) == ["5", "4", "3", "2", "1"], jelek(b))
    b = PM.duplikal(ALAP, [1, 3])
    chk("oldal másolása", jelek(b) == ["1", "2", "2", "3", "4", "4", "5"], jelek(b))
    b = PM.ures_oldal(ALAP, 2)
    chk("üres oldal beszúrása", jelek(b) == ["1", "2", "", "3", "4", "5"] and abs(MB(b, 2)[2] - 595.28) < 1, jelek(b))
    b = PM.ures_oldal(ALAP, 5, (842, 595))
    chk("üres oldal a végére, adott mérettel", len(jelek(b)) == 6 and abs(MB(b, 5)[2] - 842) < 0.1)
    masik = tobboldalas(2, cim="Másik", ut=os.path.join(KI, "masik.pdf"))
    b = PM.beszur(ALAP, masik, 1)
    chk("másik PDF beszúrása", jelek(b) == ["1", "1", "2", "2", "3", "4", "5"], jelek(b))
    b = PM.beszur(ALAP, os.path.join(KI, "masik.pdf"), 5, oldalak=[1])
    chk("másik PDF egy oldala a végére", jelek(b) == ["1", "2", "3", "4", "5", "2"], jelek(b))
    semleges("beszúrás", b)
    d = os.path.join(KI, "feloszt_n")
    f = PM.feloszt(ALAP, d, PM.csoportok_n(5, 2), "resz")
    chk("felosztás 2 oldalanként: 3 fájl", len(f) == 3 and [len(PdfReader(x).pages) for x in f] == [2, 2, 1])
    chk("felosztás: a második rész a 3–4. oldal", jelek(open(f[1], "rb").read()) == ["3", "4"])
    f = PM.feloszt(ALAP, os.path.join(KI, "feloszt_1"), PM.csoportok_n(5, 1), "oldal")
    chk("felosztás oldalanként: 5 fájl", len(f) == 5 and len(glob.glob(os.path.join(KI, "feloszt_1", "*.pdf"))) == 5)
    f = PM.feloszt(ALAP, os.path.join(KI, "feloszt_t"), [[0, 1], [4]], "t")
    chk("felosztás tartományok szerint", [jelek(open(x, "rb").read()) for x in f] == [["1", "2"], ["5"]])
    semleges("felosztás", open(f[0], "rb").read())
    try:
        PM.atrendez(ALAP, [7])
        chk("érvénytelen oldal: hiba", False)
    except PM.Hiba:
        chk("érvénytelen oldal: hiba", True)


def t_geometria():
    b = PM.vag(ALAP, [0], 10, 20, 10, 5)
    m = MB(b)
    chk("vágás: médiadoboz", abs((m[2] - m[0]) - (595.28 - 20 * PM.PT)) < 0.5 and abs((m[3] - m[1]) - (841.89 - 25 * PM.PT)) < 0.5, m)
    chk("vágás: a 2. oldal nem változik", abs(MB(b, 1)[2] - 595.28) < 0.5)
    chk("vágás: felül 20 mm", abs(m[3] - (841.89 - 20 * PM.PT)) < 0.5, m)
    w = PdfWriter(clone_from=PdfReader(io.BytesIO(ALAP)))
    w.pages[0].rotate(90)
    bb = io.BytesIO(); w.write(bb); forg = bb.getvalue()
    m = MB(PM.vag(forg, [0], 0, 30, 0, 0))
    chk("vágás forgatott oldalon (a megjelenő felső szél)", abs(m[0] - 30 * PM.PT) < 0.5 and abs(m[3] - 841.89) < 0.5, m)
    b = PM.atmeretez(ALAP, [0, 1], (297, 420))
    chk("átméretezés A3-ra", abs(MB(b)[2] - 841.89) < 1 and abs(MB(b)[3] - 1190.55) < 1 and abs(MB(b, 2)[2] - 595.28) < 1)
    chk("átméretezés: a szöveg megmarad", jelek(b)[0] == "1")
    fekvo = tobboldalas(1, (297, 210), ut=os.path.join(KI, "fekvo.pdf"))
    b = PM.atmeretez(fekvo, [0], (210, 297))
    chk("átméretezés: fekvő oldal fekvő A4 marad", abs(MB(b)[2] - 841.89) < 1 and abs(MB(b)[3] - 595.28) < 1, MB(b))
    b = PM.tobb_oldal_egy_lapra(ALAP, 2)
    r = PdfReader(io.BytesIO(b))
    chk("2 oldal egy lapra: 3 lap, fekvő A4", len(r.pages) == 3 and abs(float(r.pages[0].mediabox.width) - 841.89) < 1)
    t = szovegek(b)
    chk("2 oldal egy lapra: az 1. lapon JEL-1 és JEL-2", "JEL-1" in t[0] and "JEL-2" in t[0] and "JEL-5" in t[2])
    b = PM.tobb_oldal_egy_lapra(ALAP, 4)
    r = PdfReader(io.BytesIO(b))
    t = szovegek(b)
    chk("4 oldal egy lapra: 2 lap, álló A4", len(r.pages) == 2 and abs(float(r.pages[0].mediabox.height) - 841.89) < 1
        and all(f"JEL-{i}" in t[0] for i in range(1, 5)) and "JEL-5" in t[1])
    semleges("több oldal egy lapra", b)
    d = PM.megnyit(b)
    kep = PM.kep_pil(d, 0, 36)
    chk("4 oldal egy lapra: a lap renderelhető", kep.width > 200)


# ------------------------------------------------------------------ átalakítás
def t_atalakitas():
    png = os.path.join(KI, "a.png")
    Image.new("RGBA", (300, 150), (200, 30, 30, 128)).save(png, dpi=(150, 150))
    jpg = os.path.join(KI, "b.jpg")
    Image.new("RGB", (200, 400), (20, 120, 220)).save(jpg, dpi=(100, 100))
    tif = os.path.join(KI, "c.tif")
    Image.new("L", (100, 100), 128).save(tif, save_all=True, append_images=[Image.new("L", (100, 100), 30)])
    b = PM.kepekbol_pdf([png, jpg, tif])
    r = PdfReader(io.BytesIO(b))
    chk("képekből PDF: 4 oldal (a TIFF két lapja is)", len(r.pages) == 4, len(r.pages))
    chk("képekből PDF: az oldal a kép méretű (dpi szerint)", abs(float(r.pages[0].mediabox.width) - 144) < 0.5
        and abs(float(r.pages[1].mediabox.height) - 288) < 0.5, [float(x) for x in r.pages[0].mediabox])
    chk("képekből PDF: a JPEG változatlanul kerül be", open(jpg, "rb").read() in b)
    semleges("képekből PDF", b)
    b = PM.kepekbol_pdf([png, jpg], (210, 297), margo_mm=10)
    r = PdfReader(io.BytesIO(b))
    chk("képekből PDF A4-re: fekvő képhez fekvő lap", abs(float(r.pages[0].mediabox.width) - 841.89) < 1
        and abs(float(r.pages[1].mediabox.height) - 841.89) < 1)
    d = os.path.join(KI, "kepek")
    f = PM.kepekbe(ALAP, d, dpi=72, formatum="png")
    chk("PDF → PNG: 5 kép, A4 72 dpi-n", len(f) == 5 and abs(Image.open(f[0]).width - 595) <= 1 and abs(Image.open(f[0]).height - 842) <= 1, Image.open(f[0]).size)
    f = PM.kepekbe(ALAP, d, dpi=50, formatum="jpg", oldalak=[1, 2])
    chk("PDF → JPG: a kijelölt 2 oldal", len(f) == 2 and f[0].endswith("_002.jpg") and Image.open(f[0]).format == "JPEG")
    szines = PM.szoveg_elhelyez(ALAP, "SZÍNES", oldalak=[0], szin="#ff0000", meret=60)
    b = PM.szurkearnyalatos(szines, dpi=60)
    pil = PM.kep_pil(PM.megnyit(b), 0, 30)
    chk("szürkeárnyalatos: 5 oldal, nincs színes képpont", len(jelek(b)) == 5 and
        all(abs(px[i] - px[i + 1]) < 8 and abs(px[i + 1] - px[i + 2]) < 8 for px in [pil.tobytes()]
            for i in range(0, len(px), 3)))
    chk("szürkeárnyalatos: a szöveg képpé vált", "JEL-1" not in szovegek(b)[0])
    semleges("szürkeárnyalatos", b)


# ------------------------------------------------------------------ tartalom
def t_tartalom():
    b = PM.szoveg_elhelyez(ALAP, "Ellenőrizve: ő ű Ő Ű", oldalak=[0, 2], hely="jobb_fent", meret=16, szin="#0055aa",
                           atlatszosag=0.3)
    t = szovegek(b)
    chk("szöveg elhelyezése ékezetekkel (ő ű Ő Ű)", "Ellenőrizve: ő ű Ő Ű" in t[0] and "Ellenőrizve" in t[2]
        and "Ellenőrizve" not in t[1], t[0][:120])
    chk("szöveg elhelyezése: áttetszőség (ExtGState)", re.search(rb"/ca 0\.7\s", b))
    chk("szöveg elhelyezése: az eredeti szöveg megmarad", jelek(b) == ["1", "2", "3", "4", "5"])
    semleges("szöveg elhelyezése", b)
    d = PM.megnyit(b)
    talal = PM.keres(d, 0, "Ellenőrizve")
    w, h = PM.meret(d, 0)
    chk("szöveg elhelyezése: jobb felső sarokban", talal and talal[0][0][2] > w * 0.6 and talal[0][0][1] > h * 0.85,
        talal[:1])
    b = PM.szoveg_elhelyez(ALAP, "Pontos hely", oldalak=[0], hely=(50, 100), meret=12)
    talal = PM.keres(PM.megnyit(b), 0, "Pontos")
    chk("szöveg elhelyezése mm-ben (50, 100)", talal and abs(talal[0][0][0] - 50 * PM.PT) < 3
        and abs(talal[0][0][3] - (841.89 - 100 * PM.PT)) < 4, talal[:1])
    b = PM.szoveg_elhelyez(ALAP, "Átlós\nkét sor", hely="kozep", meret=40, forgas=45)
    chk("szöveg elhelyezése forgatva, több sorban", "Átlós" in szovegek(b)[4] and "két sor" in szovegek(b)[4])
    w = PdfWriter(clone_from=PdfReader(io.BytesIO(ALAP)))
    w.pages[0].rotate(90)
    bb = io.BytesIO(); w.write(bb)
    b = PM.szoveg_elhelyez(bb.getvalue(), "Forgatott oldalon", oldalak=[0], hely="kozep_lent", meret=14)
    d = PM.megnyit(b)
    talal = PM.keres(d, 0, "Forgatott")
    chk("szöveg elhelyezése forgatott oldalon (megjelenő alsó szél)", bool(talal))
    if talal:
        ppm, kw, kh, posconv = PM.kep(d, 0, 1.0)
        _, y0, _, y1 = PM.teglalap_kepen(posconv, talal[0][0])
        chk("  … a megjelenő oldal alján", y0 > kh * 0.85, (y0, kh))
    al = os.path.join(KI, "alairas.png")
    k = Image.new("RGBA", (400, 200), (0, 0, 0, 0))
    for x in range(40, 360):
        k.putpixel((x, 100 + (x % 40) // 4), (0, 0, 120, 255))
    k.save(al)
    b = PM.kep_elhelyez(ALAP, al, oldalak=[4], hely="jobb_lent", szel_mm=50)
    d = PM.megnyit(b)
    chk("kép elhelyezése (aláírás) az 5. oldalon", PM.van_kep(d, 4) and not PM.van_kep(d, 0))
    chk("kép elhelyezése: átlátszó maszk (SMask)", b"/SMask" in b)
    kepek = PM.kep_elemzes(d)
    e = list(kepek.values())[0]
    chk("kép elhelyezése: 50 mm széles", abs(400 / (e["dpi"] / 25.4) - 50) < 0.5, e)
    semleges("kép elhelyezése", b)
    b = PM.kep_elhelyez(ALAP, os.path.join(KI, "b.jpg"), oldalak=[0], hely=(20, 20), szel_mm=30, atlatszosag=0.5)
    chk("kép elhelyezése JPEG-ből, áttetszően", PM.van_kep(PM.megnyit(b), 0) and re.search(rb"/ca 0\.5\s", b))
    b = PM.oldalszamoz(ALAP, "{n}/{ossz}", kezdo=3)
    t = szovegek(b)
    chk("oldalszámozás {n}/{ossz} a 3-tól", "3/7" in t[0] and "7/7" in t[4], [x[-12:] for x in t])
    b = PM.oldalszamoz(ALAP, "– {n}. oldal –", hely="jobb_lent", oldalak=[1, 2], meret=8)
    t = szovegek(b)
    chk("oldalszámozás: csak a kijelölt oldalakon", "1. oldal –" in t[1] and "2. oldal –" in t[2] and "oldal –" not in t[0])
    semleges("oldalszámozás", b)
    b = PM.fejlec_lablec(ALAP, fejlec="Tervező: Kiss Ödön", lablec="Lábléc {n}/{ossz} – őrzött", igazitas="bal")
    t = szovegek(b)
    chk("fej- és lábléc", "Tervező: Kiss Ödön" in t[3] and "Lábléc 4/5 – őrzött" in t[3], t[3][-60:])


def urlap_pdf():
    w = PdfWriter()
    p = w.add_blank_page(595, 842)
    helv = w._add_object(DictionaryObject({NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type1"),
                                           NameObject("/BaseFont"): NameObject("/Helvetica"),
                                           NameObject("/Encoding"): NameObject("/WinAnsiEncoding")}))
    dr = DictionaryObject({NameObject("/Font"): DictionaryObject({NameObject("/Helv"): helv})})
    mezo = DictionaryObject({NameObject("/Type"): NameObject("/Annot"), NameObject("/Subtype"): NameObject("/Widget"),
                             NameObject("/FT"): NameObject("/Tx"), NameObject("/T"): TextStringObject("nev"),
                             NameObject("/Rect"): ArrayObject([FloatObject(v) for v in (100, 700, 400, 724)]),
                             NameObject("/DA"): TextStringObject("/Helv 12 Tf 0 g"), NameObject("/F"): NumberObject(4),
                             NameObject("/P"): p.indirect_reference})

    def ap(szoveg):
        s = DecodedStreamObject()
        s.set_data(szoveg)
        s.update({NameObject("/Type"): NameObject("/XObject"), NameObject("/Subtype"): NameObject("/Form"),
                  NameObject("/BBox"): ArrayObject([FloatObject(v) for v in (0, 0, 20, 20)])})
        return w._add_object(s)
    jelolo = DictionaryObject({NameObject("/Type"): NameObject("/Annot"), NameObject("/Subtype"): NameObject("/Widget"),
                               NameObject("/FT"): NameObject("/Btn"), NameObject("/T"): TextStringObject("elfogad"),
                               NameObject("/Rect"): ArrayObject([FloatObject(v) for v in (100, 650, 120, 670)]),
                               NameObject("/V"): NameObject("/Off"), NameObject("/AS"): NameObject("/Off"),
                               NameObject("/F"): NumberObject(4),
                               NameObject("/AP"): DictionaryObject({NameObject("/N"): DictionaryObject({
                                   NameObject("/Igen"): ap(b"0 0 0 rg 2 2 16 16 re f"), NameObject("/Off"): ap(b"")})})})
    r1, r2 = w._add_object(mezo), w._add_object(jelolo)
    p[NameObject("/Annots")] = ArrayObject([r1, r2])
    w._root_object[NameObject("/AcroForm")] = DictionaryObject({
        NameObject("/Fields"): ArrayObject([r1, r2]), NameObject("/DR"): dr,
        NameObject("/DA"): TextStringObject("/Helv 12 Tf 0 g")})
    b = io.BytesIO(); w.write(b)
    return b.getvalue()


def t_urlap():
    u = urlap_pdf()
    m = {x["nev"]: x for x in PM.urlap_mezok(u)}
    chk("űrlap: két mező felismerve", set(m) == {"nev", "elfogad"} and m["nev"]["tipus"] == "szöveg"
        and m["elfogad"]["tipus"] == "jelölő" and "/Igen" in m["elfogad"]["lehetosegek"], m)
    b = PM.urlap_kitolt(u, {"nev": "Kovács Ödön", "elfogad": "Igen"})
    f = PdfReader(io.BytesIO(b)).get_fields()
    chk("űrlap kitöltése (érték visszaolvasva)", f["nev"].get("/V") == "Kovács Ödön" and f["elfogad"].get("/V") == "/Igen",
        {k: v.get("/V") for k, v in f.items()})
    semleges("űrlap kitöltése", b)
    b = PM.urlap_kitolt(u, {"nev": "Kovacs Peter 42", "elfogad": "Igen"}, lapit=True)
    r = PdfReader(io.BytesIO(b))
    chk("űrlap lapítása: nincs több mező", "/AcroForm" not in r.trailer["/Root"] and "/Annots" not in r.pages[0])
    chk("űrlap lapítása: az érték az oldal szövege lett", "Kovacs Peter 42" in szovegek(b)[0], szovegek(b)[0][:80])
    pil = PM.kep_pil(PM.megnyit(b), 0, 72)
    chk("űrlap lapítása: a jelölőnégyzet látszik", pil.getpixel((110, 842 - 660)) == (0, 0, 0), pil.getpixel((110, 182)))
    kitolt = PM.urlap_kitolt(u, {"nev": "Megjegyzes teszt", "elfogad": "Igen"})
    b, db = PM.megjegyzesek_lapitasa(kitolt)
    chk("megjegyzések lapítása", db == 2 and "/Annots" not in PdfReader(io.BytesIO(b)).pages[0]
        and "Megjegyzes teszt" in szovegek(b)[0], (db, szovegek(b)[0][:60]))
    try:
        PM.urlap_kitolt(ALAP, {"x": "1"})
        chk("űrlap nélküli PDF: hiba", False)
    except PM.Hiba:
        chk("űrlap nélküli PDF: hiba", True)


def t_kitakaras():
    # a JEL-1 a lap tetejétől ~30 mm-re, balról 20 mm-re (alapvonal) – a doboz: x 15..75, y 20..35 mm
    b = PM.kitakar(ALAP, [(0, 15, 20, 60, 15)])
    t = szovegek(b)
    pil = PM.kep_pil(PM.megnyit(b), 0, 72)
    chk("kitakarás fedő téglalappal: fekete a terület", pil.getpixel((int(40 * PM.PT), int(28 * PM.PT))) == (0, 0, 0))
    chk("kitakarás fedő téglalappal: a szöveg a fájlban marad (figyelmeztetés indokolt)", "JEL-1" in t[0])
    b = PM.kitakar(ALAP, [(0, 15, 20, 60, 15), (2, 15, 20, 60, 15)], raszter=True, dpi=100)
    t = szovegek(b)
    pil = PM.kep_pil(PM.megnyit(b), 0, 72)
    chk("kitakarás raszterezéssel: a szöveg ténylegesen eltűnt", "JEL-1" not in t[0] and "JEL-3" not in t[2])
    chk("kitakarás raszterezéssel: a többi oldal érintetlen", "JEL-2" in t[1] and "JEL-5" in t[4])
    chk("kitakarás raszterezéssel: fekete a terület, a lap mérete marad", pil.getpixel((int(40 * PM.PT), int(28 * PM.PT)))[0] < 30
        and abs(MB(b)[2] - 595.28) < 1)
    semleges("kitakarás", b)


# ------------------------------------------------------------------ védelem, adatok
def t_vedelem():
    b = PM.titkosit(ALAP, "titok123", "tulaj456", nyomtatas=True, masolas=False)
    r = PdfReader(io.BytesIO(b))
    chk("titkosítás: védett", r.is_encrypted and PM.titkositott(b))
    chk("titkosítás: AES-256 (V5 / R6)", int(r.trailer["/Encrypt"]["/V"]) == 5 and int(r.trailer["/Encrypt"]["/R"]) == 6)
    try:
        PM.megnyit(b)
        chk("titkosítás: jelszó nélkül nem nyílik", False)
    except PM.JelszoHiba:
        chk("titkosítás: jelszó nélkül nem nyílik", True)
    import pypdfium2 as pdfium
    d = pdfium.PdfDocument(b, password="titok123")
    chk("titkosítás: a PDFium a jelszóval megnyitja (szabványos)", "JEL-1" in d[0].get_textpage().get_text_range())
    perm = int(r.trailer["/Encrypt"]["/P"]) & 0xFFFFFFFF
    chk("titkosítás: nyomtatás engedve, másolás tiltva", perm & 4 and not perm & 16)
    try:
        PM.jelszo_eltavolit(b, "rossz")
        chk("rossz jelszó: hiba", False)
    except PM.JelszoHiba:
        chk("rossz jelszó: hiba", True)
    v = PM.jelszo_eltavolit(b, "titok123")
    chk("védelem eltávolítása", not PM.titkositott(v) and jelek(v) == ["1", "2", "3", "4", "5"])
    v = PM.jelszo_eltavolit(b, "tulaj456")
    chk("védelem eltávolítása a tulajdonosi jelszóval", not PM.titkositott(v))
    chk("megnyitás jelszóval", len(PM.megnyit(b, jelszo="titok123")) == 5)
    semleges("védelem eltávolítása", v)
    b = PM.titkosit(ALAP, "", None, masolas=False)
    chk("csak jogkorlátozás (jelszó nélkül nyílik)", PM.titkositott(b) and len(pdfium.PdfDocument(b)) == 5)


def t_adatok():
    b = PM.metaadat_beallit(ALAP, {"Title": "Új cím – ő", "Author": "Szabó Ű.", "Subject": "Tárgy", "Keywords": "kulcs, szó"})
    m = PM.metaadat_olvas(b)
    chk("metaadat beállítása", m == {"Title": "Új cím – ő", "Author": "Szabó Ű.", "Subject": "Tárgy", "Keywords": "kulcs, szó"}, m)
    semleges("metaadat", b)
    b2 = PM.metaadat_beallit(b, {"Author": ""})
    chk("metaadat: üres érték törli a mezőt", PM.metaadat_olvas(b2)["Author"] == "" and PM.metaadat_olvas(b2)["Title"])
    b = PM.metaadat_torol(b)
    r = PdfReader(io.BytesIO(b))
    chk("minden metaadat törlése", not (r.metadata or {}) and "/Metadata" not in r.trailer["/Root"], r.metadata)
    mod = PM.szoveg_elhelyez(ALAP, "Módosítás", oldalak=[2], meret=12)
    mod = PM.duplikal(mod, [4])
    na, nb, elt = PM.osszehasonlit(ALAP, mod)
    chk("összehasonlítás: a 3. oldal és a többlet oldal eltér", (na, nb) == (5, 6) and [e[0] for e in elt] == [2, 5]
        and "Módosítás" in elt[0][1], elt)
    na, nb, elt = PM.osszehasonlit(ALAP, PM.atrendez(ALAP, range(5)))
    chk("összehasonlítás: azonos szöveg – nincs eltérés", not elt)
    hibas = bytearray(ALAP)
    i = hibas.rfind(b"startxref")
    hibas[i + 10:i + 20] = b"999999\n%%E"
    b = PM.javit(bytes(hibas))
    chk("javítás (hibás kereszthivatkozás)", jelek(b) == ["1", "2", "3", "4", "5"] and PdfReader(io.BytesIO(b), strict=True).pages)
    semleges("javítás", b)
    ut = os.path.join(KI, "mentes.pdf")
    PM.ment(PM.megnyit(ALAP), ut)
    semleges("mentés (PDFium után)", open(ut, "rb").read())


for nev, fn in (("oldalak", t_oldalak), ("geometria", t_geometria), ("átalakítás", t_atalakitas),
                ("tartalom", t_tartalom), ("űrlap", t_urlap), ("kitakarás", t_kitakaras), ("védelem", t_vedelem),
                ("adatok", t_adatok)):
    lepes(nev, fn)


# ------------------------------------------------------------------ felület (füstpróba)
def t_felulet():
    import bemeres_app as BA
    from tkinter import filedialog, messagebox, simpledialog
    uzenetek = []
    for n in ("showinfo", "showwarning", "showerror"):
        setattr(messagebox, n, lambda *a, **k: uzenetek.append(a[1] if len(a) > 1 else k.get("message", "")))
    messagebox.askyesno = lambda *a, **k: False
    app = BA.App()

    def pump(s):
        t = time.time()
        while time.time() - t < s:
            app.update()
            time.sleep(0.02)

    def var(p, s=60):
        t = time.time()
        while p._fut and time.time() - t < s:
            pump(0.1)
        pump(0.2)
    alap = os.path.join(KI, "felulet.pdf")
    open(alap, "wb").write(ALAP)
    app.folap.select(5)
    p = app.pdf
    pump(0.5)
    p.megnyit(alap)
    pump(0.5)
    chk("felület: megnyitva", p.doc is not None and len(p.doc) == 5)
    p.ugras(0)
    p.mozgat_le()
    var(p)
    chk("felület: oldal lejjebb", jelek(PM.bajtok(p.doc))[:2] == ["2", "1"] and p.oldal == 1 and p.modosult)
    p.visszavon()
    pump(0.3)
    chk("felület: visszavonás", jelek(PM.bajtok(p.doc))[:2] == ["1", "2"])
    p.oldal_mod.set("mind")
    p.szam_formatum.set("{n}/{ossz}")
    p.oldalszamoz()
    var(p)
    chk("felület: oldalszámozás", "5/5" in PM.szoveg(p.doc, 4))
    p.szov_szoveg.delete("1.0", "end")
    p.szov_szoveg.insert("1.0", "Jóváhagyva – ő ű")
    p.oldal_mod.set("aktualis")
    p.ugras(1)
    p.szoveg_elhelyez()
    var(p)
    chk("felület: szöveg elhelyezése az aktuális oldalra", "Jóváhagyva – ő ű" in PM.szoveg(p.doc, 1)
        and "Jóváhagyva" not in PM.szoveg(p.doc, 0))
    p.tart.set("1-2")
    p.forgat(90)
    pump(0.3)
    chk("felület: forgatás tartományra", p.doc[0].get_rotation() == 90 and p.doc[1].get_rotation() == 90
        and p.doc[2].get_rotation() == 0)
    p.visszavon()
    pump(0.3)
    chk("felület: forgatás visszavonása", p.doc[0].get_rotation() == 0)
    p.tart.set("")
    d = os.path.join(KI, "felulet_feloszt")
    filedialog.askdirectory = lambda **k: d
    p.feloszt_mod.set("n")
    p.feloszt_n.set(2)
    p.feloszt()
    var(p)
    chk("felület: felosztás (háttérszálon)", len(glob.glob(os.path.join(d, "*.pdf"))) == 3, uzenetek[-1:])
    vedett = os.path.join(KI, "felulet_vedett.pdf")
    filedialog.asksaveasfilename = lambda **k: vedett
    p.jelszo1.set("abc12345")
    p.jelszo2.set("abc12345")
    p.titkosit()
    var(p)
    chk("felület: védett másolat mentése", os.path.isfile(vedett) and PM.titkositott(open(vedett, "rb").read()))
    chk("felület: a jelszómezők kiürülnek", p.jelszo1.get() == "" and p.jelszo2.get() == "")
    simpledialog.askstring = lambda *a, **k: "abc12345"
    messagebox.askyesno = lambda *a, **k: True          # a nem mentett módosítások eldobása
    p.megnyit(vedett)
    messagebox.askyesno = lambda *a, **k: False
    pump(0.5)
    chk("felület: védett PDF megnyitása jelszóval", p.doc is not None and len(p.doc) == 5 and p.ut == vedett)
    for k, v in (("Title", "Felületi cím"), ("Author", "Próba Ödön")):
        p.meta_v[k].set(v)
    p.metaadat_ment()
    var(p)
    chk("felület: metaadat", PM.metaadat_olvas(PM.bajtok(p.doc))["Author"] == "Próba Ödön")
    kimenet = os.path.join(KI, "felulet_mentve.pdf")
    filedialog.asksaveasfilename = lambda **k: kimenet
    p.ment()
    pump(0.3)
    chk("felület: mentés másként", os.path.isfile(kimenet) and not p.modosult)
    semleges("felület: mentés", open(kimenet, "rb").read())
    png = os.path.join(KI, "a.png")
    filedialog.askopenfilenames = lambda **k: [png, os.path.join(KI, "b.jpg")]
    kp = os.path.join(KI, "felulet_kepek.pdf")
    filedialog.asksaveasfilename = lambda **k: kp
    p.kepekbol_pdf()
    var(p)
    chk("felület: képekből PDF", os.path.isfile(kp) and len(PdfReader(kp).pages) == 2)
    for csop in p._csoport_lapok:
        p.csoport_v.set(csop)
        p._csoport_valt()
        pump(0.1)
    p.csoport_v.set("Oldalak")
    p._csoport_valt()
    pump(0.3)
    from PIL import ImageGrab
    try:
        ImageGrab.grab().save(os.path.join(KI, "pdf_szerk.png"))
    except Exception:
        pass
    app.destroy()


lepes("felület", t_felulet)
print("HIBÁS LÉPÉSEK:", ", ".join(hibak) if hibak else "nincs")
