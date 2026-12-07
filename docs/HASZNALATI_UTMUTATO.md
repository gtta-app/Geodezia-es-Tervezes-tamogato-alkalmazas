# Geodézia és Tervezés támogató alkalmazás – Használati útmutató

Ez az útmutató a program felhasználóinak (földmérőknek, tervezőknek és munkatársaiknak) szól. Lépésről lépésre
bemutatja a telepítést, a beállításokat és minden modul használatát. A gombok, menük és mezők neve „idézőjelben”,
pontosan úgy szerepel, ahogy a programban látszik.

## Bevezetés

### Mire jó a program?

A program egyetlen Windows-alkalmazásban gyűjti össze a földmérési és távközlési tervezői munka gyakori feladatait:

| Modul | Mire való |
|---|---|
| Bemérési dokumentáció | GNSS-mérésből bemérési rajz (DXF), jegyzőkönyv, nyilatkozat, műszaki leírás és koordinátajegyzék |
| Geodéziai számítások | tájékozás, sokszögvonal, pontkapcsolások, hálózatkiegyenlítés, transzformáció, domborzatmodell, dokumentáció |
| E-ING változás | változási állomány (GML), változási vázrajz és területkimutatás az ingatlan-nyilvántartás E-ING (FTTR) rendszeréhez, CAD-szerű rajzlappal |
| Kitűzés előkészítés | tervrajzból (DXF/DWG) kitűzendő pontok, keresztező közművek, védőtávolság-pontok |
| e-közmű SHP → DXF | az e-közmű adatszolgáltatás rétegezett DXF-be alakítása |
| Utcakép | utcaszintű kép a CAD-program aktuális nézetéhez vagy egy megadott koordinátához |
| PDF-szerkesztő | oldalak kezelése, átalakítás, szöveg és aláíráskép, számozás, űrlap, jelszavas védelem, tömörítés |
| Dokumentum → MD | PDF, szövegszerkesztő-, táblázat- és képfájlok átalakítása Markdown szöveggé |
| Fotódokumentáció | terepi fényképek helye (GPS) EOV-ban, párosítás a bemért pontokkal, fényképes melléklet (PDF, DOCX) és fotójelek a rajzba |
| Tervezés | tervrajzból műszaki leírás, helyrajzi szám-érintettség (táblázat, DXF, KMZ), szelvényezett tervlapok, élő CAD-kapcsolat |

A modulok két csomagba rendezve telepíthetők: **Geodéziai csomag** (Bemérési dokumentáció, Geodéziai számítások,
E-ING változás, Kitűzés előkészítés, Fotódokumentáció) és **Tervezési csomag** (Tervezés, e-közmű SHP → DXF, Utcakép). A közös
eszközök (PDF-szerkesztő, Dokumentum → MD) bármelyik csomaggal települnek.

A program a munkát segíti, de nem helyettesíti a szakember döntését. A földmérési munkarészek (változási állomány,
változási vázrajz, bemérési dokumentáció) szakmai tartalmáért és jogszabályszerűségéért az azokat aláíró szakember felel.

### Rendszerkövetelmény

- Windows 10 vagy Windows 11, 64 bites változat.
- Rendszergazdai jog **nem** kell: a program a felhasználó saját mappájába települ.
- Internet csak néhány funkcióhoz kell: frissítéskeresés, felhős AI-modell, utcakép, visszajelzés közvetlen küldése,
  az E-ING felületének megnyitása.
- Egyes funkciókhoz a gépen lévő más program kell (ezek nélkül a program többi része működik):
  - DWG-rajz beolvasásához COM-felülettel elérhető CAD-program (Kitűzés előkészítés);
  - a Geodéziai számítások dokumentációjának PDF-változatához olyan irodai szövegszerkesztő, amely .docx-ből PDF-et tud
    menteni;
  - beszkennelt dokumentumok szövegfelismeréséhez a Windows beépített szövegfelismerője, magyar nyelvi csomaggal.

> **Tipp:** A program semmilyen adatot nem küld ki a gépről, kivéve, ha Ön kifejezetten bekapcsolja a felhős AI-modellt,
> az utcaképet, vagy elküld egy visszajelzést.

## Telepítés

A program egyetlen telepítőfájlként érkezik: `GeodeziaTervezes_telepito_<verzió>.exe`.

### A telepítő varázsló lépései

1. **Üdvözöljük.** Rövid ismertető a programról és a telepítőcsomag méretéről. Kattintson a „Tovább >” gombra.
2. **Licencszerződés.** A program az Európai Unió nyílt forráskódú licence (EUPL-1.2) alatt érhető el. Olvassa el,
   jelölje be az „Elfogadom a licencszerződés feltételeit” négyzetet, majd „Tovább >”.
3. **Csomagok és modulok.** Válassza ki a csomagot: „Geodéziai csomag”, „Tervezési csomag”, vagy mindkettőt. A csomag
   bejelölése bekapcsolja a moduljait és a közös eszközöket (PDF-szerkesztő, Dokumentum → MD); alatta a modulok
   egyenként is ki-be kapcsolhatók. A „Mind” és az „Egyik sem” gomb mindet be- vagy kikapcsolja. A Beállítások
   (AI-kapcsolatok, cégadatok) mindig elérhetők.
4. **Telepítés helye.** Alapértelmezés: `%LOCALAPPDATA%\Programs\GeodeziaTervezes`. Másik mappát a „Tallózás…” gombbal
   választhat (üres vagy új mappa legyen). Itt kapcsolható ki a „Parancsikon az Asztalon” és a „Parancsikon a Start
   menüben”. A lap mutatja a szükséges és a szabad helyet. Kattintson a „Telepítés” gombra.
5. **Telepítés.** „A program telepítése folyamatban…” – a sáv a haladást mutatja.
6. **Kész.** Megjelenik a mappa és a telepített modulok listája. „A program indítása” bejelölve hagyva a „Befejezés”
   gomb elindítja a programot.

A ki nem választott modul nem jelenik meg a kezdőlapon, de később újratelepítés nélkül bekapcsolható:
Beállítások › Modulok.

A telepítő a Windows „Telepített alkalmazások” listájába is felveszi a programot (a felhasználó saját ágán), onnan
is eltávolítható.

> **Figyelem:** Ha a célmappából éppen fut a program, a telepítő figyelmeztet: „A program fut ebből a mappából. Kérjük,
> zárja be előbb.” Zárja be a programot, és lépjen tovább.

### SmartScreen-figyelmeztetés

A telepítő nincs kódaláírással ellátva, ezért a böngészőből letöltött telepítő első indításakor a Windows SmartScreen
figyelmeztethet („A Windows megvédte a számítógépet”). Ez nem hibát jelent, csak azt, hogy a fájlnak nincs aláírása.
Ilyenkor:

1. Kattintson a „További információ” feliratra.
2. Ellenőrizze, hogy a fájl neve `GeodeziaTervezes_telepito_<verzió>.exe`.
3. Kattintson a „Futtatás mindenképp” gombra.

A fájl sértetlensége ellenőrizhető: a kiadási oldalon a telepítő mellett ott az ellenőrzőösszeg
(`…exe.sha256`). PowerShellben:

```powershell
Get-FileHash .\GeodeziaTervezes_telepito_<verzió>.exe -Algorithm SHA256
```

A kiírt érték egyezzen a `.sha256` fájlban lévővel.

A programon belüli frissítés (Frissítés most) ezt a figyelmeztetést nem váltja ki: a program maga tölti le és
ellenőrzi a telepítőt (ellenőrzőösszeggel), majd elindítja.

Ha a gépen be van kapcsolva az **Intelligens alkalmazásvezérlés** (Windows-biztonság › Alkalmazás- és
böngészővezérlés), az aláírás nélküli programot a Windows nem engedi elindítani, és ezt a figyelmeztetésből sem lehet
megkerülni. Ilyenkor a gép kezelőjével kell egyeztetni.

> **Tipp:** Csak megbízható helyről (a hivatalos kiadási oldalról vagy a munkahelyi rendszergazdától) kapott telepítőt
> futtasson.

### Csendes telepítés (párbeszéd nélkül)

Tömeges vagy próbatelepítéshez a telepítő parancssorból, ablak nélkül is futtatható:

```
GeodeziaTervezes_telepito_<verzió>.exe --csendes --modulok geodezia [--cel MAPPA] [--nincs-parancsikon] [--nincs-regisztracio] [--indit]
```

| Kapcsoló | Jelentés |
|---|---|
| `--csendes` | telepítés párbeszédablak nélkül |
| `--modulok` | csomag (`geodezia`, `tervezes`) és / vagy modulok vesszővel: `bemeres`, `geo`, `eing`, `kituzes`, `foto`, `tervezes`, `kozmu`, `utcakep`, `pdf`, `md`, vagy `mind` (alapértelmezés: mind). A csomagnév a csomag moduljait és a közös eszközöket jelenti |
| `--cel MAPPA` | a telepítési mappa (alapértelmezés: `%LOCALAPPDATA%\Programs\GeodeziaTervezes`) |
| `--nincs-parancsikon` | nem készül parancsikon az Asztalon és a Start menüben |
| `--nincs-regisztracio` | nem kerül a „Telepített alkalmazások” listájába |
| `--indit` | a telepítés után elindítja a programot |

A csendes telepítés kilépési kódja 0, ha sikerült, és 1, ha hiba történt (a hiba szövegét a parancssorba írja).

## Frissítés

A program maga keresi és telepíti az új változatot; a saját adatok (beállítások, cégadatok, sablonok, aláírásképek,
naplók) a frissítés után is megmaradnak.

### Kézi keresés

1. Kattintson a kezdőlap alján a **„Frissítések keresése”** feliratra, vagy egy modulban a fejléc jobb oldalán a
   frissítés ikonra (két körbeforgó nyíl). Ugyanez a Beállítások › Névjegy lapon is megtalálható.
2. A keresés a háttérben fut (a felirat ilyenkor „Keresés…”).
3. Ha a program naprakész, ezt írja ki: „A program naprakész (<verzió>).” Ha van újabb, „Új változat érhető el:
   <verzió>”, és megnyílik a „Frissítés” ablak a kiadás leírásával.
4. A „Frissítés most” gombbal a program a hivatalos kiadási oldalról letölti az új telepítőt (haladásjelzővel), majd
   elindítja. A program bezárul, a telepítő ugyanabba a mappába, ugyanazokkal a modulokkal frissít, végül a program
   újraindul. A „Később” gomb bezárja az ablakot.

### Automatikus keresés

A Névjegy lapon az „Új változat keresése induláskor és futás közben 6 óránként” négyzet (alapból bekapcsolva)
esetén a program minden induláskor, és ha nyitva marad, 6 óránként a háttérben keres (sikertelen keresés – pl. nincs
internet – után egy óra múlva újra). Ha talál újabb változatot, a kezdőlap tetején megjelenik az „Új változat érhető
el” értesítés a „Frissítés most” gombbal (a ✕ bezárja), és a modulok felső sávjában, a frissítés ikonja mellett is
ott áll: „Új változat: … – frissítés” (kattintásra a frissítés ablaka nyílik meg). A Névjegy lapon látszik az utolsó
keresés ideje és eredménye; az automatikus keresés hibái a program hibanaplójába kerülnek.

> **Tipp:** A program semmit nem tölt le és nem telepít az Ön jóváhagyása nélkül. A letöltött telepítőt az
> ellenőrzőösszege alapján ellenőrzi, és eltérés esetén nem futtatja. Ha a frissítés közben hiba történik, a korábbi
> telepítés érintetlen marad.

> **Figyelem:** Ha a program nem a telepítővel került a gépre, helyben nem frissíthető: ilyenkor a gomb „Kiadási oldal
> megnyitása” feliratú, és a böngészőben a kiadási oldal nyílik meg. Sikertelen frissítéskor a részletek a
> `%TEMP%\GeodeziaTervezes_frissites.log` fájlban vannak.

## Eltávolítás

Két módon indítható:

- Windows Gépház › Alkalmazások › Telepített alkalmazások › „Geodézia és Tervezés támogató alkalmazás” › Eltávolítás;
- a programban: Beállítások › Névjegy › „Eltávolítás…” (csak a telepítővel feltett példánynál látszik).

A megerősítő ablakban:

1. Döntse el, bejelölve hagyja-e a „Saját adataim megtartása (beállítások, cégadatok, aláírásképek, naplók, kulcsok) –
   egy későbbi telepítés visszaveszi őket” négyzetet.
2. Kattintson az „Eltávolítás” gombra (vagy a „Mégse” gombra).

A megtartott adatok a `%LOCALAPPDATA%\GeodeziaTervezes\mentett` mappába kerülnek; egy későbbi telepítés automatikusan
visszaveszi őket.

Parancssorból: `GeodeziaTervezes.exe --eltavolitas [--csendes] [--adatokkal]` – az `--adatokkal` a saját adatokat is
törli.

## Első indítás

### A kezdőlap

Induláskor a kezdőlap jelenik meg: fent a program neve és verziószáma, középen a bekapcsolt modulok csempéi (rövid
leírással). A csempék sorrendje:

1. Bemérési dokumentáció
2. Geodéziai számítások
3. E-ING változás
4. Kitűzés előkészítés
5. e-közmű SHP → DXF
6. Utcakép
7. PDF-szerkesztő
8. Dokumentum → MD

Ha csak egy modul van bekapcsolva, a program induláskor rögtön azt nyitja meg.

A kezdőlap alján bal oldalt a téma-kapcsoló és a „Beállítások”, jobb oldalt a „Visszajelzés, hibajelentés” és a
„Súgó” hivatkozás található.

### Modul megnyitása és visszalépés

1. Kattintson a kívánt modul csempéjére. A modul az egész ablakot kitölti (az ablak teljes méretre vált).
2. Fent egy keskeny sáv látszik: bal oldalt a „Kezdőlap” gomb, mellette a modul neve; jobb oldalt ikonok (az egérmutató
   alatt megjelenik a nevük): „Teljes képernyő (F11)”, „Beállítások”, „Súgó (használati útmutató)” és
   „Visszajelzés, hibajelentés”.
3. A „Kezdőlap” gombbal visszatérhet a csempékhez. A modul állapota (betöltött fájlok, kitöltött mezők) a program
   futása alatt megmarad.

### Teljes képernyő

Az **F11** billentyű (vagy a sáv teljes képernyő ikonja) be- és kikapcsolja a teljes képernyős nézetet. Az E-ING
rajzlapján is az F11 (vagy a „Képernyő” kapcsoló) vált vissza; az Esc ott nem lép ki a teljes képernyőből.

### Téma (világos / sötét)

A kezdőlap bal alsó sarkában lévő téma-kapcsolóval a program világos és sötét megjelenés között vált. A választást
megjegyzi, a következő indításkor is az marad.

### Indítás parancssorból

A program egy modullal és fájllal közvetlenül is indítható (például fájltársításhoz vagy parancsikonhoz):

| Parancs | Hatás |
|---|---|
| `GeodeziaTervezes.exe --geo [állományok]` | Geodéziai számítások, a megadott állományok betöltésével |
| `GeodeziaTervezes.exe --eing [adatszolgaltatas.gml]` | E-ING változás, a megadott GML megnyitásával |
| `GeodeziaTervezes.exe --kituzes [rajz.dxf vagy .dwg]` | Kitűzés előkészítés, a rajz betöltésével |
| `GeodeziaTervezes.exe --kozmu [csomag…]` | e-közmű SHP → DXF, a csomagok felvételével |
| `GeodeziaTervezes.exe --utcakep` | Utcakép |
| `GeodeziaTervezes.exe --pdf [fájl.pdf]` | PDF-szerkesztő, a fájl megnyitásával |
| `GeodeziaTervezes.exe --md [fájlok…]` | Dokumentum → MD, a fájlok felvételével |
| `GeodeziaTervezes.exe --ai` | Beállítások |
| `GeodeziaTervezes.exe --eltavolitas` | eltávolítás (lásd fent) |

## Beállítások

A Beállítások a kezdőlap alján lévő „Beállítások” hivatkozással vagy a modulok fejlécének fogaskerék ikonjával nyílik.
Öt lapja van: AI-kapcsolatok, Modulok, Cégadatok, Sablonok, Névjegy.

### AI-kapcsolatok

Az AI (mesterséges intelligencia) a programban **nem kötelező**. Néhány szöveges segédfeladatot végez: ismeretlen mérési
kódok besorolására tesz javaslatot, összefoglalót ír, rétegneveket sorol be, ellenőrzési hibákat magyaráz, dokumentumot
foglal össze. A geometria, a számítások, a területek és az iratok tartalma minden esetben determinisztikus, AI nélkül
készül; az AI javaslatait mindig Önnek kell jóváhagynia.

> **Tipp:** Amíg nincs AI bekötve, a program nem mutat AI-gombokat, -paneleket vagy „nem fut” jelzést: minden funkció a
> beépített, szabályalapú megoldással működik (a hibák magyarázata beépített teendőlistával, a változás leírása
> sablonból, a szöveges parancsok kulcsszavak alapján). Ha itt beköt egy helyi vagy felhős modellt, az AI-elemek
> azonnal megjelennek.

A lap négy részből áll.

#### Helyi modell (a gépen fut, semmi nem megy ki)

A helyi modell az Ön gépén (vagy a helyi hálózaton) futó nyelvi modell. A típusa:

| Választás | Mikor válassza |
|---|---|
| „OpenAI-kompatibilis helyi szerver” | a helyi modellszerver a szabványos, OpenAI-kompatibilis csevegő-felületet (`/v1/chat/completions`) nyújtja |
| „Egyszerű saját szerver (/chat végpont)” | a szerver egyszerű `/chat` végponttal működik (kérés: prompt, system, max_tokens, temperature; válasz: text; állapot: `/health`) |
| „Nincs helyi modell” | nem használ helyi modellt |

Beállítás lépésenként:

1. Válassza ki a típust.
2. „Cím (URL)”: a szerver címe, például `http://127.0.0.1:8000`.
3. „Modell”: a modell neve. OpenAI-kompatibilis szervernél a „Lekérés” gomb lekérdezi a szerveren elérhető modelleket.
4. „Indítóparancs” (nem kötelező): ha megadja, a program szükség esetén maga indítja el a szervert (és hiba után egyszer
   újraindítja).
5. „Kapcsolat próbája”: rövid próbakérdést küld; siker esetén „Működik ✔” és a válaszidő látszik.
6. „Szerver indítása”: kézzel elindítja a szervert az indítóparanccsal. Ha nincs indítóparancs, ezt írja ki: „Nincs
   indítóparancs megadva – a szervert kézzel kell elindítani.”

#### Felhős modell (saját API-kulccsal)

Felhős modellt bármely szolgáltatótól használhat, a saját API-kulcsával.

1. „Felület”: a szolgáltató által használt protokoll:
   - „OpenAI-kompatibilis felület (a legtöbb szolgáltató és átjáró)” – ennél a címet kötelező megadni;
   - „Messages-felület”;
   - „generateContent-felület”.
2. „Cím (URL)”: a szolgáltató vagy átjáró címe (például `https://…/v1`). A Messages- és a generateContent-felületnél
   elhagyható: üresen a felület alapértelmezett címe érvényes.
