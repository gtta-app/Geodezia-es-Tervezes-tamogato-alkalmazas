# -*- coding: utf-8 -*-
# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""A tesztek futtatója.

    python tests\\futtat.py              – az alap tesztek (önállóan futnak, ablakot nyitnak, de beavatkozás nem kell)
    python tests\\futtat.py ai           – a helyi AI-modellt igénylők (az AI-beállítások szerinti modell)
    python tests\\futtat.py kezi         – böngészőt / CAD-programot indítók (a külső térképoldalt is megnyitják)
    python tests\\futtat.py diag         – diagnosztika (összevetések, ismert nyitott eltérésekkel)
    python tests\\futtat.py mind         – minden
    python tests\\futtat.py t_gui t_vt   – a megnevezett tesztek

Minden teszt külön folyamatban, ideiglenes állapotfájllal fut (BEMERES_ALLAPOT): a felhasználó beállításait nem
módosítja. Ha egy teszthez hiányzik a helyi mintaadat (lásd tests/README.md), kihagyja és megmondja, mi hiányzik."""
import json, os, re, shutil, subprocess, sys, tempfile, time

sys.stdout.reconfigure(encoding="utf-8")
TESZT = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(TESZT)
LETOLT = os.path.expanduser(r"~\Downloads")
SHP = os.path.join(TESZT, "kozmu_minta")
# külső minták (nincsenek a tárolóban; ha hiányoznak, az érintett tesztek kimaradnak)
GEO_MINTA = os.path.join(PROJ, "geo_minta", "kulso_minta1.geo")
MUSZER = os.path.join(PROJ, "geo_minta", "muszer_minta")

# teszt: (kategória, a szükséges helyi mintaadatok)
TESZTEK = {
    # geodéziai számítások, műszerformátumok, dokumentáció
    "t_geoallomany": ("alap", []), "t_geoallomany2": ("alap", [GEO_MINTA]), "t_geoallomany3": ("alap", [GEO_MINTA]), "t_mag": ("alap", []),
    "t_magk": ("alap", []), "t_szint": ("alap", []), "t_szint2": ("alap", []),
    "t_muszer": ("alap", [os.path.join(PROJ, "proba_Tatabanya")]), "t_valodi": ("alap", [os.path.join(TESZT, "muszer_formatumok")]),
    "t_valodi2": ("alap", [os.path.join(TESZT, "muszer_formatumok")]),
    "t_landxml": ("alap", [os.path.join(TESZT, "muszer_formatumok")]),   # LandXML koordinátasorrend (x y z író)
    "t_valodi3": ("alap", [MUSZER]), "t_dtm_io": ("alap", [os.path.join(PROJ, "proba_Tatabanya")]), "t_dok": ("alap", []),
    "t_eles": ("ai", [GEO_MINTA]),          # valódi párbeszédablak + helyi modelles AI-segéd
    "t_gui": ("alap", [os.path.join(PROJ, "proba_Tatabanya")]),
    # bemérési dokumentáció
    "t_ai_szolgaltato": ("alap", []),
    "t_akna": ("alap", []), "t_ggt": ("alap", [os.path.join(PROJ, "proba_Papa")]),
    "t_papa": ("alap", [os.path.join(PROJ, "proba_Papa")]),
    "t_lap": ("alap", [os.path.join(PROJ, "proba_Papa"), os.path.join(PROJ, "proba_Tatabanya")]),
    "t_szamozas": ("alap", [os.path.join(PROJ, "proba_Tatabanya"), os.path.join(PROJ, "geodminta")]), "t_kiugro": ("alap", []),
    # kitűzés, keresztező közművek
    "t_kituzes": ("alap", [os.path.join(TESZT, "dwg_dxf")]), "t_szentgal": ("alap", [os.path.join(TESZT, "dwg_dxf")]),
    "t_keresztez": ("alap", [os.path.join(TESZT, "dwg_dxf", "szentgal.dxf")]),
    "t_kit_kozmu_gui": ("alap", [os.path.join(TESZT, "dwg_dxf", "szentgal.dxf")]),
    "t_vt": ("alap", [os.path.join(TESZT, "dwg_dxf", "szentgal.dxf")]),
    # e-közmű, PDF, MD, AI-beállítás, téma
    "t_motor": ("alap", [SHP]), "t_hiszolg": ("alap", [SHP]), "t_uj2": ("alap", [SHP]), "t_pdftom": ("alap", []), "t_pdf_lap": ("alap", []),
    "t_pdf_szerk": ("alap", []),
    "t_tema": ("alap", []), "t_utcakep": ("alap", []),
    # E-ING változási állomány, vázrajz
    "t_eing": ("alap", []), "t_eing_csomag": ("alap", []), "t_eing_szalag": ("alap", []), "t_eing_pontok": ("alap", []), "t_eing_vazlat": ("alap", []), "t_eing_vezetekjog": ("alap", []), "t_eing_beadas": ("alap", []), "t_eing_javaslatok": ("alap", []), "t_eing_gui": ("alap", []), "t_eing_eszkozok": ("alap", []), "t_rajzlap": ("alap", []), "t_cad": ("alap", []),
    "t_telepito": ("alap", []), "t_eing_menu": ("alap", []), "t_sablon_ak": ("alap", []), "t_eing_extra": ("alap", []), "t_visszajelzes": ("alap", []), "t_eing_kapcsolat": ("alap", []), "t_frissites": ("alap", []), "t_koordinata_olvaso": ("alap", []), "t_ai_opcionalis": ("alap", []), "t_hibauzenet": ("alap", []), "t_cad_kapcsolat": ("alap", []), "t_muszaki_leiras": ("alap", []), "t_erintettseg": ("alap", []), "t_tervlap": ("alap", []), "t_kituzes_csomag": ("alap", []), "t_foto_dok": ("alap", []), "t_gnss_minoseg": ("alap", []), "t_tervezes_lap": ("alap", []), "t_bemeres_gnss": ("alap", []), "t_osm_udvarias": ("alap", []), "t_osm_kivonat": ("alap", []), "t_erintettseg_gml": ("alap", []), "t_nyomtatasi_nezet": ("alap", []), "t_szolgaltatok": ("alap", []), "t_sugo": ("alap", []),   # modulrendszer, telepítő, eltávolítás
    # helyi AI-modell kell
    "t_ai": ("ai", []), "t_ai2": ("ai", []), "t_ai3": ("ai", []), "t_ai4": ("ai", []),
    # böngésző / CAD-program indul
    "t_beagyaz": ("kezi", []), "t_utcakep_bongeszo": ("kezi", []), "t_cadfigyelo": ("kezi", []),
}
HIBA_MINTA = re.compile(r"^(HIBA\b|VAN HIBA|VAN ELTÉRÉS|Traceback)|HIBÁS LÉPÉSEK: (?!nincs)", re.M)


def _hatter_inditas():
    """Windows: az első ablak se aktiválódjon (SW_SHOWNOACTIVATE), és ne nyíljon konzolablak."""
    if os.name != "nt" or os.environ.get("TESZT_LATHATO") == "1":
        return {}
    si = subprocess.STARTUPINFO()
    si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    si.wShowWindow = 4
    return {"startupinfo": si, "creationflags": subprocess.CREATE_NO_WINDOW}


def futtat(nevek):
    allapot = os.path.join(PROJ, "bemeres_app.json")
    eredmeny = []
    with tempfile.TemporaryDirectory() as tmp:
        for nev in nevek:
            kat, kell = TESZTEK[nev]
            hiany = [k for k in kell if not os.path.exists(k)]
            if hiany:
                eredmeny.append((nev, "KIHAGYVA", 0, "hiányzó minta: " + ", ".join(os.path.relpath(h, PROJ) for h in hiany)))
                print(f"– {nev:<18} kihagyva (hiányzó minta)", flush=True)
                continue
            sajat = os.path.join(tmp, f"{nev}_allapot.json")          # ideiglenes állapotfájl, a valódi másolata
            if os.path.isfile(allapot):
                shutil.copy(allapot, sajat)
            env = dict(os.environ, BEMERES_ALLAPOT=sajat, BEMERES_MODULOK=os.path.join(tmp, "modulok.json"), EZDXF_DISABLE_C_EXT="1", PYTHONIOENCODING="utf-8",
                       PYTHONWARNINGS="ignore", TESZT_HATTER="1",          # ablakok láthatatlanul, fókusz nélkül
                       PYTHONPATH=os.pathsep.join(x for x in (os.path.join(TESZT, "_hatter"),
                                                              os.environ.get("PYTHONPATH")) if x))
            t = time.time()
            try:
                r = subprocess.run([sys.executable, os.path.join(TESZT, nev + ".py")], cwd=TESZT, env=env,
                                   capture_output=True, timeout=1200, **_hatter_inditas())
                ki = (r.stdout or b"").decode("utf-8", "replace") + (r.stderr or b"").decode("utf-8", "replace")
                jo = r.returncode == 0 and not HIBA_MINTA.search(ki)
                ok = "" if jo else (next((s for s in ki.splitlines() if HIBA_MINTA.search(s)), "") or f"kilépési kód {r.returncode}")
            except subprocess.TimeoutExpired:
                jo, ok, ki = False, "időtúllépés", ""
            mp = time.time() - t
            with open(os.path.join(TESZT, nev + ".kimenet.txt"), "w", encoding="utf-8") as f:
                f.write(ki)
            eredmeny.append((nev, "OK" if jo else "HIBA", mp, ok[:160]))
            print(f"{'✓' if jo else '✗'} {nev:<18} {mp:6.1f} s  {'' if jo else ok[:120]}", flush=True)
    db = {k: sum(1 for e in eredmeny if e[1] == k) for k in ("OK", "HIBA", "KIHAGYVA")}
    print(f"\nÖsszesen: {db['OK']} rendben, {db['HIBA']} hibás, {db['KIHAGYVA']} kihagyva "
          f"(a kimenetek: tests\\<név>.kimenet.txt)")
    with open(os.path.join(TESZT, "utolso_futas.json"), "w", encoding="utf-8") as f:
        json.dump(eredmeny, f, ensure_ascii=False, indent=1)
    return db["HIBA"] == 0


if __name__ == "__main__":
    arg = sys.argv[1:] or ["alap"]
    if arg[0] in ("alap", "ai", "kezi", "diag", "mind"):
        nevek = [n for n, (k, _) in TESZTEK.items() if arg[0] == "mind" or k == arg[0]]
    else:
        nevek = [a[:-3] if a.endswith(".py") else a for a in arg]
        ismeretlen = [n for n in nevek if n not in TESZTEK]
        if ismeretlen:
            sys.exit("Ismeretlen teszt: " + ", ".join(ismeretlen))
    sys.exit(0 if futtat(nevek) else 1)
