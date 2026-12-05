# Geodézia és Tervezés támogató alkalmazás

<img src="docs/logo.png" alt="" width="128">

**[📖 Használati útmutató](docs/HASZNALATI_UTMUTATO.md)** · **[⬇ Letöltés (telepítő)](https://github.com/gtta-app/Geodezia-es-Tervezes-tamogato-alkalmazas/releases/latest)** · [Változások](VALTOZASOK.md)


Windows-alkalmazás földmérő és távközlési tervezői munkákhoz. A Python/Tkinter program telepíthető exe-ként is
elkészül. Induláskor a kezdőlapon a telepített modulok csempéi látszanak; a kiválasztott modul az egész ablakot
kitölti (F11: teljes képernyő), a „Kezdőlap” gombbal lehet visszalépni. Modulok:

- **Bemérési dokumentáció:** GNSS-mérésből teljes bemérési dokumentáció (jegyzőkönyv, koordinátajegyzék, DXF);
  GNSS-minőségszűrés és az elgépelt pontkódok javítása.
- **Geodéziai számítások:** tájékozás, sokszögvonal, metszések, hálózatkiegyenlítés, transzformáció,
  domborzatmodell, szöveges mérési és koordinátaállományok (.geo/.coo) olvasása és írása.
- **E-ING változás:** változási állomány (GML) és változási vázrajz az ingatlan-nyilvántartás E-ING (FTTR)
  rendszeréhez. Részletek: [docs/eing.md](docs/eing.md).
- **Kitűzés előkészítés:** tervrajzból (DXF/DWG) kitűzendő pontok, keresztező közművek, gáz-védőtávolság;
  egykattintásos kitűzési csomag sorszámozott pontkódokkal és terepi vázlattal.
- **Fotódokumentáció:** a terepi fényképek GPS-helye EOV-ban, párosítás a bemért pontokkal, fényképes melléklet.
- **Tervezés:** tervrajzból műszaki leírás (saját DOCX-mintába is), helyrajzi szám-érintettség (xlsx, DXF, KMZ),
  szelvényezett tervlapok papírterekkel, nyomtatási nézet (színes nyomvonal, fekete-fehér háttér, jelmagyarázat),
  élő kapcsolat a CAD-programmal.
- **e-közmű SHP → DXF:** az e-közmű adatszolgáltatás rétegezett DXF-be.
- **Utcakép:** a felhasználó saját API-kulcsával egy külső térképszolgáltató beágyazott utcaképét mutatja, és
  követi a CAD-program nézetét vagy egy megadott koordinátát.
- **PDF-szerkesztő:** oldalak kezelése, átalakítás, saját szöveg és aláíráskép elhelyezése, oldalszámozás,
  űrlapkitöltés, jelszavas védelem, tömörítés.
- **Dokumentum → MD.**
- **Beállítások (fogaskerék):** AI-kapcsolatok (helyi modell – OpenAI-kompatibilis szerver vagy saját /chat végpontú
  szerver –, illetve felhős modell API-kulccsal), modulok be/ki,
  cégadatok az iratokhoz, névjegy.

## Használati útmutató

A teljes, lépésenkénti útmutató: [docs/HASZNALATI_UTMUTATO.md](docs/HASZNALATI_UTMUTATO.md). A programban a **Súgó** (a kezdőlap alján, a modulok fejlécében és a Beállítások › Névjegy lapon) nyitja meg, nyomtatható formában; a kiadásokhoz HTML-változatként is letölthető.

## Visszajelzés, hibajelentés

A kezdőlap alján, a modulok fejlécében (ikon) és a Beállítások › Névjegy lapon érhető el. A jelentés a támogatási
címre (gttasupport@gmail.com) jut el:

- **Küldés:** közvetlenül, levelezőprogram nélkül (internet kell). A fogadó a jelentést levélben továbbítja.
- **Levelezőben:** a gépen beállított levelezőprogramban nyílik meg a kitöltött levél, melléklettel.
- **Szöveg másolása / Melléklet mentése:** bármely (webes) levelezőből elküldhető.

A diagnosztikai melléklet (verzió, Windows-verzió, bekapcsolt modulok, a hibanapló vége, kérésre az ablak képe) küldés
előtt megtekinthető és szerkeszthető. A program jelszót nem tárol, és a felhasználó tudta nélkül semmit nem küld.

## Futtatás forrásból (fejlesztőknek)

> A telepítővel telepített programhoz **semmit nem kell letölteni vagy telepíteni**: a telepítő mindent tartalmaz,
> a program Python nélkül fut. Ez a szakasz csak annak szól, aki a forráskódból szeretné futtatni vagy fejleszteni.

```powershell
python bemeres_app.py
```

A forrásból futtatáshoz szükséges Python-csomagok (mind ingyenes, nyílt forrású):

- ezdxf, numpy
- openpyxl, xlrd
- pypdfium2, pypdf, Pillow
- lxml, shapely

## Telepítő (csomag- és modulválasztással)

```powershell
powershell -ExecutionPolicy Bypass -File epites\telepito_epit.ps1
```

Az eredmény egyetlen fájl: `kiadas\GeodeziaTervezes_telepito_<verzió>.exe`. A varázsló lépései: licenc (EUPL-1.2)
elfogadása, a csomag kiválasztása (**Geodéziai csomag**: bemérés, geodéziai számítások, E-ING, kitűzés, fotódokumentáció;
**Tervezési csomag**: tervezés, e-közmű, utcakép; a PDF-szerkesztő és a Dokumentum → MD mindkettővel települ), a
modulok egyenkénti finomhangolása, a telepítés helye és a parancsikonok. Rendszergazdai jog nem kell:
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
  GeodeziaTervezes_telepito_<verzió>.exe --csendes --modulok geodezia [--cel MAPPA] [--nincs-parancsikon] [--nincs-regisztracio]
  ```

  Csomagnév (`geodezia`, `tervezes`) és / vagy modulnevek: `bemeres`, `geo`, `eing`, `kituzes`, `foto`, `tervezes`, `kozmu`,
  `utcakep`, `pdf`, `md`, vagy `mind`.
- A kiadások digitális aláírása a [Code signing policy](#code-signing-policy) szerint történik. Aláírás nélküli
  kiadásoknál első indításkor a Windows SmartScreen figyelmeztethet („További információ” → „Futtatás mindenképp”). A letöltött fájl a kiadás mellett lévő `.sha256`
  ellenőrzőösszeggel ellenőrizhető (`Get-FileHash <fájl> -Algorithm SHA256`); a programon belüli frissítésnél ez a
  figyelmeztetés nem jelenik meg.

Fejlesztői helyi telepítés (a forrásmappát használja adatmappaként):

```powershell
powershell -ExecutionPolicy Bypass -File epites\epit.ps1
```

## Frissítés

A program a hivatalos kiadási oldalról (GitHub Releases) keresi az új változatot: kérésre (Beállítások › Névjegy ›
„Frissítések keresése”), vagy induláskor naponta egyszer. Új változatnál a kezdőlapon értesítés jelenik meg; a
„Frissítés most” letölti a telepítőt, ellenőrzi az ellenőrzőösszegét (SHA-256), majd csendes módban, ugyanabba a
mappába, ugyanazokkal a modulokkal telepíti, és újraindítja a programot. A saját adatok megmaradnak.

## Tesztek

```powershell
python tests\futtat.py alap
```

## Code signing policy

Free code signing provided by [SignPath.io](https://about.signpath.io/), certificate by
[SignPath Foundation](https://signpath.org/).

A kiadott telepítő és program aláírását a SignPath Foundation tanúsítványa adja; a Windows ezért kiadóként a
„SignPath Foundation” nevet mutatja. A program szerzője és a forráskód tulajdonosa változatlanul Csóka Dávid; a licenc
EUPL-1.2.

- Csak a tároló forrásából, a GitHub saját gépein, automatikusan épített fájl kerül aláírásra
  (`.github/workflows/kiadas.yml`); minden kiadás aláírását külön, kézzel kell jóváhagyni.
- Szerzők (committers) és ellenőrzők (reviewers): [Csóka Dávid](https://github.com/gtta-app)
- Jóváhagyók (approvers): [Csóka Dávid](https://github.com/gtta-app)

### Adatvédelem (privacy policy)

Ez a program csak akkor küld adatot más számítógépes rendszerbe, ha a felhasználó az adott funkciót használja vagy bekapcsolja: frissítéskeresés (a kiadási oldal lekérdezése; kikapcsolható), utcakép (a felhasználó saját API-kulcsával), közúthálózat-letöltés a nyilvános térképadatbázisból, felhős AI (a felhasználó saját API-kulcsával) és a felhasználó által kezdeményezett visszajelzés. Ezeken kívül a program nem küld ki adatot a gépről.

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
