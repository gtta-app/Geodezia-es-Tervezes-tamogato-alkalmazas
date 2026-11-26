# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Visszajelzés / hibajelentés: tárgy, szöveg, melléklet (diagnosztika, képernyőkép), mailto-hivatkozás, a küldési
módok sorrendje (levelezési felület → mailto → vágólap), és a párbeszédablak. Valódi levél nem megy ki: a levelező
megnyitását a teszt helyettesíti."""
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import os, sys, tempfile, time, urllib.parse, zipfile
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, PROJ)
os.environ.setdefault("EZDXF_DISABLE_C_EXT", "1")
TMP = Path(tempfile.mkdtemp(prefix="t_visszajelzes_"))
os.environ["BEMERES_ALLAPOT"] = str(TMP / "allapot.json")
import modulok as MOD
import visszajelzes as V

hibak = []


def ell(felt, szoveg):
    print(("ok   " if felt else "HIBA ") + szoveg)
    if not felt:
        hibak.append(szoveg)


ell(MOD.TAMOGATAS_EMAIL == "gttasupport@gmail.com", "támogatási cím")
kod = MOD.tamogatas_kodol("https://pelda.invalid/fogado", "titkos-kulcs")
ell(b"pelda" not in kod and b"titkos" not in kod and MOD.tamogatas_dekodol(kod) == {"url": "https://pelda.invalid/fogado",
                                                                                  "kulcs": "titkos-kulcs"},
    "fogadócím: kódolva tárolódik, visszafejthető")
forras = open(os.path.join(PROJ, "modulok.py"), encoding="utf-8").read()
ell("script.google" not in forras and "/exec" not in forras, "fogadócím: nincs a forráskódban")
t = V.targy("Hibajelentés", "Nem nyílik meg a GML ő ű")
ell(t.startswith(f"[{MOD.AZONOSITO} {MOD.VERZIO}] Hibajelentés: Nem nyílik meg"), f"tárgy ({t})")
naplo = TMP / "hiba.log"
naplo.write_text("Traceback (most recent call last):\n  ValueError: próba\n", encoding="utf-8")
d = V.diagnosztika(None, naplo)
ell(MOD.VERZIO in d and "ValueError: próba" in d and "api_kulcs" not in d.lower(), "diagnosztika: verzió, hibanapló, kulcs nélkül")
from PIL import Image
z = V.melleklet(d, Image.new("RGB", (40, 30), "white"), TMP)
with zipfile.ZipFile(z) as zf:
    ell(sorted(zf.namelist()) == ["diagnosztika.txt", "kepernyokep.png"], "melléklet: diagnosztika és képernyőkép")
url = V.mailto_url(MOD.TAMOGATAS_EMAIL, "tárgy ő", "szöveg " * 1000)
p = urllib.parse.urlparse(url)
q = urllib.parse.parse_qs(p.query)
ell(p.scheme == "mailto" and p.path == MOD.TAMOGATAS_EMAIL and q["subject"] == ["tárgy ő"], "mailto: címzett, tárgy")
ell(len(q["body"][0]) < 2000 and "mellékletben" in q["body"][0], "mailto: a hosszú szöveg rövidítve")

# küldési módok
hivas = {}
r = V.kuld("Javaslat", "Legyen sötét téma", "en@pelda.hu", d, None,
           mapi=lambda c, t, s, m, h: (hivas.update(c=c, t=t, s=s, m=m), "ok")[1])
ell(r[0] == "mapi" and hivas["c"] == MOD.TAMOGATAS_EMAIL and hivas["m"] and str(hivas["m"][0]).endswith(".zip")
    and "Válaszcím: en@pelda.hu" in hivas["s"], "levelezési felület: címzett, melléklet, válaszcím")
nyitott = []
r = V.kuld("Hibajelentés", "Összeomlik", "", d, None, mapi=lambda *a: None, megnyito=nyitott.append)
ell(r[0] == "mailto" and nyitott and nyitott[0].startswith("mailto:gttasupport@gmail.com?"), "tartalék: mailto")
ell("A mellékletet kérem csatolni" in urllib.parse.unquote(nyitott[0]), "mailto: utalás a mellékletre")


def hiba(_):
    raise OSError("nincs levelező")


r = V.kuld("Kérdés", "Hogyan?", "", None, None, mapi=lambda *a: None, megnyito=hiba)
ell(r == ("vagolap", None), "ha nincs levelező: vágólap, melléklet nélkül")
r = V.kuld("Kérdés", "Mégse", "", d, None, mapi=lambda *a: "megszakitva")
ell(r[0] == "mapi_megszakitva", "a felhasználó megszakíthatja")

# közvetlen küldés egy helyi próba-fogadóra
import json, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
kapott = []
ELVART_KULCS = MOD.TAMOGATAS_KULCS


class Fogado(BaseHTTPRequestHandler):
    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        kapott.append((self.headers.get("Content-Type"), json.loads(self.rfile.read(n).decode("utf-8"))))
        kod = 500 if kapott[-1][1].get("uzenet") == "hibát kérek" else 200
        if self.path == "/atiranyit":                       # a fogadó a választ átirányítással adja
            self.send_response(302)
            self.send_header("Location", "/valasz")
            self.end_headers()
            return
        elutasit = kapott[-1][1].get("kulcs") != ELVART_KULCS
        self.send_response(kod)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write('{"ok": false, "uzenet": "ismeretlen küldő"}'.encode("utf-8") if elutasit else b'{"ok": true}')

    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write('{"ok": true, "uzenet": "elküldve"}'.encode("utf-8"))

    def log_message(self, *a):
        pass


srv = ThreadingHTTPServer(("127.0.0.1", 0), Fogado)
threading.Thread(target=srv.serve_forever, daemon=True).start()
URL = f"http://127.0.0.1:{srv.server_address[1]}/jelentes"
ok = V.kozvetlen_kuld(URL, "Hibajelentés", "Összeomlik a mentésnél ő ű", "en@pelda.hu", d, Image.new("RGB", (50, 40), "red"))
ct, adat = kapott[-1]
ell(ok and ct.startswith("application/json") and adat["email"] == "en@pelda.hu" and "ő ű" in adat["message"]
    and adat["_subject"].startswith(f"[{MOD.AZONOSITO}") and adat["kepernyokep_png_base64"] and "ValueError" in adat["diagnosztika"]
    and adat["kulcs"] == MOD.TAMOGATAS_KULCS,
    "közvetlen küldés: tárgy, szöveg, válaszcím, diagnosztika, kép")
try:
    V.kozvetlen_kuld(URL, "Hibajelentés", "hibát kérek")
    ell(False, "közvetlen küldés: a fogadó hibája jelzésre kerül")
except OSError as e:
    ell("500" in str(e), f"közvetlen küldés: a fogadó hibája jelzésre kerül ({e})")
ell(V.kozvetlen_kuld(URL.replace("/jelentes", "/atiranyit"), "Kérdés", "átirányítással"),
    "közvetlen küldés: a fogadó átirányítását követi")
eredeti = MOD.TAMOGATAS_KULCS
MOD.TAMOGATAS_KULCS = "rossz"
try:
    V.kozvetlen_kuld(URL, "Kérdés", "rossz kulccsal")
    ell(False, "közvetlen küldés: a fogadó elutasítása hibaként jelenik meg")
except OSError as e:
    ell("elutasította" in str(e), f"közvetlen küldés: a fogadó elutasítása hibaként jelenik meg ({e})")
MOD.TAMOGATAS_KULCS = eredeti
try:
    V.kozvetlen_kuld("http://127.0.0.1:9/x", "Kérdés", "x", idotullepes=3)
    ell(False, "közvetlen küldés: elérhetetlen fogadó")
except OSError:
    ell(True, "közvetlen küldés: elérhetetlen fogadó → érthető hiba")
srv.shutdown()

# felület
import bemeres_app as BA
app = BA.App()


def pump(s):
    t0 = time.time()
    while time.time() - t0 < s:
        app.update()
        time.sleep(0.02)


pump(0.5)
ell(app.folap.vissza_sor["sor"].winfo_ismapped(), "kezdőlap: Visszajelzés link")
eredeti_url = MOD.TAMOGATAS_URL
MOD.TAMOGATAS_URL = ""
w = V.ablak(app, app, naplo)
pump(0.3)
def _cimkek(x):
    for c in x.winfo_children():
        if c.winfo_class() == "TLabel":
            yield str(c.cget("text"))
        yield from _cimkek(c)


ell(any("gttasupport@gmail.com" in s for s in _cimkek(w)), "párbeszédablak a címzettel")
gombok = [c.cget("text") for c in w.winfo_children()[0].winfo_children()[-1].winfo_children()]
ell(gombok == ["Levelezőben", "Szöveg másolása", "Melléklet mentése…", "Mégse"], f"gombok fogadócím nélkül ({gombok})")
w.destroy()
MOD.TAMOGATAS_URL = "https://pelda.invalid/x"
w = V.ablak(app, app, naplo)
pump(0.2)
gombok = [c.cget("text") for c in w.winfo_children()[0].winfo_children()[-1].winfo_children()]
ell(gombok[0] == "Küldés", "fogadócímmel a Küldés az első gomb")
w.destroy()
MOD.TAMOGATAS_URL = eredeti_url
if os.path.isfile(os.path.join(PROJ, "tamogatas.dat")):
    ell(MOD.TAMOGATAS_URL.startswith("https://") and MOD.TAMOGATAS_KULCS, "a közvetlen küldés fogadócíme a helyi fájlból betöltve")
else:
    ell(MOD.TAMOGATAS_URL == "", "tamogatas.dat nélkül nincs közvetlen küldés")
app.folap.select(8)
pump(0.3)
ell(app.folap.sav_vissza["sor"].winfo_ismapped(), "modul fejléce: visszajelzés ikon")
app.destroy()
print("HIBÁS LÉPÉSEK:", ", ".join(hibak) if hibak else "nincs")
