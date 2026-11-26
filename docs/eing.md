# E-ING változás – változási állomány és változási vázrajz

Az „E-ING változás” fül az ingatlan-nyilvántartás új informatikai rendszeréhez (E-ING, földmérési szakmodul: FTTR)
készít változási állományt és változási vázrajzot. A rendszer 2026. november 16-tól az ingatlan-nyilvántartási
térképi adatbázis. A GML-adatszolgáltatás 2026. november 17-től indult, a GML-változási állományok záradékolásra
benyújtása 2026. november 18-tól lehetséges. A korábbi DAT-formátum helyét az E-ING GML vette át.

## Felépítés

A modul a kezdőlapról nyílik, és az egész ablakot kitölti (F11: teljes képernyő). Fent a menüsor és a munkafolyamat
lépései: **1 Megnyitás › 2 Változás › 3 Ellenőrzés › 4 Mentés**. A kész lépés zöld pipát kap, az aktuális ki van
emelve; a Mentés csak hibátlan ellenőrzés után lesz aktuális.

| Menü | Tartalom |
|---|---|
| Fájl | megnyitás (Ctrl+O), próbaállomány, változási GML mentése (Ctrl+S), DXF ki és be, koordinátajegyzék be és ki, nyomtatás PDF-be (a lapon csak a rajz, a lépték, az északjel és a megadott cím), kép mentése (SVG, PNG), rajz a vágólapra |
| Szerkesztés | visszavonás, újra, a kijelölt objektum adatai, a segédrajz törlése |
| Nézet | teljes nézet, rétegek, teljes képernyő, georeferált raszteres háttér (ortofotó, szkennelt térkép: TIFF/GeoTIFF, JPG, PNG világfájllal), háttér halványítása, rajztípus: E-ING térkép, változási vázrajz vagy mérési vázlat (rétegkészlet egy kattintással) |
| Terület | a telekalakítási változástípusok, osztás adott területre vagy egyenlő részekre, jogi terület módja (ráosztás vagy községi gyűjtő), területszámítási tábla és koordinátás területszámítási jegyzőkönyv, munkaterület |
| Épület | új épület, a kijelölt épület törlése, művelési ág és minőségi osztály, töréspont mozgatása, beszúrása, törlése |
| Ellenőrzés | ellenőrzés (F9), következő hiba, ellenőrzési beállítások (mely szabályok fussanak – a program megjegyzi), ellenőrző mérés (a betöltött mért pontok eltérése a részletpontoktól, hibahatárral, Excel-jegyzőkönyv), a hibák szöveges magyarázata |
| Vázrajz | változási vázrajz és területkimutatás, koordinátajegyzék (új és megszűnő pontok külön, Excel), aranykorona-értékek, érintett szomszédos földrészletek a kiértesítéshez (Excel, a közös határ hosszával), új határok méretezése, ortogonális méretezés, a változás szöveges leírása |
| E-ING | adatigénylés előkészítése (mezők, munkaterület GML/DXF, megbízólevél, csomag), az E-ING megnyitása, a kapott adatszolgáltatás megnyitása ZIP-ből vagy GML-ből, a letöltések figyelése, igénylések naplója |
| Eszközök | szöveges parancs (pl. „a 103-at oszd fel 3 egyenlő részre”), pontok vonallá pontszámokból |

A bal oldalon a változástípus és a hozzá tartozó adatok állnak, alul a Végrehajtás. Az alsó füleken:
- **Ellenőrzés:** a hibák és figyelmeztetések száma a fül címében; egy sorra kattintva a rajz a hibás helyre ugrik.
- **Változások.**
- **Területszámítás:** hrsz, számított terület, előzetes (E), javítás (J), végleges (V).
- **Napló.**

**Kapcsolat az E-ING-gel (adatigénylés).**
- A földmérési adatszolgáltatást az E-ING felületén a földmérő a saját ügyfélkapus belépésével és érvényes földmérő
  igazolvánnyal igényli; nyilvános, bárki által használható gépi felület nincs.
