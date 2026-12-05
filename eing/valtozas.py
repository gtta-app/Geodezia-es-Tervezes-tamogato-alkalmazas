# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Változástípusok szerkesztése az E-ING „GML szerkesztési szabályok – szakmai útmutató” (2026.09.23.) szerint.

Minden művelet:
- a földrészletek, alrészletek, minőségi osztályok, építmények állapotát (új / módosított / törölt) és a kapcsolati
  azonosítókat (GEOBJ_ID, FRSZ_ID, ALR_ID) a választott változástípus profilja szerint állítja be;
- az alrészleteket és minőségi osztályokat a régiek és az új földrészletek metszetéből újraképezi (0,5 m² alatti
  darab a legnagyobb szomszédjához kerül), a területeket egész m²-re kerekíti úgy, hogy az összegek egyezzenek;
- az épületeket a befogadó földrészlethez rendeli és földrészletenként 1-től újraszámozza (SORSZAM, „1.ép”);
- a felületek töréspontjaiba, ahol nincs, új részletpontot tesz (következő szabad pontszám);
- a felületeket óramutató járása szerint írja.
Egy futtatásban egy telekalakítási változástípus kezelhető (útmutató 1. pont) – ezt a hívó felület biztosítja.
"""
import math, re
import string
from shapely.geometry import Point

from . import geom as GE
from . import kodok as K

TIPUSOK = {
    "felosztas": "Telekfelosztás",
    "egyesites": "Telekegyesítés",
    "hatarrendezes": "Telekhatár-rendezés",
    "ujraosztas": "Telekcsoport-újraosztás",
    "kisajatitas": "Kisajátítás (telekfelosztás-jellegű)",
    "osztatlan": "Osztatlan közös tulajdon megszüntetése (telekfelosztás-jellegű)",
    "kituzes148": "Fttv. 14. § (8) szerinti kitűzés (határrendezés-jellegű)",
    "epulet": "Épület felvétele / módosítása / törlése",
    "muvelesi_ag": "Művelési ág, minőségi osztály változása",
}
# a típusválasztóban nem szereplő, saját parancsú változások neve (üzenetekhez)
TIPUS_NEV = dict(TIPUSOK, vezetekjog="Vezetékjog (szolgalmi jog területe)")


class Szerkeszto:
    def __init__(self, allomany, pont_obj_fels=None, pont_jelkulcs=None, pont_kod=None, naplo=None):
        self.a = allomany
        minta = next(iter(allomany.tipusu("RESZLETPONTOK")), None)
        self.pont_obj_fels = pont_obj_fels or (minta.get("OBJ_FELS") if minta else "AC07")
        self.pont_jelkulcs = pont_jelkulcs or (minta.get("JELKULCS") if minta else None)
        self.pont_kod = pont_kod if pont_kod is not None else (minta.get("PONTKOD") if minta else None)
        self.naplo = naplo if naplo is not None else []
        self.valtozastipus = None
        # jogi terület: "raosztas" – az eltérés a kiinduló összegre ráosztva (az új területek összege = a régiek
        # összege); "gyujto" – minden földrészlet a saját műszaki területét kapja, az eltérés a községi gyűjtőbe kerül
        self.terulet_mod = "raosztas"
        self.terulet_tabla = []           # területszámítás: hrsz, műszaki, előzetes (E), javítás (J), végleges (V)
        self.kod_szabaly = None           # {szerep: (OBJ_FELS, PONTKOD)} – ha meg van adva, az új pontok így kódolódnak

    def _jogi_teruletek(self, hrszek, muszaki, regi_ossz):
        """Egész m²-es jogi területek a műszaki (számított) területekből a terulet_mod szerint; a sorokat a
        területszámítási táblába is felveszi. A ráosztás csak akkor jár, ha az eltérés kicsi (< 1 m² / földrészlet)."""
        elozetes = [GE.jogi_terulet(m) for m in muszaki]
        kozel = regi_ossz and abs(sum(muszaki) - regi_ossz) < len(muszaki)
        if self.terulet_mod == "raosztas" and kozel:
            vegleges = _kerekit_osszegre(muszaki, regi_ossz)
        else:
            vegleges = list(elozetes)
        for h, m, e, v in zip(hrszek, muszaki, elozetes, vegleges):
            self.terulet_tabla.append({"hrsz": h, "muszaki": round(m, 2), "E": e, "J": v - e, "V": v})
        if self.terulet_mod == "gyujto" and kozel and regi_ossz - sum(vegleges):
            d = regi_ossz - sum(vegleges)
            self.terulet_tabla.append({"hrsz": "községi gyűjtő", "muszaki": None, "E": 0, "J": d, "V": d})
            self._log(f"területi eltérés a községi gyűjtőbe: {d:+d} m²")
        return vegleges

    def _log(self, s):
        self.naplo.append(s)

    def _tipus_rogzit(self, t):
        if self.valtozastipus and self.valtozastipus != t and t in ("felosztas", "egyesites", "hatarrendezes",
                                                                   "ujraosztas", "kisajatitas", "osztatlan", "kituzes148"):
            raise ValueError(f"Egy változási állományban egy telekalakítási típus kezelhető "
                             f"(már: {TIPUS_NEV.get(self.valtozastipus, self.valtozastipus)}). Megoldás: mentsd el ezt a változást, "
                             "a másikat külön változási állományban készítsd el (az adatszolgáltatás újbóli megnyitásával).")
        if t in ("felosztas", "egyesites", "hatarrendezes", "ujraosztas", "kisajatitas", "osztatlan", "kituzes148"):
            self.valtozastipus = t

    # ================================================================ telekalakítások
    def felosztas(self, frsz, vonalak, uj_hrszek=None, tipus="felosztas"):
        """Egy földrészlet felosztása vágóvonal(ak)kal. Vissza: az új földrészletek."""
        self._tipus_rogzit(tipus)
        p = GE.poligon(frsz.geometria)
        darabok = [p]
        for v in vonalak:
            uj = []
            for d in darabok:
                uj += GE.kettevag(d, v) if d.intersects(GE.LineString(v)) else [d]
            darabok = uj
        if len(darabok) < 2:
            raise ValueError("A vágóvonal nem osztja ketté a földrészletet (a vonal végei lógjanak túl a határon).")
        darabok = _rendez(darabok)
        if uj_hrszek and len(uj_hrszek) != len(darabok):
            raise ValueError(f"{len(darabok)} új földrészlet keletkezik, de {len(uj_hrszek)} helyrajzi szám van megadva.")
        nevek = uj_hrszek or _alatoreses(frsz.get("HRSZ"), len(darabok), self._foglalt_hrsz())
        if not uj_hrszek:
            self._log(f"FIGYELEM: az új helyrajzi számok ({', '.join(nevek)}) automatikus javaslatok – egyeztesd az "
                      "adatszolgáltatásban / a hatóságtól kapott hrsz-kiosztással (szükség esetén írd át).")
        return self._csere([frsz], list(zip(nevek, darabok)), megmarado=None)

    def ujraosztas(self, frszek, vonalak, uj_hrszek):
        """Telekcsoport-újraosztás: a földrészletek összevonása, majd felosztása; minden kiinduló megszűnik."""
        self._tipus_rogzit("ujraosztas")
        egy = GE.egyesit([GE.poligon(f.geometria) for f in frszek])
        darabok = [egy]
        for v in vonalak:
            uj = []
            for d in darabok:
                uj += GE.kettevag(d, v) if d.intersects(GE.LineString(v)) else [d]
            darabok = uj
        darabok = _rendez(darabok)
        if len(uj_hrszek) != len(darabok):
            raise ValueError(f"{len(darabok)} új földrészlet keletkezett, de {len(uj_hrszek)} helyrajzi szám van megadva.")
        return self._csere(frszek, list(zip(uj_hrszek, darabok)), megmarado=None)

    def egyesites(self, megmarado, tobbiek):
        """Telekegyesítés: a megmaradó földrészlet módosul (GEOBJ_ID marad), a többi megszűnik."""
        self._tipus_rogzit("egyesites")
        egy = GE.egyesit([GE.poligon(f.geometria) for f in [megmarado] + list(tobbiek)])
        if egy.geom_type != "Polygon":
            raise ValueError("Az egyesítendő földrészletek nem alkotnak egybefüggő területet.")
        return self._csere([megmarado] + list(tobbiek), [(megmarado.get("HRSZ"), egy)], megmarado=megmarado)

    def hatarrendezes(self, frszek, vonalak, tipus="hatarrendezes"):
        """Telekhatár-rendezés: az érintett földrészletek együttes területét az új határvonal(ak) osztják fel;
        minden földrészlet módosított (GEOBJ_ID marad), a darabot a legnagyobb átfedés alapján kapja."""
        self._tipus_rogzit(tipus)
        regi = {id(f): GE.poligon(f.geometria) for f in frszek}
        egy = GE.egyesit(list(regi.values()))
        darabok = [egy]
        for v in vonalak:
            uj = []
            for d in darabok:
                uj += GE.kettevag(d, v) if d.intersects(GE.LineString(v)) else [d]
            darabok = uj
        # minden darab ahhoz a földrészlethez kerül, amelyikkel legjobban átfed
        hozza = {id(f): [] for f in frszek}
        for d in darabok:
            f = max(frszek, key=lambda f: GE.atfedes(regi[id(f)], d))
            hozza[id(f)].append(d)
        if any(not v for v in hozza.values()):
            raise ValueError("A határrendezés után valamelyik földrészletnek nem maradt területe.")
        uj = {id(f): GE.egyesit(hozza[id(f)]) for f in frszek}
        return self._modosit_tobb(frszek, uj)

    def hatar_athelyez(self, frszek, uj_geometriak):
        """Telekhatár-rendezés közvetlenül megadott új földrészlet-geometriákkal ({hrsz: gyűrűk})."""
        self._tipus_rogzit("hatarrendezes")
        uj = {id(f): GE.poligon(uj_geometriak[f.get("HRSZ")]) for f in frszek}
        return self._modosit_tobb(frszek, uj)

    # ---------------------------------------------------------------- közös mag
    def _muv(self, x, frszek):
        """Az alrészlet / minőségi osztály művelési ága; a migrációs „nem ismert” kódot a földrészlet ágával pótolja."""
        m = x.szam("MUVEL_AG")
        if m == K.NEM_ISMERT_MUVAG:
            f = next((f for f in frszek if f.teljes_hrsz == x.teljes_hrsz), None)
            if f is not None and f.szam("MUVEL_AG") in K.muvelesi_agak() and f.szam("MUVEL_AG") != K.NEM_ISMERT_MUVAG:
                self._log(f"{x.get('HRSZ')}: a „nem ismert” művelési ág helyett a földrészleté "
                          f"({K.muvelesi_agak()[f.szam('MUVEL_AG')]}) – ellenőrizd!")
                return f.szam("MUVEL_AG")
        return m
    def _foglalt_hrsz(self):
        return {f.get("HRSZ") for f in self.a.tipusu("FOLDRESZLETEK")}

    def _csere(self, regiek, ujak, megmarado):
        """régi földrészletek → új (hrsz, felület) párok. megmarado: telekegyesítésnél a módosuló földrészlet."""
        a = self.a
        regi_alr = [x for f in regiek for x in a.hozzatartozok(f, "ALRESZLETEK")]
        regi_mo = [x for f in regiek for x in a.hozzatartozok(f, "TERMOFOLD_MINOSEGI_OSZTALYOK")]
        # „teljesen kivett” (alrészlet nélkül) csak bel- és zártkerti földrészlet lehet (szabványleírás 5. fejezet)
        egesz_kivett = all(f.szam("MUVEL_AG") == K.KIVETT and f.szam("FEKVES") in (K.FEKVES_BEL, K.FEKVES_ZART)
                           for f in regiek)
        regi_poli = [(f, GE.poligon(f.geometria)) for f in regiek]
        alr_adat = [(self._muv(x, regiek), GE.poligon(x.geometria), x.get("ALATORES") or "") for x in regi_alr]
        mo_adat = [(self._muv(x, regiek), x.szam("MIN_OSZT"), GE.poligon(x.geometria)) for x in regi_mo]
        kozos = {k: regiek[0].get(k) for k in ("TELEPULES_ID", "FEKVES")}
        fokod = regiek[0].get("OBJ_FELS")
        epuletek = [x for f in regiek for x in a.hozzatartozok(f, "EPULETEK")]
        cimek = [x for f in regiek for x in a.hozzatartozok(f, "CIMKOORDINATA")]
        feliratok = [x for f in regiek for x in a.hozzatartozok(f, "FELIRATOK")]
        for x in regi_alr + regi_mo:
            a.torol(x)
        uj_fr = []
        # területek egész m²-re, az összeg a kiinduló földrészletek összege (ha a teljes terület nem változik)
        regi_ossz = sum(f.szam("JOGI_TERULET") or 0 for f in regiek)
        teruletek = dict(zip([h for h, _ in ujak], self._jogi_teruletek([h for h, _ in ujak], [p.area for _, p in ujak],
                                                                         regi_ossz)))
        for hrsz, p in ujak:
            gy = GE.gyuruk(p)
            if megmarado is not None and hrsz == megmarado.get("HRSZ"):
                f = megmarado
                f.set_geometria(gy)
                f.set("JOGI_TERULET", teruletek[hrsz])
                self._log(f"{hrsz} földrészlet módosítva (GEOBJ_ID megmarad), {f.get('JOGI_TERULET')} m²")
            else:
                minta = regiek[0]
                f = a.uj("FOLDRESZLETEK", dict(kozos, OBJ_FELS=minta.get("OBJ_FELS") or fokod, HRSZ=hrsz,
                                                 FELIRAT=felirat_elotag(minta) + hrsz,
                                                 MUVEL_AG=K.KIVETT if egesz_kivett and minta.get("MUVEL_AG") else None,
                                                 JOGI_TERULET=teruletek[hrsz]), gy, minta=minta)
                self._log(f"{hrsz} új földrészlet, {f.get('JOGI_TERULET')} m²")
            uj_fr.append((f, p))
        for f, _ in regi_poli:
            if f is not megmarado and f in a.objektumok:
                self._log(f"{f.get('HRSZ')} földrészlet megszűnik")
                a.torol(f)
        for x in feliratok:                       # a megszűnő helyrajzi számok külön feliratai (TX) duplikátumok
            if x in a.objektumok and not any(f.get("HRSZ") == x.get("HRSZ") for f, _ in uj_fr):
                a.torol(x)
                self._log(f"felirat törölve: {x.get('FELIRAT')} ({x.get('HRSZ')})")
        for f, p in uj_fr:
            if not (egesz_kivett and f.get("MUVEL_AG")):
                self._alreszletek(f, p, alr_adat, mo_adat)
        self._epuletek(epuletek, uj_fr)
        self._cimek(cimek, uj_fr)
        self.reszletpontok()
        return [f for f, _ in uj_fr]

    def _modosit_tobb(self, frszek, uj):
        a = self.a
        regi_alr = [x for f in frszek for x in a.hozzatartozok(f, "ALRESZLETEK")]
        regi_mo = [x for f in frszek for x in a.hozzatartozok(f, "TERMOFOLD_MINOSEGI_OSZTALYOK")]
        alr_adat = [(self._muv(x, frszek), GE.poligon(x.geometria), x.get("ALATORES") or "") for x in regi_alr]
        mo_adat = [(self._muv(x, frszek), x.szam("MIN_OSZT"), GE.poligon(x.geometria)) for x in regi_mo]
        epuletek = [x for f in frszek for x in a.hozzatartozok(f, "EPULETEK")]
        cimek = [x for f in frszek for x in a.hozzatartozok(f, "CIMKOORDINATA")]
        for x in regi_alr + regi_mo:
            a.torol(x)
        par = []
        regi_ossz = sum(f.szam("JOGI_TERULET") or 0 for f in frszek)
        ter = dict(zip([id(f) for f in frszek], self._jogi_teruletek([f.get("HRSZ") for f in frszek],
                                                                     [uj[id(f)].area for f in frszek], regi_ossz)))
        for f in frszek:
            p = uj[id(f)]
            f.set_geometria(GE.gyuruk(p))
            f.set("JOGI_TERULET", ter[id(f)])
            self._log(f"{f.get('HRSZ')} földrészlet módosítva, {f.get('JOGI_TERULET')} m²")
            par.append((f, p))
            if not f.get("MUVEL_AG"):
                self._alreszletek(f, p, alr_adat, mo_adat)
        self._epuletek(epuletek, par)
        self._cimek(cimek, par)
        self.reszletpontok()
        return frszek

    def _alreszletek(self, f, p, alr_adat, mo_adat, kotott=None):
        """Új alrészletek és minőségi osztályok a földrészleten a régiek metszetéből (művelési áganként)."""
        a = self.a
        kozos = {k: f.get(k) for k in ("TELEPULES_ID", "FEKVES", "HRSZ")}
        frsz_id = f.geobj_id or None                  # új földrészletnél üres
        csop = {}
        sorrend = []
        for muv, ap, betu in (kotott or alr_adat):
            d = GE.resz(ap, p)
            if d.area <= 0.0001:
                continue
            if muv not in csop:
                csop[muv] = []
                sorrend.append((betu, muv))
            csop[muv].append(d)
        if not csop:                                   # nincs adat: egy alrészlet az egész, a földrészlet ágával
            csop = {K.KIVETT: [p]}
            sorrend = [("", K.KIVETT)]
        sorrend.sort(key=lambda x: (x[0] == "", x[0]))
        darabok = [(muv, GE.egyesit(csop[muv])) for _, muv in sorrend]
        # a földrészlet régi alrészletekkel nem fedett része (pl. kifelé mozdított határ) a leghosszabban
        # érintkező (különben a legnagyobb) alrészlethez kerül
        maradek = p.difference(GE.egyesit([d for _, d in darabok]))
        for r in GE.darabok(maradek):
            if r.area < 1e-4:
                continue
            j = max(range(len(darabok)), key=lambda i: (darabok[i][1].buffer(0.01).intersection(r.boundary).length,
                                                       darabok[i][1].area))
            darabok[j] = (darabok[j][0], GE.egyesit([darabok[j][1], r]))
        darabok = _kicsik_osszevon(darabok)
        teruletek = _kerekit_osszegre([d.area for _, d in darabok], f.szam("JOGI_TERULET"))
        tobb = len(darabok) > 1
        for i, ((muv, d), t) in enumerate(zip(darabok, teruletek)):
            betu = string.ascii_lowercase[i] if tobb else ""
            alr = a.uj("ALRESZLETEK", dict(kozos, OBJ_FELS="BE01", ALATORES=betu, FELIRAT=betu or None, MUVEL_AG=muv,
                                            JOGI_TERULET=t, FRSZ_ID=frsz_id), GE.gyuruk(d))
            # minőségi osztályok az alrészleten belül
            mcs = {}
            for mmuv, mo, mp in mo_adat:
                r = GE.resz(mp, d)
                if r.area > 0.0001 and mmuv == muv:
                    mcs.setdefault(mo, []).append(r)
            if muv in K.NEM_TERMOFOLD or muv == K.ERDO:
                mcs = {K.NEM_ERTELMEZETT_MINOSEG: [d]}
            if not mcs:
                mcs = {K.NEM_ERTELMEZETT_MINOSEG: [d]}
            mdar = _kicsik_osszevon([(mo, GE.egyesit(v)) for mo, v in mcs.items()])
            lefed = GE.egyesit([x for _, x in mdar])
            if d.difference(lefed).area > 0.01:          # a régi minőségi osztályok nem fedték le: a legnagyobbhoz
                legn = max(range(len(mdar)), key=lambda j: mdar[j][1].area)
                mdar[legn] = (mdar[legn][0], GE.egyesit([mdar[legn][1], d.difference(lefed)]))
            mter = _kerekit_osszegre([x.area for _, x in mdar], t)
            for (mo, mp), mt in zip(mdar, mter):
                sz = K.minoseg_szam(mo)
                rov = K.MUVAG_ROVID.get(muv, "")
                rov = rov or K.muvelesi_agak().get(muv, "") or "–"
                a.uj("TERMOFOLD_MINOSEGI_OSZTALYOK",
                     dict(kozos, OBJ_FELS="BF01", FELIRAT=f"{rov} {sz}" if sz else rov, MUVEL_AG=muv, JOGI_TERULET=mt,
                          MIN_OSZT=mo, ALR_ID=None, FRSZ_ID=frsz_id), GE.gyuruk(mp))
        self._log(f"{f.get('HRSZ')}: {len(darabok)} alrészlet újraképezve")

    def _epuletek(self, epuletek, uj_fr):
        """Az épületek a legnagyobb átfedésű új földrészlethez kerülnek (módosított, GEOBJ_ID marad); újraszámozás."""
        erintett = set()
        for e in epuletek:
            ep = GE.poligon(e.geometria)
            f, _ = max(uj_fr, key=lambda fp: GE.atfedes(fp[1], ep))
            e.set("HRSZ", f.get("HRSZ"))
            e.set("FRSZ_ID", f.geobj_id or None)
            if not e.szam("JOGI_TERULET"):          # a változásban érintett épületnél kötelező (szabványleírás)
                e.set("JOGI_TERULET", GE.jogi_terulet(ep.area))
            erintett.add(id(f))
        for f, _ in uj_fr:
            if id(f) in erintett:
                self.epulet_szamozas(f)

    def _cimek(self, cimek, uj_fr):
        for c in cimek:
            g = c.geometria
            f = next((f for f, p in uj_fr if GE.benne(g, p)), None) if g else None
            if f is None:
                continue
            ep = next((e for e in self.a.hozzatartozok(f, "EPULETEK") if GE.benne(g, GE.poligon(e.geometria))), None)
            if c.get("LEIRAS") and ep is not None and c.get("LEIRAS") != ep.get("FELIRAT"):
                c.set("GEOBJ_ID", "")
                c.set("LEIRAS", ep.get("FELIRAT"))
            if c.get("HRSZ") != f.get("HRSZ") or (c.get("FRSZ_ID") or None) != (f.geobj_id or None):
                # a címkoordináta módosítása a GEOBJ_ID törlésével végezhető (szabványleírás 5. fejezet)
                c.set("GEOBJ_ID", "")
                c.set("HRSZ", f.get("HRSZ"))
                c.set("FRSZ_ID", f.geobj_id or None)
                self._log(f"címkoordináta átsorolva: {f.get('HRSZ')}")

    # ================================================================ földrészleten belüli változások
    def epulet_szamozas(self, f):
        ep = [e for e in self.a.hozzatartozok(f, "EPULETEK") if (e.get("OBJ_FELS") or "").startswith("CA0")]
        ep.sort(key=lambda e: (e.szam("SORSZAM") or 999, -GE.poligon(e.geometria).area))
        for i, e in enumerate(ep, 1):
            if e.szam("SORSZAM") != i or e.get("FELIRAT") != f"{i}.ép":
                e.set("SORSZAM", i)
                e.set("FELIRAT", f"{i}.ép")

    def epulet_uj(self, gyuruk, obj_fels="CA01"):
        self._tipus_rogzit("epulet")
        p = GE.poligon(gyuruk)
        f = max(self.a.tipusu("FOLDRESZLETEK"), key=lambda f: GE.atfedes(GE.poligon(f.geometria), p))
        kozos = {k: f.get(k) for k in ("TELEPULES_ID", "FEKVES", "HRSZ")}
        sorsz = 1 + max([e.szam("SORSZAM") or 0 for e in self.a.hozzatartozok(f, "EPULETEK")], default=0)
        e = self.a.uj("EPULETEK", dict(kozos, OBJ_FELS=obj_fels, FELIRAT=f"{sorsz}.ép", SORSZAM=sorsz,
                                       JOGI_TERULET=GE.jogi_terulet(p.area), FRSZ_ID=f.geobj_id or None), GE.gyuruk(p))
        self._log(f"új épület: {f.get('HRSZ')} {sorsz}.ép ({e.get('JOGI_TERULET')} m²)")
        self.reszletpontok()
        return e

    def epulet_modosit(self, e, gyuruk=None, obj_fels=None):
        self._tipus_rogzit("epulet")
        if gyuruk:
            p = GE.poligon(gyuruk)
            e.set_geometria(GE.gyuruk(p))
            e.set("JOGI_TERULET", GE.jogi_terulet(p.area))
        if obj_fels:
            e.set("OBJ_FELS", obj_fels)
        self._log(f"épület módosítva: {e.get('HRSZ')} {e.get('FELIRAT')}")
        self.reszletpontok()

    def epulet_torol(self, e):
        self._tipus_rogzit("epulet")
        f = self.a.foldreszlet(e.get("HRSZ"), e.szam("TELEPULES_ID"), e.szam("FEKVES"))
        self.a.torol(e)
        self._log(f"épület törölve: {e.get('HRSZ')} {e.get('FELIRAT')}")
        if f is not None:
            self.epulet_szamozas(f)

    # ---- címkoordináta (cím helye): földrészletenként sorszámozva, az 1-es a földrészleté, a többi épülethez kötött
    def _cimkoord_hely(self, pt):
        pt = (round(pt[0]), round(pt[1]))                 # a címkoordináta méter élességű
        f = next((f for f in self.a.tipusu("FOLDRESZLETEK") if f.geometria and GE.benne(pt, GE.poligon(f.geometria), 0)),
                 None)
        if f is None:
            raise ValueError("A pont nem esik földrészletre. Megoldás: kattints a földrészlet belsejébe (a cím "
                             "helye egész méterre kerekítve kerül be, ezért ne a határra kattints).")
        for o in [f] + self.a.hozzatartozok(f, "EPULETEK"):
            if o.geometria and any(abs(pt[0] - e) < 0.01 and abs(pt[1] - n) < 0.01 for e, n in GE.toresponotok(o.geometria)):
                raise ValueError("A címkoordináta töréspontra esne (a méterre kerekítés miatt). Megoldás: kattints "
                                 "beljebb, legalább 1 m-re a saroktól.")
        ep = next((e for e in self.a.hozzatartozok(f, "EPULETEK")
                   if e.geometria and GE.benne(pt, GE.poligon(e.geometria), 0)), None)
        return pt, f, ep

    def cimkoord_uj(self, pt):
        pt, f, ep = self._cimkoord_hely(pt)
        meglevo = self.a.hozzatartozok(f, "CIMKOORDINATA")
        sorsz = 1 + max([c.szam("PONTSZAM") or 0 for c in meglevo], default=0)
        minta = next(iter(self.a.tipusu("CIMKOORDINATA")), None)
        epulethez = ep is not None and sorsz > 1             # az 1-es mindig a földrészlet címe
        mezok = {"OBJ_FELS": "AD01", "JELKULCS": (minta.get("JELKULCS") if minta else None) or "195",
                 "TELEPULES_ID": f.get("TELEPULES_ID"), "FEKVES": f.get("FEKVES"), "HRSZ": f.get("HRSZ"),
                 "FELIRAT": str(sorsz), "PONTSZAM": sorsz, "PONTKOD": "5412" if epulethez else "5411", "SZINT": 0,
                 "IRANY": 0, "FRSZ_ID": f.geobj_id or None, "EP_ID": (ep.geobj_id or None) if epulethez else None}
        c = self.a.uj("CIMKOORDINATA", mezok, pt)
        self._log(f"új címkoordináta: {f.get('HRSZ')} {sorsz}" + (f" ({ep.get('FELIRAT')})" if epulethez else ""))
        return c

    def cimkoord_athelyez(self, c, pt):
        pt, f, ep = self._cimkoord_hely(pt)
        regi = c.get("HRSZ")
        c.set_geometria(pt)
        c.set("GEOBJ_ID", "")                     # a címkoordináta módosítása a GEOBJ_ID törlésével (szabványleírás)
        if c.teljes_hrsz != f.teljes_hrsz:
            sorsz = 1 + max([x.szam("PONTSZAM") or 0 for x in self.a.hozzatartozok(f, "CIMKOORDINATA") if x is not c],
                            default=0)
            for k in ("TELEPULES_ID", "FEKVES", "HRSZ"):
                c.set(k, f.get(k))
            c.set("FRSZ_ID", f.geobj_id or None)
            c.set("PONTSZAM", sorsz)
            c.set("FELIRAT", str(sorsz))
        if (c.szam("PONTSZAM") or 1) > 1:
            c.set("EP_ID", (ep.geobj_id or None) if ep is not None else None)
            c.set("PONTKOD", "5412" if ep is not None else "5411")
        self._log(f"címkoordináta áthelyezve: {regi} → {f.get('HRSZ')} {c.get('FELIRAT')}")

    def cimkoord_torol(self, c):
        self.a.torol(c)
        self._log(f"címkoordináta törölve: {c.get('HRSZ')} {c.get('FELIRAT')}")

    def muvelesi_ag(self, f, alreszletek):
        """Művelési ág / minőségi osztály változása egy földrészleten.
        alreszletek: [(gyűrűk vagy None = a teljes földrészlet, művelési ág kód, minőségi osztály kód vagy None)].
        A földrészlet változatlan; a régi alrészletek és minőségi osztályok törlődnek, az újak létrejönnek."""
        self._tipus_rogzit("muvelesi_ag")
        a = self.a
        p = GE.poligon(f.geometria)
        for x in a.hozzatartozok(f, "ALRESZLETEK", "TERMOFOLD_MINOSEGI_OSZTALYOK"):
            a.torol(x)
        alr, mo = [], []
        maradek = p
        for gy, muv, mosz in alreszletek:
            d = GE.resz(GE.poligon(gy), p) if gy else maradek
            maradek = maradek.difference(d)
            alr.append((muv, d, ""))
            mo.append((muv, mosz or K.NEM_ERTELMEZETT_MINOSEG, d))
        if maradek.area > 0.01 and alr:
            muv, d, b = alr[-1]
            alr[-1] = (muv, GE.egyesit([d, maradek]), b)
            mo[-1] = (mo[-1][0], mo[-1][1], GE.egyesit([mo[-1][2], maradek]))
        self._alreszletek(f, p, alr, mo, kotott=alr)
        self.reszletpontok()

    # ================================================================ attribútumok, hrsz
    def hrsz_atnevez(self, f, uj):
        """Új (vagy módosított) földrészlet helyrajzi számának átírása; a kapcsolt objektumok (alrészlet, minőségi
        osztály, épület, címkoordináta, felirat) HRSZ-e és a földrészlet felirata vele együtt változik."""
        uj = uj.strip()
        if not uj:
            raise ValueError("Üres helyrajzi szám.")
        if any(x is not f and x.get("HRSZ") == uj for x in self.a.tipusu("FOLDRESZLETEK")):
            raise ValueError(f"A(z) {uj} helyrajzi szám már létezik.")
        regi = f.get("HRSZ")
        elotag = felirat_elotag(f)
        kapcsolt = [x for x in self.a.objektumok if x is not f and x.teljes_hrsz == f.teljes_hrsz]
        f.set("HRSZ", uj)
        f.set("FELIRAT", elotag + uj)
        for x in kapcsolt:
            x.set("HRSZ", uj)
            if x.tipus == "CIMKOORDINATA" and x.geobj_id:
                x.set("GEOBJ_ID", "")                # a címkoordináta módosítása a GEOBJ_ID törlésével jár
        self._log(f"hrsz átírva: {regi} → {uj} ({len(kapcsolt)} kapcsolt objektum)")

    def attributumok(self, o, ertekek):
        """Mezők közvetlen beállítása (attribútumszerkesztő). A HRSZ-t földrészletnél a hrsz_atnevez kezeli."""
        if o.tipus == "FOLDRESZLETEK" and "HRSZ" in ertekek and ertekek["HRSZ"] != o.get("HRSZ"):
            self.hrsz_atnevez(o, ertekek.pop("HRSZ"))
        valt = []
        for k, v in ertekek.items():
            if (o.get(k) or "") != (v or ""):
                o.set(k, v if v not in ("", None) else None)
                valt.append(k)
        if valt:
            self._log(f"{o}: mezők módosítva: {', '.join(valt)}")
        return valt

    # ================================================================ töréspont-szerkesztés (rajzlap)
    SZERK_TIPUSOK = ("FOLDRESZLETEK", "EPULETEK")

    def torespont_hasznalok(self, pt, tur=0.002):
        """A pontot töréspontként használó földrészletek és épületek."""
        ki = []
        for o in self.a.tipusu(*self.SZERK_TIPUSOK):
            if any(abs(e - pt[0]) <= tur and abs(n - pt[1]) <= tur for e, n in GE.toresponotok(o.geometria or [])):
                ki.append(o)
        return ki

    def torespont_mozgat(self, regi, uj, tur=0.002):
        """Töréspont áthelyezése: minden földrészlet és épület, amelyiknek ez töréspontja, együtt változik (a közös
        határ így közös marad). Meglévő földrészletnél ez telekhatár-rendezés (GEOBJ_ID marad, alrészletek
        törölt + új párként), az ebben a változásban létrejött földrészleteknél csak a geometria finomodik."""
        def csere(gy):
            return [[(uj[0], uj[1]) if abs(e - regi[0]) <= tur and abs(n - regi[1]) <= tur else (e, n) for e, n in g]
                    for g in gy]
        return self._geometria_csere(csere, f"töréspont áthelyezve: {regi[0]:.2f}, {regi[1]:.2f} → {uj[0]:.2f}, {uj[1]:.2f}",
                                     self.torespont_hasznalok(regi, tur))

    def torespont_torol(self, pt, tur=0.002):
        def csere(gy):
            ki = []
            for g in gy:
                nyitott = [q for q in GE._nyitott(g) if not (abs(q[0] - pt[0]) <= tur and abs(q[1] - pt[1]) <= tur)]
                if len(nyitott) < 3:
                    raise ValueError("A töréspont törlése után a felületnek kevesebb mint 3 pontja maradna.")
                ki.append(nyitott + [nyitott[0]])
            return ki
        return self._geometria_csere(csere, f"töréspont törölve: {pt[0]:.2f}, {pt[1]:.2f}", self.torespont_hasznalok(pt, tur))

    def torespont_beszur(self, pt, tur=0.005):
        """Új töréspont a határvonalon (minden ott futó földrészlet- és épülethatárba); a terület nem változik."""
        from shapely.geometry import LineString, Point
        p = Point(pt)
        erintett, uj_geom = [], {}
        for o in self.a.tipusu(*self.SZERK_TIPUSOK):
            gy_lista = o.geometria or []
            uj_gy, volt = [], False
            for g in gy_lista:
                g2 = list(g)
                for i in range(len(g2) - 1):
                    a_, b_ = g2[i], g2[i + 1]
                    if LineString([a_, b_]).distance(p) <= tur and math.dist(a_, pt) > tur and math.dist(b_, pt) > tur:
                        g2.insert(i + 1, (pt[0], pt[1]))
                        volt = True
                        break
                uj_gy.append(g2)
            if volt:
                erintett.append(o)
                uj_geom[id(o)] = uj_gy
        if not erintett:
            raise ValueError("Ezen a helyen nem fut földrészlet- vagy épülethatár.")
        return self._geometria_csere(lambda gy, _o=None: None, f"töréspont beszúrva: {pt[0]:.2f}, {pt[1]:.2f}", erintett,
                                     kesz=uj_geom)

    def _geometria_csere(self, csere, leiras, erintett, kesz=None):
        if not erintett:
            raise ValueError("Ez a pont nem töréspontja földrészletnek vagy épületnek.")
        uj = {id(o): (kesz[id(o)] if kesz else csere(o.geometria)) for o in erintett}
        for o in erintett:
            p = GE.poligon(uj[id(o)])
            if p.is_empty or p.area < 0.01 or not GE.Polygon(uj[id(o)][0]).is_valid:
                raise ValueError(f"{o}: a módosítás után érvénytelen (önmetsző vagy üres) lenne a felület.")
        fr = [o for o in erintett if o.tipus == "FOLDRESZLETEK"]
        ep = [o for o in erintett if o.tipus == "EPULETEK"]
        if fr:
            if all(self.a.allapot(f) == "uj" for f in fr):
                # ebben a változásban létrejött földrészletek finomítása: a változástípus marad
                for f in fr:
                    p = GE.poligon(uj[id(f)])
                    alr = [(x.szam("MUVEL_AG"), GE.poligon(x.geometria), x.get("ALATORES") or "")
                           for x in self.a.hozzatartozok(f, "ALRESZLETEK")]
                    mo = [(x.szam("MUVEL_AG"), x.szam("MIN_OSZT"), GE.poligon(x.geometria))
                          for x in self.a.hozzatartozok(f, "TERMOFOLD_MINOSEGI_OSZTALYOK")]
                    for x in self.a.hozzatartozok(f, "ALRESZLETEK", "TERMOFOLD_MINOSEGI_OSZTALYOK"):
                        self.a.torol(x)
                    f.set_geometria(GE.gyuruk(p))
                    f.set("JOGI_TERULET", GE.jogi_terulet(p.area))
                    if not f.get("MUVEL_AG"):
                        # a régi alrészletek a módosított földrészletre kiterjesztve
                        if alr:
                            legn = max(range(len(alr)), key=lambda i: alr[i][1].area)
                            kul = p.difference(GE.egyesit([x[1] for x in alr]))
                            if kul.area > 0:
                                alr[legn] = (alr[legn][0], GE.egyesit([alr[legn][1], kul]), alr[legn][2])
                                mo = mo + [(alr[legn][0], (mo[0][1] if mo else K.NEM_ERTELMEZETT_MINOSEG), kul)]
                        self._alreszletek(f, p, alr, mo)
            else:
                self._tipus_rogzit("hatarrendezes")
                self._modosit_tobb(fr, {id(f): GE.poligon(uj[id(f)]) for f in fr})
        for e in ep:
            p = GE.poligon(uj[id(e)])
            e.set_geometria(GE.gyuruk(p))
            e.set("JOGI_TERULET", GE.jogi_terulet(p.area))
        self._log(leiras + f" ({len(erintett)} objektum)")
        self.reszletpontok()
        self.arva_pontok_torol()
        return erintett

    def arva_pontok_torol(self):
        """Az ebben a változásban felvett, de már egyetlen felület töréspontjaként sem használt részletpontok törlése."""
        hasznalt = set()
        for o in self.a.objektumok:
            if o.t is not None and o.t.geom == "felulet" and o.geometria:
                for e, n in GE.toresponotok(o.geometria):
                    hasznalt.add((round(e, 2), round(n, 2)))
        n = 0
        for o in list(self.a.tipusu("RESZLETPONTOK")):
            g = o.geometria
            if self.a.allapot(o) == "uj" and g and (round(g[0], 2), round(g[1], 2)) not in hasznalt:
                self.a.torol(o)
                n += 1
        if n:
            self._log(f"{n} nem használt új részletpont törölve")
        return n

    # ================================================================ részletpontok
    def reszletpontok(self):
        """Minden új / módosított felület töréspontjában legyen részletpont; ahol nincs, új pontot vesz fel."""
        a = self.a
        meglevo = {}
        for o in a.tipusu("RESZLETPONTOK"):
            g = o.geometria
            if g:
                meglevo[(round(g[0], 2), round(g[1], 2))] = o
        szamok = [int(x) for x in (o.get("PONTSZAM") or "" for o in a.tipusu("RESZLETPONTOK")) if re.fullmatch(r"\d+", x)]
        kov = (max(szamok) + 1) if szamok else 1
        valt = a.valtozasok()
        uj = 0
        for o in valt["uj"] + valt["modositott"]:
            if o.t is None or o.t.geom != "felulet":
                continue
            for e, n in GE.toresponotok(o.geometria or []):
                k = (round(e, 2), round(n, 2))
                if k in meglevo or _kozel(meglevo, k):
                    continue
                mezok = dict(OBJ_FELS=self.pont_obj_fels, PONTSZAM=str(kov), JELKULCS=self.pont_jelkulcs or 1,
                             PONTKOD=self.pont_kod)
                meglevo[k] = a.uj("RESZLETPONTOK", mezok, (e, n))
                kov += 1
                uj += 1
        if uj:
            self._log(f"{uj} új részletpont a töréspontokban")
            if self.kod_szabaly:
                from . import pontok as PO
                PO.pontkodolas(a, self.kod_szabaly)
        return uj


def felirat_elotag(f):
    """A földrészlet-felirat előtagja a hrsz előtt (külterületen „0”: HRSZ 251/5 → FELIRAT 0251/5)."""
    h, fel = f.get("HRSZ") or "", f.get("FELIRAT") or ""
    if h and fel.endswith(h) and fel != h:
        return fel[:-len(h)]
    return "0" if f.szam("FEKVES") == K.FEKVES_KUL and not fel else ""


def _kozel(meglevo, k, tur=0.01):
    for (e, n) in meglevo:
        if abs(e - k[0]) <= tur and abs(n - k[1]) <= tur:
            return True
    return False


def _rendez(darabok):
    """A darabok sorrendje: északról délre, nyugatról keletre (a súlypont szerint)."""
    return sorted(darabok, key=lambda d: (-round(d.centroid.y, 1), round(d.centroid.x, 1)))


def _alatoreses(hrsz, db, foglalt):
    """Felosztásnál javasolt új helyrajzi számok: a törzsszám következő szabad alátörései (a kivágatban látható
    legnagyobb utáni számtól), a megszűnő hrsz nélkül. Pl. 251/5, ha a kivágatban 251/31 a legnagyobb → 251/32, 251/33."""
    alap = hrsz.split("/")[0]
    lat = [int(h.split("/")[1]) for h in foglalt | {hrsz} if h and h.split("/")[0] == alap and "/" in h
           and h.split("/")[1].isdigit()]
    i = (max(lat) + 1) if lat else 1
    ki = []
    while len(ki) < db:
        jel = f"{alap}/{i}"
        if jel not in foglalt and jel != hrsz:
            ki.append(jel)
        i += 1
    return ki


def _kicsik_osszevon(darabok, hatar=0.5):
    """0,5 m² alatti darab a legnagyobb (szomszédos) darabhoz kerül (szabványleírás 5. fejezet)."""
    nagy = [(k, d) for k, d in darabok if d.area >= hatar]
    if not nagy:
        return darabok[:1]
    for k, d in darabok:
        if d.area < hatar:
            j = max(range(len(nagy)), key=lambda i: nagy[i][1].buffer(0.01).intersection(d).area + nagy[i][1].area * 1e-9)
            nagy[j] = (nagy[j][0], GE.egyesit([nagy[j][1], d]))
    return nagy


def _kerekit_osszegre(teruletek, osszeg=None):
    """Egész m²-re kerekítés úgy, hogy az összeg a megadott egész legyen (legnagyobb maradék módszer)."""
    if osszeg is None:
        osszeg = GE.jogi_terulet(sum(teruletek))
    lefele = [int(t) for t in teruletek]
    hiany = osszeg - sum(lefele)
    sorrend = sorted(range(len(teruletek)), key=lambda i: teruletek[i] - lefele[i], reverse=True)
    for k in range(abs(hiany)):
        i = sorrend[k % len(sorrend)]
        lefele[i] += 1 if hiany > 0 else -1
    return lefele
