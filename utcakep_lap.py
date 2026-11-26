# -*- coding: utf-8 -*-
# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""„Utcakép” rész: az utcaszintű kép élőben követi a CAD-program nézetét (EOV-s rajz).
A CAD-programot egy PowerShell COM-figyelő olvassa (nézetközép, nézetméret, utolsó pont): a kompatibilis CAD-programok
COM-azonosítóit sorban kipróbálja (a felhasználó saját azonosítója elöl). COM nélkül, bármely programmal: vágólap-követés
(a kimásolt szövegben lévő EOV-koordinátára ugrik). Az EOV → WGS84 átszámítás a
geo_io-ból jön. Az utcakép a térképszolgáltató hivatalos, ingyenes beágyazási felületén (Embed API) jelenik meg: a
program egy saját, csak a gépről elérhető helyi weboldalt (127.0.0.1) szolgál ki, amely a programtól kérdezi le a
helyet, és a szolgáltató beágyazási iframe-jét állítja be – a szolgáltató weboldalát nem vezérli. A beágyazáshoz
API-kulcs kell (a felhasználó adja meg; titkosítva tárolva). Kulcs nélkül a szolgáltató hivatalos, kulcs nélküli
hivatkozásával a böngészőben nyílik meg (élő követés nélkül). Plusz: kézi ugrás koordinátára, térkép/műhold link, koordináta másolása, előzmények
(visszaugrás, CSV-mentés), szünet, mód, irány, minimális elmozdulás – mind a felületen."""
import csv, ctypes, datetime, http.server, json, math, os, queue, re, subprocess, threading, urllib.parse
from ctypes import wintypes
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import geo_io as IO
import tema as TM

Z = TM.SZ
NINCS_ABLAK = getattr(subprocess, "CREATE_NO_WINDOW", 0)
OLDAL_PORT = 47811              # a helyi oldal portja (állandó, hogy a kulcs hivatkozóra korlátozható legyen)
MAX_NEZET = 1500.0               # m – ennél jobban kizoomolt nézetnél nem követ
CIMSOR_DIP = 29                  # a böngésző alkalmazásablakának címsor-magassága (DIP) – beágyazáskor elrejtjük

# Külső programok és szolgáltatások működéshez szükséges technikai azonosítói (csak itt szerepelnek).
# A CAD-programok COM-azonosítói (ProgID), ebben a sorrendben próbálja a figyelő; ami nincs telepítve / nem fut, kimarad.
CAD_PROGIDOK = ("ZWCAD.Application", "AutoCAD.Application", "BricscadApp.AcadApplication", "GCAD.Application",
                "ICAD.Application")
TERKEP_ALAP = "https://www.google.com/maps"                        # a térképszolgáltató kulcs nélküli hivatkozásai
EMBED_URL = "https://www.google.com/maps/embed/v1/streetview"      # a szolgáltató utcakép-beágyazási címe (Embed API)
KULCS_KORNYEZETI = "BEMERES_UTCAKEP_KULCS"                         # környezeti változó a kulcshoz (nem kötelező)
KULCS_FAJLNEV = "utcakep_kulcs.bin"                                # a tárolt (titkosított) kulcs fájlneve
BONGESZO_EXE = (r"Google\Chrome\Application\chrome.exe",           # támogatott böngészők, a telepítési mappához képest
                r"Microsoft\Edge\Application\msedge.exe")
BONGESZO_ABLAKOSZTALY = "Chrome_WidgetWin"                        # a böngésző főablakának Windows-osztálynév-előtagja

_FIGYELO_SABLON = r"""
$ErrorActionPreference = 'SilentlyContinue'
$ic = [Globalization.CultureInfo]::InvariantCulture
$azonositok = @(__CAD_PROGIDOK__)
while ($true) {
  $z = $null
  foreach ($a in $azonositok) {
    try { $z = [Runtime.InteropServices.Marshal]::GetActiveObject($a) } catch { $z = $null }
    if ($z) { break }
  }
  if ($z) {
    try {
      $d = $z.ActiveDocument
      $c = $d.GetVariable('VIEWCTR'); $s = $d.GetVariable('VIEWSIZE'); $l = $d.GetVariable('LASTPOINT')
      [Console]::Out.WriteLine('OK|' + $c[0].ToString($ic) + '|' + $c[1].ToString($ic) + '|' + ([double]$s).ToString($ic) + '|' +
                               $l[0].ToString($ic) + '|' + $l[1].ToString($ic) + '|' + $d.Name)
    } catch { [Console]::Out.WriteLine('FOGLALT') }
  } else { [Console]::Out.WriteLine('NINCS') }
  [Console]::Out.Flush()
  Start-Sleep -Milliseconds 700
}
"""
_PROGID_MINTA = re.compile(r"^[A-Za-z][A-Za-z0-9_]*(\.[A-Za-z0-9_]+){1,3}$")


def progid_ervenyes(s):
    """Szabályos COM-azonosító-e (pl. „Program.Application”) – csak ilyen kerülhet a figyelő szkriptjébe."""
    return bool(_PROGID_MINTA.match((s or "").strip()))


def progid_lista(sajat=""):
    """A kipróbálandó COM-azonosítók sorrendben: a felhasználó saját azonosítója (ha szabályos) elöl, utána a beépítettek."""
    ki, latott = [], set()
    for a in ([sajat.strip()] if progid_ervenyes(sajat) else []) + list(CAD_PROGIDOK):
        if a.lower() not in latott:
            latott.add(a.lower())
            ki.append(a)
    return ki


def figyelo_ps(sajat=""):
    """A PowerShell COM-figyelő szkriptje: az első futó, elérhető CAD-programhoz kapcsolódik."""
    return _FIGYELO_SABLON.replace("__CAD_PROGIDOK__", ", ".join("'" + a + "'" for a in progid_lista(sajat)))


FIGYELO_PS = figyelo_ps()

# ------------------------------------------------------------------ vágólap-követés (bármely programmal)
EOV_Y_TART = (400000.0, 950000.0)    # EOV Y (keleti irány) tartománya
EOV_X_TART = (30000.0, 370000.0)     # EOV X (északi irány) tartománya
VAGOLAP_MS = 700                     # a vágólap lekérdezési gyakorisága
VAGOLAP_MAX = 4000                   # ennél hosszabb vágólap-szöveget nem vizsgál
# szám: pontos tizedesjellel, vagy magyar tizedesvesszővel (vessző után 1–4 jegy; több jegy esetén a vessző elválasztó)
_SZAM_MINTA = re.compile(r"(?<![\d.])\d+(?:\.\d+|,\d{1,4}(?!\d))?")


def _eov_par(a, b):
    return EOV_Y_TART[0] < a < EOV_Y_TART[1] and EOV_X_TART[0] < b < EOV_X_TART[1]


def koordinata_szovegbol(s):
    """Egy szövegből (pl. a CAD-program pont-azonosító parancsának kimenete, „X = 650123.45  Y = 237456.78”,
    „650123,45 237456,78”, „650123.45,237456.78”) az első EOV-koordinátapár. A sorrendet a nagyság dönti el
    (Y 400000–950000, X 30000–370000). Vissza: (Y, X) azaz (E, N), vagy None."""
    if not s or len(s) > VAGOLAP_MAX:
        return None
    szamok = []
    for m in _SZAM_MINTA.finditer(s):
        try:
            szamok.append(float(m.group().replace(",", ".")))
        except ValueError:
            pass
    for a, b in zip(szamok, szamok[1:]):
        if _eov_par(a, b):
            return a, b
        if _eov_par(b, a):
            return b, a
    return None


def eov_e(E, N):
    return 400000 < E < 950000 and 30000 < N < 400000


def sv_url(lat, lon, irany=0.0):
    return (f"{TERKEP_ALAP}/@?api=1&map_action=pano&viewpoint={lat:.7f},{lon:.7f}"
            f"&heading={irany % 360:.0f}&pitch=0&fov=90")


def terkep_url(lat, lon, muhold=False):
    """A szolgáltató hivatalos, kulcs nélküli hivatkozása: térkép vagy műholdkép a helyen."""
    if muhold:
        return f"{TERKEP_ALAP}/@?api=1&map_action=map&center={lat:.7f},{lon:.7f}&zoom=19&basemap=satellite"
    return f"{TERKEP_ALAP}/search/?api=1&query={lat:.7f},{lon:.7f}"


def embed_url(kulcs, lat, lon, irany=0.0):
    """A szolgáltató beágyazási felülete (Embed API), utcakép mód (hivatalos, díjmentes; API-kulcs kell)."""
    return (EMBED_URL + "?" +
            urllib.parse.urlencode({"key": kulcs, "location": f"{lat:.7f},{lon:.7f}", "heading": f"{irany % 360:.0f}",
                                    "pitch": "0", "fov": "90"}))


# ------------------------------------------------------------------ az utcakép API-kulcsa (titkosítva, DPAPI)
KULCS_FAJL = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "GeodeziaTervezes", KULCS_FAJLNEV)


def utcakep_kulcs():
    try:
        import ai_beallitas as AI
        with open(KULCS_FAJL, "rb") as g:
            return AI._dpapi(g.read(), False).decode("utf-8")
    except (OSError, UnicodeDecodeError, ImportError):
        return os.environ.get(KULCS_KORNYEZETI, "")


def utcakep_kulcs_ment(kulcs):
    import ai_beallitas as AI
    os.makedirs(os.path.dirname(KULCS_FAJL), exist_ok=True)
    with open(KULCS_FAJL, "wb") as g:
        g.write(AI._dpapi(kulcs.strip().encode("utf-8"), True))


def utcakep_kulcs_torol():
    try:
        os.remove(KULCS_FAJL)
    except FileNotFoundError:
        pass


# ------------------------------------------------------------------ a helyi oldal
OLDAL_HTML = """<!doctype html><html lang="hu"><head><meta charset="utf-8"><title>Utcakép</title>
<style>html,body{margin:0;height:100%;background:#111;color:#bbb;font:15px 'Segoe UI',sans-serif}
iframe{border:0;width:100%;height:100%;display:none}#u{position:absolute;inset:0;display:flex;align-items:center;
justify-content:center;text-align:center;padding:24px;line-height:1.5}</style></head><body>
<iframe id="f" allowfullscreen referrerpolicy="no-referrer-when-downgrade"></iframe><div id="u">Várakozás a helyre…</div>
<script>
let seq = -1;
async function nez() {
  try {
    const v = await (await fetch('/hely', {cache: 'no-store'})).json();
    if (v.seq !== seq) {
      seq = v.seq;
      const f = document.getElementById('f'), u = document.getElementById('u');
      if (v.src) { if (f.src !== v.src) f.src = v.src; f.style.display = 'block'; u.style.display = 'none'; }
      else { f.style.display = 'none'; u.style.display = 'flex'; u.textContent = v.uzenet || ''; }
      fetch('/allapot?seq=' + seq + '&src=' + encodeURIComponent(v.src || ''));
    }
  } catch (e) {}
  setTimeout(nez, 500);
}
nez();
</script></body></html>"""


class HelyiOldal:
    """Az utcakép-oldal kiszolgálója (csak 127.0.0.1): / – az oldal, /hely – az aktuális beágyazási cím,
    /allapot – az oldal visszajelzése (a tesztekhez)."""

    def __init__(self):
        self.adat = {"seq": 0, "src": "", "uzenet": "Indítsd a követést, vagy ugorj egy koordinátára."}
        self.visszajelzes = {}
        self.szerver = None

    def indit(self):
        if self.szerver:
            return self.url
        oldal = self

        class Kezelo(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _kuld(self, tipus, test):
                b = test.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", tipus + "; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(b)))
                self.end_headers()
                self.wfile.write(b)

            def do_GET(self):
                u = urllib.parse.urlparse(self.path)
                if u.path == "/hely":
                    self._kuld("application/json", json.dumps(oldal.adat))
                elif u.path == "/allapot":
                    q = urllib.parse.parse_qs(u.query)
                    oldal.visszajelzes = {"seq": int((q.get("seq") or ["-1"])[0]), "src": (q.get("src") or [""])[0]}
                    self._kuld("text/plain", "ok")
                else:
                    self._kuld("text/html", OLDAL_HTML)
        for port in (OLDAL_PORT, 0):
            try:
                self.szerver = http.server.ThreadingHTTPServer(("127.0.0.1", port), Kezelo)
                break
            except OSError:
                continue
        threading.Thread(target=self.szerver.serve_forever, daemon=True).start()
        return self.url

    @property
    def url(self):
        return f"http://127.0.0.1:{self.szerver.server_address[1]}/"

    def beallit(self, src="", uzenet=""):
        self.adat = {"seq": self.adat["seq"] + 1, "src": src, "uzenet": uzenet}

    def leallit(self):
        if self.szerver:
            self.szerver.shutdown()
            self.szerver.server_close()
            self.szerver = None


def bongeszo_exe():
    for v in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
        for r in BONGESZO_EXE:
            p = os.path.join(os.environ.get(v, ""), r)
            if os.environ.get(v) and os.path.isfile(p):
                return p
    return None


class Bongeszo:
    """Egy külön böngészős alkalmazásablak a helyi utcakép-oldallal (a szolgáltató oldalát nem vezérli)."""

    def __init__(self, profil):
        self.profil, self.proc = profil, None
        self.rejtett = True                 # beágyazáshoz a képernyőn kívül indul, onnan kerül az alkalmazásba

    def fut(self):
        return self.proc is not None and self.proc.poll() is None

    def indit(self, url):
        """Elindítja az ablakot a helyi oldallal (ha még nem fut). Vissza: van-e támogatott böngésző."""
        if self.fut():
            return True
        exe = bongeszo_exe()
        if not exe:
            return False
        os.makedirs(self.profil, exist_ok=True)
        self.proc = subprocess.Popen([exe, f"--user-data-dir={self.profil}", "--no-first-run", "--no-default-browser-check",
                                      "--window-size=1100,750",
                                      "--window-position=-32000,-32000" if self.rejtett else "--window-position=80,80",
                                      f"--app={url}"])
        return True

    def ablak(self):
        """A böngésző látható főablakának HWND-je (a saját folyamaté), vagy None."""
        if not self.fut():
            return None
        u = ctypes.windll.user32
        talalt = []
        cel_pid = self.proc.pid

        @ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)
        def bejar(h, _):
            pid = wintypes.DWORD()
            u.GetWindowThreadProcessId(h, ctypes.byref(pid))
            if pid.value == cel_pid and u.IsWindowVisible(h) and u.GetWindowTextLengthW(h) > 0:
                nev = ctypes.create_unicode_buffer(64)
                u.GetClassNameW(h, nev, 64)
                if nev.value.startswith(BONGESZO_ABLAKOSZTALY):
                    talalt.append(h)
            return True
        u.EnumWindows(bejar, 0)
        return talalt[0] if talalt else None

    def bezar(self):
        if self.fut():
            self.proc.terminate()


class UtcakepLap(ttk.Frame):
    def __init__(self, szulo, app=None, adatmappa=None):
        super().__init__(szulo, padding=(0, 0, 0, 12))
        self.app = app
        profil = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "GeodeziaTervezes", "utcakep_profil")
        self.bong = Bongeszo(profil)
        self.oldal = HelyiOldal()
        self.figyelo = None
        self.sor = queue.Queue()
        self.kovet = False
        self.utolso = None                  # (E, N) az utoljára megnyitott hely
        self.irany = 0.0
        self.akt = None                     # (E, N, lat, lon) az utolsó olvasott hely
        self.elozmeny = []
        self.hwnd = None                    # a beágyazott böngészőablak
        self.fut_forras = None              # a futó követés forrása: "cad", "vagolap" vagy None
        self._vagolap_utolso = None         # a vágólap legutóbb látott szövege (csak változásra reagál)
        self._vagolap_id = None
        beall = self._beall()
        self.forras = tk.StringVar(value=beall.get("forras") if beall.get("forras") in ("cad", "vagolap") else "cad")
        self.progid_v = tk.StringVar(value=beall.get("progid", "") if progid_ervenyes(beall.get("progid", "")) else "")
        self._felulet()
        self.after(300, self._olvas)

    # ------------------------------------------------------------------ felület
    def _felulet(self):
        pw = ttk.Panedwindow(self, orient="horizontal")
        pw.pack(fill="both", expand=True)
        bal, jobb = ttk.Frame(pw), ttk.Frame(pw)
        pw.add(bal, weight=0)
        pw.add(jobb, weight=1)

        k = ttk.LabelFrame(bal, text="Élő követés", padding=12, style="Card.TLabelframe")
        k.pack(fill="x")
        gs = ttk.Frame(k, style="Card.TFrame")
        gs.pack(fill="x")
        self.g_ind = ttk.Button(gs, text="Követés indítása", style="Accent.TButton", command=self.inditas)
        self.g_ind.pack(side="left")
        self.g_szunet = ttk.Button(gs, text="Szünet", command=self.szunet, state="disabled")
        self.g_szunet.pack(side="left", padx=6)
        ttk.Button(gs, text="Leállítás", command=self.leallit).pack(side="left")
        fk = ttk.Frame(k, style="Card.TFrame")
        fk.pack(fill="x", pady=(10, 0))
        ttk.Label(fk, text="Követés forrása:", style="CardMuted.TLabel").pack(anchor="w")
        ttk.Radiobutton(fk, text="CAD-program (automatikus)", variable=self.forras, value="cad",
                        command=self._forras_valt).pack(anchor="w")
        ttk.Radiobutton(fk, text="Vágólap (bármely program)", variable=self.forras, value="vagolap",
                        command=self._forras_valt).pack(anchor="w")
        bk = ttk.Frame(k, style="Card.TFrame")
        bk.pack(fill="x", pady=(10, 0))
        self.mod = tk.StringVar(value="kozep")
        ttk.Radiobutton(bk, text="nézet közepe", variable=self.mod, value="kozep").grid(row=0, column=0, sticky="w")
        ttk.Radiobutton(bk, text="utolsó kattintott pont", variable=self.mod, value="pont").grid(row=0, column=1, sticky="w",
                                                                                               padx=(10, 0))
        ttk.Label(bk, text="Min. elmozdulás [m]").grid(row=1, column=0, sticky="w", pady=(8, 0))
        self.min_tav = tk.DoubleVar(value=8.0)
        ttk.Spinbox(bk, from_=1, to=200, increment=1, textvariable=self.min_tav, width=6).grid(row=1, column=1, sticky="w",
                                                                                               padx=(10, 0), pady=(8, 0))
        self.fordit = tk.BooleanVar(value=False)
        ttk.Checkbutton(bk, text="nézési irány megfordítása", variable=self.fordit,
                        command=lambda: self._frissit(kenyszer=True)).grid(row=2, column=0, columnspan=2, sticky="w",
                                                                          pady=(6, 0))
        self.kulon = tk.BooleanVar(value=False)
        ttk.Checkbutton(bk, text="külön ablakban (nem az alkalmazásban)", variable=self.kulon,
                        command=self._kulon_valt).grid(row=3, column=0, columnspan=2, sticky="w")
        self.allapot = ttk.Label(k, text="A követés áll. Előtte nyiss meg egy EOV-s rajzot a CAD-programban, "
                                         "vagy válaszd a vágólap-követést.",
                                 style="CardMuted.TLabel", wraplength=330)
        self.allapot.pack(fill="x", pady=(10, 0))

        k = ttk.LabelFrame(bal, text="Aktuális hely", padding=12, style="Card.TLabelframe")
        k.pack(fill="x", pady=(12, 0))
        self.hely = {}
        for i, (kulcs, cim) in enumerate((("rajz", "Rajz"), ("eov", "EOV Y, X"), ("wgs", "WGS84"), ("irany", "Irány"))):
            ttk.Label(k, text=cim, style="CardMuted.TLabel").grid(row=i, column=0, sticky="w", pady=2)
            self.hely[kulcs] = ttk.Label(k, text="–")
            self.hely[kulcs].grid(row=i, column=1, sticky="w", padx=(10, 0), pady=2)
        gs = ttk.Frame(k, style="Card.TFrame")
        gs.grid(row=4, column=0, columnspan=2, sticky="w", pady=(8, 0))
        for i, (t, fn) in enumerate((("Térkép", lambda: self._link(False)), ("Műhold", lambda: self._link(True)),
                                     ("EOV másolása", lambda: self._masol("eov")), ("WGS84 másolása", lambda: self._masol("wgs")))):
            ttk.Button(gs, text=t, command=fn, padding=(8, 4)).grid(row=i // 2, column=i % 2, sticky="we", padx=(0, 6), pady=2)

        nb = ttk.Notebook(bal)
        nb.pack(fill="both", expand=True, pady=(12, 0))
        f = ttk.Frame(nb, padding=10, style="Card.TFrame")
        nb.add(f, text="Ugrás koordinátára")
        ttk.Label(f, text="EOV „Y X” vagy WGS84 „szélesség, hosszúság”", style="CardMuted.TLabel").pack(anchor="w")
        self.kezi = tk.StringVar()
        e = ttk.Entry(f, textvariable=self.kezi)
        e.pack(fill="x", pady=(6, 0))
        e.bind("<Return>", lambda ev: self.ugras())
        sor = ttk.Frame(f, style="Card.TFrame")
        sor.pack(fill="x", pady=(8, 0))
        ttk.Label(sor, text="Irány [°]").pack(side="left")
        self.kezi_irany = tk.DoubleVar(value=0.0)
        ttk.Spinbox(sor, from_=0, to=359, increment=15, textvariable=self.kezi_irany, width=5, wrap=True).pack(side="left",
                                                                                                            padx=6)
        ttk.Button(sor, text="Utcakép", style="Accent.TButton", command=self.ugras).pack(side="left")
        ttk.Button(sor, text="Térkép", command=lambda: self.ugras(terkep=True)).pack(side="left", padx=6)
        ttk.Label(f, text="F5 frissítés · F6 szünet / folytatás", style="CardMuted.TLabel").pack(anchor="w", pady=(10, 0))
        ttk.Button(f, text="Utcakép a böngészőben", command=self.bongeszoben).pack(anchor="w", pady=(8, 0))

        f = ttk.Frame(nb, padding=10, style="Card.TFrame")
        nb.add(f, text="Előzmények")
        osz = ("ido", "E", "N", "irany")
        tf = ttk.Frame(f, style="Card.TFrame")
        tf.pack(fill="both", expand=True)
        self.tabla = ttk.Treeview(tf, columns=osz, show="headings", height=6)
        for c, cim, w, a in (("ido", "Idő", 64, "w"), ("E", "EOV Y", 88, "e"), ("N", "EOV X", 88, "e"), ("irany", "Irány", 46, "e")):
            self.tabla.heading(c, text=cim)
            self.tabla.column(c, width=w, minwidth=40, anchor=a)
        sb = ttk.Scrollbar(tf, command=self.tabla.yview)
        self.tabla.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.tabla.pack(fill="both", expand=True)
        self.tabla.bind("<Double-1>", lambda e: self._vissza())
        gs = ttk.Frame(f, style="Card.TFrame")
        gs.pack(fill="x", pady=(8, 0))
        ttk.Button(gs, text="Ugrás", command=self._vissza, padding=(8, 4)).pack(side="left")
        ttk.Button(gs, text="CSV…", command=self._csv, padding=(8, 4)).pack(side="left", padx=6)
        ttk.Button(gs, text="Törlés", command=self._torol, padding=(8, 4)).pack(side="left")

        f = ttk.Frame(nb, padding=10, style="Card.TFrame")
        nb.add(f, text="API-kulcs")
        ttk.Label(f, text="Az élő utcakép a térképszolgáltató hivatalos beágyazási felületét (Embed API) használja: "
                          "díjmentes és korlátlan, de API-kulcs kell hozzá. Kulcs nélkül az „Utcakép a böngészőben” gomb működik "
                          "(élő követés nélkül).", style="CardMuted.TLabel", wraplength=330, justify="left").pack(anchor="w")
        self.gkulcs_v = tk.StringVar()
        sor = ttk.Frame(f, style="Card.TFrame")
        sor.pack(fill="x", pady=(8, 0))
        self.gkulcs_e = ttk.Entry(sor, textvariable=self.gkulcs_v, show="•")
        self.gkulcs_e.pack(side="left", fill="x", expand=True)
        ttk.Button(sor, text="Mentés", style="Accent.TButton", command=self._gkulcs_ment, padding=(8, 4)).pack(side="left",
                                                                                                         padx=(6, 0))
        ttk.Button(sor, text="Törlés", command=self._gkulcs_torol, padding=(8, 4)).pack(side="left", padx=(6, 0))
        self.gkulcs_info = ttk.Label(f, style="CardMuted.TLabel", wraplength=330, justify="left")
        self.gkulcs_info.pack(anchor="w", pady=(6, 0))
        ttk.Label(f, text="Kulcs létrehozása: a térképszolgáltató fejlesztői konzolján hozz létre API-kulcsot az "
                          "utcakép-beágyazáshoz (engedélyezd hozzá a beágyazási felületet), és korlátozd a "
                          f"http://127.0.0.1:{OLDAL_PORT}/* címre. A szolgáltató a kulcshoz számlázási fiókot kérhet, "
                          "a beágyazás használata a díjszabás szerint mégis díjmentes. A kulcs titkosítva (Windows DPAPI) "
                          "tárolódik.",
                  style="CardMuted.TLabel", wraplength=330, justify="left").pack(anchor="w", pady=(8, 0))
        self._gkulcs_allapot()

        f = ttk.Frame(nb, padding=10, style="Card.TFrame")
        nb.add(f, text="CAD-kapcsolat")
        ttk.Label(f, text="CAD-program forrásnál a követés magától kapcsolódik a futó, COM-felülettel rendelkező "
                          "CAD-programhoz (az elterjedt, egymással kompatibilis programokat sorban kipróbálja).",
                  style="CardMuted.TLabel", wraplength=330, justify="left").pack(anchor="w")
        ttk.Label(f, text="Saját COM-azonosító (nem kötelező)").pack(anchor="w", pady=(10, 0))
        sor = ttk.Frame(f, style="Card.TFrame")
        sor.pack(fill="x", pady=(4, 0))
        e = ttk.Entry(sor, textvariable=self.progid_v)
        e.pack(side="left", fill="x", expand=True)
        e.bind("<Return>", lambda ev: self._progid_ment())
        ttk.Button(sor, text="Mentés", style="Accent.TButton", command=self._progid_ment, padding=(8, 4)).pack(
            side="left", padx=(6, 0))
        ttk.Label(f, text="Ha a CAD-programod nem kapcsolódik magától, de van COM-felülete, írd ide a COM-azonosítóját "
                          "(alakja: „Program.Application”) – a követés ezt próbálja elsőként.\n\n"
                          "Bármely más programmal: válaszd a „Vágólap” forrást, és másold ki a koordinátát (pl. a "
                          "CAD-program pont-azonosító parancsának kimenetét, vagy bármilyen „Y X” / „X = …  Y = …” "
                          "szöveget) – az utcakép magától odaugrik.",
                  style="CardMuted.TLabel", wraplength=330, justify="left").pack(anchor="w", pady=(8, 0))

        k = ttk.LabelFrame(jobb, text="Utcakép", padding=6, style="Card.TLabelframe")
        k.pack(fill="both", expand=True, padx=(12, 0))
        self.nezo = tk.Frame(k, bg="#000000", highlightthickness=0)
        self.nezo.pack(fill="both", expand=True)
        self.nezo_szoveg = tk.Label(self.nezo, bg="#000000", fg="#9e9e9e", font=TM.BETU["alap"], justify="center",
                                    text="Indítsd a követést (a CAD-programban EOV-s rajzzal),\nvagy ugorj egy koordinátára.\n\n"
                                         "Az utcakép itt, az alkalmazáson belül jelenik meg.")
        self.nezo_szoveg.place(relx=0.5, rely=0.5, anchor="center")
        self.nezo.bind("<Configure>", lambda e: self._illeszt())
        self.bind_all("<F5>", lambda e: self._ha_lathato(lambda: self._frissit(kenyszer=True)))
        self.bind_all("<F6>", lambda e: self._ha_lathato(self.szunet))
        self.bind("<Map>", lambda e: self._lathatosag(True))
        self.bind("<Unmap>", lambda e: self._lathatosag(False))

    # ------------------------------------------------------------------ beágyazás
    def _beagyaz(self, proba=0):
        """A saját böngészőablak beillesztése az utcakép-keretbe (fejléc és keret nélkül)."""
        if self.kulon.get() or not self.bong.fut():
            return
        h = self.bong.ablak()
        if not h:
            if proba < 60:
                self.after(250, lambda: self._beagyaz(proba + 1))
            return
        if h == self.hwnd:
            return
        u = ctypes.windll.user32
        try:                                # a beágyazás után a gyerekablak a szülő DPI-jét mutatná – előtte olvassuk
            self._dpi = (u.GetDpiForWindow(h), u.GetDpiForWindow(self.nezo.winfo_id()))
        except (AttributeError, OSError):
            self._dpi = (96, 96)
        GWL_STYLE = -16
        stilus = u.GetWindowLongW(h, GWL_STYLE)
        stilus = (stilus & ~(0x00C00000 | 0x00040000 | 0x80000000 | 0x00020000 | 0x00010000)) | 0x40000000
        u.SetWindowLongW(h, GWL_STYLE, stilus)
        u.SetParent(h, self.nezo.winfo_id())
        self.hwnd = h
        self._logikai = (self.nezo.winfo_width(), self.nezo.winfo_height())
        u.MoveWindow(h, 0, 0, *self._logikai, True)
        self.nezo_szoveg.place_forget()
        self._illeszt()
        u.ShowWindow(h, 5)
        for ms in (200, 500, 1000, 2000, 3500):   # mérés alapján, visszacsatolással igazítjuk
            self.after(ms, self._illeszt)

    def _illeszt(self):
        """A beágyazott ablak méretre igazítása FIZIKAI képpontokban (a Tk-ablak DPI-virtualizált, a böngésző nem;
        a hívás idejére a szál DPI-tudatos, így a két ablak ugyanabban a koordinátarendszerben mérhető)."""
        if not self.hwnd:
            return
        u = ctypes.windll.user32
        keret, gyerek = self._fizikai(self.nezo.winfo_id(), False), self._fizikai(self.hwnd, True)
        lw, lh = getattr(self, "_logikai", (self.nezo.winfo_width(), self.nezo.winfo_height()))
        if keret and gyerek and lw > 0 and lh > 0:
            fx = (gyerek[2] - gyerek[0]) / lw          # fizikai / logikai arány – a mért valóság szerint
            fy = (gyerek[3] - gyerek[1]) / lh
            fx = fx if 0.3 < fx < 4 else 1.0
            fy = fy if 0.3 < fy < 4 else 1.0
        else:
            fx = fy = 1.0
        if keret:
            kw, kh = keret[2] - keret[0], keret[3] - keret[1]
        else:
            kw, kh = self.nezo.winfo_width(), self.nezo.winfo_height()
        nagyitas = kw / max(self.nezo.winfo_width(), 1)   # a képernyő tényleges nagyítása (pl. 125% → 1,25)
        cim_f = CIMSOR_DIP * TM.SKALA * (nagyitas if 0.5 < nagyitas < 4 else 1.0)   # a böngésző címsora (fizikai px) a keret fölé
        uw, uh, cim = max(int(round(kw / fx)), 50), max(int(round((kh + cim_f) / fy)), 50), int(round(cim_f / fy))
        self._logikai = (uw, uh)
        u.MoveWindow(self.hwnd, 0, -cim, uw, uh, True)

    @staticmethod
    def _fizikai(hwnd, dwm):
        """Az ablak fizikai képernyő-téglalapja (DPI-tudatos szálkörnyezetben mérve), vagy None."""
        u = ctypes.windll.user32
        regi = None
        try:
            u.SetThreadDpiAwarenessContext.restype = ctypes.c_void_p
            regi = u.SetThreadDpiAwarenessContext(ctypes.c_void_p(-4))      # PER_MONITOR_AWARE_V2
        except (AttributeError, OSError):
            pass
        try:
            r = wintypes.RECT()
            if dwm:
                if ctypes.windll.dwmapi.DwmGetWindowAttribute(hwnd, 9, ctypes.byref(r), ctypes.sizeof(r)) != 0:
                    u.GetWindowRect(hwnd, ctypes.byref(r))
            else:
                u.GetWindowRect(hwnd, ctypes.byref(r))
            return (r.left, r.top, r.right, r.bottom) if r.right > r.left else None
        except OSError:
            return None
        finally:
            if regi:
                u.SetThreadDpiAwarenessContext(ctypes.c_void_p(regi))

    def _lathatosag(self, lathato):
        if self.hwnd:                       # a beágyazott ablak ne lógjon át más fülekre
            ctypes.windll.user32.ShowWindow(self.hwnd, 5 if lathato else 0)
            if lathato:
                self._illeszt()

    def _kulon_valt(self):
        self.bong.bezar()
        self.hwnd = None
        self.bong.rejtett = not self.kulon.get()
        self.nezo_szoveg.place(relx=0.5, rely=0.5, anchor="center")
        if self.akt:
            self._frissit(kenyszer=True)

    def _nyit(self, lat, lon, irany):
        """Az utcakép az adott helyen: a helyi oldal (Embed API) frissítése; az ablak indítása és beágyazása."""
        kulcs = utcakep_kulcs()
        if kulcs:
            self.oldal.beallit(embed_url(kulcs, lat, lon, irany))
        else:
            self.oldal.beallit("", "Az élő utcaképhez API-kulcs kell (a bal oldali „API-kulcs” lapon).\n"
                                   "Kulcs nélkül: „Utcakép a böngészőben”.")
        url = self.oldal.indit()
        uj = not self.bong.fut()
        if not self.bong.indit(url):
            return False
        if (uj or not self.hwnd) and not self.kulon.get():
            self.hwnd = None
            self._beagyaz()
        return True

    def bongeszoben(self):
        """Az utcakép a szolgáltató hivatalos hivatkozásával, a böngészőben (kulcs nélkül is)."""
        if not self.akt:
            messagebox.showinfo("Utcakép", "Előbb legyen egy hely: indítsd a követést, vagy ugorj egy koordinátára.",
                                parent=self)
            return
        self._megnyit(sv_url(self.akt[2], self.akt[3], (self.irany + (180 if self.fordit.get() else 0)) % 360))

    def _gkulcs_allapot(self):
        forras = ("titkosítva tárolva" if os.path.isfile(KULCS_FAJL) else
                  "környezeti változóból" if os.environ.get(KULCS_KORNYEZETI) else "nincs megadva")
        self.gkulcs_info.config(text=f"Kulcs: {forras}.", style="Ok.TLabel" if forras != "nincs megadva" else "CardMuted.TLabel")

    def _gkulcs_ment(self):
        k = self.gkulcs_v.get().strip()
        if not k:
            messagebox.showinfo("API-kulcs", "Írd be az API-kulcsot.", parent=self)
            return
        try:
            utcakep_kulcs_ment(k)
        except OSError as e:
            messagebox.showwarning("API-kulcs", str(e), parent=self)
            return
        self.gkulcs_v.set("")
        self._gkulcs_allapot()
        if self.akt:
            self._frissit(kenyszer=True)

    def _gkulcs_torol(self):
        if os.path.isfile(KULCS_FAJL) and messagebox.askyesno("API-kulcs", "Törlöm a tárolt API-kulcsot?", parent=self):
            utcakep_kulcs_torol()
        self._gkulcs_allapot()

    def _ha_lathato(self, fn):
        if self.winfo_ismapped():
            fn()

    # ------------------------------------------------------------------ figyelő
    def _figyelo_indit(self):
        if self.figyelo and self.figyelo.poll() is None:
            return
        self.figyelo = subprocess.Popen(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command",
                                         figyelo_ps(self.progid_v.get())],
                                        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL,
                                        creationflags=NINCS_ABLAK)

        def olvaso(p):
            for sor in p.stdout:
                self.sor.put(sor.decode("utf-8", "replace").strip())
        threading.Thread(target=olvaso, args=(self.figyelo,), daemon=True).start()

    def _figyelo_le(self):
        if self.figyelo and self.figyelo.poll() is None:
            self.figyelo.terminate()
        self.figyelo = None

    def _olvas(self):
        sor = None
        try:
            while True:
                sor = self.sor.get_nowait()
        except queue.Empty:
            pass
        if sor:
            self._feldolgoz(sor)
        if self.winfo_exists():
            self.after(250, self._olvas)

    def _feldolgoz(self, sor):
        if self.fut_forras != "cad":            # a forrásváltás előtti, késve érkező sorok
            return
        if sor == "NINCS":
            self._allapot("Nem találok futó, COM-felülettel elérhető CAD-programot – nyiss meg benne egy EOV-s rajzot, "
                          "vagy válts vágólap-követésre (az bármely programmal működik).", "Figy")
            return
        if sor == "FOGLALT":
            self._allapot("A CAD-program foglalt (fut egy parancs, vagy nyitva van egy párbeszédablak) – várok.", "Figy")
            return
        if not sor.startswith("OK|"):
            return
        try:
            _, cx, cy, meret, lx, ly, rajz = sor.split("|", 6)
            cx, cy, meret, lx, ly = map(float, (cx, cy, meret, lx, ly))
        except ValueError:
            return
        E, N = (cx, cy) if self.mod.get() == "kozep" else (lx, ly)
        self.hely["rajz"].config(text=rajz)
        if not eov_e(E, N):
            self._allapot("A rajz nem EOV-s (vagy a pont a rajz szélén kívül esik) – nem követ.", "Figy")
            return
        if self.mod.get() == "kozep" and meret > MAX_NEZET:
            self._allapot(f"A nézet túl kizoomolt ({meret:.0f} m > {MAX_NEZET:.0f} m) – nagyíts rá a követéshez.", "Figy")
            return
        self._hely_mutat(E, N, rajz)
        if self.kovet:
            self._frissit()

    def _hely_mutat(self, E, N, rajz=None):
        lat, lon, _ = IO.eov_wgs84(E, N)
        self.akt = (E, N, lat, lon, rajz or self.hely["rajz"].cget("text"))
        self.hely["eov"].config(text=f"{E:.2f}, {N:.2f}")
        self.hely["wgs"].config(text=f"{lat:.6f}, {lon:.6f}")

    def _frissit(self, kenyszer=False):
        if not self.akt:
            return
        E, N, lat, lon, rajz = self.akt
        if self.utolso and not kenyszer:
            d = math.hypot(E - self.utolso[0], N - self.utolso[1])
            if d < max(0.5, float(self.min_tav.get() or 8)):
                return
            self.irany = math.degrees(math.atan2(E - self.utolso[0], N - self.utolso[1])) % 360
        irany = (self.irany + (180 if self.fordit.get() else 0)) % 360
        self.utolso = (E, N)
        self.hely["irany"].config(text=f"{irany:.0f}°  ({self._egtaj(irany)})")
        ok = self._nyit(lat, lon, irany)
        if not ok:
            self._allapot("Nem találok támogatott böngészőt a beágyazott utcaképhez – az „Utcakép a "
                          "böngészőben” gomb működik.", "Hiba")
            return
        self._elozmeny(E, N, irany, rajz)
        if self.kovet and self.fut_forras == "vagolap":
            mit = f"vágólap – ugrás ide: {E:.2f}, {N:.2f}"
        else:
            mit = "nézet közepe" if self.mod.get() == "kozep" else "utolsó kattintott pont"
        self._allapot("Követés: " + mit
                      if self.kovet else "Szünet – az utcakép a legutóbbi helyen áll.", "Ok" if self.kovet else "")

    @staticmethod
    def _egtaj(a):
        return ("É", "ÉK", "K", "DK", "D", "DNy", "Ny", "ÉNy")[int((a + 22.5) % 360 // 45)]

    def _allapot(self, szoveg, fajta=""):
        self.allapot.config(text=szoveg, style={"Ok": "Ok.TLabel", "Hiba": "Hiba.TLabel", "Figy": "Figy.TLabel"}.get(fajta,
                                                                                                                 "CardMuted.TLabel"))

    # ------------------------------------------------------------------ forrás, beállítások, vágólap
    def _beall(self):
        app = self.app
        if app is not None and isinstance(getattr(app, "allapot", None), dict):
            b = app.allapot.get("utcakep")
            return b if isinstance(b, dict) else {}
        return {}

    def _beall_ment(self):
        app = self.app
        if app is None or not isinstance(getattr(app, "allapot", None), dict):
            return
        uj = {"forras": self.forras.get(), "progid": self.progid_v.get().strip()}
        if app.allapot.get("utcakep") != uj:
            app.allapot["utcakep"] = uj
            if hasattr(app, "_ment"):
                app._ment()

    def _progid_ment(self):
        a = self.progid_v.get().strip()
        if a and not progid_ervenyes(a):
            messagebox.showwarning("COM-azonosító", "A COM-azonosító alakja: „Program.Application” (betűk, számok, "
                                                    "aláhúzás, pontokkal tagolva).", parent=self)
            return
        self.progid_v.set(a)
        self._beall_ment()
        if self.fut_forras == "cad":            # a futó figyelő az új azonosítóval indul újra
            self._figyelo_le()
            self._figyelo_indit()
        self._allapot("COM-azonosító mentve." if a else "Saját COM-azonosító törölve – a beépített lista érvényes.", "Ok")

    def _forras_valt(self):
        self._beall_ment()
        if self.fut_forras and self.fut_forras != self.forras.get():
            kovet = self.kovet
            self.inditas()
            if not kovet:
                self.szunet()

    def _forras_le(self):
        self._figyelo_le()
        if self._vagolap_id:
            try:
                self.after_cancel(self._vagolap_id)
            except tk.TclError:
                pass
            self._vagolap_id = None
        self.fut_forras = None

    def _vagolap_figyel(self):
        """A vágólap lekérdezése ~0,7 s-onként; csak a változásra reagál."""
        self._vagolap_id = None
        if self.fut_forras != "vagolap" or not self.winfo_exists():
            return
        try:
            szoveg = self.clipboard_get()
        except tk.TclError:                     # üres, vagy nem szöveg van rajta
            szoveg = None
        if szoveg is not None and szoveg != self._vagolap_utolso:
            self._vagolap_utolso = szoveg
            self._vagolap_uj(szoveg)
        self._vagolap_id = self.after(VAGOLAP_MS, self._vagolap_figyel)

    def _vagolap_uj(self, szoveg):
        k = koordinata_szovegbol(szoveg)
        if not k:
            return
        E, N = k
        self.hely["rajz"].config(text="vágólap")
        self._hely_mutat(E, N, "vágólap")
        if not self.kovet:
            self._allapot(f"Szünet – a vágólapon új hely van: {E:.2f}, {N:.2f}.")
            return
        if self.utolso and math.hypot(E - self.utolso[0], N - self.utolso[1]) >= 0.5:
            self.irany = math.degrees(math.atan2(E - self.utolso[0], N - self.utolso[1])) % 360
        self._frissit(kenyszer=True)

    # ------------------------------------------------------------------ gombok
    def inditas(self):
        self.kovet = True
        self.utolso = None
        self._forras_le()
        self.fut_forras = self.forras.get()
        if self.fut_forras == "vagolap":
            self._vagolap_utolso = None
            self._vagolap_figyel()
            self._allapot("Vágólap-követés: másolj ki egy EOV-koordinátát bármely programból (pl. a CAD-program "
                          "pont-azonosító parancsával) – az utcakép odaugrik.", "Ok")
        else:
            self._figyelo_indit()
            self._allapot("Kapcsolódás a CAD-programhoz…")
        self.g_szunet.state(["!disabled"])
        self.g_szunet.config(text="Szünet")

    def szunet(self):
        if not self.fut_forras:
            return
        self.kovet = not self.kovet
        self.g_szunet.config(text="Szünet" if self.kovet else "Folytatás")
        if self.kovet:
            self.utolso = None
        self._allapot("Követés folytatva." if self.kovet else "Szünet – az utcakép a legutóbbi helyen áll.",
                      "Ok" if self.kovet else "")

    def leallit(self):
        self.kovet = False
        self._forras_le()
        self.bong.bezar()
        self.hwnd = None
        self.nezo_szoveg.place(relx=0.5, rely=0.5, anchor="center")
        self.g_szunet.state(["disabled"])
        self._allapot("A követés áll.")

    def ugras(self, terkep=False):
        t = self.kezi.get().replace(";", " ").replace(",", " ").split()
        try:
            a, b = float(t[0]), float(t[1])
        except (ValueError, IndexError):
            messagebox.showwarning("Ugrás", "Két számot adj meg: EOV „Y X” vagy WGS84 „szélesség, hosszúság”.", parent=self)
            return
        if eov_e(a, b):
            self._hely_mutat(a, b, "kézi")
            E, N = a, b
        elif eov_e(b, a):
            self._hely_mutat(b, a, "kézi")
            E, N = b, a
        elif 45 < a < 49 and 16 < b < 23:
            self.akt = (None, None, a, b, "kézi")
            self.hely["eov"].config(text="–")
            self.hely["wgs"].config(text=f"{a:.6f}, {b:.6f}")
            E = N = None
        else:
            messagebox.showwarning("Ugrás", "A koordináta nem esik Magyarország területére (EOV vagy WGS84).", parent=self)
            return
        lat, lon = self.akt[2], self.akt[3]
        if terkep:
            self._megnyit(terkep_url(lat, lon))
            return
        irany = float(self.kezi_irany.get() or 0)
        self.irany = irany
        self.hely["irany"].config(text=f"{irany:.0f}°  ({self._egtaj(irany)})")
        if not self._nyit(lat, lon, irany):
            self._megnyit(sv_url(lat, lon, irany))
        if E is not None:
            self.utolso = (E, N)
            self._elozmeny(E, N, irany, "kézi")

    def _megnyit(self, url):
        import webbrowser
        webbrowser.open(url)

    def _link(self, muhold):
        if self.akt:
            self._megnyit(terkep_url(self.akt[2], self.akt[3], muhold))

    def _masol(self, mit):
        if not self.akt:
            return
        szoveg = self.hely[mit].cget("text")
        self.clipboard_clear()
        self.clipboard_append(szoveg)
        self._vagolap_utolso = szoveg          # a saját másolás ne indítson ugrást
        self._allapot(f"Vágólapra másolva: {szoveg}", "Ok")

    def _elozmeny(self, E, N, irany, rajz):
        if self.elozmeny and math.hypot(self.elozmeny[-1][1] - E, self.elozmeny[-1][2] - N) < 0.5:
            return
        ido = datetime.datetime.now().strftime("%H:%M:%S")
        self.elozmeny.append((ido, E, N, irany, rajz))
        self.tabla.insert("", 0, iid=str(len(self.elozmeny) - 1), values=(ido, f"{E:.2f}", f"{N:.2f}", f"{irany:.0f}°"))
        if len(self.elozmeny) > 500:
            self.tabla.delete(str(len(self.elozmeny) - 501))

    def _vissza(self):
        s = self.tabla.selection()
        if not s:
            return
        ido, E, N, irany, rajz = self.elozmeny[int(s[0])]
        self.kovet = False
        self.g_szunet.config(text="Folytatás")
        self._hely_mutat(E, N, rajz)
        self.irany = irany
        self.hely["irany"].config(text=f"{irany:.0f}°  ({self._egtaj(irany)})")
        lat, lon = self.akt[2], self.akt[3]
        if not self._nyit(lat, lon, irany):
            self._megnyit(sv_url(lat, lon, irany))
        self._allapot("Visszaugrás az előzményből – a követés szünetel.")

    def _csv(self):
        if not self.elozmeny:
            return
        f = filedialog.asksaveasfilename(parent=self, defaultextension=".csv", filetypes=[("CSV", "*.csv")],
                                         initialfile="utcakep_elozmenyek.csv")
        if not f:
            return
        with open(f, "w", newline="", encoding="utf-8-sig") as g:
            w = csv.writer(g, delimiter=";")
            w.writerow(["Idő", "EOV Y", "EOV X", "Szélesség", "Hosszúság", "Irány", "Rajz", "Utcakép"])
            for ido, E, N, irany, rajz in self.elozmeny:
                lat, lon, _ = IO.eov_wgs84(E, N)
                w.writerow([ido, f"{E:.2f}", f"{N:.2f}", f"{lat:.7f}", f"{lon:.7f}", f"{irany:.0f}", rajz, sv_url(lat, lon, irany)])
        self._allapot(f"Mentve: {f}", "Ok")

    def _torol(self):
        self.elozmeny.clear()
        self.tabla.delete(*self.tabla.get_children())

    def destroy(self):
        self._forras_le()
        self.bong.bezar()
        self.oldal.leallit()
        super().destroy()
