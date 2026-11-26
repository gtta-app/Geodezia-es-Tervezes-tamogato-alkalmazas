# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""GNSS-minőségszűrés: NMEA-napló (GGA/GSA/GST, ellenőrzőösszeg), kontroller-export, mérési fájl, küszöbök."""
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import os, sys, tempfile
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, PROJ)
os.environ.setdefault("EZDXF_DISABLE_C_EXT", "1")
TMP = Path(tempfile.mkdtemp(prefix="t_gnss_"))
import geo_io
import gnss_minoseg as G

hibak = []


def ell(felt, szoveg):
    print(("ok   " if felt else "HIBA ") + szoveg)
    if not felt:
        hibak.append(szoveg)


def cs(test):
    x = 0
    for ch in test:
        x ^= ord(ch)
    return f"${test}*{x:02X}"


def nm(fok, poz, neg, jegy):
    f = abs(fok)
    d = int(f)
    return f"{d:0{jegy}d}{(f - d) * 60:010.7f}", (poz if fok >= 0 else neg)


PONTOK = [{"psz": "G1", "y": 650000.0, "x": 240000.0, "z": 120.0},
          {"psz": "G2", "y": 650010.0, "x": 240000.0, "z": 120.0},
          {"psz": "G3", "y": 650020.0, "x": 240000.0, "z": 120.0},
          {"psz": "G4", "y": 650030.0, "x": 240000.0, "z": 120.0}]       # ehhez nincs epocha

sorok, perc = [], 0
ELTOL = (0.3, -0.4)                                   # szabályos átszámítási eltérés (a program levonja)
for p, fixek, pdop in (("G1", [4, 4, 4], 1.8), ("G2", [4, 5, 4], 1.9), ("G3", [4, 4, 4], 4.5)):
    pt = next(q for q in PONTOK if q["psz"] == p)
    for j, fix in enumerate(fixek):
        ido = f"10{perc:02d}{j:02d}.00"
        zaj = 0.01 * (j - 1)
        lat, lon, _h = geo_io.eov_wgs84(pt["y"] + ELTOL[0] + zaj, pt["x"] + ELTOL[1] - zaj)
        la, ns = nm(lat, "N", "S", 2)
        lo, ew = nm(lon, "E", "W", 3)
        sorok.append(cs(f"GPGGA,{ido},{la},{ns},{lo},{ew},{fix},14,0.8,165.123,M,40.5,M,1.0,0001"))
        sorok.append(cs(f"GNGSA,A,3,01,02,03,04,05,06,07,08,09,10,11,12,{pdop:.1f},0.8,1.5"))
        sorok.append(cs(f"GPGST,{ido},0.01,0.02,0.01,45.0,0.010,0.012,0.020"))
    perc += 1
sorok.insert(4, "$GPGGA,100001.00,4730.0,N,01903.0,E,4,14,0.8,165.0,M,40.5,M,1.0,0001*00")   # rossz összeg
napl = TMP / "meres.nmea"
napl.write_text("\n".join(sorok) + "\n", encoding="ascii")

ep, rossz = G.nmea_olvas(napl)
ell(len(ep) == 9 and rossz == 1, f"NMEA: 9 epocha, 1 hibás mondat ({len(ep)}, {rossz})")
ell(ep[0]["pdop"] == 1.8 and abs(ep[0]["hrms"] - (0.01 ** 2 + 0.012 ** 2) ** 0.5) < 1e-9 and ep[0]["vrms"] == 0.02
    and ep[0]["muhold"] == 14, "NMEA: GSA és GST az epochához")

r = G.ellenoriz(PONTOK, napl)
ell(r["forras"] == "NMEA", "forrás: NMEA")
ell(r["pontok"]["G1"]["statusz"] == "fixed" and not r["pontok"]["G1"]["hibak"]
    and r["pontok"]["G1"].get("epochak") == 3, f"G1 rendben ({r['pontok']['G1']})")
ell(r["pontok"]["G2"]["statusz"] == "float" and any("float" in h for h in r["pontok"]["G2"]["hibak"]),
    "G2: float epocha → gyenge")
ell(any("PDOP 4,5" in h for h in r["pontok"]["G3"]["hibak"]), "G3: PDOP 4,5 > 3,0")
ell(r["gyenge"] == ["G2", "G3"] and r["nincs_adat"] == ["G4"], f"gyenge / adat nélkül ({r['gyenge']}, {r['nincs_adat']})")
ell("eltolás" in r["osszegzes"] and "G4" in r["osszegzes"], "összegzés: eltolás és hiányzó pont")
r2 = G.ellenoriz(PONTOK, napl, kuszob={"pdop": 5.0, "csak_fix": False})
ell(r2["gyenge"] == [], "küszöbök felülírva: nincs gyenge pont")
r3 = G.ellenoriz(PONTOK, napl, kuszob={"hrms": 0.01})
ell(set(r3["gyenge"]) == {"G1", "G2", "G3"} and any("vízszintes" in h for h in r3["pontok"]["G1"]["hibak"]),
    "szigorú vízszintes küszöb")