- Előkészítés: *E-ING › Adatigénylés előkészítése*. A program kitölti a mezőket (település, fekvés, helyrajzi
  számok a kijelölésből; a munka jellege, munkaszám, megbízó), és elkészíti a munkaterület-fájlt (GML EOV-ban és DXF)
  a kijelölt földrészletekből vagy a rajzolt zárt alakzatból, ráhagyással. Az igénylési csomag egy mappába kerül (a
  megbízólevéllel együtt), az összefoglaló a vágólapra, és megnyílik az E-ING belépési oldala.
- Átvétel: a program figyeli a letöltési mappát. Ha megérkezik az adatszolgáltatás (ZIP vagy GML), felajánlja a
  megnyitását; *E-ING › Kapott adatszolgáltatás megnyitása* kézzel is működik.
- Az *Igénylések naplója* mutatja az előkészített és a megérkezett igényléseket.
- A belépési adatokat a program nem kéri és nem tárolja, és a felhasználó helyett semmit nem küld be.

**Munkaterület (változásvezetési mód).**
- Bekapcsolás: *Terület › Munkaterület: a kijelölt földrészletek*.
- Ezután csak a munkaterület objektumai jelölhetők ki és szerkeszthetők. A többi halványan látszik, a munkaterület
  határa szaggatott vonallal.
- Töréspont sem mozdítható el, ha munkaterületen kívüli objektum is használja.
- A mentett GML-ben a szomszédos objektumok változatlanok maradnak. Ha mégis módosulna egy kívüli objektum, az
  ellenőrzés figyelmeztet (MUNKATERULET).

**Beépítettség.** A területkimutatás változás utáni részében földrészletenként szerepel a beépítettség (az
épületek területe a földrészlet területéhez képest).

**Aranykorona.**
- Bevitel: *Vázrajz › Aranykorona-értékek*. Itt kell megadni a kataszteri tiszta jövedelmet (AK/ha) a változásban
  előforduló művelési ág – minőségi osztály párokra.
- A program településenként megjegyzi, és a területkimutatás (PDF, Excel) AK-oszlopába a terület (ha) × AK/ha
  kerül, földrészletenként és mindösszesen.
- Az AK/ha értékek a település osztályozási táblájából származnak. A GML-ben nincsenek benne, ezért kell megadni.

**Méretezés (mérési és kitűzési vázlat).**
- *Vázrajz › Új határok méretezése:* méret kerül az új és a módosult földrészletek minden új határszakaszára,
  beleértve a kettévágott régi határok darabjait is.
- *Ortogonális méretezés:* az új részletpontok abszcisszája és ordinátája a rajzolt alapvonalra (az első kijelölt
  vagy a legutóbb rajzolt vonal), a talppontig húzott merőlegessel.
- Mindkettő a segédrajz MERET rétegére kerül: szerkeszthető, nyomtatható, és DXF-be is kimegy.

**Jogi terület.**
- *Ráosztás* (alapértelmezett): a kis eltérés a kiinduló földrészletek összegére osztódik rá, így az új területek
  összege megegyezik a régiekével.
- *Községi gyűjtő*: minden földrészlet a saját számított területét kapja, a különbözet a községi gyűjtő sorába kerül.

## Munkamenet

1. **Adatszolgáltatás megnyitása.** Ez az FTTR-ből kapott GML-állomány.
   - A program a fájl saját szerkezetét átveszi: gyűjtőelem, névterek, koordináta-írásmód (`posList` / `pos` /
     `coordinates`), `srsName`, tizedesjegyek és koordinátasorrend (E N vagy N E, automatikusan felismerve).
   - A kimenetben csak a változott objektumok térnek el.
   - Az adatszolgáltatás tárgyát (`gmlGeobjIds`) a program kijelöli.
2. **Változástípus** kiválasztása (egy telekalakítási futtatásban egy telekalakítási típus kezelhető):
   - telekfelosztás, kisajátítás és osztatlan közös tulajdon megszüntetése (felosztás-jellegű profilok);
   - telekegyesítés;
   - telekhatár-rendezés és az Fttv. 14. § (8) szerinti kitűzés;
   - telekcsoport-újraosztás;
   - épület felvétele, módosítása vagy törlése;
   - művelési ág és minőségi osztály változása.