3. „Modell”: a modell neve, ahogy a szolgáltató dokumentációjában szerepel.
4. „API-kulcs”: írja be a kulcsot (a „mutat” négyzettel láthatóvá tehető), majd „Kulcs mentése”.
5. „Kulcs próbája”: próbakérést küld; siker esetén „A kulcs működik ✔”.
6. Jelölje be a „Felhős modell engedélyezése” négyzetet. Enélkül a program semmit nem küld a felhőbe.

A „Kulcs törlése” gomb megerősítés után törli a tárolt kulcsot.

> **Figyelem – adatvédelem:** Bekapcsolt felhős modellnél az AI-feladatok adatai (mérési kódok, jelentések,
> dokumentumszöveg) a kiválasztott szolgáltató szervereire kerülnek. Ügyféladatot csak akkor küldjön ki, ha ezt a
> megbízó és a szolgáltató feltételei megengedik.

Az API-kulcs a Windows felhasználói titkosításával védve tárolódik (`%APPDATA%\GeodeziaTervezes\api_kulcs.bin`); csak
ugyanaz a Windows-felhasználó tudja visszafejteni, sima szövegként sehová nem kerül. A kulcs a `BEMERES_AI_KULCS`
környezeti változóban is megadható.

#### Használat

| Mód | Jelentés |
|---|---|
| „Helyi modell dolgozik, a felhős modell ellenőriz (ajánlott)” | a tömeges, egyszerű feladatokat a helyi modell végzi; ha engedélyezett, a felhős modell ellenőrzi |
| „Csak helyi modell” | semmilyen adat nem hagyja el a gépet |
| „Csak felhős modell” | minden AI-feladat a felhőben fut (internet kell) |

#### Próba

Írjon be egy kérdést (alapból: „Sorold be egy szóval: „KPE védőcső vége””), és kattintson a „Kérdés a beállított
AI-tól” gombra. A válasz alatta jelenik meg, a felhasznált modell megnevezésével.

> **Tipp:** Hosszú szöveg összefoglalásához (Dokumentum → MD) OpenAI-kompatibilis helyi modell vagy engedélyezett
> felhős modell kell; az egyszerű /chat szerver erre nem elég.

### Modulok

A „Bekapcsolt modulok” részben modulonként egy jelölőnégyzet és egy rövid leírás áll.

1. Kapcsolja be vagy ki a kívánt modulokat (a „Mind” gomb mindet bekapcsolja).
2. Kattintson az „Alkalmaz” gombra. A változás azonnal érvényes: a kikapcsolt modul csempéje eltűnik a kezdőlapról.

Legalább egy modulnak bekapcsolva kell maradnia. A választás a program mappájában, a `modulok.json` fájlban tárolódik.

### Cégadatok

„A cég és a közreműködők adatai (a bemérési iratok helyőrzőibe kerülnek)”. Ezek az adatok kerülnek az iratsablonok
mezőibe.

| Mező | Megjegyzés |
|---|---|
| Cégnév | pl. Minta Mérnöki Kft. |
| Székhely | irányítószám, település, utca, házszám |
| Fejléc-név | üresen: a cégnév nagybetűvel |
| Keltezés helye | üresen: a székhely települése |
| Megrendelő | |
| Beruházó | név és cím |
| Bemérést végezte | |
| Szerkesztette | |
| Földmérő ig. száma | a bemérő földmérő igazolványszáma |
| Minőségtanúsító | |
| Kamarai szám | a minőségtanúsító kamarai száma |
| Mérőműszer | pl. GNSS vevő típusa |
| Műszer gyári száma | |

A „Mentés” gomb a `sablon\ceg.json` fájlba ír. Az „Aláírásképek mappája” gomb megnyitja azt a mappát, ahová az
alapsablonokhoz tartozó aláírás- és bélyegzőképek tehetők, `<sablon>_<kép>.png` néven.

### Sablonok

A program semleges alapsablonokkal dolgozik. Helyettük feltöltheti a saját mintáját – azt az iratot vagy rajzot,
amilyen eredményt szeretne. Ehhez nem kell AI.

A táblázat sablononként mutatja, melyik van használatban („saját” vagy „alap”), és a részleteket (mezők száma,
ismeretlen mezők, hiányzó blokkok). A sablonok:

- Bemérési jegyzőkönyv (.docx)
- Bemérési nyilatkozat (.docx)
- Műszaki leírás (.docx)
- Koordinátajegyzék (.docx)
- Rajzsablon (DXF)

Alul „A kiválasztott sablon követelményei és ellenőrzése” rész mutatja a kötelező és ajánlott mezőket, és hogy a
használt sablon megfelel-e (✓ rendben, ✗ hiba, ! figyelmeztetés).

#### Saját irat-minta (.docx) feltöltése mezőjelöléssel

1. A táblázatban jelölje ki a cserélendő sablont (például „Bemérési jegyzőkönyv”).
2. Kattintson a „Saját minta feltöltése…” gombra, és válassza ki a .docx fájlt. (A régi .doc formátumot előbb mentse
   .docx-ként.)
3. Megnyílik a „Mezők megjelölése” ablak. Bal oldalt a minta szövege látszik, jobb oldalt a kérdés: „Mi áll a mintában
   az egyes adatok helyén?”
4. Minden adathoz (település, munkaszám, cégnév, kelt stb.) másolja be **pontosan** azt a szöveget, ami a mintájában
   szerepel. Például ha a mintában „Tatabánya” áll a település helyén, a Település mezőbe írja: `Tatabánya`.
   - A mező mellett azonnal látszik, hányszor fordul elő a szöveg a mintában („3×”), vagy „nincs!”, ha egyszer sem.
   - A `*` a kötelező, a `+` az ajánlott mezőket jelöli.
   - Az üresen hagyott mező nem cserélődik.
5. Koordinátajegyzéknél a program jelzi, talált-e koordinátatáblát. A táblázat egyik sorának első cellájában egy egész
   számnak (pontszám, pl. `1`) kell állnia: a program ezt a sort ismétli pontonként (pontszám, Y, X, M, jelleg –
   legalább 5 cella).
6. Kattintson a „Mentés saját sablonként” gombra. A program a megadott szövegeket `{{mező}}` helyőrzőkre cseréli (a
   formázás megmarad), és kiírja, melyik mező hányszor került be, illetve mi nem található a mintában.
7. Ha a sablon nem felel meg mindenben, a program figyelmeztet, és felsorolja a hiányokat.

> **Tipp:** Ha a mintájában már `{{mező}}` alakú helyőrzők vannak, azok változatlanul megmaradnak.

#### Rajzsablon (DXF) feltöltése

1. Jelölje ki a „Rajzsablon (DXF)” sort, és kattintson a „Saját minta feltöltése…” gombra.
2. Válasszon DXF-fájlt (R2000 vagy újabb). DWG-t előbb a CAD-programban mentsen DXF-ként.
3. A program megtartja a rétegeket, vonaltípusokat, szövegstílusokat, blokkokat és a papírteret, a rajzi tartalmat
   törli. A bemérési rajzhoz szükséges, de hiányzó blokkokat (jelkulcsokat) a saját semleges jelkulcsaival pótolja.
4. Az eredményablak kiírja a törölt rajzi elemek számát, a saját jelkulcsokat és a pótoltakat.

#### További gombok

| Gomb | Hatás |
|---|---|
| „Megnyitás” | megnyitja a kijelölt (saját vagy alap) sablont |
| „Alapsablon mentése…” | elmenti a program alapsablonját egy választott helyre – kiindulásnak a saját mintához |
| „Vissza az alapsablonra” | törli a saját sablont, ismét az alapsablon érvényes |
| „Mezők listája” | megmutatja az összes használható `{{mező}}` helyőrzőt, a koordinátatábla szabályát és a rajzsablon blokkjait |

Az iratsablonba (.docx) írható mezők (a „Mezők listája” ablak szerint):

| Helyőrző | Jelentés |
|---|---|
| `{{projekt}}` | Projekt megnevezése |
| `{{telepules}}` | Település |
| `{{hely}}` | A bemérés helye |
| `{{munkaszam}}` | Munkaszám |
| `{{hossz}}` | Bemért hossz (pl. „60,7 m”) |
| `{{kelt}}` | Kelt (dátum) |
| `{{kezdes}}` | Munka kezdete |
| `{{befejezes}}` | Munka vége |
| `{{ceg}}` | Cégnév |
| `{{ceg_fejlec}}` | Cégnév a fejlécben |
| `{{ceg_cim}}` | Székhely |
| `{{kelt_hely}}` | Keltezés helye |
| `{{megrendelo}}` | Megrendelő |
| `{{beruhazo}}` | Beruházó (név és cím) |
| `{{beruhazo_nev}}` | Beruházó neve |
| `{{beruhazo_cim}}` | Beruházó címe |
| `{{bemero}}` | Bemérő |
| `{{igazolvany}}` | Földmérő igazolványszáma |
| `{{szerkeszto}}` | Szerkesztő |
| `{{minosegtanusito}}` | Minőségtanúsító |
| `{{kamarai_szam}}` | Minőségtanúsító kamarai száma |
| `{{muszer}}` | Mérőműszer |
| `{{muszer_gyariszam}}` | Mérőműszer gyári száma |

A saját sablonok az adatmappa `sablon_sajat` mappájában vannak, és frissítéskor megmaradnak.

### Névjegy

A Névjegy lap mutatja:

- a program nevét és verziószámát, a licencet (EUPL-1.2);
- a program mappáját és az adatmappát;
- gombokat a licencszöveghez (`LICENSE.hu.txt`), a harmadik felek összetevőinek listájához (`HARMADIK_FELEK.md`) és a
  rövid leíráshoz (`README.md`);
- a „Visszajelzés, hibajelentés…” és a „Súgó (használati útmutató)” gombot;
- a támogatási címet: gttasupport@gmail.com;
- a „Frissítések keresése” gombot, az „Új változat keresése induláskor és futás közben 6 óránként” négyzetet és az
  utolsó keresés idejét és eredményét (lásd: Frissítés);
- telepített példánynál az „Eltávolítás…” gombot.

## Bemérési dokumentáció

### Mire való?

GNSS-mérés szöveges állományából egy lépésben elkészíti az optikai alépítmény (nyomvonal) bemérési dokumentációját:
DXF-rajzot lapokra osztva, jegyzőkönyvet, nyilatkozatot, műszaki leírást, koordinátajegyzéket és ellenőrző jelentést.

### Bemenet

- Mérési fájl (.txt vagy .csv), soronként: `pontszám, Y (E), X (N), magasság, kód`. Elválasztó: pontosvessző, vessző,
  tabulátor vagy szóköz. Az első, nem értelmezhető sort (fejléc) a program kihagyja.
- Nem kötelező: szakági terv vagy alaptérkép DXF-ben – a bemérés rajzához hozzáolvasztja.
- Nem kötelező: GNSS-minőségi adat – NMEA-napló (GGA/GSA/GST mondatok) vagy a vezérlő exportja (CSV/TXT fejléccel:
  pontszám, PDOP, HRMS/VRMS, megoldás / státusz). Ha üres, a program a mérési fájl saját minőségi oszlopait nézi
  (ha vannak).

### GNSS-minőségszűrés

Betöltéskor a program pontonként ellenőrzi a megoldás típusát (fix / float / egyéb), a PDOP-t és a vízszintes
RMS-t. A küszöbök az „Adatok” keret alján állíthatók („GNSS-szűrés: PDOP ≤ 3”, „vízszintes RMS ≤ 0,05 m”). A gyenge
pontok a „Pontok” fülön narancs színnel jelennek meg, az „Ellenőrző jelentés” végén pedig „GNSS-MINŐSÉG” szakasz
sorolja fel őket az okkal együtt.

A **„gyenge (float, nagy PDOP / RMS) pontok kihagyása”** kapcsolóval a gyenge pontok sem a rajzba, sem a
jegyzőkönyvekbe nem kerülnek; a jelentés felsorolja a kihagyottakat. Alapból ki van kapcsolva: a program jelez, de
nem dönt Ön helyett.

> **Tipp:** NMEA-naplónál a pontokat a program helyzet szerint párosítja (a mért pont közelében rögzített epochák
> átlaga). A vezérlő exportjánál a pontszám szerint.

> **Tipp:** Az oszlopelválasztót (pontosvessző, tabulátor, vessző, szóköz) és a tizedesjelet (pont vagy vessző) a program
> felismeri; a tizedes rész nem vész el, akkor sem, ha a vessző egyszerre elválasztó és tizedesjel. Ha mégis
> másképp kell, a **„Formátum…”** gombbal választható, előnézettel; a program megjegyzi.

Ha egy pontnál Y < X, a program a két koordinátát felcseréli (EOV-ban Y > X), és ezt a jelentésben jelzi.

### A mérési kódok

A program a kódokat kis- és nagybetűtől, ékezettől függetlenül ismeri fel. A beépített kódok:

| Jelleg | Elfogadott kódok |
|---|---|
| Nyomvonal töréspont | nyomvonal, nyv, alep, alepitmeny, arok, nyomvonaltorespont |
| Védőcső | vedocso, vcs, kpe |
| Védőcső+marker | vedocso+marker, vcs+m, vcsm |
| Marker | marker, m |
| új N1 szekrény | n1, ujn1, ujn1szekreny, szekreny, ujszekreny |
| meglévő N2 szekrény | n2, megln2, meglevon2szekreny, meglevoszekreny |
| Oszlop kerületi pontja | oszlop, vilanyoszlop, villanyoszlop, osz |
| Akna sarokpontja | akna, megszakito, msz |
| Akna külső körvonala | aknab, aknak |

Az Ön által besorolt új kódokat a program megjegyzi, és a későbbi méréseknél is használja.

**Elgépelt kódok.** Ha egy ismeretlen kód nagyon hasonlít egy ismertre (pl. `OSZLPO` → `oszlop`, `nyomvnal` →
`nyomvonal`), a „Kódok” fülön mellette „elgépelés? → …” javaslat áll. A **„Hasonló kódok javítása”** gomb egy
kattintással beállítja mindet; a „Besorolás alkalmazása” véglegesíti. Bekötött AI esetén az „Ismeretlen kódok
besorolása” a maradékra is javaslatot tesz.

### A képernyő

- **„Adatok”** keret: „Mérési fájl (txt/csv)”, „Szakági terv / alaptérkép (DXF)”, „Kimeneti mappa”, „Település”
  (üresen a fájlnévből töltődik), „Projekt neve”, „A bemérés helye”, „Munkaszám”, „Kelt (ÉÉÉÉ.HH.NN)” (alapból a mai
  nap), „Munka kezdete”, „Munka vége”, „Kezdő pontszám” (alapból 1), „Alépítmény megírása” (alapból `2,LPE,40`: darab,
  típus, átmérő), „Védőcső megírása” (alapból `KPE,110,26`). A hosszú mezők mellett „…” tallózógomb van.
- **„Műveletek”** keret: „1. Mérés betöltése”, „2. Dokumentáció készítése”, „Kimeneti mappa” (megnyitja), „Megnyitás
  CAD-programban” (a DXF-et a .dxf fájlokhoz társított programmal nyitja meg).
- **„Segédeszközök”** keret (csak bekötött AI esetén látszik): az AI állapota („Helyi modell: fut” / „nem fut”), „Modell indítása”, „Ismeretlen
  kódok besorolása”, „Összefoglaló”, „Külső ellenőrzés kérése”.
- Jobb oldalt **előnézet**: a nyomvonal, a védőcsövek, a szekrények és markerek, az ismeretlen kódú pontok piros ×-szel,
  a lapkiosztás szaggatott kerettel (A1 lap 1:500).
- Fülek: **„Pontok”** (Pontszám, Mért psz., Y, X, M, Kód, Jelleg – az ismeretlen kód piros sor), **„Kódok”**,
  **„Ellenőrző jelentés”**, **„Összefoglaló”**.

### Munkamenet

1. A „Mérési fájl” melletti „…” gombbal válassza ki a mérést (kiválasztáskor azonnal betöltődik), vagy kattintson az
   „1. Mérés betöltése” gombra. Az állapotsor kiírja a pontok számát, a hosszt és a lapok számát.
2. Ha van ismeretlen kód, a program a „Kódok” fülre vált. Soronként válassza ki a kód jellegét a legördülő listából (vagy
   kérjen javaslatot az „Ismeretlen kódok besorolása” gombbal), majd kattintson a „Besorolás alkalmazása” gombra.
3. Olvassa el az „Ellenőrző jelentés” fület. A figyelmeztetéseket nézze át (lásd lent).
4. Töltse ki a projekt adatait (település kötelező), szükség esetén adja meg az alaptérkép DXF-et.
5. Kattintson a „2. Dokumentáció készítése” gombra. Nagy alaptérképnél ez 1–2 percig tarthat. A végén: „Kész: <mappa>”.
6. A „Kimeneti mappa” vagy a „Megnyitás CAD-programban” gombbal nézze meg az eredményt.

### Kimenet

Alapból a mérési fájl mellett, a `bemeresi_dokumentacio_<Település>` mappában:

| Fájl | Tartalom |
|---|---|
| `szakag_<Település>.dxf` | a bemérési rajz rétegekkel, jelkulcsokkal, feliratokkal; A1 álló lapok 1:500-ban a nyomvonal mentén elforgatva, papírtéri nézetablakokkal, szövegmezővel és északjellel |
| `<Település>_Bemérési_jegyzőkönyv.docx` | jegyzőkönyv a sablonból |
| `<Település>_Bemérési_nyilatkozat.docx` | nyilatkozat |
| `<Település>_Műszaki_leírás.docx` | műszaki leírás |
| `<Település>_koordináta_jegyzék.docx` | koordinátajegyzék |
| `szakag_<Település>_koordináta lista.xlsx` | „Koordináta lista” és „Mérés” munkalap |
| `<Település>_ellenorzes.txt` | az ellenőrző jelentés |

Az iratok a Cégadatok és a (saját vagy alap) sablonok alapján készülnek.

### Az ellenőrző jelentés

Tartalma: pontszámok, típusonkénti darabszám, a nyomvonal vízszintes és ferde hossza, védőcső-összegek, lapok száma,
EOV 1:500-as szelvényszámok, szakaszok szekrénytől szekrényig, és a „FIGYELMEZTETÉSEK:”. Jellemző figyelmeztetések:

- ismeretlen mérési kód (nem került a rajzra és a jegyzékbe);
- EOV-tartományon kívüli pont, nem hihető balti magasság;
- 2 cm-en belüli pontok (duplikátum?);
- oszlop 3-nál kevesebb pontból, akna nem 4 sarokból;
- a nyomvonal vége nem szekrény, és 2,5 m-en belül nincs oszlop vagy akna;
- egyedülálló védőcső-pont (nincs párja);
- túl nagy lejtés, magasságkülönbség vagy töréspont-távolság (hiányzó töréspont?);
- a sablonban hiányzó blokk, hiányzó sablon, át nem vehető alaptérkép.

### AI-segédeszközök (nem kötelezők)

- **„Ismeretlen kódok besorolása”:** előbb szabályok alapján, majd a helyi modellel (és ha engedélyezett, a felhős
  modell ellenőrzésével) javaslatot tesz. A javaslat csak a „Kódok” fül listáit tölti ki – nézze át, és hagyja jóvá a
  „Besorolás alkalmazása” gombbal.
