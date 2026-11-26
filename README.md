# Geodézia és Tervezés támogató alkalmazás

<img src="docs/logo.png" alt="" width="128">

Windows-alkalmazás földmérő és távközlési tervezői munkákhoz. A Python/Tkinter program telepíthető exe-ként is
elkészül. Induláskor a kezdőlapon a telepített modulok csempéi látszanak; a kiválasztott modul az egész ablakot
kitölti (F11: teljes képernyő), a „Kezdőlap” gombbal lehet visszalépni. Modulok:

- **Bemérési dokumentáció:** GNSS-mérésből teljes bemérési dokumentáció (jegyzőkönyv, koordinátajegyzék, DXF).
- **Geodéziai számítások:** tájékozás, sokszögvonal, metszések, hálózatkiegyenlítés, transzformáció,
  domborzatmodell, szöveges mérési és koordinátaállományok (.geo/.coo) olvasása és írása.
- **E-ING változás:** változási állomány (GML) és változási vázrajz az ingatlan-nyilvántartás E-ING (FTTR)
  rendszeréhez. Részletek: [docs/eing.md](docs/eing.md).
- **Kitűzés előkészítés:** tervrajzból (DXF/DWG) kitűzendő pontok, keresztező közművek, gáz-védőtávolság.
- **e-közmű SHP → DXF:** az e-közmű adatszolgáltatás rétegezett DXF-be.
- **Utcakép:** a felhasználó saját API-kulcsával egy külső térképszolgáltató beágyazott utcaképét mutatja, és
  követi a CAD-program nézetét vagy egy megadott koordinátát.
- **PDF-szerkesztő:** oldalak kezelése, átalakítás, saját szöveg és aláíráskép elhelyezése, oldalszámozás,
  űrlapkitöltés, jelszavas védelem, tömörítés.
- **Dokumentum → MD.**
- **Beállítások (fogaskerék):** AI-kapcsolatok (helyi modell – OpenAI-kompatibilis szerver vagy saját /chat végpontú
  szerver –, illetve felhős modell API-kulccsal), modulok be/ki,
  cégadatok az iratokhoz, névjegy.

## Visszajelzés, hibajelentés

A kezdőlap alján, a modulok fejlécében (ikon) és a Beállítások › Névjegy lapon érhető el. A jelentés a támogatási
címre (gttasupport@gmail.com) jut el:

- **Küldés:** közvetlenül, levelezőprogram nélkül (internet kell). A fogadó a jelentést levélben továbbítja.
- **Levelezőben:** a gépen beállított levelezőprogramban nyílik meg a kitöltött levél, melléklettel.
- **Szöveg másolása / Melléklet mentése:** bármely (webes) levelezőből elküldhető.

A diagnosztikai melléklet (verzió, Windows-verzió, bekapcsolt modulok, a hibanapló vége, kérésre az ablak képe) küldés
előtt megtekinthető és szerkeszthető. A program jelszót nem tárol, és a felhasználó tudta nélkül semmit nem küld.

## Futtatás forrásból

```powershell
python bemeres_app.py
```

Szükséges csomagok (mind ingyenes, nyílt forrású):

- ezdxf, numpy
- openpyxl, xlrd
- pypdfium2, pypdf, Pillow
- lxml, shapely

## Telepítő (modulválasztással)

```powershell
powershell -ExecutionPolicy Bypass -File epites\telepito_epit.ps1
```

Az eredmény egyetlen fájl: `kiadas\GeodeziaTervezes_telepito_<verzió>.exe`. A varázsló lépései: licenc (EUPL-1.2)
elfogadása, a szükséges modulok kiválasztása, a telepítés helye és a parancsikonok. Rendszergazdai jog nem kell:
alapból a `%LOCALAPPDATA%\Programs\GeodeziaTervezes` mappába telepít, és a Windows „Telepített alkalmazások” listájába a
felhasználó saját ágán regisztrál, onnan el is távolítható.

- A ki nem választott modul füle nem jelenik meg. Később újratelepítés nélkül bekapcsolható:
  Beállítások → Modulok.
- Frissítéskor a saját adatok megmaradnak (beállítások, cégadatok, aláírásképek, naplók). Eltávolításkor is
  megőrizhetők, és a következő telepítés visszaveszi őket.
- A telepítő a program semleges alapsablonjait tartalmazza. Saját irat- és rajzsablon a programban tölthető
  fel: Beállítások → Sablonok.
- Csendes telepítés:

  ```powershell
  GeodeziaTervezes_telepito_1.0.0.exe --csendes --modulok bemeres,geo,eing [--cel MAPPA] [--nincs-parancsikon] [--nincs-regisztracio]
  ```

  A modulnevek: `bemeres`, `geo`, `eing`, `kituzes`, `kozmu`, `utcakep`, `pdf`, `md` vagy `mind`.
