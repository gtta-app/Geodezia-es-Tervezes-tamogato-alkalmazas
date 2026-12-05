# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Súgó: a használati útmutató (docs/HASZNALATI_UTMUTATO.md) megnyitása a böngészőben.

- html_keszit(md_ut, html_ut): a Markdown-útmutatóból egyetlen, önálló HTML-oldal (beágyazott stílus és jelvény,
  automatikus tartalomjegyzék a 2. és 3. szintű címekből, világos/sötét megjelenés, nyomtatható).
- megnyit(szulo=None): megkeresi az útmutatót (telepített programnál a program mappájának docs almappájában, forrásból
  futtatva a forrás docs mappájában), elkészíti a HTML-t az ideiglenes mappába, és megnyitja az alapértelmezett
  böngészőben. Ha az útmutató nincs meg, üzenetet mutat.

A Markdown-átalakító saját, egyszerű megvalósítás (külső csomag nélkül): címek, bekezdések, félkövér/dőlt, kódrészlet,
kódblokk, számozott és felsorolásos lista (behúzással egymásba ágyazva), táblázat, idézet/megjegyzés, hivatkozás,
vízszintes vonal."""
import base64, html, os, re, sys, tempfile, unicodedata
from pathlib import Path

FAJLNEV = "HASZNALATI_UTMUTATO.md"

_LISTA_RE = re.compile(r"^(\s*)([-*+]|\d+[.)])\s+(.*)$")
_CIM_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
_HR_RE = re.compile(r"^\s{0,3}([-*_])(\s*\1){2,}\s*$")
_TABLA_ELV_RE = re.compile(r"^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$")


# ------------------------------------------------------------------ soron belüli elemek
def _horgony(szoveg, foglalt):
    s = unicodedata.normalize("NFKD", szoveg)
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-") or "szakasz"
    alap, n = s, 2
    while s in foglalt:
        s = f"{alap}-{n}"
        n += 1
    foglalt.add(s)
    return s


def _sorbeli(szoveg):
    """Soron belüli Markdown → HTML (a szöveget előbb HTML-biztossá teszi)."""
    kodok = []

    def kod(m):
        kodok.append(f"<code>{html.escape(m.group(2), quote=False)}</code>")
        return f"\x00{len(kodok) - 1}\x00"

    s = re.sub(r"(`+)(.+?)\1", kod, szoveg)
    s = html.escape(s, quote=False)
    # hivatkozások: [szöveg](cím), <http://…>, e-mail-cím
    s = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)",
               lambda m: f'<a href="{html.escape(html.unescape(m.group(2)))}">{m.group(1)}</a>', s)
    s = re.sub(r"&lt;((?:https?|mailto):(?:(?!&gt;)\S)+)&gt;",
               lambda m: f'<a href="{html.escape(html.unescape(m.group(1)))}">{m.group(1)}</a>', s)
    s = re.sub(r"(?<![\w.@/:\">])([\w.+-]+@[\w-]+(?:\.[\w-]+)+)(?![\w\"])", r'<a href="mailto:\1">\1</a>', s)
    s = re.sub(r"\*\*(?=\S)(.+?)(?<=\S)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<![\w*])\*(?=[^\s*])(.+?)(?<=[^\s*])\*(?![\w*])", r"<em>\1</em>", s)
    return re.sub(r"\x00(\d+)\x00", lambda m: kodok[int(m.group(1))], s)


def _cim_szoveg(szoveg):
    """A cím szövege jelölés nélkül (tartalomjegyzékhez, <title>-höz)."""
    return re.sub(r"[`*]", "", szoveg).strip()


# ------------------------------------------------------------------ blokkok
def _tabla_sor(sor):
    s = sor.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|") and not s.endswith("\\|"):
        s = s[:-1]
    cellak, akt, kodban = [], "", False
    for c in s:
        if c == "`":
            kodban = not kodban
        if c == "|" and not kodban:
            cellak.append(akt.strip())
            akt = ""
        else:
            akt += c
    cellak.append(akt.strip())
    return cellak


def _behuzas(sor):
    return len(sor) - len(sor.lstrip(" "))


class _Atalakito:
    def __init__(self):
        self.horgonyok = set()
        self.tartalom = []          # (szint, horgony, szöveg) a 2. és 3. szintű címekből
        self.cim = None             # az első 1. szintű cím

    def blokkok(self, sorok):
        ki, i, n = [], 0, len(sorok)
        while i < n:
            sor = sorok[i]
            if not sor.strip():
                i += 1
                continue
            # kódblokk
            if sor.lstrip().startswith("```"):
                j = i + 1
                while j < n and not sorok[j].lstrip().startswith("```"):
                    j += 1
                kod = "\n".join(sorok[i + 1:j])
                ki.append(f"<pre><code>{html.escape(kod, quote=False)}</code></pre>")
                i = j + 1
                continue
            # cím
            m = _CIM_RE.match(sor)
            if m:
                szint, szoveg = len(m.group(1)), m.group(2)
                tiszta = _cim_szoveg(szoveg)
                if szint == 1 and self.cim is None:
                    self.cim = tiszta
                hid = _horgony(tiszta, self.horgonyok)
                if szint in (2, 3):
                    self.tartalom.append((szint, hid, tiszta))
                ki.append(f'<h{szint} id="{hid}">{_sorbeli(szoveg)}</h{szint}>')
                i += 1
                continue
            # vízszintes vonal
            if _HR_RE.match(sor):
                ki.append("<hr>")
                i += 1
                continue
            # táblázat
            if sor.lstrip().startswith("|") and i + 1 < n and _TABLA_ELV_RE.match(sorok[i + 1]):
                fej = _tabla_sor(sor)
                igazit = []
                for c in _tabla_sor(sorok[i + 1]):
                    igazit.append("center" if c.startswith(":") and c.endswith(":") else
                                  "right" if c.endswith(":") else "")
                j = i + 2
                torzs = []
                while j < n and sorok[j].strip().startswith("|"):
                    torzs.append(_tabla_sor(sorok[j]))
                    j += 1

                def cella(tag, szoveg, k):
                    st = f' style="text-align:{igazit[k]}"' if k < len(igazit) and igazit[k] else ""
                    return f"<{tag}{st}>{_sorbeli(szoveg)}</{tag}>"
                t = ["<div class=\"tabla\"><table>", "<thead><tr>" +
                     "".join(cella("th", c, k) for k, c in enumerate(fej)) + "</tr></thead>", "<tbody>"]
                for r in torzs:
                    r = (r + [""] * len(fej))[:len(fej)]
                    t.append("<tr>" + "".join(cella("td", c, k) for k, c in enumerate(r)) + "</tr>")
                t.append("</tbody></table></div>")
                ki.append("\n".join(t))
                i = j
                continue
            # idézet / megjegyzés
            if sor.lstrip().startswith(">"):
                j, belso = i, []
                while j < n and sorok[j].lstrip().startswith(">"):
                    belso.append(re.sub(r"^\s*>\s?", "", sorok[j]))
                    j += 1
                elso = belso[0].strip() if belso else ""
                osztaly = ("tipp" if re.match(r"\*\*Tipp\b", elso) else
                           "figyelem" if re.match(r"\*\*Figyelem\b", elso) else "")
                tartalom = "\n".join(self.blokkok(belso))
                ki.append(f'<blockquote class="{osztaly}">{tartalom}</blockquote>' if osztaly else
                          f"<blockquote>{tartalom}</blockquote>")
                i = j
                continue
            # lista
            if _LISTA_RE.match(sor):
                html_, i = self._lista(sorok, i)
                ki.append(html_)
                continue
            # bekezdés
            j, bek = i, []
            while j < n and sorok[j].strip() and not (
                    _CIM_RE.match(sorok[j]) or _HR_RE.match(sorok[j]) or sorok[j].lstrip().startswith(("```", ">"))
                    or (j > i and _LISTA_RE.match(sorok[j]))
                    or (sorok[j].lstrip().startswith("|") and j + 1 < n and _TABLA_ELV_RE.match(sorok[j + 1]))):
                bek.append(sorok[j].strip())
                j += 1
            ki.append(f"<p>{_sorbeli(' '.join(bek))}</p>")
            i = j
        return ki

    def _lista(self, sorok, i):
        """Lista a(z) i. sortól; a behúzás szerint egymásba ágyazva. Vissza: (html, a következő sor indexe)."""
        n = len(sorok)
        m = _LISTA_RE.match(sorok[i])
        alap = len(m.group(1))
        szamozott = m.group(2)[0].isdigit()
        kezdo = int(re.sub(r"\D", "", m.group(2))) if szamozott else 1
        elemek = []                 # [sorok] – az elem saját sorai (első sor + behúzott folytatás, alárendelt lista)
        while i < n:
            sor = sorok[i]
            if not sor.strip():
                # üres sor: a lista folytatódik, ha utána behúzott sor vagy azonos szintű elem jön
                j = i
                while j < n and not sorok[j].strip():
                    j += 1
                if j < n and elemek and (_behuzas(sorok[j]) > alap or (
                        _LISTA_RE.match(sorok[j]) and _behuzas(sorok[j]) == alap
                        and _LISTA_RE.match(sorok[j]).group(2)[0].isdigit() == szamozott)):
                    elemek[-1].append("")
                    i = j
                    continue
                break
            m = _LISTA_RE.match(sor)
            bh = _behuzas(sor)
            if m and bh == alap:
                if m.group(2)[0].isdigit() != szamozott:
                    break
                elemek.append([(m.group(3), len(m.group(1)) + len(m.group(2)) + 1)])
            elif bh > alap and elemek:
                elemek[-1].append(sor)
            elif bh < alap or (m and bh != alap) or not elemek:
                break
            else:                    # behúzás nélküli folytatósor (laza írásmód)
                elemek[-1].append(sor)
            i += 1
        li = []
        for e in elemek:
            (elso, eltolas), maradek = e[0], e[1:]
            belso = [elso]
            for s in maradek:
                le = min(_behuzas(s), eltolas)
                belso.append(s[le:] if s.strip() else "")
            reszek = self.blokkok(belso)
            if reszek and reszek[0].startswith("<p>") and "" not in maradek:
                reszek[0] = reszek[0][3:-4]           # szoros lista: az első bekezdés <p> nélkül
            li.append("<li>" + "\n".join(reszek) + "</li>")
        tag = "ol" if szamozott else "ul"
        kezd = f' start="{kezdo}"' if szamozott and kezdo != 1 else ""
        return f"<{tag}{kezd}>\n" + "\n".join(li) + f"\n</{tag}>", i


# ------------------------------------------------------------------ oldal
_STILUS = """
:root{--hatter:#f6f7f9;--lap:#ffffff;--szoveg:#1d2330;--halvany:#5b6475;--keret:#dde1e8;--kiemelo:#1f5fbf;
--kod:#eef1f6;--fej:#eef2f8;--tipp:#e8f4ec;--tipp-sz:#2e7d4f;--figy:#fdf1e4;--figy-sz:#b4630f;}
@media (prefers-color-scheme: dark){:root{--hatter:#14171c;--lap:#1c2027;--szoveg:#e3e6eb;--halvany:#9aa3b2;
--keret:#323844;--kiemelo:#6ea2ef;--kod:#262b34;--fej:#232935;--tipp:#1b2e23;--tipp-sz:#6cc493;--figy:#33281a;
--figy-sz:#f0a55a;}}
*{box-sizing:border-box}
html{scroll-behavior:smooth}
body{margin:0;background:var(--hatter);color:var(--szoveg);font:16px/1.6 "Segoe UI",system-ui,-apple-system,sans-serif}
.keret{display:flex;max-width:1400px;margin:0 auto;gap:24px;padding:24px 16px}
nav.tj{position:sticky;top:16px;align-self:flex-start;flex:0 0 290px;max-height:calc(100vh - 32px);overflow:auto;
background:var(--lap);border:1px solid var(--keret);border-radius:10px;padding:14px 16px;font-size:14px}
nav.tj h2{font-size:13px;text-transform:uppercase;letter-spacing:.06em;color:var(--halvany);margin:0 0 8px;border:0;padding:0}
nav.tj ol{list-style:none;margin:0;padding:0}
nav.tj ol ol{padding-left:14px;margin:2px 0 6px}
nav.tj li{margin:2px 0}
nav.tj a{color:var(--szoveg);text-decoration:none}
nav.tj a:hover{color:var(--kiemelo);text-decoration:underline}
nav.tj ol ol a{color:var(--halvany)}
main{flex:1;min-width:0;background:var(--lap);border:1px solid var(--keret);border-radius:10px;padding:28px 40px 48px}
header.fej{display:flex;align-items:center;gap:16px;margin-bottom:8px}
header.fej img{width:64px;height:64px}
h1{font-size:30px;line-height:1.25;margin:0}
h2{font-size:24px;margin:44px 0 12px;padding-bottom:6px;border-bottom:2px solid var(--keret)}
h3{font-size:19px;margin:30px 0 8px}
h4{font-size:16px;margin:22px 0 6px}
h2,h3,h4{scroll-margin-top:12px}
a{color:var(--kiemelo)}
p{margin:10px 0}
ul,ol{padding-left:26px;margin:8px 0}
li{margin:3px 0}
code{font-family:Consolas,"Cascadia Mono",monospace;font-size:.9em;background:var(--kod);padding:1px 5px;border-radius:4px}
pre{background:var(--kod);padding:12px 14px;border-radius:8px;overflow-x:auto;white-space:pre-wrap;word-break:break-word}
pre code{background:none;padding:0}
.tabla{overflow-x:auto;margin:12px 0}
table{border-collapse:collapse;width:100%;font-size:14.5px}
th,td{border:1px solid var(--keret);padding:6px 10px;text-align:left;vertical-align:top}
th{background:var(--fej);font-weight:600}
blockquote{margin:14px 0;padding:8px 16px;border-left:4px solid var(--keret);background:var(--fej);border-radius:0 8px 8px 0}
blockquote.tipp{border-left-color:var(--tipp-sz);background:var(--tipp)}
blockquote.figyelem{border-left-color:var(--figy-sz);background:var(--figy)}
blockquote p{margin:6px 0}
hr{border:0;border-top:1px solid var(--keret);margin:28px 0}
@media (max-width:900px){.keret{flex-direction:column}nav.tj{position:static;flex:none;max-height:none}
main{padding:20px 16px 32px}}
@media print{body{background:#fff;color:#000;font-size:11pt}.keret{display:block;padding:0;max-width:none}
nav.tj{position:static;max-height:none;border:0;padding:0;page-break-after:always}
main{border:0;padding:0}a{color:#000;text-decoration:none}
h2{page-break-before:always;border-color:#999}h2,h3,h4{page-break-after:avoid}
table,blockquote,pre{page-break-inside:avoid}th{background:#eee}
code,pre,blockquote,blockquote.tipp,blockquote.figyelem{background:#f3f3f3}}
"""


def markdown_html(md_szoveg, logo=None):
    """A Markdown-szövegből a teljes HTML-oldal (szöveg). logo: a jelvény PNG-bájtjai (beágyazódik) vagy None."""
    at = _Atalakito()
    torzs = at.blokkok(md_szoveg.replace("\r\n", "\n").replace("\t", "    ").split("\n"))
    cim = at.cim or "Használati útmutató"
    if logo and torzs and torzs[0].startswith("<h1"):
        kep = base64.b64encode(logo).decode("ascii")
        torzs[0] = f'<header class="fej"><img src="data:image/png;base64,{kep}" alt="">{torzs[0]}</header>'
    tj = ['<nav class="tj"><h2>Tartalom</h2><ol>']
    nyitott = False
    for szint, hid, szoveg in at.tartalom:
        if szint == 2:
            if nyitott:
                tj.append("</ol></li>")
                nyitott = False
            tj.append(f'<li><a href="#{hid}">{html.escape(szoveg)}</a>')
            tj.append("<ol>")
            nyitott = True
        else:
            tj.append(f'<li><a href="#{hid}">{html.escape(szoveg)}</a></li>')
    if nyitott:
        tj.append("</ol></li>")
    tj.append("</ol></nav>")
    tartalomjegyzek = re.sub(r"<ol></ol>", "", "\n".join(tj))
    return ("<!DOCTYPE html>\n<html lang=\"hu\">\n<head>\n<meta charset=\"utf-8\">\n"
            "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n"
            "<meta name=\"color-scheme\" content=\"light dark\">\n"
            f"<title>{html.escape(cim)}</title>\n<style>{_STILUS}</style>\n</head>\n<body>\n<div class=\"keret\">\n"
            f"{tartalomjegyzek}\n<main>\n" + "\n".join(torzs) + "\n</main>\n</div>\n</body>\n</html>\n")


def html_keszit(md_ut, html_ut):
    """A Markdown-útmutatóból önálló HTML-fájl. A mellette lévő logo.png (ha van) beágyazódik. Vissza: html_ut."""
    md_ut, html_ut = Path(md_ut), Path(html_ut)
    logo_ut = md_ut.parent / "logo.png"
    logo = logo_ut.read_bytes() if logo_ut.is_file() else None
    oldal = markdown_html(md_ut.read_text(encoding="utf-8-sig"), logo)
    html_ut.parent.mkdir(parents=True, exist_ok=True)
    html_ut.write_text(oldal, encoding="utf-8")
    return html_ut


# ------------------------------------------------------------------ megnyitás
def utmutato_helye():
    """Az útmutató Markdown-fájlja, vagy None, ha nincs meg."""
    jeloltek = []
    if getattr(sys, "frozen", False):
        prog = Path(sys.executable).resolve().parent
        jeloltek += [prog / "docs" / FAJLNEV, Path(getattr(sys, "_MEIPASS", prog)) / "docs" / FAJLNEV]
        mutato = prog / "adat_mappa.txt"            # fejlesztői telepítés: a forrásmappa az adatmappa
        try:
            if mutato.is_file():
                jeloltek.append(Path(mutato.read_text(encoding="utf-8-sig").strip()) / "docs" / FAJLNEV)
        except OSError:
            pass
    jeloltek.append(Path(__file__).resolve().parent / "docs" / FAJLNEV)
    return next((p for p in jeloltek if p.is_file()), None)


def _azonosito():
    try:
        import modulok
        return modulok.AZONOSITO
    except (ImportError, AttributeError):
        return "program"


def megnyit(szulo=None):
    """Az útmutató megnyitása a böngészőben (HTML az ideiglenes mappában). Vissza: a HTML útja vagy None."""
    md = utmutato_helye()
    if md is None:
        _uzenet(szulo, "A használati útmutató nem található a program mappájában "
                       f"(docs\\{FAJLNEV}). Telepítse újra a programot, vagy kérjen segítséget a támogatástól.")
        return None
    try:
        cel = Path(tempfile.gettempdir()) / f"{_azonosito()}_sugo" / "HASZNALATI_UTMUTATO.html"
        html_keszit(md, cel)                          # mindig újra (gyors; frissítés után sem marad régi)
        if os.name == "nt":
            os.startfile(str(cel))
        else:                                        # pragma: no cover – csak Windowson használt
            import webbrowser
            webbrowser.open(cel.as_uri())
        return cel
    except Exception as e:                            # pl. írásvédett ideiglenes mappa, nincs társított böngésző
        _uzenet(szulo, f"A használati útmutató nem nyitható meg:\n{e}")
        return None


def _uzenet(szulo, szoveg):
    try:
        from tkinter import messagebox
        messagebox.showwarning("Súgó", szoveg, parent=szulo) if szulo is not None else \
            messagebox.showwarning("Súgó", szoveg)
    except Exception:
        print(szoveg)


if __name__ == "__main__":
    if len(sys.argv) >= 3:
        print(html_keszit(sys.argv[1], sys.argv[2]))
    else:
        megnyit()
