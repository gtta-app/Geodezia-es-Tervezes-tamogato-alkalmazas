# -*- coding: utf-8 -*-
# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Dokumentációkészítő a „Geodéziai számítások” fülhöz, a GeoCalc munkarészeinek szerkezetében.

  <név>_00_Teljes_dokumentáció.docx – előlap tartalomjegyzékkel + minden munkarész egy fájlban (nyomtatáshoz)
  <név>_Műszaki_leírás.docx         – a munka adatai, a mérés és a számítás összefoglalása, pontossági adatok
  <név>_Mérési_jegyzőkönyv.docx     – álláspontonként: Psz, Hz, Zi, Tf, Tv, Mj, Jelleg, Tvet, dM
  <név>_Koordinátajegyzék.docx      – felhasznált alappontok, új pontok, részletpontok, többször mért részletpontok
  <név>_Koordinátajegyzék.xlsx      – ugyanez táblázatkezelőhöz
  <név>_Számítási_jegyzőkönyv.docx  – felhasznált koordináták + a programban elvégzett számítások jegyzőkönyve
  <név>_Területkimutatás.docx       – területszámítások és összesítés
  <név>_Mérési_vázlat.dxf           – pontok, pontszámok, mérési irányok, vonalak
  + kérésre mindegyik PDF-ben is (a gépen lévő Word végzi az átalakítást)