- A telepítő nincs kódaláírással ellátva, ezért első indításkor a Windows SmartScreen figyelmeztethet
  („További információ” → „Futtatás mindenképp”).

Fejlesztői helyi telepítés (a forrásmappát használja adatmappaként):

```powershell
powershell -ExecutionPolicy Bypass -File epites\epit.ps1
```

## Frissítés

A program a hivatalos kiadási oldalról (GitHub Releases) keresi az új változatot: kérésre (Beállítások › Névjegy ›
„Frissítések keresése”), vagy induláskor naponta egyszer. Új változatnál a kezdőlapon értesítés jelenik meg; a
„Frissítés most” letölti a telepítőt, ellenőrzi az ellenőrzőösszegét (SHA-256), majd csendes módban, ugyanabba a
mappába, ugyanazokkal a modulokkal telepíti, és újraindítja a programot. A saját adatok megmaradnak.

### Új kiadás közzététele (karbantartóknak)

1. A `modulok.py` `VERZIO` értékét emeld meg (pl. `1.0.1`), és a `VALTOZASOK.md` tetejére írd be a változásokat
   (`## 1.0.1 – dátum`).
2. Commitold a változásokat.
3. Futtasd:

   ```powershell
   powershell -ExecutionPolicy Bypass -File epites\kiadas.ps1
   ```

   A szkript megépíti a telepítőt, kiszámolja az ellenőrzőösszegét, frissíti a nyilvános tárolót, címkét tesz
   rá, és létrehozza a GitHub-kiadást a telepítővel. A `-Proba` kapcsolóval csak előkészít, nem tölt fel.

## Tesztek

```powershell
python tests\futtat.py alap
```

## Licenc

Copyright (c) 2026 Csóka Dávid

A program az **Európai Unió Nyilvános Licence 1.2-es verziója (EUPL-1.2)** alatt használható, terjeszthető és
módosítható. A licencszöveg angolul a [LICENSE](LICENSE), magyar hiteles változatban a [LICENSE.hu.txt](LICENSE.hu.txt)
fájlban van. Az EUPL mind a 24 nyelvi változata egyformán hiteles. Az EUPL-lel kompatibilis licencek listáját a
licenc függeléke tartalmazza; ilyen többek között a GPL-2.0/3.0, az LGPL, a MPL-2.0 és az EPL.

A program a licencben meghatározott módon, **szavatosság nélkül** érhető el (EUPL 7. és 8. cikk). A földmérési
munkarészek (változási állomány, változási vázrajz, bemérési dokumentáció) szakmai tartalmáért és
jogszabályszerűségéért az azokat aláíró szakember felel.

### Harmadik felek

- **Összetevők:** a felhasznált nyílt forrású összetevők és licenceik a [HARMADIK_FELEK.md](HARMADIK_FELEK.md)
  fájlban vannak.
- **E-ING séma és kódlisták:** a Földhivatali Portálon közzétett hivatalos műszaki leírásból származnak
  (`eing/sema/`, `eing/eing_kodok.json`), forrásmegjelöléssel.

### Ami nincs a tárolóban

- **Sablonok:** a tárolóban nincs senki mintájából készült irat vagy rajz. A program semleges alapsablonokat állít
  elő (`sablonok.py`): négy Word-iratot helyőrzőkkel, és egy rajzsablont saját, egyszerű jelkulcsokkal.
  - Mindenki a saját mintáját töltheti fel: Beállítások → Sablonok. Ehhez nem kell AI.
  - Word-iratnál a felhasználó megadja, milyen szövegek állnak a mintájában (település, munkaszám, cégnév…), és a
    program ezeket `{{mező}}` helyőrzőkre cseréli.
  - Rajznál a rétegek, blokkok, stílusok és a papírtér maradnak meg, a hiányzó jelkulcsok pótlódnak.
  - A saját sablonok az adatmappa `sablon_sajat` mappájában vannak.
  - Az ajánlott jelkulcsok saját rajzsablonként tölthetők be; a program nem terjeszti őket.
- **Céges adatok:** a `sablon/ceg.json` gépenként készül, és a Beállítások → Cégadatok lapon szerkeszthető.
- **Aláírás- és bélyegzőképek:** a saját sablonokban maradnak. Az alapsablonokhoz a
  `sablon/kepek/<sablon>_<képnév>.png` fájlokba tehetők, gépenként.
- **Külső tesztminták:** a valódi mintaállományokat igénylő tesztek kimaradnak, ha a minták nincsenek meg.
- **Ügyféladatok** (mérések, tervek, e-közmű csomagok): csak helyben.
