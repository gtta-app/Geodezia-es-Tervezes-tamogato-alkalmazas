# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""LandXML: a pontkoordináták sorrendje (szabványos „északi keleti” vagy egyes programok „x y z”-je) a mérésekből.
A TOPS-minta STAZLIB3 állásán a tájékozási szög 0, így a mért vízszintes szögnek az irányszöggel kell egyeznie; a STAZLIB4-en
a két mérés szögkülönbségének előjele és nagysága dönt. Egy szabványos sorrendű (N E Z) fájl nem cserélődhet fel."""
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import sys, os, math, tempfile
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, PROJ); os.environ["EZDXF_DISABLE_C_EXT"] = "1"
import geo_io as IO, geo_mag as G
ok = True


def chk(n, f, i=""):
    global ok
    print(("OK   " if f else "HIBA ") + n, i); ok = ok and bool(f)


GON = 200 / math.pi
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "muszer_formatumok", "landxml.xml")
ad, megj = IO.betolt(D)
S, T = ad.pont("STAZLIB3"), ad.pont("850")
m = next(x for a in ad.allasok if a["id"] == "STAZLIB3" for x in a["mer"])
elt = abs(math.remainder(G.irsz(S, T) - m["hz"], 2 * math.pi)) * GON
chk("TOPS-minta: a sorrend felcserélve (x y z)", "felcserélve" in str(ad.par.get(0)), ad.par.get(0))
chk("STAZLIB3: tájékozás 0 → hz = irányszög", elt < 0.01, f"{elt:.4f} gon")
a4 = next(a for a in ad.allasok if a["id"] == "STAZLIB4")
S4 = ad.pont("STAZLIB4")
(m1, m2) = a4["mer"]
dm = math.remainder(m2["hz"] - m1["hz"], 2 * math.pi)
dk = math.remainder(G.irsz(S4, ad.pont(m2["id"])) - G.irsz(S4, ad.pont(m1["id"])), 2 * math.pi)
chk("STAZLIB4: a szögkülönbség előjele és nagysága egyezik", dm * dk > 0 and abs(dm - dk) * G.RO < 60,
    f"mérés {dm * G.RO:.0f}\", koord. {dk * G.RO:.0f}\"")
# a minta saját ellentmondása (nem beolvasási hiba): a STAZLIB4 fájlbeli magassága 36 mm-rel tér el a méréseitől
for mm in (m1, m2):
    T4 = ad.pont(mm["id"])
    print(f"   {mm['id']}: magasságkülönbség mérés–koord. {(G.magkul(a4, mm, G.Param()) - (T4['Z'] - S4['Z'])) * 1000:+.1f} mm"
          " (a mintafájl STAZLIB4 koordinátájának ismert ellentmondása)")

# szabványos sorrendű (N E Z) fájl: nem cserélődhet
xml = """<LandXML xmlns="http://www.landxml.org/schema/LandXML-1.2" version="1.2">
<Units><Metric angularUnit="grads" linearUnit="meter"/></Units>
<Application name="Terepi feldolgozó"/>
<CgPoints><CgPoint name="A">1000.000 2000.000 100.000</CgPoint><CgPoint name="B">1100.000 2000.000 101.000</CgPoint>
<CgPoint name="C">1000.000 2100.000 102.000</CgPoint></CgPoints>
<Survey><InstrumentSetup id="s1" stationName="A" instrumentHeight="1.5" orientationAzimuth="0"/>
<ObservationGroup setupID="s1">
<RawObservation horizAngle="0.0000" zenithAngle="100" horizDistance="100" targetHeight="1.5"><TargetPoint name="B"/></RawObservation>
<RawObservation horizAngle="100.0000" zenithAngle="100" horizDistance="100" targetHeight="1.5"><TargetPoint name="C"/></RawObservation>
</ObservationGroup></Survey></LandXML>"""
with tempfile.TemporaryDirectory() as d:
    f = os.path.join(d, "szabvanyos.xml")
    open(f, "w", encoding="utf-8").write(xml)
    b, _ = IO.betolt(f)
    chk("szabványos fájl: nincs csere", "felcserélve" not in str(b.par.get(0)) and b.pont("B")["N"] == 1100.0
        and b.pont("B")["E"] == 2000.0, (b.pont("B"), b.par.get(0)))
print("MINDEN OK" if ok else "VAN HIBA")
