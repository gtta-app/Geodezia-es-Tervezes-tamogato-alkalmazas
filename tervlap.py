# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Szelvényezett tervlapok (papírterek) a nyomvonal mentén.

- Nyomvonal: a megadott rétegek vonalai egy láncba fűzve; a szelvényezés a lánc elejétől méterben (0+000).
- Mód: „teljes” – a teljes nyomvonal lapokra bontva; „kozut” – csak a közutat érintő szakaszok (a közút rétegeinek
  vonalaitól / felületeitől a megadott távolságon belül futó részek, ráhagyással), a többi rész nem kap lapot.
- Lapkiosztás: a lap rajzmezője (papírméret, méretarány) adja a modelltérbeli keret méretét; a keretek a nyomvonal
  mentén egymás után, átfedéssel; kérésre a nyomvonal irányába forgatva (a nézet elforgatásával).
- Kimenet: a rajz másolata – a modelltérben a lapkeretek (TERVLAP_KERET, lapszámmal) és a szelvényjelek (SZELVENY),
  minden laphoz egy papírtér (L01, L02 …) nézetablakkal, lapszámmal, szelvénytartománnyal, méretaránnyal, északjellel.
A meglévő rajzelemekhez nem nyúl; a lapok elrendezése a felhasználó saját rajzsablonjával utólag finomítható."""
import fnmatch, math, os
from pathlib import Path

os.environ.setdefault("EZDXF_DISABLE_C_EXT", "1")

PAPIR = {"A4 fekvő": (297.0, 210.0), "A3 fekvő": (420.0, 297.0), "A2 fekvő": (594.0, 420.0),
         "A1 fekvő": (841.0, 594.0)}
MERETARANYOK = (200, 250, 500, 1000, 2000, 2500, 5000, 10000)
RETEG_KERET, RETEG_SZELVENY, RETEG_KOZUT = "TERVLAP_KERET", "SZELVENY", "TERVLAP_KOZUT_SZAKASZ"


class Hiba(Exception):
    pass


def _illik(nev, mintak):
    n = (nev or "").lower()
    return any(fnmatch.fnmatchcase(n, m.strip().lower()) for m in mintak if m.strip())


def _mintak(m):
    if isinstance(m, str):
        return [x.strip() for x in m.replace(",", ";").split(";") if x.strip()]
    return list(m or [])


def _geometriak(doc, mintak):
    from ezdxf import path as P
    ki = []
    for e in doc.modelspace():
        if e.dxftype() not in ("LINE", "LWPOLYLINE", "POLYLINE", "ARC", "SPLINE") or not _illik(e.dxf.layer, mintak):
            continue
        try:
            pts = [(v.x, v.y) for v in P.make_path(e).flattening(0.05)]
        except Exception:
            continue
        if len(pts) >= 2:
            ki.append(pts)
    return ki


def nyomvonal_reszek(vonalak, tures=0.05):
    """A nyomvonal összefüggő részei (a tűrésen belüli hézagok összefűzve), a leghosszabbal kezdve, utána a
    legközelebbi végpontú részek sorrendjében. Minden rész saját szelvényezést kap."""
    from shapely.geometry import LineString, MultiLineString
    from shapely.ops import linemerge, snap, unary_union
    if not vonalak:
        raise Hiba("A megadott nyomvonal-rétegeken nincs vonal.")
    gy = unary_union([LineString(v) for v in vonalak])
    gy = snap(gy, gy, tures)
    m = gy if gy.geom_type == "LineString" else linemerge(gy)
    reszek = sorted(m.geoms, key=lambda g: -g.length) if isinstance(m, MultiLineString) else [m]
    reszek = [r for r in reszek if r.length > tures]
    if len(reszek) <= 1:
        return reszek
    rend = [reszek[0]]
    marad = list(reszek[1:])
    while marad:
        veg = rend[-1].coords[-1]
        leg = min(marad, key=lambda g: min(math.dist(veg, g.coords[0]), math.dist(veg, g.coords[-1])))
        marad.remove(leg)
        if math.dist(veg, leg.coords[-1]) < math.dist(veg, leg.coords[0]):
            leg = LineString(list(leg.coords)[::-1])
        rend.append(leg)
    return rend


def nyomvonal_lanc(vonalak, tures=0.05):
    """A nyomvonal vonalai egy láncba (a leghosszabb összefüggő rész); a hézagokat (tűrésen belül) összefűzi."""
    from shapely.geometry import LineString, MultiLineString
    from shapely.ops import linemerge, snap, unary_union
    if not vonalak:
        raise Hiba("A megadott nyomvonal-rétegeken nincs vonal.")
    gy = unary_union([LineString(v) for v in vonalak])
    gy = snap(gy, gy, tures)
    m = gy if gy.geom_type == "LineString" else linemerge(gy)
    if isinstance(m, MultiLineString):
        reszek = sorted(m.geoms, key=lambda g: -g.length)
        # a részek láncolása a legközelebbi végpontok szerint (a hézag egyenessel)
        lanc = list(reszek[0].coords)
        marad = list(reszek[1:])
        while marad:
            veg = lanc[-1]
            leg = min(marad, key=lambda g: min(math.dist(veg, g.coords[0]), math.dist(veg, g.coords[-1])))
            marad.remove(leg)
            c = list(leg.coords)
            if math.dist(veg, c[-1]) < math.dist(veg, c[0]):
                c.reverse()
            lanc += c
        return LineString(lanc), len(reszek)
    return m, 1


def kozut_szakaszok(lanc, kozut, tav=10.0, raahagyas=20.0):
    """A nyomvonal közutat érintő szakaszai szelvénytartományként: [(tól, ig)], összevonva."""
    from shapely.geometry import LineString, Polygon
    from shapely.ops import unary_union
    if not kozut:
        return []
    geom = []
    for v in kozut:
        if len(v) >= 4 and math.dist(v[0], v[-1]) < 0.01:
            try:
                geom.append(Polygon(v).buffer(tav))
                continue
            except ValueError:
                pass
        geom.append(LineString(v).buffer(tav))
    sav = unary_union(geom)
    metszet = lanc.intersection(sav)
    reszek = [metszet] if metszet.geom_type == "LineString" else list(getattr(metszet, "geoms", []))
    tart = []
    for r in reszek:
        if r.is_empty or r.length <= 0:
            continue
        s = [lanc.project(__import__("shapely").geometry.Point(c)) for c in r.coords]
        tart.append((max(0.0, min(s) - raahagyas), min(lanc.length, max(s) + raahagyas)))
    tart.sort()
    ossz = []
    for a, b in tart:
        if ossz and a <= ossz[-1][1]:
            ossz[-1] = (ossz[-1][0], max(ossz[-1][1], b))
        else:
            ossz.append((a, b))
    return ossz


def szelveny(s):
    """Szelvényszám: 1234.5 → '1+234'."""
    s = max(0.0, s)
    return f"{int(s // 1000)}+{int(round(s % 1000)) % 1000:03d}" if round(s % 1000) < 1000 else f"{int(s // 1000) + 1}+000"


def kiosztas(lanc, tartomanyok, keret_w, keret_h, atfedes=10.0, forgat=True):
    """Lapkeretek a szelvénytartományokra: [{'tol','ig','kozep':(x,y),'szog':fok,'w','h'}]."""
    from shapely.geometry import LineString, Point
    lep = max(keret_w - atfedes, keret_w * 0.25)
    lapok = []
    for a, b in tartomanyok:
        s = a
        while True:
            t = min(s + lep, b)
            hossz = max(t - s, 1e-6)
            k = [lanc.interpolate(s + hossz * i / 20) for i in range(21)]
            p0, p1 = lanc.interpolate(s), lanc.interpolate(t)
            szog = math.degrees(math.atan2(p1.y - p0.y, p1.x - p0.x)) if forgat and p0.distance(p1) > 0.01 else 0.0
            if forgat and abs(szog) > 90:                   # a felirat ne álljon fejjel lefelé
                szog -= 180 * (1 if szog > 0 else -1)
            # a keret közepe a szakasz pontjainak befoglaló közepe (a forgatott tengelyek szerint)
            c, si = math.cos(math.radians(szog)), math.sin(math.radians(szog))
            u = [q.x * c + q.y * si for q in k]
            v = [-q.x * si + q.y * c for q in k]
            uc, vc = (min(u) + max(u)) / 2, (min(v) + max(v)) / 2
            lapok.append({"tol": s, "ig": t, "kozep": (uc * c - vc * si, uc * si + vc * c), "szog": szog,
                          "w": keret_w, "h": keret_h, "kilog": (max(v) - min(v)) > keret_h})
            if t >= b - 1e-6:
                break
            s = t
    return lapok


def keret_sarkok(lap):
    c, si = math.cos(math.radians(lap["szog"])), math.sin(math.radians(lap["szog"]))
    cx, cy = lap["kozep"]
    w, h = lap["w"] / 2, lap["h"] / 2
    return [(cx + x * c - y * si, cy + x * si + y * c) for x, y in ((-w, -h), (w, -h), (w, h), (-w, h))]


def keszit(ut, ki, nyomvonal_retegek, kozut_retegek=(), mod="teljes", papir="A3 fekvő", meretarany=500,
           atfedes=10.0, kozut_tav=10.0, raahagyas=20.0, szelveny_koz=100.0, forgat=True, projekt="",
           naplo=lambda s: None):
    """A tervlapok elkészítése. Vissza: {'lapok', 'szakaszok', 'nyomvonal_hossz', 'reszek', 'figyelmeztetesek', 'fajl'}."""
    import ezdxf
    import muszaki_leiras as ML
    import sablonok as SB
    doc = ML.megnyit(ut, naplo)
    ny = _geometriak(doc, _mintak(nyomvonal_retegek))
    reszek = nyomvonal_reszek(ny)
    if not reszek:
        raise Hiba("A megadott nyomvonal-rétegeken nincs vonal.")
    figy = []
    tobb = len(reszek) > 1
    if tobb:
        figy.append(f"A nyomvonal {len(reszek)} különálló részből áll; mindegyik saját szelvényezést kap "
                    "(„2. rész 0+000” …), a részek közötti hézag nem számít bele.")
    kozut = _geometriak(doc, _mintak(kozut_retegek)) if mod == "kozut" else []
    if mod == "kozut" and not kozut:
        raise Hiba("A megadott közút-rétegeken nincs vonal vagy felület.")
    pw, ph = PAPIR.get(papir, PAPIR["A3 fekvő"])
    margo, felirat = 10.0, 28.0
    vw, vh = pw - 2 * margo, ph - 2 * margo - felirat           # a nézetablak mérete a papíron (mm)
    kw, kh = vw * meretarany / 1000.0, vh * meretarany / 1000.0
    lapok, tart_mind = [], []
    for ri, lanc in enumerate(reszek, 1):
        tart = kozut_szakaszok(lanc, kozut, kozut_tav, raahagyas) if mod == "kozut" else [(0.0, lanc.length)]
        for lap in kiosztas(lanc, tart, kw, kh, atfedes, forgat):
            lap["resz"] = ri
            lapok.append(lap)
        tart_mind += [(ri, a, b, lanc) for a, b in tart]
    if mod == "kozut" and not tart_mind:
        raise Hiba("A nyomvonal a megadott közút-rétegeket nem érinti (a megadott távolságon belül).")
    elotag = (lambda ri: f"{ri}. rész " if tobb else "")
    if any(l["kilog"] for l in lapok):
        figy.append("Van olyan lap, ahol a nyomvonal kanyarulata kilóg a keretből – válasszon kisebb méretarányszámot "
                    "vagy nagyobb papírt, vagy kapcsolja ki a forgatást.")
    for r in (RETEG_KERET, RETEG_SZELVENY, RETEG_KOZUT):
        if r not in doc.layers:
            doc.layers.add(r, color={RETEG_KERET: 6, RETEG_SZELVENY: 1, RETEG_KOZUT: 30}[r])
    msp = doc.modelspace()
    th = max(0.6, 2.0 * meretarany / 1000.0)
    # szelvényjelek (részenként 0+000-tól; a vég is kap jelet)
    for ri, lanc in enumerate(reszek, 1):
        jelek = [i * szelveny_koz for i in range(int(lanc.length // szelveny_koz) + 1)] if szelveny_koz > 0 else [0.0]
        if lanc.length - jelek[-1] > 1.0:
            jelek.append(lanc.length)
        for s in jelek:
            p = lanc.interpolate(s)
            q = lanc.interpolate(min(lanc.length, s + 0.5)) if s < lanc.length - 0.5 else lanc.interpolate(s - 0.5)
            a = math.atan2(q.y - p.y, q.x - p.x) + (math.pi if s >= lanc.length - 0.5 else 0)
            nx, ny_ = -math.sin(a), math.cos(a)
            msp.add_line((p.x - nx * th, p.y - ny_ * th), (p.x + nx * th, p.y + ny_ * th), dxfattribs={"layer": RETEG_SZELVENY})
            msp.add_text(elotag(ri) + szelveny(s), height=th, rotation=math.degrees(a),
                         dxfattribs={"layer": RETEG_SZELVENY, "insert": (p.x + nx * th * 1.4, p.y + ny_ * th * 1.4)})
    for ri, a, b, lanc in (tart_mind if mod == "kozut" else []):
        from shapely.ops import substring
        sz = substring(lanc, a, b)
        msp.add_lwpolyline(list(sz.coords), dxfattribs={"layer": RETEG_KOZUT, "const_width": th * 0.6})
    eredmeny = []
    for i, lap in enumerate(lapok, 1):
        nev = f"L{i:02d}"
        sarok = keret_sarkok(lap)
        msp.add_lwpolyline(sarok, close=True, dxfattribs={"layer": RETEG_KERET})
        msp.add_text(nev, height=th * 2, rotation=lap["szog"],
                     dxfattribs={"layer": RETEG_KERET, "insert": (sarok[3][0] + th, sarok[3][1] - th * 2.5)})
        if nev in doc.layouts:
            doc.layouts.delete(nev)
        lay = doc.layouts.new(nev)
        lay.page_setup(size=(pw, ph), margins=(0, 0, 0, 0), units="mm")
        cx, cy = lap["kozep"]
        tw = -lap["szog"]
        c, si = math.cos(math.radians(tw)), math.sin(math.radians(tw))
        dcs = (cx * c - cy * si, cx * si + cy * c)               # a nézet közepe a nézet (forgatott) rendszerében
        vp = lay.add_viewport(center=(margo + vw / 2, margo + felirat + vh / 2), size=(vw, vh),
                              view_center_point=dcs, view_height=kh)
        vp.dxf.view_twist_angle = tw % 360
        vp.dxf.layer = "TERVLAP_NEZET"
        lay.add_lwpolyline([(margo, margo), (pw - margo, margo), (pw - margo, ph - margo), (margo, ph - margo)],
                           close=True, dxfattribs={"layer": RETEG_KERET})
        lay.add_line((margo, margo + felirat), (pw - margo, margo + felirat), dxfattribs={"layer": RETEG_KERET})
        sor = [(projekt or Path(ut).stem, 4.0),
               (f"Szelvény: {elotag(lap['resz'])}{szelveny(lap['tol'])} – {szelveny(lap['ig'])}", 3.0),
               (f"M = 1:{meretarany}   ·   {nev} / {len(lapok)}. lap", 3.0)]
        y = margo + felirat - 7
        for t, h in sor:
            lay.add_text(t, height=h, dxfattribs={"layer": RETEG_KERET, "insert": (margo + 4, y)})
            y -= h + 3
        # északjel (a nézet forgatásával együtt)
        ex, ey = pw - margo - 14, margo + felirat / 2
        e_szog = math.radians(90 + tw)
        hx, hy = math.cos(e_szog) * 8, math.sin(e_szog) * 8
        lay.add_line((ex - hx, ey - hy), (ex + hx, ey + hy), dxfattribs={"layer": RETEG_KERET})
        lay.add_text("É", height=3.5, dxfattribs={"layer": RETEG_KERET, "insert": (ex + hx * 1.3 - 1.2, ey + hy * 1.3 - 1.7)})
        eredmeny.append({"nev": nev, "resz": lap["resz"], "tol": round(lap["tol"], 2), "ig": round(lap["ig"], 2),
                         "szog": round(lap["szog"], 2),
                         "kozep": lap["kozep"], "kilog": lap["kilog"]})
    if "TERVLAP_NEZET" not in doc.layers:
        doc.layers.add("TERVLAP_NEZET", color=8)
    SB.dxf_semleges(doc)
    Path(ki).parent.mkdir(parents=True, exist_ok=True)
    doc.saveas(ki)
    return {"lapok": eredmeny, "szakaszok": [(round(a, 2), round(b, 2)) for _, a, b, _ in tart_mind],
            "szakaszok_reszenkent": [(ri, round(a, 2), round(b, 2)) for ri, a, b, _ in tart_mind],
            "nyomvonal_hossz": sum(r.length for r in reszek), "reszek": len(reszek), "figyelmeztetesek": figy,
            "fajl": str(ki)}
