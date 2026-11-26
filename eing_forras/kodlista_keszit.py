# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Az E-ING GML 2.8 szabványleírás mellékleteiből (Word-táblák) gépi kódlista: eing_kodok.json.
Forrás: a Földhivatali Portálon közzétett „EING XSD 2.8 verzió kiegészítés” csomag (VTM_2_8_xsd_kieg).
Futtatás: python eing_forras\\kodlista_keszit.py  (a kimenet: eing\\eing_kodok.json)"""
import json, os, re, sys, zipfile
import xml.etree.ElementTree as ET

ITT = os.path.dirname(os.path.abspath(__file__))
CSOMAG = os.path.join(ITT, "szabvany_2_8", "VTM_2_8_xsd_kieg")
KI = os.path.join(os.path.dirname(ITT), "eing", "eing_kodok.json")
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def tablak(docx):
    """A Word-dokumentum táblái: [[sor cellaszövegei], …], a táblát megelőző bekezdés szövegével."""
    gy = ET.fromstring(zipfile.ZipFile(docx).read("word/document.xml"))
    test = gy.find(W + "body")
    ki, elozo = [], ""
    for elem in test:
        if elem.tag == W + "p":
            s = "".join(x.text or "" for x in elem.iter(W + "t")).strip()
            if s:
                elozo = s
        elif elem.tag == W + "tbl":
            sorok = []
            for tr in elem.iter(W + "tr"):
                sorok.append([" ".join("".join(x.text or "" for x in p.iter(W + "t")).strip()
                                       for p in tc.iter(W + "p")).strip() for tc in tr.iter(W + "tc")])
            ki.append((elozo, sorok))
    return ki


def fej(t, *szavak):
    return t[1] and all(any(sz.upper() in c.upper() for c in t[1][0]) for sz in szavak)


def main():
    kieg = tablak(os.path.join(CSOMAG, "EING_XSD_szabvany_leiras_2.8_kieg.docx"))
    kod = {}
    obj = next(t for t in kieg if fej(t, "KOD", "LEIRAS") and len(t[1][0]) == 2 and len(t[1]) > 50)
    kod["obj_fels"] = {r[0]: r[1] for r in obj[1][1:] if r[0]}
    ossz = next(t for t in kieg if fej(t, "Objektumtípus", "OBJ_FELS"))
    reteg_fels = {}
    for r in ossz[1][1:]:
        if len(r) >= 2 and r[0] and r[1]:
            reteg_fels.setdefault(r[0].replace(" ", ""), []).append(r[1])
    kod["tipus_obj_fels"] = reteg_fels
    parok = [t for t in kieg if fej(t, "KOD_ID", "KOD_NEV")]
    kod["fekves"] = {int(r[0]): r[1] for r in parok[0][1][1:] if r[0].strip().isdigit()}
    kod["jogi_statusz"] = {int(r[0]): r[1] for r in parok[1][1][1:] if r[0].strip().isdigit()}
    ret = next(t for t in kieg if fej(t, "RETEG_ID", "RETEG_NEV"))
    kod["retegek"] = {int(r[0]): r[1] for r in ret[1][1:] if r[0].strip().isdigit()}
    muv = [t for t in parok[2:] if any("Szántó" in " ".join(r) for r in t[1])][0]
    kod["muvelesi_ag"] = {int(r[0]): r[1] for r in muv[1][1:] if r[0].strip().isdigit()}
    mo = [t for t in parok if any(r and r[-1] == "1 osztály" or "1 osztály" in r for r in t[1])][0]
    kod["minosegi_osztaly"] = {int(r[0]): r[1] for r in mo[1][1:] if r[0].strip().isdigit()}
    tel = tablak(os.path.join(CSOMAG, "EING_XSD_szabvany_leiras_2.8_3mell_telepules_ID.docx"))
    kod["telepulesek"] = {r[1]: int(r[2]) for t in tel for r in t[1][1:]
                          if len(r) >= 3 and r[2].strip().isdigit()}
    kod["_forras"] = "EING GML 2.8 szabványleírás kiegészítéssel (Földhivatali Portál, érvényes 2026.09.25-től)"
    for k, v in kod.items():
        if not k.startswith("_"):
            print(f"{k}: {len(v)}")
            if not v:
                sys.exit(f"Üres kódlista: {k}")
    os.makedirs(os.path.dirname(KI), exist_ok=True)
    with open(KI, "w", encoding="utf-8") as g:
        json.dump(kod, g, ensure_ascii=False, indent=1)
    print("Kész:", KI)


if __name__ == "__main__":
    main()