- **„Összefoglaló”:** rövid szöveges összefoglaló a jelentésből. Ha a szöveg olyan számot említ, ami a jelentésben
  nincs, a program figyelmeztet. A pontos adatokat mindig az Ellenőrző jelentés tartalmazza.
- **„Modell indítása”:** elindítja a helyi modellt az AI-kapcsolatoknál megadott indítóparanccsal (kb. 20 mp).
- **„Külső ellenőrzés kérése”:** a jelentést átnézésre a program adatmappájában lévő kérési sorba teszi
  (`felugyelet.json`). Ha a gépen külső ellenőrző eszköz van beállítva, az írja vissza az ítéletet („RENDBEN” /
  „JAVÍTANDÓ”, teendőkkel) az „Összefoglaló” fülre. Ilyen eszköz nélkül a kérés válaszra vár.

### Gyakori hibák

| Üzenet | Teendő |
|---|---|
| „Add meg a mérési fájlt.” | válasszon mérési fájlt |
| „A mérési fájl és a település megadása kötelező.” | töltse ki a Település mezőt |
| „Dátum vagy szám formátuma hibás: …” | a Kelt ÉÉÉÉ.HH.NN alakú, a kezdő pontszám egész szám legyen |
| „Nincs nyomvonal-pont a mérésben…” | a Kódok fülön sorolja be az ismeretlen kódokat |
| „A cső és a védőcső megírása három, vesszővel elválasztott mezőt vár” | pl. `2,LPE,40` |
| „Váratlan hiba történt – a részletek a bemeres_app_hiba.log fájlban.” | küldjön hibajelentést (a napló vége automatikusan csatolható) |

## Geodéziai számítások

### Mire való?

Mérési és koordináta-állományok feldolgozása: tájékozás, sokszögvonal, pontkapcsolások, hálózatkiegyenlítés,
részletpontok, magasságszámítás, kitűzési adatok, transzformáció, regresszió és domborzatmodell, végül teljes
dokumentáció.

### Felépítés

- **Felső sáv:** „Állomány” (a betöltött állományok közti váltás), „Megnyitás…”, „Mentés”, „Dokumentáció készítése”.
- **Bal oldal:** összecsukható menücsoportok (▾/▸), alul a „GYORS PARANCS” doboz (bekötött AI esetén „AI-SEGÉD”).
- **Jobb oldal fent:** állapotsor (pontok, álláspontok, mérések, DTM-háromszögek száma), alatta a fülek:
  - „Koordináták”: Pontszám, E (Y), N (X), Z, Kód, Állapot (előzetes/végleges), középhibák. Dupla kattintással
    szerkeszthető; az előzetes koordináták figyelmeztető színnel látszanak.
  - „Mérési jegyzőkönyv”: Álláspont, Műszerm., Irányzott, Vízsz. szög, Zenitszög, Ferde táv., Vízsz. táv., Mag.kül.,
    Jelmag., Kód. Szerkeszthető.
  - „Térkép”: „Teljes nézet”, „Kijelölés törlése”, „Pontszámok”, „Mérési irányok”, „Domborzatmodell”. Kattintás:
    kijelölés (sorrendben – a párbeszédek ezzel töltődnek elő), görgő: nagyítás, jobb gomb: mozgatás.
- **Jobb oldal lent:** „Számítási jegyzőkönyv” – ide kerül minden számítás eredménye; „Mentés…” (`<név>_szamitas.txt`)
  és „Törlés”.

Minden párbeszédablakban „Rendben” és „Mégse” gomb van; az Enter és az Esc is működik.

### Menük

| Csoport | Menüpontok |
|---|---|
| ÁLLOMÁNY | „Új állomány”, „Megnyitás…”, „A bemérés pontjainak átvétele”, „Mentés (.geo/.coo állomány)”, „Mentés másként…”, „Export ›”, „Betöltöttek összevonása”, „Bezárás”, „Számítási paraméterek…” |
| ADATOK ÉS ELLENŐRZÉS | „Új pont…”, „Új álláspont…”, „Új mérés…”, „Kijelölt sorok törlése”, „Mérési jegyzőkönyv ellenőrzése”, „Koordinátajegyzék ellenőrzése”, „Statisztika”, „Eltérés másik állománytól…”, „Koordináták kezelése ›” (E–N csere, előzetes → végleges, előzetes / részletpont / minden koordináta törlése, tájékozások törlése) |
| ALAPPONTOK | „Tájékozás (minden álláspont)”, „Előzetes koordináták”, „Sokszögvonal…”, „Sokszögelési csomópont…”, „Pontkapcsolások ›” (Előmetszés, Hátrametszés, Ívmetszés, Szabad álláspont, 3D előmetszés), „Hálózatkiegyenlítés ›” (Vízszintes hálózat, Magassági (szintezési) hálózat, Térbeli (3D) hálózat, Egy pont kiegyenlítése) |
| RÉSZLETPONTOK, MAGASSÁG | „Új részletpontok (poláris)”, „Részletpontok újraszámítása”, „Magasság…”, „Trigonometriai magassági vonal…”, „Magassági csomópont…” |
| SZÁMÍTÁSOK | „Irányszög és távolság…”, „Hossz…”, „Terület…”, „Egyenesek metszése…”, „Pont egyenesen…”, „Ívkitűzés…”, „Kitűzési adatok ›” (Poláris kitűzés, Derékszögű kitűzés) |
| TRANSZFORMÁCIÓ, REGRESSZIÓ | „Transzformáció ›” (4 paraméteres (Helmert), 3 paraméteres (méretarány nélkül), Affin, Másodfokú polinom, Harmadfokú polinom, Paraméterfájlból (.prm)), „Magassági eltolás…”, „Regresszió ›” (Egyenes, Párhuzamos egyenesek, Kör, Sík, Vízszintes sík, Függőleges sík, Gömb) |
| DOMBORZATMODELL | „Létrehozás…”, „Szintvonalak…”, „Metszet (hossz-szelvény)…”, „Térfogat…”, „Térfogat-különbség…”, „Magasság interpolálása…”, „Statisztika”, „Export ›”, „Bezárás” |

### Beolvasható formátumok

- Saját mérési és koordináta-állomány: `.geo`, `.coo` (és a kísérő `.par`, `.bem`).
- Mérőállomás- és vezérlőformátumok: `.gsi` (GSI-8 / GSI-16), `.m5`, `.jxl`, `.gts7`, `.700`, `.210`, `.yxz`, `.rw5`,
  `.raw`, `.mes`, `.sdr`, `.crd`, `.scr`, `.set`, `.nik`, `.job`, `.are`, `.gdt`, valamint LandXML (tartalom alapján
  felismerve). A kétállású mérést a program átlagolja.
- Mérési jegyzőkönyv CSV (`.dmp`): álláspont; irányzott pont; vízszintes szög; zenitszög; ferde távolság; jelmagasság;
  műszermagasság; kód (fejléccel tetszőleges sorrendben).
- Koordinátalista (`.csv`, `.txt`): pont, E, N, Z, kód – az oszlopsorrendet a fejlécből vagy az értékekből ismeri fel.
- DXF: pontok, blokkok (az első attribútum a pontszám) és 3D törtvonalak.

Az „A bemérés pontjainak átvétele” menüpont a Bemérési dokumentáció modulban betöltött pontokat „bemérés” nevű új
állományként veszi át.

### Számítások

| Számítás | Bemenet | Eredmény |
|---|---|---|
| Tájékozás | a mérési jegyzőkönyv | minden álláspont tájékozása (végleges vagy előzetes) |
| Előzetes koordináták | mérések | előzetes koordináták; a „Koordináták kezelése › Előzetes → végleges” véglegesíti |
| Sokszögvonal | „A vonal pontjai sorrendben” (zárt vonalnál az első pont a végén is) | a típust (mindkét végén tájékozott, csatlakozó, beillesztett, szabad, zárt) a program állapítja meg; törésszögek, irányszögek, szögzáróhiba, koordináta-záróhiba |
| Sokszögelési / magassági csomópont | vonalak pontosvesszővel, pl. `101 1 2 CS; 102 5 6 CS; 103 8 CS` | csomópont legalább három vonalból |
| Előmetszés, 3D előmetszés | új pont, két álláspont | E, N (3D-nél Z is), metszési szög |
| Hátrametszés | álláspont, három ismert pont | az álláspont koordinátái |
| Ívmetszés | új pont, két ismert pont, távolságok, oldal | az új pont |
| Szabad álláspont | álláspont (legalább két ismert pontra irány és távolság) | E, N, tájékozási szög, javítások |
| Hálózatkiegyenlítés | ismeretlen és adott pontok (üresen: az előzetesek, illetve a többi; adott pont nélkül szabad hálózat) | középhibák, hibaellipszisek, globális (F-próba) és lokális (u-próba) teszt, gyanús javítások jelölése |
| Részletpontok (poláris) | mérések | a részletpontok koordinátái |
| Magasság, trigonometriai magassági vonal | pontok | súlyozott középmagasság, magassági vonal |
| Irányszög és távolság, Hossz, Terület | pontok | irányszög, távolságok, terület (m² és ha) és kerület |
| Egyenesek metszése, Pont egyenesen | pontok, távolság, merőleges | új pont (tárolható) |
| Ívkitűzés | érintőpontok, sarokpont, sugár, átmeneti ív, részletpontok | főpontok és részletpontok |
| Poláris / derékszögű kitűzés | álláspont és tájékozó pont, illetve alapvonal; kitűzendő pontok | kitűzési szög és távolság, illetve abszcissza és ordináta |
| Transzformáció | a célrendszer: másik betöltött állomány vagy fájl; a közös pontokat a pontszám azonosítja | transzformált koordináták, paraméterek (.prm, polinomosnál nem menthető) |
| Regresszió | pontok | illesztett egyenes, kör, sík, gömb |

A „Számítási paraméterek…” ablakban állítható: szögegység (DMS / GON / DEG), tizedesjegyek, irány-, távmérés- és
szintezés-középhiba, vetületi redukció, átlagos magasság, irány-súlyozás távolsághatára, megbízhatósági szint,
„Földgörbület és refrakció 400 m fölött”.

### Domborzatmodell (DTM)

1. „Létrehozás…”: pontok (üresen minden magassággal rendelkező), leghosszabb megengedett él, határoló sokszög,
   törésvonalak (pl. rézsűél, árokfenék – ezek kötelezően háromszögélek lesznek).
2. „Szintvonalak…”: szintvonalköz méterben (0 = törlés).
3. „Metszet (hossz-szelvény)…”: kezdő- és végpont, lépésköz.
4. „Térfogat…”: alapsík magassága; eredmény: alapsík feletti és alatti térfogat, nettó térfogat.
5. „Térfogat-különbség…”: egy másik állomány modelljéhez képest (rácsköz); feltöltés, bevágás, különbség.
6. „Magasság interpolálása…”: pontok magassága a modellből.
7. „Export ›”: DXF (3D lapok + szintvonalak), ASCII rács (.asc), LandXML, X3D, KML.

### Exportok és mentés

- „Mentés”: `<név>.geo` + `.coo` (és szükség szerint `.par`, `.bem`).
- „Export ›”: koordinátajegyzék CSV, koordinátajegyzék EOV-fájl (`.eov`), mérési jegyzőkönyv CSV, HTML, RTF, DXF
  (feliratmagasság, magasságfeliratok, pontkód szerinti rétegek, 3D pontok, mérési irányok, domborzatmodell,
  szintvonalak), kiegyenlítő programok XML-formátuma, KML és GPX (EOV → WGS84 átszámítással, kb. 1 m pontossággal).

### Dokumentáció készítése

1. Kattintson a „Dokumentáció készítése” gombra.
2. Töltse ki: a munka megnevezése, helyszín, munkaszám, megrendelő, készítette, ellenőrizte, kelt (ÉÉÉÉ.HH.NN), a mérés
   ideje, műszer, vízszintes rendszer (EOV / helyi rendszer / UTM), magassági rendszer, megjegyzés.
3. Jelölje be a kívánt munkarészeket: „Műszaki leírás”, „Mérési jegyzőkönyv”, „Koordinátajegyzék (.docx)”,
   „Koordinátajegyzék (.xlsx)”, „Számítási jegyzőkönyv”, „Területkimutatás”, „Mérési vázlat (DXF)”, „Teljes
   dokumentáció egy fájlban (előlappal, nyomtatáshoz)”, „PDF-változat is”.
4. Válassza ki a mappát. A program kiírja, hány fájl készült, és felajánlja a mappa megnyitását.

A területkimutatásba a „Terület…” számítással meghatározott területek kerülnek. A PDF-változathoz a gépen .docx-ből
PDF-et menteni tudó irodai szövegszerkesztő kell; ha nincs, csak a .docx fájlok készülnek.

### Gyors parancs (AI-SEGÉD)

A „Mit számoljak?” mezőbe írt kérést („Mehet”) a program kulcsszavak alapján a megfelelő számításhoz rendeli (elírást
is tűr); ha nem egyértelmű és fut a helyi modell, az választ. A számítást mindig Ön hagyja jóvá. Az „Automatikus
feldolgozás” szabályalapúan végigviszi: ellenőrzés → tájékozás → előzetes koordináták → hálózatkiegyenlítés →
részletpontok. A „Külső felügyelet kérése” (csak bekötött AI esetén látszik) a számítási jegyzőkönyvet a külső ellenőrző eszköz kérési sorába teszi.

### Gyakori hibák

| Üzenet | Teendő |
|---|---|
| „…álláspont nincs tájékozva.” / „…nem tájékozható.” | legyen irány ismert pontra, és futtassa a tájékozást |
| „A hátrametszés határozatlan (veszélyes kör).” | válasszon más ismert pontokat |
| „Nincs kiegyenlítendő (előzetes koordinátájú) pont.” | számítson előzetes koordinátákat, vagy adja meg az ismeretlen pontokat |
| „Az egyenletrendszer szinguláris…” | kevés vagy rossz elrendezésű adat – ellenőrizze a méréseket |
| „Nem ismerhető fel a koordinátajegyzék oszlopsorrendje…” | tegyen fejlécet a fájlba (pont, E, N, Z, kód) |
| „Előbb hozz létre domborzatmodellt…” | Domborzatmodell › Létrehozás |

## E-ING változás

### Mire való?

Az „E-ING változás” modul az ingatlan-nyilvántartás új informatikai rendszeréhez (E-ING, földmérési szakmodul: FTTR)
készít változási állományt (GML) és változási vázrajzot területkimutatással. A kiindulás az FTTR-ből kapott
adatszolgáltatás (GML). A kimenet a változási GML, amelyet az E-ING felületén kell feltölteni.

> **Figyelem – felelősség:** A program a földmérő munkáját segíti. A változási állomány és a vázrajz szakmai
> tartalmáért, valamint a jogszabályoknak való megfelelésért **a vázrajzot aláíró földmérő felel**. A vizsgálat és a
> záradékolás az ingatlanügyi hatóság feladata. A végső ellenőrzést az FTTR végzi; a program ellenőrzései a hibák
> többségét már leadás előtt jelzik, de nem helyettesítik ezt.

### A képernyő

- **Fent:** a menüsor, a fájlsor („Nincs megnyitott állomány – Fájl › Megnyitás (Ctrl+O)”, illetve a fájl neve, a
  földrészletek és objektumok száma, a munkaterület) és a munkafolyamat lépései.
- **Bal oldal:** „VÁLTOZÁS” – a változástípus választógombjai, a típus rövid súgója, a típushoz tartozó mezők, alul a
  „Végrehajtás”, „Visszavonás” és „Ellenőrzés” gomb, legalul a kijelölés („Kijelölve: 102, 103 …”).
- **Jobb oldal fent:** a rajzlap (CAD-szerű szerkesztő).
- **Jobb oldal lent:** fülek:
  - „Ellenőrzés” – Szint (HIBA / figyelmeztetés / megjegyzés), Kód, Üzenet; a fül címe a hibák számát mutatja
    („Ellenőrzés (N hiba, M figyelm.)” vagy „Ellenőrzés (rendben)”). Egy sorra kattintva a rajz a hibás helyre ugrik.
  - „Változások” – Állapot (új / módosított / törölt), Objektum, Hrsz, Felirat, Terület (m²).
  - „Területszámítás” – Hrsz, Számított (m²), Előzetes (E), Javítás (J), Végleges (V).
  - „Napló” – a műveletek, lekérdezések és szöveges eredmények.

### A munkafolyamat lépései

A jobb felső sávon: **1 Megnyitás › 2 Változás › 3 Ellenőrzés › 4 Mentés**. A kész lépés zöld pipát (✓) kap, az aktuális
ki van emelve. A lépésre kattintva: „Megnyitás” – fájl megnyitása, „Ellenőrzés” – ellenőrzés futtatása, „Mentés” –
változási GML mentése. A „Mentés” akkor lesz aktuális, ha volt változás, az ellenőrzés a legutóbbi változás után futott,
és nincs hiba szintű tétel.

### Menük

| Menü | Menüpontok |
|---|---|
| Fájl | „Megnyitás (GML, ZIP, ASICE)…” (Ctrl+O), „Adatszolgáltatás mappából…”, „Próbaállomány”, „Változási GML mentése…” (Ctrl+S), „DXF export (CAD-hez)…”, „Rajzelemek DXF-ből…”, „Koordinátajegyzék betöltése…”, „Új pontok koordinátajegyzéke…”, „Nyomtatás PDF-be…”, „Kép mentése (SVG, PNG)…”, „Rajz másolása a vágólapra” |
| Szerkesztés | „Visszavonás” (Ctrl+Z), „Újra” (Ctrl+Y), „Kijelölt objektum adatai…”, „Segédrajz törlése” |
| Nézet | „Teljes nézet”, „Rétegek…”, „Teljes képernyő” (F11), „Raszteres háttér betöltése…”, „Háttér halványítása / élesítése”, „Raszteres hátterek eltávolítása”, „Rajztípus: E-ING térkép”, „Rajztípus: változási vázrajz”, „Rajztípus: mérési vázlat” |
| Terület | a telekalakítási változástípusok, „Osztás adott területre…”, „Jogi terület: ráosztás”, „Jogi terület: községi gyűjtő”, „Területszámítás táblázat”, „Területszámítási jegyzőkönyv (koordinátákból)…”, „Munkaterület: a kijelölt földrészletek”, „Munkaterület megszüntetése” |
| Épület | „Új épület”, „Kijelölt épület törlése”, „Művelési ág, minőségi osztály”, töréspont mozgatása / beszúrása / törlése (parancssorban: TM, TB, TT), árva pontok, címkoordináta (CK, CKM), „Helyrajzi szám átírása…”, vezetékjog: áttekintő állomány, sáv a kijelölt nyomvonalra (VJ), szétosztás földrészletenként |
| Ellenőrzés | „Ellenőrzés futtatása” (F9), „Következő hiba”, „Ellenőrzési beállítások…”, „Ellenőrző mérés (betöltött koordinátákból)…”, „Hibák magyarázata (szövegesen)” |
| Vázrajz | „Változási vázrajz és területkimutatás…”, „Mérési vázlat (PDF + zippelt DXF)”, „Beadási csomag (minden beadandó egy mappába)…”, „Kitűzési dokumentáció (pontok, vázlat, jegyzőkönyv)”, „Koordinátajegyzék (új és megszűnő pontok)…”, „Aranykorona-értékek (AK/ha)…”, „Érintett szomszédok (kiértesítéshez)…”, „Új határok méretezése”, „Ortogonális méretezés (a rajzolt alapvonalra)”, „Változás leírása (szövegesen)” |
| E-ING | „Adatigénylés előkészítése…”, „E-ING megnyitása a böngészőben”, „Kapott adatszolgáltatás megnyitása (ZIP, ASICE vagy GML)…”, „Letöltések figyelése (új adatszolgáltatás)” (be/ki), „Igénylések naplója…” |
| Eszközök | „Szöveges parancs…”, „Pontok vonallá (pontszámokból)…” |