js = G.jelentes_sorok(r)
ell(js[0].startswith("GNSS-minőség") and any(s.strip().startswith("G3:") for s in js)
    and any("G4" in s for s in js), "jelentés sorai")

# ---- mérési fájl magyar fejléccel (tizedesvessző), a koordináták egyeznek
mf = TMP / "meres.csv"
mf.write_text("Pontszám;Y;X;Z;PDOP;Vízszintes pontosság;Magassági pontosság;Megoldás;Műholdak\n"
              "1;650000,000;240000,000;120,000;1,6;0,012;0,020;RTK FIX;18\n"
              "2;650010,000;240000,000;120,000;1,7;0,015;0,025;RTK Float;17\n"
              "3;650020,000;240000,000;120,000;2,1;0,062;0,120;Fixed;16\n"
              "4;650030,000;240000,000;120,000;;;;;\n", encoding="utf-8")
mp = [{"psz": str(i), "y": 650000.0 + 10 * (i - 1), "x": 240000.0, "z": 120.0} for i in range(1, 6)]
r = G.ellenoriz(mp, mf)
ell(r["forras"] == "mérési fájl", f"forrás: mérési fájl ({r['forras']})")
ell(r["pontok"]["1"]["statusz"] == "fixed" and not r["pontok"]["1"]["hibak"], "1: rendben")
ell(r["pontok"]["2"]["statusz"] == "float" and r["pontok"]["2"]["hibak"], "2: float")
h3 = r["pontok"]["3"]["hibak"]
ell(len(h3) == 2 and "vízszintes" in h3[0] and "magassági" in h3[1], f"3: két középhiba-túllépés ({h3})")
ell(r["gyenge"] == ["2", "3"] and r["nincs_adat"] == ["4", "5"], f"magyar fejléc: gyenge / nincs adat ({r['gyenge']}, {r['nincs_adat']})")

# ---- kontroller-export angol fejléccel (vessző, tizedespont), mm-es pontosság
kf = TMP / "export.txt"
kf.write_text("Point Name,PDOP,HDOP,H.Prec (mm),V.Prec (mm),Solution,Satellites\n"
              "1,1.5,0.7,10,18,Fixed,20\n"
              "2,3.4,1.1,14,22,FIXED,12\n"
              "3,1.9,0.9,12,30,Autonomous,9\n", encoding="utf-8")
r = G.ellenoriz(mp, kf)
ell(r["forras"] == "kontroller-export", "forrás: kontroller-export")
ell(abs(r["pontok"]["1"]["hrms"] - 0.010) < 1e-9 and r["pontok"]["1"]["hdop"] == 0.7, "mm → m átváltás, HDOP")
ell(any("PDOP 3,4" in h for h in r["pontok"]["2"]["hibak"]), "2: PDOP 3,4 > 3,0")
ell(r["pontok"]["3"]["statusz"] == "egyéb" and r["pontok"]["3"]["hibak"], "3: autonóm megoldás → gyenge")
ell(r["gyenge"] == ["2", "3"] and r["nincs_adat"] == ["4", "5"], f"angol fejléc: gyenge / nincs adat ({r['gyenge']})")

# ---- megoldástípusok és hiányzó adat
ell([G.statusz_osztaly(s) for s in ("FIX", "RTK FIX", "fixed", "FLOAT", "rtk float", "4", "5", "single", "DGPS", "")]
    == ["fixed", "fixed", "fixed", "float", "float", "fixed", "float", "egyéb", "egyéb", None], "megoldástípusok")
r = G.ellenoriz(mp, None)
ell(r["nincs_adat"] == ["1", "2", "3", "4", "5"] and not r["gyenge"], "minőségi fájl nélkül: minden pont adat nélkül")
ures = TMP / "ures.csv"
ures.write_text("1;650000;240000;120\n", encoding="utf-8")
r = G.ellenoriz(mp, ures)
ell(len(r["nincs_adat"]) == 5 and "nincs felismerhető" in r["osszegzes"], "minőségi oszlop nélküli fájl")
print("HIBÁS LÉPÉSEK:", ", ".join(hibak) if hibak else "nincs")
