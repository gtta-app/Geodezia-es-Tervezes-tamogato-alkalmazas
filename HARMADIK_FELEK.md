# Harmadik féltől származó összetevők

A Bemérés program saját kódja EUPL-1.2 licencű (lásd `LICENSE`, `README.md`). Az alábbi összetevők a saját licencük
alatt maradnak; az EUPL ezekre nem terjed ki.

A Bemérés alkalmazás telepített csomagjában (PyInstaller) a következő nyílt forrású összetevők vannak.
Mind ingyenes, megengedő licencű (MIT, BSD, Apache, PSF, Zlib): kereskedelmi célra is szabadon használható és
terjeszthető; a feltétel a licencszövegek és szerzői jogi megjegyzések mellékelése.

| Összetevő | Licenc | Mire kell |
|---|---|---|
| Python 3.14 | PSF License | futtatókörnyezet |
| Tcl/Tk 8.6 | Tcl/Tk (BSD-szerű) | grafikus felület |
| pypdfium2 (és a PDFium) | BSD-3-Clause / Apache-2.0; a PDFium függőségei (FreeType, HarfBuzz, ICU, libjpeg-turbo, OpenJPEG, libpng, libtiff, zlib, lcms2, Abseil, …) saját megengedő licenccel – szövegük a csomagban: `_internal\pypdfium2-*.dist-info\licenses` | PDF megjelenítés, szöveg, keresés, oldalműveletek, PDF → MD |
| pypdf | BSD-3-Clause | PDF-tömörítés |
| Pillow | MIT-CMU (HPND) | képek átméretezése, JPEG-tömörítése |
| ezdxf | MIT | DXF olvasás és írás |
| numpy | BSD-3-Clause (és 0BSD, MIT, Zlib, CC0 részek) | az ezdxf függősége |
| fontTools | MIT | az ezdxf függősége |
| openpyxl, et_xmlfile | MIT | Excel írás/olvasás |
| xlrd | BSD | régi Excel olvasása |
| lxml (libxml2, libxslt) | BSD-3-Clause (libxml2, libxslt: MIT) | E-ING GML olvasás/írás, XSD-ellenőrzés |
| Shapely | BSD-3-Clause | E-ING geometria (felosztás, egyesítés, metszetek) |
| GEOS (a Shapely része) | **LGPL-2.1** – dinamikusan csatolt DLL, kicserélhető; forrása: <https://libgeos.org> | geometriai műveletek |
| PyYAML | MIT | függőség |
| pyparsing, typing_extensions | MIT, PSF | az ezdxf függőségei |
| psutil | BSD-3-Clause | függőség |
| MarkupSafe | BSD-3-Clause | függőség |
| charset-normalizer | MIT | függőség |
| OpenSSL | Apache-2.0 | a Python HTTPS-kapcsolatai |
| libffi, expat | MIT | a Python része |
| zlib, bzip2, xz/lzma, zstd, mpdecimal | Zlib / BSD-szerű / közkincs | a Python része |
| Microsoft Visual C++ futtatókönyvtár | Microsoft terjesztési feltételek | futtatás |
| PyInstaller bootloader | GPL-2.0+ kivétellel (szabadon terjeszthető) | a csomagolás |

Nem része a csomagnak, de a program használhatja: a felhasználó által beállított helyi AI-modellt (a modell saját
licencével) és felhős AI-szolgáltatást (a felhasználó saját API-kulcsával, a szolgáltató feltételei szerint), valamint a
gépen telepített CAD-programot és böngészőt (a saját licencükkel). Az utcakép-modul a felhasználó saját API-kulcsával
egy külső térképszolgáltató beágyazási felületét használja; a szolgáltató feltételei a felhasználóra vonatkoznak.

Hivatalos adatok, amelyek a csomagban vannak: az E-ING GML 2.8 séma (`eing/sema/EING_GML_szabvany_leiras_2_8.xsd`) és
a szabványleírás mellékleteiből gépi úton kinyert kódlisták (`eing/eing_kodok.json`). Ezek a Földhivatali Portálon
közzétett hivatalos műszaki leírás részei (forrás: <https://www.foldhivatal.hu/content/view/325/20/>). A GML 3.1.1 alapséma helyett saját, egyszerűsített részhalmaz van a csomagban
(`eing/sema/gml/3.1.1/base/gml.xsd`). A vázrajz a gépen telepített Arial (vagy Segoe UI) betűkészletet ágyazza be a PDF-be
részhalmazként; betűkészletet a program nem terjeszt.

