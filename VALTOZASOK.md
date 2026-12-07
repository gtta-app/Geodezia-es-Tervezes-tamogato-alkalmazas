# Változások

## 1.3.3 – 2026-12-07

- **Majdnem egyenes töréspont:** új ellenőrzés (EGYENES) és import-összesítő tétel. Jelez, ha egy töréspont 8 mm –
  2 cm-re van a két szomszédját összekötő, legalább 10 m-es egyenestől (ez területeltérést okoz, és az E-ING
  kifogásolhatja), a becsült területhatással. Dupla kattintás a hibasoron: a program az egyenesre vetíti vagy törli a
  pontot.
- **Beadási csomag:** a naplóban a változó objektumok darabszáma fajtánként – tájékoztató a vizsgálati díjhoz (az
  épületelemek külön tételként számíthatnak; díjat a program nem számol).
- **Régi rendszerben záradékolt vázrajz:** új jelölő a beadási csomag adatai között; bejelölve a csomag figyelmeztet,
  hogy az E-ING 2026. 11. 14-i tájékoztatása szerint az újrazáradékolást a rendelet hatálybalépéséig a régi módon kell
  benyújtani.
- Épületbővítés: teszt, hogy a bővített épület egyetlen objektum marad a funkciója szerinti rétegen.

## 1.3.2 – 2026-12-07

- **Frissítés-értesítés mindenkinek:** a program minden induláskor és futás közben 6 óránként keres (eddig naponta
  egyszer, és hiba után aznap már nem); az új változat a modulok felső sávjában is látszik, nem csak a kezdőlapon
  (aki csak egy modult használ, eddig nem látta); a Névjegy lapon az utolsó keresés ideje és eredménye.

## 1.3.1 – 2026-12-05

- **Figyelmeztetés a vezetékjognál:** az E-ING 2026. 11. 14-i tájékoztatója szerint az új miniszteri rendelet
  hatálybalépéséig az új jogot (vezetékjog, szolgalom) nem az E-ING-ben kell benyújtani; a program ezt a Vezetékjog
  ablakban, a szétosztás összesítőjében és a beadási csomagban is kiírja.
- **Jogszabály szerinti jelölések (8/2018. AM rendelet 11. melléklet, E-ING 2.8):** a méret fajtáját a betű jelzi
  (számított álló fekete, átvett dőlt kék, mért dőlt aláhúzott zöld, kitűzési álló aláhúzott piros) a zárójelek
  helyett; a vázlatokon az új pontszám piros aláhúzott, a mért zöld dőlt aláhúzott; átvett méretnél a szövegmezőben
  az „A........ sz. záradékolt munkából átvett méretek.” sor. A szolgalmi jogi terület felirata földrészletenként
  „I.”, „II.” …; a vezetékjog igénylési CSV-je az E-ING alakjában (fejléc nélkül, UTF-8 BOM-mal, településenként és
  fekvésenként külön fájl).

## 1.3.0 – 2026-12-05

- **CAD-szerű E-ING rajzfelület:** ikonos szalag (Rajzolás, Módosítás, E-ING objektumok, Pontok és méretek,
  Ellenőrzés, Lekérdezés, Nézet), a megszokott parancsrövidítések, alapból teljes képernyő, a kijelölt objektum
  adatai automatikusan a tulajdonságpanelen. Minden hibánál „Probléma” és „Megoldás”.
- **E-ING objektumok fül:** felosztás, egyesítés, határrendezés, osztás adott területre, hrsz átírása a kapcsolt
  objektumokkal, címkoordináta elhelyezése / áthelyezése (CK, CKM), töréspont-műveletek, árva pontok törlése.
- **Pontok és méretek:** mért pontok betöltése, azonosítási tábla (új ↔ mért pontszám), új pontok átszámozása (a kapott
  pontok soha), pontkódolás, méretfajták (térképi, mért, átvett, kitűzési) állítható formátummal, a pontszámok
  automatikus, ütközésmentes elhelyezése. Új ellenőrzések: egymáshoz közeli pontok, címkoordináta helye.
- **Mérési vázlat egy kattintással:** A4/A3, a legnagyobb kiférő méretarány, fejléc, jelmagyarázat, „új (mért)”
  pontszámok, a nem E-ING mért pontok; mellé zippelt DXF (az E-ING így fogadja).
- **Vezetékjog:** érintett földrészletek „Település;Fekvés;Hrsz” CSV-ben az igényléshez, áttekintő állomány több
  adatszolgáltatásból, szolgalmi jogi terület földrészletenként, szétosztás földrészletenkénti változási állományokra.
- **Beadási csomag:** egy mappába a változási GML, vázrajz, mérési vázlat (PDF + ZIP), koordinátajegyzék és műszaki
  leírás PDF-ben, 25 MB-os méretellenőrzéssel.
