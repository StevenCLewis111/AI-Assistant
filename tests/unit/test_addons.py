"""Downloads: the catalogue, skill packs switching skills on and off, voice files downloading, Download all, the fun skills."""
import os, json, threading, http.server, functools
import pytest
import config as C, router, addons

@pytest.fixture(autouse=True)
def loaded(): router.load_all()

class FakeJob:
    percent, message, proc = 0, "", None
    def check(self): pass

def names(): return {s["function"]["name"] for s in router.schemas()}

def test_catalogue_is_complete():
    ids = [a.id for a in addons.CATALOG]
    assert len(ids) == len(set(ids)) >= 20
    for a in addons.CATALOG:
        assert a.name and a.about and a.group and a.kind in addons.ORDER
        if a.kind == "pip": assert a.pkgs and a.mods
        if a.kind == "file": assert all(f.startswith("en/") for f in a.files)

def test_skill_packs_switch_skills_on_and_off():
    assert "weather" in names() and "roll_dice" in names()                       # on from the start: nothing to download
    addons.remove(addons.BY_ID["fun-weather"]); assert "weather" not in names() and "Downloads" in router.run("weather", {"place": "Denver"})
    addons.install(addons.BY_ID["fun-weather"], FakeJob())
    assert "weather" in names() and addons.status(addons.BY_ID["fun-weather"]) == "installed"
    assert "list_addons" in names() and "download_all_addons" in names()

def test_voice_files_download(tmp_path, monkeypatch):
    src = tmp_path / "hf"; (src / "en/en_US/amy/medium").mkdir(parents=True)
    for n in ("en_US-amy-medium.onnx", "en_US-amy-medium.onnx.json"): (src / "en/en_US/amy/medium" / n).write_bytes(b"x" * 5000)
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(src)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setattr(addons, "HF", f"http://127.0.0.1:{srv.server_address[1]}/")
    monkeypatch.setattr(addons, "VOICES", str(tmp_path / "voices"))
    a = addons.BY_ID["voice-amy"]; assert addons.status(a) == "missing"
    j = FakeJob(); addons.install(a, j)
    assert addons.status(a) == "installed" and j.percent == 100 and "en_US-amy-medium" in addons.voices()
    assert C.get("voice.name") == "en_US-amy-medium"
    addons.remove(a); assert addons.status(a) == "missing"; srv.shutdown()

def test_download_all_puts_ollama_before_its_brains(monkeypatch):
    got = []; monkeypatch.setattr(addons, "submit", lambda a: got.append(a) or a)
    monkeypatch.setattr(addons, "status", lambda a: "missing")
    addons.install_all(); kinds = [a.kind for a in got]
    assert kinds.index("winget") < kinds.index("model") and kinds[0] == "pip" and len(got) == len(addons.CATALOG)

def test_fun_skills(monkeypatch):
    import tools.fun as F
    for p in ("fun-weather", "fun-jokes", "fun-trivia", "fun-wiki", "fun-money", "fun-games"): addons.install(addons.BY_ID[p], FakeJob())
    def fake(url, headers=None):
        if "geocoding" in url: return {"results": [{"name": "Denver", "admin1": "Colorado", "country": "United States", "latitude": 39.7, "longitude": -105}]}
        if "forecast" in url:
            assert "fahrenheit" in url
            return {"current": {"temperature_2m": 41.2, "apparent_temperature": 37, "weather_code": 3, "wind_speed_10m": 8, "relative_humidity_2m": 40},
                    "daily": {"time": ["2026-12-05"], "weather_code": [71], "temperature_2m_max": [44], "temperature_2m_min": [22], "precipitation_probability_max": [60]}}
        if "icanhaz" in url: return {"joke": "I'm reading a book about anti-gravity. It's impossible to put down."}
        if "opentdb" in url: return {"results": [{"category": "Science", "difficulty": "easy", "question": "H&amp;O?", "correct_answer": "Water", "incorrect_answers": ["A", "B", "C"]}]}
        if "opensearch" in url: return ["ada", ["Ada Lovelace"], [], []]
        if "action=query" in url: return {"query": {"pages": [{"title": "Ada Lovelace", "extract": "English mathematician.", "fullurl": "https://en.wikipedia.org/wiki/Ada_Lovelace"}]}}
        if "frankfurter" in url: return {"date": "2026-12-04", "rates": {"USD": 54.3}}
        raise AssertionError(url)
    monkeypatch.setattr(F, "get", fake)
    w = router.run("weather", {"place": "Denver"}); assert "Denver, Colorado" in w and "41°F" in w and "light snow" in w
    assert "anti-gravity" in router.run("tell_joke", {})
    t = router.run("trivia_question", {}); assert "H&O?" in t and "Water" in t
    assert "English mathematician" in router.run("wikipedia", {"topic": "ada"})
    assert "54.30 USD" in router.run("convert_currency", {"amount": "50", "from_currency": "eur", "to_currency": "usd"})
    r = router.run("roll_dice", {"dice": "3d6"}); assert "total" in r
    assert router.run("pick_for_me", {"options": "pizza or tacos"}).split(": ")[1] in ("pizza", "tacos")

def test_voice_text_is_cleaned_for_speaking():
    import voice
    assert voice.clean("**Hi** see [the docs](https://x.y) or https://a.b\n```code```") == "Hi see the docs or a link"