A docx-fájlokat saját, kis író készíti (a python-docx csomag natív része ezen a gépen tiltott)."""
import datetime, math, os, re, subprocess, zipfile
from xml.sax.saxutils import escape

import geo_mag as G
import geo_io as IO

HONAP = ["január", "február", "március", "április", "május", "június", "július", "augusztus", "szeptember", "október",
         "november", "december"]


def datum_szoveg(d):
    return f"{d.year}. {HONAP[d.month - 1]} {d.day}."


class Docx:
    """Minimális Word-dokumentum író: címsor, bekezdés, táblázat, előformázott szöveg, lábléc oldalszámmal,
    több (álló/fekvő) szakasz egy dokumentumban."""
    def __init__(self, fekvo=False, lablec=""):
        self.t, self.fekvo, self.lablec = [], fekvo, lablec

    @staticmethod
    def _run(s, felkover=False, meret=11, betu="Calibri", dolt=False):
        rp = f'<w:rFonts w:ascii="{betu}" w:hAnsi="{betu}" w:cs="{betu}"/>' + ("<w:b/>" if felkover else "") + \
             ("<w:i/>" if dolt else "") + f'<w:sz w:val="{int(meret * 2)}"/><w:szCs w:val="{int(meret * 2)}"/>'
        return "".join(f'<w:r><w:rPr>{rp}</w:rPr>' + ("<w:br/>" if i else "") +
                       f'<w:t xml:space="preserve">{escape(x)}</w:t></w:r>' for i, x in enumerate(str(s).split("\n")))

    def bek(self, s="", felkover=False, meret=11, igazit="left", utan=120, elott=0, dolt=False, betu="Calibri"):
        self.t.append(f'<w:p><w:pPr><w:spacing w:before="{elott}" w:after="{utan}"/><w:jc w:val="{igazit}"/></w:pPr>'
                      + self._run(s, felkover, meret, betu, dolt) + "</w:p>")

    def cim(self, s, szint=1):
        self.bek(s, True, {0: 22, 1: 15, 2: 12}[szint], "center" if szint == 0 else "left", 160, 240 if szint else 0)

    def adatsor(self, nev, ertek):
        self.t.append('<w:p><w:pPr><w:spacing w:after="60"/><w:tabs><w:tab w:val="left" w:pos="3400"/></w:tabs></w:pPr>'
                      + self._run(nev + ":", True) + '<w:r><w:tab/></w:r>' + self._run(ertek) + "</w:p>")

    def mono(self, szoveg, meret=8):
        for sor in szoveg.split("\n"):
            self.t.append('<w:p><w:pPr><w:spacing w:before="0" w:after="0" w:line="220" w:lineRule="auto"/></w:pPr>'
                          + self._run(sor, False, meret, "Consolas") + "</w:p>")

    def tabla(self, fej, sorok, szel=None, meret=9, jobbra=()):
        """szel: oszlopszélességek twip-ben (1 cm = 567); jobbra: a jobbra igazított oszlopok indexei.
        Az „#”-sel kezdődő sor kiemelt (félkövér, színezett)."""
        n = len(fej)
        szel = szel or [int((15400 if self.fekvo else 9600) / n)] * n
        keret = "".join(f'<w:{o} w:val="single" w:sz="4" w:space="0" w:color="808080"/>'
                        for o in ("top", "left", "bottom", "right", "insideH", "insideV"))
        x = [f'<w:tbl><w:tblPr><w:tblW w:w="{sum(szel)}" w:type="dxa"/><w:tblBorders>{keret}</w:tblBorders>'
             '<w:tblCellMar><w:left w:w="70" w:type="dxa"/><w:right w:w="70" w:type="dxa"/></w:tblCellMar></w:tblPr>'
             "<w:tblGrid>" + "".join(f'<w:gridCol w:w="{w}"/>' for w in szel) + "</w:tblGrid>"]

        def sor(cellak, fejlec=False, kiemelt=False):
            r = "<w:tr>" + ("<w:trPr><w:tblHeader/></w:trPr>" if fejlec else "")
            for i, c in enumerate(cellak):
                r += (f'<w:tc><w:tcPr><w:tcW w:w="{szel[i]}" w:type="dxa"/>'
                      + ('<w:shd w:val="clear" w:color="auto" w:fill="E5E7EB"/>' if fejlec else
                         '<w:shd w:val="clear" w:color="auto" w:fill="EFF6FF"/>' if kiemelt else "") + "</w:tcPr>"
                      f'<w:p><w:pPr><w:spacing w:before="20" w:after="20"/><w:jc w:val="'
                      f'{"center" if fejlec else "right" if i in jobbra else "left"}"/></w:pPr>'
                      + self._run(c, fejlec or kiemelt, meret) + "</w:p></w:tc>")
            return r + "</w:tr>"
        x.append(sor(fej, True))
        for s in sorok:
            kiemelt = bool(s) and s[0] == "#"
            x.append(sor(list(s[1:] if kiemelt else s) + [""] * (n - len(s) + (1 if kiemelt else 0)), False, kiemelt))
        x.append("</w:tbl>")
        self.t.append("".join(x))
        self.bek("", utan=60)

    def oldaltores(self):
        self.t.append('<w:p><w:r><w:br w:type="page"/></w:r></w:p>')

    @staticmethod
    def _sect(fekvo):
        lap = ('<w:pgSz w:w="16838" w:h="11906" w:orient="landscape"/>' if fekvo else '<w:pgSz w:w="11906" w:h="16838"/>')
        return (f'<w:sectPr><w:footerReference w:type="default" r:id="rId1"/>{lap}'
                '<w:pgMar w:top="1134" w:right="1134" w:bottom="1134" w:left="1134" w:header="567" w:footer="567" '
                'w:gutter="0"/></w:sectPr>')

    def hozzafuz(self, masik):
        """Egy másik dokumentum tartalmának hozzáfűzése új szakaszként (a saját tájolásával)."""
        self.t.append(f'<w:p><w:pPr>{self._sect(self.fekvo)}</w:pPr></w:p>')
        self.t += masik.t
        self.fekvo = masik.fekvo

    def alairas(self, hely_datum, nevek):
        self.bek("", utan=400)
        self.bek(hely_datum)
        self.bek("", utan=500)
        szel = [int(9000 / len(nevek))] * len(nevek)
        cellak = "".join(f'<w:tc><w:tcPr><w:tcW w:w="{w}" w:type="dxa"/></w:tcPr><w:p><w:pPr><w:jc w:val="center"/></w:pPr>'
                         + self._run("………………………………………\n" + n, False, 10) + "</w:p></w:tc>" for w, n in zip(szel, nevek))
        self.t.append(f'<w:tbl><w:tblPr><w:tblW w:w="9000" w:type="dxa"/><w:jc w:val="center"/></w:tblPr><w:tr>{cellak}</w:tr></w:tbl>')

    def ment(self, ut):
        ns = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" ' \
             'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
        doc = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:document {ns}><w:body>' + "".join(self.t)
               + self._sect(self.fekvo) + "</w:body></w:document>")
        kicsi = '<w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri"/><w:sz w:val="16"/><w:szCs w:val="16"/></w:rPr>'
        mezo = lambda k: (f'<w:r>{kicsi}<w:fldChar w:fldCharType="begin"/></w:r><w:r>{kicsi}<w:instrText xml:space="preserve"> {k} '
                          f'</w:instrText></w:r><w:r>{kicsi}<w:fldChar w:fldCharType="separate"/></w:r><w:r>{kicsi}<w:t>1</w:t></w:r>'
                          f'<w:r>{kicsi}<w:fldChar w:fldCharType="end"/></w:r>')
        lab = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:ftr {ns}><w:p><w:pPr><w:jc w:val="center"/></w:pPr>'
               + self._run(self.lablec + ("  –  " if self.lablec else ""), False, 8) + mezo("PAGE") + self._run(" / ", False, 8)
               + mezo("NUMPAGES") + "</w:p></w:ftr>")
        with zipfile.ZipFile(ut, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("[Content_Types].xml",
                       '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                       '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                       '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                       '<Default Extension="xml" ContentType="application/xml"/>'
                       '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.'
                       'wordprocessingml.document.main+xml"/>'
                       '<Override PartName="/word/footer1.xml" ContentType="application/vnd.openxmlformats-officedocument.'
                       'wordprocessingml.footer+xml"/></Types>')
            z.writestr("_rels/.rels",
                       '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                       '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                       '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/'
                       'officeDocument" Target="word/document.xml"/></Relationships>')
            z.writestr("word/_rels/document.xml.rels",
                       '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                       '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                       '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/'
                       'footer" Target="footer1.xml"/></Relationships>')
            z.writestr("word/document.xml", doc)
            z.writestr("word/footer1.xml", lab)


def _fejlec(d, munkaresz, adat):
    d.bek(adat.get("ceg", ""), True, 12, "center", 0)
    if adat.get("ceg_cim"):
        d.bek(adat["ceg_cim"], False, 9, "center", 200)
    d.cim(munkaresz, 0)
    d.bek(adat.get("munka", ""), True, 13, "center", 60)
    if adat.get("hely"):
        d.bek(adat["hely"], False, 11, "center", 240)
    d.adatsor("Munkaszám", adat.get("munkaszam", ""))
    if adat.get("megrendelo"):
        d.adatsor("Megrendelő", adat["megrendelo"])
    d.adatsor("Készítette", adat.get("keszito", ""))
    d.adatsor("Kelt", datum_szoveg(adat["kelt"]))
    d.bek("", utan=120)


def _rendszer(d, adat):
    d.bek(f"{adat.get('vetulet', 'EOV')} vetület,  {adat.get('magassagi', 'EOMA (Balti)')} magasság", dolt=True, meret=9)


def _sz(x, t=3):
    return "" if x is None else f"{x:.{t}f}"


def _alairas(d, adat):
    d.alairas(f"{adat.get('kelt_hely', '')}{', ' if adat.get('kelt_hely') else ''}{datum_szoveg(adat['kelt'])}",
              [(adat.get("keszito") or "") + "\nmunkát végző"] + ([adat["ellenor"] + "\nellenőrizte"] if adat.get("ellenor") else []))


def pont_csoportok(ad):
    """A pontok csoportosítása a GeoCalc-koordinátajegyzék szerint: felhasznált alappontok, új (kiegyenlített vagy
    számított) pontok, részletpontok, egyéb (csak betöltött) pontok."""
    allt = {a["id"] for a in ad.allasok}
    mert = allt | {m["id"] for a in ad.allasok for m in a["mer"]}
    alap, uj, reszlet, egyeb = [], [], [], []
    for p in sorted(ad.coo, key=G.rendez_kulcs):
        c = ad.coo[p]
        if c.get("E") is None and c.get("Z") is None:
            continue
        if c.get("reszlet"):
            reszlet.append(p)
        elif c.get("mE") is not None or c.get("mZ") is not None or (c.get("elozetes") and p in mert):
            uj.append(p)
        elif p in mert:
            alap.append(p)
        else:
            egyeb.append(p)
    return alap, uj, reszlet, egyeb


def szamitasok_listaja(jk_szoveg):
    """A számítási jegyzőkönyv szakaszcímei (a kötőjeles aláhúzás előtti sorok), pontszámok nélkül, darabszámmal."""
    sorok = jk_szoveg.split("\n")
    db = {}
    for i in range(len(sorok) - 1):
        if sorok[i].strip() and re.fullmatch(r"-{10,}", sorok[i + 1].strip()):
            nev = re.sub(r"\s*\[.*?\]\s*$", "", re.split(r" – |: ", sorok[i].strip())[0]).strip()
            nev = re.sub(r"\s+\d+\.$", "", nev)
            if nev.isupper():                          # pl. „AUTOMATIKUS FELDOLGOZÁS” – ez nem külön számítás
                continue
            db[nev] = db.get(nev, 0) + 1
    return db


# ------------------------------------------------------------------ munkarészek
def muszaki_leiras(ad, P, adat, jk_szoveg, teruletek=None):
    d = Docx(lablec=f"{adat.get('munka', '')} – Műszaki leírás")
    _fejlec(d, "MŰSZAKI LEÍRÁS", adat)
    s = ad.statisztika()
    d.cim("1. A munka tárgya")
    d.bek(adat.get("targy") or (f"Geodéziai felmérés és számítás: {adat.get('munka', '')}"
                                + (f", {adat['hely']}" if adat.get("hely") else "")).rstrip(". ") + ".", igazit="both")
    d.cim("2. Vonatkoztatási rendszer")
    d.bek(f"Vízszintes rendszer: {adat.get('vetulet', 'EOV')}.   Magassági rendszer: {adat.get('magassagi', 'EOMA (Balti)')}.")
    d.cim("3. A mérés")
    if adat.get("meres_ideje"):
        d.adatsor("A mérés ideje", adat["meres_ideje"])
    d.adatsor("Alkalmazott műszer", adat.get("muszer") or str(ad.par.get(55, "")) or "–")
    d.adatsor("Az adatok forrása", os.path.basename(ad.utvonal) if ad.utvonal else ad.nev)
    d.adatsor("Álláspontok száma", f"{s['allaspontok']} ({s['allas_rekord']} felállás)")
    d.adatsor("Mérések (irányzások) száma", str(s["meresek"]))
    d.adatsor("Pontok száma", f"{s['pontok']}, ebből koordinátával rendelkezik {s['ismert']}, magassággal {s['magassag']}")
    alap, uj, reszlet, _ = pont_csoportok(ad)
    d.cim("4. A számítás")
    lista = szamitasok_listaja(jk_szoveg)
    if lista:
        d.bek("Az elvégzett számítások (részletesen a Számítási jegyzőkönyvben):")
        for nev, db in lista.items():
            d.bek(f"•  {nev}" + (f"  ({db} alkalommal)" if db > 1 else ""), utan=30)
    else:
        d.bek("A koordináták számítás nélkül, a betöltött állományból származnak.")
    d.bek(f"Számítási paraméterek: iránymérés középhibája {P.std_irany:g}\", távmérés középhibája {P.std_tav1:g} mm + "
          f"{P.std_tav2:g} mm/km" + (f", vetületi redukció {P.vet_red:g} mm/km" if P.vet_red else "")
          + (f", átlagos magasság {P.atl_mag:g} m" if P.atl_mag else "")
          + f"; földgörbület és refrakció javítása: {'figyelembe véve' if P.refrakcio else 'nincs alkalmazva'}.",
          igazit="both", elott=120)
    fej = 5
    kieg = [p for p in uj if ad.coo[p].get("mE") is not None]
    if kieg:
        d.cim(f"{fej}. Pontossági adatok")
        fej += 1
        me = [math.hypot(ad.coo[p]["mE"], ad.coo[p].get("mN") or 0) * 1000 for p in kieg]
        mz = [ad.coo[p]["mZ"] * 1000 for p in kieg if ad.coo[p].get("mZ") is not None]
        d.bek(f"A kiegyenlítéssel meghatározott pontok száma: {len(kieg)}. A vízszintes ponthiba legnagyobb értéke "
              f"{max(me):.1f} mm, átlaga {sum(me) / len(me):.1f} mm"
              + (f"; a magassági középhiba legnagyobb értéke {max(mz):.1f} mm" if mz else "") + ".", igazit="both")
        d.tabla(["Pontszám", "Y", "X", "M", "mY [mm]", "mX [mm]", "mM [mm]"],
                [(p, _sz(ad.coo[p]["E"]), _sz(ad.coo[p]["N"]), _sz(ad.coo[p].get("Z")), _sz(ad.coo[p]["mE"] * 1000, 1),
                  _sz((ad.coo[p].get("mN") or 0) * 1000, 1),
                  _sz(ad.coo[p]["mZ"] * 1000, 1) if ad.coo[p].get("mZ") is not None else "") for p in kieg],
                [1500, 1700, 1700, 1400, 1100, 1100, 1100], jobbra=(1, 2, 3, 4, 5, 6))
    if alap:
        d.cim(f"{fej}. Felhasznált alappontok")
        fej += 1
        d.bek(", ".join(alap[:200]) + (" …" if len(alap) > 200 else ""), igazit="both")
    if reszlet:
        tobb = sum(1 for p in reszlet if ad.coo[p].get("tobb"))
        d.bek(f"Részletpontok száma: {len(reszlet)}" + (f", ebből többször mért: {tobb}" if tobb else "") + ".")
    if teruletek:
        d.cim(f"{fej}. Területek")
        fej += 1
        for nev, pontok, T, K in teruletek:
            d.bek(f"{nev}: {T:.2f} m²  ({T / 10000:.4f} ha), kerület {K:.2f} m  –  pontok: {' – '.join(pontok)}")
    if adat.get("megjegyzes"):
        d.cim("Megjegyzés")
        d.bek(adat["megjegyzes"], igazit="both")
    d.cim("Munkarészek")
    for m in adat.get("munkareszek", []):
        d.bek("•  " + m, utan=30)
    _alairas(d, adat)
    return d


def meresi_jegyzokonyv(ad, P, adat):
    """GeoCalc-szerű mérési jegyzőkönyv: álláspontonként Psz, Hz, Zi, Tf, Tv, Mj, Jelleg, Tvet, dM."""
    d = Docx(fekvo=True, lablec=f"{adat.get('munka', '')} – Mérési jegyzőkönyv")
    _fejlec(d, "MÉRÉSI JEGYZŐKÖNYV", adat)
    d.bek(f"Szögek: {'fok-perc-másodperc' if P.szog == 'DMS' else 'újfok (gon)' if P.szog == 'GON' else 'tizedes fok'}; "
          "távolságok és magasságok méterben.  Hz – vízszintes irányérték, Zi – zenitszög, Tf – ferde távolság, "
          "Tv – vízszintes távolság, Mj – jelmagasság, Tvet – vetületi (redukált) távolság, dM – magasságkülönbség.",
          dolt=True, meret=9)
    sz = lambda a: G.szog_ir(a, P.szog)
    for i, a in enumerate(ad.allasok, 1):
        d.bek(f"[{i}] sz. álláspont: {a['id']}" + (f"        Műszermagasság = {a['ih']:.3f}" if a.get("ih") is not None else "")
              + (f"        Zk = {sz(a['ori'])}" if a.get("ori") is not None else ""), True, 11, elott=120, utan=60)
        sorok = []
        for m in a["mer"]:
            tv = G.vtav(m)
            tvet = G.vtav(m, P)                       # vetületi és tengerszintre redukált (ha nincs redukció: = Tv)
            dm = G.magkul(a, m, P, ad)
            sorok.append((m["id"], sz(m.get("hz")), sz(m.get("v")), _sz(m.get("ft")), _sz(tv), _sz(m.get("jm")),
                          m.get("kod") or "", _sz(tvet), _sz(dm)))
        d.tabla(["Psz", "Hz", "Zi", "Tf", "Tv", "Mj", "Jelleg", "Tvet", "dM"], sorok,
                [1700, 1700, 1700, 1500, 1500, 1100, 2600, 1500, 1500], jobbra=(1, 2, 3, 4, 5, 7, 8))
    _alairas(d, adat)
    return d


def koordinatajegyzek(ad, P, adat):
    """GeoCalc-szerű koordinátajegyzék: felhasznált alappontok, új pontok, részletpontok, többször mért részletpontok."""
    d = Docx(lablec=f"{adat.get('munka', '')} – Koordinátajegyzék")
    _fejlec(d, "KOORDINÁTAJEGYZÉK", adat)
    _rendszer(d, adat)
    alap, uj, reszlet, egyeb = pont_csoportok(ad)
    t = P.tizedes
    fej, szel, jobb = ["Pontszám", "Y", "X", "M", "Jelölés"], [1800, 2000, 2000, 1600, 2200], (1, 2, 3)
    sor = lambda p: (p, _sz(ad.coo[p].get("E"), t), _sz(ad.coo[p].get("N"), t), _sz(ad.coo[p].get("Z"), t),
                     ad.coo[p].get("kod") or "")
    osszes = 0
    for cim, lista in (("Felhasznált alappontok", alap), ("Új pontok", uj), ("Részletpontok", reszlet),
                       ("Pontok" if not (alap or uj or reszlet) else "Egyéb pontok", egyeb)):
        if lista:
            d.cim(f"{cim}  ({len(lista)} db)", 2)
            d.tabla(fej, [sor(p) for p in lista], szel, jobbra=jobb)
            osszes += len(lista)
    tobb = [p for p in reszlet if ad.coo[p].get("tobb")]
    if tobb:
        d.cim("Többször mért részletpontok koordinátáinak kimutatása", 2)
        sorok = []
        for p in tobb:
            c = ad.coo[p]
            for allas, E, N, Z in c["tobb"]:
                sorok.append((f"{p} / {allas}", _sz(E, t), _sz(N, t), _sz(Z, t),
                              f"{(E - c['E']) * 1000:+.0f} / {(N - c['N']) * 1000:+.0f} mm"))
            sorok.append(("#", p + "  közép", _sz(c["E"], t), _sz(c["N"], t), _sz(c.get("Z"), t), ""))
        d.tabla(["Pontszám / ÁP", "Y", "X", "M", "Eltérés a középtől (Y / X)"], sorok, [1900, 2000, 2000, 1600, 2100],
                jobbra=(1, 2, 3, 4))
    d.bek(f"Összesen {osszes} pont.", True)
    _alairas(d, adat)
    return d, osszes


def koordinatajegyzek_xlsx(ad, P, adat, ut):
    import openpyxl
    from openpyxl.styles import Alignment, Font, PatternFill
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Koordinátajegyzék"
    ws.append([adat.get("munka", "")])
    ws.append([f"Munkaszám: {adat.get('munkaszam', '')}   Kelt: {datum_szoveg(adat['kelt'])}   "
               f"{adat.get('vetulet', 'EOV')} vetület, {adat.get('magassagi', 'EOMA (Balti)')} magasság"])
    ws.append([])
    ws.append(["Pontszám", "Y", "X", "M", "Jelölés", "Csoport", "mY [mm]", "mX [mm]", "mM [mm]"])
    ws["A1"].font = Font(bold=True, size=13)
    for c in ws[4]:
        c.font = Font(bold=True)
        c.fill = PatternFill("solid", fgColor="E5E7EB")
        c.alignment = Alignment(horizontal="center")
    alap, uj, reszlet, egyeb = pont_csoportok(ad)
    for csoport, lista in (("alappont", alap), ("új pont", uj), ("részletpont", reszlet), ("", egyeb)):
        for p in lista:
            c = ad.coo[p]
            mm = lambda k: round(c[k] * 1000, 1) if c.get(k) is not None else None
            ws.append([p, c.get("E"), c.get("N"), c.get("Z"), c.get("kod") or "", csoport, mm("mE"), mm("mN"), mm("mZ")])
    for sor in ws.iter_rows(min_row=5, min_col=2, max_col=4):
        for c in sor:
            c.number_format = "0." + "0" * P.tizedes
    for o, w in zip("ABCDEFGHI", (14, 14, 14, 12, 14, 12, 10, 10, 10)):
        ws.column_dimensions[o].width = w
    ws.freeze_panes = "A5"
    import sablonok as SB
    SB.xlsx_ment(wb, ut)                          # szerző/alkalmazásnév („openpyxl”) nélkül


def szamitasi_jegyzokonyv(ad, P, adat, jk_szoveg):
    """GeoCalc-szerű számítási jegyzőkönyv: „Felhasznált koordináták”, majd a számítások jegyzőkönyve."""
    d = Docx(fekvo=True, lablec=f"{adat.get('munka', '')} – Számítási jegyzőkönyv")
    _fejlec(d, "SZÁMÍTÁSI JEGYZŐKÖNYV", adat)
    _rendszer(d, adat)
    alap, _, _, _ = pont_csoportok(ad)
    if alap:
        d.cim("Felhasznált koordináták", 2)
        d.tabla(["Pontszám", "Y", "X", "M", "Kód"],
                [(p, _sz(ad.coo[p].get("E")), _sz(ad.coo[p].get("N")), _sz(ad.coo[p].get("Z")), ad.coo[p].get("kod") or "")
                 for p in alap], [2400, 2800, 2800, 2200, 2800], jobbra=(1, 2, 3))
    d.cim("Számítások", 2)
    d.mono(jk_szoveg.strip() or "(nem készült számítás)")
    _alairas(d, adat)
    return d


def teruletkimutatas(ad, adat, teruletek):
    d = Docx(lablec=f"{adat.get('munka', '')} – Területkimutatás")
    _fejlec(d, "TERÜLETKIMUTATÁS", adat)
    _rendszer(d, adat)
    ossz = 0.0
    for nev, pontok, T, K in teruletek:
        d.cim(f"Területszámítás – {nev}", 2)
        sorok = []
        for i, p in enumerate(pontok):
            c, k = ad.coo[p], ad.coo[pontok[(i + 1) % len(pontok)]]
            sorok.append((p, _sz(c["E"]), _sz(c["N"]), _sz(G.tav(c, k))))
        d.tabla(["Pontszám", "Y", "X", "Oldalhossz a következő pontig [m]"], sorok, [1600, 2000, 2000, 3400], jobbra=(1, 2, 3))
        d.bek(f"Terület = {T:.2f} m²  ({T / 10000:.4f} ha),   kerület = {K:.2f} m,   "
              f"egész m²-re kerekítve: {round(T):.0f} m²", True)
        ossz += T
    if len(teruletek) > 1:
        d.bek(f"Az előző területek összesen: {ossz:.2f} m²  ({ossz / 10000:.4f} ha)", True, 12, elott=200)
    _alairas(d, adat)
    return d


def eloap(adat, tartalom):
    d = Docx(lablec=adat.get("munka", ""))
    d.bek("", utan=1600)
    d.bek(adat.get("ceg", ""), True, 14, "center", 0)
    if adat.get("ceg_cim"):
        d.bek(adat["ceg_cim"], False, 10, "center", 900)
    d.bek("GEODÉZIAI MUNKARÉSZEK", True, 26, "center", 300)
    d.bek(adat.get("munka", ""), True, 16, "center", 120)
    if adat.get("hely"):
        d.bek(adat["hely"], False, 13, "center", 900)
    for k, n in (("munkaszam", "Munkaszám"), ("megrendelo", "Megrendelő"), ("keszito", "Készítette"), ("ellenor", "Ellenőrizte")):
        if adat.get(k):
            d.adatsor(n, adat[k])
    d.adatsor("Kelt", datum_szoveg(adat["kelt"]))
    d.bek("", utan=500)
    d.bek("Tartalom", True, 13, utan=120)
    for i, m in enumerate(tartalom, 1):
        d.bek(f"{i}.  {m}", utan=40)
    return d


def word_van():
    try:
        import winreg
        winreg.CloseKey(winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, r"Word.Application\CLSID"))
        return True
    except OSError:
        return False


