# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""SZINTETIKUS próbaállomány az E-ING GML 2.8 séma szerint – a tesztekhez és a program kipróbálásához.

FIGYELEM: ez NEM hivatalos E-ING adatszolgáltatás, az adatai kitaláltak. A szerkezete a nyilvánosan elérhető valódi
FTTR-exportokét követi (gml:FeatureCollection, gml:metaDataProperty/GenericMetaData/MetaDataList, gml:featureMembers,
gml:boundedBy/Envelope, Point/pos, Polygon/exterior/LinearRing/posList, srsName="urn:x-ogc:def:crs:EPSG:23700",
srsDimension="2", gml:id="fid-<GEOBJ_ID>"). A valódi FTTR-kivágat szerkezetét a program
beolvasáskor átveszi, így a kimenet azt követi. A JELKULCS-értékek itt helykitöltők (a 10. sz. melléklet jelkulcs-
táblája nem része a közzétett csomagnak); valódi munkánál a program a kapott állomány meglévő pontjaitól veszi át.
"""
from lxml import etree

from . import sema as S
from . import kodok as K
from .allomany import REtEG_TIPUS

E, G = "{%s}" % S.EING_NS, "{%s}" % S.GML_NS
SZENTGAL = 2961
_id = [900000000000]


def _uj_id():
    _id[0] += 1
    return str(_id[0])


SRS = {"srsDimension": "2", "srsName": "urn:x-ogc:def:crs:EPSG:23700"}


def _feature(gy, tipus, mezok, geom_xml):
    el = etree.SubElement(gy, E + tipus)
    el.set(G + "id", f"fid-{mezok.get('GEOBJ_ID')}")
    pts = [tuple(map(float, p.text.split())) for p in geom_xml.iter(G + "pos")]
    for pl in geom_xml.iter(G + "posList"):
        sz = list(map(float, pl.text.split()))
        pts += list(zip(sz[::2], sz[1::2]))
    env = etree.SubElement(etree.SubElement(el, G + "boundedBy"), G + "Envelope", **SRS)
    etree.SubElement(env, G + "lowerCorner").text = f"{min(p[0] for p in pts):.2f} {min(p[1] for p in pts):.2f}"
    etree.SubElement(env, G + "upperCorner").text = f"{max(p[0] for p in pts):.2f} {max(p[1] for p in pts):.2f}"
    rid = REtEG_TIPUS[tipus]
    alap = {"RETEG_ID": rid, "RETEG_NEV": K.retegek()[rid]}
    alap.update(mezok)
    for m in S.TIPUSOK[tipus].adatmezok:
        if m.nev in alap and alap[m.nev] is not None:
            etree.SubElement(el, E + m.nev).text = str(alap[m.nev])
    g = etree.SubElement(el, E + "geometry")
    g.append(geom_xml)
    return el


def _poli(gyuru):
    if gyuru[0] != gyuru[-1]:
        gyuru = gyuru + [gyuru[0]]
    p = etree.Element(G + "Polygon", **SRS)
    lr = etree.SubElement(etree.SubElement(p, G + "exterior"), G + "LinearRing", srsDimension="2")
    etree.SubElement(lr, G + "posList").text = " ".join(f"{e:.2f} {n:.2f}" for e, n in gyuru)
    return p


def _pont(e, n):
    p = etree.Element(G + "Point", **SRS)
    etree.SubElement(p, G + "pos").text = f"{e:.2f} {n:.2f}"
    return p


def _om(gyuru):
    """óramutató szerinti sorrend (E kelet, N észak)"""
    s = sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(gyuru, gyuru[1:] + gyuru[:1]))
    return gyuru[::-1] if s > 0 else gyuru


def keszit(ut=None):
    """Egy belterületi utcarészlet Szentgálon (kitalált adatok): 4 telek, utca, alrészletek, minőségi osztályok,
    épületek, részletpontok, címkoordináták. Vissza: XML-bájtok (és ha van ut, fájlba is írja)."""
    _id[0] = 900000000000
    gyoker = etree.Element(G + "FeatureCollection", nsmap={"eing": S.EING_NS, "gml": S.GML_NS})
    md = etree.SubElement(gyoker, G + "metaDataProperty")
    ml = etree.SubElement(etree.SubElement(md, G + "GenericMetaData"), "MetaDataList")
    etree.SubElement(ml, "gmlID").text = "SZINTETIKUS-MINTA-NEM-HIVATALOS"
    etree.SubElement(ml, "gmlExportDate").text = "1795400000000"
    erintett = etree.SubElement(ml, "gmlGeobjIds")
    etree.SubElement(ml, "xsdVersion").text = S.VERZIO
    gy = etree.SubElement(gyoker, G + "featureMembers")

    E0, N0 = 553000.00, 186000.00            # Szentgál környéke (EOV)
    telkek = [("101", 0, 20), ("102", 20, 40), ("103", 40, 65), ("104", 65, 85)]
    pontok = {}

    def pt(e, n):
        k = (round(e, 2), round(n, 2))
        if k not in pontok:
            pontok[k] = str(len(pontok) + 1)
        return k

    ids = {}
    kozos = dict(TELEPULES_ID=SZENTGAL, FEKVES=K.FEKVES_BEL)
    for hrsz, x0, x1 in telkek:
        gyuru = _om([pt(E0 + x0, N0), pt(E0 + x1, N0), pt(E0 + x1, N0 + 50), pt(E0 + x0, N0 + 50)])
        ter = (x1 - x0) * 50
        egesz_kivett = hrsz in ("101", "104")
        f_id = _uj_id()
        ids[hrsz] = f_id
        _feature(gy, "FOLDRESZLETEK", dict(GEOBJ_ID=f_id, OBJ_FELS="BD01", HRSZ=hrsz, FELIRAT=hrsz, JOGI_TERULET=ter,
                                           MUVEL_AG=K.KIVETT if egesz_kivett else None, **kozos), _poli(gyuru))
        if not egesz_kivett:
            if hrsz == "102":                # két alrészlet: a – kivett (udvar), b – kert
                alr = [("a", K.KIVETT, K.NEM_ERTELMEZETT_MINOSEG, N0, N0 + 20), ("b", 4556, 1000001503, N0 + 20, N0 + 50)]
            else:                            # egy alrészlet: betűjel nélkül
                alr = [("", 4556, 1000001504, N0, N0 + 50)]
            for betu, muv, mo, n0, n1 in alr:
                g = _om([pt(E0 + x0, n0), pt(E0 + x1, n0), pt(E0 + x1, n1), pt(E0 + x0, n1)])
                t = int((x1 - x0) * (n1 - n0))
                a_id = _uj_id()
                _feature(gy, "ALRESZLETEK", dict(GEOBJ_ID=a_id, OBJ_FELS="BE01", HRSZ=hrsz, ALATORES=betu,
                                                 FELIRAT=(betu + " " if betu else "") + K.MUVAG_ROVID[muv],
                                                 MUVEL_AG=muv, JOGI_TERULET=t, FRSZ_ID=f_id, **kozos), _poli(g))
                msz = K.minoseg_szam(mo)
                _feature(gy, "TERMOFOLD_MINOSEGI_OSZTALYOK",
                         dict(GEOBJ_ID=_uj_id(), OBJ_FELS="BF01", HRSZ=hrsz,
                              FELIRAT=f"{K.MUVAG_ROVID[muv]} {msz}" if msz else K.MUVAG_ROVID[muv], MUVEL_AG=muv,
                              JOGI_TERULET=t, MIN_OSZT=mo, ALR_ID=a_id, FRSZ_ID=f_id, **kozos), _poli(g))
        if hrsz in ("101", "102", "103"):    # lakóház a telek elején
            g = _om([pt(E0 + x0 + 3, N0 + 35), pt(E0 + x0 + 13, N0 + 35), pt(E0 + x0 + 13, N0 + 45), pt(E0 + x0 + 3, N0 + 45)])
            _feature(gy, "EPULETEK", dict(GEOBJ_ID=_uj_id(), OBJ_FELS="CA01", HRSZ=hrsz, FELIRAT="1.ép", SORSZAM=1,
                                          JOGI_TERULET=100, FRSZ_ID=f_id, **kozos), _poli(g))
            _feature(gy, "CIMKOORDINATA", dict(GEOBJ_ID=_uj_id(), OBJ_FELS="AD01", HRSZ=hrsz, FELIRAT="1",
                                               LEIRAS="1.ép", PONTSZAM="1", JELKULCS=195, FRSZ_ID=f_id, **kozos),
                     _pont(E0 + x0 + 8, N0 + 40))
    # utca a telkek előtt (északra)
    gyuru = _om([pt(E0, N0 + 50), pt(E0 + 20, N0 + 50), pt(E0 + 40, N0 + 50), pt(E0 + 65, N0 + 50), pt(E0 + 85, N0 + 50),
                 pt(E0 + 85, N0 + 62), pt(E0, N0 + 62)])
    ids["105"] = _uj_id()
    _feature(gy, "FOLDRESZLETEK", dict(GEOBJ_ID=ids["105"], OBJ_FELS="BC01", HRSZ="105", FELIRAT="105",
                                       JOGI_TERULET=85 * 12, MUVEL_AG=K.KIVETT, **kozos), _poli(gyuru))
    for (e, n), psz in pontok.items():
        _feature(gy, "RESZLETPONTOK", dict(GEOBJ_ID=_uj_id(), OBJ_FELS="AC07", PONTSZAM=psz, JELKULCS=1), _pont(e, n))
    erintett.text = f"{ids['102']} {ids['103']}"
    b = etree.tostring(gyoker, xml_declaration=True, encoding="UTF-8", pretty_print=True)
    if ut:
        with open(ut, "wb") as f:
            f.write(b)
    return b
