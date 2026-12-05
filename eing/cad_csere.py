# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Csere CAD-programmal (DXF) és koordinátajegyzékkel.

- DXF-export: az E-ING állomány rétegenként (földrészletek, alrészletek, épületek, részletpontok, feliratok), az
  új / módosított objektumok külön rétegen; plusz üres szerkesztőrétegek (EING_VAGO, EING_EPULET_UJ, EING_RESZ),
  amelyekre a CAD-ben megrajzolt vágóvonalak / épületek / részterületek visszaolvashatók.
- DXF-import: a szerkesztőrétegek vonalai (LINE, LWPOLYLINE, POLYLINE) → a program rajzai.
- Koordinátajegyzék: „pontszám Y X [Z] [kód]” (szóköz, pontosvessző, vessző vagy tabulátor elválasztás) be és ki.
"""
import os, re

os.environ.setdefault("EZDXF_DISABLE_C_EXT", "1")

RETEGEK = {
    "FOLDRESZLETEK": ("EING_FOLDRESZLET", 7), "ALRESZLETEK": ("EING_ALRESZLET", 8),
    "TERMOFOLD_MINOSEGI_OSZTALYOK": ("EING_MINOSEGI_OSZTALY", 9), "EPULETEK": ("EING_EPULET", 4),
    "RESZLETPONTOK": ("EING_RESZLETPONT", 3), "CIMKOORDINATA": ("EING_CIMKOORDINATA", 6),
}
SZERK = {"EING_VAGO": 1, "EING_EPULET_UJ": 5, "EING_RESZ": 2}
BETU = "EING_ARIAL"                     # a szövegstílus: Arial (TrueType) – az ékezetes betűk minden CAD-ben jók
CIM_BLOKK = "EING_CIMKOORDINATA"        # a címkoordináta jelkulcsa (195): kör, a középpontjában ponttal


def _betustilus(doc):
    """Arial szövegstílus (és a Standard is Arial legyen, ha egy szöveg mégis azzal készülne)."""
    if BETU not in doc.styles:
        doc.styles.add(BETU, font="arial.ttf")
    try:
        doc.styles.get("Standard").dxf.font = "arial.ttf"
    except Exception:
        pass
    return {"style": BETU}


def _cim_blokk(doc):
    if CIM_BLOKK not in doc.blocks:
        b = doc.blocks.new(CIM_BLOKK)
        b.add_circle((0, 0), 0.5)
        b.add_circle((0, 0), 0.08)
    return CIM_BLOKK


def dxf_export(a, ut, vonalak=(), ents=()):
    import ezdxf
    import ezdxf.enums
    doc = ezdxf.new("R2010", setup=["linetypes"])          # csak a vonaltípusok; betűstílusból csak az Arial
    for nev, szin in list(RETEGEK.values()) + [(f"{n}_UJ", 3) for n, _ in RETEGEK.values()] + \
            [(f"{n}_MODOSULT", 30) for n, _ in RETEGEK.values()] + [("EING_MEGSZUNO", 1), ("EING_FELIRAT", 7)] + \
            list(SZERK.items()):
        if nev not in doc.layers:
            doc.layers.add(nev, color=szin)
    doc.layers.get("EING_MEGSZUNO").dxf.linetype = "DASHED"
    st = _betustilus(doc)
    _cim_blokk(doc)
    msp = doc.modelspace()
    for o in a.objektumok:
        if o.tipus not in RETEGEK or not o.geometria:
            continue
        reteg = RETEGEK[o.tipus][0]
        all_ = a.allapot(o)
        if all_ == "uj":
            reteg += "_UJ"
        elif all_ == "modositott":
            reteg += "_MODOSULT"
        g = o.geometria
        if isinstance(g, tuple):
            if o.tipus == "CIMKOORDINATA":                  # jelkulcs + házszám, nem csak egy pont
                msp.add_blockref(CIM_BLOKK, g[:2], dxfattribs={"layer": reteg})
                if o.get("FELIRAT"):
                    msp.add_text(o.get("FELIRAT"), height=1.0, dxfattribs={"layer": reteg, **st}).set_placement(
                        (g[0] + 0.8, g[1]), align=ezdxf.enums.TextEntityAlignment.MIDDLE_LEFT)
                continue
            msp.add_point(g, dxfattribs={"layer": reteg})
            felirat = o.get("PONTSZAM") or o.get("FELIRAT")
            if felirat:
                msp.add_text(felirat, height=0.6, dxfattribs={"layer": reteg, **st}).set_placement((g[0] + 0.3, g[1] + 0.3))
            continue
        for gy in g:
            msp.add_lwpolyline(gy, close=True, dxfattribs={"layer": reteg})
        if o.tipus in ("FOLDRESZLETEK", "EPULETEK", "ALRESZLETEK"):
            from . import geom as GE
            c = GE.poligon(g).representative_point()
            szoveg = o.get("FELIRAT") or o.get("HRSZ") or ""
            if o.tipus == "ALRESZLETEK":
                szoveg = (o.get("ALATORES") or "") + " " + (o.get("FELIRAT") or "")
            msp.add_text(szoveg.strip(), height=1.5 if o.tipus == "FOLDRESZLETEK" else 1.0,
                         dxfattribs={"layer": "EING_FELIRAT", **st}).set_placement((c.x, c.y), align=ezdxf.enums.TextEntityAlignment.MIDDLE_CENTER)
    for o in a.tipusu("FELIRATOK"):
        g, s = o.geometria, (o.get("FELIRAT") or "").strip()
        if s and isinstance(g, tuple):
            msp.add_text(s, height=1.0, dxfattribs={"layer": "EING_FELIRAT", **st}).set_placement(g[:2])
    for t, m, g in a.torolt:
        if g and t in ("FOLDRESZLETEK", "EPULETEK", "ALRESZLETEK"):
            for gy in g:
                msp.add_lwpolyline(gy, close=True, dxfattribs={"layer": "EING_MEGSZUNO"})
    for v in vonalak:
        if len(v) >= 2:
            msp.add_lwpolyline(v, dxfattribs={"layer": "EING_VAGO"})
    segedrajz_dxfbe(doc, ents)
    import sablonok as SB
    SB.dxf_semleges(doc)
    doc.saveas(ut)
    return ut


def segedrajz_dxfbe(doc, ents):
    """A rajzlap segédrajza a DXF-be, a saját rétegein (vonal, kör, ív, pont, szöveg, méret)."""
    import math
    from . import cad as C
    msp = doc.modelspace()
    st = _betustilus(doc)
    for e in ents:
        r = e["reteg"] if e["reteg"] != "SEGED" else "EING_SEGED"
        if r not in doc.layers:
            doc.layers.add(r, color=7)
        at = {"layer": r}
        att = {"layer": r, **st}
        t = e["t"]
        if t == "vonal":
            msp.add_lwpolyline(e["p"], close=bool(e.get("zart")), dxfattribs=at)
        elif t == "kor":
            msp.add_circle(e["c"], e["r"], dxfattribs=at)
        elif t == "iv":
            msp.add_arc(e["c"], e["r"], e["a0"], e["a1"], dxfattribs=at)
        elif t == "pont":
            msp.add_point(e["p"], dxfattribs=at)
            if e.get("nev"):
                msp.add_text(e["nev"], height=0.5, dxfattribs=att).set_placement((e["p"][0] + 0.3, e["p"][1] + 0.3))
        elif t == "szoveg":
            msp.add_text(e["s"], height=e["h"], rotation=e["forg"], dxfattribs=att).set_placement(e["p"])
        elif t == "meret":
            a_, b_ = C.meret_vonal(e)
            for p, q in ((e["p1"], a_), (e["p2"], b_), (a_, b_)):
                msp.add_line(p, q, dxfattribs=at)
            c = ((a_[0] + b_[0]) / 2, (a_[1] + b_[1]) / 2)
            ang = math.degrees(math.atan2(b_[1] - a_[1], b_[0] - a_[0]))
            if ang > 90 or ang < -90:
                ang += 180
            st = C.meret_stilus(e)                         # 11. melléklet: szín, dőlt, aláhúzott
            ma = dict(att, color=st["aci"], **({"oblique": 15.0} if st["dolt"] else {}))
            msp.add_text(("%%u" if st["alahuz"] else "") + C.meret_szoveg(e), height=0.8, rotation=ang,
                         dxfattribs=ma).set_placement(c)


def dxf_segedrajz(ut):
    """Egy DXF rajzelemei a rajzlap segédrajzába (az EING_* állományrétegek kivételével; az EING_VAGO,
    EING_EPULET_UJ, EING_RESZ, EING_SEGED szerkesztőrétegek a SEGED rétegre kerülnek)."""
    import ezdxf
    from . import cad as C
    doc = ezdxf.readfile(ut)
    ki = []
    allomany = {n for n, _ in RETEGEK.values()} | {f"{n}_UJ" for n, _ in RETEGEK.values()} |                {f"{n}_MODOSULT" for n, _ in RETEGEK.values()} | {"EING_MEGSZUNO", "EING_FELIRAT"}
    for e in doc.modelspace():
        reteg = e.dxf.layer
        if reteg.upper() in allomany:
            continue
        r = "SEGED" if reteg.upper() in SZERK or reteg.upper() == "EING_SEGED" else reteg
        t = e.dxftype()
        try:
            if t == "LINE":
                ki.append(C.vonal([(e.dxf.start.x, e.dxf.start.y), (e.dxf.end.x, e.dxf.end.y)], reteg=r))
            elif t == "LWPOLYLINE":
                pts = [(float(p[0]), float(p[1])) for p in e.get_points("xy")]
                if len(pts) >= 2:
                    ki.append(C.vonal(pts, zart=bool(e.closed), reteg=r))
            elif t == "POLYLINE":
                pts = [(float(v.dxf.location.x), float(v.dxf.location.y)) for v in e.vertices]
                if len(pts) >= 2:
                    ki.append(C.vonal(pts, zart=bool(e.is_closed), reteg=r))
            elif t == "CIRCLE":
                ki.append(C.kor((e.dxf.center.x, e.dxf.center.y), e.dxf.radius, reteg=r))
            elif t == "ARC":
                ki.append(C.iv((e.dxf.center.x, e.dxf.center.y), e.dxf.radius, e.dxf.start_angle, e.dxf.end_angle, reteg=r))
            elif t == "POINT":
                ki.append(C.pont((e.dxf.location.x, e.dxf.location.y), reteg=r))
            elif t in ("TEXT", "MTEXT"):
                s = e.dxf.text if t == "TEXT" else e.plain_text()
                p = e.dxf.insert
                ki.append(C.szoveg((p.x, p.y), s, getattr(e.dxf, "height", 1.0) or getattr(e.dxf, "char_height", 1.0),
                                   getattr(e.dxf, "rotation", 0.0), reteg=r))
        except (AttributeError, ValueError):
            continue
    return ki


def dxf_import(ut, retegek=tuple(SZERK)):
    """A szerkesztőrétegek vonalai: {réteg: [[(E, N), …], …]} (zárt vonalnál az első pont nem ismétlődik)."""
    import ezdxf
    doc = ezdxf.readfile(ut)
    ki = {r: [] for r in retegek}
    nagy = {r.upper(): r for r in retegek}
    for e in doc.modelspace():
        r = nagy.get(e.dxf.layer.upper())
        if r is None:
            continue
        t = e.dxftype()
        if t == "LINE":
            ki[r].append([(float(e.dxf.start.x), float(e.dxf.start.y)), (float(e.dxf.end.x), float(e.dxf.end.y))])
        elif t == "LWPOLYLINE":
            pts = [(float(p[0]), float(p[1])) for p in e.get_points("xy")]
            ki[r].append(pts)
        elif t == "POLYLINE":
            ki[r].append([(float(v.dxf.location.x), float(v.dxf.location.y)) for v in e.vertices])
    return ki


def koordinatak_be(ut, elvalaszto="auto", tizedes="auto"):
    """Koordinátajegyzék: {pontszám: (E, N)}. Az oszlopelválasztó és a tizedesjel választható („auto”: felismerés,
    lásd koordinata_olvaso); az oszlopsorrendet (Y X vagy X Y) az EOV-tartomány dönti el."""
    import koordinata_olvaso as KO
    ki = {}
    sorok, _, tiz = KO.tablazat(KO.szoveg_olvas(ut), elvalaszto, tizedes)
    for r in sorok:
        r = [x for x in r if x != ""]
        if len(r) < 3:
            continue
        try:
            a, b = KO.szam(r[1], tiz), KO.szam(r[2], tiz)
        except ValueError:
            continue
        e, n = (b, a) if a < 400000 < b else (a, b)
        if 400000 < e < 950000 and 30000 < n < 370000:
            ki[r[0]] = (e, n)
    return ki


def koordinatak_ki(a, ut, csak_uj=True):
    sorok = []
    for o in a.tipusu("RESZLETPONTOK"):
        if csak_uj and a.allapot(o) != "uj":
            continue
        g = o.geometria
        if g:
            sorok.append(f"{o.get('PONTSZAM')};{g[0]:.2f};{g[1]:.2f};{o.get('PONTKOD') or ''}")
    with open(ut, "w", encoding="utf-8") as f:
        f.write("pontszám;Y (EOV);X (EOV);pontkód\n" + "\n".join(sorok) + "\n")
    return len(sorok)