3. **Kijelölés és rajzolás** a térképen:
   - Kattintással kijelölhető egy földrészlet vagy épület.
   - A rajzlap Rajzolás parancsaival vágóvonal, határvonal vagy épületkontúr vehető fel. A pontok a meglévő részletpontokra, a
     töréspontokra és a *Geodéziai számítások* fül pontjaira illeszkednek, vagy pontszámokkal is megadhatók.
4. **Végrehajtás.** A program a *GML szerkesztési szabályok – szakmai útmutató* (Lechner, 2026.09.23.) szerint
   jár el:
   - **Objektumok állapota:** az új objektum GEOBJ_ID nélkül jön létre, a módosított megtartja a GEOBJ_ID-ját, a
     törölt kimarad az állományból.
   - **Kapcsolati mezők:** az FRSZ_ID és az ALR_ID a változástípus profilja szerint töltődik.
   - **Alrészletek és minőségi osztályok:** törölt + új párként képződnek újra, a régiek metszetéből. A 0,5 m²
     alatti darab a legnagyobb szomszédhoz kerül.
   - **Területek:** egész m²-re kerekítve, úgy, hogy az összegek egyezzenek.
   - **Épületek:** a befogadó földrészlethez kerülnek, és ott 1-től újraszámozódnak (SORSZAM, „1.ép”).
   - **Címkoordináta:** a módosítása a GEOBJ_ID törlésével jár.
   - **Felületek:** óramutató járása szerinti körüljárással íródnak.
   - **Részletpontok:** a hiányzó töréspontokba új részletpont kerül a következő szabad pontszámmal. Az
     objektumféleség, a jelkulcs és a pontkód az állomány meglévő részletpontjaitól öröklődik.
   - **Visszavonás:** minden lépés visszavonható.
5. **Ellenőrzés:**
   - XSD (az E-ING GML 2.8 séma);
   - kódlisták (objektumféleség rétegenként, település, fekvés, művelési ág, minőségi osztály);
   - kötelező mezők;
   - topológia: átfedés, lefedés, alrészletek és minőségi osztályok a földrészleten belül;
   - területek, és hogy a JOGI_TERULET egyezik-e a számítottal;
   - területösszegek;
   - alátörés-szabályok és teljesen kivett bel- és zártkerti ingatlan;
   - épületszámozás és -felirat;
   - FRSZ_ID és ALR_ID;
   - részletpont minden töréspontban;
   - pontszám-egyediség;
   - körüljárás.
6. **Mentés változási GML-ként.** Ezt kell feltölteni az E-ING felületén az FTTR-be.
7. **Vázrajz és területkimutatás:** PDF, a területkimutatás Excelben is. A tartalma a 8/2018. (VI. 29.) AM
   rendelet szerint:
   - fejléc (készítő, munkaszám, település és fekvés, adatszolgáltatás iktatószáma, a változás jellege, méretarány);
   - előtte–utána állapot, a szomszédos határokkal;
   - új határ 0,5 mm-es vonallal, megszűnő határ kettős áthúzással, régi hrsz áthúzva, új vastagon;
   - északjel, „a vázrajz méretek levételére nem alkalmas”;
   - címkoordináták kitöltött nullkörrel és táblázatban;
   - lábrész a záradékkal és az aláírás helyével;
   - a 13. § szerinti „együtt érvényes” szövegek.

Parancssorból is indítható: `GeodeziaTervezes.exe --eing adatszolgaltatas.gml`.

## A rajzlap (grafikus szerkesztő)

A rajzlapon két rajz van:

- **Az E-ING állomány objektumai:** földrészlet, alrészlet, épület, pontok. Ezeket a változástípusok és a
  töréspont-parancsok módosítják, az E-ING szabályai szerint.
- **A segédrajz:** vonal, törtvonal, sokszög, téglalap, kör, ív, pont, szöveg, méret. Szabadon szerkeszthető.

A változástípusok a segédrajzból dolgoznak:

- a kijelölt (különben az összes) vonal a vágó- vagy határvonal;
- a zárt alakzat az új épület vagy a részterület;
- a felhasznált vonalak a végrehajtás után eltűnnek.

**Parancsok** a szalagról (Rajzolás, Módosítás, E-ING, Lekérdezés, Nézet) vagy a parancssorból, magyar névvel vagy
a CAD-programokban megszokott rövidítéssel:

