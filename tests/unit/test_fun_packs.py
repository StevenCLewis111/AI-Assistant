"""The fun skill packs, fed the replies their web services really give (checked December 2026)."""
import io, json, urllib.error
import pytest
import router
from tools import fun

router.load_all()

def serve(monkeypatch, replies):
    asked = []
    def get(url, headers=None):
        asked.append(url)
        for key, val in replies.items():
            if key in url:
                if isinstance(val, Exception): raise val
                return val
        raise AssertionError("unexpected " + url)
    monkeypatch.setattr(fun, "get", get); return asked

def test_weather(monkeypatch):
    serve(monkeypatch, {"geocoding-api": {"results": [{"name": "Denver", "admin1": "Colorado", "country": "United States", "latitude": 39.7, "longitude": -104.9}]},
                        "api.open-meteo.com": {"current": {"temperature_2m": 41.2, "apparent_temperature": 37.0, "weather_code": 3, "wind_speed_10m": 8.1, "relative_humidity_2m": 40},
                                               "daily": {"time": ["2026-12-06"], "weather_code": [71], "temperature_2m_min": [22.0], "temperature_2m_max": [44.0], "precipitation_probability_max": [30]}}})
    out = fun.weather("Denver", "1")
    assert "Denver, Colorado, United States right now: cloudy, 41°F" in out and "light snow, 22–44°F, 30% chance" in out

def test_jokes_facts_trivia(monkeypatch):
    serve(monkeypatch, {"icanhazdadjoke": {"id": "x", "joke": "I'm reading a book about anti-gravity.", "status": 200},
                        "uselessfacts": {"id": "1", "text": "The strongest muscle is the tongue.", "language": "en"},
                        "opentdb": {"response_code": 0, "results": [{"category": "Science: Computers", "difficulty": "easy", "question": "What does LTS stand for?",
                                                                     "correct_answer": "Long Term Support", "incorrect_answers": ["Long Taco Service", "Ludicrous Transfer Speed", "Ludicrous Turbo Speed"]}]}})
    assert "anti-gravity" in fun.tell_joke() and "tongue" in fun.random_fact()
    t = fun.trivia_question("easy"); assert "LTS" in t and "keep it secret" in t and "Long Taco Service" in t

def test_wikipedia_and_dictionary(monkeypatch):
    serve(monkeypatch, {"action=opensearch": ["Ada", ["Ada Lovelace"], [""], ["https://en.wikipedia.org/wiki/Ada_Lovelace"]],
                        "action=query": {"query": {"pages": [{"title": "Ada Lovelace", "extract": "Augusta Ada King was an English mathematician.", "fullurl": "https://en.wikipedia.org/wiki/Ada_Lovelace"}]}},
                        "dictionaryapi": [{"word": "serendipity", "meanings": [{"partOfSpeech": "noun", "definitions": [{"definition": "A happy accident."}]}]}]})
    w = fun.wikipedia("Ada"); assert w.startswith("Ada Lovelace: Augusta") and w.endswith("Ada_Lovelace")
    assert fun.define_word("serendipity") == "serendipity: (noun) A happy accident."

def test_nasa_limit_is_explained(monkeypatch):
    serve(monkeypatch, {"api.nasa.gov": urllib.error.HTTPError("u", 429, "Too Many Requests", {}, io.BytesIO(b""))})
    assert "free shared key" in fun.space_picture()
    serve(monkeypatch, {"api.nasa.gov": {"title": "Galaxy NGC 3169", "date": "2026-12-06", "explanation": "A galaxy.", "url": "https://apod.nasa.gov/x.jpg"}})
    assert fun.space_picture().startswith("Galaxy NGC 3169 (2026-12-06)")

def test_currency(monkeypatch):
    asked = serve(monkeypatch, {"frankfurter.dev/v1/latest": {"amount": 50.0, "base": "EUR", "date": "2026-12-04", "rates": {"USD": 54.005}}})
    assert fun.convert_currency("50", "eur", "usd") == "50.00 EUR = 54.01 USD (rate from 2026-12-04, European Central Bank)."
    assert "frankfurter.dev/v1/" in asked[0]
    serve(monkeypatch, {"frankfurter": urllib.error.HTTPError("u", 404, "Not Found", {}, io.BytesIO(b""))})
    assert "don't have a rate" in fun.convert_currency("5", "XYZ", "USD")

def test_games():
    assert fun.roll_dice("2d6").startswith("Rolled 2d6:") and fun.flip_coin() in ("Heads!", "Tails!")
    assert fun.pick_for_me("pizza or tacos").split(": ")[1] in ("pizza", "tacos")

def test_every_pack_is_on_unless_turned_off():
    import addons
    assert all(addons.status(a) == "installed" for a in addons.CATALOG if a.kind == "pack")
    assert {"weather", "tell_joke", "wikipedia", "convert_currency", "space_picture", "trivia_question"} <= {s["function"]["name"] for s in router.schemas()}