### Munkamenet röviden

1. **Megnyitás.** Fájl › „Megnyitás…” (Ctrl+O): válassza ki az FTTR-ből kapott GML-t. A program átveszi a fájl saját
   szerkezetét (névterek, koordináta-írásmód, tizedesjegyek, koordinátasorrend), a régebbi sémájú állományt a
   2.8-as sémához igazítja, és kijelöli az adatszolgáltatás tárgyát. Gyakorláshoz: Fájl › „Próbaállomány” (szintetikus,
   nem hivatalos adatokkal).
2. **Változástípus.** Válassza ki a bal oldalon.
3. **Kijelölés és rajzolás.** Jelölje ki a földrészlet(ek)et vagy épületet a rajzon, és rajzolja meg a segédrajzon a
   vágóvonalat, új határvonalat vagy épületkontúrt (lásd: Rajzlap).
4. **Végrehajtás.** Töltse ki a típus mezőit, és kattintson a „Végrehajtás” gombra. Minden lépés visszavonható.
5. **Ellenőrzés** (F9). Javítsa a hibákat; a „Következő hiba” végiglépteti őket.
6. **Mentés.** Fájl › „Változási GML mentése…” (Ctrl+S) – alapból `<név>_valtozas.gml`. Ha az ellenőrzés hibát talál, a
   program rákérdez: „Mented így is?”
7. **Vázrajz.** Vázrajz › „Változási vázrajz és területkimutatás…”.
8. A változási GML-t töltse fel az E-ING felületén.

### Változástípusok

| Változástípus | Ami kell hozzá |
|---|---|
| Telekfelosztás | pontosan egy kijelölt földrészlet és legalább egy vágóvonal (a végei lógjanak túl a határon); „Új hrsz-ek (vesszővel; üresen: javaslat)” – üresen 102 → 102/1, 102/2 … |
| Telekegyesítés | legalább két kijelölt földrészlet; az elsőként kijelölt marad meg |
| Telekhatár-rendezés | legalább két földrészlet és az új határvonal |
| Telekcsoport-újraosztás | legalább két földrészlet, az új határvonalak és kötelezően az új hrsz-ek (északról délre, nyugatról keletre sorrendben) |
| Kisajátítás (telekfelosztás-jellegű) | mint a telekfelosztás |
| Osztatlan közös tulajdon megszüntetése (telekfelosztás-jellegű) | mint a telekfelosztás |
| Fttv. 14. § (8) szerinti kitűzés (határrendezés-jellegű) | mint a telekhatár-rendezés |
| Épület felvétele / módosítása / törlése | „Épület fajtája” (legördülő lista); minden zárt segédrajz-alakzatból (sokszög, téglalap, zárt vonal, kör) egy épület lesz; „Kijelölt épület törlése” gomb |
| Művelési ág, minőségi osztály változása | egy földrészlet; „A rajzolt rész (vagy az egész)” és „A maradék rész” művelési ága és minőségi osztálya; az első zárt alakzat a részterület |

Egy változási állományban egy telekalakítási típus kezelhető. A végrehajtás után a felhasznált segédvonalak eltűnnek.
Vonalforrás: a kijelölt segédrajz-vonalak, ha van ilyen, különben minden látható vonal.

A végrehajtás a GML szerkesztési szabályai szerint jár el: az új objektum azonosító (GEOBJ_ID) nélkül jön létre, a
módosított megtartja, a törölt kimarad; az alrészletek és minőségi osztályok újraképződnek (a 0,5 m² alatti darab a
legnagyobb szomszédhoz kerül); a területek egész m²-re kerekítve, egyező összegekkel; az épületek a befogadó
földrészlethez kerülnek és újraszámozódnak; a hiányzó töréspontokba új részletpont kerül a következő szabad pontszámmal.

#### Osztás adott területre vagy egyenlő részekre

Terület › „Osztás adott területre…” (pontosan egy kijelölt földrészlettel):

1. Adja meg a „Levágandó terület (m²)” értéket, **vagy** az „egyenlő részek száma” értéket (2–50).
2. „Vágóvonal”: „párhuzamos eltolás” vagy „forgatás egy pont körül” (forgatásnál az alapoldal első pontja a forgáspont).
3. „Alapoldal”: „utcafronttal”, „északi oldallal”, „déli oldallal”, „keleti oldallal”, „nyugati oldallal” vagy „a
   rajzolt két ponttal”.
4. „Vágóvonal számítása”: a program megrajzolja a vágóvonalat, és a típust Telekfelosztásra állítja.
5. Ellenőrizze a rajzon, majd kattintson a „Végrehajtás” gombra.

### Rajzlap

A rajzlapon két rajz van:

- **az E-ING állomány objektumai** (földrészlet, alrészlet, épület, pontok) – ezeket csak a változástípusok és a
  töréspont-parancsok módosítják, az E-ING szabályai szerint;
- **a segédrajz** (vonal, törtvonal, sokszög, téglalap, kör, ív, pont, szöveg, méret) – szabadon szerkeszthető. A
  változástípusok ebből dolgoznak: a vonal a vágó- vagy határvonal, a zárt alakzat az új épület vagy részterület.

Színek: zöld az új, narancs a módosított, piros szaggatott a megszűnő objektum; a kijelölés kiemelő színnel látszik.

#### Szalag és parancsok

A parancsok a szalag füleiről (Rajzolás, Módosítás, E-ING objektumok, Pontok és méretek, Ellenőrzés,
Lekérdezés, Nézet) vagy a parancssorból indíthatók, magyar névvel vagy a CAD-programokban megszokott rövidítéssel (kis- és nagybetű mindegy).
A szalagon minden gombnak ikonja van; ha az egeret a gomb fölött tartod, megjelenik, mit csinál.

Az **E-ING objektumok** fül csoportjai:

- **Változás:** Felosztás, Egyesítés, Határrendezés (a bal oldali sávban a lépések), Osztás adott területre.
- **Földrészlet:** Művelési ág / minőségi osztály, Hrsz (a kijelölt földrészlet helyrajzi számának átírása – a
  kapcsolt épület, alrészlet, címkoordináta is átíródik), Adatok (adatlap).
- **Épület:** Új épület, a kijelölt épület törlése.
- **Címkoordináta:** Új (`CK`) – kattints a földrészletre; a hely egész méterre kerül, a sorszám a földrészlet
  következő száma, az 1-es mindig a földrészlet címe, a további számok az épületé, ha az épületen belülre kattintasz.
  Áthelyez (`CKM`) – a kijelölt (vagy rákattintott) címkoordináta új helye; másik földrészletre téve a hrsz és a
  sorszám is igazodik. Töröl – a kijelölt címkoordináta.
- **Töréspontok:** Mozgat (`TM`), Beszúr (`TB`), Töröl (`TT`), Árva pont (az ebben a változásban felvett, sehol nem
  használt részletpontok törlése; a kapott adatszolgáltatás árva pontjait az Import-összesítő mutatja).
- **Vezetékjog:** Áttekintő, Sáv (`VJ`), Szétosztás – lásd a „Vezetékjog több földrészleten át” részt.

A **Pontok és méretek** fül:

- **Mért pontok:** a terepi koordinátajegyzék betöltése (txt, csv). Ebből jön a mért pontszám.
- **Azonosítás:** az új részletpontok táblája: új pontszám ↔ mért pontszám (2 cm-en belüli koordináta-egyezés),
  eltérés, szerep. Amelyik pontnak nincs mért párja, az szerkesztett pont. Másolható, CSV-be menthető.
- **Átszámoz:** csak az új (a változásban felvett) részletpontokat számozza át, a kezdő számtól, északról délre /
  nyugatról keletre / a mostani sorrendben. A kapott pontokhoz nem nyúl, és az új számok kikerülik az ő számaikat.
  Kérésre a mért pont a mért pontszámát kapja (ha az szám és szabad). Visszavonható.
- **Pontkód:** az új pontok objektumféleségét és pontkódját a szerepük szerint adja meg (földrészlethatár-, épület-,
  közös vagy egyéb pont). A javaslat a kapott adatszolgáltatás azonos szerepű pontjainak leggyakoribb kódja; a
  pontkód jelentése feladatonként eltérhet, ezért ellenőrizd. Bekapcsolható, hogy az ezután felvett új pontok is így
  kódolódjanak.
- **Méretek:** Térképi (koordinátákból számított), Mért (a méretvonal után beírod a terepen mért értéket; Enter: a
  számított), Átvett (korábbi munkarészből), Kitűzési. Mindegyik saját rétegre kerül (MERET, MERET_MERT,
  MERET_ATVETT, MERET_KITUZESI – a DXF-ben is), így a vázrajzon és a mérési vázlaton külön kapcsolható. A méret
  fajtáját a 8/2018. (VI. 29.) AM rendelet 11. melléklete szerint a betű jelzi (a képernyőn, a PDF-ben és a DXF-ben
  is): számított (térképi) álló, fekete; átvett dőlt, kék; mért dőlt, aláhúzott, zöld; kitűzési álló, aláhúzott,
  piros. A zárójel a rendelet szerint mást jelent: „(12.34)” végméret, „[12.34]” a kihosszabbítás végmérete – ezek a
  **Formátum** gombbal írhatók be. Ha a lapon átvett méret van, a szövegmezőbe kerül az „A........ sz. záradékolt
  munkából átvett méretek.” sor (a munkaszámot kézzel kell beírni). Új határok: az új határszakaszok térképi
  méretei; Ortogonális: méretezés a rajzolt alapvonalra.
- **Auto-felirat:** a pontszámok ütközésmentes elhelyezése a képernyőn és a nyomtatásban (a felirat a pont körüli
  nyolc hely közül oda kerül, ahol nem takar másik feliratot, pontot vagy vonalat). Kikapcsolva a pontszám a pont
  jobb felső oldalán áll.

A koordinátajegyzék (Vázrajz › Koordinátajegyzék) a pontszám mellett a mért pontszámot is tartalmazza (ha be van
töltve a terepi koordinátajegyzék), pontszám szerinti sorrendben, cm élességgel; az új címkoordináták külön
csoportban, méter élességgel.

Az **Ellenőrzés** fül: Ellenőriz (F9), Következő hiba, Import-összesítő; rajztípus (E-ING térkép, változási vázrajz,
mérési vázlat); kimenet (vázrajz PDF, mérési vázlat, beadási csomag, kitűzési dokumentáció, koordinátajegyzék, változási GML, DXF).

Ha egy művelet nem végezhető el (pl. a címkoordináta nem esik földrészletre), a program megírja a problémát és a
megoldást; a rajz ilyenkor nem változik.

| Parancs | Rövidítések | Használat |
|---|---|---|
| Vonal | `L`, `LINE`, `VONAL` | pontok egymás után; `c` / `z` / `zár`: zárás, `u` / `vissza` (vagy Backspace): utolsó pont vissza |
| Törtvonal | `PL`, `PLINE`, `TÖRTVONAL` | mint a vonal |
| Sokszög | `POL`, `POLYGON`, `SOKSZÖG` | pontok, Enter: zárás |
| Téglalap | `REC`, `RECTANG`, `TÉGLALAP` | két sarokpont |
| Kör | `C`, `CIRCLE`, `KÖR` | középpont, majd sugár vagy pont; `3p`: három ponton át |
| Ív | `A`, `ARC`, `ÍV` | három pont |
| Pont | `PO`, `POINT`, `PONT` | S1, S2… néven jön létre; ez a név pontszámként is használható |
| Szöveg | `T`, `DT`, `TEXT`, `MTEXT`, `SZÖVEG` | beszúrási pont, betűmagasság (alapból 1 m) vagy irányt adó pont, majd a felirat |
| Méret | `DIM`, `DAL`, `MÉRET` | két pont, majd a méretvonal helye (MERET rétegre) |
| Töröl | `E`, `ERASE`, `TÖRÖL` (Del) | segédrajz-elem vagy épület; földrészlet nem törölhető |
| Mozgat | `M`, `MOVE`, `MOZGAT` | alappont, célpont |
| Másol | `CO`, `CP`, `COPY`, `MÁSOL` | az E-ING objektum körvonalát is a segédrajzba másolja |
| Forgat | `RO`, `ROTATE`, `FORGAT` | középpont, majd szög (+ az óramutatóval ellentétes; fok-perc-mperc is) vagy pont |
| Tükröz | `MI`, `MIRROR`, `TÜKRÖZ` | két tengelypont; Enter: az eredeti marad, `t`: törlés |
| Lépték | `SC`, `SCALE`, `LÉPTÉK` | alappont, tényező |
| Eltol (párhuzamos) | `O`, `OFFSET`, `ELTOL` | távolság, objektum, oldal |
| Vág | `TR`, `TRIM`, `VÁG` | kattintás a levágandó részre (vágóél minden objektum és az E-ING határok) |
| Hosszabbít | `EX`, `EXTEND`, `HOSSZABBÍT` | kattintás a vonal végéhez |
| Letör (sarok) | `F`, `FILLET`, `LETÖR` | két vonal |
| Felbont | `X`, `EXPLODE`, `FELBONT` | törtvonal szakaszokra |
| Töréspont mozgatása | `TM` | a közös töréspont minden érintett földrészletben együtt változik (meglévő földrészletnél ez határrendezés) |
| Töréspont beszúrása | `TB` | kattintás a határra |
| Töréspont törlése | `TT` | kattintás a töréspontra |
| Címkoordináta | `CK` | kattintás a földrészleten (épületen) belül |
| Címkoordináta áthelyezése | `CKM` | a címkoordináta, majd az új hely |
| Vezetékjog a kijelölt nyomvonalra | `VJ` | (előtte a nyomvonal kijelölése), sávszélesség |
| Mért / átvett / kitűzési méret | `DIMM`, `DIMA`, `DIMK` | két pont, méretvonal, majd az érték (Enter: a számított) |
| Ellenőrzés | `ELL` (F9) | |
| Távolság | `DI`, `DIST`, `TÁVOLSÁG` | hossz, irányszög (fok-perc-mperc), dY, dX |
| Terület | `AA`, `AREA`, `TERÜLET` | pontok körbe, Enter: eredmény; `o`: egy objektum területe |
| Pont azonosítása | `ID` | „Y = … X = …” |
| Lista | `LI`, `LIST`, `LISTA` | a részletek a Napló fülre kerülnek |
| Ablakos nagyítás | `Z`, `ZOOM`, `ABLAK` | keret |
| Teljes nézet | `ZE`, `TELJES` (Home) | |
| Előző nézet | `ZP`, `ELŐZŐ` | legfeljebb 30 nézet vissza |
| Rétegek | `LA`, `LAYER`, `RÉTEGEK` | |
| Tulajdonságok | `PR`, `PROPERTIES` (Ctrl+1) | |
| Nyomtatás PDF-be | `PLOT`, `PRINT`, `NYOMTAT` | lásd lent |
| Visszavonás / újra | `U`, `UNDO` / `REDO`, `ÚJRA` | Ctrl+Z / Ctrl+Y |
| Mind kijelölése | `ALL`, `MIND` | Ctrl+A |

Az üres Enter, a szóköz és a (mozdulatlan) jobb kattintás befejezi a parancsot, illetve ha nincs futó parancs,
megismétli az előzőt. Az Esc megszakítja a parancsot, parancs nélkül törli a kijelölést. A ↑ és ↓ nyíl a korábbi
bevitelek között lapoz. A rajzlapon gépelt szöveg a parancssorba kerül.

> **Tipp:** Ha egy beírt szó egyben pontnév is, parancs közben a pont élvez elsőbbséget.

#### Pontbevitel a parancssorban

| Bevitel | Jelentés |
|---|---|
| kattintás | pont az illesztéssel |
| `102` vagy `p102` | pontszám: a Geodéziai számítások pontjai, a betöltött koordinátajegyzék, a segédrajz S-pontjai és az állomány részletpontjai közül |
| `Y X` | abszolút EOV-koordináta (X Y sorrendben is felismeri) |
| `@dY dX` | relatív eltolás az előző ponthoz képest |
| `@távolság<irányszög` | poláris: az irányszög északtól, az óramutató járásával; pl. `@25<45-30-15`, `@25<45 30 15` vagy `@25<45.5` |
| `t5`, `5.0` vagy `5` | 5 m a kurzor irányában az előző ponttól |

Tizedesvessző is elfogadott. Parancs nélkül beírt koordinátára a nézet odaugrik.

#### Kijelölés

- Kattintás: egy objektum (előbb a segédrajz, aztán épület, aztán földrészlet); Shift + kattintás: hozzáadás.
- Keret balról jobbra: csak a teljesen benne lévők; jobbról balra (szaggatott keret): minden, amit érint.
- Ctrl+A: minden látható segédrajz-elem; Esc: kijelölés törlése.
- A kijelölés történhet a parancs előtt vagy után (utóbbinál Enter indítja a parancsot).
- **Fogók:** a kijelölt segédrajz-elem négyzeteire kattintva a pont áthelyezhető (kattintással vagy beírt `@dY dX`,
  koordináta). Zárolt rétegen nem működik.
- Dupla kattintás: segédrajz-elemen a Tulajdonságok paletta, E-ING objektumon az adatlap („<TÍPUS> – adatok”,
  kódlistás választókkal; a `*` a kötelező mező).
- Ctrl+C és Ctrl+V: másolás és beillesztés a kurzorhoz.

#### Illesztés és kapcsolók

Az alsó sáv kapcsolói: „Módok ▴”, „Illesztés”, „Derékszög”, „Poláris”, „Rács”, „Rétegek”, „Tulajd.”, „Képernyő”.

| Billentyű | Kapcsoló |
|---|---|
| F3 | Illesztés be/ki |
| F7 | Rács |
| F8 | Derékszög (az előző szakaszhoz igazodik) |
| F10 | Poláris követés |
| F11 | Teljes képernyő |
| Home | Teljes nézet |

Illesztési módok („Módok ▴” menü): „Végpont, töréspont, pont”, „Felezőpont”, „Középpont”, „Negyedpont”,
„Metszéspont”, „Merőleges talppont”, „Vonalra (legközelebbi)”. Ugyanitt állítható a poláris lépés: 5°, 10°, 15°
(alapértelmezés), 30°, 45° vagy 90°.

Nagyítás: egérgörgő a kurzor körül; mozgatás: jobb vagy középső gombbal húzva. A bal alsó sarokban léptékvonal, az
állapotsorban a kurzor Y, X koordinátája látszik.

