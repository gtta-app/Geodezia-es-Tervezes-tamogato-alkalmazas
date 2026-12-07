# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""A napi figyelő javaslatai: majdnem egyenes töréspont (felismerés, ellenőrzés, import-összesítő, javítás vetítéssel
és törléssel), a változó objektumok darabszáma fajtánként, épületbővítés egyetlen épületként a funkciója szerinti
rétegen (GML-ben is). Felületet nem nyit."""
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import os, sys, tempfile
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, PROJ); os.environ["EZDXF_DISABLE_C_EXT"] = "1"
from eing import allomany as EA, beadas as BE, ellenor as EC, geom as GE, import_jelentes as IJ, minta as M, \
    valtozas as V
from eing.allomany import REtEG_TIPUS

hibak = []
TMP = tempfile.mkdtemp(prefix="t_eing_javaslatok_")
E0, N0 = 553000.0, 186000.0


def ell(felt, szoveg):
    print(("ok   " if felt else "HIBA ") + szoveg)
    if not felt:
        hibak.append(szoveg)


# ---- felismerés (geometria)
def gyuru(d, hossz=40.0):
    return [[(0, 0), (hossz / 2, d), (hossz, 0), (hossz, 20), (0, 20), (0, 0)]]


t = GE.majdnem_egyenes(gyuru(0.015))
ell(len(t) == 1 and abs(t[0]["elteres"] - 0.015) < 1e-9 and abs(t[0]["terulet"] - 0.3) < 1e-6
    and abs(t[0]["vetulet"][1]) < 1e-9, f"40 m-es egyenesen 1,5 cm-es kitérés: találat, 0,30 m² hatás ({t})")
ell(not GE.majdnem_egyenes(gyuru(0.004)), "4 mm (cm-es kerekítés zaja): nem jelez")
ell(not GE.majdnem_egyenes(gyuru(0.03)), "3 cm: szándékos törés, nem jelez")
ell(not GE.majdnem_egyenes(gyuru(0.015, hossz=8)), "rövid (8 m-es) szakaszon nem jelez")
ell(not GE.majdnem_egyenes([[(0, 0), (20, 0), (40, 0), (40, 20), (0, 20), (0, 0)]]), "pontosan egyenesen nem jelez")

# ---- ellenőrzés és javítás a mintán
ut = os.path.join(TMP, "minta.gml")
M.keszit(ut)
a = EA.Allomany.megnyit(ut)
ell(not [x for x in EC.ellenoriz(a, semaval=False) if x.kod == "EGYENES"]
    and not IJ.keszit(a)["stat"].get(IJ.MAJDNEM_EGYENES), "a hibátlan mintán nincs majdnem egyenes töréspont")
sz = V.Szerkeszto(a)
p0 = (E0 + 40, N0 + 25)                              # a 102 és a 103 közös, 50 m-es határán
sz.torespont_beszur(p0)
p1 = (E0 + 40.01, N0 + 25)                     # a koordináta cm-re kerekül
sz.torespont_mozgat(p0, p1)
h = [x for x in EC.ellenoriz(a, semaval=False) if x.kod == "EGYENES"]
ell(len(h) == 1 and h[0].szint == "figyelmeztetes" and "1.0 cm" in h[0].uzenet and "m²" in h[0].uzenet,
    f"1 cm-re elcsúszott közös töréspont: egy figyelmeztetés ({[x.uzenet for x in h]})")
ell(h and h[0].adat["torolheto"] and len(h[0].adat["hasznalok"]) == 2, "a két földrészletben egyenes: törölhető")
j = IJ.keszit(a)
ell(j["stat"].get(IJ.MAJDNEM_EGYENES) == 1 and "m²" in j["osszegzes"] + str(j["tetelek"]),
    "az import-összesítő is jelzi")
v = h[0].adat["vetulet"]
sz.torespont_mozgat(p1, (round(v[0], 2), round(v[1], 2)))
ell(not [x for x in EC.ellenoriz(a, semaval=False) if x.kod == "EGYENES"], "vetítés után nincs figyelmeztetés")
ell(abs(GE.poligon(a.foldreszlet("102").geometria).area - 1000) < 0.01, "a terület visszaállt (1000 m²)")
sz.torespont_mozgat((round(v[0], 2), round(v[1], 2)), p1)
sz.torespont_torol(p1)
ell(not [x for x in EC.ellenoriz(a, semaval=False) if x.kod == "EGYENES"]
    and len(GE.toresponotok(a.foldreszlet("102").geometria)) == 4, "törlés után: négy töréspont, nincs figyelmeztetés")

# sarokpont, ahol a szomszéd határa egyenes, de a földrészleteké törik: csak vetíthető
a = EA.Allomany.megnyit(ut)
sz = V.Szerkeszto(a)
sz.torespont_mozgat((E0 + 40, N0 + 50), (E0 + 40, N0 + 50.012))
h = [x for x in EC.ellenoriz(a, semaval=False) if x.kod == "EGYENES"]
ell(len(h) == 1 and not h[0].adat["torolheto"] and len(h[0].adat["hasznalok"]) == 3,
    f"háromszoros pont (utca + két telek sarka): nem törölhető ({[(x.adat['torolheto'], len(x.adat['hasznalok'])) for x in h]})")

# ---- változó objektumok fajtánként
a = EA.Allomany.megnyit(ut)
sz = V.Szerkeszto(a)
ell(BE.objektum_darabok(a) == [], "változás nélkül nincs darabszám")
sz.felosztas(a.foldreszlet("102"), [[(E0 + 30, N0 - 1), (E0 + 30, N0 + 51)]])
d = dict(BE.objektum_darabok(a))
s = BE.darabok_szoveg(BE.objektum_darabok(a))
ell(any(sum(x.values()) for x in d.values()) and not any("észletpont" in k for k in d)
    and "új" in s and "Vizsgálati" not in s, f"felosztás után fajtánként, részletpontok nélkül: {s}")
ell("földhivatal" in BE.DARABOK_CIM and "díj" in BE.DARABOK_CIM, "a díj csak tájékoztató, a hivatal állapítja meg")

# ---- épületbővítés: egy épület marad, a funkciója szerinti rétegen
a = EA.Allomany.megnyit(ut)
sz = V.Szerkeszto(a)
e = next(o for o in a.tipusu("EPULETEK") if o.get("HRSZ") == "102")
of = e.get("OBJ_FELS")
bovitett = [[(E0 + 23, N0 + 30), (E0 + 33, N0 + 30), (E0 + 33, N0 + 45), (E0 + 23, N0 + 45), (E0 + 23, N0 + 30)]]
sz.epulet_modosit(e, bovitett)
ep = [o for o in a.tipusu("EPULETEK") if o.get("HRSZ") == "102"]
ell(len(ep) == 1 and ep[0].get("OBJ_FELS") == of and ep[0].szam("RETEG_ID") == REtEG_TIPUS["EPULETEK"]
    and abs(GE.poligon(ep[0].geometria).area - 150) < 0.01, "bővítés után egy épület, régi funkció és réteg, 150 m²")
u = os.path.join(TMP, "bovites.gml")
a.ment(u)
g = EA.Allomany.megnyit(u)
ep = [o for o in g.tipusu("EPULETEK") if o.get("HRSZ") == "102"]
ell(len(ep) == 1 and ep[0].get("OBJ_FELS") == of and ep[0].szam("RETEG_ID") == REtEG_TIPUS["EPULETEK"]
    and not g.ellenoriz_semat(), "a GML-ben is egyetlen épület egy rétegen, séma szerint érvényes")
ell(not [x for x in EC.ellenoriz(g) if x.kod in ("RETEG", "OBJ_FELS", "RETEG_NEV")], "réteg- és funkcióhiba nincs")

print("HIBÁS LÉPÉSEK:", ", ".join(hibak) if hibak else "nincs")
sys.exit(1 if hibak else 0)