def pdf_word(docx_utak):
    """A docx-fájlok PDF-be mentése a gépen lévő Worddel. Vissza: (elkészült pdf-ek, hibaüzenet vagy None)."""
    if not docx_utak:
        return [], None
    lista = "@(" + ",".join("'" + u.replace("'", "''") + "'" for u in docx_utak) + ")"
    szkript = ("$ErrorActionPreference='Stop'; $w = New-Object -ComObject Word.Application; $w.Visible=$false; "
               f"try {{ foreach ($f in {lista}) {{ $d = $w.Documents.Open($f, $false, $true); "
               "$d.ExportAsFixedFormat([string]([IO.Path]::ChangeExtension($f, '.pdf')), 17); $d.Close($false) } } "
               "finally { $w.Quit() }")
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", szkript],
                           capture_output=True, text=True, timeout=300, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.TimeoutExpired) as e:
        return [], str(e)
    kesz = [os.path.splitext(u)[0] + ".pdf" for u in docx_utak if os.path.exists(os.path.splitext(u)[0] + ".pdf")]
    return kesz, (None if len(kesz) == len(docx_utak) else (r.stderr.strip()[:300] or "a Word nem készítette el mindet"))


def keszit(ad, P, adat, ki, jk_szoveg="", vonalak=None, dtm=None, teruletek=None, munkareszek=None, pdf=False):
    """A teljes dokumentáció elkészítése a 'ki' mappába. adat: munka, hely, munkaszam, megrendelo, keszito, ellenor,
    kelt (date), muszer, vetulet, magassagi, ceg, ceg_cim, megjegyzes… munkareszek: a kért részek kulcsai
    (leiras, meres, coo, xlsx, szamitas, terulet, vazlat, teljes; None = mind). Vissza: az elkészült fájlok listája."""
    os.makedirs(ki, exist_ok=True)
    nev = re.sub(r'[\\/:*?"<>|]+', "_", adat.get("fajlnev") or ad.nev).strip() or "munka"
    kell = set(munkareszek or ("leiras", "meres", "coo", "xlsx", "szamitas", "terulet", "vazlat", "teljes"))
    van = {"leiras": True, "meres": bool(ad.allasok), "coo": bool(ad.coo), "xlsx": bool(ad.coo),
           "szamitas": bool(jk_szoveg.strip()), "terulet": bool(teruletek),
           "vazlat": any(c.get("E") is not None for c in ad.coo.values())}
    cimek = [("leiras", "Műszaki leírás", "Műszaki_leírás.docx"), ("meres", "Mérési jegyzőkönyv", "Mérési_jegyzőkönyv.docx"),
             ("coo", "Koordinátajegyzék", "Koordinátajegyzék.docx"), ("xlsx", "Koordinátajegyzék (Excel)", "Koordinátajegyzék.xlsx"),
             ("szamitas", "Számítási jegyzőkönyv", "Számítási_jegyzőkönyv.docx"),
             ("terulet", "Területkimutatás", "Területkimutatás.docx"), ("vazlat", "Mérési vázlat (DXF)", "Mérési_vázlat.dxf")]
    terv = [c for c in cimek if c[0] in kell and van[c[0]]]
    adat = dict(adat)
    adat["munkareszek"] = [c[1] for c in terv]
    ut = lambda f: os.path.join(ki, f"{nev}_{f}")
    kesz, docxek, reszek = [], [], []
    for kulcs, cim, fajl in terv:
        d = None
        if kulcs == "leiras":
            d = muszaki_leiras(ad, P, adat, jk_szoveg, teruletek)
        elif kulcs == "meres":
            d = meresi_jegyzokonyv(ad, P, adat)
        elif kulcs == "coo":
            d, _ = koordinatajegyzek(ad, P, adat)
        elif kulcs == "xlsx":
            koordinatajegyzek_xlsx(ad, P, adat, ut(fajl))
        elif kulcs == "szamitas":
            d = szamitasi_jegyzokonyv(ad, P, adat, jk_szoveg)
        elif kulcs == "terulet":
            d = teruletkimutatas(ad, adat, teruletek)
        elif kulcs == "vazlat":
            IO.dxf_ir(ad, ut(fajl), meresek=True, vonalak=vonalak, dtm=dtm)
        if d is not None:
            d.ment(ut(fajl))
            docxek.append(ut(fajl))
            reszek.append(d)
        kesz.append(ut(fajl))
    if "teljes" in kell and reszek:
        osszes = eloap(adat, [c[1] for c in terv if c[0] not in ("xlsx", "vazlat")])
        osszes.lablec = adat.get("munka", "")
        for d in reszek:
            osszes.hozzafuz(d)
        tut = ut("00_Teljes_dokumentáció.docx")
        osszes.ment(tut)
        kesz.insert(0, tut)
        docxek.insert(0, tut)
    if pdf:
        pdfek, hiba = pdf_word(docxek)
        kesz += pdfek
        if hiba:
            kesz.append("(PDF: " + hiba + ")")
    return kesz
