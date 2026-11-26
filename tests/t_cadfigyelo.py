# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
import os as _os; PROJ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # a projektmappa
import sys, time, subprocess
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, PROJ)
import utcakep_lap as SV
p = subprocess.Popen(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", SV.FIGYELO_PS],
                     stdout=subprocess.PIPE, creationflags=SV.NINCS_ABLAK)
t = time.time()
s = ""
for sor in p.stdout:
    s = sor.decode("utf-8", "replace").strip()
    print(s)
    if s.startswith("OK|") or time.time() - t > 40:
        break
p.terminate()
if s.startswith("OK|"):
    _, cx, cy, m, lx, ly, n = s.split("|", 6)
    print("EOV-e:", SV.eov_e(float(cx), float(cy)), "| nézet:", round(float(m)), "m | rajz:", n)
    print("MINDEN OK")
else:
    print("VAN HIBA")
