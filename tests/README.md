# Tesztek

```
python tests\futtat.py          # alap tesztek (kb. 10–15 perc; ablakokat nyitnak, beavatkozás nem kell)
python tests\futtat.py ai       # a helyi AI-modellt igénylők
python tests\futtat.py kezi     # böngészőt / CAD-programot indítók
python tests\futtat.py t_vt     # egy (vagy több) megnevezett teszt
```

A futtató minden tesztet külön folyamatban indít, a felhasználói állapotfájl (`bemeres_app.json`) **ideiglenes
másolatával** (`BEMERES_ALLAPOT`), így a beállításokat nem módosítja. A kimenetek: `tests\<név>.kimenet.txt`,
az összesítő: `tests\utolso_futas.json`.

## Helyi mintaadatok (nincsenek a gitben)

Ügyféladatok, illetve nagy fájlok, ezért nem kerülnek verziókezelésbe. Ha hiányoznak, az érintett teszt
„kihagyva” jelzést kap.

| Hely | Tartalom | Tesztek |
|---|---|---|
| `tests\muszer_formatumok\` | valódi műszerfájlok (nyílt mintaállományok) | `t_valodi`, `t_valodi2`, `t_landxml` |
| `tests\dwg_dxf\` | `szentgal.dxf`, `2026_PT_029_K_Felsoegerszeg_LEAD_0617KZ.dxf` (a DWG-k CAD-programmal átalakítva) | kitűzés, keresztezés, védőtávolság |
| `proba_Tatabanya\`, `proba_Papa\` | valódi GNSS-mérések | bemérés, geodézia |
| `geodminta\` | jelkulcsminta, tatabányai alaptérkép | számozás |
| a `testsuttat.py` `SHP` útvonala | e-közmű csomagok (fotufj, nagykaracsony, 909283117 …) | e-közmű motor |
| a mintamappa mellett | referencia-átalakító (a referencia-DXF-hez) | `t_motor`, `t_hiszolg` |
| `%USERPROFILE%\Downloads\` | felhasználói minták (kitűzési listák, PDF-ek) | több teszt |

A `t_motor` és a `t_hiszolg` a beépített közműmotort a **referencia-átalakító kimenetével** veti össze; a
referencia-DXF-et első futáskor az átalakítóval elkészíti (`tests\ekozmu_munka\exe\`).