| Csoport | Parancsok |
|---|---|
| Rajzolás | VONAL `L`, TÖRTVONAL `PL`, SOKSZÖG `POL`, TÉGLALAP `REC`, KÖR `C` (3p: három pont), ÍV `A` (három pont), PONT `PO` (S1, S2… néven, pontszámként is), SZÖVEG `T`, MÉRET `DIM` |
| Módosítás | TÖRÖL `E`, MOZGAT `M`, MÁSOL `CO` (az E-ING objektum körvonala is), FORGAT `RO`, TÜKRÖZ `MI`, LÉPTÉK `SC`, ELTOL (párhuzamos) `O`, VÁG `TR`, HOSSZABBÍT `EX`, LETÖR (sarok) `F`, FELBONT `X` |
| E-ING | TÖRÉSPONT MOZGAT `TM`, BESZÚR `TB`, TÖRÖL `TT`. A közös töréspont minden érintett földrészletben együtt változik; meglévő földrészletnél ez határrendezés |
| Lekérdezés | TÁVOLSÁG `DI` (hossz, irányszög, dY, dX), TERÜLET `AA` (pontokkal vagy `o`: objektum), AZONOSÍT `ID`, LISTA `LI` |
| Nézet | ABLAK `Z`, TELJES `ZE` (Home), ELŐZŐ `ZP`, RÉTEGEK `LA`, TULAJDONSÁGOK `PR` (Ctrl+1), NYOMTAT `PLOT` (PDF, A4–A0, álló vagy fekvő, méretarány), TELJES KÉPERNYŐ (F11) |

**Kijelölés:**

- kattintás; Shift: hozzáadás;
- keret: balról jobbra csak a teljesen benne lévők, jobbról balra minden, amit érint;
- Ctrl+A: mind; Esc: törlés.

A kijelölés történhet a parancs előtt vagy után (Enter indítja a parancsot). A kijelölt segédrajz-objektumok fogóit
(négyzetek) kattintással fel lehet venni, és máshova tenni. Ctrl+C és Ctrl+V a kurzorhoz másol.

**Pontbevitel:**

- kattintás illesztéssel;
- pontszám (egész szám, ha van ilyen pont);
- `Y X` (X Y sorrendben is felismeri);
- `@dY dX` relatív;
- `@távolság<irányszög` poláris (az irányszög északtól az óramutató járásával: `45-30-15` vagy `45.5`);
- `t5` vagy `5.0`: 5 m a kurzor irányában.

Az üres Enter, a szóköz és a jobb kattintás a parancs végét jelenti, vagy megismétli az előző parancsot. A ↑ és ↓
nyíl a korábbi bevitelekhez lapoz. A rajzlapon gépelt szöveg a parancssorba kerül.

**Kapcsolók (állapotsor):**

- Illesztés (F3), a Módok menüben választható módokkal: végpont és töréspont, felezőpont, középpont, negyedpont,
  metszéspont, merőleges talppont, vonalra;
- Rács (F7);
- Derékszög (F8);
- Poláris követés (F10), lépése 5–90°;
- Rétegek;
- Tulajdonságok;
- Teljes képernyő (F11).

**Rétegek:**

- az E-ING objektumok csoportonként láthatók vagy rejthetők;
- a segédrajzhoz saját rétegek hozhatók létre, ezek láthatók vagy rejtettek, zárolhatók (a zárolt nem módosul),
  és színük van;
- az aktuális rétegre kerülnek az új objektumok.

**Tulajdonságok paletta:** a kijelölt objektum adatai. A segédrajznál a réteg, a koordináták, a sugár és a szöveg
szerkeszthető; E-ING objektumnál az „Adatok szerkesztése…” gomb nyitja meg a mezőket.

**Csere:**

- a DXF-export az E-ING rétegeket és a teljes segédrajzot is kiírja;
- a DXF-import minden rajzelemet (vonal, törtvonal, kör, ív, pont, szöveg) a saját rétegén hoz be a segédrajzba.

**Visszavonás és újra:** Ctrl+Z és Ctrl+Y; az állományt és a segédrajzot együtt állítja vissza.

