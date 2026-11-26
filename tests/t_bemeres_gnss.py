# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Bemérés: GNSS-minőségszűrés betöltéskor (a mérési fájl minőségi oszlopaiból és külön kontroller-exportból), a gyenge
pontok kihagyása, és az elgépelt pontkódok hasonlóság szerinti javítása a Kódok fülön."""
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import os, sys, tempfile, time
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, PROJ)
os.environ.setdefault("EZDXF_DISABLE_C_EXT", "1")
TMP = Path(tempfile.mkdtemp(prefix="t_bem_gnss_"))
os.environ["BEMERES_ALLAPOT"] = str(TMP / "allapot.json")
from tkinter import messagebox
messagebox.showinfo = messagebox.showwarning = messagebox.showerror = lambda *a, **k: None
import bemeres as B

hibak = []


def ell(felt, szoveg):
    print(("ok   " if felt else "HIBA ") + szoveg)
    if not felt:
        hibak.append(szoveg)


ell(B.hasonlo_kod("OSZLPO") and B.hasonlo_kod("OSZLPO")[1] == "oszlop", "OSZLPO → oszlop")
ell(B.hasonlo_kod("nyomvnal") and B.hasonlo_kod("nyomvnal")[1] == "nyomvonal", "nyomvnal → nyomvonal")
ell(B.hasonlo_kod("xyz") is None and B.hasonlo_kod("nyomvonal") is None, "ismeretlen / ismert kódra nincs javaslat")

# mérés: nyomvonal-pontok; a 4. pont float, az 5. nagy PDOP; egy elgépelt kód
sorok = ["1;650000.000;240000.000;120.000;nyomvonal",
         "2;650010.000;240000.000;120.100;nyomvonal",
         "3;650020.000;240000.000;120.200;nyomvonal",
         "4;650030.000;240000.000;120.300;nyomvonal",
         "5;650040.000;240000.000;120.400;nyomvonal",
         "6;650050.000;240000.000;120.500;nyomvnal"]
meres = TMP / "meres.txt"
meres.write_text("\n".join(sorok) + "\n", encoding="utf-8")
kontroller = TMP / "kontroller.csv"
kontroller.write_text("Pont;PDOP;HRMS;VRMS;Megoldás\n1;1.4;0.010;0.015;FIX\n2;1.5;0.011;0.016;FIX\n3;1.6;0.012;0.018;FIX\n"
                      "4;1.7;0.020;0.030;FLOAT\n5;4.6;0.015;0.020;FIX\n6;1.5;0.010;0.014;FIX\n", encoding="utf-8")
import bemeres_app as BA
app = BA.App()


def pump(s=0.3):
    t0 = time.time()
    while time.time() - t0 < s:
        app.update()
        time.sleep(0.02)


pump()
app.v["meres"].set(str(meres))
app.v["minoseg"].set(str(kontroller))
app.gq_kihagy.set(False)
app.betolt()
pump()
ell(app.gnss and app.gnss["gyenge"] == ["4", "5"], f"gyenge pontok: float és nagy PDOP ({app.gnss and app.gnss['gyenge']})")
ell(len(app.pts) == 6 and "GNSS-MINŐSÉG" in app.jelentes, "kihagyás nélkül minden pont marad, a jelentésben ott a minőség")
gy = [app.tabla.item(i, "values")[1] for i in app.tabla.get_children() if "gyenge" in app.tabla.item(i, "tags")]
ell(gy == ["4", "5"], "a táblázatban a gyenge pontok jelölve")
ell("nyomvnal" in app.kod_hasonlo, "Kódok fül: az elgépelt kódra javaslat")
app.kod_hasonlo_elfogad()
ell(app.kodvalaszto["nyomvnal"].get() == BA.FAJTA_NEV["nyomvonal"], "Hasonló kódok javítása: besorolva")
app.kod_alkalmaz()
pump()
ell(all(p["fajta"] for p in app.pts), "a javított kóddal minden pont ismert")
app.gq_kihagy.set(True)
app.betolt()
pump()
ell(sorted(p["psz"] for p in app.pts) == ["1", "2", "3", "6"], "a gyenge pontok kihagyva a feldolgozásból")
ell(app.kizar == {"4", "5"}, "a kihagyás a dokumentáció készítéséhez is átadódik")
# a mérési fájl saját minőségi oszlopai (külön fájl nélkül)
meres2 = TMP / "meres2.csv"
meres2.write_text("Pont;Y;X;Z;Kód;PDOP;Megoldás\n" + "\n".join(
    s + (";5.2;FIX" if s.startswith("3;") else ";1.2;FIX") for s in sorok[:5]) + "\n", encoding="utf-8")
app.v["meres"].set(str(meres2))
app.v["minoseg"].set("")
app.gq_kihagy.set(False)
app.betolt()
pump()
ell(app.gnss and app.gnss["gyenge"] == ["3"], f"a mérési fájl minőségi oszlopaiból ({app.gnss and app.gnss.get('gyenge')})")
# minőségi adat nélkül nincs jelzés
app.v["meres"].set(str(meres))
app.betolt()
pump()
ell(app.gnss is None and "GNSS-MINŐSÉG" not in app.jelentes, "minőségi adat nélkül nincs GNSS-jelzés")
app.destroy()
print("HIBÁS LÉPÉSEK:", ", ".join(hibak) if hibak else "nincs")
