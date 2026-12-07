# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Súgó: a valódi használati útmutatóból (docs/HASZNALATI_UTMUTATO.md) készülő HTML ellenőrzése – címek és horgonyok,
tartalomjegyzék, táblázatok, listák, megjegyzések, nincs nyers Markdown-jelölés, nincs más termék- vagy gyártónév,
értelmezhető HTML, ésszerű méret; a Markdown-átalakító alapesetei; a megnyitás (a böngészőt a teszt helyettesíti)."""
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import os, re, sys, tempfile
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, PROJ)
os.environ.setdefault("EZDXF_DISABLE_C_EXT", "1")
import sugo

hibak = []


def ell(felt, szoveg):
    print(("ok   " if felt else "HIBA ") + szoveg)
    if not felt:
        hibak.append(szoveg)


MD = Path(PROJ) / "docs" / "HASZNALATI_UTMUTATO.md"
TMP = Path(tempfile.mkdtemp(prefix="t_sugo_"))
ell(MD.is_file(), "az útmutató megvan")
md = MD.read_text(encoding="utf-8")
ki = sugo.html_keszit(MD, TMP / "utmutato.html")
h = ki.read_text(encoding="utf-8")

# ---- szerkezet
md_h2 = [s for s in md.splitlines() if s.startswith("## ")]
md_h3 = [s for s in md.splitlines() if s.startswith("### ")]
ell(len(md_h2) >= 12 and len(md_h3) >= 40, f"az útmutató tagolt ({len(md_h2)} fejezet, {len(md_h3)} alfejezet)")
for kell in ("Bevezetés", "Telepítés", "Frissítés", "Eltávolítás", "Első indítás", "Beállítások",
             "Bemérési dokumentáció", "Geodéziai számítások", "E-ING változás", "Kitűzés előkészítés",
             "e-közmű SHP → DXF", "Utcakép", "PDF-szerkesztő", "Dokumentum → MD", "Visszajelzés, hibajelentés",
             "Gyakori kérdések és hibaelhárítás", "Billentyűparancsok", "Fájlok és mappák", "Adatvédelem"):
    ell(f"## {kell}" in md, f"fejezet: {kell}")
for kell in ("Frissítések keresése", "Új változat keresése induláskor és futás közben 6 óránként", "Új változat érhető el",
             "Frissítés most", "Saját adataim megtartása", "--csendes", "SmartScreen", "F11", "ráosztás",
             "községi gyűjtő", "Munkaterület", "Aranykorona", "beépítettség", "@dY dX", "t5", "REC",
             "a vázrajzot aláíró földmérő felel", "Adatigénylés előkészítése", "Letöltések figyelése",
             "Igénylések naplója", "Mezők megjelölése", "Szöveg másolása", "Melléklet mentése", "Levelezőben",
             "gttasupport@gmail.com"):
    ell(kell in md, f"tartalom: {kell}")

hk = re.findall(r'<h([1-4]) id="([^"]+)">', h)
ell(len([1 for s, _ in hk if s == "1"]) == 1, "egy 1. szintű cím")
ell(len([1 for s, _ in hk if s == "2"]) == len(md_h2), "minden fejezetcím HTML-címmé vált, horgonnyal")
ell(len({i for _, i in hk}) == len(hk), "a horgonyok egyediek")
ell(all(re.fullmatch(r"[a-z0-9-]+", i) for _, i in hk), "a horgonyok ékezet és szóköz nélküliek")
tj = re.search(r'<nav class="tj">(.*?)</nav>', h, re.S)
ell(tj is not None, "van tartalomjegyzék")
tj_linkek = re.findall(r'href="#([^"]+)"', tj.group(1) if tj else "")
ell(len(tj_linkek) == len(md_h2) + len(md_h3), f"a tartalomjegyzék a 2. és 3. szintű címeket tartalmazza ({len(tj_linkek)})")
ell(set(tj_linkek) <= {i for _, i in hk}, "a tartalomjegyzék hivatkozásai létező horgonyra mutatnak")
ell("<title>Geodézia és Tervezés támogató alkalmazás – Használati útmutató</title>" in h, "az oldal címe az útmutató címe")

# ---- elemek
ell(h.count("<table>") == len(re.findall(r"^\|[-| :]+\|\s*$", md, re.M)), f"minden táblázat elkészült ({h.count('<table>')})")
ell(h.count("<th>") > 50 and h.count("<td>") > 500, "táblázatfejek és -cellák")
ell("<ol>" in h and "<ul>" in h and re.search(r"<li>[^<]*(<[^/][^>]*>[^<]*</[^>]+>[^<]*)*<ul>", h) is not None,
    "számozott, felsorolásos és egymásba ágyazott lista")
ell('<blockquote class="tipp">' in h and '<blockquote class="figyelem">' in h, "Tipp és Figyelem megjegyzések")
ell("<pre><code>" in h and "<code>" in h, "kódblokk és kódrészlet")
ell('href="mailto:gttasupport@gmail.com"' in h, "a támogatási cím levélhivatkozás")
ell('src="data:image/png;base64,' in h, "a jelvény beágyazva")
ell("prefers-color-scheme: dark" in h and "@media print" in h, "sötét téma és nyomtatási stílus")

# ---- nincs nyers jelölés
szoveg = re.sub(r"<(style|code|pre)[^>]*>.*?</\1>", "", h, flags=re.S)
szoveg = re.sub(r"<[^>]+>", "", szoveg)
ell("**" not in szoveg, "nem maradt nyers ** jelölés")
ell(not re.search(r"(^|\s)#{1,6}\s", szoveg), "nem maradt nyers # cím")
ell(not re.search(r"^\s*\|.*\|\s*$", szoveg, re.M), "nem maradt nyers táblázatsor")
ell("```" not in szoveg, "nem maradt nyers kódblokk-jel")

# ---- termék- és gyártósemlegesség (az „OpenAI-kompatibilis” protokollnév megengedett)
TILTOTT = ["ZWCAD", "AutoCAD", "BricsCAD", "GstarCAD", "Google", "Chrome", "Chromium", "Edge", "Firefox", "Claude",
           "Anthropic", "Gemini", "ChatGPT", "GPT", "Microsoft", "Excel", "Word", "PowerPoint", "Outlook", "Adobe",
           "Acrobat", "Trimble", "Topcon", "Sokkia", "Nikon", "Carlson", "Geodimeter", "Zeiss", "FOIF", "GeoCalc",
           "GeoEasy", "ESRI", "Gama", "GitHub", "Ollama", "LM Studio", "Qwen", "DirectML", "Lechner", "DPAPI",
           "PyMuPDF", "pypdf", "pypdfium2", "Pillow", "lxml", "ezdxf", "openpyxl", "PyInstaller", "Python"]
ellenorzott = md.replace("OpenAI-kompatibilis", "")
talalt = [t for t in TILTOTT if re.search(rf"(?<![\w-]){re.escape(t)}(?![\w])", ellenorzott)]
ell(not talalt, "nincs más termék- vagy gyártónév" + (f": {', '.join(talalt)}" if talalt else ""))
ell("OpenAI" not in ellenorzott, "OpenAI csak az „OpenAI-kompatibilis” protokollnévben")

# ---- érvényes HTML, méret
try:
    import lxml.html
    fa = lxml.html.fromstring(h)
    ell(fa.tag == "html" and fa.find("body") is not None and len(fa.xpath("//main//h2")) == len(md_h2),
        "a HTML értelmezhető (lxml)")
except ImportError:
    print("kihagyva: lxml nincs telepítve")
meret = ki.stat().st_size
ell(20_000 < meret < 2_000_000, f"ésszerű méret ({meret // 1024} kB)")
ell(h.count("<div") == h.count("</div>") and h.count("<ul") == h.count("</ul>") and h.count("<ol") == h.count("</ol>")
    and h.count("<li>") == h.count("</li>") and h.count("<table>") == h.count("</table>"), "a címkék párosak")

# ---- az átalakító alapesetei
o = sugo.markdown_html("# Cím\n\nSzöveg **félkövér** és *dőlt*, `k**ód`.\n\n1. egy\n   folytatás\n2. kettő\n   - al\n"
                       "     - mélyebb\n\n| A | B |\n|---|---:|\n| 1 | `x|y` |\n\n> **Tipp:** jó\n\n---\n\n"
                       "[link](https://pelda.invalid/)\n")
ell("<strong>félkövér</strong>" in o and "<em>dőlt</em>" in o and "<code>k**ód</code>" in o, "átalakító: kiemelés, kód")
ell(re.search(r"<ol>\s*<li>egy folytatás</li>\s*<li>kettő\s*<ul>\s*<li>al\s*<ul>\s*<li>mélyebb</li>", o) is not None,
    "átalakító: lista folytatósorral és két szintű beágyazással")
ell('<td style="text-align:right"><code>x|y</code></td>' in o, "átalakító: táblázat igazítással, | a kódban")
ell('<blockquote class="tipp">' in o and "<hr>" in o and '<a href="https://pelda.invalid/">link</a>' in o,
    "átalakító: megjegyzés, vonal, hivatkozás")
ell("&lt;script&gt;" in sugo.markdown_html("<script>alert(1)</script>"), "átalakító: a HTML-t nem engedi át")

# ---- megnyitás (a böngésző helyett rögzítjük a hívást)
nyitott = []
regi = getattr(os, "startfile", None)
os.startfile = lambda p, *a: nyitott.append(p)
try:
    ut = sugo.megnyit()
finally:
    if regi is not None:
        os.startfile = regi
    else:
        del os.startfile
ell(ut is not None and Path(ut).is_file() and nyitott == [str(ut)], "megnyit: HTML a TEMP-ben, megnyitva")
ell(sugo.utmutato_helye() == MD.resolve(), "az útmutató helye (forrásból)")

print("HIBÁS LÉPÉSEK:", ", ".join(hibak) if hibak else "nincs")
