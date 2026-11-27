# Változások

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
