# Változások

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