**Színek:** zöld az új, narancs a módosított, piros szaggatott a megszűnő, kék a kijelölt.

## Felelősség és korlátok

- A program a földmérő munkáját segíti. A változási állomány és a vázrajz szakmai tartalmáért, valamint a
  jogszabályoknak való megfelelésért **a vázrajzot aláíró földmérő felel**. A vizsgálat és a záradékolás az
  ingatlanügyi hatóság feladata. A végső ellenőrzést az FTTR végzi; a program ellenőrzései a hibák többségét már
  leadás előtt jelzik, de nem helyettesítik ezt.
- **Tesztadatok:** a program két valódi FTTR-exporttal (2.2-es és 2.3-as séma; nincsenek a tárolóban, a rájuk
  épülő tesztek nélkülük kimaradnak) és egy saját szintetikus próbaállománnyal van tesztelve. A régebbi sémájú állományokat a program megnyitáskor a
  2.8-hoz igazítja. 2.8-as valódi exporttal még nem volt tesztelve: az első munkánál érdemes a kimenetet az FTTR
  ellenőrzésével összevetni.
- A **jelkulcstábla** (a szabványleírás 10. sz. melléklete) nincs benne a közzétett csomagban. Az új részletpontok
  jelkulcsa ezért az állomány meglévő részletpontjaitól öröklődik.
- A **kataszteri tiszta jövedelem** (12. §) nincs a GML-ben: az AK/ha értékeket a *Vázrajz › Aranykorona-értékek*
  ablakban kell megadni, ebből tölti ki a program a területkimutatás AK-oszlopát.
- A rendelet 7–9. mellékletének **területi hibahatár-képletei** még nincsenek beépítve. A program a JOGI_TERULET és a
  számított terület egyezését (1 m²-en belül) ellenőrzi.
- Az EÖI-k, a jogok és tények (szolgalmi jog, ingatlan egy részére bejegyzett jog) területei csak megjelennek és
  ellenőrződnek. Szerkesztésük (törlés + új felvétel) még kézi munka a forrás-GML-ben.
- A címkoordináta rétegazonosítója: a szabványleírás 6. sz. melléklete és a szöveg szerint **52**, az
  attribútumtábla egy helyen 55-öt ír. A program az 52-t használja.

## Források

- Földhivatali Portál, E-ING GML XSD verziók (2.8 kiegészítés, érvényes 2026.09.25-től):
  <https://www.foldhivatal.hu/content/view/325/20/> – a csomag: XSD, szabványleírás, attribútumtáblák,
  településazonosítók, *GML szerkesztési szabályok – szakmai útmutató*.
- Átállás menete (Lechner Tudásközpont, 2026.10.28.):
  <https://hirlevel.egov.hu/2026/11/08/indul-az-ingatlan-nyilvantartas-terkepi-adatbazisanak-informatikai-rendszere/>
- 8/2018. (VI. 29.) AM rendelet (Nemzeti Jogszabálytár: <https://njt.hu>)
- Szakmai kérdések: eing.konzultacio@lechnerkozpont.hu

## Fejlesztőknek

- `eing/sema.py`: az XSD betöltése, mezősorrend, séma szerinti ellenőrzés (lxml). A GML 3.1.1 alapsémából egy saját,
  egyszerűsített részhalmaz kell hozzá: `eing/sema/gml/3.1.1/base/gml.xsd`.
- `eing/allomany.py`: beolvasás és visszaírás a forrás szerkezetének megtartásával.
- `eing/valtozas.py`: a változástípusok.
- `eing/ellenor.py`: az ellenőrzések.
- `eing/vazrajz.py`, `eing/pdf_iro.py`: a vázrajz és a területkimutatás.
- `eing/minta.py`: a szintetikus próbaállomány.
- `eing/eing_kodok.json`: a kódlisták. Új szabványverziónál a csomagot a `eing_forras/szabvany_<verzió>/` mappába
  kell tenni, és újra kell futtatni az `eing_forras/kodlista_keszit.py`-t. Az XSD-t az `eing/sema/` mappába kell
  másolni.
- Tesztek: `tests/t_eing.py`, `tests/t_eing_gui.py`.
