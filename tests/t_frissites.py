# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Frissítés: verzió-összehasonlítás, a legutóbbi kiadás értelmezése (telepítő, ellenőrzőösszeg), letöltés helyi
próbaszerverről ellenőrzéssel, a telepítő indítási paraméterei, a telepítő --varj / --indit kapcsolói, és a
felület (értesítő sáv, Névjegy). Az internetet nem használja."""
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import hashlib, json, os, sys, tempfile, threading, time, zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, PROJ)
sys.path.insert(0, os.path.join(PROJ, "epites"))
os.environ.setdefault("EZDXF_DISABLE_C_EXT", "1")
TMP = Path(tempfile.mkdtemp(prefix="t_frissites_"))
os.environ["BEMERES_ALLAPOT"] = str(TMP / "allapot.json")
import modulok as MOD
import frissites as F

hibak = []


def ell(felt, szoveg):
    print(("ok   " if felt else "HIBA ") + szoveg)
    if not felt:
        hibak.append(szoveg)


ell(F.ujabb("v1.0.1", "1.0.0") and not F.ujabb("1.0.0", "1.0.0") and F.ujabb("1.10.0", "1.9.9")
    and not F.ujabb("0.9", "1.0.0"), "verzió-összehasonlítás")
ell(not F.ujabb("1.0", "1.0.0") and not F.ujabb("1.0.0", "1.0") and not F.ujabb("1.1.0-beta", "1.1.0")
    and F.ujabb("1.1.0", "1.1.0-rc1") and F.ujabb("1.1.0-beta", "1.0.9"), "verzió: záró nullák, előzetes változat")
ell(MOD.FRISSITES_TAROLO == "gtta-app/Geodezia-es-Tervezes-tamogato-alkalmazas", "kiadási tároló")

# ---- helyi próbaszerver: kiadás-leíró + telepítő + ellenőrzőösszeg
TELEPITO = os.urandom(300_000)
SHA = hashlib.sha256(TELEPITO).hexdigest()


class Szerver(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path.endswith(".exe"):
            adat = TELEPITO if "rossz" not in self.path else TELEPITO[:-1] + b"x"
        elif self.path.endswith(".sha256"):
            adat = f"{SHA}  GeodeziaTervezes_telepito_9.9.9.exe\n".encode()
        else:
            adat = b"{}"
        self.send_response(200)
        self.send_header("Content-Length", str(len(adat)))
        self.end_headers()
        self.wfile.write(adat)

    def log_message(self, *a):
        pass


srv = ThreadingHTTPServer(("127.0.0.1", 0), Szerver)
threading.Thread(target=srv.serve_forever, daemon=True).start()
ALAP = f"http://127.0.0.1:{srv.server_address[1]}"
kiadas_json = {"tag_name": "v9.9.9", "name": "9.9.9", "body": "Újdonságok:\n- semmi", "html_url": ALAP + "/oldal",
               "assets": [{"name": "GeodeziaTervezes_telepito_9.9.9.exe", "size": len(TELEPITO),
                           "browser_download_url": ALAP + "/GeodeziaTervezes_telepito_9.9.9.exe"},
                          {"name": "GeodeziaTervezes_telepito_9.9.9.exe.sha256",
                           "browser_download_url": ALAP + "/GeodeziaTervezes_telepito_9.9.9.exe.sha256"}]}


def olvaso(url, idotullepes=20):
    if "api.github.com" in url:
        return json.dumps(kiadas_json).encode()
    return F._get(url)


k = F.legujabb("gtta-app/proba", olvaso=olvaso)
ell(k["verzio"] == "9.9.9" and k["telepito"]["nev"].endswith("9.9.9.exe") and k["sha256"] == SHA,
    "kiadás értelmezése: verzió, telepítő, ellenőrzőösszeg")
haladas = []
ut = F.letolt(k, TMP, haladas.append)
ell(ut.read_bytes() == TELEPITO and haladas and abs(haladas[-1] - 1) < 1e-9, "letöltés haladásjelzéssel, ellenőrizve")
rossz = dict(k, telepito=dict(k["telepito"], url=ALAP + "/rossz.exe"))
try:
    F.letolt(rossz, TMP / "r")
    ell(False, "eltérő ellenőrzőösszeg: nem futtatja")
except OSError as e:
    ell("nem egyezik" in str(e) and not any((TMP / "r").glob("*.exe")), f"eltérő ellenőrzőösszeg: a fájl törölve, nem futtatja ({e})")
k2 = F.legujabb("x/y", olvaso=lambda u, idotullepes=20: json.dumps(dict(kiadas_json, assets=kiadas_json["assets"][:1],
                                                                          body="SHA256: " + "a" * 64)).encode())
ell(k2["sha256"] == "a" * 64, "ellenőrzőösszeg a kiadás leírásából")
# ellenőrzőösszeg nélkül nem tölt le
try:
    F.letolt(dict(k, sha256=None), TMP / "n")
    ell(False, "ellenőrzőösszeg nélkül nem tölt le")
except OSError:
    ell(not any((TMP / "n").glob("*.exe")) if (TMP / "n").exists() else True, "ellenőrzőösszeg nélkül nem tölt le")
# hibás válasz a kiadási oldaltól: OSError (a szál nem hal el csendben)
try:
    F.legujabb("x/y", olvaso=lambda u, idotullepes=20: b"nem json")
    ell(False, "hibás válasz: OSError")
except OSError:
    ell(True, "hibás válasz: OSError")
try:
    F.legujabb("x/y", olvaso=lambda u, idotullepes=20: json.dumps({"assets": [{"name": "A_telepito_1.exe"}]}).encode())
    ell(False, "hiányos kiadás: OSError")
except OSError:
    ell(True, "hiányos kiadás: OSError")


# félbemaradt letöltés: a részfájl törölve
class _Felbe:
    headers = {"Content-Length": str(len(TELEPITO))}

    def __init__(self):
        self.n = 0

    def read(self, _):
        self.n += 1
        if self.n == 1:
            return TELEPITO[:10]
        raise ConnectionResetError("megszakadt")

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


try:
    F.letolt(k, TMP / "f", nyito=lambda req, timeout=60: _Felbe())
    ell(False, "félbemaradt letöltés: hiba")
except OSError:
    ell(not any((TMP / "f").glob("*.exe")), "félbemaradt letöltés: a részfájl törölve")
srv.shutdown()

# ---- a telepítő indítása: paraméterek
prog = TMP / "prog"
prog.mkdir()
(prog / "telepites.json").write_text(json.dumps({"parancsikonok": ["x.lnk"], "regisztracio": True}), encoding="utf-8")
hivas = []
F.telepit(TMP / "telepito.exe", prog, futtato=lambda arg, **kw: hivas.append(arg))
a = hivas[0]
ell(a[1:4] == ["--csendes", "--cel", str(prog)] and "--varj" in a and str(os.getpid()) in a and "--indit" in a
    and "--nincs-parancsikon" not in a and "--nincs-regisztracio" not in a, f"telepítő indítása ({a[1:]})")
(prog / "telepites.json").write_text(json.dumps({"parancsikonok": [], "regisztracio": False}), encoding="utf-8")
hivas.clear()
F.telepit(TMP / "telepito.exe", prog, futtato=lambda arg, **kw: hivas.append(arg))
ell("--nincs-parancsikon" in hivas[0] and "--nincs-regisztracio" in hivas[0], "a korábbi parancsikon- és regisztráció-választás marad")

# ---- a telepítő --varj / --indit kapcsolója (próbacsomaggal, nem létező folyamatra várva)
import subprocess
import telepito as TP
cs = TMP / "csomag.zip"
with zipfile.ZipFile(cs, "w") as z:
    z.writestr("GeodeziaTervezes.exe", b"MZ")
    z.writestr("csomag.json", json.dumps({"verzio": "9.9.9"}))
indult = []
eredeti_popen = subprocess.Popen
subprocess.Popen = lambda arg, **kw: indult.append(arg)
t0 = time.time()
r = TP.main(["--csendes", "--cel", str(TMP / "tel"), "--modulok", "eing", "--nincs-parancsikon", "--nincs-regisztracio",
             "--csomag", str(cs), "--varj", "999999", "--indit"])
subprocess.Popen = eredeti_popen
ell(r == 0 and time.time() - t0 < 20 and indult and indult[0][0].endswith("GeodeziaTervezes.exe"),
    "telepítő: vár a kilépésre, telepít, újraindítja a programot")

# ---- felület
import bemeres_app as BA
app = BA.App()


def pump(s):
    t1 = time.time()
    while time.time() - t1 < s:
        app.update()
        time.sleep(0.02)


pump(0.4)
app.folap.frissites_jelez({"verzio": "9.9.9", "leiras": "x", "telepito": None, "oldal": ""})
pump(0.2)
ell(app.folap._friss_sav.winfo_ismapped(), "kezdőlap: értesítés az új változatról")
w = app.frissites_ablak({"verzio": "9.9.9", "leiras": "Újdonságok", "telepito": None, "oldal": ""})
pump(0.2)
ell(w.winfo_exists(), "frissítés-ablak a kiadás leírásával")
w.destroy()
ell(app.folap.sugo_sor["sor"].winfo_ismapped(), "kezdőlap: Súgó link")
app.folap.select(7)
app.beall.nb.select(4)
pump(0.3)
ell(hasattr(app.beall, "friss_auto") and app.beall.friss_auto.get(), "Névjegy: automatikus frissítéskeresés bekapcsolva")
app.destroy()
# a felhasználó által szerkeszthető JSON-fájlok (ceg.json, beállítások) BOM-mal mentve is beolvashatók
import re as _re
_rossz = []
for _f in Path(PROJ).glob("**/*.py"):
    if "tests" in _f.parts or not (Path(PROJ) / ".git").exists():
        continue
    for _n, _s in enumerate(_f.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
        if _re.search(r'json\.loads\(.*read_text\(encoding="utf-8"\)', _s):
            _rossz.append(f"{_f.name}:{_n}")
ell(not _rossz, "JSON-olvasás BOM-tűrő (utf-8-sig) " + ", ".join(_rossz[:5]))
print("HIBÁS LÉPÉSEK:", ", ".join(hibak) if hibak else "nincs")
