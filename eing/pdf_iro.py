# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Egyszerű vektoros PDF-író (vonal, felület, szöveg, JPEG-kép) beágyazott TrueType-betűkészlettel (magyar ékezetek).
A betűkészlet a Windows Arial (vagy a megadott TTF); a fontTools-szal részhalmazként kerül a PDF-be.
Mértékegység: mm, origó a lap bal alsó sarka."""
import io, os, zlib

PT = 72 / 25.4
BETUK = {
    False: [r"C:\Windows\Fonts\arial.ttf", r"C:\Windows\Fonts\segoeui.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"],
    True: [r"C:\Windows\Fonts\arialbd.ttf", r"C:\Windows\Fonts\segoeuib.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"],
}


class _Betu:
    def __init__(self, ut):
        from fontTools.ttLib import TTFont
        self.ut = ut
        self.tt = TTFont(ut)
        self.cmap = self.tt.getBestCmap()
        self.upm = self.tt["head"].unitsPerEm
        self.hmtx = self.tt["hmtx"]
        self.gonev = self.tt.getGlyphOrder()
        self.hasznalt = {}                    # gid → unicode
        os2 = self.tt["OS/2"]
        self.asc, self.desc = os2.sTypoAscender, os2.sTypoDescender
        self.cap = getattr(os2, "sCapHeight", 0) or int(self.asc * 0.7)

    def gid(self, ch):
        g = self.gonev.index(self.cmap.get(ord(ch), ".notdef")) if ord(ch) in self.cmap else 0
        self.hasznalt[g] = ch
        return g

    def szelesseg(self, s, meret_pt):
        w = 0
        for ch in s:
            nev = self.cmap.get(ord(ch), ".notdef")
            w += self.hmtx[nev][0]
        return w / self.upm * meret_pt / PT          # mm

    def kodol(self, s):
        return "".join(f"{self.gid(ch):04X}" for ch in s)

    def reszhalmaz(self):
        from fontTools import subset
        import logging
        logging.getLogger("fontTools.subset").setLevel(logging.ERROR)
        o = subset.Options()
        o.retain_gids = True
        o.notdef_outline = True
        o.name_IDs = ["*"]
        o.drop_tables += ["DSIG", "meta"]
        tt = __import__("fontTools.ttLib", fromlist=["TTFont"]).TTFont(self.ut)
        s = subset.Subsetter(o)
        s.populate(gids=sorted(set(self.hasznalt) | {0}))
        s.subset(tt)
        b = io.BytesIO()
        tt.save(b)
        return b.getvalue()


class Lap:
    def __init__(self, pdf, szel_mm, mag_mm):
        self.pdf, self.w, self.h = pdf, szel_mm, mag_mm
        self.ops = []
        self.kepek = []                       # (név, JPEG-bájtok, px szélesség, px magasság, színcsatornák)

    def kep(self, x, y, w, h, jpeg_bytes, px_w, px_h, csatorna=3):
        """JPEG-kép beágyazása (/DCTDecode képobjektum) a (x, y) bal alsó sarokkal, w × h mm méretben.
        csatorna: 3 = RGB, 1 = szürkeárnyalatos."""
        nev = f"Im{sum(len(l.kepek) for l in self.pdf.lapok) + 1}"
        self.kepek.append((nev, bytes(jpeg_bytes), int(px_w), int(px_h), int(csatorna)))
        self.ops.append(f"q {w * PT:.2f} 0 0 {h * PT:.2f} {x * PT:.2f} {y * PT:.2f} cm /{nev} Do Q")

    def _p(self, x, y):
        return f"{x * PT:.2f} {y * PT:.2f}"

    def _vonalstilus(self, vastag, szin, szaggatas):
        r, g, b = szin
        self.ops.append(f"{vastag * PT:.2f} w {r:.3f} {g:.3f} {b:.3f} RG 1 J 1 j")
        self.ops.append("[" + " ".join(f"{d * PT:.2f}" for d in szaggatas) + "] 0 d" if szaggatas else "[] 0 d")

    def vonal(self, pontok, vastag=0.25, szin=(0, 0, 0), szaggatas=None, zart=False):
        if len(pontok) < 2:
            return
        self._vonalstilus(vastag, szin, szaggatas)
        self.ops.append(f"{self._p(*pontok[0])} m " + " ".join(f"{self._p(*q)} l" for q in pontok[1:])
                        + (" h S" if zart else " S"))

    def felulet(self, gyuruk, kitolt=(0.9, 0.9, 0.9), keret=None, vastag=0.25):
        r, g, b = kitolt
        s = f"{r:.3f} {g:.3f} {b:.3f} rg "
        for gy in gyuruk:
            s += f"{self._p(*gy[0])} m " + " ".join(f"{self._p(*q)} l" for q in gy[1:]) + " h "
        if keret:
            self._vonalstilus(vastag, keret, None)
            self.ops.append(s + "B*")
        else:
            self.ops.append(s + "f*")

    def teglalap(self, x, y, w, h, vastag=0.25, szin=(0, 0, 0), kitolt=None):
        if kitolt:
            r, g, b = kitolt
            self.ops.append(f"{r:.3f} {g:.3f} {b:.3f} rg {self._p(x, y)} {w * PT:.2f} {h * PT:.2f} re f")
        if vastag:
            self._vonalstilus(vastag, szin, None)
            self.ops.append(f"{self._p(x, y)} {w * PT:.2f} {h * PT:.2f} re S")

    def kor(self, x, y, r, vastag=0.2, szin=(0, 0, 0), kitolt=None):
        k = 0.5523 * r
        p = [(x + r, y), (x + r, y + k), (x + k, y + r), (x, y + r), (x - k, y + r), (x - r, y + k), (x - r, y),
             (x - r, y - k), (x - k, y - r), (x, y - r), (x + k, y - r), (x + r, y - k), (x + r, y)]
        s = f"{self._p(*p[0])} m " + " ".join(f"{self._p(*p[i])} {self._p(*p[i + 1])} {self._p(*p[i + 2])} c"
                                              for i in range(1, 12, 3))
        self._vonalstilus(vastag, szin, None)
        if kitolt:
            r_, g, b = kitolt
            self.ops.append(f"{r_:.3f} {g:.3f} {b:.3f} rg " + s + " h B")
        else:
            self.ops.append(s + " h S")

    def szoveg(self, x, y, s, meret=9, felkover=False, igazit="bal", szin=(0, 0, 0), forgas=0.0, athuz=False,
               alahuz=False, dolt=False):
        """meret: pont; igazit: bal | kozep | jobb; forgas: fok (az óramutatóval ellentétes); dolt: 12°-os döntés."""
        if s is None or s == "":
            return
        s = str(s)
        b = self.pdf._betu(felkover)
        w = b.szelesseg(s, meret)
        import math
        c, si = math.cos(math.radians(forgas)), math.sin(math.radians(forgas))
        dx = {"bal": 0, "kozep": -w / 2, "jobb": -w}[igazit]
        x0, y0 = x + dx * c, y + dx * si
        r, g, bl = szin
        nev = "/F2" if felkover else "/F1"
        k = math.tan(math.radians(12)) if dolt else 0.0       # ferdítés a forgatás előtt
        self.ops.append(f"BT {r:.3f} {g:.3f} {bl:.3f} rg {nev} {meret:.2f} Tf {c:.5f} {si:.5f} {k * c - si:.5f} "
                        f"{k * si + c:.5f} {x0 * PT:.2f} {y0 * PT:.2f} Tm <{b.kodol(s)}> Tj ET")
        if athuz or alahuz:
            magas = b.cap / b.upm * meret / PT
            for dy in ([magas * 0.45] if athuz else []) + ([-magas * 0.18] if alahuz else []):
                p1 = (x0 - dy * si, y0 + dy * c)
                p2 = (p1[0] + w * c, p1[1] + w * si)
                self.vonal([p1, p2], vastag=meret * 0.05, szin=szin)

    def vag(self, x, y, w, h):
        """Kivágás (clip) a téglalapra – a vissza() hívásig."""
        self.ops.append(f"q {self._p(x, y)} {w * PT:.2f} {h * PT:.2f} re W n")

    def vissza(self):
        self.ops.append("Q")

    def szoveg_szel(self, s, meret=9, felkover=False):
        return self.pdf._betu(felkover).szelesseg(str(s), meret)

    def tordel(self, x, y, s, szel, meret=8, sorkoz=1.25, **k):
        """Sortörés a megadott szélességre; vissza: az utolsó sor alatti y."""
        sorok, akt = [], ""
        for szo in str(s).split():
            p = (akt + " " + szo).strip()
            if self.szoveg_szel(p, meret, k.get("felkover", False)) > szel and akt:
                sorok.append(akt)
                akt = szo
            else:
                akt = p
        if akt:
            sorok.append(akt)
        lep = meret * sorkoz / PT
        for i, so in enumerate(sorok):
            self.szoveg(x, y - i * lep, so, meret, **k)
        return y - len(sorok) * lep


class Pdf:
    def __init__(self, cim="", szerzo=""):
        self.lapok, self.cim, self.szerzo = [], cim, szerzo
        self._b = {}

    def _betu(self, felkover):
        if felkover not in self._b:
            ut = next((u for u in BETUK[felkover] if os.path.exists(u)), None)
            if ut is None:
                raise RuntimeError("Nem található TrueType betűkészlet (Arial / Segoe UI / DejaVu Sans).")
            self._b[felkover] = _Betu(ut)
        return self._b[felkover]

    def lap(self, szel_mm=210, mag_mm=297):
        l = Lap(self, szel_mm, mag_mm)
        self.lapok.append(l)
        return l

    def ment(self, ut):
        for f in (False, True):
            self._betu(f)
        obj = []

        def add(s):
            obj.append(s)
            return len(obj)
        katalogus = add(None)
        lapok_id = add(None)
        betu_ids = {}
        for f, b in self._b.items():
            fajl = zlib.compress(b.reszhalmaz())
            ff = add((f"<< /Length {len(fajl)} /Filter /FlateDecode /Length1 {len(b.reszhalmaz())} >>", fajl))
            sk = 1000 / b.upm
            nev = ("SansBold" if f else "SansRegular")         # semleges betűnév (nincs benne programnév)
            leiro = add(f"<< /Type /FontDescriptor /FontName /{nev} /Flags 32 /FontBBox [-600 -300 2000 1100] "
                        f"/ItalicAngle 0 /Ascent {int(b.asc * sk)} /Descent {int(b.desc * sk)} /CapHeight {int(b.cap * sk)} "
                        f"/StemV {120 if f else 80} /FontFile2 {ff} 0 R >>")
            w = " ".join(f"{g} [{int(b.hmtx[b.gonev[g]][0] * sk)}]" for g in sorted(b.hasznalt))
            cid = add(f"<< /Type /Font /Subtype /CIDFontType2 /BaseFont /{nev} /CIDSystemInfo << /Registry (Adobe) "
                      f"/Ordering (Identity) /Supplement 0 >> /FontDescriptor {leiro} 0 R /W [{w}] /CIDToGIDMap /Identity >>")
            cmap = _tounicode(b.hasznalt).encode("ascii")
            tu = add((f"<< /Length {len(cmap)} >>", cmap))
            betu_ids[f] = add(f"<< /Type /Font /Subtype /Type0 /BaseFont /{nev} /Encoding /Identity-H "
                              f"/DescendantFonts [{cid} 0 R] /ToUnicode {tu} 0 R >>")
        lap_ids = []
        for l in self.lapok:
            tart = zlib.compress("\n".join(l.ops).encode("latin-1"))
            c = add((f"<< /Length {len(tart)} /Filter /FlateDecode >>", tart))
            xobj = ""
            if getattr(l, "kepek", None):
                kep_ids = []
                for nev, adat, pw, ph, cs in l.kepek:
                    szin = "/DeviceGray" if cs == 1 else "/DeviceRGB"
                    kep_ids.append((nev, add((f"<< /Type /XObject /Subtype /Image /Width {pw} /Height {ph} "
                                              f"/ColorSpace {szin} /BitsPerComponent 8 /Filter /DCTDecode "
                                              f"/Length {len(adat)} >>", adat))))
                xobj = " /XObject << " + " ".join(f"/{n} {i} 0 R" for n, i in kep_ids) + " >>"
            lap_ids.append(add(f"<< /Type /Page /Parent {lapok_id} 0 R /MediaBox [0 0 {l.w * PT:.2f} {l.h * PT:.2f}] "
                               f"/Contents {c} 0 R /Resources << /Font << /F1 {betu_ids[False]} 0 R "
                               f"/F2 {betu_ids[True]} 0 R >>{xobj} >> >>"))
        obj[katalogus - 1] = f"<< /Type /Catalog /Pages {lapok_id} 0 R >>"
        obj[lapok_id - 1] = f"<< /Type /Pages /Kids [{' '.join(f'{i} 0 R' for i in lap_ids)}] /Count {len(lap_ids)} >>"
        # dokumentum-információ: csak a hívó által megadott cím/szerző – nincs Producer/Creator (programjelölés)
        mezok = " ".join(f"/{k} {_pdfstr(v)}" for k, v in (("Title", self.cim), ("Author", self.szerzo)) if v)
        info = add(f"<< {mezok} >>") if mezok else None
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
        b.write(f"trailer\n<< /Size {len(obj) + 1} /Root {katalogus} 0 R{f' /Info {info} 0 R' if info else ''} >>\nstartxref\n{x}\n%%EOF\n".encode())
        with open(ut, "wb") as g:
            g.write(b.getvalue())


def _pdfstr(s):
    """PDF szöveg UTF-16BE-ben (ékezetekhez)."""
    return "<FEFF" + "".join(f"{ord(c):04X}" if ord(c) < 0x10000 else "" for c in str(s)) + ">"


def _tounicode(hasznalt):
    sorok = ["/CIDInit /ProcSet findresource begin", "12 dict begin", "begincmap",
             "/CIDSystemInfo << /Registry (Adobe) /Ordering (UCS) /Supplement 0 >> def",
             "/CMapName /Adobe-Identity-UCS def", "/CMapType 2 def",
             "1 begincodespacerange", "<0000> <FFFF>", "endcodespacerange"]
    tetel = sorted(hasznalt.items())
    for i in range(0, len(tetel), 100):
        resz = tetel[i:i + 100]
        sorok.append(f"{len(resz)} beginbfchar")
        sorok += [f"<{g:04X}> <{ord(c):04X}>" for g, c in resz]
        sorok.append("endbfchar")
    sorok += ["endcmap", "CMapName currentdict /CMap defineresource pop", "end", "end"]
    return "\n".join(sorok)
