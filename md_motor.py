# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Dokumentum -> Markdown konverter mag (az MD Konvertáló programból átvéve) (PDF, Word, Excel, PowerPoint, CSV, HTML, szöveg).

Csak szabványos könyvtárat + a pdf_motor (pypdfium2, pypdf, Pillow) + openpyxl használ (nincs lxml/pydantic –
így Smart App Control mellett is fut).
"""
from __future__ import annotations

import csv
import html
import io
import json
import re
import zipfile
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path

TAMOGATOTT = {
    ".pdf": "PDF", ".docx": "Word", ".docm": "Word", ".xlsx": "Excel", ".xlsm": "Excel",
    ".xls": "Excel (régi)", ".pptx": "PowerPoint", ".csv": "CSV", ".tsv": "TSV",
    ".html": "HTML", ".htm": "HTML", ".txt": "Szöveg", ".md": "Markdown", ".json": "JSON",
    ".xml": "XML", ".epub": "EPUB", ".rtf": "RTF",
    ".png": "Kép (OCR)", ".jpg": "Kép (OCR)", ".jpeg": "Kép (OCR)", ".bmp": "Kép (OCR)", ".tif": "Kép (OCR)",
    ".tiff": "Kép (OCR)",
}


class KonvertHiba(Exception):
    pass


# ---------------------------------------------------------------- segédek
def _cella(s) -> str:
    if s is None:
        return ""
    if isinstance(s, float) and s.is_integer():
        s = int(s)
    return str(s).replace("\r", " ").replace("\n", "<br>").replace("|", "\\|").strip()


def tabla_md(sorok: list[list]) -> str:
    sorok = [list(r) for r in sorok]
    # üres sorok/oszlopok kidobása a szélekről
    while sorok and not any(_cella(c) for c in sorok[-1]):
        sorok.pop()
    if not sorok:
        return ""
    n = max(len(r) for r in sorok)
    sorok = [r + [""] * (n - len(r)) for r in sorok]
    while n > 1 and not any(_cella(r[n - 1]) for r in sorok):
        sorok = [r[:-1] for r in sorok]
        n -= 1
    ki = ["| " + " | ".join(_cella(c) for c in sorok[0]) + " |",
          "| " + " | ".join("---" for _ in range(n)) + " |"]
    ki += ["| " + " | ".join(_cella(c) for c in r) + " |" for r in sorok[1:]]
    return "\n".join(ki)


def _szoveg_olvas(p: Path) -> str:
    adat = p.read_bytes()
    for kod in ("utf-8-sig", "utf-16", "cp1250", "latin-1"):
        try:
            return adat.decode(kod)
        except (UnicodeDecodeError, UnicodeError):
            continue
    return adat.decode("utf-8", "replace")


# ---------------------------------------------------------------- OCR (Windows beépített OCR)
_OCR_PS = r'''
param([string]$Lista, [string]$Ki, [string]$Nyelvek)
$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType=WindowsRuntime]
$null = [Windows.Graphics.Imaging.BitmapDecoder, Windows.Foundation, ContentType=WindowsRuntime]
$null = [Windows.Storage.StorageFile, Windows.Foundation, ContentType=WindowsRuntime]
$null = [Windows.Globalization.Language, Windows.Foundation, ContentType=WindowsRuntime]
$asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
  $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
function Await($op, $type) { $t = $asTask.MakeGenericMethod($type).Invoke($null, @($op)); $t.Wait(-1) | Out-Null; $t.Result }
$motor = $null
$van = [Windows.Media.Ocr.OcrEngine]::AvailableRecognizerLanguages | ForEach-Object { $_.LanguageTag }
foreach ($n in ($Nyelvek -split ',')) {
  $m = $van | Where-Object { $_ -eq $n -or $_ -like "$n-*" } | Select-Object -First 1
  if ($m) { $motor = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage([Windows.Globalization.Language]::new($m)); break }
}
if (-not $motor) { $motor = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages() }
if (-not $motor) { throw "Nincs telepitett OCR-nyelv a Windowsban." }
$eredmeny = @()
foreach ($f in (Get-Content -LiteralPath $Lista -Encoding UTF8)) {
  $sf = Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync($f)) ([Windows.Storage.StorageFile])
  $st = Await ($sf.OpenReadAsync()) ([Windows.Storage.Streams.IRandomAccessStreamWithContentType])
  $dec = Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($st)) ([Windows.Graphics.Imaging.BitmapDecoder])
  $bmp = Await ($dec.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
  $r = Await ($motor.RecognizeAsync($bmp)) ([Windows.Media.Ocr.OcrResult])
  $sorok = @()
  foreach ($l in $r.Lines) {
    $top = [double]::MaxValue; $bot = 0.0
    foreach ($w in $l.Words) { $b = $w.BoundingRect; if ($b.Y -lt $top) { $top = $b.Y }; if (($b.Y + $b.Height) -gt $bot) { $bot = $b.Y + $b.Height } }
    $sorok += ,@($l.Text, $top, $bot)
  }
  $eredmeny += ,$sorok
}
$json = ConvertTo-Json -InputObject $eredmeny -Depth 5 -Compress
[System.IO.File]::WriteAllText($Ki, $json, (New-Object System.Text.UTF8Encoding($false)))
'''


def _ocr_kepek(kepek: list[Path], nyelvek: str = "hu,en") -> list[str]:
    """Képfájlok szövege a Windows beépített OCR-jével (egy szöveg / kép)."""
    import subprocess
    import tempfile
    if not kepek:
        return []
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        (td / "ocr.ps1").write_text("﻿" + _OCR_PS, encoding="utf-8")
        (td / "lista.txt").write_text("\n".join(str(k) for k in kepek), encoding="utf-8")
        ki = td / "ki.json"
        cf = subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0
        pr = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File",
             str(td / "ocr.ps1"), "-Lista", str(td / "lista.txt"), "-Ki", str(ki), "-Nyelvek", nyelvek],
            capture_output=True, text=True, creationflags=cf, timeout=60 * 30)
        if pr.returncode != 0 or not ki.exists():
            hiba = (pr.stderr or pr.stdout or "ismeretlen hiba").strip().splitlines()
            raise KonvertHiba("OCR nem sikerült: " + (hiba[0] if hiba else "ismeretlen hiba"))
        adat = json.loads(ki.read_text(encoding="utf-8-sig"))
    if adat and isinstance(adat[0], list) and adat[0] and isinstance(adat[0][0], str):
        adat = [adat]  # egyetlen kép esetén a PowerShell kilapítja a listát
    oldalak = []
    for sorok in adat:
        if sorok and isinstance(sorok[0], str):
            sorok = [sorok]
        ki_sorok, elozo_als, elozo_mag = [], None, None
        for szoveg, fent, lent in sorok:
            mag = max(lent - fent, 1)
            if elozo_als is not None and fent - elozo_als > 0.9 * max(mag, elozo_mag):
                ki_sorok.append("")  # nagyobb függőleges hézag = új bekezdés
            ki_sorok.append(szoveg)
            elozo_als, elozo_mag = lent, mag
        txt = "\n".join(ki_sorok)
        # bekezdésen belüli sortörések összefűzése
        txt = "\n\n".join(" ".join(b.split("\n")) for b in re.split(r"\n\s*\n", txt) if b.strip())
        oldalak.append(txt)
    return oldalak


def kep_md(p: Path) -> str:
    sz = _ocr_kepek([p])
    if not sz or not sz[0].strip():
        raise KonvertHiba("A képen nem sikerült szöveget felismerni.")
    return sz[0]


# ---------------------------------------------------------------- PDF
def pdf_md(p: Path) -> str:
    """PDF → Markdown az ingyenes PDFium-motorral (pdf_motor): a szöveges oldalak a karakterek betűmérete és helyzete
    alapján (címsor, bekezdés, felsorolás), a képes (szkennelt) oldalak a Windows OCR-jével."""
    try:
        import pdf_motor as PM
    except Exception as e:  # pragma: no cover
        raise KonvertHiba(f"PDF-modul hiányzik: {e}")
    try:
        doc = PM.megnyit(str(p))
    except PM.Hiba as e:
        raise KonvertHiba(str(e))
    oldalszam = len(doc)
    # képes (szkennelt) oldalak: (szinte) nincs szöveg, de van kép
    kepes = [i for i in range(oldalszam)
             if len(PM.szoveg(doc, i).strip()) < 20 and (PM.van_kep(doc, i) or not PM.szoveg(doc, i).strip())]
    ocr = {}
    if kepes:
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            utak = []
            for i in kepes:
                ut = Path(td) / f"o{i:04d}.png"
                PM.kep_pil(doc, i, 220).save(str(ut))
                utak.append(ut)
            ocr = dict(zip(kepes, _ocr_kepek(utak)))
    reszek = [(i, ocr[i] if i in ocr else PM.oldal_markdown(doc, i)) for i in range(oldalszam)]
    elvalaszto = "\n\n-----\n\n" if ocr else "\n\n"
    md = elvalaszto.join(s.strip() for _, s in reszek if s.strip())
    if not re.sub(r"[\s\-#|*_>`]", "", md):
        raise KonvertHiba("A PDF-ből OCR-rel sem sikerült szöveget kinyerni." if ocr else "A PDF-ben nincs kinyerhető szöveg.")
    return md + "\n"


# ---------------------------------------------------------------- DOCX
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"


def _w(el, tag):
    return el.find(W + tag) if el is not None else None


def docx_md(p: Path) -> str:
    z = zipfile.ZipFile(p)
    try:
        dok = ET.fromstring(z.read("word/document.xml"))
    except KeyError:
        raise KonvertHiba("Nem érvényes Word fájl.")
    # hivatkozások
    linkek = {}
    try:
        rels = ET.fromstring(z.read("word/_rels/document.xml.rels"))
        for r in rels:
            linkek[r.get("Id")] = r.get("Target")
    except KeyError:
        pass
    # stílusnevek (Heading 1 -> 1)
    stilus = {}
    try:
        st = ET.fromstring(z.read("word/styles.xml"))
        for s in st.findall(W + "style"):
            nev = _w(s, "name")
            stilus[s.get(W + "styleId")] = (nev.get(W + "val") if nev is not None else "").lower()
    except KeyError:
        pass
    # számozott-e a lista?
    szamozott = {}
    try:
        num = ET.fromstring(z.read("word/numbering.xml"))
        absz = {}
        for a in num.findall(W + "abstractNum"):
            for lvl in a.findall(W + "lvl"):
                f = _w(lvl, "numFmt")
                absz[(a.get(W + "abstractNumId"), lvl.get(W + "ilvl"))] = (
                    f.get(W + "val") if f is not None else "bullet")
        for n in num.findall(W + "num"):
            aid = _w(n, "abstractNumId")
            if aid is not None:
                for (a_id, lv), fmt in absz.items():
                    if a_id == aid.get(W + "val"):
                        szamozott[(n.get(W + "numId"), lv)] = fmt != "bullet"
    except KeyError:
        pass

    def run_szoveg(par) -> str:
        reszek = []

        def run(r):
            rpr = _w(r, "rPr")
            t = ""
            for c in r:
                if c.tag == W + "t":
                    t += c.text or ""
                elif c.tag == W + "tab":
                    t += "    "
                elif c.tag in (W + "br", W + "cr"):
                    t += "  \n"
            if not t.strip():
                return t
            b = rpr is not None and _w(rpr, "b") is not None and _w(rpr, "b").get(W + "val") not in ("0", "false")
            i = rpr is not None and _w(rpr, "i") is not None and _w(rpr, "i").get(W + "val") not in ("0", "false")
            s = rpr is not None and _w(rpr, "strike") is not None
            lead = t[: len(t) - len(t.lstrip())]
            trail = t[len(t.rstrip()):]
            core = t.strip()
            if s:
                core = f"~~{core}~~"
            if b and i:
                core = f"***{core}***"
            elif b:
                core = f"**{core}**"
            elif i:
                core = f"*{core}*"
            return lead + core + trail

        for ch in par:
            if ch.tag == W + "r":
                reszek.append(run(ch))
            elif ch.tag == W + "hyperlink":
                txt = "".join(run(r) for r in ch.findall(W + "r"))
                url = linkek.get(ch.get(R + "id"))
                reszek.append(f"[{txt.strip()}]({url})" if url and txt.strip() else txt)
        s = "".join(reszek)
        return re.sub(r"\*\*\*\*|(?<=\*)\s+(?=\*\*)", "", s)  # szomszédos azonos kiemelések összevonása (egyszerű)

    def bekezdes(par) -> str:
        ppr = _w(par, "pPr")
        sid = ""
        if ppr is not None and _w(ppr, "pStyle") is not None:
            sid = _w(ppr, "pStyle").get(W + "val") or ""
        nev = stilus.get(sid, sid.lower())
        txt = run_szoveg(par).rstrip()
        if not txt.strip():
            return ""
        m = re.match(r"(heading|címsor|cimsor)\s*(\d)", nev)
        if m:
            return "#" * min(int(m.group(2)), 6) + " " + txt.strip().replace("**", "")
        if nev in ("title", "cím", "cim"):
            return "# " + txt.strip().replace("**", "")
        if nev in ("subtitle", "alcím", "alcim"):
            return "## " + txt.strip().replace("**", "")
        numpr = _w(ppr, "numPr") if ppr is not None else None
        if numpr is not None or "list" in nev or "lista" in nev:
            szint = 0
            nid = ""
            if numpr is not None:
                il = _w(numpr, "ilvl")
                ni = _w(numpr, "numId")
                szint = int(il.get(W + "val")) if il is not None else 0
                nid = ni.get(W + "val") if ni is not None else ""
            if nid != "0":
                jel = "1." if szamozott.get((nid, str(szint))) else "-"
                return "    " * szint + f"{jel} " + txt.strip()
        if nev.startswith("quote") or "idézet" in nev:
            return "> " + txt.strip()
        return txt

    def tabla(tbl) -> str:
        sorok = []
        for tr in tbl.findall(W + "tr"):
            sor = []
            for tc in tr.findall(W + "tc"):
                resz = [run_szoveg(pp).strip() for pp in tc.iter(W + "p")]
                sor.append(" ".join(x for x in resz if x))
            sorok.append(sor)
        return tabla_md(sorok)

    body = dok.find(W + "body")
    ki: list[str] = []
    elozo_lista = False
    for el in list(body):
        if el.tag == W + "p":
            s = bekezdes(el)
            if not s:
                elozo_lista = False
                continue
            lista = bool(re.match(r"\s*(-|\d+\.) ", s))
            if lista and elozo_lista:
                ki[-1] += "\n" + s
            else:
                ki.append(s)
            elozo_lista = lista
        elif el.tag == W + "tbl":
            t = tabla(el)
            if t:
                ki.append(t)
            elozo_lista = False
    return "\n\n".join(ki)


# ---------------------------------------------------------------- XLSX / XLS
def xlsx_md(p: Path) -> str:
    try:
        import openpyxl
    except Exception as e:
        raise KonvertHiba(f"Excel-modul hiányzik: {e}")
    wb = openpyxl.load_workbook(str(p), data_only=True, read_only=True)
    ki = []
    for ws in wb.worksheets:
        sorok = [list(r) for r in ws.iter_rows(values_only=True)]
        t = tabla_md(sorok)
        if t:
            ki.append(f"## {ws.title}\n\n{t}")
    wb.close()
    if not ki:
        raise KonvertHiba("A munkafüzet üres.")
    return "\n\n".join(ki)


def xls_md(p: Path) -> str:
    try:
        import xlrd
    except Exception as e:
        raise KonvertHiba(f"A régi .xls olvasásához az xlrd modul kell: {e}")
    wb = xlrd.open_workbook(str(p))
    ki = []
    for ws in wb.sheets():
        sorok = [[ws.cell_value(r, c) for c in range(ws.ncols)] for r in range(ws.nrows)]
        t = tabla_md(sorok)
        if t:
            ki.append(f"## {ws.name}\n\n{t}")
    return "\n\n".join(ki)


# ---------------------------------------------------------------- PPTX
A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
P = "{http://schemas.openxmlformats.org/presentationml/2006/main}"


def pptx_md(p: Path) -> str:
    z = zipfile.ZipFile(p)
    dia = sorted((n for n in z.namelist() if re.fullmatch(r"ppt/slides/slide\d+\.xml", n)),
                 key=lambda n: int(re.search(r"(\d+)\.xml", n).group(1)))
    if not dia:
        raise KonvertHiba("Nem érvényes PowerPoint fájl.")

    def paragrafusok(node):
        for pp in node.iter(A + "p"):
            t = "".join(x.text or "" for x in pp.iter(A + "t")).strip()
            if t:
                lvl = pp.find(A + "pPr")
                szint = int(lvl.get("lvl", 0)) if lvl is not None else 0
                yield szint, t

    ki = []
    for i, nev in enumerate(dia, 1):
        sl = ET.fromstring(z.read(nev))
        reszek = []
        cim = None
        for sp in sl.iter(P + "sp"):
            ph = sp.find(f".//{P}ph")
            tip = ph.get("type") if ph is not None else None
            sorok = list(paragrafusok(sp))
            if not sorok:
                continue
            if tip in ("title", "ctrTitle") and cim is None:
                cim = " ".join(t for _, t in sorok)
            else:
                reszek.append("\n".join(("  " * s) + "- " + t for s, t in sorok))
        for tbl in sl.iter(A + "tbl"):
            sorok = []
            for tr in tbl.findall(A + "tr"):
                sorok.append([" ".join(t for _, t in paragrafusok(tc)) for tc in tr.findall(A + "tc")])
            t = tabla_md(sorok)
            if t:
                reszek.append(t)
        # jegyzetek
        jn = f"ppt/notesSlides/notesSlide{re.search(r'(\d+)', nev.split('/')[-1]).group(1)}.xml"
        if jn in z.namelist():
            jegy = ET.fromstring(z.read(jn))
            szoveg = [t for sp in jegy.iter(P + "sp")
                      if (sp.find(f".//{P}ph") is not None and sp.find(f".//{P}ph").get("type") == "body")
                      for _, t in paragrafusok(sp)]
            if szoveg:
                reszek.append("> **Jegyzet:** " + " ".join(szoveg))
        ki.append(f"## Dia {i}" + (f": {cim}" if cim else "") + ("\n\n" + "\n\n".join(reszek) if reszek else ""))
    return "\n\n".join(ki)


# ---------------------------------------------------------------- HTML
class _H2M(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.ki: list[str] = []
        self.skip = 0
        self.link = None
        self.lista: list[str] = []
        self.tabla: list[list[str]] | None = None
        self.sor: list[str] | None = None
        self.cella: list[str] | None = None
        self.pre = False

    def _w(self, s):
        if self.cella is not None:
            self.cella.append(s)
        else:
            self.ki.append(s)

    def handle_starttag(self, tag, a):
        a = dict(a)
        if tag in ("script", "style", "head", "noscript"):
            self.skip += 1
        elif re.fullmatch(r"h[1-6]", tag):
            self._w("\n\n" + "#" * int(tag[1]) + " ")
        elif tag in ("p", "div", "section", "article", "br") and self.cella is None:
            self._w("\n\n" if tag != "br" else "  \n")
        elif tag in ("strong", "b"):
            self._w("**")
        elif tag in ("em", "i"):
            self._w("*")
        elif tag == "code" and not self.pre:
            self._w("`")
        elif tag == "pre":
            self.pre = True
            self._w("\n\n```\n")
        elif tag == "a":
            self.link = a.get("href")
            self._w("[")
        elif tag == "img":
            self._w(f"![{a.get('alt', '')}]({a.get('src', '')})")
        elif tag in ("ul", "ol"):
            self.lista.append(tag)
            self._w("\n")
        elif tag == "li":
            self._w("\n" + "  " * (len(self.lista) - 1) + ("1. " if self.lista and self.lista[-1] == "ol" else "- "))
        elif tag == "blockquote":
            self._w("\n\n> ")
        elif tag == "table":
            self.tabla = []
        elif tag == "tr" and self.tabla is not None:
            self.sor = []
        elif tag in ("td", "th") and self.sor is not None:
            self.cella = []

    def handle_endtag(self, tag):
        if tag in ("script", "style", "head", "noscript"):
            self.skip = max(0, self.skip - 1)
        elif re.fullmatch(r"h[1-6]", tag) or tag in ("p", "div"):
            self._w("\n\n" if self.cella is None else " ")
        elif tag in ("strong", "b"):
            self._w("**")
        elif tag in ("em", "i"):
            self._w("*")
        elif tag == "code" and not self.pre:
            self._w("`")
        elif tag == "pre":
            self.pre = False
            self._w("\n```\n\n")
        elif tag == "a":
            self._w(f"]({self.link})" if self.link else "]")
            self.link = None
        elif tag in ("ul", "ol") and self.lista:
            self.lista.pop()
            self._w("\n")
        elif tag in ("td", "th") and self.cella is not None:
            self.sor.append(" ".join("".join(self.cella).split()))
            self.cella = None
        elif tag == "tr" and self.sor is not None:
            self.tabla.append(self.sor)
            self.sor = None
        elif tag == "table" and self.tabla is not None:
            self.ki.append("\n\n" + tabla_md(self.tabla) + "\n\n")
            self.tabla = None

    def handle_data(self, d):
        if self.skip:
            return
        self._w(d if self.pre else re.sub(r"\s+", " ", d))


def html_md(szoveg: str) -> str:
    h = _H2M()
    h.feed(szoveg)
    return re.sub(r"\n{3,}", "\n\n", "".join(h.ki)).strip()


def epub_md(p: Path) -> str:
    z = zipfile.ZipFile(p)
    lapok = sorted(n for n in z.namelist() if n.lower().endswith((".xhtml", ".html", ".htm")))
    return "\n\n---\n\n".join(html_md(z.read(n).decode("utf-8", "replace")) for n in lapok)


# ---------------------------------------------------------------- egyéb
def csv_md(p: Path, elv=None) -> str:
    szoveg = _szoveg_olvas(p)
    if elv is None:
        try:
            elv = csv.Sniffer().sniff(szoveg[:4096], delimiters=",;\t|").delimiter
        except csv.Error:
            elv = ";" if szoveg.count(";") > szoveg.count(",") else ","
    return tabla_md(list(csv.reader(io.StringIO(szoveg), delimiter=elv)))


def json_md(p: Path) -> str:
    szoveg = _szoveg_olvas(p)
    try:
        szoveg = json.dumps(json.loads(szoveg), ensure_ascii=False, indent=2)
    except ValueError:
        pass
    return "```json\n" + szoveg + "\n```"


def rtf_md(p: Path) -> str:
    s = _szoveg_olvas(p)
    s = re.sub(r"\\'([0-9a-f]{2})", lambda m: bytes([int(m.group(1), 16)]).decode("cp1250", "replace"), s)
    s = re.sub(r"\\par[d]?\b", "\n", s)
    s = re.sub(r"\{\\\*[^{}]*\}|\\[a-zA-Z]+-?\d* ?|[{}]", "", s)
    return re.sub(r"\n{3,}", "\n\n", s).strip()


def konvertal(ut: str | Path) -> str:
    p = Path(ut)
    kit = p.suffix.lower()
    if kit not in TAMOGATOTT:
        raise KonvertHiba(f"Nem támogatott fájltípus: {kit or '(nincs)'}")
    if kit == ".pdf":
        return pdf_md(p)
    if kit in (".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff"):
        return kep_md(p)
    if kit in (".docx", ".docm"):
        return docx_md(p)
    if kit in (".xlsx", ".xlsm"):
        return xlsx_md(p)
    if kit == ".xls":
        return xls_md(p)
    if kit == ".pptx":
        return pptx_md(p)
    if kit == ".csv":
        return csv_md(p)
    if kit == ".tsv":
        return csv_md(p, "\t")
    if kit in (".html", ".htm"):
        return html_md(_szoveg_olvas(p))
    if kit == ".epub":
        return epub_md(p)
    if kit == ".json":
        return json_md(p)
    if kit == ".xml":
        return "```xml\n" + _szoveg_olvas(p) + "\n```"
    if kit == ".rtf":
        return rtf_md(p)
    return _szoveg_olvas(p)  # .txt, .md


def mentes(forras: str | Path, cel_mappa: str | Path | None = None) -> Path:
    """Konvertál és .md fájlba ment (UTF-8). Visszaadja a kimeneti utat."""
    f = Path(forras)
    md = konvertal(f).strip() + "\n"
    mappa = Path(cel_mappa) if cel_mappa else f.parent
    mappa.mkdir(parents=True, exist_ok=True)
    ki = mappa / (f.stem + ".md")
    if ki.resolve() == f.resolve():  # .md -> .md ne írja felül önmagát
        ki = mappa / (f.stem + "_konvertalt.md")
    ki.write_text(md, encoding="utf-8")
    return ki