#### Rétegek és tulajdonságok

- **„Rétegek”** ablak: az „E-ING ÁLLOMÁNY” részben csoportonként kapcsolható a láthatóság (Földrészletek, Alrészletek,
  Minőségi osztályok, Épületek, Megszűnő határok, Részletpontok, Pontszámok, Hrsz-feliratok, Címkoordináták, „Külső és
  Geodéziai számítások pontjai”). A „SEGÉDRAJZ” részben saját rétegek hozhatók létre („Új réteg”), láthatók/rejtettek,
  zárolhatók (a zárolt nem módosul), és színük van. A kijelölt réteg az aktuális: oda kerülnek az új objektumok.
  Alaprétegek: SEGED és MERET.
- **Rajztípus** (Nézet menü): „E-ING térkép”, „változási vázrajz” vagy „mérési vázlat” – egy kattintással beállítja a
  hozzá illő rétegkészletet.
- **„TULAJDONSÁGOK”** paletta: a kijelölt objektum adatai. Segédrajznál a réteg, a koordináták, a sugár, a név és a
  szöveg szerkeszthető („Alkalmaz”); E-ING objektumnál a típus, hrsz, felirat, GEOBJ_ID, állapot, jogi és számított
  terület látszik, az „Adatok szerkesztése…” gomb a mezőket nyitja meg.

#### Adatcsere a CAD-programmal

- Fájl › „DXF export (CAD-hez)…”: `<név>_eing.dxf` az E-ING rétegekkel, az új/módosult objektumok külön rétegen, a
  teljes segédrajz, és üres szerkesztőrétegek (EING_VAGO, EING_EPULET_UJ, EING_RESZ). Minden szöveg Arial
  betűtípusú (az ékezetes betűk minden CAD-programban jól jelennek meg); a címkoordináta jelkulcsként (blokk: kör
  ponttal) és a házszámmal kerül át, a feliratok réteg szövegei is.
- Fájl › „Rajzelemek DXF-ből…”: a DXF vonalai, törtvonalai, körei, ívei, pontjai és szövegei a segédrajzba kerülnek. Az
  EING_* állományrétegek tartalmát nem hozza be; az EING_VAGO / EING_EPULET_UJ / EING_RESZ réteg tartalma a SEGED rétegre
  kerül. Így a vágóvonal a CAD-programban is megrajzolható.

### Jogi terület

A Terület menüben választható, hogyan kezelje a program a kerekítésből adódó kis területi eltérést:

- **„Jogi terület: ráosztás”** (alapértelmezés): az eltérés a kiinduló földrészletek összegére osztódik rá (ha kisebb,
  mint a földrészletek száma m²-ben), így az új területek összege megegyezik a régiekével.
- **„Jogi terület: községi gyűjtő”**: minden földrészlet a saját számított (kerekített) területét kapja, a különbözet a
  területszámítási tábla „községi gyűjtő” sorába kerül. A napló kiírja: „területi eltérés a községi gyűjtőbe: ±d m²”.

### Munkaterület (változásvezetési mód)

1. Jelölje ki a munkába bevont földrészleteket.
2. Terület › „Munkaterület: a kijelölt földrészletek”.
3. Ezután csak a munkaterület objektumai jelölhetők ki és szerkeszthetők; a többi halványan látszik, a munkaterület
   határa szaggatott vonallal.
4. Töréspont sem mozdítható el, ha munkaterületen kívüli objektum is használja.
5. Kikapcsolás: Terület › „Munkaterület megszüntetése”.

A mentett GML-ben a szomszédos objektumok változatlanok maradnak; ha mégis módosulna egy kívüli objektum, az ellenőrzés
figyelmeztet (MUNKATERULET).

### Aranykorona

A kataszteri tiszta jövedelem nincs benne a GML-ben, ezért meg kell adni:

1. Vázrajz › „Aranykorona-értékek (AK/ha)…”.
2. A változásban előforduló minden művelési ág – minőségi osztály párhoz írja be az AK/ha értéket a település
   osztályozási táblája szerint.
3. „Mentés”. A program településenként megjegyzi az értékeket.

A területkimutatás (PDF és táblázat) AK-oszlopába a terület (ha) × AK/ha kerül, földrészletenként és mindösszesen. Ha a
változásban nincs minőségi osztályba sorolt termőföld, a program jelzi (kivett területnek nincs aranykorona-értéke).

### Beépítettség

Külön menüpont nincs: a területkimutatás „változás utáni” részében földrészletenként, az összesítő sor Megjegyzés
oszlopában szerepel (például „beépítettség 14,0 %”) – az épületek területe a földrészlet területéhez képest.

### Ellenőrzés

Ellenőrzés › „Ellenőrzés futtatása” (F9). Az eredmény az „Ellenőrzés” fülön jelenik meg; egy sorra kattintva a rajz a
hibás helyre ugrik. A „Következő hiba” sorban végiglépteti a tételeket. Minden sor megmondja a hiba fajtáját és a
konkrét objektumot (pl. „Címkoordináta 12 (144/1): a KCR-azonosító mező üres, pedig egész számot vár”); ha a hiba már a
kapott adatszolgáltatásban is így volt, ezt is jelzi. A kapott adatban üresen érkező, nem kötelező számmezőket (pl.
KCR-azonosító) a program mentéskor elhagyja – a szabvány szerint ez ugyanazt jelenti.

Az ellenőrzések (zárójelben a beállításokban látható név):

| Kód | Mit vizsgál |
|---|---|
| SEMA | séma (XSD, az E-ING GML 2.8 séma) |
| OBJ_FELS, RETEG, RETEG_NEV | objektumféleség rétegenként, réteg, rétegnév |
| KOTELEZO | kötelező mezők |
| MUVEL_AG, MIN_OSZT | művelési ág, minőségi osztály (kódlisták) |
| TELEPULES, FEKVES, MINOSEG | település, fekvés, minőség |
| GEOMETRIA, KORULJARAS | geometria, körüljárás |
| KIS_TERULET, TERULET, TERULET_OSSZEG | kis terület; jogi és számított terület egyezése (1 m²-en belül); területösszegek |
| HRSZ | helyrajzi szám |
| ATFEDES, LEFEDES, ALRESZLET, ALATORES | átfedés, lefedés, alrészletek, alátörés-szabályok |
| EPULET_SZAM, EPULET_FELIRAT, EPULET_HATAR | épület sorszáma, felirata, épület a földrészleten |
| FRSZ_ID, ALR_ID | kapcsolati mezők |
| VALTOZAS, PONTSZAM | változás, pontszám-egyediség |
| RESZLETPONT | részletpont minden töréspontban (0,01 m tűréssel) |
| PONT_KOZEL | két részletpont 2 cm-en belül, eltérő pontszámmal (1 mm-en belül hiba, fölötte figyelmeztetés) |
| CIMKOORD | a címkoordináta a saját földrészletére esik, és nem töréspontban van |
| EGYENES | majdnem egyenes töréspont (figyelmeztetés, csak a változó földrészleteken és épületeken): a pont 8 mm – 2 cm-re van a két szomszédját összekötő, legalább 10 m-es egyenestől. Ha a határ valójában egyenes, ez területeltérést okoz (az üzenet megírja, kb. hány m²-t), és az E-ING kifogásolhatja. Dupla kattintás a soron: „Igen” – a program az egyenesre vetíti a pontot (minden földrészletben és épületben együtt); „Nem” – törli (csak ha itt más határ nem törik meg); „Mégse” – marad. 8 mm alatt az eltérés a cm-es koordinátakerekítés zaja, 2 cm fölött szándékos törés. |
| MUNKATERULET | munkaterületen kívüli módosítás |

**„Ellenőrzési beállítások…”:** jelölőnégyzetekkel kapcsolható, mely ellenőrzések fussanak („Mind be”, „Mentés”,
„Mégse”). A program megjegyzi. A kikapcsolt ellenőrzések üzenetei nem jelennek meg – leadás előtt ajánlott mindet
bekapcsolni.

> **Figyelem:** A beállítás mindenhol érvényes: az ellenőrzésnél, mentéskor („Mented így is?”), a vázrajz
> készítésekor és a hibák magyarázatánál is.

**„Hibák magyarázata (szövegesen)”:** a hibák közérthető magyarázata és teendői a Napló fülre. Beállított AI esetén az AI
fogalmaz, AI nélkül a beépített teendőlista jelenik meg.

**„Ellenőrző mérés (betöltött koordinátákból)…”:**

1. Töltse be a mért pontok koordinátajegyzékét (Fájl › „Koordinátajegyzék betöltése…”; ha még nincs, a program felajánlja).
2. Adja meg a hibahatárt méterben (alapból 0,10).
3. A program pontszám szerint összeveti a mért pontokat az állomány részletpontjaival, a naplóba írja a hibahatáron
   kívülieket, és táblázatba menti a jegyzőkönyvet (`<név>_ellenorzo_meres.xlsx`: Pontszám, ΔY, ΔX, Eltérés, Megfelel).

### Vázrajz és területkimutatás

1. Vázrajz › „Változási vázrajz és területkimutatás…”.
2. Töltse ki a „Változási vázrajz adatai” űrlapot: „Készítő (cég) neve”, „Székhelye”, „Földmérő neve”, „Földmérő
   igazolvány száma”, „Minősítési szám”, „Minőségtanúsító (ha kell)”, „Készítés helye”, „Munkaszám”, „Adatszolgáltatás
   iktatószáma”, „A változás jellege” (előre kitöltve), „Méretarány” (automatikus, vagy 1:100 … 1:10000). A céges
   adatokat a program megjegyzi.
3. Ha az ellenőrzés hibát talált, a program megkérdezi, elkészítse-e így is (munkapéldánynak).
4. Elkészül a `<név>_vazrajz.pdf` (automatikusan megnyílik) és a `<név>_teruletkimutatas.xlsx`.

A vázrajz tartalma a 8/2018. (VI. 29.) AM rendelet szerint: fejléc (készítő, munkaszám, település és fekvés,
iktatószám, a változás jellege, méretarány); előtte–utána állapot a szomszédos határokkal; új határ vastag vonallal,
megszűnő határ áthúzással, régi hrsz áthúzva; északjel és „A vázrajz méretek levételére nem alkalmas.”; jelmagyarázat;
címkoordináták; lábrész a záradék és az aláírás helyével; „A változási vázrajz a területkimutatással együtt érvényes!”.
A területkimutatás „A változás előtti állapot” és „A változás utáni állapot” lapja: Hrsz, Alrészlet, Művelési ág, Min.
o., Terület (m²), Kat. tiszta jöv. (AK), Megjegyzés, összesítő sorokkal.

### Vezetékjog több földrészleten át

Vezetékjog (szolgalmi jog területe) esetén a sáv sok földrészletet érint, és a beadáshoz földrészletenként külön
változási állomány kell. A program menete (E-ING objektumok › Vezetékjog, vagy az Épület menü végén):

1. **Érintett földrészletek az igényléshez.** Nyiss meg egy, a területet lefedő állományt, rajzold meg a vezeték
   tengelyét vonallal (`VONAL` / `PVONAL`, vagy töltsd be DXF-ből), jelöld ki, majd **Sáv** (`VJ`). Add meg a sáv
   szélességét a tengelytől balra és jobbra (méter), és kattints az „Érintett földrészletek (CSV)” gombra. Elkészül a
   `<név>_vezetekjog_igenyles.csv` – az E-ING tájékoztatója szerinti alakban: soronként település; fekvés
   (Belterület / Külterület / Zártkert); hrsz, pontosvesszővel, fejléc nélkül, UTF-8 (BOM-mal). Egy állományba csak
   egy település és fekvés kerülhet, ezért ha a sáv több településen vagy fekvésen halad át, csoportonként külön fájl
   készül (`<név>_vezetekjog_igenyles_<település>_<fekvés>.csv`). Ezzel igényelhető az adatszolgáltatás. Az 1 m²-nél
   kisebb érintettség (a sáv csak súrolja a határt) nem kerül be.
2. **Áttekintő állomány.** A kapott adatszolgáltatásokat (GML, ZIP, ASICE – több is kijelölhető) az **Áttekintő**
   egy állományba vonja (`<első>_attekinto.gml`), a közös objektumok egyszer szerepelnek. A program megjegyzi, melyik
   földrészlet melyik adatszolgáltatásból jött.
3. **Szolgalmi jogi terület.** Jelöld ki a nyomvonalat, **Sáv**, majd „Szolgalmi jogi terület létrehozása”: minden
   érintett földrészletre a sáv és a földrészlet metszete kerül szolgalmi jogi területként (Szolgalmi joggal érintett
   területek réteg, BH01, a földrészlet hrsz-ével, a jogi terület a számított terület egész m²-re kerekítve), a
   töréspontokban új részletponttal. A felirat alapból üres: ekkor földrészletenként római szám kerül rá („I.”,
   „II.” …, az E-ING 2.8 attribútumtáblájának példája szerint), a földrészlet meglévő szolgalmi jogi területeinek
   feliratát kihagyva; ha beírsz valamit, az kerül minden területre.

> **Figyelem – beadás.** Az E-ING 2026. november 14-i tájékoztatója („Jogszabályváltozással összefüggő tájékoztatás
> földmérők számára”, landing.eing.foldhivatal.hu › Hírek) szerint az új miniszteri rendelet hatálybalépéséig az
> újonnan bejegyzendő jogot (vezetékjog, szolgalmi jog) **nem az E-ING-ben**, hanem a régi módon (postán, e-papíron,
> ügyfélszolgálaton) kell benyújtani, a 8/2018. AM rendelet szerinti munkarészekkel; feltétel, hogy az
> adatszolgáltatás az E-ING-ből történjen. Az érintett földrészletek CSV-je és az áttekintő most is használható; a
> szolgalmi jogi terület GML-je a rendelet hatálybalépése után adható be. A program ezt a Vezetékjog ablakban, a
> szétosztás összesítőjében és a beadási csomag megjegyzései között is kiírja. Visszavonható (Ctrl+Z). Ugyanabba a változási állományba
   telekalakítás nem tehető.
4. **Szétosztás.** A **Szétosztás** földrészletenként külön változási állományt készít a választott mappába
   (`<név>_<hrsz>.gml`): mindegyik a földrészlet saját adatszolgáltatására épül, és csak a saját szolgalmi jogi
   területét és a hozzá tartozó új részletpontokat tartalmazza. Ha az áttekintőben más változás is van (pl. épület),
   a program szól, és nem bont.

Ha csak egy adatszolgáltatásod van, a 2. lépés kimarad; a szétosztás ekkor a megnyitott állományra épül.

### Beadási csomag

Ellenőrzés › „Beadási csomag” (vagy Vázrajz › „Beadási csomag (minden beadandó egy mappába)…”). A program lefuttatja
az ellenőrzést (hibánál megkérdezi, elkészítse-e munkapéldánynak), bekéri a vázrajz adatait (a céges adatokat, a
munkaszámot, az iktatószámot, a mérési módszert és a műszert megjegyzi), és a GML mellé, a `<név>_beadas` mappába
elkészíti:

| Fájl | Tartalom |
|---|---|
| `<név>_valtozas.gml` | a változási állomány – csak ha van változás (nem változtató munkánál nem kell) |
| `<név>_vazrajz.pdf` | változási vázrajz területkimutatással |
| `<név>_meresi_vazlat.pdf`, `<név>_meresi_vazlat_dxf.zip` | mérési vázlat és DXF-je tömörítve |
| `<név>_koordinatajegyzek.pdf` | alappontok, új és megszűnő részletpontok pontszám szerint, cm élességgel (mért pontszámmal); új címkoordináták méter élességgel |
| `<név>_muszaki_leiras.pdf` | általános adatok, a változás (előtte–utána területek), felhasznált adatok és EOV, mérési módszer és műszer (ha megadtad), pontok, az ellenőrzés eredménye, keltezés és aláírás helye |

A műszaki leírásba csak az állományból kiolvasott és a megadott adatok kerülnek; ami nincs megadva, az kimarad.
A naplóba a program kiírja a változó objektumok darabszámát fajtánként (pl. „Lakóépület: 1 új; Terasz: 1 új;
Alrészlet: 2 új, 1 törölt”). Ez tájékoztató a vizsgálati díjhoz, mert az épületelemek (terasz, lépcső, pillér stb.)
külön tételként számíthatnak. A díjat a földhivatal állapítja meg, a program nem számol díjat.

Az adatok között a **„Régi rendszerben (E-ING előtt) már záradékolt vázrajz újrazáradékolása”** jelölő (a program
állományonként megjegyzi): bejelölve a csomag figyelmeztet, hogy az E-ING 2026. 11. 14-i tájékoztatása szerint az
előzetesen nyilvántartásba vett vázrajz újrazáradékolását az új miniszteri rendelet hatálybalépéséig nem az E-ING-ben,
hanem a régi módon (postán, e-papíron, ügyfélszolgálaton) kell benyújtani.
A program ellenőrzi a fájlok méretét (az E-ING legfeljebb 25 MB-ot fogad); ha valami nagyobb, vagy valami nem
készült el (pl. vázrajz földrészlet-változás nélkül), megírja a problémát és a megoldást.

### Kitűzési dokumentáció

Ellenőrzés › „Kitűzés” (vagy Vázrajz › „Kitűzési dokumentáció…”) – telekalakítás, határrendezés vagy kitűzés után,
az új határpontokból, a GML mellé:

- `<név>_kituzes_pontok.csv` – „Pontszám;Y;X;Kód”, a terepi kézivezérlőbe tölthető;
- `<név>_kituzesi_vazlat.pdf` – a változás környéke kitűzési méretekkel (a változott földrészletek azon
  határszakaszai, amelyeknek legalább egyik vége új pont); a méretek csak a vázlatra kerülnek, a rajzon nem maradnak;
- `<név>_kituzesi_jegyzokonyv.pdf` – a kitűzött pontok (pontszám, Y, X) kitöltendő rovatokkal: a kitűzés helye és
  ideje, az állandósítás módja, a jelenlévők (név, minőség, aláírás), észrevételek, a földmérő aláírása.

Ha nincs új határpont, a program megírja, mi a teendő.

### Mérési vázlat egy kattintással

Ellenőrzés › „Mérési vázlat” (vagy Vázrajz › „Mérési vázlat (PDF + zippelt DXF)”). A program kérdés nélkül elkészíti
a GML mellé:

- `<név>_meresi_vazlat.pdf` – a változás környéke (az érintett és új objektumok, a közeli mért pontok, tartalékkal)
  A4-en vagy A3-on, álló vagy fekvő lapon, a legnagyobb méretarányban, amelyben kifér (1:200, 1:250, 1:500,
  1:1000 …). A lapon: földrészletek, épületek, részletpontok pontszámmal, új határ zölden, megszűnő határ piros
  szaggatottal, segédrajz és méretek, északjel, léptékvonal, jelmagyarázat, fejléc (település, hrsz, munkaszám,
  adatszolgáltatás iktatószáma, készítő, dátum). Ha be van töltve a terepi koordinátajegyzék (Pontok és méretek ›
  „Mért pontok”), az új pontoknál a mért pontszám is ott áll, és a nem E-ING mért pontok (pl. kerítés, ellenőrző
  pont) narancs kereszttel kerülnek a lapra. A pontszámok a 11. melléklet szerint: az új pontszám piros, aláhúzott,
  mellette az eltérő mért pontszám zöld, dőlt, aláhúzott. A jelmagyarázatba a lapon lévő méretfajták is bekerülnek.
