# Geodezia es Tervezes - a telepito (egyetlen exe, modulvalasztassal) megepitese.
# Futtatas:  powershell -ExecutionPolicy Bypass -File epites\telepito_epit.ps1 [-KeszProgram <mappa>] [-Munka <mappa>]
# Eredmeny:  <forras>\kiadas\GeodeziaTervezes_telepito_<verzio>.exe
# Lepesek: 1) a program PyInstaller-epitese (epit.ps1 -CsakEpites; -KeszProgram eseten kimarad, es a megadott - pl. mar
# alairt - programmappa kerul a csomagba), 2) a programcsomag (csomag.zip: program + sablonok + kozmuszabalyok + sugo + licencek), 3) a telepito
# varazslo onefile exe-je a beagyazott csomaggal.
param([string]$KeszProgram = "", [string]$Munka = (Join-Path $env:TEMP "bemeres_epites"))
$ErrorActionPreference = "Stop"
$forras = Split-Path $PSScriptRoot -Parent
$munka  = $Munka
$kiadas = Join-Path $forras "kiadas"
$env:EZDXF_DISABLE_C_EXT = "1"; $env:PYTHONIOENCODING = "utf-8"
$pyMappa = Split-Path (Get-Command python).Source -Parent
$tk = @()
if (Test-Path "$pyMappa\Library\bin\tk86t.dll") {
    $env:PATH = "$pyMappa\Library\bin;$env:PATH"
    $tk = @("--add-binary", "$pyMappa\Library\bin\tcl86t.dll;.", "--add-binary", "$pyMappa\Library\bin\tk86t.dll;.")
}

if ($KeszProgram) {
    $dist = (Resolve-Path $KeszProgram).Path
    New-Item -ItemType Directory -Force $munka | Out-Null
    python (Join-Path $PSScriptRoot "ikon.py") (Join-Path $munka "geodezia_tervezes.ico")
} else {
    & (Join-Path $PSScriptRoot "epit.ps1") -CsakEpites -Munka $munka
    $ErrorActionPreference = "Stop"
    $dist = Join-Path $munka "dist\GeodeziaTervezes"
}
if (-not (Test-Path (Join-Path $dist "GeodeziaTervezes.exe"))) { throw "Nincs kesz program: $dist" }

$csomag = Join-Path $munka "telepito\csomag.zip"
New-Item -ItemType Directory -Force (Split-Path $csomag) | Out-Null
python (Join-Path $PSScriptRoot "csomag.py") $dist $csomag
if ($LASTEXITCODE -ne 0) { throw "A csomag osszeallitasa nem sikerult." }
$verzio = (python -c "import sys; sys.path.insert(0, r'$forras'); import modulok; print(modulok.VERZIO)").Trim()
python (Join-Path $PSScriptRoot "verzio_info.py") (Join-Path $munka "verzio_telepito.txt") telepito

$ErrorActionPreference = "Continue"                             # a PyInstaller a stderr-re naploz
python -m PyInstaller --noconfirm --clean --onefile --windowed --name "GeodeziaTervezes_telepito_$verzio" --log-level WARN `
    --icon (Join-Path $munka "geodezia_tervezes.ico") --version-file (Join-Path $munka "verzio_telepito.txt") `
    --distpath $kiadas --workpath (Join-Path $munka "telepito\build") --specpath (Join-Path $munka "telepito") `
    --paths $forras @tk `
    --add-data "$csomag;." --add-data "$(Join-Path $munka 'geodezia_tervezes.ico');." `
    --hidden-import modulok --hidden-import eltavolito --hidden-import logo `
    --exclude-module numpy --exclude-module ezdxf --exclude-module lxml --exclude-module openpyxl `
    --exclude-module pypdfium2 --exclude-module shapely --exclude-module matplotlib `
    (Join-Path $PSScriptRoot "telepito.py")
if ($LASTEXITCODE -ne 0) { throw "A telepito epitese nem sikerult." }
$exe = Join-Path $kiadas "GeodeziaTervezes_telepito_$verzio.exe"
"Telepito: $exe  ($([math]::Round((Get-Item $exe).Length/1MB)) MB)"
