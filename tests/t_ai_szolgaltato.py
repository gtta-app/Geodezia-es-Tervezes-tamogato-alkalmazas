# SPDX-License-Identifier: EUPL-1.2
# Copyright (c) 2026 Csóka Dávid
"""Felhős modell protokolljai (OpenAI-kompatibilis, Messages, generateContent) egy helyi próbaszerverrel.

A próbaszerver a 127.0.0.1-en, véletlen porton fut; ellenőrzi a hitelesítő fejlécet és a kérés szerkezetét, és kész
JSON-választ ad. A valódi kulcsfájlt nem érinti: az APPDATA egy ideiglenes mappára mutat az ai_beallitas betöltése előtt."""
import os, sys, json, tempfile, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PROJ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJ)
sys.stdout.reconfigure(encoding="utf-8")
TMP = tempfile.mkdtemp(prefix="ai_szolg_")
os.environ["APPDATA"] = TMP                    # a KULCS_FAJL az importkor számolódik
os.environ.pop("BEMERES_AI_KULCS", None)

import ai_beallitas as AI                      # noqa: E402

KULCS = "proba-kulcs-42"
hibak = []


def chk(nev, feltetel, info=""):
    print(("ok   " if feltetel else "HIBA ") + nev, info)
    if not feltetel:
        hibak.append(nev)


class Kezelo(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _valasz(self, kod, adat):
        b = json.dumps(adat).encode("utf-8")
        self.send_response(kod)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_POST(self):
        try:
            torzs = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))).decode("utf-8"))
        except ValueError:
            return self._valasz(400, {"error": "nem JSON"})
        ut = self.path
        if ut == "/v1/chat/completions":
            if self.headers.get("Authorization") != "Bearer " + KULCS:
                return self._valasz(401, {"error": "kulcs"})
            m = torzs.get("messages") or []
            if not (torzs.get("model") and len(m) == 2 and m[0]["role"] == "system" and m[1]["role"] == "user"
                    and "max_tokens" in torzs and "temperature" in torzs):
                return self._valasz(400, {"error": "szerkezet"})
            return self._valasz(200, {"choices": [{"message": {"role": "assistant",
                                                              "content": "openai-valasz:" + m[1]["content"]}}]})
        if ut == "/v1/messages":
            if self.headers.get("x-api-key") != KULCS:
                return self._valasz(401, {"error": "kulcs"})
            if AI.FELHO_MESSAGES_VERZIO[0] not in self.headers:
                return self._valasz(400, {"error": "verziófejléc"})
            m = torzs.get("messages") or []
            if not (torzs.get("model") and torzs.get("system") and torzs.get("max_tokens") and len(m) == 1):
                return self._valasz(400, {"error": "szerkezet"})
            return self._valasz(200, {"content": [{"type": "text", "text": "messages-"},
                                                  {"type": "text", "text": "valasz:" + m[0]["content"]}],
                                      "stop_reason": "end_turn"})
        if ut.startswith("/v1beta/models/") and ut.endswith(":generateContent"):
            if "key=" in ut:
                return self._valasz(400, {"error": "a kulcs nem mehet a címbe"})
            if self.headers.get("x-goog-api-key") != KULCS:
                return self._valasz(403, {"error": "kulcs"})
            if ut != "/v1beta/models/proba-modell:generateContent":
                return self._valasz(404, {"error": "modell"})
            c = torzs.get("contents") or []
            if not (torzs["systemInstruction"]["parts"][0]["text"] and c and c[0]["role"] == "user"
                    and torzs["generationConfig"]["maxOutputTokens"]):
                return self._valasz(400, {"error": "szerkezet"})
            return self._valasz(200, {"candidates": [{"content": {"parts": [
                {"text": "gc-"}, {"text": "valasz:" + c[0]["parts"][0]["text"]}]}}]})
        if ut == "/sok/chat/completions":
            return self._valasz(429, {"error": "sok"})
        return self._valasz(404, {"error": "nincs"})


szerver = ThreadingHTTPServer(("127.0.0.1", 0), Kezelo)
threading.Thread(target=szerver.serve_forever, daemon=True).start()
ALAP = f"http://127.0.0.1:{szerver.server_address[1]}"

