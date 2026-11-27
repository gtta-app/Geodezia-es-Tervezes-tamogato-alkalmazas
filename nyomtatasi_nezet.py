# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Nyomtatási nézet: a rajz másolata, amelyben a tervezett nyomvonal színes és vastagabb, minden más fekete-fehér,
és jelmagyarázat készül.

- Nyomvonal-rétegek (minták): a réteg színe a megadott (vagy az eredeti, ha az nem fekete/fehér/szürke; különben a
  beépített sorból), vonalvastagsága a megadott (pl. 0,70 mm); az elemeik színe / vastagsága „rétegszerinti” lesz.
- Minden más réteg: fekete (ACI 7 – papíron fekete) vagy sötétszürke; az elemek egyedi színe (ACI, valós szín, a
  többsoros szövegek beágyazott színkódjai) törlődik; a tömör kitöltések világosszürkék, hogy ne takarjanak.
- A méretstílusok színei rétegszerintiek; a lapok nyomtatása vonalvastagsággal, stílustábla nélkül (színesben).
- Jelmagyarázat: blokk (papír-mm-ben) a nyomvonal-rétegek vonalmintájával, színével, feliratával és a rajtuk lévő
  jelekkel (blokk, darabszám); minden papírtérre a lap jobb alsó sarkába, papírtér nélkül a modelltérbe a rajz mellé.