- **Kitűzési dokumentáció:** kitűzendő pontok CSV-ben, kitűzési vázlat méretekkel, kitűzési jegyzőkönyv.
- **Adatszolgáltatás bármilyen csomagolásban:** a letöltött ZIP (benne az FTTR hrsz-enkénti ASICE-konténerei), egy
  ASICE, egy GML vagy egy mappa közvetlenül megnyitható – nem kell kézzel kibontani. A program mindent kibont (a PDF-ek
  hrsz-enként elérhetők), a GML-eket egy állománnyá vonja össze (az átfedő objektumok egyszer), és beolvassa a
  földkönyvi adatokat (cím, művelési ág, közterület, jogosultak).
- **Import-összesítő rögtön megnyitáskor:** rétegenkénti darabszám, és a kapott térkép hibái konkrét helyen: árva
  részletpont, ismétlődő pont, töréspont részletpont nélkül, nem csatlakozó / nem illeszkedő határ, átfedés, hézag,
  címkoordináta a földrészleten kívül. Kijelölés a térképen, másolás, CSV.
- **Érthető ellenőrzési üzenetek:** kódok helyett a hiba fajtája és a konkrét objektum („Címkoordináta 12 (144/1): a
  KCR-azonosító mező üres…”); a sémahibák objektumhoz és mezőhöz kötve; jelzi, ha a hiba már a kapott adatban is
  megvolt. A kapott adatban üresen érkező, nem kötelező számmezők mentéskor elmaradnak (nem okoznak sémahibát).
- **Adatok fül:** kattintásra a kijelölt objektum (földrészlet, épület, részletpont, címkoordináta) minden adata,
  számított területe és a földkönyvi adatai; a pontok és címkoordináták is kijelölhetők.
- **Címkoordináta jelkulccsal és házszámmal** a rajzon és a DXF-exportban (nem csak egy pont).
- **DXF-export Arial betűtípussal:** minden szöveg Arial stílusú, az ékezetek minden CAD-programban jók; a
  feliratok réteg szövegei is átkerülnek.
- **Kiadás a GitHubon épül:** a telepítőt a GitHub saját gépe építi a nyilvános forrásból (tesztekkel); a program
  és a telepítő Windows-verzióadatokat kap. Leírás a telepítéskori Windows-figyelmeztetésről.

## 1.2.1 – 2026-11-27

- **Közműszolgáltatók településenként:** beépített, tájékoztató adatbázis (villamos energia, földgáz, ivóvíz,
  szennyvíz) a szolgáltatók működési engedélyeinek és üzletszabályzatainak nyilvános településlistáiból; a
  település neve alapján a nyomtatási nézet jelmagyarázata kitölti a rajzból ki nem derülő üzemeltetőt, a műszaki
  leírás „Közműszolgáltatók” fejezetet és helyőrzőket kap ({{szolg_aram}}, {{szolg_gaz}}, {{szolg_ivoviz}},
  {{szolg_szennyviz}}, {{szolgaltatok}}).
- Nyomtatási nézet, új jelmagyarázat: fekvő elrendezés, dőlt felirat; balra a tervezett nyomvonal (a felirat
  „{szolgáltató}” helyére a választott szolgáltató kerül), jobbra hasábokban a meglévő közművek üzemeltetőnként és
  vonaltípusonként (pl. „… Zrt. - elektromos lég - KIF”), feketén, a rajz saját vonaltípusával. Az üzemeltető a rajz
  kapcsolt adataiból (e-közmű) vagy az üzemeltető-feliratokból jön; a lap szélességéhez igazítva.

## 1.2.0 – 2026-11-27

- Tervezés › **Nyomtatási nézet**: a rajz nyomtatásra kész másolata – a nyomvonal színes és vastagabb (rétegenként
  választható szín), minden más fekete-fehér, a kitöltések világosszürkék, a lapok vonalvastagsággal nyomtatnak;
  jelmagyarázat a papírterekre (vonalminta, felirat, jelek darabszámmal).

## 1.1.1 – 2026-11-26

Javítás.

- A frissítés akkor is sikerül, ha a programmappa foglalt (pl. egy folyamat munkakönyvtára, vírusirtó, indexelő): a
  telepítő kilép a programmappából, újrapróbálkozik, és ha kell, a mappa tartalmát elemenként cseréli – hiba esetén a
  korábbi telepítés érintetlen marad. (A hibaüzenet: „A programmappa nem cserélhető… WinError 32”.)

## 1.1.0 – 2026-11-26

Új funkciók és javítások.

- Új **Fotódokumentáció** modul (Geodéziai csomag): a fényképek GPS-helye EOV-ban, párosítás a bemért pontokkal,
  fényképes melléklet (PDF, DOCX) és fotójelek a rajzba (DXF).
