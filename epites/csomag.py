# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""A telepítő programcsomagja (csomag.zip): a PyInstaller-mappa + sablonok + közműszabályok + licencek.

A sablonok a program semleges alapsablonjai (sablonok.py állítja elő); a gépenkénti saját sablonok, a ceg.json és az
aláírásképek nem kerülnek bele. A közműszabályok a git-tárolóból jönnek.
Használat: python epites/csomag.py <dist\\GeodeziaTervezes mappa> <kimenet.zip>"""
import datetime, json, subprocess, sys, zipfile
from pathlib import Path

FORRAS = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(FORRAS))
import modulok as MOD  # noqa: E402

TILOS = ("sablon/ceg.json", "sablon/kepek/", "sablon_sajat/", "adat_mappa.txt", "bemeres_app.json", "felugyelet.json", "ai_naplo.jsonl",
         "modulok.json", "telepites.json")


def kovetett(*minta):
    ki = subprocess.run(["git", "-C", str(FORRAS), "ls-files", "-z", "--", *minta], capture_output=True, check=True)
    return [p for p in ki.stdout.decode("utf-8").split("\0") if p]


def keszit(dist, ki):
    dist, ki = Path(dist), Path(ki)
    if not (dist / "GeodeziaTervezes.exe").exists():
        raise SystemExit(f"Nincs GeodeziaTervezes.exe: {dist}")
    fajlok = {}
    for f in dist.rglob("*"):
        if f.is_file():
            fajlok[f.relative_to(dist).as_posix()] = f
    for rel in kovetett("kozmu_szabalyok") + ["LICENSE", "LICENSE.hu.txt", "README.md", "HARMADIK_FELEK.md"]:
        fajlok[rel] = FORRAS / rel
    for rel in ("docs/HASZNALATI_UTMUTATO.md", "docs/logo.png"):      # a súgó (használati útmutató) és a jelvénye
        if (FORRAS / rel).is_file():
            fajlok[rel] = FORRAS / rel
    import tempfile
    import sablonok as SB
    alap = Path(tempfile.mkdtemp(prefix="bemeres_alapsablon_"))
    if (FORRAS / "tamogatas.dat").is_file():            # a közvetlen visszajelzés fogadócíme (helyi, nincs a tárolóban)
        fajlok["tamogatas.dat"] = FORRAS / "tamogatas.dat"
    for ut in SB.alapsablonok_keszit(alap, felulir=True):
        fajlok[f"sablon/{ut.name}"] = ut
    rossz = [r for r in fajlok if any(r == t or r.startswith(t) for t in TILOS)]
    for r in rossz:
        del fajlok[r]
    info = {"verzio": MOD.VERZIO, "datum": datetime.date.today().isoformat(), "fajlok": len(fajlok)}
    ki.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(ki, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for rel, f in sorted(fajlok.items()):
            z.write(f, rel)
        z.writestr("csomag.json", json.dumps(info, ensure_ascii=False, indent=2))
    print(f"{ki}: {len(fajlok)} fájl, {ki.stat().st_size // 2**20} MB; kihagyva: {rossz or '-'}")
    return info


if __name__ == "__main__":
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    keszit(sys.argv[1], sys.argv[2])
