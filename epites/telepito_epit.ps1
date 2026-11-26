# Bemeres - a telepito (egyetlen exe, modulvalasztassal) megepitese.
# Futtatas:  powershell -ExecutionPolicy Bypass -File C:\cld\app\epites\telepito_epit.ps1
# Eredmeny:  C:\cld\app\kiadas\GeodeziaTervezes_telepito_<verzio>.exe
# Lepesek: 1) a program PyInstaller-epitese (epit.ps1 -CsakEpites), 2) a programcsomag (csomag.zip: program + sablonok +
# kozmuszabalyok + licencek), 3) a telepito varazslo onefile exe-je a beagyazott csomaggal.
# A csomag a program semleges alapsablonjait tartalmazza; a sajat sablonokat a felhasznalo tolti fel a programban.
$ErrorActionPreference = "Stop"
$forras = Split-Path $PSScriptRoot -Parent
$munka  = Join-Path $env:TEMP "bemeres_epites"
$kiadas = Join-Path $forras "kiadas"
$env:EZDXF_DISABLE_C_EXT = "1"; $env:PYTHONIOENCODING = "utf-8"
$conda  = Split-Path (Get-Command python).Source -Parent
$env:PATH = "$conda\Library\bin;$env:PATH"

& (Join-Path $PSScriptRoot "epit.ps1") -CsakEpites
$ErrorActionPreference = "Stop"
$dist = Join-Path $munka "dist\GeodeziaTervezes"
if (-not (Test-Path (Join-Path $dist "GeodeziaTervezes.exe"))) { throw "A programepites nem sikerult: $dist" }

$csomag = Join-Path $munka "telepito\csomag.zip"
New-Item -ItemType Directory -Force (Split-Path $csomag) | Out-Null
python (Join-Path $PSScriptRoot "csomag.py") $dist $csomag
if ($LASTEXITCODE -ne 0) { throw "A csomag osszeallitasa nem sikerult." }
$verzio = (python -c "import sys; sys.path.insert(0, r'$forras'); import modulok; print(modulok.VERZIO)").Trim()

$ErrorActionPreference = "Continue"                             # a PyInstaller a stderr-re naplóz
python -m PyInstaller --noconfirm --clean --onefile --windowed --name "GeodeziaTervezes_telepito_$verzio" --log-level WARN `
    --icon (Join-Path $munka "geodezia_tervezes.ico") `
    --distpath $kiadas --workpath (Join-Path $munka "telepito\build") --specpath (Join-Path $munka "telepito") `
    --paths $forras `
    --add-binary "$conda\Library\bin\tcl86t.dll;." --add-binary "$conda\Library\bin\tk86t.dll;." `
    --add-data "$csomag;." --add-data "$(Join-Path $munka 'geodezia_tervezes.ico');." `
    --hidden-import modulok --hidden-import eltavolito --hidden-import logo `
    --exclude-module numpy --exclude-module ezdxf --exclude-module lxml --exclude-module openpyxl `
    --exclude-module pypdfium2 --exclude-module shapely --exclude-module matplotlib `
    (Join-Path $PSScriptRoot "telepito.py")
if ($LASTEXITCODE -ne 0) { throw "A telepito epitese nem sikerult." }
$exe = Join-Path $kiadas "GeodeziaTervezes_telepito_$verzio.exe"
"Telepito: $exe  ($([math]::Round((Get-Item $exe).Length/1MB)) MB)"
