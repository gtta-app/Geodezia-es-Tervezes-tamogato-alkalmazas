# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""A Windows-verzióadatok (terméknév, verzió, szerző) a PyInstaller számára, a modulok.py adataiból.

Az aláírás ellenőrzi, hogy a termék neve és verziója minden aláírt fájlban azonos és a program sajátja legyen.
Használat: python epites/verzio_info.py <kimenet.txt> [program|telepito]"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import modulok as MOD  # noqa: E402

SZERZO = "Csóka Dávid"


def szoveg(fajta="program"):
    szamok = [int(x) for x in MOD.VERZIO.split(".")[:4]]
    szamok += [0] * (4 - len(szamok))
    exe = f"{MOD.AZONOSITO}.exe" if fajta == "program" else f"{MOD.AZONOSITO}_telepito_{MOD.VERZIO}.exe"
    leiras = MOD.NEV if fajta == "program" else f"{MOD.NEV} – telepítő"
    t = tuple(szamok)
    return f"""VSVersionInfo(
  ffi=FixedFileInfo(filevers={t}, prodvers={t}, mask=0x3f, flags=0x0, OS=0x40004, fileType=0x1, subtype=0x0,
                    date=(0, 0)),
  kids=[
    StringFileInfo([StringTable('040E04B0', [
      StringStruct('CompanyName', {SZERZO!r}),
      StringStruct('FileDescription', {leiras!r}),
      StringStruct('FileVersion', {MOD.VERZIO!r}),
      StringStruct('InternalName', {MOD.AZONOSITO!r}),
      StringStruct('LegalCopyright', {('© 2026 ' + SZERZO + ' – EUPL-1.2')!r}),
      StringStruct('OriginalFilename', {exe!r}),
      StringStruct('ProductName', {MOD.NEV!r}),
      StringStruct('ProductVersion', {MOD.VERZIO!r})])]),
    VarFileInfo([VarStruct('Translation', [0x040E, 1200])])
  ]
)
"""


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    Path(sys.argv[1]).write_text(szoveg(sys.argv[2] if len(sys.argv) > 2 else "program"), encoding="utf-8")
    print("verzióadatok:", sys.argv[1])