- `<név>_meresi_vazlat_dxf.zip` – ugyanez vektorosan, DXF-ben, tömörítve: az E-ING a mérési vázlatot zippelt DXF-ként
  fogadja (a tömörítetlen DXF-et elutasítja). A nem E-ING mért pontok a MERT_PONTOK rétegen vannak.

A munkaszámot és az iktatószámot a „Változási vázrajz adatai” űrlapról veszi (állományonként megjegyzi); ha még
hiányzik, az állapotsor szól. A PDF elkészülte után automatikusan megnyílik. A rajz rétegeinek állapota nem változik.

### Koordinátajegyzék, szomszédok, jegyzőkönyvek

| Menüpont | Kimenet |
|---|---|
| Vázrajz › „Koordinátajegyzék (új és megszűnő pontok)…” | `<név>_koordinatajegyzek.xlsx`: új és megszűnő pontok külön (Pontszám, Y, X, Pontkód), területszámítás lappal |
| Fájl › „Új pontok koordinátajegyzéke…” | CSV (`pontszám;Y (EOV);X (EOV);pontkód`) |
| Vázrajz › „Érintett szomszédok (kiértesítéshez)…” | lista a Napló fülre és `<név>_szomszedok.xlsx`: Hrsz, Közös határ (m), Érintett földrészlet, valamint kitöltendő oszlopok: Tulajdonos(ok), Értesítés módja, Megjegyzés |
| Terület › „Területszámítási jegyzőkönyv (koordinátákból)…” | `<név>_teruletszamitas.xlsx`: a változott földrészletek töréspontjai, számított és jogi terület, eltérés |
| Ellenőrzés › „Ellenőrző mérés…” | `<név>_ellenorzo_meres.xlsx` |
| Vázrajz › „Változás leírása (szövegesen)” | a változás szöveges leírása a Napló fülre (AI-val vagy sablonból – ellenőrizze!) |

### Méretezés

- Vázrajz › **„Új határok méretezése”**: méret kerül az új és a módosult földrészletek minden új határszakaszára
  (a kettévágott régi határok darabjaira is).
- Vázrajz › **„Ortogonális méretezés (a rajzolt alapvonalra)”**: előbb rajzoljon egy alapvonalat (Vonal) – vagy jelölje
  ki –, majd indítsa a parancsot. Az új részletpontok abszcisszája és ordinátája („pontszám: abszcissza / ±ordináta”)
  kerül a rajzra, a talppontig húzott merőlegessel.

Mindkettő a segédrajz MERET rétegére kerül: szerkeszthető, nyomtatható, és DXF-be is kimegy.

### Raszteres háttér

1. Nézet › „Raszteres háttér betöltése…”.
2. Válasszon georeferált képet: TIFF/GeoTIFF, JPG, PNG vagy BMP, világfájllal (.tfw, .jgw, .pgw, .bpw, .wld) vagy
   GeoTIFF-címkékkel (pl. ortofotó, szkennelt térkép). Több háttér is betölthető.
3. Nézet › „Háttér halványítása / élesítése” vált a halvány és az éles megjelenés között.
4. Nézet › „Raszteres hátterek eltávolítása”.

Ha a képhez nincs georeferálás: „A képhez nem található georeferálás (világfájl vagy GeoTIFF-címke).” Elforgatást
tartalmazó világfájlnál a kép elforgatás nélkül jelenik meg.

### Nyomtatás és képexport

- **Nyomtatás PDF-be** (Fájl menü vagy `PLOT`): először a lapméret és tájolás („A3 fekvő”; A4–A0, álló vagy fekvő) és
  szükség esetén a méretarány (pl. `1:500`; üresen a nézethez igazodik), majd a szövegmező címe (nem kötelező). A lapra
  a rajz, keret, északjel, léptékvonal és a méretarány kerül. Kimenet: `<név>_rajz.pdf`, automatikusan megnyílik.
- **Kép mentése (SVG, PNG)…**: a jelenlegi nézet vektoros SVG-ként vagy PNG-ként.
- **Rajz másolása a vágólapra**: PNG-kép, amely beilleszthető egy iratba.

### Eszközök

- **„Szöveges parancs…”**: magyar mondattal adható utasítás, pl. „a 103-at oszd fel 3 egyenlő részre az utcával
  párhuzamosan”. Előbb a beépített, szabályalapú értelmező fut; ha az nem egyértelmű, a beállított AI. Végrehajtás előtt
  a program megmutatja az értelmezést, és megkérdezi: „Végrehajtod? (Visszavonható.)”. Felismert minták: egyesítés,
  átnevezés („nevezd át … legyen …”), osztás egyenlő részekre vagy adott területtel (párhuzamos vagy forgó, utca / észak
  / dél / kelet / nyugat irány), határrendezés a rajzolt vonallal, művelési ág és minőségi osztály, ellenőrzés,
  kijelölés.
- **„Pontok vonallá (pontszámokból)…”**: pontszámok szóközzel; ha az utolsó egyezik az elsővel, zárt alakzat lesz.

### E-ING adatigénylés

A földmérési adatszolgáltatást az E-ING felületén a földmérő a saját ügyfélkapus belépésével és érvényes földmérő
igazolvánnyal igényli. A program ezt előkészíti, de **a belépési adatokat nem kéri, nem tárolja, és Ön helyett semmit
nem küld be**.

#### Előkészítés

1. Jelölje ki a munkába bevont földrészleteket, vagy rajzoljon zárt alakzatot a munkaterület köré.
2. E-ING › „Adatigénylés előkészítése…”.
3. Ellenőrizze a kitöltött mezőket – mindegyik mellett „Másol” gomb van (a böngészős űrlapba illesztéshez):
   „Település”, „Fekvés”, „Helyrajzi szám(ok)” (a kijelölésből), „A munka jellege” (Telekalakítás, Épület feltüntetése
   / változás, Művelési ág változása, Határkitűzés, Kisajátítás, Szolgalmi jog / vezetékjog, Telekhatár-rendezés, Egyéb
   változás – szabadon is írható), „Munkaszám”, „Megbízó” (a legutóbbit megjegyzi), „Megjegyzés”.
4. „Munkaterület”: „kijelölt földrészletek”, „a rajzolt zárt alakzat(ok)”, „kijelölt + rajzolt” vagy „nincs
   munkaterület”; „Ráhagyás (m)”: a munkaterület körüli sáv (alapból 0).
5. Szükség esetén a „Megbízólevél…” gombbal csatolja a megbízólevelet / meghatalmazást (PDF).
6. „Csomag elkészítése és E-ING megnyitása” vagy „Csak a csomag”. A program megkérdezi, hová kerüljön a csomag.

A csomag egy `igenyles_<munkaszám>` (munkaszám nélkül `igenyles_ÉÉÉÉHHNN`) mappába kerül: `osszefoglalo.txt`,
`igenyles.json`, `munkaterulet.gml` (EOV), `munkaterulet.dxf` (MUNKATERULET réteg) és a megbízólevél másolata. Az
összefoglaló a vágólapra is kerül, a mappa megnyílik, és (az első gombnál) a böngészőben megnyílik az E-ING belépési
oldala. A letöltések figyelése automatikusan bekapcsol.

#### Az adatszolgáltatás átvétele

Az FTTR az adatszolgáltatást hrsz-enként egy-egy aláírt konténerben (`.asice`) adja, gyakran több konténert egy ZIP-be
csomagolva. Egy konténerben van a térképi kivágat (GML), a földkönyv (XML és PDF), a szomszédos földrészletek földkönyve,
a kísérőbizonylat és a metaadatok. **Semmit nem kell kézzel kibontani**: a program elfogadja

- a letöltött **ZIP**-et (benne ASICE-konténerek, GML vagy további ZIP);
- egy **ASICE**-konténert;
- egy **GML**-t;
- egy **mappát** (Fájl › „Adatszolgáltatás mappából…”), amelyben ezek vannak.

Megnyitáskor a program
1. mindent kibont a ZIP mellé, egy `<név>_kibontva` mappába, konténerenként külön almappába – a PDF-ek (földkönyv,
   kísérőbizonylat, záradék) ott kézzel is elérhetők;
2. a GML-eket **egy állománnyá vonja össze**: az átfedő objektumok (azonos objektumazonosító) egyszer szerepelnek; az
   összevont állomány `<név>_osszevont.gml` néven a kibontási mappába kerül, a munka ebből folyik;
3. beolvassa a **földkönyvi adatokat** (cím, terület, művelési ág, kivett / közterület, a jogosultak neve és hányada) –
   ezek kijelöléskor az **Adatok** fülön látszanak;
4. megmutatja az **import-összesítőt** (lásd lent).

Hogyan nyitható meg:
- **Letöltés-figyelés** (E-ING › „Letöltések figyelése (új adatszolgáltatás)”): a program 3 másodpercenként nézi a
  Letöltések mappát; ha új, teljesen letöltött ZIP, ASICE vagy GML érkezik, amely E-ING-adatszolgáltatás, felajánlja a
  megnyitását.
- **Kézzel:** Fájl › „Megnyitás (GML, ZIP, ASICE)…” (Ctrl+O), vagy E-ING › „Kapott adatszolgáltatás megnyitása (ZIP,
  ASICE vagy GML)…”.
- **„E-ING megnyitása a böngészőben”**: az E-ING belépési oldala (ügyfélkapus azonosítással).

#### Import-összesítő

Megnyitás után rögtön megjelenik (később: Ellenőrzés › „Import-összesítő…”). Két füle van:
- **Rétegek:** rétegenként az objektumok száma.
- **Hibák, figyelmeztetések:** a kapott térkép hibái, amelyek miatt a szerkesztés vagy a leadás elakadhat – mindegyik
  konkrét helyen, EOV-koordinátával:
  - *árva részletpont* – egyetlen határ vagy épület töréspontja sem;
  - *ismétlődő pont* – ugyanazon a helyen két részletpont; *ugyanaz a pontszám két helyen* (5 m-en belül);
  - *töréspont részletpont nélkül*;
  - *nem csatlakozó határ* – egy földrészlet töréspontja a szomszéd határára esik, de a szomszédnak ott nincs
    töréspontja; *nem illeszkedő töréspont* – két földrészlet töréspontja 1–20 cm-re van egymástól;
  - *majdnem egyenes töréspont* – egy földrészlet vagy épület töréspontja 8 mm – 2 cm-re van a két szomszédját
    összekötő, legalább 10 m-es egyenestől (a becsült területhatással); javítani az Ellenőrzés lapon lehet (EGYENES);
  - *földrészletek átfedése*, *hézag a földrészletek között*;
  - *címkoordináta a földrészleten kívül*, *geometria nélküli objektum*.

A „Tételek” listával fajtánként szűrhető; egy sor dupla kattintásra vagy a „Kijelölés a térképen” gombbal a rajzon
megjelenik (piros célkereszt, a hozzá tartozó objektum kijelölve). A lista másolható (táblázatba illeszthető) és
CSV-be menthető.

#### Adatok fül – a kijelölt objektum adatai

Ha egy objektumra kattintasz (földrészlet, épület, részletpont, címkoordináta), az alsó részen az **Adatok** fül
mutatja minden adatát érthető néven (a kódok mellett a jelentésük, pl. település neve, művelési ág), a számított
területet és kerületet, pontnál a koordinátát, és ha az adatszolgáltatásban volt földkönyv, a földkönyvi adatokat is
(cím, földkönyvi terület, művelési ág, kivett, közterület, jogosultak és hányaduk). A kijelölt objektum a rajzon kék;
a címkoordináta jelkulccsal (kör, a közepén ponttal) és a házszámmal látszik.

#### Igénylések naplója

E-ING › „Igénylések naplója…”: Dátum, Munkaszám, Település, Hrsz, Munka jellege, Állapot („előkészítve”, illetve
„megérkezett (dátum)”).

> **Tipp:** A megérkezett adatszolgáltatást a program a helyrajzi számok (és a település) alapján kapcsolja a
> megfelelő igényléshez, így párhuzamos igényléseknél sem keveredik.

### Ismert korlátok

- A rendelet területi hibahatár-képletei még nincsenek beépítve; a program a jogi és a számított terület egyezését
  (1 m²-en belül) ellenőrzi.
- Az új részletpontok jelkulcsa az állomány meglévő részletpontjaitól öröklődik.
- Az EÖI-k, a jogok és tények területei csak megjelennek és ellenőrződnek; szerkesztésük kézi munka.
- A koordinátajegyzék betöltésekor a program megkérdezi az oszlopelválasztót és a tizedesjelet (előnézettel,
  felismert alapértékkel); a választást megjegyzi.
- Az első éles munkánál érdemes a kimenetet az FTTR ellenőrzésével összevetni.

### Gyakori üzenetek

| Üzenet | Teendő |
|---|---|
| „Előbb nyisd meg az adatszolgáltatási GML-t (vagy a próbaállományt).” | Fájl › Megnyitás |
| „Jelölj ki pontosan egy földrészletet, és rajzolj legalább egy vágóvonalat.” | jelöljön ki egy földrészletet, rajzoljon vonalat |
| „A vágóvonal nem osztja ketté a földrészletet…” | a vonal végei lógjanak túl a határon |
| „N új földrészlet keletkezik, de M helyrajzi szám van megadva.” | igazítsa az új hrsz-ek számát |
| „Az egyesítendő földrészletek nem alkotnak egybefüggő területet.” | csak szomszédos földrészletek egyesíthetők |
| „Egy változási állományban egy telekalakítási típus kezelhető…” | külön állományban készítse a másik változást |
| „A munkaterületen kívüli objektum nem szerkeszthető…” | bővítse vagy szüntesse meg a munkaterületet |
| „Nem értelmezhető: „…” (parancs, pontszám, Y X, @dY dX, @táv<irányszög, t5)” | ellenőrizze a beírt pontot |
| „Ez nem földrészlet- vagy épület-töréspont…” | a töréspont-parancshoz töréspontra kattintson (az illesztés jele mutatja) |

## Kitűzés előkészítés

### Mire való?

Tervrajzból (DXF vagy DWG) kitűzendő pontok listáját készíti GNSS-vezérlőhöz; a nyomvonalat keresztező közművekhez
keresztezési pontokat, a gázvezeték mellé védőtávolság-pontokat ad.

### Munkamenet

1. **„1. Tervrajz (DXF vagy DWG)”**: „Tallózás…”, majd (ha nem töltődött be magától) „Betöltés”. DWG-t a gépen lévő,
   COM-felülettel elérhető CAD-program alakít át a háttérben (1–2 perc).
2. **„3. Kitűzendő rétegek”** fül: jelölje be a kitűzendő rétegeket (kattintás a ✓ oszlopban, vagy szóköz).
   - „Javasolt”: a program kijelöli a tipikus kitűzendő rétegeket (pl. `T_` kezdetű vagy „kitűz” nevű rétegek).
   - „Egyik sem”: mindet kikapcsolja.
   - „AI-javaslat” (csak bekötött AI esetén látszik): a helyi modell besorolja a bizonytalan rétegneveket – nézze át, a modell tévedhet.
   - Dupla kattintás a „Kód a kimenetben” vagy a „Sűrítés [m]” cellán: szerkesztés.
   - Pontot ad: a blokk beszúrási pontja, a pont, a kör és ív középpontja, a vonalak töréspontjai (sűrítéssel adott
     távolságonként is). Az „Összevonási tűrés”-en belüli pontokat a program összevonja.
3. **„2. Számozás és kimenet”**: „Kezdő pontszám” (alapból 100), „Előtag”, „Pontszám blokk-attribútumból”,
   „Összevonási tűrés [m]” (alapból 0,05), „Sorrend” (a rajz sorrendjében, bejárási sorrend, keletről nyugatra, délről
   északra), „CSV formátum”.
4. **„Keresztező közművek”** fül (nem kötelező): „Keresztezések és védőtávolság-pontok”, „a kitűzendő pontok közé”,
   „külön koordinátalista is”; „Védőtávolság közműfajtánként [m]” (Gáz alapból 20, a többi 0 = csak keresztezési
   pont). A nyomvonal a kitűzendő rétegek vonalai. A „Jelentés” gomb a keresztezések listáját mutatja (szelvény, szög,
   koordináták; figyelmeztet a 45°-nál laposabb keresztezésre).
5. Nézze át a jobb oldali **„Kitűzendő pontok”** listát és az előnézetet. A felesleges pontok a „Kijelölt pontok
   törlése (Delete)” gombbal törölhetők, a „Törölt pontok vissza” visszahozza őket.
6. **„Kitűzési csomag…”** (egy kattintással mindent egy mappába), vagy **„Mentés (CSV + xlsx + ellenőrző)…”**
   (csak a koordinátalista és a kísérőfájlok).

### Kitűzési csomag

A „Kitűzési csomag…” gomb a választott mappába egyszerre elkészíti:

| Fájl | Tartalom |
|---|---|
| `<rajz>_kituzes.csv` | a GNSS-vezérlőbe tölthető lista (Point Name, E, N, Elev, Code) |
| `<rajz>_kituzes_koord_list.txt` | táblázat fejléccel (Pontszám, EOV Y, EOV X, mBf, Pontkód) |
| `<rajz>_kituzes.xlsx` | a pontok táblázata |
| `<rajz>_kituzes_pontok.dxf`, `_ellenorzes.scr` | ellenőrzéshez a tervre rátölthető pontok |
| `<rajz>_kituzes_vazlat.pdf` | terepi kitűzési vázlat: áttekintő lap, sűrű területen 1:1000-es részletlapok, a végén pontlista |

A **„Sorszámozott pontkódok a csomagban”** kapcsolóval a pontkód kategóriánként sorszámozott: `KIT_OSZLOP_01`,
`KIT_AKNA_01`, `KIT_SZEKRENY_01`, `KIT_MEGSZAKITO_01`, `KIT_TORES_01` (nyomvonal-töréspont), `KIT_KERESZT_GAZ_01`
(közműkeresztezés), `KIT_VT_GAZ_01` (védőtávolság határa). A pontszám nem változik. A kategóriát a program a pont
kódjából, rétegéből és forrásából ismeri fel.

> **Figyelem:** A védőtávolságot mindig a vonatkozó előírás és az üzemeltető nyilatkozata szerint ellenőrizze.

### CSV formátumok

| Formátum | Tartalom |
|---|---|
| „GNSS-vezérlő: pont,Y,X,Z (fejléc nélkül)” | alapértelmezés |
| „Mérési formátum: Point Name,E,N,Elev,Code” | |
| „Táblázat fejléccel (tabulátor): Pontszám, EOV Y, EOV X, mBf, Pontkód” | .txt |
| pontosvesszős, tizedesvesszővel | táblázatkezelőhöz |
| „Név, Y, X (magasság nélkül)” | |

### Kimenet

