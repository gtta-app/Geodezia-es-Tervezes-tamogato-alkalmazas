# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Élő kapcsolat a futó CAD-programmal (COM-felület, PowerShellen át – külön Python-könyvtár nem kell).

- kijeloles(): a CAD-programban kijelölt elemek átvétele (vonallánc, vonal, ív nélküli kör, pont, szöveg, blokk). Ha
  nincs előre kijelölt elem, a CAD-program kéri a kijelölést (Enter-rel zárul).
- rajzol(): elemek (kör, vonallánc, szöveg) berajzolása a nyitott rajzba, saját rétegekre és színnel, majd odanagyít –
  fájlmentés nélkül.
A program csak a megadott rétegekre rajzol; a rajz mentése a felhasználó döntése. A tesztek ugyanezt egy láthatatlan,
saját CAD-példányon futtatják (fajl= paraméter): ilyenkor a megadott rajzot nyitja meg, és a végén elmenti / bezárja."""
import json, os, subprocess, tempfile
from pathlib import Path

# a COM-azonosítók technikai nevek (a felületen nem jelennek meg)
CAD_COM_IDK = ("ZWCAD.Application", "AutoCAD.Application", "BricscadApp.AcadApplication", "GCAD.Application",
               "ICAD.Application")


class Hiba(Exception):
    pass


_FEJ = r"""
$ErrorActionPreference = 'Stop'
$idk = @(__IDK__)
$z = $null
$sajat = __SAJAT__
if ($sajat) {
  foreach ($a in $idk) { try { $z = New-Object -ComObject $a } catch { $z = $null }; if ($z) { break } }
  if (-not $z) { Write-Output 'NINCS_CAD'; exit 3 }
  Start-Sleep 3
  $d = $null
  for ($i = 0; $i -lt 5 -and -not $d; $i++) { try { $d = $z.Documents.Open('__FAJL__', $false) } catch { Start-Sleep 5 } }
  if (-not $d) { try { $z.Quit() } catch {}; Write-Output 'NYITAS_HIBA'; exit 2 }
} else {
  foreach ($a in $idk) { try { $z = [Runtime.InteropServices.Marshal]::GetActiveObject($a) } catch { $z = $null }; if ($z) { break } }
  if (-not $z) { Write-Output 'NINCS_CAD'; exit 3 }
  try { $d = $z.ActiveDocument } catch { $d = $null }
  if (-not $d) { Write-Output 'NINCS_RAJZ'; exit 4 }
}
function Pont($x, $y) { $p = New-Object 'double[]' 3; $p[0] = [double]$x; $p[1] = [double]$y; $p[2] = 0.0; return ,$p }
"""

_LAB = r"""
if ($sajat) {
  if ('__MENT__') { $d.SaveAs('__MENT__', 37) }
  $d.Close($false); try { $z.Quit() } catch {}
}
Write-Output 'OK'
"""

_KIJELOL = r"""
$ss = $null
if (-not $sajat) { try { $ss = $d.PickfirstSelectionSet } catch { $ss = $null } }
if (-not $ss -or $ss.Count -eq 0) {
  try { $d.SelectionSets.Item('GTTA_KIJELOLES').Delete() } catch {}
  $ss = $d.SelectionSets.Add('GTTA_KIJELOLES')
  if ($sajat -or __MIND__) { $ss.Select(5) }
  else { try { $d.Utility.Prompt("`nJelölje ki az átadandó elemeket, majd nyomjon Entert.`n") } catch {}; $ss.SelectOnScreen() }
}
$ki = New-Object System.Collections.ArrayList
for ($i = 0; $i -lt $ss.Count; $i++) {
  $e = $ss.Item($i)
  $n = [string]$e.ObjectName
  $o = @{ obj = $n; reteg = [string]$e.Layer }
  try {
    switch -Wildcard ($n) {
      '*Polyline' { $o.koord = @($e.Coordinates); $o.zart = [bool]$e.Closed
                    if ($n -like '*2dPolyline' -or $n -like '*3dPolyline') { $o.lepes = 3 } else { $o.lepes = 2 }; break }
      '*Line'     { $o.koord = @($e.StartPoint) + @($e.EndPoint); $o.lepes = 3; break }
      '*Point'    { $o.koord = @($e.Coordinates); $o.lepes = 3; break }
      '*Circle'   { $o.koord = @($e.Center); $o.lepes = 3; $o.r = [double]$e.Radius; break }
      '*MText'    { $o.koord = @($e.InsertionPoint); $o.lepes = 3; $o.szoveg = [string]$e.TextString; break }
      '*Text'     { $o.koord = @($e.InsertionPoint); $o.lepes = 3; $o.szoveg = [string]$e.TextString; break }
      '*BlockReference' { $o.koord = @($e.InsertionPoint); $o.lepes = 3; $o.nev = [string]$e.Name
                    try { $o.nev = [string]$e.EffectiveName } catch {}
                    try { $o.attr = @($e.GetAttributes() | ForEach-Object { [string]$_.TextString }) } catch {}; break }
    }
  } catch { $o.hiba = [string]$_ }
  [void]$ki.Add($o)
}
try { $ss.Delete() } catch {}
[IO.File]::WriteAllText('__KI__', (ConvertTo-Json @($ki) -Depth 6 -Compress), (New-Object Text.UTF8Encoding $false))
"""

_RAJZOL = r"""
$be = [IO.File]::ReadAllText('__BE__', [Text.Encoding]::UTF8) | ConvertFrom-Json
$ms = $d.ModelSpace
foreach ($r in $be.retegek) {
  try { $l = $d.Layers.Item($r.nev) } catch { $l = $d.Layers.Add($r.nev) }
  try { $l.Color = [int]$r.szin } catch {}
}
foreach ($e in $be.elemek) {
  $o = $null
  switch ($e.tipus) {
    'kor'       { $o = $ms.AddCircle((Pont $e.x $e.y), [double]$e.r) }
    'szoveg'    { $o = $ms.AddText([string]$e.szoveg, (Pont $e.x $e.y), [double]$e.magassag) }
    'vonallanc' { $k = New-Object 'double[]' ($e.pontok.Count * 2)
                  for ($i = 0; $i -lt $e.pontok.Count; $i++) { $k[2*$i] = [double]$e.pontok[$i][0]; $k[2*$i+1] = [double]$e.pontok[$i][1] }
                  $o = $ms.AddLightWeightPolyline($k); if ($e.zart) { $o.Closed = $true } }
  }
  if ($o) { $o.Layer = [string]$e.reteg }
}
if ($be.nagyit) { try { $z.ZoomWindow((Pont $be.nagyit[0] $be.nagyit[1]), (Pont $be.nagyit[2] $be.nagyit[3])) } catch {} }
try { $d.Regen(1) } catch {}
"""


def _futtat(torzs, fajl=None, ment=None, idotullepes=120):
    """A PowerShell-szkript futtatása. fajl: saját, láthatatlan CAD-példány ezzel a rajzzal (próbához)."""
    idk = ", ".join("'" + a + "'" for a in CAD_COM_IDK)
    s = (_FEJ.replace("__IDK__", idk).replace("__SAJAT__", "$true" if fajl else "$false")
         .replace("__FAJL__", str(fajl or "").replace("'", "''")) + torzs
         + _LAB.replace("__MENT__", str(ment or "").replace("'", "''")))
    kod = __import__("base64").b64encode(s.encode("utf-16-le")).decode("ascii")
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                            "-EncodedCommand", kod], capture_output=True, text=True, timeout=idotullepes,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except FileNotFoundError as e:
        raise Hiba("A CAD-kapcsolathoz a Windows PowerShell kell.") from e
    except subprocess.TimeoutExpired as e:
        raise Hiba("A CAD-program nem válaszolt időben (a kijelölést Enterrel kell lezárni).") from e
    ki = (r.stdout or "").strip()
    if "NINCS_CAD" in ki:
        raise Hiba("Nem fut COM-felülettel elérhető CAD-program. Indítsa el, és nyisson meg egy rajzot.")
    if "NINCS_RAJZ" in ki:
        raise Hiba("A CAD-programban nincs nyitott rajz.")
    if "NYITAS_HIBA" in ki:
        raise Hiba("A CAD-program nem nyitotta meg a rajzot.")
    if not ki.endswith("OK"):
        raise Hiba("A CAD-program hibát jelzett: " + ((r.stderr or ki).strip().splitlines() or ["ismeretlen"])[-1][:300])


def _pontok(o):
    k = [float(v) for v in (o.get("koord") or [])]
    lepes = int(o.get("lepes") or 2)
    return [(k[i], k[i + 1]) for i in range(0, len(k) - lepes + 1, lepes)]


def _elem(o):
    """A CAD-objektum leírása → egységes elem: tipus, reteg, pontok, (zart, szoveg, nev, r, attr)."""
    obj = o.get("obj", "")
    tip = ("vonallanc" if obj.endswith("Polyline") else "vonal" if obj.endswith("Line") else
           "pont" if obj.endswith("Point") else "kor" if obj.endswith("Circle") else
           "szoveg" if obj.endswith("Text") else "blokk" if obj.endswith("BlockReference") else "egyeb")
    e = {"tipus": tip, "reteg": o.get("reteg", ""), "pontok": _pontok(o)}
    for k in ("zart", "szoveg", "nev", "r"):
        if o.get(k) is not None:
            e[k] = o[k]
    if o.get("attr"):
        e["attr"] = list(o["attr"]) if isinstance(o["attr"], list) else [o["attr"]]
    return e


def kijeloles(fajl=None, mind=False, idotullepes=600):
    """A CAD-programban kijelölt elemek. Ha nincs előre kijelölés, a CAD-program kér egyet (Enter zárja).
    mind=True: a rajz minden eleme. fajl: saját, láthatatlan példány ezzel a rajzzal (próbához; mindent átvesz)."""
    ki = Path(tempfile.mkdtemp(prefix="cad_kij_")) / "elemek.json"
    _futtat(_KIJELOL.replace("__KI__", str(ki).replace("'", "''")).replace("__MIND__", "$true" if mind else "$false"),
            fajl=fajl, idotullepes=idotullepes)
    try:
        nyers = json.loads(ki.read_text(encoding="utf-8-sig") or "[]")
    except (OSError, ValueError) as e:
        raise Hiba(f"A kijelölés nem olvasható: {e}") from e
    if isinstance(nyers, dict):
        nyers = [nyers]
    return [_elem(o) for o in nyers if isinstance(o, dict)]


def vonalak(elemek):
    """A kijelölés vonalas elemei pontlistaként (vonallánc, vonal) – pl. nyomvonal-hosszhoz, érintettséghez."""
    return [e["pontok"] for e in elemek if e["tipus"] in ("vonallanc", "vonal") and len(e["pontok"]) >= 2]


def rajzol(elemek, retegek=None, nagyit=True, fajl=None, ment=None, tartalek=5.0):
    """Elemek berajzolása a nyitott rajzba. elemek: dict-ek – {'tipus': 'kor', 'x', 'y', 'r'} /
    {'tipus': 'szoveg', 'x', 'y', 'szoveg', 'magassag'} / {'tipus': 'vonallanc', 'pontok': [(x, y), …], 'zart'};
    mindegyiknél 'reteg'. retegek: {név: ACI-szín}. nagyit: a berajzolt elemekre nagyít."""
    if not elemek:
        return 0
    retegek = dict(retegek or {})
    for e in elemek:
        retegek.setdefault(e.get("reteg", "0"), 1)
    xs, ys = [], []
    for e in elemek:
        if e["tipus"] == "vonallanc":
            xs += [p[0] for p in e["pontok"]]
            ys += [p[1] for p in e["pontok"]]
        else:
            r = float(e.get("r") or e.get("magassag") or 0)
            xs += [e["x"] - r, e["x"] + r]
            ys += [e["y"] - r, e["y"] + r]
    be = {"retegek": [{"nev": n, "szin": int(s)} for n, s in retegek.items()],
          "elemek": [dict(e, pontok=[list(map(float, p)) for p in e.get("pontok", [])]) for e in elemek],
          "nagyit": [min(xs) - tartalek, min(ys) - tartalek, max(xs) + tartalek, max(ys) + tartalek] if nagyit else None}
    f = Path(tempfile.mkdtemp(prefix="cad_rajz_")) / "be.json"
    f.write_text(json.dumps(be, ensure_ascii=False), encoding="utf-8")
    _futtat(_RAJZOL.replace("__BE__", str(f).replace("'", "''")), fajl=fajl, ment=ment)
    return len(elemek)


def hibajelek(helyek, reteg="ELLENORZENDO", szin=1, r=3.0, magassag=1.5):
    """Hibahelyek (x, y, szöveg) → berajzolható elemek: piros kör + rövid felirat."""
    ki = []
    for x, y, s in helyek:
        ki.append({"tipus": "kor", "x": x, "y": y, "r": r, "reteg": reteg})
        if s:
            ki.append({"tipus": "szoveg", "x": x + r, "y": y + r, "szoveg": str(s)[:120], "magassag": magassag,
                       "reteg": reteg})
    return ki, {reteg: szin}
