# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Saját sablonok (Word-mezőjelölés AI nélkül, rajzsablon feltöltése), semleges alapsablonok; E-ING: aranykorona,
munkaterület (változásvezetési mód), új határok és ortogonális méretezés."""
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import os, re, shutil, sys, tempfile, time, zipfile
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, PROJ)
os.environ.setdefault("EZDXF_DISABLE_C_EXT", "1")
from tkinter import messagebox
messagebox.askyesno = lambda *a, **k: True
messagebox.showinfo = messagebox.showwarning = messagebox.showerror = lambda *a, **k: None
import sablonok as SB

hibak = []


def ell(felt, szoveg):
    print(("ok   " if felt else "HIBA ") + szoveg)
    if not felt:
        hibak.append(szoveg)


TMP = Path(tempfile.mkdtemp(prefix="t_sablon_"))
# ---- alapsablonok
alap = TMP / "alap"
SB.alapsablonok_keszit(alap)
ell(all((alap / SB.fajlnev(n)).exists() for n in SB.DOCX + [SB.DXF]), "alapsablonok elkészültek")
szoveg = " ".join(SB.docx_bekezdesek(alap / "Műszaki_leírás.docx"))
ell("{{muszer_gyariszam}}" in szoveg and "{{igazolvany}}" in szoveg and not re.search(r"\d{5}", szoveg),
    "az alapsablonban nincs személyes adat (azonosítószám), csak mező")
ell(all(s[2] for s in SB.dxf_blokkok(alap / "szakag_sablon.dxf")), "az alap rajzsablonban minden jelkulcs megvan")

# ---- saját Word-minta: a felhasználó megmondja, mi áll a mintában
minta = TMP / "minta.docx"
SB.alap_docx("Bemérési_jegyzőkönyv", minta)
with zipfile.ZipFile(minta) as z:
    tart = {n: z.read(n) for n in z.namelist()}
x = tart["word/document.xml"].decode("utf-8")
for tok, ert in (("{{kelt}}", "2026. november 13."), ("{{hely}}", "Tatabánya, külterület"), ("{{munkaszam}}", "01/2026"),
                 ("{{bemero}}", "Minta Béla"), ("{{igazolvany}}", "99999")):
    x = x.replace(tok, ert)
x = x.replace("{{projekt}}", "Tata<bánya>".replace("<bánya>", "</w:t></w:r><w:r><w:t>bánya – próba projekt"))
tart["word/document.xml"] = x.encode("utf-8")
with zipfile.ZipFile(minta, "w") as z:
    for n, d in tart.items():
        z.writestr(n, d)
adat = TMP / "adat"
cel = SB.sajat_mappa(adat) / "Bemérési_jegyzőkönyv.docx"
db = SB.docx_jelol(minta, cel, {"hely": "Tatabánya, külterület", "telepules": "Tatabánya", "munkaszam": "01/2026",
                                "bemero": "Minta Béla", "kelt": "2026. november 13.", "igazolvany": "99999",
                                "projekt": "Tatabánya – próba projekt"})
m = SB.docx_mezok(cel)
ell({"hely", "munkaszam", "bemero", "kelt", "igazolvany", "projekt"} <= m, f"mezőjelölés: {sorted(m)}")
ell(db["bemero"] == 2 and db["hely"] == 1, f"találatok száma ({db})")
ell(db["projekt"] == 1, "a több futamra szakadt szöveg is cserélődik (bekezdés szinten)")
ell(SB.valaszt("Bemérési_jegyzőkönyv", adat, alap)[1] == "sajat" and SB.valaszt("Műszaki_leírás", adat, alap)[1] == "alap",
    "a saját sablon elsőbbséget kap, a többi az alap")

# ---- saját rajzsablon: egy rajzból
import ezdxf
d = ezdxf.new("R2010")
d.layers.add("SAJAT_RETEG", color=3)
b = d.blocks.new("TelefonMarker")
b.add_circle((0, 0), 2)
d.modelspace().add_line((0, 0), (100, 100), dxfattribs={"layer": "SAJAT_RETEG"})
d.saveas(TMP / "sajat_rajz.dxf")
r = SB.dxf_sablonna(TMP / "sajat_rajz.dxf", SB.sajat_mappa(adat) / "szakag_sablon.dxf")
s = ezdxf.readfile(SB.sajat_mappa(adat) / "szakag_sablon.dxf")
ell(r["torolt"] == 1 and len(s.modelspace()) == 0, "rajzsablon: a rajzi tartalom törölve")
ell("SAJAT_RETEG" in s.layers and r["sajat_blokk"] == ["TelefonMarker"] and "1106" in r["potolt"],
    f"rajzsablon: saját réteg és jelkulcs marad, a hiányzó pótolva ({r['potolt'][:3]}…)")

# ---- a generátor a saját sablonnal dolgozik
import bemeres as B
minta_meres = os.path.join(PROJ, "proba_Papa", "papa_meres_visszaallitott.txt")
if os.path.exists(minta_meres):
    import types, datetime
    shutil.copy(SB.sajat_mappa(adat) / "Bemérési_jegyzőkönyv.docx", TMP / "x.docx")
    o = types.SimpleNamespace(meres=minta_meres, telepules="Próba", projekt=None, hely=None, munkaszam="7/2026",
                              kelt=datetime.date(2026, 11, 26), kezdes=None, befejezes=None, alapterkep=None,
                              kezdo_pontszam=1, cso="2,LPE,40", vedocso="KPE,110,26", csatl_tav=2.5,
                              sablon=str(alap), sajat_sablon=str(adat), ki=str(TMP / "ki"), kod_extra={})
    import contextlib, io
    with contextlib.redirect_stdout(io.StringIO()):
        B.keszit(o)
    jk = " ".join(SB.docx_bekezdesek(TMP / "ki" / "Próba_Bemérési_jegyzőkönyv.docx"))
    ell("7/2026" in jk and "{{" not in jk, "a saját sablonból készült irat kitöltve")
    s = ezdxf.readfile(TMP / "ki" / "szakag_Próba.dxf")
    ell("SAJAT_RETEG" in s.layers, "a rajz a saját rajzsablonra épül")
else:
    print("– kihagyva: nincs proba_Papa minta")

# ---- E-ING: aranykorona, munkaterület, méretezés
import bemeres_app as BA
os.environ["BEMERES_ALLAPOT"] = str(TMP / "allapot.json")
app = BA.App()


def pump(s):
    t = time.time()
    while time.time() - t < s:
        app.update()
        time.sleep(0.02)


app.folap.select(8)
L = app.eing
L.proba()
pump(0.3)
L.munkaterulet_beallit([L.a.foldreszlet("103")])
L.kijelol([L.a.foldreszlet("101")])
ell(L.kijelolt == [], "munkaterület: kívüli földrészlet nem jelölhető ki")
L.kijelol([L.a.foldreszlet("103")])
ell(L.kijelolt == [L.a.foldreszlet("103")], "munkaterület: a belső kijelölhető")
L.tipus_valaszt("felosztas")
L.vonalak = [[(553050.0, 185999.0), (553050.0, 186051.0)]]
L.vegrehajt()
pump(0.3)
ell(not any(x.kod == "MUNKATERULET" for x in L.hibak), "munkaterületen belüli változás: nincs figyelmeztetés")
L._ak_tar().update({"4556/4": 20.5})
from eing import vazrajz as EZ
e, u = EZ.allapotok(L.a)
ossz = [s for s in EZ.kimutatas_sorok(u, L.ak_tabla()) if s[2] == "Mindösszesen"][0]
ell(ossz[5] == "2,56" or ossz[5] == "2,57", f"aranykorona a kimutatásban ({ossz[5]} AK)")
n0 = len(L.rl.ent)
L.hatarok_meretezese()
ujm = [x for x in L.rl.ent[n0:] if x["t"] == "meret"]
oszto = [x for x in ujm if abs(x["p1"][0] - 553050.0) < 0.01 and abs(x["p2"][0] - 553050.0) < 0.01]
ell(len(oszto) == 1 and len(ujm) == 5, f"új határ méretezése: az osztóvonal + a kettévágott határok 4 darabja ({len(ujm)})")
from eing import cad as CAD
L.rl.hozzaad(CAD.vonal([(553000.0, 186000.0), (553100.0, 186000.0)]))
n1 = len(L.rl.ent)
L.ortogonalis_meretezes()
sz = [x for x in L.rl.ent[n1:] if x["t"] == "szoveg"]
ell(len(sz) >= 2, f"ortogonális méretezés ({len(sz)} pont)")
L.munkaterulet_torol()
L.kijelol([L.a.foldreszlet("101")])
ell(len(L.kijelolt) == 1, "munkaterület megszüntetése után minden kijelölhető")
L.rajztipus("vazlat")
pump(0.2)
app.destroy()
shutil.rmtree(TMP, ignore_errors=True)
print("HIBÁS LÉPÉSEK:", ", ".join(hibak) if hibak else "nincs")