A választott koordinátalista mellett: `.xlsx` (Pontszám, EOV Y, EOV X, mBf, Pontkód, Réteg, Forrás),
`_ellenorzes.scr` (CAD-szkript, amely visszarajzolja a pontokat ellenőrzésre), `_pontok.dxf` (KITUZES_PONT,
KITUZES_PSZ, közműpontok KITUZES_KOZMU_<fajta> rétegen), és ha kérte: `_kozmu_koord_list.txt`, `_kozmu_jelentes.txt`.

### Figyelmeztetések

| Üzenet | Jelentés, teendő |
|---|---|
| „N pont nem esik az EOV-tartományba…” | a rajz helyi rendszerű, vagy felcserélt Y–X |
| „N pont messze esik a többitől…” | jelmagyarázat vagy rajzon kívüli jel – törölje a listából |
| „Ismétlődő pontszám: …” | ellenőrizze az attribútumból vett pontszámokat |
| „A rajzban nincs valódi tervmagasság…” | a kimenetben a magasság üresen marad |
| „A DWG átalakításához CAD-program kell…” | mentse a rajzot DXF-be, és azt adja meg |

## Fotódokumentáció

### Mire való?

A terepen készített fényképek (telefon, fényképezőgép) helyadatából (EXIF GPS) EOV-koordinátát számol, a fényképet a
legközelebbi bemért ponthoz vagy oszlophoz rendeli, és fényképes mellékletet készít. A Geodéziai csomag része.

### Munkamenet


1. **„Fényképek kiválasztása…”** – a helyadatot (GPS) tartalmazó fényképek.
2. **„Bemért pontok”** (nem kötelező): koordinátajegyzék (txt/csv) vagy DXF (pontok, blokkok). A program minden
   fényképhez a legközelebbi pontot ajánlja (legfeljebb a megadott távolságon belül). A telefonos helymeghatározás
   3–10 m pontos, ezért a párosítás javaslat: a bizonytalanokat „?” jelöli.
3. Kimenetek: **PDF-melléklet** (fénykép, sorszám, pont, távolság, EOV, irány, dátum, kis helyszínrajz),
   **DOCX-melléklet**, és **fotójelek a rajzba** (DXF: `FOTO` blokk az irány szerint elforgatva, felirattal; ha a
   pontok DXF-ből jöttek, annak másolatába).

## Tervezés

### Mire való?

Tervrajzból (DXF, vagy DWG a gépen lévő CAD-programmal átalakítva) négy feladat, külön füleken: műszaki leírás,
helyrajzi szám-érintettség, szelvényezett tervlapok és nyomtatási nézet. Több fülön is van élő kapcsolat a
futó CAD-programmal.

### Műszaki leírás

1. **„Tervrajz (DXF / DWG)”** – a terv. **„Leírás típusa”**: tervezési, geodéziai vagy általános (mennyiségek).
2. **„Rétegprofil”** (jobbra): melyik réteg vagy blokk mit jelent (gerinc, leágazás, légkábel, földkábel, alépítmény,
   védőcső, oszlop, akna, kötés, szekrény, igényhely, mért pont, helyrajzi szám, utcanév, meglévő közmű, közút).
   Minták `;` jellel, `*` helyettesítővel, kis- és nagybetűtől függetlenül (pl. `*gerinc*; T_KABEL*`). A program az
   e-közmű-kódos (`HI1_…`, `2CON_…`) és a nyilvántartott (`inv_…`) rétegeket nem számítja tervezettnek – ezek a
   „meglévő közmű” kategóriába tartozhatnak. „Alapértékek”: a beépített minták.
3. Töltse ki az **„Adatok”** mezőit (projekt, megrendelő, település, tervező, jogosultság…).
4. **„Adatok kinyerése a rajzból”**: a hosszak, darabszámok, helyrajzi számok, utcák és a keresztezések (a tervezett
   nyomvonal és a meglévő közművek / közutak metszéspontjai) a „Kinyert adatok” mezőbe kerülnek. Ellenőrizze őket.
5. **„Műszaki leírás készítése…”**: DOCX-dokumentum (szövegszerkesztővel nyitható). Ha a település meg van adva,
   a tervezési leírásba „Közműszolgáltatók” fejezet is kerül a beépített adatbázisból (ágazatonként a
   szolgáltatók); saját mintában a `{{szolg_aram}}`, `{{szolg_gaz}}`, `{{szolg_ivoviz}}`, `{{szolg_szennyviz}}` és
   `{{szolgaltatok}}` helyőrző használható. A szöveg csak a rajzból kiolvasott tényekből és a megadott
   mezőkből áll – amit a rajz nem tartalmaz, azt a program nem írja bele.

**Saját forma.** A „Saját DOCX-minta” mezőben megadott dokumentumba a program a `{{helyőrző}}` alakú mezőket tölti ki
(lista: „Használható helyőrzők”). A `{{tartalom}}`, `{{mennyisegek}}`, `{{hrsz_tabla}}`, `{{keresztezesek}}`
helyőrzőt külön bekezdésbe írja: ezek helyére egész fejezet, illetve táblázat kerül. A **„Mintából sablon…”** egy kész,
kitöltött műszaki leírásból készít sablont: megadja, milyen szöveg áll a mintában az egyes adatok helyén, és a
program ezeket helyőrzőre cseréli (AI nélkül). A kitöltetlenül maradt helyőrzőket a program a végén felsorolja.

### Hrsz-érintettség

**Telekforrás.** A telkek két helyről jöhetnek:
- **„Telkek GML-ből”** – az ingatlan-nyilvántartási adatszolgáltatás GML-állománya (amelyet az E-ING modul is
  megnyit). Ebben a földrészletek eleve zárt sokszögek, helyrajzi számmal: lezárás és feliratkeresés nem kell, az
  eredmény a legpontosabb. A nyomvonal a tervrajzból jön; ha a nyomvonal az adatszolgáltatás területén kívül is
  halad, a program ezt jelzi (ott az érintettség nem állapítható meg).
- **A tervrajz telekhatár- és hrsz-rétegei** – ha nincs GML. Ilyenkor a program a vonalakból épít zárt telkeket
  (lásd lent).

1. Adja meg a tervrajzot és a rétegeket: **telekhatár**, **helyrajzi szám** feliratok, **nyomvonal**. A
   „Rétegjavaslat” a rétegnevek alapján kitölti őket (ellenőrizze!); a „CAD-kijelölésből” a CAD-programban kijelölt
   elemek rétegeit veszi át.
2. **„Védősáv (fél szélesség)”**: a nyomvonal két oldalán ennyi méter számít érintett területnek.
3. **Közterületek lezárása.** Az utcák sarkainál nyitva maradt telektömböket a program az úthálózatból képzett
   sávval zárja le (a sáv fél szélessége 5 m):
   - **„Útrétegek a rajzból”** (internet nélkül): a rajz útburkolat-, közút- vagy úttengely-rétegei (pl. `*BURKOLAT*;
     KOZUT*`). Ha a rajzban van ilyen, ez a megbízhatóbb.

   A sávba eső, illetve a széles utcáknál a sáv és a telkek közé eső keskeny (az úttól legfeljebb 15 m-re lévő),
   helyrajzi szám nélküli sokszögeket a program közterületnek veszi; a valódi telkeket (helyrajzi számmal) nem
   sorolja át.
   - **„… OpenStreetMap-úthálózattal is”**: az OpenStreetMap-úthálózat, elsősorban a **helyi kivonatból** (internet
     nélkül, lásd lent). Ha nincs helyi kivonat, és a „ha nincs helyi kivonat: élő lekérdezés” be van kapcsolva, a
     program élőben kérdez: csak a terület befoglaló téglalapja megy ki, egyetlen lekérdezéssel; az eredményt a program 30 napig megőrzi, és ugyanarra a
     területre nem kérdez újra. A szervereket kíméli: két lekérdezés között legalább 10 másodperc telik el, a
     „túl sok kérés” vagy túlterhelés választ adó szervert a megadott ideig (legalább 5 percig) nem keresi, túl nagy
     területre nem kérdez, és ha a szerver nem válaszol, legfeljebb egyszer próbálja a tartalék szervereket – így a
     program miatt nem kerül letiltásra. Ha egyik sem érhető el (kb. 75 másodpercen belül), OSM nélkül számol és ezt
     jelzi. Használatakor a kimeneten feltünteti: „© OpenStreetMap-közreműködők (ODbL)”.
4. **„Számítás és mentés…”**: a program a telekhatárokból zárt telkeket épít, és csak az a telek érvényes, amelyben
   pontosan egy helyrajzi szám áll. A 0 vagy 2+ feliratú telket nem találgatja, hanem „ELLENŐRIZENDŐ” sorként és a
   rajzon piros körrel jelöli. A nyomvonal zárt telken kívül futó részét is jelzi.
5. Kimenetek: táblázat (xlsx: szelvény-tól/-ig, hrsz, hossz, terület, megjegyzés; „Ellenőrizendő” munkalap), a rajz
   másolata az érintett telkek sraffozásával és a hibahelyekkel (DXF), és földgömb-nézegetőben megnyitható KMZ.
6. **„Hibahelyek berajzolása a CAD-programba”**: a futó CAD-program nyitott rajzába rajzolja a hibahelyeket az
   `ELLENORZENDO_HRSZ` rétegre, és odanagyít. A rajzot nem menti.

**Helyi OSM-kivonat (internet nélkül).** Töltse le egyszer az OpenStreetMap-adatok országos kivonatát
shapefile-formában (a fájl neve jellemzően `hungary-latest-free.shp.zip`, kb. 630 MB; az OpenStreetMap-kivonatokat
közlő letöltőoldalakon naponta frissül), majd a Hrsz-érintettség fülön kattintson a **„Helyi OSM-kivonat
importálása…”** gombra, és válassza ki a ZIP-et. A program csak az úthálózat-réteget csomagolja ki (kb. 450 MB a
gépen) és indexeli (kb. 1–2 perc). Ezután a lezárás internet és lekérdező szerver nélkül fut, egy település
környékére néhány tized másodperc alatt; a forrásmegjelölésben „helyi kivonat (<dátum>)” áll. Frissítéshez töltse le
és importálja újra (pl. évente).

> **Tipp:** Tapasztalat egy valódi településen (12 km tervezett nyomvonal, 277 érintett telek): a helyi kivonattal az
> ellenőrizendő helyek száma 39-ről 19-re csökkent, az érintett telkek listája nem változott, a számítás kb. 3,5
> másodperc.

> **Figyelem:** Ingyenes, országos, hivatalos telekhatár-adat nincs; a telkek a rajz telekhatár-rétegéből (a
> munkához kapott alaptérképből) jönnek. Az OpenStreetMap csak az utcák helyét adja, telekhatárt nem.

### Tervlapok (papírtér)

1. Adja meg a tervrajzot, a **nyomvonal-rétegeket**, és ha kell, a **közút-rétegeket** (vonalak vagy zárt felületek).
2. Mód: **„a teljes nyomvonal”**, vagy **„csak a közutat érintő szakaszok”** (a közúttól a „Közút-távolság”-on
   belül futó részek, a „Ráhagyás”-sal meghosszabbítva).
3. Papír (A4–A1 fekvő), méretarány, átfedés a lapok között, szelvényjel-köz, és hogy a lapok a nyomvonal irányába
   forduljanak-e.
4. **„Tervlapok készítése…”**: a rajz másolatába a modelltérben lapkeretek (`TERVLAP_KERET`, lapszámmal) és
   szelvényjelek (`SZELVENY`, `0+000`, `0+100` …), és minden laphoz egy papírtér (`L01`, `L02` …) nézetablakkal,
   lapszámmal, szelvénytartománnyal, méretaránnyal és északjellel. Ha a nyomvonal több különálló részből áll,
   mindegyik saját szelvényezést kap („2. rész 0+000”).

> **Tipp:** Ha a lista „a nyomvonal kilóg!” jelzést ad, válasszon kisebb méretarányszámot vagy nagyobb papírt.

### Nyomtatási nézet

A rajz nyomtatásra kész másolata: a tervezett nyomvonal színes és vastagabb, minden más fekete-fehér, és
jelmagyarázat készül.

1. Adja meg a tervrajzot és a **nyomvonal-rétegeket** (minták `;` jellel; „CAD-kijelölésből” is), majd
   **„Rétegek beolvasása”**. A táblázatban dupla kattintással módosítható a réteg **színe** és a **felirata** a
   jelmagyarázatban. Alapból a réteg eredeti színe marad, ha az színes; a fekete, fehér vagy szürke nyomvonal-réteg
   egy jól elkülönülő színt kap.
2. **Megjelenés:** a nyomvonal vastagsága (alapból 0,70 mm); a többi elem fekete vagy sötétszürke; a tömör
   kitöltések világosszürkék, hogy ne takarjanak.
3. **„Nyomtatási DXF készítése…”**. A program a rajz másolatában:
   - a nyomvonal-rétegek színét és vonalvastagságát beállítja, az elemeik rétegszerinti színt és vastagságot kapnak;
   - minden más elemről leveszi az egyedi színt (a valós színt és a szövegbe ágyazott színkódot is), így feketén
     nyomtatódnak;
   - a lapok nyomtatását vonalvastagsággal, színesben állítja be (stílustábla nélkül);
   - jelmagyarázatot tesz minden használt papírtér jobb alsó sarkába (cím, a nyomvonal-rétegek vonalmintája
     színnel és vastagsággal, felirattal, és a nyomvonal-rétegeken lévő jelek darabszámmal); ha nincs papírtér, a
     modelltérbe, a rajz mellé;
   - a jelmagyarázat fekvő elrendezésű, dőlt betűs: balra a „Jelmagyarázat:” cím és a tervezett nyomvonal, jobbra
     hasábokban a meglévő közművek – üzemeltetőnként és vonaltípusonként egy sor (pl. „… Zrt. - elektromos lég -
     KIF”, „… Kft. - szennyvíz - gravitációs”), feketén, a rajz saját vonaltípusával. A közműveket a rétegnév
     e-közmű-kódjából (pl. `EL1_`, `2CON_HI1_`) vagy kulcsszavából („gáz”, „víz”, „csatorna”…), az üzemeltetőt a rajz
     kapcsolt adataiból (e-közmű) vagy az üzemeltető-feliratokból ismeri fel. Kikapcsolható: „a meglévő közművek is”.
     A jelmagyarázat a lap szélességéhez kicsinyítve kerül a papírtérre.

**Település és közműszolgáltatók.** A „Település” mezőben (üresen a Műszaki leírás fül települése) megadott
település közműszolgáltatóit a program a beépített adatbázisból mutatja (villamos energia, földgáz, ivóvíz,
szennyvíz). Ha egy meglévő közmű üzemeltetője a rajzból nem derül ki, és a településen az adott ágazatban egyetlen
szolgáltató van, a jelmagyarázatba azt írja.

> **Figyelem:** Az adatbázis tájékoztató jellegű: a szolgáltatók működési engedélyeinek, elosztói
> üzletszabályzatainak nyilvános településlistáiból készült (villamos energia: a települések kb. 99%-a; ivóvíz:
> kb. 99%; szennyvíz és földgáz: ahol a források tartalmazzák). Egy településen több szolgáltató is lehet
> (településrészenként), ilyenkor a program nem választ. A pontos üzemeltetőt az adott terület
> közmű-adatszolgáltatása adja meg.

**A tervezett nyomvonal szolgáltatója.** A „A tervezett nyomvonal szolgáltatója” mezőben (a lista a rajzban talált
üzemeltetőket ajánlja, de bármi beírható) megadott név a nyomvonal feliratában a `{szolgáltató}` helyére kerül; az
alapfelirat „Tervezett {szolgáltató} <réteg leírása>”, amely a táblázatban dupla kattintással átírható (pl.
„Tervezett {szolgáltató} légkábel saját oszlopsoron”).

A geometria nem változik, csak a megjelenés. A kikapcsolt rétegek kikapcsolva maradnak.

## e-közmű SHP → DXF

### Mire való?

Az e-közmű adatszolgáltatás (shape-fájlok) rétegezett, jelkulcsos DXF-be alakítása, szolgáltatónkénti rétegekkel,
feliratokkal és jelentéssel.

### Munkamenet

1. **„1. e-közmű csomagok”**: „Zip…” (egy vagy több csomag) vagy „Mappa…” (kicsomagolt csomag). Több csomag egyszerre
   is átalakítható. Az „Eltávolít” törli a kijelölt tételt a listából.
2. **„2. Kimenet”**: „Mappa” (üresen: a csomag mellé), valamint:
   - „„Csak hírközlés” kivonat is (_HI.dxf)”;
   - szolgáltatónkénti hírközlési kivonat (`_HI_<SZOLGÁLTATÓ>.dxf`);
   - „Kész DXF megnyitása CAD-programban”.
3. **„3. Beállítások”** (a program megjegyzi): „Hírközlés szolgáltatónként külön rétegen (minden elem)”, feliratok
   (hossz, adat neve, tulajdonos, üzemeltető, anyag, magasság), „Réteg-átnevezés (fólianevek)”, „Jelmagyarázat”,
   „Övezetek kihagyása”, „Kapcsolt adatok (XDATA)”.
4. „Átalakítás”. Az állapot oszlop: vár / fut… / kész / hiba (zöld: rendben, narancs: ismeretlen kódokkal kész, piros:
   hiba).
5. Az **„Eredmény”** panelen: „Megnyitás CAD-programban”, „Mappa”, „Kivonat most…”; fülek: „Előnézet” (közműfajtánként
   kapcsolható, görgő: nagyítás, húzás: mozgatás, dupla kattintás: teljes nézet), „Rétegek” (keresés, „csak hírközlés”,
   „feliratrétegek is”), „Jelentés”.

### Kimenet

`<csomag>_kozmu.dxf`, `<csomag>_kozmu_jelentes.txt`, kérésre `_HI.dxf` és szolgáltatónkénti kivonatok. A jelentés
tartalmazza a fájl-, rekord-, réteg- és elemszámokat, az elemszám-egyezés ellenőrzését (shape elem = DXF elem
rétegenként), a DXF-auditot, a következtetett és az ismeretlen kódokat, valamint a figyelmeztetéseket.

> **Tipp:** A „Szabályok mappája” gomb megnyitja a kódlistákat és a jelkulcsrajzot tartalmazó mappát
> (`szabalyok.json`, `sablon.dxf`). Az ismeretlen kódok ott pótolhatók.

### Gyakori hibák

| Üzenet | Teendő |
|---|---|
| „Nem található .shp fájl a bemenetben.” | a ZIP vagy mappa nem e-közmű csomag – ellenőrizze |
| „…: nem olvasható, kihagyva (…)” | sérült shape-fájl; kérje újra az adatszolgáltatást |
| „ISMERETLEN kódok…” a jelentésben | nyers kóddal szerepelnek; a szabályfájlban pótolhatók |

## Utcakép

### Mire való?

Utcaszintű képet mutat a CAD-program aktuális nézetéhez (élő követéssel), egy vágólapra másolt koordinátához vagy egy
beírt EOV / WGS84 koordinátához. A rajznak EOV-ban kell lennie.

### API-kulcs

Az élő, beágyazott utcaképhez a térképszolgáltató beágyazási felületéhez tartozó, saját API-kulcs kell.

