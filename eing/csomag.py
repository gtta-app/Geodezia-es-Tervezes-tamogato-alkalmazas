# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""A kapott E-ING adatszolgáltatás beolvasása, bármilyen csomagolásban.

Az FTTR az adatszolgáltatást hrsz-enként egy-egy aláírt ASiC-E konténerben (.asice) adja; ebben van a térképi kivágat
(GML), a földkönyv (XML és PDF), a szomszédos földrészletek földkönyve, a kísérőbizonylat és a metaadatok. Több hrsz
esetén több .asice érkezik, gyakran egy ZIP-be csomagolva. Ez a modul
- elfogad .gml, .asice, .zip (benne .asice, .gml vagy további .zip) állományt és mappát is;
- mindent kibont egy mappába (a ZIP mellé), hogy a PDF-ek kézzel is elérhetők legyenek;
- a GML-eket egy állománnyá vonja össze (az átfedő objektumok – azonos GEOBJ_ID – egyszer szerepelnek);
- a földkönyvi XML-ekből hrsz-enként kigyűjti a leíró adatokat (cím, terület, művelési ág, kivett/közterület,
  jogosultak neve és hányada).
A konténer aláírását nem ellenőrzi (azt az E-ING / a hitelesítő szoftver végzi)."""
import copy, io, json, os, re, zipfile
from pathlib import Path

from . import allomany as EA

KITERJESZTES = (".gml", ".asice", ".zip")
_MAX_MELYSEG = 4


class Egyseg:
    """Egy adatszolgáltatási egység (rendszerint egy hrsz): GML-bájtok és kísérő anyagok."""

    def __init__(self, nev, gml, forras):
        self.nev, self.gml, self.forras = nev, gml, forras
        self.foldkonyv = []                     # XML-bájtok (saját és szomszédok)
        self.adat = {}                          # data.json
        self.pdf = []                           # kibontott PDF-ek útja

    def __repr__(self):
        return f"<Egyseg {self.nev}>"


def _biztonsagos_cel(cel, nev):
    p = (cel / nev).resolve()
    return p if p.is_relative_to(cel.resolve()) else None


def _zipbol(z, nev, cel, melyseg, egysegek, hibak):
    """Egy ZIP / ASiC-E konténer tartalma: a belső konténerek rekurzívan, a GML-ek egységenként."""
    tagok = z.namelist()
    gmlek = [n for n in tagok if n.lower().endswith(".gml")]
    asice = nev.lower().endswith(".asice") or "mimetype" in tagok and any(
        n.startswith("META-INF/") for n in tagok)
    if asice:                                   # egy konténer = egy egység
        cel_m = cel / Path(nev).stem
        cel_m.mkdir(parents=True, exist_ok=True)
        e = None
        for n in gmlek:
            e = Egyseg(Path(nev).stem, z.read(n), f"{nev} › {n}")
            egysegek.append(e)
            break
        if e is None:
            hibak.append(f"{nev}: a konténerben nincs GML.")
            e = Egyseg(Path(nev).stem, None, nev)
        for n in tagok:
            if n.endswith("/") or n.startswith("META-INF/"):
                continue
            hely = _biztonsagos_cel(cel_m, Path(n).name)
            if hely is None:
                continue
            b = z.read(n)
            hely.write_bytes(b)
            k = n.lower()
            if k.endswith(".pdf"):
                e.pdf.append(str(hely))
            elif k.endswith(".xml") and "foldkonyv" in k:
                e.foldkonyv.append(b)
            elif k == "data.json":
                try:
                    e.adat = json.loads(b.decode("utf-8-sig"))
                except ValueError:
                    pass
        return
    for n in tagok:
        if n.endswith("/"):
            continue
        k = n.lower()
        if k.endswith((".asice", ".zip")) and melyseg < _MAX_MELYSEG:
            try:
                with zipfile.ZipFile(io.BytesIO(z.read(n))) as bz:
                    _zipbol(bz, Path(n).name, cel, melyseg + 1, egysegek, hibak)
            except zipfile.BadZipFile:
                hibak.append(f"{n}: sérült vagy nem ZIP-alapú konténer.")
        elif k.endswith(".gml"):
            b = z.read(n)
            if EA_NS.search(b[:200000]):
                egysegek.append(Egyseg(Path(n).stem, b, f"{nev} › {n}"))
            hely = _biztonsagos_cel(cel, n)
            if hely is not None:
                hely.parent.mkdir(parents=True, exist_ok=True)
                hely.write_bytes(b)
        else:                                   # egyéb (pl. a megrendelő saját DXF-áttekintője): csak kibontás
            hely = _biztonsagos_cel(cel, n)
            if hely is not None:
                hely.parent.mkdir(parents=True, exist_ok=True)
                hely.write_bytes(z.read(n))


EA_NS = re.compile(rb"eing\.foldhivatal\.hu")


def beolvas(ut, kibontas=None):
    """Az adatszolgáltatás egységei. ut: .gml / .asice / .zip / mappa. kibontas: a kibontás helye (alapból a forrás
    mellett „<név>_kibontva”). Vissza: (egységek, kibontási mappa, figyelmeztetések)."""
    ut = Path(ut)
    hibak, egysegek = [], []
    if ut.is_dir():
        cel = Path(kibontas) if kibontas else ut
        for p in sorted(ut.rglob("*")):
            k = p.suffix.lower()
            if k == ".gml":
                b = p.read_bytes()
                if EA_NS.search(b[:200000]):
                    egysegek.append(Egyseg(p.stem, b, str(p)))
            elif k in (".asice", ".zip"):
                try:
                    with zipfile.ZipFile(p) as z:
                        _zipbol(z, p.name, cel / (p.stem + "_kibontva") if k == ".zip" else cel, 1, egysegek, hibak)
                except zipfile.BadZipFile:
                    hibak.append(f"{p.name}: sérült vagy nem ZIP-alapú.")
        return egysegek, cel, hibak
    k = ut.suffix.lower()
    if k == ".gml":
        return [Egyseg(ut.stem, ut.read_bytes(), str(ut))], ut.parent, hibak
    if k not in (".asice", ".zip"):
        raise ValueError("Ismeretlen állomány: GML, ASICE vagy ZIP adható meg (vagy egy mappa).")
    cel = Path(kibontas) if kibontas else ut.parent / (ut.stem + "_kibontva")
    cel.mkdir(parents=True, exist_ok=True)
    try:
        with zipfile.ZipFile(ut) as z:
            _zipbol(z, ut.name, cel, 0, egysegek, hibak)
    except zipfile.BadZipFile as e:
        raise ValueError(f"A(z) {ut.name} nem bontható ki (sérült vagy nem ZIP-alapú).") from e
    return egysegek, cel, hibak


def egyesit(egysegek):
    """A GML-ek egy állománnyá vonva. Az első a kiinduló; a többiből az új (más GEOBJ_ID-jű) objektumok kerülnek át.
    Az érintett objektumok listája (gmlGeobjIds) az összes egységé. Vissza: (Allomany, összesítés dict)."""
    gml = [e for e in egysegek if e.gml]
    if not gml:
        raise ValueError("Az adatszolgáltatásban nincs E-ING GML-állomány.")
    a = EA.Allomany.bajtokbol(gml[0].gml)
    kulcsok = {a.kulcs(o) for o in a.objektumok}
    gml_idk = {o.elem.get(EA.G + "id") for o in a.objektumok} - {None}
    erintett = list(a.erintett_geobj_ids)
    osszes, atvett, atnevezett = len(a.objektumok), 0, 0
    for e in gml[1:]:
        b = EA.Allomany.bajtokbol(e.gml)
        osszes += len(b.objektumok)
        for x in b.erintett_geobj_ids:
            if x not in erintett:
                erintett.append(x)
        for o in b.objektumok:
            k = b.kulcs(o)
            if k is not None and k in kulcsok:
                continue
            el = copy.deepcopy(o.elem)
            gid = el.get(EA.G + "id")
            if gid in gml_idk:                    # ütköző gml:id: egyedivé tesszük
                atnevezett += 1
                el.set(EA.G + "id", f"{gid}_{atnevezett}")
            gml_idk.add(el.get(EA.G + "id"))
            uj = EA.Objektum(a, el)
            minta = next((x for x in reversed(a.objektumok) if x.tipus == uj.tipus), None)
            a._hozzafuz(uj, minta)
            a.objektumok.append(uj)
            kulcsok.add(k)
            atvett += 1
    if len(gml) > 1:
        a.meta_beallit("gmlGeobjIds", " ".join(erintett))
        a.eredeti = {a.kulcs(o): o.pillanatkep() for o in a.objektumok if a.kulcs(o)}
        a.eredeti_obj = {a.kulcs(o): (o.tipus, dict(o.pillanatkep()[0]), o.geometria) for o in a.objektumok if a.kulcs(o)}
    return a, {"egysegek": len(gml), "objektum_osszesen": osszes, "objektum": len(a.objektumok),
               "atfedes": osszes - len(a.objektumok), "atnevezett_id": atnevezett}


# ------------------------------------------------------------------ földkönyv
def _szoveg(e, ut):
    x = e.find(ut)
    return (x.text or "").strip() if x is not None and x.text else ""


def foldkonyv(egysegek):
    """A földkönyvi XML-ek leíró adatai hrsz-enként (a saját és a szomszéd földrészletek):
    {(település, fekvés, hrsz): {telepules, fekves, hrsz, cim, terulet, muvelesi_agak, kivett, kozterulet, jogosultak}}.
    A jogosultaknál csak a név, a jog és a hányad kerül át (a további személyes adatok nem)."""
    from xml.etree import ElementTree as ET
    ki = {}
    for e in egysegek:
        for b in e.foldkonyv:
            try:
                gy = ET.fromstring(b)
            except ET.ParseError:
                continue
            for d in gy.iter("ingatlanDTO"):
                tel = _szoveg(d, "azonosito/telepules/value")
                fek = _szoveg(d, "azonosito/fekves")
                hrsz = _szoveg(d, "azonosito/hrsz")
                if not hrsz:
                    continue
                agak, kivett = [], []
                for al in d.findall("alapadatok/alreszletek"):
                    ag = _szoveg(al, "muvelesiAg/value")
                    ter = _szoveg(al, "terulet")
                    agak.append(f"{ag} {ter} m²".strip())
                    for kv in al.findall("kivettAlreszletek/kivettKod/value"):
                        if kv.text:
                            kivett.append(kv.text.strip())
                jog = []
                for t in d.findall("tullap2Bejegyzesek"):
                    j = t.find("jogosult")
                    if j is None:
                        continue
                    a = j.find("adat")
                    nev = ""
                    if a is not None:
                        nev = _szoveg(a, "teljesMegnevezes") or " ".join(
                            x for x in (_szoveg(a, "viseltCsaladnev"), _szoveg(a, "viseltUtonev1"),
                                        _szoveg(a, "viseltUtonev2")) if x)
                    kieg = _szoveg(t, "bejegyzesSzovegesTartalmaKiegeszitoadatok")
                    m = re.search(r"hányad:\s*([\d/]+)", kieg)
                    jog.append({"nev": nev, "jog": _szoveg(t, "jogKod/value"), "hanyad": m.group(1) if m else ""})
                ki[(tel, fek, hrsz)] = {
                    "telepules": tel, "fekves": {"BELTERULET": "belterület", "KULTERULET": "külterület",
                                                 "ZARTKERT": "zártkert"}.get(fek, fek.lower()),
                    "hrsz": hrsz, "cim": _szoveg(d, "cimek/teljesCim"), "terulet": _szoveg(d, "alapadatok/terulet"),
                    "muvelesi_agak": agak, "kivett": kivett,
                    "kozterulet": any("közterület" in k.lower() or k.lower() in ("út", "utca", "árok") for k in kivett),
                    "jogosultak": jog}
    return ki


def adatok_hrsz(fk, hrsz):
    """A földkönyvi adatok egy hrsz-hez (település/fekvés nélkül; ha több is van, az első)."""
    return next((v for (_, _, h), v in fk.items() if h == hrsz), None)
