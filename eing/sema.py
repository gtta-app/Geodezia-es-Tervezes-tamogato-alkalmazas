# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Az E-ING GML séma (XSD) betöltése: objektumtípusok, mezősorrend, kötelező mezők, geometriatípus; séma szerinti
ellenőrzés (lxml). A hivatalos XSD: eing/sema/EING_GML_szabvany_leiras_2_8.xsd (Földhivatali Portál)."""
import os
import xml.etree.ElementTree as ET

ITT = os.path.dirname(os.path.abspath(__file__))
XSD = os.path.join(ITT, "sema", "EING_GML_szabvany_leiras_2_8.xsd")
XS = "{http://www.w3.org/2001/XMLSchema}"
EING_NS = "eing.foldhivatal.hu"
GML_NS = "http://www.opengis.net/gml"
GEOM = {"gml:PointPropertyType": "pont", "gml:LineStringPropertyType": "vonal", "gml:PolygonPropertyType": "felulet"}


class Mezo:
    __slots__ = ("nev", "tipus", "kotelezo", "nillable", "fix")

    def __init__(self, nev, tipus, kotelezo, nillable=False, fix=None):
        self.nev, self.tipus, self.kotelezo, self.nillable, self.fix = nev, tipus, kotelezo, nillable, fix

    def __repr__(self):
        return f"{self.nev}:{self.tipus}{'!' if self.kotelezo else ''}"


class Tipus:
    """Egy objektumtípus (pl. FOLDRESZLETEK): mezők a séma szerinti sorrendben, geometria fajtája."""

    def __init__(self, nev, mezok, geom):
        self.nev, self.mezok, self.geom = nev, mezok, geom
        self.mezo = {m.nev: m for m in mezok}

    @property
    def adatmezok(self):
        return [m for m in self.mezok if m.nev != "geometry"]


def _beolvas():
    gy = ET.parse(XSD).getroot()
    verzio = gy.get("version")
    tipusok = {c.get("name"): c for c in gy.findall(XS + "complexType")}

    def mezok_ki(ct):
        ext = ct.find(f"{XS}complexContent/{XS}extension")
        ki = []
        if ext is None:
            return ki
        alap = ext.get("base", "")
        if alap.startswith("eing:"):
            ki += mezok_ki(tipusok[alap[5:]])
        for e in ext.iter(XS + "element"):
            ki.append(Mezo(e.get("name"), e.get("type", ""), e.get("minOccurs", "1") != "0",
                           e.get("nillable") == "true", e.get("fixed")))
        # a közös mezők szekvenciája egészében opcionális (minOccurs=0), de az OBJ_FELS, RETEG_ID, RETEG_NEV
        # az attribútumtáblák szerint mindig kötelező – a mezők saját minOccurs-a ezt adja
        return ki

    ki = {}
    for e in gy.findall(XS + "element"):
        if e.get("substitutionGroup") != "gml:_Feature":
            continue
        ms = mezok_ki(tipusok[e.get("type").split(":")[1]])
        geom = next((GEOM.get(m.tipus) for m in ms if m.nev == "geometry"), None)
        ki[e.get("name")] = Tipus(e.get("name"), ms, geom)
    return verzio, ki


VERZIO, TIPUSOK = _beolvas()
_sema = None


def ellenoriz(xml_bajtok):
    """Séma szerinti ellenőrzés. Vissza: [(sor, üzenet)] – üres lista, ha érvényes. lxml nélkül: None."""
    global _sema
    try:
        from lxml import etree
    except ImportError:
        return None
    if _sema is None:
        # a gyűjteményt (gml:FeatureCollection) a GML-részhalmaz, az objektumokat az E-ING séma írja le
        burok = (f'<schema xmlns="http://www.w3.org/2001/XMLSchema" targetNamespace="urn:bemeres:burok">'
                 f'<import namespace="{EING_NS}" schemaLocation="{_uri(XSD)}"/>'
                 f'<import namespace="{GML_NS}" schemaLocation="{_uri(os.path.join(ITT, "sema", "gml", "3.1.1", "base", "gml.xsd"))}"/>'
                 '</schema>')
        _sema = etree.XMLSchema(etree.fromstring(burok.encode("utf-8"), base_url=_uri(os.path.join(ITT, "sema", "burok.xsd"))))
    doc = etree.fromstring(xml_bajtok, etree.XMLParser(huge_tree=True, resolve_entities=False, load_dtd=False,
                                                           no_network=True))
    _sema.validate(doc)
    return [(h.line, _magyarit(h.message)) for h in _sema.error_log]


def _uri(ut):
    from pathlib import Path
    return Path(ut).resolve().as_uri()


def _magyarit(u):
    return (u.replace("{eing.foldhivatal.hu}", "").replace("{http://www.opengis.net/gml}", "gml:")
            .replace("This element is not expected.", "Itt nem várt elem.")
            .replace("Missing child element(s).", "Hiányzó elem(ek).")
            .replace("Expected is", "Elvárt:").replace("is not a valid value of", "nem érvényes érték:"))