- Új **Tervezés** modul: műszaki leírás tervrajzból (tervezési, geodéziai, általános; saját DOCX-mintába vagy
  semleges formába, mintából sablon), helyrajzi szám-érintettség (zárt telkek, szigorú 1 telek = 1 hrsz ellenőrzés,
  közterületek lezárása a rajz útrétegeivel és / vagy OpenStreetMap-úthálózattal – internet nélkül a letöltött
  országos OSM-kivonatból, vagy szerverkímélő, gyorsítótárazott élő lekérdezéssel; xlsx, jelölt DXF, KMZ), szelvényezett tervlapok papírterekkel (teljes nyomvonal vagy csak a közutas
  szakaszok).
- Hrsz-érintettség a földhivatali adatszolgáltatás (GML) zárt földrészleteiből is.
- A program ikonja minden ablakon (párbeszédablakok, mellékablakok) megjelenik.
- Élő CAD-kapcsolat: a CAD-programban kijelölt elemek rétegeinek átvétele, hibahelyek berajzolása a nyitott rajzba.
- Kitűzés: egykattintásos kitűzési csomag – kategóriánként sorszámozott pontkódok (KIT_OSZLOP_01 …), vezérlő-CSV,
  TXT, xlsx, ellenőrző DXF és terepi kitűzési vázlat (áttekintő és részletlapok, pontlista).
- Bemérés: GNSS-minőségszűrés (NMEA-napló, vezérlő-export vagy a mérési fájl oszlopai; PDOP, RMS, fix / float), a
  gyenge pontok jelölése és kérésre kihagyása; az elgépelt pontkódok javítása hasonlóság alapján.
- Telepítés csomagonként: Geodéziai csomag, Tervezési csomag (a közös eszközökkel); frissítéskor az új modul a
  felhasználó csomagja szerint kapcsol be.
- Kattintható frissítéskeresés a kezdőlapon és a modulok fejlécében.
- Ha egy kimeneti fájl (Word, Excel, DXF, PDF) nyitva van egy másik programban, a program nyers rendszerhiba helyett
  érthetően jelzi, melyik fájlt kell bezárni.
- Az E-ING GML-állományok beolvasása külső hivatkozást és entitást nem tölt be (biztonsági megerősítés).

## 1.0.1 – 2026-11-26

Javítások.

- Koordinátajegyzék és mérési fájl: választható oszlopelválasztó (pontosvessző, tabulátor, vessző, szóköz) és
  tizedesjel (pont, vessző), előnézettel; a tizedes rész semmilyen formátumban nem vész el (akkor sem, ha a vessző
  egyszerre elválasztó és tizedesjel, a magasság 100 m alatti vagy negatív); szóközös ezres tagolás.
- Frissítés: a programmappa csak a sikeres kibontás után cserélődik, hiba esetén a régi telepítés érintetlen marad;
  ellenőrzőösszeg nélkül nem tölt le; a félbemaradt letöltést törli; az előzetes változatokat nem kínálja.
- Eltávolítás: ékezetes vagy aposztrófos felhasználónévnél is törli a programmappát; a program előbb rákérdez.
- E-ING: a kikapcsolt ellenőrzések mentéskor és a vázrajznál sem jelennek meg; a megérkezett adatszolgáltatás a
  helyrajzi számok szerint kapcsolódik a megfelelő igényléshez.
- A Jegyzettömbbel (BOM-mal) mentett cégadat- és beállításfájlok is beolvashatók.
- Az AI teljesen opcionális: bekötött AI nélkül nem látszanak AI-gombok, -panelek és „nem fut” jelzések, minden
  funkció a beépített megoldással működik; az AI bekötésekor az elemek azonnal megjelennek.
- Súgó: a hivatkozások helyesen nyílnak; kisebb szöveg- és felületjavítások.

## 1.0.0 – 2026-11-26

Az első nyilvános változat.

- Kezdőlap a telepített modulokkal; a modulok teljes ablakban, teljes képernyő (F11).
- Bemérési dokumentáció GNSS-mérésből: rajz (DXF), jegyzőkönyv, nyilatkozat, műszaki leírás, koordinátajegyzék.
- Geodéziai számítások: tájékozás, sokszögvonal, kiegyenlítés, transzformáció, domborzatmodell, jegyzőkönyv.
- E-ING változás: változási GML, telekalakítások, CAD-szerű rajzlap, vázrajz és területkimutatás, aranykorona,
  beépítettség, munkaterület, méretezés, raszteres háttér, ellenőrző mérés, adatigénylés előkészítése.
- Kitűzés előkészítés, e-közmű SHP → DXF, utcakép-követés bármely CAD-programhoz vagy vágólapról.
- PDF-szerkesztő: oldalak, átalakítás, szöveg és aláírás, oldalszámozás, űrlapok, védelem, tömörítés.
- Saját Word- és rajzsablonok feltöltése; jelölés- és vízjelmentes kimenetek.
- AI: bármely szolgáltató API-kulccsal, vagy helyi modell.
- Visszajelzés és hibajelentés a programból; frissítés a programból; használati útmutató (Súgó).
