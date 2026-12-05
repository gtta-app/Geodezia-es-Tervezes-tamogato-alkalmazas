# Geodézia és Tervezés támogató alkalmazás – a kész Windows-alkalmazás (GeodeziaTervezes.exe) megépítése és telepítése.
# Futtatás:  powershell -ExecutionPolicy Bypass -File C:\cld\app\epites\epit.ps1
# Eredmény:  %LOCALAPPDATA%\Programs\GeodeziaTervezes\GeodeziaTervezes.exe  +  parancsikon az Asztalon és a Start menüben.
# -CsakEpites: csak a PyInstaller-építés (a telepítőcsomaghoz, lásd telepito_epit.ps1); a kész mappa: %TEMP%\bemeres_epites\dist\GeodeziaTervezes
param([switch]$CsakEpites, [string]$Munka = (Join-Path $env:TEMP "bemeres_epites"))
$ErrorActionPreference = "Stop"
$forras  = Split-Path $PSScriptRoot -Parent                     # C:\cld\app
$munka   = $Munka
$cel     = Join-Path $env:LOCALAPPDATA "Programs\GeodeziaTervezes"
$pyMappa = Split-Path (Get-Command python).Source -Parent
$env:EZDXF_DISABLE_C_EXT = "1"; $env:PYTHONIOENCODING = "utf-8"
# conda elrendezés (helyi gép): a Tcl/Tk DLL-ek a Library\bin-ben vannak, ezeket kézzel kell megadni; a python.org-os
# Pythonnal (GitHub-építés) a PyInstaller maga megtalálja őket
$tk = @()
if (Test-Path "$pyMappa\Library\bin\tk86t.dll") {
    $env:PATH = "$pyMappa\Library\bin;$env:PATH"
    $tk = @("--add-binary", "$pyMappa\Library\bin\tcl86t.dll;.", "--add-binary", "$pyMappa\Library\bin\tk86t.dll;.")
}
$ErrorActionPreference = "Continue"                             # a PyInstaller a stderr-re naplóz; ez nem hiba

New-Item -ItemType Directory -Force $munka | Out-Null
python (Join-Path $PSScriptRoot "ikon.py") (Join-Path $munka "geodezia_tervezes.ico")
python (Join-Path $PSScriptRoot "verzio_info.py") (Join-Path $munka "verzio_program.txt") program

python -m PyInstaller --noconfirm --clean --onedir --windowed --name GeodeziaTervezes --log-level WARN `
    --icon (Join-Path $munka "geodezia_tervezes.ico") --version-file (Join-Path $munka "verzio_program.txt") `
    --distpath (Join-Path $munka "dist") --workpath (Join-Path $munka "build") --specpath $munka `
    --paths $forras @tk `
    --hidden-import openpyxl --hidden-import ezdxf.xref `
    --hidden-import pypdfium2 --hidden-import pypdf --hidden-import xlrd --hidden-import ekozmu --hidden-import md_motor `
    --hidden-import pdf_motor --collect-all pypdfium2 --collect-all pypdfium2_raw `
    --hidden-import lxml.etree --hidden-import lxml._elementpath --collect-submodules eing --hidden-import eing_lap `
    --hidden-import beallitas_lap --hidden-import modulok --hidden-import eltavolito --hidden-import sablonok --hidden-import logo --hidden-import visszajelzes --hidden-import frissites --hidden-import sugo --hidden-import hibauzenet --hidden-import tervezes_lap --hidden-import foto_lap --hidden-import muszaki_leiras --hidden-import erintettseg --hidden-import osm_kivonat --hidden-import tervlap --hidden-import nyomtatasi_nezet --hidden-import szolgaltatok --hidden-import foto_dok --hidden-import gnss_minoseg --hidden-import cad_kapcsolat --hidden-import kituzes_csomag --hidden-import koordinata_olvaso `
    --add-data "$forras\szolgaltatok.json;." --add-data "$forras\eing\eing_kodok.json;eing" --add-data "$forras\eing\sema;eing\sema" `
    --exclude-module pymupdf --exclude-module fitz --exclude-module pymupdf4llm --exclude-module onnxruntime `
    --exclude-module matplotlib `
    --exclude-module pytest --exclude-module IPython `
    (Join-Path $forras "bemeres_app.py")
if ($LASTEXITCODE -ne 0) { throw "A PyInstaller hibával állt le." }
Copy-Item (Join-Path $munka "geodezia_tervezes.ico") (Join-Path $munka "dist\GeodeziaTervezes")
if ($CsakEpites) { return }

# telepítés: programmappa, sablonok, ikon, adatmappa-mutató
$futo = Get-Process Bemeres -ErrorAction SilentlyContinue
if ($futo) { $futo | Stop-Process -Force; $futo | Wait-Process -Timeout 20 -ErrorAction SilentlyContinue }
# a regi telepites tartalmanak torlese tobb probalkozassal (a leallitott program fajljai meg par masodpercig zarolva
# lehetnek); magat a mappat nem toroljuk, mert egy nyitott Intezo-ablak vagy munkamappa zarolhatja
New-Item -ItemType Directory -Force $cel | Out-Null
for ($i = 0; $i -lt 15 -and (Get-ChildItem $cel -Force); $i++) {
    Get-ChildItem $cel -Force | Remove-Item -Recurse -Force -ErrorAction SilentlyContinue
    if (Get-ChildItem $cel -Force) { Start-Sleep 2 }
}
if (Get-ChildItem $cel -Force) { throw "A regi telepites nem torolheto (valami hasznalja): $cel" }
Copy-Item (Join-Path $munka "dist\GeodeziaTervezes\*") $cel -Recurse
if (-not (Test-Path (Join-Path $cel "GeodeziaTervezes.exe"))) { throw "A telepites hianyos: nincs GeodeziaTervezes.exe a $cel mappaban." }
Copy-Item (Join-Path $forras "sablon") (Join-Path $cel "sablon") -Recurse
Copy-Item (Join-Path $munka "geodezia_tervezes.ico") $cel
foreach ($f in "LICENSE", "LICENSE.hu.txt", "README.md", "HARMADIK_FELEK.md") { Copy-Item (Join-Path $forras $f) $cel }   # licenc (EUPL-1.2), harmadik felek
if (Test-Path (Join-Path $forras "tamogatas.dat")) { Copy-Item (Join-Path $forras "tamogatas.dat") $cel }   # a visszajelzés fogadócíme (helyi)
Set-Content (Join-Path $cel "adat_mappa.txt") $forras -Encoding utf8   # közös adatmappa a forrásmappával

# parancsikonok
# (az ékezetes név karakterkódokból áll össze, mert a Windows PowerShell 5.1 a BOM nélküli szkriptet ANSI-ként olvassa)
$nev = "Geod" + [char]0xE9 + "zia " + [char]0xE9 + "s Tervez" + [char]0xE9 + "s t" + [char]0xE1 + "mogat" + [char]0xF3 + " alkalmaz" + [char]0xE1 + "s"
$sh = New-Object -ComObject WScript.Shell
foreach ($hely in [Environment]::GetFolderPath("Desktop"), [Environment]::GetFolderPath("Programs")) {
    $l = $sh.CreateShortcut((Join-Path $hely "$nev.lnk"))
    $l.TargetPath = Join-Path $cel "GeodeziaTervezes.exe"; $l.WorkingDirectory = $cel
    $l.IconLocation = (Join-Path $cel "geodezia_tervezes.ico"); $l.Description = $nev
    $l.Save()
}
"Telepítve: $cel  ($([math]::Round((Get-ChildItem $cel -Recurse | Measure-Object Length -Sum).Sum/1MB)) MB)"
