# Uj kiadas kozzetetele: telepito, ellenorzoosszeg, a nyilvanos tarolo frissitese, GitHub-kiadas.
# Futtatas (a C:\cld\app mappaban):  powershell -ExecutionPolicy Bypass -File epites\kiadas.ps1 [-ElsoKiadas] [-Proba]
#
# Elotte: a modulok.py VERZIO erteke legyen az uj verzio, es a VALTOZASOK.md tetejen legyen a hozza tartozo szakasz
# ("## <verzio> – <datum>"). A munkataroloban minden legyen commitolva.
#   -ElsoKiadas : a nyilvanos tarolo letrehozasa a GitHubon (egyszer kell).
#   -Proba      : mindent elokeszit, de semmit nem tolt fel.
param([switch]$ElsoKiadas, [switch]$Proba)
$ErrorActionPreference = "Stop"
$forras = Split-Path $PSScriptRoot -Parent
$nyilt  = Join-Path (Split-Path $forras -Parent) "bemeres_nyilt"
$gh = Join-Path $env:LOCALAPPDATA "Microsoft\WinGet\Packages\GitHub.cli_Microsoft.Winget.Source_8wekyb3d8bbwe\bin\gh.exe"
if (-not (Test-Path $gh)) { $gh = (Get-Command gh -ErrorAction SilentlyContinue).Source }
$env:PYTHONIOENCODING = "utf-8"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8          # a Python kimenete UTF-8
$adat = python -c "import sys; sys.path.insert(0, r'$forras'); import modulok as M; print(M.VERZIO); print(M.FRISSITES_TAROLO); print(M.NEV)"
$verzio, $tarolo, $nev = $adat[0].Trim(), $adat[1].Trim(), $adat[2].Trim()
"Kiadas: $verzio  ->  $tarolo"

# 1) ellenorzesek
$valtozatlan = git -C $forras status --porcelain
if ($valtozatlan) { throw "A munkataroloban commitolatlan valtozas van." }
$jegyzet = (python (Join-Path $PSScriptRoot "jegyzet.py") $verzio) -join "`n"
if (-not $jegyzet) { throw "A VALTOZASOK.md-ben nincs '## $verzio' szakasz." }

# 2) telepito es ellenorzoosszeg
& (Join-Path $PSScriptRoot "telepito_epit.ps1")
$ErrorActionPreference = "Stop"
$telepito = Join-Path $forras "kiadas\GeodeziaTervezes_telepito_$verzio.exe"
if (-not (Test-Path $telepito)) { throw "Nincs telepito: $telepito" }
$sha = (Get-FileHash $telepito -Algorithm SHA256).Hash.ToLower()
$shaFajl = "$telepito.sha256"
Set-Content -Path $shaFajl -Value "$sha  $(Split-Path $telepito -Leaf)" -Encoding ascii -NoNewline
"Telepito: $telepito`nSHA256: $sha"
$utmutato = Join-Path $forras "kiadas\Hasznalati_utmutato_$verzio.html"
python -c "import sys; sys.path.insert(0, r'$forras'); import sugo; sugo.html_keszit(r'$forras\docs\HASZNALATI_UTMUTATO.md', r'$utmutato')"
if (-not (Test-Path $utmutato)) { throw "Nem keszult el a HTML-utmutato." }

# 3) a nyilvanos tarolo: a munkatarolo aktualis allapota (csak a kovetett fajlok), uj commit
if (-not (Test-Path (Join-Path $nyilt ".git"))) { throw "Nincs nyilvanos tarolo: $nyilt" }
Get-ChildItem $nyilt -Force | Where-Object { $_.Name -ne ".git" } | Remove-Item -Recurse -Force
$tar = Join-Path $env:TEMP "gtta_kiadas.tar"
git -C $forras archive --format=tar -o $tar HEAD
tar -xf $tar -C $nyilt
Remove-Item $tar
git -C $nyilt add -A
$vanValtozas = git -C $nyilt status --porcelain
if ($vanValtozas) {
    git -C $nyilt -c user.name="Csóka Dávid" -c user.email="" commit -q --author="Csóka Dávid <>" -m "Kiadás: $verzio"
}
if (-not (git -C $nyilt tag -l "v$verzio")) { git -C $nyilt tag "v$verzio" }

if ($Proba) { "Proba: nincs feltoltes. Jegyzet:`n$jegyzet"; return }

# 4) feltoltes
if ($ElsoKiadas) {
    & $gh repo create $tarolo --public --description "$nev – geodéziai, E-ING és tervezési munkák (EUPL-1.2)" --source $nyilt --remote origin --push
} else {
    git -C $nyilt push origin HEAD
}
git -C $nyilt push origin "v$verzio"
$jegyzetFajl = Join-Path $env:TEMP "gtta_jegyzet.md"
Set-Content -Path $jegyzetFajl -Value "$jegyzet`n`nSHA256: $sha" -Encoding utf8
& $gh release create "v$verzio" $telepito $shaFajl $utmutato --repo $tarolo --title "$nev $verzio" --notes-file $jegyzetFajl
"Kesz: https://github.com/$tarolo/releases/tag/v$verzio"