1. Nyissa meg a bal oldali „API-kulcs” fület.
2. Írja be a kulcsot, és kattintson a „Mentés” gombra. A kulcs titkosítva tárolódik
   (`%APPDATA%\GeodeziaTervezes\utcakep_kulcs.bin`); a „Törlés” gomb törli.
3. A fülön lévő leírás szerint a kulcsot a szolgáltató fejlesztői felületén kell létrehozni, a beágyazási felületre
   engedélyezni, és a `http://127.0.0.1:47811/*` címre korlátozni.

Kulcs nélkül is működik az „Utcakép a böngészőben” gomb (élő követés nélkül).

### Élő követés a CAD-programmal

1. Nyisson meg egy EOV-s rajzot a COM-felülettel elérhető CAD-programban.
2. „Követés forrása:” „CAD-program (automatikus)”; mód: „nézet közepe” vagy „utolsó kattintott pont”.
3. „Követés indítása”. Mozgassa vagy nagyítsa a nézetet a CAD-programban: az utcakép követi (ha legalább „Min.
   elmozdulás [m]” értékkel mozdult, alapból 8 m). A nézési irány a mozgás irányából adódik („nézési irány
   megfordítása” megfordítja).
4. „Szünet” / „Folytatás”, „Leállítás”.

1500 m-nél szélesebb nézetnél a követés áll („A nézet túl kizoomolt…”). Ha a CAD-program nem a beépített listában van, a
„CAD-kapcsolat” fülön saját COM-azonosító adható meg („Program.Application” alakban).

### Vágólap-követés (bármely programmal)

„Követés forrása:” „Vágólap (bármely program)”. Másoljon a vágólapra egy EOV-koordinátapárt (pl. a CAD-program
pont-azonosító parancsának kimenetét, vagy `650123.45 237456.78`): az utcakép odaugrik.

### További fülek és gombok

- „Aktuális hely”: rajz neve, EOV Y, X, WGS84, irány; „Térkép” és „Műhold” (a böngészőben), „EOV másolása”, „WGS84
  másolása”.
- „Ugrás koordinátára”: EOV „Y X” vagy WGS84 „szélesség, hosszúság”, „Irány [°]”; „Utcakép”, „Térkép”, „Utcakép a
  böngészőben”.
- „Előzmények”: a felkeresett helyek (Idő, EOV Y, EOV X, Irány); dupla kattintás vagy „Ugrás”; „CSV…” mentés;
  „Törlés”.
- „külön ablakban (nem az alkalmazásban)”: a kép külön ablakban jelenik meg.
- Billentyűk: **F5** frissítés, **F6** szünet / folytatás.

A beágyazott nézethez a gépen támogatott böngészőnek kell lennie; ha nincs, az „Utcakép a böngészőben” gomb működik.

> **Figyelem – adatvédelem:** Az utcakép a helyet (koordinátát) a térképszolgáltatónak küldi.

## PDF-szerkesztő

### Alapelvek

- A módosítások a memóriában történnek, legfeljebb 20 lépés visszavonható („↶ Visszavonás”, Ctrl+Z).
- A lemezen lévő fájl csak a „Mentés másként…” után változik (javasolt név `<név>_mod.pdf`); az eredeti nem írható
  felül.
- Az új fájlt létrehozó műveletek mindig rákérdeznek a mentés helyére.

### A képernyő

- Fent: „PDF megnyitása…”, „Mentés másként…”, „↶ Visszavonás”, a fájl adatai.
- Bal oldalt bélyegképek: kattintás – ugrás; Ctrl / Shift + kattintás – kijelölés; húzás – oldalak áthelyezése.
- Középen a nézőke: „◀”, oldalszám, „▶”, „Szélesség”, „Oldal”, „+”, „−”; Ctrl + görgő: nagyítás, húzás: mozgatás.
- „Érintett oldalak”: „aktuális”, „mind” vagy „tartomány:” (pl. `1-3, 5, 8-`).
- Műveletcsoportok: Keresés, Szöveg, Oldalak, Átalakítás, Tartalom, Védelem, Tömörítés, Adatok; a csoporton belül a
  „Művelet” lista választja a műveletet.

### Műveletek

| Csoport | Művelet | Lényeg |
|---|---|---|
| Keresés | Keresés | kis- és nagybetűtől független; találatok oldalanként, kiemelve |
| Szöveg | Szöveg kinyerése | „Aktuális oldal”, „Minden oldal”, „Másolás”, „Mentés .txt…” |
| Oldalak | Forgatás | „↺ 90°”, „↻ 90°”, „180°” |
| Oldalak | Sorrend és másolat | előbbre / hátrébb, áthelyezés adott oldal elé, másolat, fordított sorrend |
| Oldalak | Kinyerés és törlés | „Kinyerés új PDF-be…”, „Törlés” |
| Oldalak | Beszúrás és összefűzés | üres oldal, PDF beszúrása az aktuális oldal után, „Több PDF összefűzése egy fájlba…” |
| Oldalak | Felosztás | minden N oldal után, megadott részek (pl. `1-3; 4-6; 7-`), vagy minden oldal külön fájlba |
| Oldalak | Vágás (margók) | levágandó margó mm-ben (bal, fent, jobb, lent) |
| Oldalak | Lapméret | átméretezés A5–A0 vagy Letter méretre, arányosan, középre |
| Oldalak | Több oldal egy lapra | 2 vagy 4 oldal egy A4/A3/A5 lapra |
| Átalakítás | Képekből PDF | JPG, PNG, TIFF (minden oldala), BMP, GIF; oldalméret és margó |
| Átalakítás | Oldalak képként | PNG vagy JPG, 72–600 dpi |
| Átalakítás | Szürkeárnyalatos | 150/200/300 dpi; a szöveg ezután nem kereshető |
| Tartalom | Szöveg elhelyezése | hely (9 pozíció vagy mm), betűméret, szín, átlátszóság, forgatás |
| Tartalom | Kép elhelyezése (aláírás, bélyegző) | átlátszó hátterű PNG ajánlott; szélesség mm-ben |
| Tartalom | Oldalszámozás | formátum (`{n}`, `{n}/{ossz}`, `{n}. oldal` …), hely, kezdőszám |
| Tartalom | Fej- és lábléc | szöveg `{n}` és `{ossz}` helyettesítéssel, igazítás |
| Tartalom | Űrlap kitöltése | mezők listája (szöveg, jelölő, választó, aláírás), „Kitöltés alkalmazása”, lapítás |
| Tartalom | Lapítás | „Megjegyzések és mezők beégetése” |
| Tartalom | Kitakarás | területek egérrel vagy mm-ben; „Valódi eltávolítás” esetén az oldal képpé alakul |
| Védelem | Jelszavas másolat (AES-256) | megnyitási és tulajdonosi jelszó, engedélyezett műveletek; „Védett másolat mentése…” |
| Védelem | Védelem feloldása | „Védett fájl feloldása és mentése…” |
| Tömörítés | Tömörítés | kívánt méret (MB/kB) vagy legkisebb veszteségmentes; veszteséges lépés előtt megmutatja, mi vész el |
| Adatok | Tulajdonságok | méret, oldalak, metaadatok, képfelbontás, lapméretek (A0–A5, álló/fekvő) |
| Adatok | Metaadatok | cím, szerző, tárgy, kulcsszavak; „Minden metaadat törlése” |
| Adatok | Összehasonlítás | szöveges összevetés egy másik PDF-fel oldalanként |
| Adatok | Javítás | „Újraírás és javítás” |

> **Figyelem:** Kitakarásnál a „Valódi eltávolítás” nélkül csak fekete téglalap kerül a szövegre – az alatta lévő szöveg
> a fájlban marad, és kimásolható.

> **Tipp:** A jelszót a program nem tárolja. Védett PDF megnyitásakor a program jelszót kér; megnyitás után a
> dokumentum védelem nélkül szerkeszthető.

### Gyakori üzenetek

| Üzenet | Teendő |
|---|---|
| „Más néven mentsd, az eredeti maradjon meg.” | adjon meg új fájlnevet |
| „Előbb mentsd a módosításokat („Mentés másként”).” | tömörítés előtt mentse a fájlt |
| „Érvénytelen oldaltartomány: …” | pl. `1-3, 5` |
| „Egy művelet még fut, várd meg a végét.” | várjon |

## Dokumentum → MD

### Mire való?

Dokumentumokat alakít Markdown szöveggé (például AI-feldolgozáshoz, kereséshez vagy archiváláshoz). A beszkennelt PDF-et
és képeket a Windows beépített szövegfelismerőjével (magyar és angol) olvassa.

Támogatott fájlok: PDF, .docx/.docm, .xlsx/.xlsm, .xls, .pptx, .csv, .tsv, .html/.htm, .txt, .md, .json, .xml, .epub,
.rtf, valamint png/jpg/jpeg/bmp/tif/tiff képek.

### Munkamenet

1. **„1. Dokumentumok”**: „Fájlok…” vagy „Mappa…” (a mappa támogatott fájljai, almappák nélkül). „Eltávolít”, „Ürít”.
2. **„2. Kimenet”**: „Az eredeti fájl mellé” vagy „Ebbe a mappába:”; „Az összes dokumentum egyetlen MD-fájlba is
   (osszefuzott.md)”.
3. „Konvertálás”. Az Állapot oszlop: vár / fut… / kész / hiba.
4. Az **„Eredmény”** panelen a kijelölt dokumentum: „Előnézet”, „Markdown (szerkeszthető)”, „AI-összefoglaló”; gombok:
   „Másolás”, „Mentés másként…”, „AI-összefoglaló”; szó-, karakter- és becsült tokenszám.

Kimenet: `<név>.md` (UTF-8), kérésre `osszefuzott.md`.

Az „AI-összefoglaló” a beállított AI-t használja (OpenAI-kompatibilis helyi modell vagy engedélyezett felhős modell); a
szöveg első 60 000 karakterét küldi el.

| Üzenet | Teendő |
|---|---|
| „Nincs telepitett OCR-nyelv a Windowsban.” | telepítse a Windows magyar (vagy angol) nyelvi csomagját |
| „A PDF-ben nincs kinyerhető szöveg.” | a PDF kép alapú és a szövegfelismerés sem sikerült |
| „Ehhez a feladathoz nincs megfelelő AI beállítva…” | Beállítások › AI-kapcsolatok |

## Visszajelzés, hibajelentés

Elérhető a kezdőlap alján („Visszajelzés, hibajelentés”), a modulok fejlécében (ikon) és a Beállítások › Névjegy lapon.
A jelentés a támogatási címre (gttasupport@gmail.com) jut el.

1. „Típus”: Hibajelentés, Javaslat, Kérdés vagy Egyéb visszajelzés.
2. „Mi történt / mit javasolsz?”: írja le röviden (hibánál: mit csinált, mit várt, mi történt).
3. „Válaszcím (nem kötelező)”: ha választ vár.
4. „Diagnosztikai adatok csatolása (az alábbi szöveg)”: a melléklet tartalma küldés előtt megtekinthető és
   szerkeszthető.
5. „Az alkalmazás ablakáról készült kép csatolása”: csak a program ablakáról, nem az egész képernyőről.
6. Küldés módja:

| Gomb | Hatás |
|---|---|
| „Küldés” | közvetlenül elküldi, levelezőprogram nélkül (internet kell; csak akkor látszik, ha a közvetlen küldés be van állítva) |
| „Levelezőben” | a gépen beállított levelezőprogramban nyitja meg a kitöltött levelet, melléklettel |
| „Szöveg másolása” | a címzett, a tárgy és a szöveg a vágólapra kerül – bármely (webes) levelezőbe beilleszthető |
| „Melléklet mentése…” | a melléklet (ZIP) menthető, és kézzel csatolható |

A diagnosztikai adatok: a program neve és verziója, a Windows-verzió, a futtatókörnyezet verziója, a bekapcsolt
modulok, az AI-beállítás típusa (kulcs nélkül), az aktív modul neve és a hibanapló (`bemeres_app_hiba.log`) vége. API-kulcs,
jelszó vagy dokumentumtartalom nem kerül bele. A program a felhasználó tudta nélkül semmit nem küld.

## Gyakori kérdések és hibaelhárítás

**Nem látszik egy modul a kezdőlapon.**
A telepítéskor nem választotta ki, vagy kikapcsolta. Beállítások › Modulok › jelölje be › „Alkalmaz”.

**A Windows nem engedi elindítani a telepítőt.**
SmartScreen-figyelmeztetés: „További információ” › „Futtatás mindenképp” (lásd: Telepítés).

**A telepítő szerint a program fut.**
Zárja be a programot (minden ablakát), és próbálja újra.

**Nem működik az AI.**
Beállítások › AI-kapcsolatok: „Kapcsolat próbája” (helyi) vagy „Kulcs próbája” (felhős). Helyi modellnél ellenőrizze,
fut-e a szerver; adjon meg indítóparancsot, vagy indítsa el kézzel. Felhős modellnél be kell jelölni a „Felhős modell
engedélyezése” négyzetet, és a mód nem lehet „Csak helyi modell”. Az AI nélkül is minden alapfunkció működik.

**A DWG nem töltődik be.**
A DWG-hez COM-felülettel elérhető CAD-program kell a gépen. Ha nincs, mentse a rajzot DXF-be a CAD-programban.

**A koordináták rosszul olvasódnak be.**
Állítsa be kézzel az oszlopelválasztót és a tizedesjelet: Bemérésnél a mérési fájl melletti **„Formátum…”** gombbal,
Geodéziai számításokban az *Állomány › Koordinátajegyzék beolvasása (oszlopelválasztó, tizedesjel)…* menüponttal,
E-ING-ben a koordinátajegyzék betöltésekor megjelenő ablakban. Az előnézet mutatja, hogyan bontja a program a
sorokat.

**Az E-ING mentés hibát jelez.**
Futtassa az ellenőrzést (F9), lépkedjen a „Következő hiba” paranccsal, kérjen „Hibák magyarázata”-t. A végső
ellenőrzést az FTTR végzi.

**Elfelejtettem menteni a PDF-et.**
A PDF-szerkesztő csak a „Mentés másként…” után ír fájlba; másik fájl megnyitásakor rákérdez az el nem mentett
módosításokra.

**A program váratlan hibát jelez.**
A részletek az adatmappa `bemeres_app_hiba.log` fájljában vannak. Küldjön hibajelentést (a napló vége a diagnosztikai
mellékletben automatikusan benne van).

**Elérhető-e frissítés?**
Beállítások › Névjegy › „Frissítések keresése”.

## Billentyűparancsok

| Billentyű | Hol | Hatás |
|---|---|---|
| F11 | mindenhol | teljes képernyő be/ki |
| Ctrl+O | E-ING | GML megnyitása |
| Ctrl+S | E-ING | változási GML mentése |
| F9 | E-ING | ellenőrzés |
| Ctrl+Z / Ctrl+Y | E-ING rajzlap | visszavonás / újra |
| Ctrl+A | E-ING rajzlap | minden segédrajz-elem kijelölése |
| Ctrl+C / Ctrl+V | E-ING rajzlap | másolás / beillesztés a kurzorhoz |
| Ctrl+1 | E-ING rajzlap | Tulajdonságok paletta |
| Del | E-ING rajzlap | kijelöltek törlése |
| Esc | E-ING rajzlap | parancs megszakítása, kijelölés törlése |
| Enter / szóköz / jobb kattintás | E-ING rajzlap | parancs vége vagy az előző parancs ismétlése |
| ↑ / ↓ | E-ING parancssor | korábbi bevitelek |
| Backspace | E-ING rajzlap, vonalrajzolás | utolsó pont vissza |
| F3 | E-ING rajzlap | illesztés |
| F7 | E-ING rajzlap | rács |
| F8 | E-ING rajzlap | derékszög |
| F10 | E-ING rajzlap | poláris követés |
| Home | E-ING rajzlap | teljes nézet |
| F5 | Utcakép | frissítés |
| F6 | Utcakép | szünet / folytatás |
| Ctrl+Z | PDF-szerkesztő | visszavonás |
| Ctrl + görgő | PDF-szerkesztő | nagyítás |
| Delete | Kitűzés előkészítés | kijelölt pontok törlése |
| Szóköz | Kitűzés előkészítés, rétegek | kijelölt rétegek be/ki |
| Enter / Esc | párbeszédablakok | Rendben / Mégse |

## Fájlok és mappák

| Mi | Hol |
|---|---|
| Program | alapból `%LOCALAPPDATA%\Programs\GeodeziaTervezes` |
| Adatmappa | telepített programnál a program mappája (ha ott van `adat_mappa.txt`, az abban megadott mappa); a Névjegy lap mutatja |
| Beállítások, a program állapota (téma, AI-beállítás, megjegyzett értékek) | adatmappa: `bemeres_app.json` |
| Bekapcsolt modulok | program mappája: `modulok.json` |
| Cégadatok | `sablon\ceg.json` |
| Aláírás- és bélyegzőképek az alapsablonokhoz | `sablon\kepek\<sablon>_<kép>.png` |
| Saját sablonok | adatmappa: `sablon_sajat` |
| Alapsablonok | program mappája: `sablon` |
| Hibanapló | adatmappa: `bemeres_app_hiba.log` |
| AI-napló | adatmappa: `ai_naplo.jsonl` |
| Külső ellenőrzés kérési sora | adatmappa: `felugyelet.json` |
| AI API-kulcs (titkosítva) | `%APPDATA%\GeodeziaTervezes\api_kulcs.bin` |
| Utcakép API-kulcs (titkosítva) | `%APPDATA%\GeodeziaTervezes\utcakep_kulcs.bin` |
| Eltávolításkor megőrzött adatok | `%LOCALAPPDATA%\GeodeziaTervezes\mentett` |
| Frissítés naplója | `%TEMP%\GeodeziaTervezes_frissites.log` |

Frissítéskor és (kérésre) eltávolításkor megmarad: `bemeres_app.json`, `modulok.json`, `sablon\ceg.json`,
`sablon\kepek`, `sablon_sajat`, `ai_naplo.jsonl`, `felugyelet.json`, `adat_mappa.txt`.

## Adatvédelem

- A program alapesetben **semmit nem küld ki** a gépről. Mérések, tervek, e-közmű csomagok és iratok csak helyben
  vannak.
- Internetre csak az Ön kifejezett műveletére megy adat:
  - **felhős AI-modell** – csak ha megadta a kulcsot és bejelölte a „Felhős modell engedélyezése” négyzetet; ilyenkor az
    AI-feladat adatai (mérési kódok, jelentések, dokumentumszöveg) a választott szolgáltatóhoz kerülnek;
  - **Utcakép** – a megtekintett hely koordinátája a térképszolgáltatóhoz;
  - **frissítéskeresés** – a kiadási oldal lekérdezése (személyes adat nélkül);
  - **visszajelzés** – csak az, amit Ön a küldés előtt lát és jóváhagy;
  - **E-ING** – a program csak a böngészőt nyitja meg; a belépés és a feltöltés az Ön műveletével történik.
- Az API-kulcsok a Windows felhasználói titkosításával védve tárolódnak; jelszót a program nem tárol.
- A program által írt DXF-, táblázat- és dokumentumfájlokba nem kerül program- vagy szerzőjelölés.
- A „Csak helyi modell” AI-mód esetén semmilyen AI-adat nem hagyja el a gépet.
