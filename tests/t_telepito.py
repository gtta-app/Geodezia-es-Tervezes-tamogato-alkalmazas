# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Modulrendszer és telepítő: modulok.json, rejthető fülek, Beállítások-lap, csendes telepítés / frissítés /
eltávolítás ideiglenes mappába (regisztráció és parancsikon nélkül)."""
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import json, os, shutil, sys, tempfile, zipfile
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, PROJ)
sys.path.insert(0, os.path.join(PROJ, "epites"))
TMP = Path(tempfile.mkdtemp(prefix="t_telepito_"))
os.environ["BEMERES_MODULOK"] = str(TMP / "modulok.json")
os.environ["LOCALAPPDATA"] = str(TMP / "localappdata")        # a mentési mappa is ide kerüljön
os.environ["APPDATA"] = str(TMP / "appdata")                  # az „adatokkal” eltávolítás ne a valódi kulcsokat törölje
(TMP / "appdata" / "GeodeziaTervezes").mkdir(parents=True)
import modulok as M
import eltavolito as EL
import telepito as TP

hibak = []


def ell(felt, szoveg):
    print(("ok   " if felt else "HIBA ") + szoveg)
    if not felt:
        hibak.append(szoveg)


# ---- modulok.json
ell(M.betolt() == M.KULCSOK, "hiányzó modulok.json: minden modul be")
M.ment(["eing", "geo"])
ell(M.betolt() == ["geo", "eing"], "mentés / betöltés, MODULOK-sorrend")
(TMP / "modulok.json").write_text("{hibás", encoding="utf-8")
ell(M.betolt() == M.KULCSOK, "hibás fájl: minden modul be")
try:
    M.ment([])
    ell(False, "üres modullista elutasítva")
except ValueError:
    ell(True, "üres modullista elutasítva")
ell(M.ertelmez("mind") == M.KULCSOK and M.ertelmez("eing, bemeres") == ["bemeres", "eing"], "parancssori lista")
try:
    M.ertelmez("eing,valami")
    ell(False, "ismeretlen modulnév elutasítva")
except ValueError:
    ell(True, "ismeretlen modulnév elutasítva")
ell(M.rejtett_sorszamok(["bemeres", "eing"]) == {1, 2, 3, 4, 5, 6, 9, 10}, "rejtett sorszámok")
# csomagok
ell(M.ertelmez("geodezia") == ["bemeres", "geo", "eing", "kituzes", "pdf", "md", "foto"], "Geodéziai csomag: modulok (a fotódokumentációval) + közös eszközök")
ell(set(M.ertelmez("tervezes")) == {"tervezes", "kozmu", "utcakep", "pdf", "md"}, "Tervezési csomag: modulok + közös eszközök")
ell(set(M.ertelmez("geodezia,tervezes")) == set(M.KULCSOK), "mindkét csomag = minden modul")
# frissítés korábbi változatról: az új modul a felhasználó csomagja szerint kapcsolódik be
(TMP / "regi1.json").write_text(json.dumps({"verzio": "1.0.0", "modulok": ["kozmu", "pdf"]}), encoding="utf-8")
(TMP / "regi2.json").write_text(json.dumps({"verzio": "1.0.0", "modulok": ["bemeres", "geo"]}), encoding="utf-8")
ell("tervezes" in M.betolt(TMP / "regi1.json") and "tervezes" not in M.betolt(TMP / "regi2.json")
    and "foto" in M.betolt(TMP / "regi2.json") and "foto" not in M.betolt(TMP / "regi1.json"),
    "frissítéskor az új modulok a felhasználó csomagja szerint kapcsolnak be (Tervezés / Fotódokumentáció)")
M.ment(["bemeres"], TMP / "uj.json")
ell(M.betolt(TMP / "uj.json") == ["bemeres"], "a mentett választás (az ismert modulokkal) változatlanul tér vissza")

# ---- telepítés egy kis próbacsomagból
cs = TMP / "csomag.zip"
with zipfile.ZipFile(cs, "w") as z:
    z.writestr("GeodeziaTervezes.exe", b"MZ proba")
    z.writestr("_internal/lib.dll", b"x" * 5000)
    z.writestr("sablon/Bemérési_jegyzőkönyv.docx", b"docx")
    z.writestr("LICENSE.hu.txt", "EUPL-1.2 magyar")
    z.writestr("csomag.json", json.dumps({"verzio": "9.9.9", "datum": "2026-11-24"}))
cel = TMP / "Programs" / "GeodeziaTervezes"
naplo = []
info = TP.telepit(cel, ["bemeres", "eing"], cs, asztal=False, start=False, regisztracio=False, naplo=naplo.append)
ell((cel / "GeodeziaTervezes.exe").exists() and (cel / "_internal" / "lib.dll").stat().st_size == 5000, "kibontás")
ell(not (cel / "csomag.json").exists(), "a csomag.json nem kerül a programmappába")
ell(M.betolt(cel / "modulok.json") == ["bemeres", "eing"], "modulok.json a választás szerint")
ti = json.loads((cel / "telepites.json").read_text(encoding="utf-8"))
ell(ti["verzio"] == "9.9.9" and ti["regisztracio"] is False and ti["parancsikonok"] == [], "telepites.json")

# ---- frissítés: a saját adatok megmaradnak, az új modulválasztás érvényes
(cel / "sablon" / "ceg.json").write_text('{"ceg": "Próba Kft."}', encoding="utf-8")
(cel / "sablon" / "kepek").mkdir()
(cel / "sablon" / "kepek" / "a.png").write_bytes(b"png")
(cel / "bemeres_app.json").write_text('{"x": 1}', encoding="utf-8")
(cel / "regi_szemet.txt").write_text("régi", encoding="utf-8")
TP.telepit(cel, ["geo"], cs, asztal=False, start=False, regisztracio=False, naplo=naplo.append)
ell(json.loads((cel / "sablon" / "ceg.json").read_text(encoding="utf-8"))["ceg"] == "Próba Kft.", "frissítés: ceg.json megmaradt")
ell((cel / "sablon" / "kepek" / "a.png").exists() and (cel / "bemeres_app.json").exists(), "frissítés: képek, állapot megmaradt")
ell(not (cel / "regi_szemet.txt").exists(), "frissítés: a régi programfájlok törölve")
ell(M.betolt(cel / "modulok.json") == ["geo"], "frissítés: az új modulválasztás érvényes")

# ---- hibás frissítés (kibontás közben hiba): a régi telepítés érintetlen marad
_eredeti_extract = zipfile.ZipFile.extract
_db = {"n": 0}


def _rossz_extract(self, tag, ut=None, pwd=None):
    _db["n"] += 1
    if _db["n"] > 1:
        raise OSError("lemez megtelt (próba)")
    return _eredeti_extract(self, tag, ut, pwd)


zipfile.ZipFile.extract = _rossz_extract
try:
    TP.telepit(cel, ["bemeres"], cs, asztal=False, start=False, regisztracio=False, naplo=naplo.append)
    ell(False, "hibás frissítés: hibát jelez")
except OSError:
    ell(True, "hibás frissítés: hibát jelez")
finally:
    zipfile.ZipFile.extract = _eredeti_extract
ell((cel / "GeodeziaTervezes.exe").exists() and (cel / "sablon" / "ceg.json").exists()
    and M.betolt(cel / "modulok.json") == ["geo"], "hibás frissítés: a régi telepítés és az adatok érintetlenek")
ell(not cel.with_name(cel.name + ".uj").exists() and not cel.with_name(cel.name + ".regi").exists(),
    "hibás frissítés: nem marad átmeneti mappa")

# ---- frissítés, miközben a programmappa egy folyamat munkakönyvtára (a valódi hiba: a mappa nem nevezhető át)
import subprocess as _sp
foglalo = _sp.Popen([sys.executable, "-c", "import time; time.sleep(60)"], cwd=str(cel),
                    creationflags=getattr(_sp, "CREATE_NO_WINDOW", 0))
try:
    TP.telepit(cel, ["bemeres", "geo"], cs, asztal=False, start=False, regisztracio=False, naplo=naplo.append)
    ell(True, "frissítés foglalt programmappával: sikerült")
except Exception as e:
    ell(False, f"frissítés foglalt programmappával: {e}")
finally:
    foglalo.kill()
    foglalo.wait()
ell(json.loads((cel / "sablon" / "ceg.json").read_text(encoding="utf-8"))["ceg"] == "Próba Kft."
    and M.betolt(cel / "modulok.json") == ["bemeres", "geo"] and (cel / "GeodeziaTervezes.exe").exists(),
    "foglalt mappa: elemenkénti csere, a saját adatok megmaradtak")
ell(any("elemenkénti csere" in n for n in naplo), "foglalt mappa: a naplóban az elemenkénti csere")
ell(not cel.with_name(cel.name + ".uj").exists() and not cel.with_name(cel.name + ".regi").exists(),
    "foglalt mappa: nem marad átmeneti mappa")
# a telepítő saját munkakönyvtára a programmappa (a programból indítva így örökli)
eredeti_cwd = os.getcwd()
os.chdir(cel)
try:
    naplo.clear()
    TP.telepit(cel, ["bemeres"], cs, asztal=False, start=False, regisztracio=False, naplo=naplo.append)
    ell(not any("elemenkénti" in n for n in naplo) and Path.cwd() != cel,
        "a telepítő kilép a programmappából, a mappa egyben cserélhető")
finally:
    os.chdir(eredeti_cwd)
import frissites as FR
hiv = {}
FR.telepit(TMP / "x.exe", cel, futtato=lambda arg, **kw: hiv.update(kw))
ell(hiv.get("cwd") and not str(hiv["cwd"]).startswith(str(cel)), "a program a telepítőt a programmappán kívülről indítja")

# ---- a háttérbeli törlő ékezetes, aposztrófos úton is működik, és megvárja a program kilépését
import subprocess, time
ekez = TMP / "Árvíztűrő Józsi's" / "Programs" / "GeodeziaTervezes"
(ekez / "_internal").mkdir(parents=True)
(ekez / "_internal" / "a.dll").write_bytes(b"x")
var = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(2)"])
EL.torlo_indit(ekez, var.pid)
time.sleep(0.8)
ell(ekez.exists(), "törlő: a program kilépéséig vár")
t0 = time.time()
while ekez.exists() and time.time() - t0 < 30:
    time.sleep(0.3)
ell(not ekez.exists(), "törlő: ékezetes, aposztrófos programmappa törölve")
ell(TP._ps("C:\\O'Brien\\x") == "C:\\O''Brien\\x", "parancsikon: aposztróf a PowerShell-szövegben")

# ---- idegen, nem üres mappába nem telepít
idegen = TMP / "idegen"
idegen.mkdir()
(idegen / "fontos.txt").write_text("x")
try:
    TP.telepit(idegen, ["geo"], cs, False, False, False, naplo=naplo.append)
    ell(False, "idegen nem üres mappa elutasítva")
except RuntimeError:
    ell(True, "idegen nem üres mappa elutasítva")
ell((idegen / "fontos.txt").exists(), "az idegen mappa érintetlen")

# ---- eltávolítás (adatmegőrzéssel), majd újratelepítés visszaveszi az adatokat
EL.eltavolit(cel, adatokkal=False, varj_pid=None)
ell(not cel.exists(), "eltávolítás: a programmappa törölve")
ell((EL.mentes_mappa() / "sablon" / "ceg.json").exists(), "eltávolítás: saját adatok a mentési mappában")
TP.telepit(cel, ["bemeres"], cs, False, False, False, naplo=naplo.append)
ell(json.loads((cel / "sablon" / "ceg.json").read_text(encoding="utf-8"))["ceg"] == "Próba Kft.", "újratelepítés: adatok visszavéve")
ell(not EL.mentes_mappa().exists(), "újratelepítés: a mentési mappa kiürítve")
EL.eltavolit(cel, adatokkal=True, varj_pid=None)
ell(not cel.exists() and not EL.mentes_mappa().exists() and not (TMP / "appdata" / "GeodeziaTervezes").exists(),
    "eltávolítás adatokkal: semmi nem marad")

# ---- csendes mód parancssorból
r = TP.main(["--csendes", "--cel", str(TMP / "cs"), "--modulok", "eing,pdf", "--nincs-parancsikon",
             "--nincs-regisztracio", "--csomag", str(cs)])
ell(r == 0 and M.betolt(TMP / "cs" / "modulok.json") == ["eing", "pdf"], "csendes telepítés")
import contextlib, io
with contextlib.redirect_stdout(io.StringIO()) as kimenet:
    r = TP.main(["--csendes", "--cel", str(TMP / "cs2"), "--modulok", "rossz", "--nincs-parancsikon",
                 "--nincs-regisztracio", "--csomag", str(cs)])
ell(r == 1 and "Ismeretlen modul" in kimenet.getvalue(), "csendes: hibás modulnév → 1, hibaüzenet")

# ---- a program: rejtett fülek, Beállítások-lap
os.environ["EZDXF_DISABLE_C_EXT"] = "1"
M.ment(["eing", "pdf"])
import bemeres_app as BA
app = BA.App()
app.update()
F = app.folap
lat = [F.lapok[n]["cim"] for n in F._menu_rend() if F.lathato(n)]
ell(lat == ["E-ING változás", "PDF-szerkesztő"], f"induláskor csak a választott modulok látszanak ({lat})")
ell(F.aktiv is None and F.kezdo.winfo_ismapped(), f"induláskor a kezdőlap látszik ({F.aktiv})")
lat = [F.lapok[n]["sor"] for n in F.latható_modulok()]
ell(len(F.menu.grid_slaves()) == 2 and all(s.winfo_ismapped() for s in lat), "a kezdőlapon két csempe")
F.select(8)
app.update()
ell(F.aktiv == 8 and F.modul.winfo_ismapped(), "csempéről a modul megnyílik")
F.select(0)
app.update()
ell(F.aktiv is None and F.kezdo.winfo_ismapped(), "rejtett modul nem nyitható: kezdőlap")
F.select(7)
ell(F.aktiv == 7, "Beállítások mindig elérhető")
b = app.beall
ell([b.nb.tab(t, "text") for t in b.nb.tabs()] == ["AI-kapcsolatok", "Modulok", "Cégadatok", "Sablonok", "Névjegy"], "Beállítások fülei")
b.mod_v["geo"].set(True)
b.modulok_alkalmaz(csendes=True)
app.update()
ell(F.lathato(1) and len(F.menu.grid_slaves()) == 3, "modul bekapcsolása azonnal megjelenik")
ell(M.betolt() == ["geo", "eing", "pdf"], "a bekapcsolás mentve")
sab = TMP / "sablon_proba"
b.sablon = sab
b.ceg_v["ceg"].set("Minta Kft.")
b.ceg_v["muszer"].set("GNSS X")
ell(b.ceg_ment() and json.loads((sab / "ceg.json").read_text(encoding="utf-8"))["muszer"] == "GNSS X", "cégadatok mentése")
app.destroy()

shutil.rmtree(TMP, ignore_errors=True)
print("HIBÁS LÉPÉSEK:", ", ".join(hibak) if hibak else "nincs")