A meglévő geometria nem változik, csak a megjelenése."""
import fnmatch, math, os, re
from pathlib import Path

os.environ.setdefault("EZDXF_DISABLE_C_EXT", "1")

VASTAGSAGOK = (13, 18, 25, 30, 35, 40, 50, 53, 60, 70, 80, 90, 100, 106, 120, 140, 158, 200, 211)   # 1/100 mm
PALETTA = (1, 5, 3, 30, 6, 4, 2, 210, 150, 40)              # piros, kék, zöld, narancs, lila, cián, sárga…
SEMLEGES = {7, 8, 9, 250, 251, 252, 253, 254, 255, 0, 256}   # fekete/fehér/szürke (nem „színes” nyomvonalnak)
RETEG_JM = "JELMAGYARAZAT"
BLOKK_JM = "JELMAGYARAZAT_NYOMTATAS"
MTEXT_SZIN = re.compile(r"\\[Cc]\d+;|\\c\d+;")
SZINNEVEK = {1: "piros", 2: "sárga", 3: "zöld", 4: "cián", 5: "kék", 6: "lila", 30: "narancs", 40: "narancssárga",
             150: "acélkék", 210: "bíbor"}


class Hiba(Exception):
    pass


def _illik(nev, mintak):
    n = (nev or "").lower()
    return any(fnmatch.fnmatchcase(n, m.strip().lower()) for m in mintak if m.strip())


def mintak(m):
    if isinstance(m, str):
        return [x.strip() for x in m.replace(",", ";").split(";") if x.strip()]
    return list(m or [])


def vastagsag(mm):
    """mm → a legközelebbi szabványos DXF-vonalvastagság (1/100 mm)."""
    v = int(round(float(mm) * 100))
    return min(VASTAGSAGOK, key=lambda x: abs(x - v))


def nyomvonal_retegek(doc, mnt):
    """A mintákra illő rétegek, amelyeken van rajzelem: [(név, eredeti ACI-szín, elemszám)]."""
    db = {}
    for e in doc.modelspace():
        db[e.dxf.layer] = db.get(e.dxf.layer, 0) + 1
    ki = []
    for nev, n in db.items():                       # a rétegtáblában nem szereplő (de használt) réteg is
        if _illik(nev, mnt):
            szin = abs(doc.layers.get(nev).color) if doc.layers.has_entry(nev) else 7
            ki.append((nev, szin, n))
    return sorted(ki, key=lambda t: t[0].lower())


def alap_szinek(retegek):
    """Rétegenként a nyomtatási szín: az eredeti, ha színes; különben a beépített sorból, ismétlés nélkül."""
    ki, foglalt, i = {}, set(), 0
    for nev, szin, _ in retegek:
        if szin not in SEMLEGES and szin not in foglalt:
            ki[nev] = szin
        else:
            while PALETTA[i % len(PALETTA)] in foglalt and i < 3 * len(PALETTA):
                i += 1
            ki[nev] = PALETTA[i % len(PALETTA)]
            i += 1
        foglalt.add(ki[nev])
    return ki


def _szinez_elem(e, nyomvonal, egyeb_szin, kitoltes_szin):
    """Egy elem megjelenése: egyedi szín törlése; nyomvonalnál rétegszerinti vastagság; kitöltés világosszürkén."""
    d = e.dxf
    if d.hasattr("true_color"):
        d.discard("true_color")
    if d.hasattr("color") and d.color != 0:                  # 0 = blokkszerinti: a beszúrás rétegét követi
        d.color = 256
    t = e.dxftype()
    if nyomvonal:
        if d.hasattr("lineweight") or t not in ("TEXT", "MTEXT", "INSERT"):
            try:
                d.lineweight = -1                            # rétegszerinti
            except Exception:
                pass
        return
    if t in ("HATCH", "SOLID", "TRACE", "MPOLYGON") and (t != "HATCH" or e.dxf.solid_fill):
        d.color = kitoltes_szin
    elif t == "MTEXT":
        try:
            e.text = MTEXT_SZIN.sub("", e.text)
        except Exception:
            pass
    elif t == "INSERT":
        for a in e.attribs:
            if a.dxf.hasattr("true_color"):
                a.dxf.discard("true_color")
            if a.dxf.color != 0:
                a.dxf.color = 256


def keszit(ut, ki, nyomvonal_mintak, szinek=None, feliratok=None, vastag_mm=0.70, egyeb="fekete",
           kitoltes_szurke=True, jelmagyarazat=True, cim="Jelmagyarázat", naplo=lambda s: None):
    """A nyomtatási nézet elkészítése. szinek: {réteg: ACI}; feliratok: {réteg: felirat a jelmagyarázatban}.
    Vissza: {'fajl', 'retegek': [(név, szín, felirat, elemszám)], 'jelek', 'elrendezesek', 'figyelmeztetesek'}."""
    import ezdxf
    import muszaki_leiras as ML
    import sablonok as SB
    doc = ML.megnyit(ut, naplo)
    mnt = mintak(nyomvonal_mintak)
    retegek = nyomvonal_retegek(doc, mnt)
    if not retegek:
        raise Hiba("A megadott nyomvonal-rétegeken (" + "; ".join(mnt) + ") nincs rajzelem.")
    nevek = {r[0] for r in retegek}
    szin = dict(alap_szinek(retegek))
    szin.update({k: int(v) for k, v in (szinek or {}).items() if k in nevek})
    felirat = {r[0]: (feliratok or {}).get(r[0]) or r[0] for r in retegek}
    lw = vastagsag(vastag_mm)
    egyeb_szin = 7 if egyeb == "fekete" else 250
    kitoltes_szin = 254 if kitoltes_szurke else egyeb_szin
    figy = []
    for n in nevek:                                  # a hiányzó rétegrekord létrehozása (szín, vastagság csak így hat)
        if not doc.layers.has_entry(n):
            doc.layers.add(n)
    # ---- rétegek
    for l in doc.layers:
        n = l.dxf.name
        if l.dxf.hasattr("true_color"):
            l.dxf.discard("true_color")
        ki_kapcsolt = l.is_off()
        if n in nevek:
            l.color = szin[n]
            l.dxf.lineweight = lw
        else:
            l.color = egyeb_szin
        if ki_kapcsolt:
            l.off()
    # ---- elemek: modelltér, papírterek, blokkdefiníciók (a blokkon belüli 0-s rétegű elem a beszúrás rétegét követi)
    for lay in doc.layouts:
        for e in lay:
            _szinez_elem(e, e.dxf.layer in nevek, egyeb_szin, kitoltes_szin)
    for b in doc.blocks:
        if b.name.lower().startswith(("*model_space", "*paper_space")):
            continue
        for e in b:
            _szinez_elem(e, e.dxf.layer in nevek, egyeb_szin, kitoltes_szin)
    for ds in doc.dimstyles:                                 # méretvonal, segédvonal, szöveg: rétegszerinti
        for a in ("dimclrd", "dimclre", "dimclrt"):
            try:
                ds.dxf.set(a, 0)
            except Exception:
                pass
    doc.header["$LWDISPLAY"] = 1
    # ---- jelek a nyomvonal-rétegeken (blokkok darabszámmal)
    jelek = {}
    for e in doc.modelspace().query("INSERT"):
        if e.dxf.layer in nevek:
            k = (e.dxf.layer, e.dxf.name)
            jelek[k] = jelek.get(k, 0) + 1
    # ---- jelmagyarázat
    elrendezesek = []
    if jelmagyarazat:
        if RETEG_JM not in doc.layers:
            doc.layers.add(RETEG_JM, color=egyeb_szin)
        w, h = _jm_blokk(doc, retegek, szin, felirat, lw, jelek, cim)
        papir = [l for l in doc.layouts if l.name != "Model" and _hasznalt(l)]
        for lay in papir:
            pw, ph = _papir(lay)
            if not pw:
                continue
            ref = lay.add_blockref(BLOKK_JM, (pw - 12 - w, 12), dxfattribs={"layer": RETEG_JM})
            elrendezesek.append(lay.name)
            _lap_nyomtatas(lay)
        if not elrendezesek:                                 # nincs papírtér: a modelltérbe, a rajz mellé
            from ezdxf import bbox
            kit = bbox.extents(doc.modelspace(), fast=True)
            if kit.has_data:
                sz = max(kit.size.x, kit.size.y)
                skala = max(sz * 0.18 / w, 0.05)
                doc.modelspace().add_blockref(BLOKK_JM, (kit.extmax.x + sz * 0.03, kit.extmin.y),
                                              dxfattribs={"layer": RETEG_JM, "xscale": skala, "yscale": skala})
                elrendezesek.append("Model")
                figy.append("A rajzban nincs papírtér: a jelmagyarázat a modelltérbe, a rajz mellé került.")
    SB.dxf_semleges(doc)
    Path(ki).parent.mkdir(parents=True, exist_ok=True)
    doc.saveas(ki)
    return {"fajl": str(ki), "retegek": [(n, szin[n], felirat[n], db) for n, _, db in retegek],
            "jelek": [(r, b, n) for (r, b), n in sorted(jelek.items())], "elrendezesek": elrendezesek,
            "figyelmeztetesek": figy, "vastagsag_mm": lw / 100}


def _hasznalt(lay):
    """Van-e tartalma a papírtérnek (a saját fő nézetablakán kívül) – az üres alap-papírtér kimarad."""
    try:
        return any(not (e.dxftype() == "VIEWPORT" and e.dxf.get("id", 0) == 1) for e in lay)
    except Exception:
        return False


def _papir(lay):
    try:
        w, h = float(lay.dxf.paper_width or 0), float(lay.dxf.paper_height or 0)
        if lay.dxf.get("plot_rotation", 0) in (1, 3):
            w, h = h, w
        if w > 10 and h > 10:
            return w, h
    except Exception:
        pass
    try:
        lmin, lmax = lay.dxf.limmin, lay.dxf.limmax
        w, h = lmax[0] - lmin[0], lmax[1] - lmin[1]
        return (w, h) if w > 10 and h > 10 else (0, 0)
    except Exception:
        return 0, 0


def _lap_nyomtatas(lay):
    """A lap nyomtatása vonalvastagsággal, stílustábla (fekete-fehérre fordító tábla) nélkül – a színek maradnak."""
    try:
        f = int(lay.dxf.get("plot_layout_flags", 0) or 0)
        f |= 128                                             # vonalvastagságok nyomtatása
        f &= ~32                                             # stílustábla szerinti nyomtatás ki
        lay.dxf.plot_layout_flags = f
        lay.dxf.current_style_sheet = ""
    except Exception:
        pass


def _jm_blokk(doc, retegek, szin, felirat, lw, jelek, cim):
    """A jelmagyarázat blokk (egység: mm a papíron). Vissza: (szélesség, magasság)."""
    if BLOKK_JM in doc.blocks:
        doc.blocks.delete_block(BLOKK_JM, safe=False)
    b = doc.blocks.new(BLOKK_JM)
    sor, th, minta = 6.0, 2.5, 14.0
    tetelek = [("vonal", n) for n, _, _ in retegek] + [("jel", k) for k in sorted(jelek)]
    szoveg_w = max([len(cim) * 2.2] + [len(felirat[n]) * 1.6 for n, _, _ in retegek] +
                   [len(f"{bl} ({jelek[(r, bl)]} db)") * 1.6 for r, bl in jelek]) + 4
    w = minta + 6 + szoveg_w + 4
    h = 9 + sor * len(tetelek) + 3
    keret = dict(layer="0", color=0, lineweight=35)
    b.add_lwpolyline([(0, 0), (w, 0), (w, h), (0, h)], close=True, dxfattribs=keret)
    b.add_line((0, h - 8), (w, h - 8), dxfattribs=dict(keret, lineweight=18))
    b.add_text(cim, height=3.2, dxfattribs={"layer": "0", "color": 0, "insert": (3, h - 5.8)})
    y = h - 8 - sor / 2 - 1
    for fajta, k in tetelek:
        if fajta == "vonal":
            b.add_line((3, y), (3 + minta, y), dxfattribs={"layer": "0", "color": szin[k], "lineweight": lw})
            b.add_text(felirat[k], height=th, dxfattribs={"layer": "0", "color": 0, "insert": (3 + minta + 3, y - th / 2)})
        else:
            reteg, blokk = k
            ref_db = jelek[k]
            jel = _jel_minta(doc, blokk, 4.0)
            if jel is not None:
                b.add_blockref(blokk, (3 + minta / 2, y), dxfattribs={"layer": "0", "color": szin[reteg],
                                                                    "xscale": jel, "yscale": jel})
            else:
                b.add_circle((3 + minta / 2, y), 1.5, dxfattribs={"layer": "0", "color": szin[reteg]})
            b.add_text(f"{blokk} ({ref_db} db)", height=th,
                       dxfattribs={"layer": "0", "color": 0, "insert": (3 + minta + 3, y - th / 2)})
        y -= sor
    return w, h


def _jel_minta(doc, blokk, meret_mm):
    """A blokk mintájának méretaránya a jelmagyarázatban (a blokk kiterjedése → kb. meret_mm)."""
    try:
        from ezdxf import bbox
        kit = bbox.extents(doc.blocks.get(blokk), fast=True)
        if not kit.has_data:
            return None
        n = max(kit.size.x, kit.size.y)
        return meret_mm / n if n > 1e-9 else None
    except Exception:
        return None