try:
    chk("kulcsfájl az ideiglenes mappában", AI.KULCS_FAJL.startswith(TMP), AI.KULCS_FAJL)
    AI.betolt({})
    chk("alapbeállítás: OpenAI-kompatibilis, üres cím és modell",
        AI.CFG["felho_api"] == "openai" and AI.CFG["felho_url"] == "" and AI.CFG["felho_modell"] == "")

    # --- a három protokoll
    for prot, cim, varhato in (("openai", ALAP + "/v1", "openai-valasz:szia"),
                               ("messages", ALAP + "/v1", "messages-valasz:szia"),
                               ("generatecontent", ALAP + "/v1beta", "gc-valasz:szia")):
        AI.CFG.update(felho_api=prot, felho_url=cim, felho_modell="proba-modell")
        try:
            v = AI.felho_chat("Rendszer.", "szia", 20, kulcs_=KULCS)
            chk(f"{prot}: válasz", v == varhato, repr(v))
        except Exception as e:
            chk(f"{prot}: válasz", False, repr(e))

    # --- a teljes végpontcím is megadható (OpenAI-kompatibilis)
    AI.CFG.update(felho_api="openai", felho_url=ALAP + "/v1/chat/completions/")
    try:
        chk("openai: teljes végpontcím is jó", AI.felho_chat("R.", "x", 20, kulcs_=KULCS) == "openai-valasz:x")
    except Exception as e:
        chk("openai: teljes végpontcím is jó", False, repr(e))

    # --- a kulcs a tárolóból jön (DPAPI, ideiglenes mappában), ha nincs külön megadva
    AI.kulcs_ment(KULCS)
    AI.CFG.update(felho_api="messages", felho_url=ALAP + "/v1")
    try:
        chk("tárolt kulccsal is megy", AI.felho_chat("R.", "k", 20) == "messages-valasz:k")
    except Exception as e:
        chk("tárolt kulccsal is megy", False, repr(e))
    AI.kulcs_torol()

    # --- hibák
    def hiba(nev, resz, **beall):
        AI.CFG.update(beall)
        try:
            AI.felho_chat("R.", "x", 20, kulcs_="rossz-kulcs")
            chk(nev, False, "nem jött hiba")
        except RuntimeError as e:
            chk(nev, str(e).startswith("Felhős modell:") and resz in str(e), str(e)[:100])

    hiba("401 → érvénytelen kulcs (openai)", "érvénytelen API-kulcs vagy nincs jogosultság",
         felho_api="openai", felho_url=ALAP + "/v1", felho_modell="proba-modell")
    hiba("401 → érvénytelen kulcs (messages)", "érvénytelen API-kulcs", felho_api="messages")
    hiba("403 → nincs jogosultság (generateContent)", "nincs jogosultság", felho_api="generatecontent",
         felho_url=ALAP + "/v1beta")
    AI.CFG.update(felho_api="generatecontent", felho_url=ALAP + "/v1beta", felho_modell="nincs-ilyen")
    try:
        AI.felho_chat("R.", "x", 20, kulcs_=KULCS)
        chk("404 → ismeretlen modell vagy rossz cím", False)
    except RuntimeError as e:
        chk("404 → ismeretlen modell vagy rossz cím", "ismeretlen modell vagy rossz cím" in str(e), str(e)[:100])
    AI.CFG.update(felho_api="openai", felho_url=ALAP + "/sok", felho_modell="proba-modell")
    try:
        AI.felho_chat("R.", "x", 20, kulcs_=KULCS)
        chk("429 → túl sok kérés", False)
    except RuntimeError as e:
        chk("429 → túl sok kérés", "túl sok kérés" in str(e), str(e)[:100])
    AI.CFG.update(felho_api="openai", felho_url="http://127.0.0.1:1/v1")
    try:
        AI.felho_chat("R.", "x", 20, kulcs_=KULCS)
        chk("hálózati hiba → nem érhető el", False)
    except RuntimeError as e:
        chk("hálózati hiba → nem érhető el", str(e).startswith("Felhős modell: nem érhető el"), str(e)[:100])
    AI.CFG.update(felho_api="openai", felho_url="", felho_modell="proba-modell")
    try:
        AI.felho_chat("R.", "x", 20, kulcs_=KULCS)
        chk("OpenAI-kompatibilis cím nélkül → kéri a címet", False)
    except RuntimeError as e:
        chk("OpenAI-kompatibilis cím nélkül → kéri a címet", "címét" in str(e), str(e)[:100])
    AI.CFG.update(felho_api="messages", felho_url=ALAP + "/v1", felho_modell="")
    try:
        AI.felho_chat("R.", "x", 20, kulcs_=KULCS)
        chk("modellnév nélkül → kéri a modellt", False)
    except RuntimeError as e:
        chk("modellnév nélkül → kéri a modellt", "modell nevét" in str(e), str(e)[:100])
    chk("alapcím: Messages és generateContent felületnek van, OpenAI-kompatibilisnek nincs",
        bool(AI.FELHO_ALAP_URL["messages"]) and bool(AI.FELHO_ALAP_URL["generatecontent"]) and not AI.FELHO_ALAP_URL["openai"])

    # --- régi beállítás átvétele
    AI.betolt({"ai": {"felho_modell": "regi-modell-1", "felho_engedely": True, "mod": "felho"}})
    chk("régi beállítás → Messages-felület, a modell megmarad",
        AI.CFG["felho_api"] == "messages" and AI.CFG["felho_modell"] == "regi-modell-1" and AI.CFG["felho_engedely"])
    AI.betolt({"ai": {"felho_api": "openai", "felho_url": "https://pelda.invalid/v1", "felho_modell": "m"}})
    chk("új beállítás érintetlen", AI.CFG["felho_api"] == "openai" and AI.CFG["felho_url"] == "https://pelda.invalid/v1")
    AI.betolt({"ai": {"felho_api": "valami"}})
    chk("ismeretlen protokoll → OpenAI-kompatibilis", AI.CFG["felho_api"] == "openai")
    AI.betolt({"ai": {"mod": "helyi"}})
    chk("régi beállítás kulcs és modell nélkül → alapértelmezés marad", AI.CFG["felho_api"] == "openai")
    AI.kulcs_ment(KULCS)
    AI.betolt({"ai": {"mod": "helyi"}})
    chk("régi beállítás tárolt kulccsal → Messages-felület", AI.CFG["felho_api"] == "messages")
    AI.kulcs_torol()

    # --- a protokollnevek nem neveznek meg szolgáltatót
    feliratok = " ".join(n for _, n in AI.FELHO_PROTOKOLLOK).lower()
    chk("felületi nevek semlegesek",
        not any(s in feliratok for s in ("claude", "anthropic", "gemini", "google", "mistral", "groq", "ollama")),
        feliratok)
finally:
    szerver.shutdown()

print("HIBÁS LÉPÉSEK:", ", ".join(hibak) if hibak else "nincs")
